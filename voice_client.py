# import asyncio
# import websockets
# import json
# import speech_recognition as sr
# import os

# # Initialize the speech recognizer
# recognizer = sr.Recognizer()

# def listen_mic():
#     """Listens to the microphone in the background."""
#     with sr.Microphone() as source:
#         # Quick calibration to ignore background static
#         recognizer.adjust_for_ambient_noise(source, duration=0.2)
#         try:
#             # Listens for up to 7 seconds to hear the start of speech
#             audio = recognizer.listen(source, timeout=7, phrase_time_limit=10)
#             text = recognizer.recognize_google(audio)
#             return text.strip()
#         except sr.WaitTimeoutError:
#             return "" # Nobody spoke
#         except sr.UnknownValueError:
#             return "" # Heard a noise, but no words
#         except Exception as e:
#             return ""

# async def run_voice_client():
#     uri = "ws://localhost:8000/ws/storyteller"
    
#     # SECURITY MEASURE 1: Silence any leftover voices from previous crashes!
#     os.system("killall say 2>/dev/null")
    
#     print("Connecting to Voice Storyteller...")
#     try:
#         async with websockets.connect(uri, ping_interval=20, ping_timeout=20) as websocket:
#             print("Connected! Setting up the story...\n")
            
#             setup_data = {"action": "setup", "items": ["horse", "mountain", "king walking with his sword", "river"]}
#             await websocket.send(json.dumps(setup_data))
#             await websocket.recv() 
            
#             # Start the story!
#             await websocket.send(json.dumps({"action": "speak", "text": "start"}))
            
#             while True:
#                 full_paragraph = ""
                
#                 # --- 1. RECEIVE THE STORY CHUNKS ---
#                 while True:
#                     message = await websocket.recv()
#                     data = json.loads(message)
                    
#                     if data.get("type") == "story_chunk":
#                         print(data["text"], end="", flush=True)
#                         full_paragraph += data["text"]
                        
#                     elif data.get("type") == "end_of_turn":
#                         print("\n")
#                         break # Break the inner loop to start speaking
                
#                 # --- 2. SPEAKING & LISTENING PHASE ---
#                 clean_text = full_paragraph.replace("'", "").replace('"', "")
                
#                 print("🔊 [Speaking... I am listening for your interruption!]")
                
#                 # SECURITY MEASURE 2: Kill any voice before starting a new one
#                 os.system("killall say 2>/dev/null")
                
#                 # Start the Mac voice
#                 voice_process = await asyncio.create_subprocess_exec('say', clean_text)
                
#                 # Start listening to the mic at the exact same time
#                 loop = asyncio.get_running_loop()
#                 listen_task = loop.run_in_executor(None, listen_mic)
#                 speak_task = asyncio.create_task(voice_process.wait())
                
#                 # Wait to see what happens first: Do you speak, or does the AI finish reading?
#                 done, pending = await asyncio.wait(
#                     [speak_task, listen_task],
#                     return_when=asyncio.FIRST_COMPLETED
#                 )
                
#                 user_speech = ""
                
#                 # SCENARIO A: You interrupted!
#                 if listen_task in done:
#                     user_speech = listen_task.result()
#                     if user_speech:
#                         print(f"\n🛑 INTERRUPTED! You said: '{user_speech}'")
                        
#                         # SECURITY MEASURE 3: INSTANTLY SHUT THE MAC UP!
#                         os.system("killall say 2>/dev/null")
                        
#                         if not speak_task.done():
#                             speak_task.cancel()
                
#                 # SCENARIO B: The AI finished reading, but you haven't spoken yet.
#                 if speak_task in done and not user_speech:
#                     print("🎤 [Voice done. Waiting up to 5 seconds for your reply...]")
#                     try:
#                         # Give you 5 more seconds to reply in silence
#                         user_speech = await asyncio.wait_for(listen_task, timeout=5.0)
#                         if user_speech:
#                             print(f"🗣️ You said: '{user_speech}'")
#                     except asyncio.TimeoutError:
#                         user_speech = "" # You stayed silent
                
#                 # --- 3. SEND THE UPDATE TO THE AI ---
#                 if user_speech.lower() in ['quit', 'stop', 'exit']:
#                     print("Ending story. Goodbye!")
#                     os.system("killall say 2>/dev/null")
#                     break
                    
#                 if user_speech == "":
#                     print("🤫 (Silence. Continuing...)")
#                     await websocket.send(json.dumps({"action": "speak", "text": "Continue the story."}))
#                 else:
#                     print("🔄 Sending your idea to the AI...")
#                     # Send your interruption to the AI to change the story!
#                     await websocket.send(json.dumps({"action": "speak", "text": user_speech}))
                    
#     except Exception as e:
#         print(f"Connection dropped: {e}")
#         os.system("killall say 2>/dev/null")

# if __name__ == "__main__":
#     asyncio.run(run_voice_client())
import asyncio
import websockets
import json
import speech_recognition as sr
import os
import pyaudio
import audioop
import threading

# Initialize the speech recognizer
recognizer = sr.Recognizer()

# A switch to turn our tripwire on and off
voice_is_playing = False

def instant_cutoff_tripwire():
    """A background thread that watches your microphone volume. 
    If it hears a loud noise (you speaking), it instantly shuts up the Mac!"""
    global voice_is_playing
    p = pyaudio.PyAudio()
    
    try:
        # Open a raw audio stream to check volume levels
        stream = p.open(format=pyaudio.paInt16, channels=1, rate=16000, input=True, frames_per_buffer=1024)
        while voice_is_playing:
            data = stream.read(1024, exception_on_overflow=False)
            volume = audioop.rms(data, 2)
            
            # 1500 is a good volume threshold for a normal speaking voice.
            # (If it cuts off too easily from background noise, change this to 2500)
            if volume > 1500:
                os.system("killall say 2>/dev/null")
                break # Stop monitoring, our job is done!
    except Exception:
        pass
    finally:
        try:
            stream.stop_stream()
            stream.close()
            p.terminate()
        except:
            pass

def listen_mic():
    """Listens to the microphone to get the actual words you said."""
    with sr.Microphone() as source:
        # Quick calibration
        recognizer.adjust_for_ambient_noise(source, duration=0.2)
        try:
            audio = recognizer.listen(source, timeout=7, phrase_time_limit=10)
            text = recognizer.recognize_google(audio)
            return text.strip()
        except sr.WaitTimeoutError:
            return "" 
        except sr.UnknownValueError:
            return "" 
        except Exception:
            return ""

async def run_voice_client():
    global voice_is_playing
    uri = "ws://localhost:8000/ws/storyteller"
    
    os.system("killall say 2>/dev/null")
    print("Connecting to Voice Storyteller...")
    
    try:
        # INCREASED TIMEOUTS: Now it won't drop the connection while you speak!
        async with websockets.connect(uri, ping_interval=60, ping_timeout=60) as websocket:
            print("Connected! Setting up the story...\n")
            
            setup_data = {"action": "setup", "items": ["horse", "mountain", "king walking with his sword", "river"]}
            await websocket.send(json.dumps(setup_data))
            await websocket.recv() 
            
            await websocket.send(json.dumps({"action": "speak", "text": "start"}))
            
            while True:
                full_paragraph = ""
                
                # --- 1. RECEIVE THE STORY CHUNKS ---
                while True:
                    message = await websocket.recv()
                    data = json.loads(message)
                    
                    if data.get("type") == "story_chunk":
                        print(data["text"], end="", flush=True)
                        full_paragraph += data["text"]
                        
                    elif data.get("type") == "end_of_turn":
                        print("\n")
                        break 
                
                # --- 2. SPEAKING & LISTENING PHASE ---
                clean_text = full_paragraph.replace("'", "").replace('"', "")
                print("🔊 [Speaking... Start talking at ANY TIME to interrupt!]")
                
                os.system("killall say 2>/dev/null")
                
                # A. Start the Mac voice
                voice_process = await asyncio.create_subprocess_exec('say', clean_text)
                
                # B. Turn on the Instant Cutoff Tripwire in the background
                voice_is_playing = True
                threading.Thread(target=instant_cutoff_tripwire, daemon=True).start()
                
                # C. Start listening for your actual words
                loop = asyncio.get_running_loop()
                listen_task = loop.run_in_executor(None, listen_mic)
                speak_task = asyncio.create_task(voice_process.wait())
                
                # Wait to see what finishes first
                done, pending = await asyncio.wait(
                    [speak_task, listen_task],
                    return_when=asyncio.FIRST_COMPLETED
                )
                
                # Turn off the tripwire safely
                voice_is_playing = False 
                
                user_speech = ""
                
                # SCENARIO A: You interrupted!
                if listen_task in done:
                    user_speech = listen_task.result()
                    if user_speech:
                        print(f"\n🛑 INTERRUPTED! You said: '{user_speech}'")
                        os.system("killall say 2>/dev/null")
                        if not speak_task.done():
                            speak_task.cancel()
                
                # SCENARIO B: The AI finished reading, but you haven't spoken yet.
                if speak_task in done and not user_speech:
                    print("🎤 [Voice done. Waiting up to 5 seconds for your reply...]")
                    try:
                        user_speech = await asyncio.wait_for(listen_task, timeout=5.0)
                        if user_speech:
                            print(f"🗣️ You said: '{user_speech}'")
                    except asyncio.TimeoutError:
                        user_speech = "" 
                
                # --- 3. SEND TO AI ---
                if user_speech.lower() in ['quit', 'stop', 'exit']:
                    print("Ending story. Goodbye!")
                    os.system("killall say 2>/dev/null")
                    break
                    
                if user_speech == "":
                    print("🤫 (Silence. Continuing...)")
                    await websocket.send(json.dumps({"action": "speak", "text": "Continue the story."}))
                else:
                    print("🔄 Sending your idea to the AI...")
                    await websocket.send(json.dumps({"action": "speak", "text": user_speech}))
                    
    except Exception as e:
        print(f"\nConnection dropped: {e}")
        os.system("killall say 2>/dev/null")

if __name__ == "__main__":
    asyncio.run(run_voice_client())