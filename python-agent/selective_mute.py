from dotenv import load_dotenv
import os
import asyncio
from livekit import api
import json
import time
env_path = os.path.join(os.path.dirname(__file__), '../.env.local')
load_dotenv(dotenv_path=env_path)


async def update_sub_tracks(room_name):
    lkapi = api.LiveKitAPI()
    room_service = lkapi.room
    response = await room_service.list_participants(
        api.room_service.ListParticipantsRequest(room=room_name)
    )

    participants = response.participants
    
    # A dictionary of room participant identity and associated track SID
    identity_to_tracks = {}

    for participant in participants:
        track_sids = []

        for track in participant.tracks:
            track_sids.append(track.sid)

        identity_to_tracks[participant.identity] = track_sids

    # Find all users
    users = []

    for participant in participants:
        if "agent_identity" in participant.metadata:
            users.append(participant)

    # Find all agents
    agents = []

    for participant in participants:
        if "agent_identity" not in participant.metadata:
            agents.append(participant.identity)


    # need to mute the agent who is listening
    for user in users:
        listening_agent = json.loads(user.metadata).get("agent_identity")
        await room_service.update_subscriptions(
            api.room_service.UpdateSubscriptionsRequest(
                room=room_name,
                identity=user.identity,
                track_sids=identity_to_tracks[listening_agent],
                subscribe=False
            )
        )

    # need to mute the other user

    for user in users:
        for other in users:
            if user.identity != other.identity:
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                        room=room_name,
                        identity=user.identity,
                        track_sids=identity_to_tracks[other.identity],
                        subscribe=False
                    )
                )
    
    # Currently this code only works for 2 person call,
    # passing infomation via metadata and only subscribing to selective individuals (Other Persons Agent) and unsubscribing to (Listening agent and other user)
    # Since default for rooms is to autosubscribe to all tracks, what we need to do is selectly unsubscribe

    # In the future when scaling up would need to be based on metadata, and diving the users into 2 groups of languages
    # 
    # Also need to look into realtime agents and handling errors and redeploying when needed
    # Can be a bit finicky, such as reply-timeouts, not getting the expected inputs

    # Also need to work on the VAD, look into manually confugring VAD plugin documentation on livekit

    await lkapi.aclose()



asyncio.run(update_sub_tracks("my-room"))
# async def check():
#     lkapi = api.LiveKitAPI()
#     room_service = lkapi.room
#     response =await room_service.list_participants(
#         api.room_service.ListParticipantsRequest(room="my-room")
#     )
#     await lkapi.aclose() 
#     return(response)

# p  = asyncio.run(check())
# print(p)