# from fastapi import FastAPI, WebSocket, WebSocketDisconnect
# import google.generativeai as genai
# import json
# import os

# # Initialize FastAPI
# app = FastAPI()

# # Configure the LLM (Get your free API key from Google AI Studio)
# # Set this in your environment variables: export GEMINI_API_KEY="your_key"
# # Configure the LLM
# genai.configure(api_key="AIzaSyAAf2C7hX9h0AcmO9QrnWXeWmM5oz9rUS4")

# # Strict System Prompt to ensure kid-friendly, interactive storytelling
# SYSTEM_PROMPT = """
# You are a magical, friendly, and enthusiastic storyteller for young children (ages 4-8). 
# You will be given an array of 4 items/themes. You must weave a fun, safe, and engaging story using these 4 items in sequence.
# CRITICAL RULES:
# 1. The story must be entirely kid-friendly. No violence, scary elements, or inappropriate themes.
# 2. The user will occasionally interrupt with their microphone. If they say something, you MUST immediately adapt the story to include their idea or react to their emotion.
# 3. Keep your responses relatively short (1-2 paragraphs at a time) so the child can interact.
# 4. Wait for the user to say "Start" before beginning the story.
# """

# # We use Gemini 1.5 Flash for high speed/low latency
# model = genai.GenerativeModel(
#     model_name='gemini-1.5-flash',
#     system_instruction=SYSTEM_PROMPT
# )

# @app.websocket("/ws/storyteller")
# async def websocket_endpoint(websocket: WebSocket):
#     await websocket.accept()
    
#     # Start a chat session that remembers the history of the conversation
#     chat_session = model.start_chat(history=[])
    
#     try:
#         while True:
#             # Wait for data from your hardware (expected as JSON)
#             data_str = await websocket.receive_text()
#             data = json.loads(data_str)
            
#             action = data.get("action")
            
#             # Action 1: Hardware sends the shuffled array to setup the story
#             if action == "setup":
#                 items = data.get("items", [])
#                 setup_message = f"Here are the 4 items for today's story: {items}. Acknowledge them, but wait for me to say 'start' before telling the story."
#                 response = chat_session.send_message(setup_message)
#                 await websocket.send_text(json.dumps({"type": "system", "message": "Story loaded. Waiting for 'start'."}))
            
#             # Action 2: The kid speaks into the mic (e.g., "Start!", "Look out!", "Make the horse pink!")
#             elif action == "speak":
#                 user_speech = data.get("text", "")
                
#                 # Stream the response back so the hardware can start talking immediately
#                 response = chat_session.send_message(user_speech, stream=True)
                
#                 for chunk in response:
#                     if chunk.text:
#                         # Send chunks of text to your hardware to be converted to speech
#                         await websocket.send_text(json.dumps({
#                             "type": "story_chunk",
#                             "text": chunk.text
#                         }))
                
#                 # Signal that the LLM has finished its current thought
#                 await websocket.send_text(json.dumps({"type": "end_of_turn"}))
                
#     except WebSocketDisconnect:
#         print("Hardware disconnected.")
#     except Exception as e:
#         print(f"Error: {e}")
#         await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))

# # Run the server using: uvicorn main:app --reloads

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
import google.generativeai as genai
import json

# Initialize FastAPI
app = FastAPI()

# Configure the LLM
# DONT FORGET TO PASTE YOUR ACTUAL KEY BELOW!
genai.configure(api_key="put your key")

# Strict System Prompt
SYSTEM_PROMPT = """
You are a magical, friendly, and enthusiastic storyteller for young children (ages 4-8). 
You will be given an array of 4 items/themes. You must weave a fun, safe, and engaging story using these 4 items in sequence.
CRITICAL RULES:
1. The story must be entirely kid-friendly. No violence, scary elements, or inappropriate themes.
2. The user will occasionally interrupt with their microphone. If they say something, you MUST immediately adapt the story to include their idea or react to their emotion.
3. Keep your responses relatively short (1-2 paragraphs at a time) so the child can interact.
4. Wait for the user to say "Start" before beginning the story.
"""

model = genai.GenerativeModel(
    model_name='gemini-1.0-flash',
    system_instruction=SYSTEM_PROMPT
)

@app.websocket("/ws/storyteller")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    chat_session = model.start_chat(history=[])
    
    try:
        while True:
            data_str = await websocket.receive_text()
            data = json.loads(data_str)
            action = data.get("action")
            
            if action == "setup":
                items = data.get("items", [])
                setup_message = f"Here are the 4 items for today's story: {items}. Acknowledge them, but wait for me to say 'start' before telling the story."
                
                # USING ASYNC HERE
                await chat_session.send_message_async(setup_message)
                await websocket.send_text(json.dumps({"type": "system", "message": "Story loaded. Waiting for 'start'."}))
            
            elif action == "speak":
                user_speech = data.get("text", "")
                
                # USING ASYNC STREAMING HERE
                response = await chat_session.send_message_async(user_speech, stream=True)
                
                async for chunk in response:
                    if chunk.text:
                        await websocket.send_text(json.dumps({
                            "type": "story_chunk",
                            "text": chunk.text
                        }))
                
                await websocket.send_text(json.dumps({"type": "end_of_turn"}))
                
    except WebSocketDisconnect:
        print("Hardware client disconnected.")
    except Exception as e:
        # This will print the exact reason it crashed to Terminal 1!
        print(f"\nSERVER CRASHED. Reason: {e}\n")
        try:
            await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))
        except:
            pass