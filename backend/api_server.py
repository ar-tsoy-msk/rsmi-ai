# api_server.py
from fastapi import FastAPI, HTTPException,Request
from pydantic import BaseModel
from agent_launcher import launch_agent_process
from transcriber_launcher import launch_transcriber_agent_process
import threading
from fastapi import Path
import subprocess
import asyncio

from fastapi.responses import FileResponse
from fastapi.responses import JSONResponse, StreamingResponse
from livekit import api 
import os
import json
from dotenv import load_dotenv
import time
from tools import to_english_prompts, to_lang_prompts
import glob
import re
from livekit.plugins import noise_cancellation
from livekit import rtc
import signal
from azure.storage.blob import BlobServiceClient, StandardBlobTier
from azure.core.exceptions import ResourceExistsError
import io
from room_cache import RoomInterpreterCache
load_dotenv()

app = FastAPI()
cache = RoomInterpreterCache() 
log_buffers = {}

# Needed for /start-interpreting/ endpoint whenever new user joins a room 
class AgentLaunchRequest(BaseModel):
    room: str
    agent_voice: str

# Needed for /swap-tracks/ endpoint whenever human interpreter clicks manual toggle button
class SwapTrackRequest(BaseModel):
    room:str
    language:str

class InterruptSessionsRequest(BaseModel):
    room:str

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


room_monitors = {}

# async def cleanup_room_processes(room_name: str):
#     for key, process in list(running_processes.items()):
#         print(key)
#         if f"@{room_name}" in key or key.endswith(room_name):
#             if process.poll() is None:
#                 print(f"[CLEANUP] Terminating process {key}")
#                 process.terminate()
#                 try:
#                     process.wait(timeout=2)
#                 except Exception:
#                     process.kill()
#             del running_processes[key]

#     print(f"[CLEANUP] ✅ All processes cleaned for room '{room_name}'")


async def stop_egress_recording(lkapi,egressID:str):
    try:
        # Stop the ongoing recording
        resp = await lkapi.egress.stop_egress(api.StopEgressRequest(egress_id=egressID))
        print(f"🛑 Egress {egressID} stopped.")
        return {"status": "stopped", "egress_id": egressID, "details": resp.status.name}
    except Exception as e:
        print(f"⚠️ Error stopping egress {egressID}: {e}")
        return {"status": "error", "detail": str(e)}


async def add_transcript_to_cloud(room_name: str):
    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    if not connection_string:
        raise HTTPException(status_code=500, detail="Azure connection string not found.")

    blob_service_client = BlobServiceClient.from_connection_string(connection_string)
    container_name = "transcripts"

    # Ensure container exists
    container_client = blob_service_client.get_container_client(container_name)
    if not container_client.exists():
        container_client.create_container()
        print(f"✅ Created container '{container_name}'")

    transcript_path = f"transcripts/{room_name}.txt"

    if not os.path.exists(transcript_path):
        raise HTTPException(status_code=404, detail=f"Transcript '{room_name}.txt' not found.")

    # Upload the transcript file
    try:
        with open(transcript_path, "rb") as data:
            container_client.upload_blob(
                name=f"{room_name}.txt",
                data=data,
                overwrite=True,
                standard_blob_tier=StandardBlobTier.COOL
            )
        print(f"📤 Uploaded transcript '{room_name}.txt' to Azure Blob Storage.")
        return {"message": f"Transcript '{room_name}.txt' uploaded successfully."}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Azure upload failed: {e}")



async def monitor_room_lifecycle(room_name: str):
    """Polls LiveKit Cloud every 10s and uploads transcripts/stops recording when room is closed."""
    print(f"[MONITOR] Started for room '{room_name}'")
    
    # Introduce lkapi outside the loop
    lkapi = api.LiveKitAPI()
    
    try:
        while True:
            await asyncio.sleep(10)

            try:
                resp = await lkapi.room.list_rooms(api.room_service.ListRoomsRequest())
                active_rooms = [r.name for r in resp.rooms]
                
                if room_name not in active_rooms:
                    print(f"[MONITOR] Room '{room_name}' closed → running cleanup.")
                    try:
                        await add_transcript_to_cloud(room_name)
                    except Exception as e:
                        print(f"[MONITOR] Upload failed: {e}")
                        # Get the egressID from room metadata 
                        
                    # Code used to stop egress recording
                    # room_service = lkapi.room
                    # room_response = await room_service.list_rooms(
                    # api.room_service.ListRoomsRequest(names=[room_name])
                    # )
                    # raw_metadata = room_response.rooms[0].metadata
                    # room_metadata = json.loads(raw_metadata)
                    # print("Room Egress ID",room_metadata['egress'])
                    
                    # await stop_egress_recording(lkapi,room_metadata['egress'])

                    break
            except Exception as e:
                print(f"[MONITOR] Error checking room '{room_name}': {e}")
    finally:
        await lkapi.aclose()

    # Remove the monitor from registry
    room_monitors.pop(room_name, None)
    print(f"[MONITOR] Stopped for room '{room_name}'")


@app.post("/start-interpreting/")
async def launch_agents(req: AgentLaunchRequest):
    from selective_mute import update_sub_tracks
    """
    Called everytime new user joins a session, determines what needs to be done depending on room state

    Starts Interpreter Agents
    Starts Transcription Agent
    Creates Room Monitor
    """
    
    # Since we are updating the room metadata for each successfully released agent for a language group, we can just check the room metadata lang group
    lkapi = api.LiveKitAPI()
    room_service = lkapi.room

    #Manual sleep to make sure we get the latest information from the api server, sometimes the response would not give latest info
    await asyncio.sleep(1) 
    response = await room_service.list_participants(
    api.room_service.ListParticipantsRequest(room=req.room) )
    
    participants = response.participants
    num_participants = len(participants)
    print(num_participants)


    # Get info if there is a partcipant that is a human interpreter, if so we stop the current agent processes
    contains_interpreter = False
    human_interpreter = ""
    temp_lang = ""

    language_set = set()
    for p in participants:
        if "language" in p.metadata:
            language_set.add(json.loads(p.metadata).get("language"))
        if "role" in p.metadata:
            role = json.loads(p.metadata).get("role")
            if role == "interpreter":
                contains_interpreter = True
                human_interpreter = p.identity.split("__")[0]
                temp_lang = json.loads(p.metadata).get("language")

    for p in participants:
        print(p.identity)
        print(p.metadata)
    #Have a local database interpreter.db that is used to store who the human interpreter is in the room, since we need to access it many times
    if contains_interpreter:
        print(f"Database is updated with the room and interpreter!{req.room},{human_interpreter},{temp_lang}")
        cache.store_interpreter(
            room=req.room,
            interpreter_identity=human_interpreter,
            lang='en',              
            int_sub_lang='en'       
        )

        row = cache.get_room_data(req.room)

        if cache.room_exists(req.room):
            interpreter = cache.get_interpreter_identity(req.room)
            lang = cache.get_lang(req.room)
            int_sub_lang = cache.get_int_sub_lang(req.room)

        if row:
            print(f"Info Verification: Room: {req.room}, Interpreter: {interpreter}, Language: {lang}, Interpreter Subscribed Lang Group:{int_sub_lang}")
        else:
            print("No interpreter found for that room.")
        
        await update_sub_tracks(req.room,p)
    else:
        # Only release the agents if there is more than 1 human user in the room and if there is 2 language groups currently in the room
        if num_participants > 1 and len(language_set) == 2:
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
                        
                        # Once participant language metadata is found, check room metadata if there is already agent for the language
                        try:
                            room_response = await room_service.list_rooms(
                                api.room_service.ListRoomsRequest(names=[req.room])
                            )
                            if not room_response.rooms:
                                raise ValueError(f"No room found with name: {req.room}")
                            raw_metadata = room_response.rooms[0].metadata or "{}"
                            room_metadata = json.loads(raw_metadata)
                        except Exception as e:
                            print(f"[WARN] Could not read room metadata, initializing empty. Details: {e}")
                            room_metadata = {}
                        
                        if room_metadata.get(user_lang) is None:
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
                                    user_lang,
                                    language
                                )

                                print(f"Launched agent process: {agent_identity}")

                                print(f"Set Room metadata for AI to True")
                                room_metadata["AI"] = True
                            except Exception as e:
                                print(f"[ERROR] Failed to launch agent for {identity}: {e}")
                                continue
                            
                            # await asyncio.sleep(2)
                            if process.poll() is not None:
                                print(f"[ERROR] Agent {agent_identity} exited early with code {process.returncode}")

                            running_processes[key] = process
                            log_buffers[key] = []  # Initialize log buffer
                            launched_agents.append(agent_identity)

                            # update room metadata, the value of metadata language metadata is the identity of the agent
                            room_metadata[user_lang] = agent_identity
                            

                            
                            # Launch async method to watch for certain line to trigger selective muting
                            asyncio.create_task(watch_log_file(log_file_path, update_sub_tracks, req.room))

                        # Launch async method to catch for transcription line to trigger the muting switch
                            await room_service.update_room_metadata(
                                api.room_service.UpdateRoomMetadataRequest(
                                    room=req.room,
                                    metadata=json.dumps(room_metadata)
                                )
                            )
                            print("Updated room metadata after updating")
                            room_response = await room_service.list_rooms(
                                api.room_service.ListRoomsRequest(names=[req.room])
                            )
                            room_metadata = json.loads(room_response.rooms[0].metadata or "{}")
                            print(room_metadata)
                        else: #If in this else statement then there already exists an agent for this language group in the room, so associate user with this agent identity
                            # metadata["agent_identity"] = room_metadata.get(user_lang)
                            # await lkapi.room.update_participant(api.UpdateParticipantRequest(
                            #     room=req.room,
                            #     identity=identity,
                            #     metadata=json.dumps(metadata),
                            #     ))
                            
                            # response = await room_service.list_participants(
                            #     api.room_service.ListParticipantsRequest(room=req.room)
                            #     )
                            # await asyncio.sleep(1) 
                            # for participant in response.participants:
                            #     print(f"for {participant.identity}")
                            #     temp = json.loads(participant.metadata)
                                
                            #     for i in temp:
                            #         print(i)
                            for p in participants:
                                print(p.identity)
                                print(p.metadata)

                            await update_sub_tracks(req.room,False)


                # ---------Release Transcriber logic -----------
                print("Trying to start transcriber agent now")

                # Need a checker to make sure the room does not already have a transcriber released


                
                # Try reading the room metadata first
                room_response = await room_service.list_rooms(
                    api.room_service.ListRoomsRequest(names=[req.room])
                )

                if not room_response.rooms:
                    raise ValueError(f"No room found with name: {req.room}")

                raw_metadata = room_response.rooms[0].metadata
                room_metadata = json.loads(raw_metadata or "{}")

        
                # starts and deploys a transcriber in the room only if there isnt
                if "transcriber" not in room_metadata:
                    print("in")
                    key = f"transcriber@{req.room}"
                    transcriber_agent_identity = f"{req.room}-transcriber"
                    transcriber_process  = launch_transcriber_agent_process(
                        req.room,
                        transcriber_agent_identity,
                        user_lang
                    )
        

                    running_processes[key] = transcriber_process
                    log_buffers[key] = []  # Initialize log buffer
                    launched_agents.append(transcriber_agent_identity)
                    print("Sucessfully launches transcriber")
                    room_metadata["transcriber"] = transcriber_agent_identity

                    # Update the room metadata to show there is a transcriber
                    await room_service.update_room_metadata(
                        api.room_service.UpdateRoomMetadataRequest(
                            room=req.room,
                            metadata=json.dumps(room_metadata)
                        )
                    )
                    ## End of transcriber logic
                else:
                    print("There already is a transcriber agent in the room")

                    # ---------Release Transcriber logic -----------
                print("Trying to start egress now")
                # From here we know that this room exist and there is some associated metadata, the transcriber

                # Need to call the updated room metadata here
                room_response = await room_service.list_rooms(
                    api.room_service.ListRoomsRequest(names=[req.room])
                )

                if not room_response.rooms:
                    raise ValueError(f"No room found with name: {req.room}")

                raw_metadata = room_response.rooms[0].metadata
                room_metadata = json.loads(raw_metadata)

                # Need to change implementation of egress recording once local deployment of livekit is setup
                # Need to check if there is a started egress recording for the associated room metadata
                
                # if "egress" not in room_metadata:
                #     # Start the egress recording

                #     # Build the Egress request using AzureBlobUpload

                #     # ensure the folder exists
                #     recordings_dir = "/recordings"
                #     os.makedirs(recordings_dir, exist_ok=True)
                #     filename = f"{req.room}"
                #     output_path = os.path.join(recordings_dir, f"{filename}.OGG")

                #     file_output = api.EncodedFileOutput(
                #         filepath = output_path,
                #         # file_type=api.EncodedFileType.OGG     
                #         azure=lkapi.egress.AzureBlobUpload(
                #             account_name=os.getenv("AZURE_STORAGE_ACCOUNT_NAME"),
                #             account_key=os.getenv("AZURE_STORAGE_ACCOUNT_KEY"),
                #             container_name=os.getenv("AZURE_STORAGE_CONTAINER", "recordings"),
                #             filename=filename,  # what the file will be named in your blob container
                #         ),
                #     )                  
                    # egress_req = api.RoomCompositeEgressRequest(
                    #     room_name = req.room,
                    #     audio_only = True,
                    #     file_outputs=[file_output],
                    # )
                    # print(
                    #     os.getenv("AZURE_STORAGE_ACCOUNT_NAME"),
                    #     os.getenv("AZURE_STORAGE_ACCOUNT_KEY")
                    # )

                    # egress_resp = await lkapi.egress.start_room_composite_egress(
                    #     # api.egress.StartRoomCompositeEgress(
                    #     #     room_name = req.room,
                    #     #     audio_only = True,
                    #     #     file_outputs=[file_output],
                    #     # )
                    #     egress_req
                    #     )
                    # print("Started egress:", egress_resp.egress_id)

                    # # Update the metadata
                    # room_metadata["egress"] = egress_resp.egress_id
                    # await room_service.update_room_metadata(
                    #     api.room_service.UpdateRoomMetadataRequest(
                    #         room=req.room,
                    #         metadata=json.dumps(room_metadata)
                    #     )
                    # )
                
                # Checking for room monitor
                if req.room not in room_monitors:
                    print(f"[MONITOR] Creating monitor for room '{req.room}'")
                    monitor_task = asyncio.create_task(monitor_room_lifecycle(req.room))
                    room_monitors[req.room] = monitor_task
                else:
                    print(f"[MONITOR] Already monitoring room '{req.room}' — skipping duplicate.")


                return {
                    "status": "launching",
                    "agents": launched_agents,
                    "room": req.room,
                    # "voice": agent_voice
                }
            except Exception as e:
                raise HTTPException(status_code=500, detail=e)

        await lkapi.aclose()


async def watch_log_file(log_file_path, trigger_action, room_name):
    """
    Used to monitor log file to know when to trigger selective mute function
    """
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
    """
    Calls the function when correct log line is seen
    """
    try:
        # Strip ANSI color codes
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        clean_line = ansi_escape.sub('', log_line)
        if "VAD is not set" in clean_line:
            print("GOT INTO THE IF CONDITION, SELECTIVE MUTE IS TRIGGERED")
            await trigger_action(room_name,False)
    except json.JSONDecodeError as e:
        pass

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

    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")

    container_name = "transcripts"
    
    try:
        # Connect to Azure Blob Storage
        blob_service_client = BlobServiceClient.from_connection_string(connection_string)
        blob_client = blob_service_client.get_blob_client(container=container_name, blob=f"{room}.txt")

        # Download the blob into memory
        stream = io.BytesIO()
        blob_data = blob_client.download_blob()
        blob_data.readinto(stream)
        stream.seek(0)

        # Return as a streaming response (directly to client)
        return StreamingResponse(
            stream,
            media_type="text/plain",
            headers={"Content-Disposition": f"inline; filename={room}.txt"}
        )
    
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

# POST /swap-tracks/ 
# Params: {string:room, string:language} 
# Logic: Swaps the audio track for human interpreter 
    # room:str
    # language:str


@app.post("/swap-tracks/")
async def change_tracks(req:SwapTrackRequest):
    """
    This will be used to change which users will be able to hear the interpreter, and also which user the Human intepreter is able to hear

    Current audio setup

    When Human Intepreter toggle to English,
    They will be speaking to the English Language Group and Listening to the Non-English Group

    When Human Interpreter toggle to Non-English Language
    They will be speaking to the Non-English Group and listening to English Group. 

    This allow for RSMI to be conducted
    """
    lkapi = api.LiveKitAPI()
    room_service = lkapi.room
    response = await room_service.list_participants(
    api.room_service.ListParticipantsRequest(room=req.room) )
    participants = response.participants
    interpreter = []
    language_set = set()
    users_by_group =  {}
    int_track = []
    for p in participants:
        if p.metadata:
            metadata = json.loads(p.metadata)
            language = metadata.get("language")
            language_set.add(language)
            if language not in users_by_group:
                users_by_group[language] = []
            users_by_group[language].append(p)
            
            if "role" in p.metadata:
                role = json.loads(p.metadata).get("role")
                if role == "interpreter":
                    interpreter.append(p)
            # if metadata.get("isInterpreter") is True:
            #     interpreter.append(p)

    # convert language set to list -> always assumed to be of size 2
    language_list = list(language_set)

    for i in interpreter:
        int_id = i.identity
        for track in i.tracks:
            int_track.append(track.sid) 
    group1user = users_by_group[language_list[0]]
    group2user = users_by_group[language_list[1]]

    print("Interpreter Track: ",int_track)

    # For all users in correct lang group, subscribe to intepreter track
    if req.language == language_list[0]:
        print("API IS CALLLED WITH LANG:",req.language)
        for u1 in group1user:
            if u1.identity != int_id:
                print(u1.identity)
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                        room=req.room,
                        identity=u1.identity,
                        track_sids=int_track,
                        subscribe=True
                    ))
        for u2 in group2user:
            if u2.identity != int_id:
                print(u2.identity)
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                        room=req.room,
                        identity=u2.identity,
                        track_sids=int_track,
                        subscribe=False
                    ))   
        print(language_list[0],"group is now listening to interpreter")
        print(language_list[1],"group is now NOT listening to interpreter")


    elif req.language == language_list[1]:
        print("API IS CALLLED WITH LANG:",req.language)
        for u1 in group1user:
            if u1.identity != int_id:
                print(u1.identity)
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                        room=req.room,
                        identity=u1.identity,
                        track_sids=int_track,
                        subscribe=False
                    ))
        for u2 in group2user:
            if u2.identity != int_id:
                print(u2.identity)
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                        room=req.room,
                        identity=u2.identity,
                        track_sids=int_track,
                        subscribe=True
                    ))
        print(language_list[1],"group is now listening to interpreter")
        print(language_list[0],"group is now NOT listening to interpreter") 
            
    # Update Interpreter language metadata to show this change
    metadata = json.loads(interpreter[0].metadata)
    metadata["language"] = req.language
    await room_service.update_participant(
        api.UpdateParticipantRequest(
            room=req.room,
            identity=interpreter[0].identity,
            metadata=json.dumps(metadata),
        )
    )



    cache.update_lang(req.room, req.language)                    # Updates & resets TTL

            # Now Change which microphone the Interpreter is listening to 
        # Function 
        
        # Changes the language speaker that the interpreter is listening to

        # Needs to subscribe to lang group (first speaker)

        # Needs to unsub from other lang group users

    response = await room_service.list_participants(
        api.room_service.ListParticipantsRequest(room=req.room)
    )
    interpter_id = ""

    participants = response.participants
    users = []
    for participant in participants:
        if "role" in participant.metadata:
            if json.loads(participant.metadata).get("role") != "interpreter":
                users.append(participant)
            elif json.loads(participant.metadata).get("role") == "interpreter":
                interpter_id = participant.identity

    identity_to_tracks = {}
    response = await room_service.list_participants(
        api.room_service.ListParticipantsRequest(room=req.room)
    )
    participants = response.participants

    for participant in participants:
        track_sids = []

        for track in participant.tracks:
            track_sids.append(track.sid)

        identity_to_tracks[participant.identity] = track_sids

    # language Set
    languages = set()

    # Group users by their metadata group

    users_by_group =  {}

    for user in users:      
        metadata = json.loads(user.metadata)
        language = metadata.get("language")
        if language:
            languages.add(metadata.get("language"))
            if language not in users_by_group:
                users_by_group[language] = []
            users_by_group[language].append(user)

    # convert language set to list -> always assumed to be of size 2
    language_list = list(languages)
    # Go through every user and their group and unsubsribe from other group users, also unsubcribe to own group agents
    group1user = users_by_group[language_list[0]]
    group2user = users_by_group[language_list[1]]
    listen_lang_flag = 0
    tracks_to_unsub = []
    tracks_to_sub = []
    if language_list[0] == req.language:
        listen_lang_flag = 0
        for i in range(len(group2user)):
            if i == 0:
                tracks_to_sub.extend(identity_to_tracks[group2user[i].identity])
            else:
                tracks_to_unsub.extend(identity_to_tracks[group2user[i].identity])
        for i in range(len(group1user)):
            tracks_to_unsub.extend(identity_to_tracks[group1user[i].identity])
    elif language_list[1] == req.language:
        listen_lang_flag = 1
        for i in range(len(group1user)):
            if i == 0:
                tracks_to_sub.extend(identity_to_tracks[group1user[i].identity])
            else:
                tracks_to_unsub.extend(identity_to_tracks[group1user[i].identity])
        for i in range(len(group2user)):
            tracks_to_unsub.extend(identity_to_tracks[group2user[i].identity])      

    await room_service.update_subscriptions(
            api.room_service.UpdateSubscriptionsRequest(
            room=req.room,
            identity=interpter_id,
            track_sids = tracks_to_unsub,
            subscribe=False
            ))
    await room_service.update_subscriptions(
            api.room_service.UpdateSubscriptionsRequest(
            room=req.room,
            identity=interpter_id,
            track_sids = tracks_to_sub,
            subscribe=True
            ))
    print("Interpreter changed tracked subscribed")
    print(f"Subscribed to tracks {tracks_to_sub}")
    print(f"Unsubscribed to tracks {tracks_to_unsub}")

    if listen_lang_flag == 0:
        cache.update_int_sub_lang(req.room, language_list[1])
        print(f"Updated cache, Interpreter now listening to {language_list[1]} group.")
    elif listen_lang_flag == 1:
        cache.update_int_sub_lang(req.room, language_list[0])
        print(f"Updated cache, Interpreter now listening to {language_list[0]} group.")



    await lkapi.aclose()

    
    return (
        f"{req.language} users subscribed to Intepreter!"
        f"Interpreter now listening to NOT {req.language} users."
    )




@app.get("/participants/{room}/{lang}")
async def get_participants_lang(room:str,lang:str):
    lst = list()
    lkapi = api.LiveKitAPI()
    room_service = lkapi.room
    response = await room_service.list_participants(
        api.room_service.ListParticipantsRequest(room=room)
    )
    participants = response.participants

    for p in participants:
        if p.metadata:
            metadata = json.loads(p.metadata)
            language = metadata.get("language")
            if lang == language:
                lst.append(p.identity)
    return lst
    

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



# This endpoint will be used if there is AI Interpreting currently on in the session
# Calling this will end the AI interpreting, by kicking out the agents and enable the Human Intpreter to do RSMI

@app.post("/interrupt-session/")
async def human_int_interrupt(req:InterruptSessionsRequest):
    from selective_mute import swap_tracks, human_int_sub_swap
    import traceback
    print(f"Human Interpreter stopped AI Session, Moving to human RSMI")

    try:
        lkapi = api.LiveKitAPI()
        room_service = lkapi.room

        room_response = await room_service.list_rooms(
        api.room_service.ListRoomsRequest(names=[req.room])
        )

        if not room_response.rooms:
            raise ValueError(f"No room found with name: {req.room}")

        raw_metadata = room_response.rooms[0].metadata
        room_metadata = json.loads(raw_metadata)
        room_metadata["AI"] = False
        await room_service.update_room_metadata(
            api.room_service.UpdateRoomMetadataRequest(
                room=req.room,
                metadata=json.dumps(room_metadata)
            )
        )

        response = await room_service.list_participants(
            api.room_service.ListParticipantsRequest(room=req.room)
        )

        participants = response.participants


        # 2. Track real users & remove their agents
        users = []
        for participant in participants:
            metadata = {}
            if participant.metadata:
                metadata = json.loads(participant.metadata)

            # If participant is NOT an interpreter, add to users list
            # if metadata.get("isInterpreter") is False:
            #     users.append(participant)

            if "role" in metadata:
                role = metadata.get("role")
                if role != "interpreter":
                    users.append(participant)
            # If participant has an assigned agent, remove it from the room
            if "agent_identity" in metadata:
                agent_id = metadata["agent_identity"]
                print(f"Removing agent '{agent_id}' assigned to user '{participant.identity}'...")
                try:
                    await room_service.remove_participant(
                        api.room_service.RoomParticipantIdentity(
                            room=req.room,
                            identity=agent_id
                        )
                    )
                    print(f"✅ Successfully removed agent '{agent_id}'")
                except Exception as e:
                    print(f"❌ Failed to remove agent '{agent_id}': {e}")

                # Clean up metadata for this participant (remove agent_identity key)
                metadata.pop("agent_identity", None)
                await room_service.update_participant(
                    api.UpdateParticipantRequest(
                        room=req.room,
                        identity=participant.identity,
                        metadata=json.dumps(metadata),
                    )
                )
                print(f"🗑️ Removed 'agent_identity' key from user '{participant.identity}' metadata")
        #Extra precaution to make sure all interpreter agents are removed 
        response = await room_service.list_participants(
            api.room_service.ListParticipantsRequest(room=req.room)
        )
                
       
        participants = response.participants

        # 1. ONLY remove agents that have published tracks (not transcribers)
        agents_removed = []
        for participant in participants:
            metadata = {}
            if participant.metadata:
                metadata = json.loads(participant.metadata)
            
            # Check if participant is an agent (role == "agent" or isAgent == True)
            is_agent = (
                metadata.get("role") == "agent" or 
                metadata.get("isAgent") is True
            )
            
            # Check if participant has published any tracks
            has_published_tracks = len(participant.tracks) > 0
            
            # ONLY remove if BOTH conditions are true
            if is_agent and has_published_tracks:
                print(f"🎯 Found agent with published tracks: '{participant.identity}' ({len(participant.tracks)} track(s))")
                try:
                    await room_service.remove_participant(
                        api.room_service.RoomParticipantIdentity(
                            room=req.room,
                            identity=participant.identity
                        )
                    )
                    agents_removed.append(participant.identity)
                    print(f"✅ Successfully removed agent '{participant.identity}'")
                except Exception as e:
                    print(f"❌ Failed to remove agent '{participant.identity}': {e}")
            elif is_agent and not has_published_tracks:
                print(f"ℹ️ Keeping agent '{participant.identity}' (no published tracks - likely transcriber)")

            
        # A dictionary of room participant identity and associated track SID
        identity_to_tracks = {}
        response = await room_service.list_participants(
            api.room_service.ListParticipantsRequest(room=req.room)
        )
        participants = response.participants

        for participant in participants:
            track_sids = []

            for track in participant.tracks:
                track_sids.append(track.sid)

            identity_to_tracks[participant.identity] = track_sids



        # print(identity_to_tracks)
        # language Set
        languages = set()

        # Group users by their metadata group

        users_by_group =  {}

        for user in users:      
            metadata = json.loads(user.metadata)
            language = metadata.get("language")
            if language:
                languages.add(metadata.get("language"))
                if language not in users_by_group:
                    users_by_group[language] = []
                users_by_group[language].append(user)

        # convert language set to list -> always assumed to be of size 2
        language_list = list(languages)
        # Go through every user and their group and unsubsribe from other group users, also unsubcribe to own group agents
        group1user = users_by_group[language_list[0]]


        group2user = users_by_group[language_list[1]]
        

        tracks_to_unsub = []
        for u1 in group1user:
            tracks_to_unsub = []
            for u2 in group2user:
                tracks_to_unsub.extend(identity_to_tracks[u2.identity])
            for u11 in group1user:
                if u11.identity != u1.identity:
                    tracks_to_unsub.extend(identity_to_tracks[u11.identity])

            print(f"{u1.identity}:{tracks_to_unsub}")
            await room_service.update_subscriptions(
                api.room_service.UpdateSubscriptionsRequest(
                    room=req.room,
                    identity=u1.identity,
                    track_sids=tracks_to_unsub,
                    subscribe=False
                ))
        
        for u2 in group2user:
            tracks_to_unsub = []
            for u1 in group1user:
                tracks_to_unsub.extend(identity_to_tracks[u1.identity])

            for u22 in group2user:
                if u22.identity != u2.identity:
                    tracks_to_unsub.extend(identity_to_tracks[u22.identity])

            print(f"{u2.identity}:{tracks_to_unsub}")
            await room_service.update_subscriptions(
                api.room_service.UpdateSubscriptionsRequest(
                    room=req.room,
                    identity=u2.identity,
                    track_sids=tracks_to_unsub,
                    subscribe=False
                ))
            
            print("Sucessfully selectively muted particpants")
        
        await swap_tracks(req.room,'en', "No line, Initial")
        # await human_int_sub_swap(req.room, 'en')

        # Also add update int sub track method here once
        await lkapi.aclose()
        # break
    except Exception as e:
        print(f"Error during subscription update:")
        traceback.print_exc()
    finally:
        await lkapi.aclose()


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
