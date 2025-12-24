from dotenv import load_dotenv
import os
import asyncio
from livekit import api
import json
import time
load_dotenv()
from livekit import rtc
from livekit.plugins import noise_cancellation
import traceback
from livekit.api import UpdateParticipantRequest, ParticipantPermission
from api_server import cache

async def update_sub_tracks(room_name:str,human_interpreter):
    """
    Livekit 
    Subscribing to tracks - get user to subscribe to given 


     Method called whenever a new user joins
     Function: Depending on the state of the session, updates the audio tracks that each user is subscribed to 

     3 different scenarios
        -Human Interpreter in room with AI Interpreting Ongoing
            Intended Result: Human interpreter should be able to hear entire session and be able to act as Quality Check of AI Interpretation 

        -Human Interpreter in room with NO AI Interpreting Ongoing
            Intended Result: Enable room to allow for Remote Simulateous Medical Interpreting with Human Interpreter

        -No Human Interpreter in room, with AI Interpreting
            Intended Result: Doctor/Caregiver/Patient should be able to communicate with each other via AI Interpretation
    

    """
    print("Trying to update tracks")
    if human_interpreter:
            
        #Need to add checker to see what is the current state of interpreting being used
        # If AI interpreting is being used then no change
        
        #  If AI interpreting is NOT being used, then need to run the code to correctly subscribe to tracks in room    
        await asyncio.sleep(1.0)
        try:
            lkapi = api.LiveKitAPI()
            room_service = lkapi.room
            room_response = await room_service.list_rooms(
            api.room_service.ListRoomsRequest(names=[room_name])
            )

            if not room_response.rooms:
                raise ValueError(f"No room found with name: {room_name}")

            raw_metadata = room_response.rooms[0].metadata or '{}'
            room_metadata = json.loads(raw_metadata)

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

        finally:
            await lkapi.aclose()

        if not room_metadata.get("AI"):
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
                            room=room_name,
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
                            room=room_name,
                            identity=u2.identity,
                            track_sids=tracks_to_unsub,
                            subscribe=False
                        ))
                    
                    print("Sucessfully selectively muted particpants")
                # for user in users:
                #     for track_publication in user.tracks:
                #             print(track_publication)
                #         # Check if track exists, is audio, and is subscribed
                #             try:
                #                 stream = rtc.AudioStream.from_track(
                #                     track=track_publication.sid,
                #                     noise_cancellation=noise_cancellation.BVC(),
                #                 )
                #                 print(f"Applied noise cancellation to {participant.identity}")
                #                 # Process the stream as needed
                                
                #             except Exception as e:
                #                 print(f"Error applying noise cancellation to {participant.identity}: {e}")
                    
                    # Maybe there should be a call here to swap it intiailly, currentlty the muting is only between
                    # two language groups
                    # Need an initial call to have the interpreters be 
                
                await swap_tracks(room_name,'en', "No line, Initial")
                
                # await human_int_sub_swap(room_name, 'en') #Old method, swap_tracks now combined with human_int_sub_swap
                await lkapi.aclose()
                # break
            except Exception as e:
                print(f"Error during subscription update:")
                traceback.print_exc()
            finally:
                await lkapi.aclose()
        elif room_metadata["AI"] == True:
            try:
                lkapi = api.LiveKitAPI()
                room_service = lkapi.room
                identity_to_sub = []

                users = []
                for participant in participants:
                    metadata = {}
                    if participant.metadata:
                        metadata = json.loads(participant.metadata)
                    
                    if metadata.get("role") is None:
                        identity_to_sub.append(participant.identity)
                    
                    # if metadata.get("isInterpreter") is None: 
                    #     identity_to_sub.append(participant.identity)

                    # If participant is NOT an interpreter, add to users list
                    if metadata.get("role") == "doctor" or metadata.get("role") == "patient" or metadata.get("role") == "caregiver" :
                        users.append(participant)
                    # if metadata.get("isInterpreter") is False:
                    #     users.append(participant)

                

                # print(identity_to_tracks)
                # language Set
                # languages = set()

                
                #this adds the identity of the doctor to listen to
                for user in users:      
                    print(user)
                    metadata = json.loads(user.metadata)

                    language = metadata.get("language")
                    role = metadata.get("role")
                    if role == "doctor":
                        identity_to_sub.append(user.identity)





                # # This adds the identity of the agents to list
                # language_list = list(languages)
                # for lang in language_list:
                #     identity_to_sub.append(room_metadata[lang])
                
                tracks_to_sub = []
                for iden in identity_to_sub:
                    tracks_to_sub.extend(identity_to_tracks[iden])

                
                human_int_iden = ""

                print(f"Human Int Subscribing to all tracks")
                for participant in participants:
                    metadata = {}
                    if participant.metadata:
                        metadata = json.loads(participant.metadata)
                    if metadata.get("role") == "interpreter":
                        await room_service.update_subscriptions(
                            api.room_service.UpdateSubscriptionsRequest(
                                room=room_name,
                                identity=participant.identity,
                                track_sids=tracks_to_sub,
                                subscribe=True
                            ))
                        print(f"User:{participant.identity} subbed to {tracks_to_sub} ")
                        human_int_iden = participant.identity
                
                human_track = []
                human_track.extend(identity_to_tracks[human_int_iden])
                print(f"All users Unsubscribing to Human Int")
                for user in users:
                    await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                        room=room_name,
                        identity=user.identity,
                        track_sids=human_track,
                        subscribe=False
                    ))
                    print(f"User:{user.identity} unsubbed from {human_int_iden} ")


                                
            finally:
                await lkapi.aclose()

    else:
        # for i in range(0,5):
            await asyncio.sleep(1.0)
            try:
                lkapi = api.LiveKitAPI()
                room_service = lkapi.room
                response = await room_service.list_participants(
                    api.room_service.ListParticipantsRequest(room=room_name)
                )

                participants = response.participants

                # Gets a list of all real-person users in call, only users have an role metadata associated
                users = []
                for participant in participants:
                    if "role" in participant.metadata:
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
                for identity, track_sids in identity_to_tracks.items():
                    print(f"{identity}: {track_sids}")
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
                group1agent = ""

                for u1 in group1user:
                    if json.loads(u1.metadata).get("agent_identity") is not None:
                        group1agent=json.loads(u1.metadata).get("agent_identity")
                        break

                group2user = users_by_group[language_list[1]]
                group2agent = ""
                for u2 in group2user:
                    if json.loads(u2.metadata).get("agent_identity") is not None:
                        group2agent=json.loads(u2.metadata).get("agent_identity")
                        break

                tracks_to_unsub = []
                for u1 in group1user:
                    tracks_to_unsub = []
                    for u2 in group2user:
                        tracks_to_unsub.extend(identity_to_tracks[u2.identity])
                        tracks_to_unsub.extend(identity_to_tracks[group1agent])

                    for u11 in group1user:
                        if u11.identity != u1.identity:
                            tracks_to_unsub.extend(identity_to_tracks[u11.identity])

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
                        tracks_to_unsub.extend(identity_to_tracks[group2agent])

                    for u22 in group2user:
                        if u22.identity != u2.identity:
                            tracks_to_unsub.extend(identity_to_tracks[u22.identity])

                    print(f"{u2.identity}:{tracks_to_unsub}")
                    await room_service.update_subscriptions(
                        api.room_service.UpdateSubscriptionsRequest(
                            room=room_name,
                            identity=u2.identity,
                            track_sids=tracks_to_unsub,
                            subscribe=False
                        ))
                    
                print("Sucessfully selectively muted particpants")

                # for user in users:
                #     for track_publication in user.tracks:
                #             print(track_publication)
                #         # Check if track exists, is audio, and is subscribed
                #             try:
                #                 stream = rtc.AudioStream.from_track(
                #                     track=track_publication.sid,
                #                     noise_cancellation=noise_cancellation.BVC(),
                #                 )
                #                 print(f"Applied noise cancellation to {participant.identity}")
                #                 # Process the stream as needed
                                
                #             except Exception as e:
                #                 print(f"Error applying noise cancellation to {participant.identity}: {e}")

                # break
            except Exception as e:
                print(f"Error during subscription update:")
                traceback.print_exc()
            finally:
                await lkapi.aclose()

async def human_int_sub_swap(room_name:str,lang:str):
    # Prereq:
    # Human Interpreter Present
    # When a new user joins the room
    
    # Function 
    
    # Changes the language speaker that the interpreter is listening to

    # Needs to subscribe to lang group (first speaker)

    # Needs to unsub from other lang group users

    # Need a list of the users separated by their language groups
    lkapi = api.LiveKitAPI()
    room_service = lkapi.room
    response = await room_service.list_participants(
        api.room_service.ListParticipantsRequest(room=room_name)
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
        api.room_service.ListParticipantsRequest(room=room_name)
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
    tracks_to_unsub = []
    tracks_to_sub = []
    if language_list[0] == lang:
        for i in range(len(group1user)):
            if i == 0:
                tracks_to_sub.extend(identity_to_tracks[group1user[i].identity])
            else:
                tracks_to_unsub.extend(identity_to_tracks[group1user[i].identity])
        for i in range(len(group2user)):
            tracks_to_unsub.extend(identity_to_tracks[group2user[i].identity])
    elif language_list[1] == lang:
        for i in range(len(group2user)):
            if i == 0:
                tracks_to_sub.extend(identity_to_tracks[group2user[i].identity])
            else:
                tracks_to_unsub.extend(identity_to_tracks[group2user[i].identity])
        for i in range(len(group1user)):
            tracks_to_unsub.extend(identity_to_tracks[group1user[i].identity])      

    await room_service.update_subscriptions(
            api.room_service.UpdateSubscriptionsRequest(
            room=room_name,
            identity=interpter_id,
            track_sids = tracks_to_unsub,
            subscribe=False
            ))
    await room_service.update_subscriptions(
            api.room_service.UpdateSubscriptionsRequest(
            room=room_name,
            identity=interpter_id,
            track_sids = tracks_to_sub,
            subscribe=True
            ))
    print("Interpreter changed tracked subscribed")
    print(f"Subscribed to tracks {tracks_to_sub}")
    print(f"Unsubscribed to tracks {tracks_to_unsub}")


    print(f"Updated cache, Interpreter now listening to {lang} group.")

    cache.update_int_sub_lang(room_name, lang)
    await lkapi.aclose()

# Function used to update who is listening to the Human interpreter
# 
async def swap_tracks(room_name:str,lang:str,line:str):
    print("----------------------")
    print("Line seen: ",line)
    print("Lang Changing to:",lang)
    lkapi = api.LiveKitAPI()
    room_service = lkapi.room


    curr_int_lang = cache.get_lang(room_name) 
    # First get the language metadata of interpreter

    response = await room_service.list_participants(
        api.room_service.ListParticipantsRequest(room=room_name)
    )

    interpreter = []
    participants = response.participants
    # This method should call the api to get a group of both groups
    users = []
    
    for participant in participants:
        metadata = {}
        if participant.metadata:
            metadata = json.loads(participant.metadata)
        
        if "role" in metadata:
            role = metadata.get("role")
            if role != "interpreter":
                users.append(participant)     
            elif role == "interpreter":
                interpreter.append(participant)

        # # If participant is NOT an interpreter, add to users list
        # if metadata.get("isInterpreter") is False:
        #     users.append(participant)
        # elif metadata.get("isInterpreter") is True:
        #     interpreter.append(participant)

    int_track = []
    for i in interpreter:
        for track in i.tracks:
            int_track.append(track.sid) 
    # This is a checker to see if the interpreters current language metadata is different
    if lang != curr_int_lang:
        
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
        print(language_list)
        # Go through every user and their group and unsubsribe from other group users, also unsubcribe to own group agents
        group1user = users_by_group[language_list[0]]
        group2user = users_by_group[language_list[1]]

        # print("Group 1:",users_by_group[language_list[0]])
        # print("Group 2:",users_by_group[language_list[1]])


        # Whichever group lang is passed, lang group need subscribe and other group need to unsubscribe
        # group1 users is 1st element
        # group2 users is 2nd element

        if lang == language_list[0]:
            for i in range(len(group1user)):
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                    room=room_name,
                    identity=group1user[i].identity,
                    track_sids = int_track,
                    subscribe=True
                    ))
            for i in range(len(group2user)):
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                    room=room_name,
                    identity=group2user[i].identity,
                    track_sids = int_track,
                    subscribe=False
                    ))

        elif lang == language_list[1]:
            for i in range(len(group2user)):
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                    room=room_name,
                    identity=group2user[i].identity,
                    track_sids = int_track,
                    subscribe=True
                    ))
            for i in range(len(group1user)):
                await room_service.update_subscriptions(
                    api.room_service.UpdateSubscriptionsRequest(
                    room=room_name,
                    identity=group1user[i].identity,
                    track_sids = int_track,
                    subscribe=False
                    ))     
            
        print("Swapped Users listening to interpreter!")
        print("----------------------")

        cache.update_lang(room_name, lang) 

        # Now Change which microphone the Interpreter is listening to 
        # Function 
        
        # Changes the language speaker that the interpreter is listening to

        # Needs to subscribe to lang group (first speaker)

        # Needs to unsub from other lang group users

        response = await room_service.list_participants(
            api.room_service.ListParticipantsRequest(room=room_name)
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
            api.room_service.ListParticipantsRequest(room=room_name)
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
        if language_list[0] == lang:
            listen_lang_flag = 0
            for i in range(len(group2user)):
                if i == 0:
                    tracks_to_sub.extend(identity_to_tracks[group2user[i].identity])
                else:
                    tracks_to_unsub.extend(identity_to_tracks[group2user[i].identity])
            for i in range(len(group1user)):
                tracks_to_unsub.extend(identity_to_tracks[group1user[i].identity])
        elif language_list[1] == lang:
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
                room=room_name,
                identity=interpter_id,
                track_sids = tracks_to_unsub,
                subscribe=False
                ))
        await room_service.update_subscriptions(
                api.room_service.UpdateSubscriptionsRequest(
                room=room_name,
                identity=interpter_id,
                track_sids = tracks_to_sub,
                subscribe=True
                ))
        print("Interpreter changed tracked subscribed")
        print(f"Subscribed to tracks {tracks_to_sub}")
        print(f"Unsubscribed to tracks {tracks_to_unsub}")

        if listen_lang_flag == 0:
            cache.update_int_sub_lang(room_name, language_list[1])
            print(f"Updated cache, Interpreter now listening to {language_list[1]} group.")
        elif listen_lang_flag == 1:
            cache.update_int_sub_lang(room_name, language_list[0])
            print(f"Updated cache, Interpreter now listening to {language_list[0]} group.")



        await lkapi.aclose()


        # The interpreter only needs to listen to 1 person from the lang track

                        
        # all human users from the lang group need to subscribe to the human interpreter

        # then all human users from other group need to unsubscribe to the human interpreter



