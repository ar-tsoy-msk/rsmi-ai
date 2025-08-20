# launcher.py
import os
import subprocess
import sys
from pathlib import Path
import datetime
import threading 
LOGS_DIR = "process_logs"
os.makedirs(LOGS_DIR, exist_ok=True)

def launch_agent_process(user: str, room: str, voice: str,agent_identity:str,prompt:str,language:str):
    python_path = sys.executable  # Uses current venv Python

    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    log_file_path = os.path.join(LOGS_DIR, f"{agent_identity}_{timestamp}.txt")



    # Setup environment variables for the subprocess
    env = os.environ.copy()
    env["ROOM_NAME"] = room
    env["AGENT_VOICE"] = voice
    env["USER"] = user
    env["LANGUAGE"] = language
    env["LANGUAGE_PROMPT"] = prompt
    env["PYTHONUNBUFFERED"] = "1"
    os.environ["LIVEKIT_AGENTS_IPC_METHOD"] = "tcp" 
    os.environ["LIVEKIT_AGENTS_IPC_TIMEOUT"] = "60"

    script_path = Path(__file__).parent / "agent.py"

    # Start the subprocess with Popen, capturing stdout and stderr
    process = subprocess.Popen(
        [python_path, str(script_path), "dev"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,  # Combine stderr into stdout
        text=True,
        env=env
    )
    # Function to write logs and finalize log file management
    def read_and_write_logs(p, log_file_path):
        with open(log_file_path, 'w', encoding='utf-8') as log_file:
            try:
                for line in iter(p.stdout.readline, ''):  # Use iter to continuously read
                    log_file.write(line)
                    log_file.flush()  # Ensure immediate write-out to file
            except Exception as e:
                log_file.write(f"Error writing logs: {str(e)}\n")

        # Launch a thread to handle log writing
    threading.Thread(target=read_and_write_logs, args=(process, log_file_path), daemon=True).start()
    return process, log_file_path


def launch_transcriber_agent_process(room: str,agent_identity:str):
    python_path = sys.executable  # Uses current venv Python

    LOGS_DIR_TRNSCBR = "process_logs/transcriber"
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    log_file_path = os.path.join(LOGS_DIR_TRNSCBR, f"{agent_identity}_{timestamp}.txt")



    # Setup environment variables for the subprocess
    env = os.environ.copy()
    env["ROOM_NAME"] = room
    env["AGENT_NAME"] = agent_identity
    env["PYTHONUNBUFFERED"] = "1"

    script_path = Path(__file__).parent / "transcriber.py"

    # Start the subprocess with Popen, capturing stdout and stderr
    process = subprocess.Popen(
        [python_path, str(script_path), "start"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,  # Combine stderr into stdout
        text=True,
        env=env
    )
    # Function to write logs and finalize log file management
    def read_and_write_logs(p, log_file_path):
        with open(log_file_path, 'w', encoding='utf-8') as log_file:
            try:
                for line in iter(p.stdout.readline, ''):  # Use iter to continuously read
                    log_file.write(line)
                    log_file.flush()  # Ensure immediate write-out to file
            except Exception as e:
                log_file.write(f"Error writing logs: {str(e)}\n")
    
        # Launch a thread to handle log writing
    threading.Thread(target=read_and_write_logs, args=(process, log_file_path), daemon=True).start()
    return process


