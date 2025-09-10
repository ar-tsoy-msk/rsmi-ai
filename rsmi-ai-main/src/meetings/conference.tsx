import { useEffect, useMemo } from "react"
import { useHistory } from "react-router-dom"
import {
  AudioTrack,
  RoomContext,
  useTracks,
  useParticipants,
  useIsSpeaking,
  useLocalParticipant,
} from "@livekit/components-react"
import {
  type RoomOptions,
  VideoPresets,
  Room,
  type RoomConnectOptions,
  RoomEvent,
  type TrackPublishDefaults,
  type VideoCaptureOptions,
  Track,
  type Participant,
} from "livekit-client"
import { useUnit } from "effector-react"
import { IonButton, IonContent, IonIcon, useIonAlert } from "@ionic/react"
import { cloudOfflineOutline, cloudDoneOutline, volumeMediumOutline, volumeMuteOutline } from "ionicons/icons"
import { defineMessages, useIntl } from "react-intl"
import Logo from "@mskcc/fundamentals/dist/logo/assets/logo-stacked-sans-large-navy.png"
import { twMerge } from "tailwind-merge"

import { type ConnectionDetails, type Role } from "../types"
import { config } from "../config"
import { $audioDeviceId, audioDeviceIdChanged, resetConnectionDetails } from "./units"
import { toast } from "../core/toast"
import { MeetingConnectionInfo } from "./meeting-connection-info"

const conferenceMessages = defineMessages({
  doctorLeft: {
    id: "conference.doctor_left",
    defaultMessage: "The doctor has left the meeting.",
  },
})

type Props = {
  connectionDetails: ConnectionDetails
  onExit: () => void
}

export function Conference(props: Props) {
  const intl = useIntl()
  const history = useHistory()
  const showToast = useUnit(toast)

  const audioDeviceId = useUnit({ value: $audioDeviceId, onChange: audioDeviceIdChanged })
  const resetDetails = useUnit(resetConnectionDetails)

  const roomOptions = useMemo((): RoomOptions => {
    const videoCodec = config.videoOptions.codec

    const videoCaptureDefaults: VideoCaptureOptions = {
      deviceId: undefined,
      resolution: config.videoOptions.hq ? VideoPresets.h2160 : VideoPresets.h720,
    }
    const publishDefaults: TrackPublishDefaults = {
      dtx: false,
      videoSimulcastLayers: config.videoOptions.hq
        ? [VideoPresets.h1080, VideoPresets.h720]
        : [VideoPresets.h540, VideoPresets.h216],
      red: false,
      videoCodec,
    }

    return {
      videoCaptureDefaults: videoCaptureDefaults,
      publishDefaults: publishDefaults,
      audioCaptureDefaults: {
        deviceId: audioDeviceId.value ?? undefined,
      },
      adaptiveStream: { pixelDensity: "screen" },
      dynacast: true,
      e2ee: undefined,
    }
  }, [audioDeviceId.value])

  const room = useMemo(() => new Room(roomOptions), [roomOptions])

  const connectOptions = useMemo((): RoomConnectOptions => {
    return {
      autoSubscribe: true,
    }
  }, [])

  useEffect(() => {
    const onLeave = () => history.replace("/")
    const onError = (error: Error) => {
      console.error(error)
      alert(`Encountered an unexpected error, check the console logs for details: ${error.message}`)
    }

    room.on(RoomEvent.Disconnected, onLeave)
    room.on(RoomEvent.MediaDevicesError, onError)

    let isLocalDoctor = false
    const tryParseRole = (metadata?: string | null): string | undefined => {
      if (!metadata) return undefined
      try {
        const parsed = JSON.parse(metadata)
        return parsed?.role
      } catch {
        return undefined
      }
    }

    const onParticipantDisconnected = (participant: Participant) => {
      const remoteRole = tryParseRole(participant?.metadata)
      if (!isLocalDoctor && remoteRole === "doctor") {
        // doctor left, end meeting for others
        try {
          room.disconnect()
        } finally {
          resetDetails()
          onLeave()
          showToast(intl.formatMessage(conferenceMessages.doctorLeft))
        }
      }
    }

    room.on(RoomEvent.ParticipantDisconnected, onParticipantDisconnected)

    room
      .connect(props.connectionDetails.serverUrl, props.connectionDetails.participantToken, connectOptions)
      .then(async () => {
        // set mic on after connect
        try {
          await room.localParticipant.setMicrophoneEnabled(true)
        } catch (error) {
          onError(error as Error)
        }
        // determine local role once connected
        const localRole = tryParseRole(room.localParticipant.metadata)
        isLocalDoctor = localRole === "doctor"
      })
      .catch((error) => {
        onError(error)
      })

    return () => {
      room.off(RoomEvent.Disconnected, onLeave)
      room.off(RoomEvent.MediaDevicesError, onError)
      room.off(RoomEvent.ParticipantDisconnected, onParticipantDisconnected)
    }
  }, [
    room,
    connectOptions,
    props.connectionDetails.serverUrl,
    props.connectionDetails.participantToken,
    history,
    resetDetails,
    showToast,
    intl,
  ])

  const handleExit = () => {
    room.disconnect()
    resetDetails()
    props.onExit()
  }

  return (
    <RoomContext.Provider value={room}>
      <Content onExit={handleExit} roomId={props.connectionDetails.roomName} />
    </RoomContext.Provider>
  )
}

const messages = defineMessages({
  welcome: {
    id: "conference.welcome",
    defaultMessage: "You have joined the interpreter",
  },
  exit: {
    id: "conference.exit",
    defaultMessage: "Quit",
  },
  exitMessage: {
    id: "conference.exit_message",
    defaultMessage: "Are you sure you want to quit the meeting?",
  },
  cancel: {
    id: "conference.cancel",
    defaultMessage: "Cancel",
  },
})

const rolesMessages = defineMessages<Role>({
  doctor: {
    id: "conference.doctor",
    defaultMessage: "Doctor",
  },
  patient: {
    id: "conference.patient",
    defaultMessage: "Patient",
  },
  caregiver: {
    id: "conference.caregiver",
    defaultMessage: "Caregiver",
  },
  interpreter: {
    id: "conference.interpreter",
    defaultMessage: "Interpreter",
  },
})

type ContentProps = {
  onExit: () => void
  roomId: string
}

function Content({ onExit, roomId }: ContentProps) {
  const intl = useIntl()
  const [presentAlert] = useIonAlert()

  const audioTracks = useTracks([Track.Source.Microphone])

  const participants = useParticipants()

  const info = useMemo(() => getParticipantsInfo(participants), [participants])

  const { localParticipant, isMicrophoneEnabled } = useLocalParticipant()

  const isLocalHasAgent = info.info.some((i) => i.participant.identity === localParticipant?.identity && i.hasAgent)
  const hasInterpreter = info.info.some((i) => i.role === "interpreter")

  useEffect(() => {
    if (hasInterpreter) {
      localParticipant?.setMicrophoneEnabled(true)
      return
    }

    // mute local mic when no related agent joined
    if (isLocalHasAgent) {
      localParticipant?.setMicrophoneEnabled(true)
    }

    if (!isLocalHasAgent && isMicrophoneEnabled) {
      localParticipant?.setMicrophoneEnabled(false)
    }
  }, [hasInterpreter, isLocalHasAgent, isMicrophoneEnabled, localParticipant])

  return (
    <>
      {audioTracks.map((trackRef) => (
        <AudioTrack key={trackRef.participant.identity} trackRef={trackRef} />
      ))}

      <IonContent className="ion-padding" fullscreen>
        <div className="flex h-full flex-col pt-6">
          <MeetingConnectionInfo roomId={roomId} description={intl.formatMessage(messages.welcome)} />

          <div className="flex flex-col gap-4 py-4">
            {info.info.map((i) => {
              if (!i.name) {
                return null
              }

              return <ParticipantCard key={i.participant.identity} info={i} />
            })}
          </div>

          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 opacity-50">
            <img src={Logo} alt="Arrow Large Black" className="max-h-40 w-auto" />
          </div>

          <div className="fixed right-0 bottom-20 left-0 flex flex-col gap-4 bg-white p-4">
            <IonButton
              color="danger"
              onClick={() =>
                presentAlert({
                  header: intl.formatMessage(messages.exit),
                  message: intl.formatMessage(messages.exitMessage),
                  buttons: [
                    { text: intl.formatMessage(messages.cancel), role: "cancel" },
                    { text: intl.formatMessage(messages.exit), role: "destructive", handler: onExit },
                  ],
                })
              }
            >
              {intl.formatMessage(messages.exit)}
            </IonButton>
          </div>
        </div>
      </IonContent>
    </>
  )
}

function ParticipantCard({ info }: { info: ParticipantInfo }) {
  const intl = useIntl()
  const isSpeaking = useIsSpeaking(info.participant)

  return (
    <div className="flex flex-row items-center gap-4">
      <IonIcon
        className={twMerge("text-xl", info.hasAgent ? "text-green-500" : "text-gray-500")}
        icon={info.hasAgent ? cloudDoneOutline : cloudOfflineOutline}
      />

      <div className="flex flex-col">
        <div className="text-lg font-bold">{info.name}</div>
        {info.role && <div className="text-sm text-gray-500">{intl.formatMessage(rolesMessages[info.role])}</div>}
      </div>

      <div className="flex flex-col gap-2">
        <div className="flex flex-row items-center gap-2">
          {info.agent?.name}

          {info.isMuted && <IonIcon icon={volumeMuteOutline} className="text-xl text-gray-500" />}
          {isSpeaking && <IonIcon icon={volumeMediumOutline} className="animate-pulse text-xl text-green-500" />}
        </div>
      </div>
    </div>
  )
}

function tryParse(metadata?: string | null): Record<string, string> | undefined {
  if (!metadata) return undefined
  try {
    const parsed = JSON.parse(metadata)
    return parsed
  } catch {
    // ignore
  }
}

function isAgent(participant: Participant) {
  return participant.identity.startsWith("agent-")
}

function isHuman(participant: Participant) {
  return !isAgent(participant)
}

function isDoctor(participant: Participant) {
  const meta = tryParse(participant.metadata)
  return meta?.role === "doctor"
}

type ParticipantInfo = {
  name?: string
  role?: Role
  hasAgent: boolean
  participant: Participant
  agent: Participant | undefined
  isMuted: boolean
}

function getParticipantsInfo(participants: Participant[]) {
  const humans = participants.filter(isHuman)
  const agents = participants.filter(isAgent)
  const doctors = humans.filter(isDoctor)
  const visitors = humans.filter((p) => !isDoctor(p))

  const info: ParticipantInfo[] = humans.map((h) => {
    const meta = tryParse(h.metadata)
    const agent = agents.find((a) => a.identity === meta?.agent_identity)
    let role = meta?.role as Role | undefined

    const isInterpreter = meta?.isInterpreter

    if (isInterpreter) {
      role = "interpreter"
    }

    const micPublication = h.getTrackPublication(Track.Source.Microphone)
    const isMuted = micPublication?.isMuted ?? false

    return {
      name: h.name,
      role,
      hasAgent: !!agent,
      participant: h,
      agent,
      isMuted,
    }
  })

  return { humans, agents, doctors, visitors, info }
}
