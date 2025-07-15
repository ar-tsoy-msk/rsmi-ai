# launcher.py
import os
import subprocess
import sys
from pathlib import Path

def launch_agent_process(user: str, room: str, voice: str,language_pair:str):
    python_path = sys.executable  # Uses current venv Python


    env = os.environ.copy()
    env["ROOM_NAME"] = room
    env["AGENT_VOICE"] = voice
    env["USER"] = user
    env["LANGUAGE_PAIR"] = language_pair
    env["PYTHONUNBUFFERED"] = "1"
    script_path = Path(__file__).parent / "agent.py"

    return subprocess.Popen(
        [python_path,script_path, "dev"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,   # Combine stderr into stdout
        text=True,
        env=env
    )
