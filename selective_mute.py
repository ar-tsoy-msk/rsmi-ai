from dotenv import load_dotenv
import os
import asyncio
from livekit import api
import json
import time
load_dotenv()



async def update_sub_tracks(room_name:str,human_interpreter):
    print("Trying to update tracks")
    if human_interpreter:
        for i in range(30):
            await asyncio.sleep(1.0)
            try:
                lkapi = api.LiveKitAPI()
                room_service = lkapi.room
                response = await room_service.list_participants(
                    api.room_service.ListParticipantsRequest(room=room_name)
                )

                participants = response.participants


                # 2. Track real users & remove their agents
                users = []
                for participant in participants:
                    metadata = {}
                    if participant.metadata:
                        metadata = json.loads(participant.metadata)

                    # If participant is NOT an interpreter, add to users list
                    if metadata.get("isInterpreter") is False:
                        users.append(participant)

                    # If participant has an assigned agent, remove it from the room
                    if "agent_identity" in metadata:
                        agent_id = metadata["agent_identity"]
                        print(f"Removing agent '{agent_id}' assigned to user '{participant.identity}'...")
                        try:
                            await room_service.remove_participant(
                                api.room_service.RoomParticipantIdentity(
                                    room=room_name,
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
                                room=room_name,
                                identity=participant.identity,
                                metadata=json.dumps(metadata),
                            )
                        )
                        print(f"🗑️ Removed 'agent_identity' key from user '{participant.identity}' metadata")
                    
                # A dictionary of room participant identity and associated track SID
                identity_to_tracks = {}
                response = await room_service.list_participants(
                    api.room_service.ListParticipantsRequest(room=room_name)
                )

                participants = response.participants

                for participant in participants:
                    track_sids = []

                    for track in participant.tracks:
                        track_sids.append(track.sid)

                    identity_to_tracks[participant.identity] = track_sids

                    identity = participant.identity
                    metadata = json.loads(participant.metadata)
                    if "language" in metadata:
                        for track in participant.tracks:
                            sid = track.sid
                            muted = track.muted
                            print(identity,sid,muted)
                        await room_service.mute_published_track(
                            api.room_service.MuteRoomTrackRequest(
                            room = room_name,identity = identity, track_sid = sid, muted = False
                            )
                        )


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
                    print(f"{u1.identity}:{tracks_to_unsub}")
                    await room_service.update_subscriptions(
                        api.room_service.UpdateSubscriptionsRequest(
                            room=room_name,
                            identity=u1.identity,
                            track_sids=tracks_to_unsub,
                            subscribe=False
                        ))
                
                for u2 in group2user:
                    tracks_to_unsub = []
                    for u1 in group1user:
                        tracks_to_unsub.extend(identity_to_tracks[u1.identity])
                    print(f"{u2.identity}:{tracks_to_unsub}")
                    await room_service.update_subscriptions(
                        api.room_service.UpdateSubscriptionsRequest(
                            room=room_name,
                            identity=u2.identity,
                            track_sids=tracks_to_unsub,
                            subscribe=False
                        ))
                    
                    print("Sucessfully selectively muted particpants")
                    break
            except Exception as e:
                print(f"Error during subscription update: {e}")
            finally:
                await lkapi.aclose()
    else:
        for i in range(0,30):
            await asyncio.sleep(1.0)
            try:
                lkapi = api.LiveKitAPI()
                room_service = lkapi.room
                response = await room_service.list_participants(
                    api.room_service.ListParticipantsRequest(room=room_name)
                )

                participants = response.participants

                # Gets a list of all real-person users in call, only users have an agent_identity metadata associated
                users = []
                for participant in participants:
                    if "agent_identity" in participant.metadata:
                        users.append(participant)
                # print(users)
                
                # A dictionary of room participant identity and associated track SID
                identity_to_tracks = {}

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
                group1agent = []

                for u1 in group1user:
                    group1agent.append(json.loads(u1.metadata).get("agent_identity"))

                group2user = users_by_group[language_list[1]]
                group2agent = []
                for u2 in group2user:
                    group2agent.append(json.loads(u2.metadata).get("agent_identity"))

                tracks_to_unsub = []
                for u1 in group1user:
                    tracks_to_unsub = []
                    for u2 in group2user:
                        tracks_to_unsub.extend(identity_to_tracks[u2.identity])
                    for t in group1agent:
                        tracks_to_unsub.extend(identity_to_tracks[t])
                    print(f"{u1.identity}:{tracks_to_unsub}")
                    await room_service.update_subscriptions(
                        api.room_service.UpdateSubscriptionsRequest(
                            room=room_name,
                            identity=u1.identity,
                            track_sids=tracks_to_unsub,
                            subscribe=False
                        ))
                
                for u2 in group2user:
                    tracks_to_unsub = []
                    for u1 in group1user:
                        tracks_to_unsub.extend(identity_to_tracks[u1.identity])
                    for t in group2agent:
                        tracks_to_unsub.extend(identity_to_tracks[t])
                    print(f"{u2.identity}:{tracks_to_unsub}")
                    await room_service.update_subscriptions(
                        api.room_service.UpdateSubscriptionsRequest(
                            room=room_name,
                            identity=u2.identity,
                            track_sids=tracks_to_unsub,
                            subscribe=False
                        ))
                    
                print("Sucessfully selectively muted particpants")
                break
            except Exception as e:
                print(f"Error during subscription update: {e}")
            finally:
                await lkapi.aclose()

