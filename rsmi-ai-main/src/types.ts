export type ConnectionDetails = {
  serverUrl: string
  roomName: string
  participantName: string
  participantToken: string
}

export type Voice = "male" | "female"

export type Language = "en" | "es" | "zh" | "ru" | "ar" | "bn"

export type Role = null | "doctor" | "patient" | "caregiver" | "interpreter"
