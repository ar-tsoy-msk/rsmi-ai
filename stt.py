import os
import json
import base64
import threading
import time
import pyaudio
import websocket
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.environ.get("AZURE_OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise RuntimeError("❌ AZURE_OPENAI_API_KEY is missing!")

# WebSocket endpoint for Azure OpenAI Realtime API
url = f"{os.environ.get('AZURE_OPENAI_ENDPOINT').replace('https', 'wss')}/openai/realtime?api-version=2025-04-01-preview&intent=transcription"
headers = {"api-key": OPENAI_API_KEY}

# Audio stream parameters
RATE = 24000  # Azure realtime supports up to 24kHz
CHANNELS = 1
FORMAT = pyaudio.paInt16
CHUNK = 1024

# Commit strategy
CHUNKS_PER_COMMIT = 25     # commit if this many chunks collected (~213 ms)
TIME_PER_COMMIT = 4.0    # commit if this many seconds elapsed

audio_interface = pyaudio.PyAudio()
stream = audio_interface.open(format=FORMAT,
                              channels=CHANNELS,
                              rate=RATE,
                              input=True,
                              frames_per_buffer=CHUNK)

def on_open(ws):
    print("Connected! Start speaking...")

    # Session configuration — no server VAD
    session_config = {
        "type": "transcription_session.update",
        "session": {
            "input_audio_format": "pcm16",
            "input_audio_transcription": {
                "model": "gpt-4o-mini-transcribe",
                "language": "en",
                "prompt": ""
            },
            "input_audio_noise_reduction": {"type": "near_field"}
        }
    }
    ws.send(json.dumps(session_config))

    def stream_microphone():
        chunk_count = 0
        last_commit = time.time()

        try:
            while ws.keep_running:
                audio_data = stream.read(CHUNK, exception_on_overflow=False)
                audio_base64 = base64.b64encode(audio_data).decode('utf-8')

                # Append chunk
                ws.send(json.dumps({
                    "type": "input_audio_buffer.append",
                    "audio": audio_base64
                }))
                chunk_count += 1

                # Check commit conditions
                elapsed = time.time() - last_commit
                if chunk_count >= CHUNKS_PER_COMMIT or elapsed >= TIME_PER_COMMIT:
                    ws.send(json.dumps({"type": "input_audio_buffer.commit"}))
                    chunk_count = 0
                    last_commit = time.time()

        except Exception as e:
            print("Audio streaming error:", e)
            ws.close()

    threading.Thread(target=stream_microphone, daemon=True).start()

def on_message(ws, message):
    try:
        data = json.loads(message)
        event_type = data.get("type", "")
        print("Event type:", event_type)

        # Stream live incremental transcripts
        if event_type == "conversation.item.input_audio_transcription.delta":
            transcript_piece = data.get("delta", "")
            if transcript_piece:
                print(transcript_piece, end=' ', flush=True)

        elif event_type == "conversation.item.input_audio_transcription.completed":
            transcript = data.get("transcript", "")
            if transcript:
                print("\nFinal transcript:", transcript)

    except Exception as e:
        print("Message handling error:", e)

def on_error(ws, error):
    print("WebSocket error:", error)

def on_close(ws, close_status_code, close_msg):
    print("Disconnected from server.")
    stream.stop_stream()
    stream.close()
    audio_interface.terminate()

print("Connecting to Azure OpenAI Realtime API...")
ws_app = websocket.WebSocketApp(
    url,
    header=headers,
    on_open=on_open,
    on_message=on_message,
    on_error=on_error,
    on_close=on_close
)

ws_app.run_forever()