# launcher.py
import os
import subprocess
import sys
from pathlib import Path
import datetime
import threading 
import asyncio
import signal
from livekit import api
from dotenv import load_dotenv
load_dotenv()
import sqlite3
import time
LOGS_DIR = "process_logs"
os.makedirs(LOGS_DIR, exist_ok=True)
from shared_interpreter import SharedInterpreter
from azure_realtime_stt import detect_iso6391

def launch_agent_process(user: str, room: str, voice: str,agent_identity:str,prompt:str,language:str,other_lang:str):
    python_path = sys.executable  # Uses current venv Python

    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    log_file_path = os.path.join(LOGS_DIR, f"{agent_identity}_{timestamp}.txt")



    # Setup environment variables for the subprocess
    env = os.environ.copy()
    env["ROOM_NAME"] = room
    env["AGENT_VOICE"] = voice
    env["USER"] = user
    env["LANGUAGE"] = language
    env["OTHER_LANGUAGE"] = other_lang
    env["LANGUAGE_PROMPT"] = prompt
    env["PYTHONUNBUFFERED"] = "1"
    os.environ["LIVEKIT_AGENTS_IPC_METHOD"] = "tcp" 
    os.environ["LIVEKIT_AGENTS_IPC_TIMEOUT"] = "60"

    script_path = Path(__file__).parent / "agent.py"

    # Start the subprocess with Popen, capturing stdout and stderr
    process = subprocess.Popen(
        [python_path, str(script_path), "start"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,  # Combine stderr into stdout
        text=True,
        env=env,
        start_new_session=True,
    )
    # Add this here to kill the process, add event checker to see if room is dicsonnected or not then temrinate/kill
    # process.terminate()
    # process.kill()
    print(f"[launcher] Parent PID={os.getpid()} spawned agent {agent_identity} "
          f"PID={process.pid} | PGID={os.getpgid(process.pid)}")
    pgid = os.getpgid(process.pid)
    conn = sqlite3.connect("processes.db")
    cursor = conn.cursor()
    cursor.execute(
    "INSERT INTO room_processes (room, pid) VALUES (?, ?)",
    (room, process.pid))
    conn.commit()
    conn.close()

    # Function to monitor room and terminate when needed
    def monitor_room_and_process(p,pgid, room_name, agent_id):
        try:
            while p.poll() is None:  # While process is still running
                time.sleep(10)  # Check every 10 seconds
                
                # Check if room is still active (you'll need to implement this)
                if not asyncio.run(is_room_active(room_name)):
                    print(f"Room {room_name} is no longer active, terminating agent {agent_id}")
                    # p.terminate()
                    # p.wait()
                    os.killpg(pgid, signal.SIGTERM)
                    time.sleep(5)
                    # if p.poll() is None:  # If still running, force kill
                    #     p.kill()
                    try:
                        os.killpg(pgid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass  # Already dead
                    
                    break
        except Exception as e:
            print(f"Error monitoring room: {e}")
            p.terminate()

    # Function to prevent zombie processes
    def sigchld_handler(signum,frame):
        while True:
            try:
                pid,status = os.waitpid(-1,os.WNOHANG)
                if pid == 0:
                    break
                print(f"[launcher] Auto-reaped zombie PID {pid}", flush=True)
            except ChildProcessError:
                break

    signal.signal(signal.SIGCHLD, sigchld_handler)
                    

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
    threading.Thread(target=monitor_room_and_process, args=(process,pgid, room, agent_identity), daemon=True).start()

    return process, log_file_path

async def is_room_active(room_name: str):
    try:
        lkapi = api.LiveKitAPI()
        resp = await lkapi.room.list_rooms(api.room_service.ListRoomsRequest())
        active_rooms = [r.name for r in resp.rooms]
        await lkapi.aclose()

        if room_name not in active_rooms:
            return False
        else:
            return True
        

    except Exception as e:
        print(f"[MONITOR] Error checking room '{room_name}': {e}")
        return True
