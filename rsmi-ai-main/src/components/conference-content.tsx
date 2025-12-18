import { defineMessages, useIntl } from "react-intl"
import { useUnit } from "effector-react"
import { $interpreterLanguage, $role, interruptAIFx, roleChanged, swapTracksFx } from "../meetings/units.ts"
import { IonButton, IonContent, useIonAlert, useIonLoading } from "@ionic/react"
import { AudioTrack, useLocalParticipant, useParticipants, useTracks } from "@livekit/components-react"
import { type Participant, Track } from "livekit-client"
import { useEffect, useMemo, useState } from "react"
import type { Language, Role } from "../types.ts"
import { MeetingConnectionInfo } from "../meetings/meeting-connection-info.tsx"
import ParticipantCard, { type ParticipantInfo } from "./participant-card.tsx"
import { twMerge } from "tailwind-merge"
import { tryParse } from "../lib/helpers.ts"
import {toast} from "../core/toast.ts";

const messages = defineMessages({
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

type Props = {
  onExit: () => void
  roomId: string
}

export function ConferenceContent({ onExit, roomId }: Props) {
  const intl = useIntl()

  const role = useUnit({ value: $role, onChange: roleChanged })
  const showToast = useUnit(toast)

  const [present, dismiss] = useIonLoading()

  const [presentAlert] = useIonAlert()

  const [isAIDisabled, setIsAIDisabled] = useState(false)

  const audioTracks = useTracks([Track.Source.Microphone])

  const participants = useParticipants()

  const pInfo = useMemo(() => getParticipantsInfo(participants), [participants])
  const hasAtLeastOneAgent = useMemo(() => pInfo.agents.length > 0, [pInfo.agents])

  const { localParticipant, isMicrophoneEnabled } = useLocalParticipant()

  const isLocalHasAgent = pInfo.info.some((i) => i.participant.identity === localParticipant?.identity && i.hasAgent)
  const hasInterpreter = pInfo.info.some((i) => i.role === "interpreter")

  const isLoading = useMemo(() => {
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
    return !(numberOfAgents >= 2 && numberOfLanguages === 2)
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

  const isLocalDoctor = useMemo(() => role.value === "doctor", [role.value])
  const isLocalInterpreter = useMemo(() => role.value === "interpreter", [role.value])

  const patientLanguages = useMemo(() => {
    const patients = pInfo.info.filter((x) => x.role !== "doctor")

    return Array.from(new Set(patients.map((x) => x.language).filter((x) => x && x !== "en"))) as Language[]
  }, [pInfo.info])

  const interpreterLanguages = useUnit({
    value: $interpreterLanguage,
    swap: swapTracksFx,
  })

  const interruptAI = useUnit(interruptAIFx)

  const onInterruptAI = async () => {
    setIsAIDisabled(true)
    try {
      await interruptAI()
    } catch (e) {
      console.error(e)
      showToast(`${e}`)
      setIsAIDisabled(false)
    }
  }

  return (
    <>
      {audioTracks.map((trackRef) => (
        <AudioTrack key={trackRef.participant.identity} trackRef={trackRef} />
      ))}

      <IonContent className="ion-padding" fullscreen>
        <div className="flex h-full flex-col">
          <div className="flex flex-col gap-4 overflow-y-auto py-4 pb-40">
            {pInfo.info.map((i) => {
              if (!i.name) {
                return null
              }

              return <ParticipantCard key={i.participant.identity} info={i} hasAtLeastOneAgent={hasAtLeastOneAgent} />
            })}
          </div>

          <div className="fixed right-0 bottom-0 left-0 flex flex-col gap-4 p-4">
            <div className="secondary-actions">
              {isLocalDoctor && <MeetingConnectionInfo roomId={roomId} />}
              {isLocalInterpreter && (
                <>
                  <IonButton className="w-full" fill="outline" onClick={onInterruptAI} disabled={isAIDisabled}>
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
                        disabled={!isAIDisabled}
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
                          disabled={!isAIDisabled}
                        >
                          {intl.formatMessage(languageMessages[language])}
                        </IonButton>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
            <div className="primary-actions flex items-center justify-around">
              <IonButton
                className="w-full"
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
                color="danger"
              >
                {/*<IonIcon style={{ width: "51px", height: '51px' }} icon={endSessionButton} />*/}
                {intl.formatMessage(messages.exit)}
              </IonButton>
            </div>
          </div>
        </div>
      </IonContent>
    </>
  )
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
