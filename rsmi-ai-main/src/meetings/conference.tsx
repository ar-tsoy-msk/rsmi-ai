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
import { IonButton, IonContent, IonIcon, useIonAlert, useIonLoading } from "@ionic/react"

import { volumeMediumOutline, volumeMuteOutline } from "ionicons/icons"
import { defineMessages, useIntl } from "react-intl"
import Logo from "@mskcc/fundamentals/dist/logo/assets/logo-stacked-sans-large-navy.png"
import { twMerge } from "tailwind-merge"

import { type ConnectionDetails, type Language, type Role } from "../types"
import { config } from "../config"
import {
  $audioDeviceId,
  $interpreterLanguage,
  audioDeviceIdChanged,
  interruptAIFx,
  resetConnectionDetails,
  swapTracksFx,
} from "./units"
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
  onExit?: () => void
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

    const onParticipantDisconnected = (participant: Participant) => {
      const meta = tryParse(participant?.metadata)
      if (!isLocalDoctor && meta?.role === "doctor") {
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
        const meta = tryParse(room.localParticipant.metadata)
        isLocalDoctor = meta?.role === "doctor"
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
    props.onExit?.()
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
  noAgent: {
    id: "conference.no_agent",
    defaultMessage: "connecting...",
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
  loading: {
    id: "conference.loading",
    defaultMessage: "We are connecting you to a AI RSMI Interpreter",
  },
  interrupt: {
    id: "conference.interrupt",
    defaultMessage: "Interrupt AI Interpreter",
  },
})

const rolesMessages = defineMessages({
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

const languageMessages = defineMessages<Language>({
  en: {
    id: "conference.english",
    defaultMessage: "English",
  },
  es: {
    id: "conference.spanish",
    defaultMessage: "Spanish",
  },
  zh: {
    id: "conference.chinese",
    defaultMessage: "Chinese",
  },
  ru: {
    id: "conference.russian",
    defaultMessage: "Russian",
  },
  ar: {
    id: "conference.arabic",
    defaultMessage: "Arabic",
  },
  bn: {
    id: "conference.bengali",
    defaultMessage: "Bengali",
  },
})

type ContentProps = {
  onExit: () => void
  roomId: string
}

function Content({ onExit, roomId }: ContentProps) {
  const intl = useIntl()
  const [present, dismiss] = useIonLoading()

  const [presentAlert] = useIonAlert()

  const audioTracks = useTracks([Track.Source.Microphone])

  const participants = useParticipants()

  const pInfo = useMemo(() => getParticipantsInfo(participants), [participants])
  const hasAtLeastOneAgent = useMemo(() => pInfo.agents.length > 0, [pInfo.agents])

  const { localParticipant, isMicrophoneEnabled } = useLocalParticipant()

  const isLocalHasAgent = pInfo.info.some((i) => i.participant.identity === localParticipant?.identity && i.hasAgent)
  const hasInterpreter = pInfo.info.some((i) => i.role === "interpreter")

  const isLoading = useMemo(() => {
    console.log({pInfo})
    if (hasInterpreter) {
      return false
    }

    if (pInfo.info.length < 2) {
      return false
    }

    const languages = new Set<Language>(["en"])
    pInfo.info.forEach((info) => {
      if (info.language) {
        languages.add(info.language)
      }
    })

    const numberOfLanguages = languages.size
    const numberOfAgents = pInfo.agents.length

    // check if we have enough agents: >= 2 and we have 2 languages (en + another)
    if (numberOfAgents >= 2 && numberOfLanguages === 2) {
      return false
    }

    return true
  }, [hasInterpreter, pInfo.agents, pInfo.info])

  useEffect(() => {
    if (isLoading) {
      present(intl.formatMessage(messages.loading))
      return
    }

    dismiss()
  }, [isLoading, present, dismiss, intl])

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

  const isLocalDoctor = isDoctor(localParticipant)
  const isLocalInterpreter = isInterpreter(localParticipant)

  const patientLanguages = useMemo(() => {
    const patients = pInfo.info.filter((x) => x.role === "patient")
    const filtered = patients.map((x) => x.language).filter((x) => x && x !== "en") as Language[]

    return filtered
  }, [pInfo.info])

  const interpreterLanguages = useUnit({
    value: $interpreterLanguage,
    swap: swapTracksFx,
  })

  const interruptAI = useUnit(interruptAIFx)

  const onInterruptAI = async () => {
    await interruptAI()
  }

  return (
    <>
      {audioTracks.map((trackRef) => (
        <AudioTrack key={trackRef.participant.identity} trackRef={trackRef} />
      ))}

      <IonContent className="ion-padding" fullscreen>
        <div className="flex h-full flex-col pt-6">
          {isLocalDoctor && <MeetingConnectionInfo roomId={roomId} />}

          <div className="flex flex-col gap-4 overflow-y-auto py-4 pb-40">
            {pInfo.info.map((i) => {
              if (!i.name) {
                return null
              }

              return <ParticipantCard key={i.participant.identity} info={i} hasAtLeastOneAgent={hasAtLeastOneAgent} />
            })}
          </div>

          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 opacity-10">
            <img src={Logo} alt="Arrow Large Black" className="max-h-40 w-auto" />
          </div>

          <div className="fixed right-0 bottom-20 left-0 flex flex-col gap-4 p-4">
            {isLocalInterpreter && (
              <>
                <IonButton fill="outline" onClick={onInterruptAI}>
                  {intl.formatMessage(messages.interrupt)}
                </IonButton>
                {patientLanguages.length > 0 && (
                  <div className="mt-2 mb-4 flex flex-row items-center overflow-hidden rounded-t-lg rounded-b-lg">
                    <IonButton
                      className="flex-1"
                      expand="full"
                      size="large"
                      onClick={() =>
                        interpreterLanguages.swap({
                          room: roomId,
                          previousLanguage: interpreterLanguages.value,
                          language: "en",
                        })
                      }
                      color={interpreterLanguages.value === "en" ? "primary" : "light"}
                    >
                      {intl.formatMessage(languageMessages.en)}
                    </IonButton>

                    {patientLanguages.map((language) => (
                      <IonButton
                        key={language}
                        className={twMerge(
                          "flex-1",
                          interpreterLanguages.value === language && "rounded-r-lg rounded-b-lg",
                        )}
                        expand="full"
                        size="large"
                        onClick={() =>
                          interpreterLanguages.swap({
                            room: roomId,
                            previousLanguage: interpreterLanguages.value,
                            language,
                          })
                        }
                        color={interpreterLanguages.value === language ? "primary" : "light"}
                      >
                        {intl.formatMessage(languageMessages[language])}
                      </IonButton>
                    ))}
                  </div>
                )}
              </>
            )}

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

function ParticipantCard({ info, hasAtLeastOneAgent }: { info: ParticipantInfo; hasAtLeastOneAgent: boolean }) {
  const intl = useIntl()
  const isSpeaking = useIsSpeaking(info.participant)

  return (
    <div className="p flex flex-row items-center gap-4">
      <div
        className={twMerge("h-4 w-4 rounded-full", hasAtLeastOneAgent ? "bg-green-600" : "animate-pulse bg-gray-400")}
      />

      <div className="flex flex-1 flex-col">
        <div className="text-2xl font-bold">{info.name}</div>
        {info.role && <div className="text-sm text-gray-500">{intl.formatMessage(rolesMessages[info.role])}</div>}
      </div>

      <div className="flex flex-col gap-2">
        <div className="flex flex-row items-center gap-2">
          {info.agent?.name}

          {!hasAtLeastOneAgent && <div className="text-sm text-gray-500">{intl.formatMessage(messages.noAgent)}</div>}
          {info.isMuted && <IonIcon icon={volumeMuteOutline} className="text-xl text-gray-500" />}

          <IonIcon
            icon={volumeMediumOutline}
            className={twMerge("ml-auto animate-pulse text-xl text-green-500", !isSpeaking && "invisible")}
          />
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

function isInterpreter(participant: Participant) {
  const meta = tryParse(participant.metadata)
  return meta?.role === "interpreter"
}

type ParticipantInfo = {
  name?: string
  role?: Role
  hasAgent: boolean
  participant: Participant
  agent: Participant | undefined
  isMuted: boolean
  language?: Language
}

function getParticipantsInfo(participants: Participant[]) {
  const humans = participants.filter(isHuman)
  const agents = participants.filter(isAgent)
  const doctors = humans.filter(isDoctor)
  const visitors = humans.filter((p) => !isDoctor(p))

  const info: ParticipantInfo[] = humans.map((h) => {
    const meta = tryParse(h.metadata)
    const agent = agents.find((a) => a.identity === meta?.agent_identity)
    const role = meta?.role as Role | undefined

    const micPublication = h.getTrackPublication(Track.Source.Microphone)
    const isMuted = micPublication?.isMuted ?? false

    return {
      name: h.name,
      role,
      hasAgent: !!agent,
      participant: h,
      agent,
      isMuted,
      language: meta?.language as Language,
    }
  })

  return { humans, agents, doctors, visitors, info }
}
