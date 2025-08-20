# api_server.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from launcher import launch_agent_process,launch_transcriber_agent_process
import threading
from fastapi import Path
import subprocess
import asyncio
from selective_mute import update_sub_tracks
from fastapi.responses import FileResponse
from fastapi.responses import JSONResponse
from livekit import api
import os
import json
from dotenv import load_dotenv
import time
from tools import to_english_prompts, to_lang_prompts
import glob
import re
load_dotenv()

app = FastAPI()
log_buffers = {}


class AgentLaunchRequest(BaseModel):
    room: str
    agent_voice: str

running_processes = {}

# Log directory for agents
LOGS_DIR = "process_logs"
# Cleans out the contents of the directory for every new run
files = glob.glob(f'{LOGS_DIR}/*.txt')
for f in files:
    os.remove(f)
# Endpoint  /start-interpreting/
# curl -X POST http://127.0.0.1:8000/start-interpreting/ \
#   -H "Content-Type: application/json" \
#   -d '{"room": "my-room", "agent_voice": "ash"}'


# NEED TO ADD HANDSHAKE METHOD TO MAKE SURE IT IS ABLE TO CONNECT TO DNS
# NEED TO FIND A WAY TO DO TASKS IN PARRALLE WITHOUT FILLING UP PORTS
# Look into how agents are being deployed, makybe do the same for watching logs
@app.post("/start-interpreting/")
async def launch_agents(req: AgentLaunchRequest):

    # Call the Api endpoint for every time user joins, add a checker to make sure there are enough particpants in the room
    # Also need another checker to make sure we dont release another agent for an already present user/agent 
    lkapi = api.LiveKitAPI()
    room_service = lkapi.room
    response = await room_service.list_participants(
    api.room_service.ListParticipantsRequest(room=req.room) )
    asyncio.sleep(3)
    num_participants = len(response.participants)
    print(num_participants)

    # Get info if there is a partcipant that is a human interpreter
    contains_interpreter = False
    participants = response.participants
    for p in participants:
        if "isInterpreter" in p.metadata:
            if json.loads(p.metadata).get("isInterpreter") == True:
                contains_interpreter = True

    if contains_interpreter:
        await update_sub_tracks(req.room,p)
    else:
        if num_participants > 1:
            try:
                # 1. Get all participants in the room
                response = await room_service.list_participants(
                    api.room_service.ListParticipantsRequest(room=req.room)
                )
                participants = response.participants
                print(f"Found {len(participants)} participants in room '{req.room}'")
                launched_agents = []

                # Create a set of the language being interacted with in the room

                language = ''
                for participant in participants:
                    if "language" in participant.metadata:
                        if json.loads(participant.metadata).get("language") != 'en':
                            language = json.loads(participant.metadata).get("language")
                            break
                
                # language = 'zh'

                # 2. Loop through participants and assign agents
                for participant in participants:

                    # Need to add code to make sure this is only called on non-agent users
                    identity = participant.identity
                    metadata = json.loads(participant.metadata or "{}")
                    
                    print(f"Checking participant: {identity}")
                    if identity.startswith("agent-") or metadata.get("agent_identity") is not None:
                        print(f"Skipping agent: {identity}, or user already has agent")
                        
                    else:
                    # Find the language the participant is interacting in
                        user_lang = json.loads(participant.metadata).get("language")

                        # user_lang = 'en'
                        prompt = ""
                        if user_lang == 'en':
                            prompt = to_lang_prompts[language]
                        else:
                            prompt = to_english_prompts[language]

                        print(f"Using prompt: {prompt[:100]}...")

                        # Get gender of voice wanted
                        user_gender = json.loads(participant.metadata).get("voice")
                        
                        # user_gender = "male"
                        agent_voice = "ash"
                        if user_gender == "male":
                            agent_voice = "ash"
                        elif user_gender == "female":
                            agent_voice = "sage"
                        # Extract base user ID
                        base_user = identity.split("__")[0]
                        key = f"{base_user}@{req.room}"
                        
                        # Launch one agent for this user
                        agent_identity = f"{base_user}-agent"
                        # Pass the prompt to launch agent process
                        try:
                            process, log_file_path = launch_agent_process(
                                base_user,
                                req.room,
                                agent_voice,
                                agent_identity,
                                prompt,
                                user_lang
                            )
                            print(f"Launched agent process: {agent_identity}")
                        except Exception as e:
                            print(f"[ERROR] Failed to launch agent for {identity}: {e}")
                            continue
                        
                        await asyncio.sleep(2)
                        if process.poll() is not None:
                            print(f"[ERROR] Agent {agent_identity} exited early with code {process.returncode}")

                        running_processes[key] = process
                        log_buffers[key] = []  # Initialize log buffer
                        launched_agents.append(agent_identity)
                        
                        # Launch async method to watch for certain line to trigger selective muting
                        asyncio.create_task(watch_log_file(log_file_path, update_sub_tracks, req.room))

                # ---------Release Transcriber logic -----------
                print("Trying to start transcriber agent now")

                # Need a checker to make sure the room does not already have a transcriber released


                try:
                    # Try reading the room metadata first
                    room_response = await room_service.list_rooms(
                        api.room_service.ListRoomsRequest(names=[req.room])
                    )

                    if not room_response.rooms:
                        raise ValueError(f"No room found with name: {req.room}")

                    raw_metadata = room_response.rooms[0].metadata or "{}"
                    room_metadata = json.loads(raw_metadata)

                except Exception as e:
                    print(f"Could not read room metadata, attempting to initialize with empty metadata: {e}")

                    # Safely initialize empty metadata
                    await room_service.update_room_metadata(
                        api.room_service.UpdateRoomMetadataRequest(
                            room=req.room,
                            metadata=json.dumps({"": ""})
                        )
                    )

                    # Retry reading the room metadata
                    room_response = await room_service.list_rooms(
                        api.room_service.ListRoomsRequest(names=[req.room])
                    )

                    raw_metadata = room_response.rooms[0].metadata or "{}"
                    room_metadata = json.loads(raw_metadata)


                print(room_metadata)
        
                # starts and deploys a transcriber in the room only if there isnt
                if "transcriber" not in room_metadata:
                    print("in")
                    key = f"transcriber@{req.room}"
                    transcriber_agent_identity = f"{req.room}-transcriber"
                    transcriber_process = launch_transcriber_agent_process(
                        req.room,
                        transcriber_agent_identity
                    )
                    running_processes[key] = transcriber_process
                    log_buffers[key] = []  # Initialize log buffer
                    launched_agents.append(transcriber_agent_identity)
                    print("Sucessfully launches transcriber")

                    # Update the room metadata to show there is a transcriber
                    await room_service.update_room_metadata(
                        api.room_service.UpdateRoomMetadataRequest(
                            room=req.room,
                            metadata=json.dumps({"transcriber": transcriber_agent_identity})
                        )
                    )
                # else:
                    # possibly create a method to get the transcripter agent to resubsribe to all the other users in the room, that join after the intial deployment
                    

                

                return {
                    "status": "launching",
                    "agents": launched_agents,
                    "room": req.room,
                    "voice": agent_voice,
                }
            except Exception as e:
                raise HTTPException(status_code=500, detail=e)

        await lkapi.aclose()

async def watch_log_file(log_file_path, trigger_action, room_name):
    if not asyncio.iscoroutinefunction(trigger_action):
        raise ValueError("trigger_action must be a coroutine function.")

    try:
        with open(log_file_path, 'r', encoding='utf-8') as log_file:
            log_file.seek(0, os.SEEK_END)

            while True:
                line = log_file.readline()
                if line:
                    await process_log_line(line.strip(), trigger_action, room_name)
                await asyncio.sleep(0.5)
    except Exception as e:
        print(f"Error watching log file: {e}")

async def process_log_line(log_line, trigger_action, room_name):
    try:
        # Strip ANSI color codes
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        clean_line = ansi_escape.sub('', log_line)
        if "start reading stream" in clean_line:
            print("GOT INTO THE IF CONDITION, SELECTIVE MUTE IS TRIGGERED")
            await trigger_action(room_name,False)
    except json.JSONDecodeError as e:
        pass

# @app.get("/logs/{user}/{room}")
# def get_logs(user: str, room: str):
#     key = f"{user}@{room}"
#     logs = log_buffers.get(key, [])
#     return {"logs": logs[-25:]}  # return last 50 lines

@app.get("/logs/{agent_identity}")
def get_logs(agent_identity: str):
    # Find the latest log file for the specified agent_identity
    try:
        # List all files with the given agent_identity prefix
        log_files = [f for f in os.listdir(LOGS_DIR) if f.startswith(agent_identity)]
        
        # If no log files found, raise an HTTP exception
        if not log_files:
            raise HTTPException(status_code=404, detail="Log file not found for the specified agent identity.")
        
        # Sort files by timestamp (assuming the timestamp format in the filename sorts lexically)
        log_files.sort(reverse=True)
        latest_log_file = log_files[0]
        
        # Compute the full path to the log file
        log_file_path = os.path.join(LOGS_DIR, latest_log_file)
        
        # Return the file response
        return FileResponse(log_file_path, media_type='text/plain', filename=f"{agent_identity}_log.txt")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/running-agents")
def list_running_agents():
    return {"agents": list(running_processes.keys())}

@app.post("/stop-agent/{user}/{room}")
def stop_agent(user: str = Path(...), room: str = Path(...)):
    key = f"{user}@{room}"
    process = running_processes.get(key)

    if not process:
        raise HTTPException(status_code=404, detail="No agent is running for that user/room.")

    process.terminate()  # Sends SIGTERM
    try:
        process.wait(timeout=15)  # Wait for graceful shutdown
    except subprocess.TimeoutExpired:
        process.kill()  # Force kill if stuck

    del running_processes[key]
    if key in log_buffers:
        del log_buffers[key]

    return {"status": "stopped", "user": user, "room": room}

@app.post("/stop-all-agents")
def stop_all_agents():
    stopped = []

    for key, process in running_processes.items():
        if isinstance(process, list):
            # If multiple processes per user (not needed here, but safe)
            for p in process:
                if p.poll() is None:
                    p.terminate()
                    stopped.append(f"{key} (multi)")
        else:
            if process.poll() is None:
                process.terminate()
                stopped.append(key)

    running_processes.clear()
    log_buffers.clear()

    return JSONResponse(
        content={"status": "stopped", "agents_stopped": stopped},
        status_code=200
    )

@app.get("/transcript/{room}")
def get_transcript(room: str):
    transcript_path = f"transcripts/{room}.txt"

    return FileResponse(transcript_path)


@app.get("/participants/{room}")
async def get_participants(room: str):
    try:
        lkapi = api.LiveKitAPI()
        room_service = lkapi.room

        response = await room_service.list_participants(
            api.room_service.ListParticipantsRequest(room=room)
        )

        participants = response.participants

        identity_to_tracks = {}

        for participant in participants:
            track_sids = [track.sid for track in participant.tracks]
            identity_to_tracks[participant.identity] = track_sids
        await lkapi.aclose()

        return identity_to_tracks

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch participants: {e}")



# This would give the user "test" in room "my-room" a key:value pair of {group:1} and 
# all other users in room a key:value pair of {group:2} in their metadata



# Api Endpoints

# ENDPOINT 1
# POST /start-interpreting Session for given Room

# Params: {string:room, tuple:language_pair, string:agent_voice}
# Logic: Starts agent sessions, 
#       Deploys one agent per user in room, 
#       Users in given room, would need metadata on the language they prefer,
#       Give specific agent instructions to translate
#       Run selective Muting/Subscription script for 2-way audio 
#       Start transcription for room

# ENDPOINT 2
# GET Logs for specific Agent in room
# Params: {string:room, string:agent_name}

# ENDPOINT 3
# GET Current Transcript from room
# Params: {string:room}
# Returns txt file
