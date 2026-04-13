import asyncio
import websockets
import json

async def run_client():
    uri = "ws://localhost:8000/ws/storyteller"
    
    print("Connecting to storytelling server...")
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected!\n")
            
            # Step 1: Send the setup array (simulating what your hardware will do on boot)
            setup_data = {
                "action": "setup",
                "items": ["horse", "mountain", "king walking with his sword", "river"]
            }
            await websocket.send(json.dumps(setup_data))
            
            # Step 2: Create a background task to constantly listen for incoming story text
            async def receive_messages():
                while True:
                    try:
                        message = await websocket.recv()
                        data = json.loads(message)
                        
                        if data.get("type") == "story_chunk":
                            # Print the story chunk exactly as it streams in
                            print(data["text"], end="", flush=True)
                            
                        elif data.get("type") == "system":
                            print(f"\n[System: {data['message']}]")
                            
                        elif data.get("type") == "end_of_turn":
                            print("\n\n--- (LLM stopped. Type something to interrupt/continue) ---")
                            
                    except websockets.exceptions.ConnectionClosed:
                        print("\n[Server disconnected.]")
                        break

            # Start the background listening task
            asyncio.create_task(receive_messages())

            # Give it a second to receive the system setup message
            await asyncio.sleep(1) 
            print("\nType 'start' to begin the story, or type an interruption. Type 'quit' to exit.\n")
            
            # Step 3: Loop to simulate your microphone using keyboard input
            while True:
                # We use asyncio.to_thread so the input() prompt doesn't block the incoming messages
                user_input = await asyncio.to_thread(input, "")
                
                if user_input.lower() == 'quit':
                    break
                    
                if user_input.strip() != "":
                    speak_data = {
                        "action": "speak",
                        "text": user_input
                    }
                    await websocket.send(json.dumps(speak_data))

    except ConnectionRefusedError:
        print("Error: Could not connect. Is your FastAPI server (main.py) running?")

if __name__ == "__main__":
    asyncio.run(run_client())