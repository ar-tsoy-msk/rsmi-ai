# api_server.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from launcher import launch_agent_process
import threading
from fastapi import Path
import subprocess
import asyncio
from selective_mute import update_sub_tracks
from fastapi.responses import FileResponse
from fastapi.responses import JSONResponse
from livekit import api
import os
from dotenv import load_dotenv
env_path = os.path.join(os.path.dirname(__file__), '../.env.local')
load_dotenv(dotenv_path=env_path)
app = FastAPI()
log_buffers = {}


class AgentLaunchRequest(BaseModel):
    room: str
    agent_voice: str
    language_pair: str

running_processes = {}

@app.post("/start-interpreting/")
async def launch_agents(req: AgentLaunchRequest):
    try:
        # 1. Get all participants in the room
        lkapi = api.LiveKitAPI()
        room_service = lkapi.room
        response = await room_service.list_participants(
            api.room_service.ListParticipantsRequest(room=req.room)
        )
        participants = response.participants

        launched_agents = []

        # 2. Loop through participants and assign agents
        for participant in participants:
            identity = participant.identity
            print(identity)

            # Skip if it's an agent (basic check)
            if "-agent" in identity:
                continue

            # Extract base user ID (before "__")
            base_user = identity.split("__")[0]
            key = f"{base_user}@{req.room}"

            if key in running_processes:
                continue  # Already launched

            # 3. Launch one agent for this user
            agent_identity = f"{base_user}-agent"
            process = launch_agent_process(
                base_user,
                req.room,
                req.agent_voice,
                req.language_pair
            )
            running_processes[key] = process
            log_buffers[key] = []
            launched_agents.append(agent_identity)

            def read_logs(p=process, agent_id=agent_identity, ukey=key):
                try:
                    for line in p.stdout:
                        if line:
                            log_buffers[ukey].append(f"[{agent_id}] {line.strip()}")
                except Exception as e:
                    log_buffers[ukey].append(f"[{agent_id} log error] {e}")

            threading.Thread(target=read_logs, daemon=True).start()

        # 4. Run track subscription update
        async def delayed_update():
            await asyncio.sleep(15)
            await update_sub_tracks(req.room)

        asyncio.create_task(delayed_update())

        return {
            "status": "launching",
            "agents": launched_agents,
            "room": req.room,
            "voice": req.agent_voice,
            "language_pair": req.language_pair
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to launch agents: {e}")



@app.get("/logs/{user}/{room}")
def get_logs(user: str, room: str):
    key = f"{user}@{room}"
    logs = log_buffers.get(key, [])
    return {"logs": logs[-50:]}  # return last 50 lines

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
    # if not transcript_path.exists():
    #     raise HTTPException(status_code=404, detail="Transcript not found.")
    
    return FileResponse(str(transcript_path), media_type="text/plain", filename=f"{room}-transcript.txt")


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

# Api Endpoints

# ENDPOINT 1
# POST /start-interpreting Session for given Room

# Params: {string:room, tuple:language_pair, string:agent_voice}
# Logic: Starts agent sessions, 
#       Deploys agents to given room, 
#       Users in given room, would need metadata on the language they prefer,
#       Give specific agent instructions to translate
#       Run selective Muting/Subscription script for 2-way audio 
#       Start transcription for room

# Concerns: Is too much being done here?
#           Currently Agents are only subscribed to one user at a time, 
#           using RoomIO via Livekit, will look into multi-user subscription
#           


# ENDPOINT 2
# GET Logs for specific Agent in room
# Params: {string:room, string:agent_name}

# ENDPOINT 3
# GET Current Transcript from room
# Params: {string:room}
# Returns txt file
# Logic:

# Would endpoints that get/update partipcant and room info be useful?
# 
