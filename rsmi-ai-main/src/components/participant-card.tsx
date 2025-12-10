import { defineMessages, useIntl } from "react-intl"
import { useIsSpeaking } from "@livekit/components-react"
import { twMerge } from "tailwind-merge"
import { IonIcon } from "@ionic/react"
import { volumeMediumOutline, volumeMuteOutline } from "ionicons/icons"
import type { Language, Role } from "../types.ts"
import type { Participant } from "livekit-client"
import DoctorIcon from "../assets/icons/DoctorIcon.svg"
import PatientIcon from "../assets/icons/PatientIcon.svg"
import RobotIcon from "../assets/icons/RobotIcon.svg"
import InterpreterIcon from "../assets/icons/InterpreterIcon.svg"

export type ParticipantInfo = {
  name?: string
  role?: Role
  hasAgent: boolean
  participant: Participant
  agent: Participant | undefined
  isMuted: boolean
  language?: Language
}

const messages = defineMessages({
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
  noAgent: {
    id: "conference.no_agent",
    defaultMessage: "connecting...",
  },
})

const iconMap = {
  doctor: DoctorIcon,
  patient: PatientIcon,
  caregiver: PatientIcon,
  interpreter: InterpreterIcon,
  agent: RobotIcon,
}

export default function ParticipantCard({
  info,
  hasAtLeastOneAgent,
}: {
  info: ParticipantInfo
  hasAtLeastOneAgent: boolean
}) {
  const intl = useIntl()
  const isSpeaking = useIsSpeaking(info.participant)

  return (
    <div className="p flex flex-row items-center gap-4">
      <IonIcon className="h-8 w-8" icon={(info.role && iconMap[info.role]) || iconMap.agent} />

      <div className="flex flex-1 flex-col">
        <div className="text-2xl font-bold">{info.name}</div>
        {info.role && <div className="text-sm text-gray-500">{intl.formatMessage(messages[info.role])}</div>}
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

      <div
        className={twMerge("h-4 w-4 rounded-full", hasAtLeastOneAgent ? "bg-green-600" : "animate-pulse bg-gray-400")}
      />
    </div>
  )
}
