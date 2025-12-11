import { createEvent, createStore, sample, combine, attach, createEffect } from "effector"
import { createGate } from "effector-react"
import { persist } from "effector-storage/local"

import { type ConnectionDetails, type Language, type Role, type Voice } from "../types"
import { config } from "../config"
import { toastError } from "../core/toast"
import HttpClient, { HttpError } from "../lib/http"

type RoomGateValue = {
  roomId: string
}

export const RoomGate = createGate<RoomGateValue>()

// MARK: User preferences
export const firstNameChanged = createEvent<string>()
export const $firstName = createStore<string>("")
persist({ store: $firstName, key: "firstName" })
$firstName.on(firstNameChanged, (_, v) => v)

export const lastNameChanged = createEvent<string>()
export const $lastName = createStore<string>("")
persist({ store: $lastName, key: "lastName" })
$lastName.on(lastNameChanged, (_, v) => v)

export const languageChanged = createEvent<Language>()
export const $language = createStore<Language>("en")
persist({ store: $language, key: "language" })
$language.on(languageChanged, (_, language) => language)

export const voiceChanged = createEvent<Voice>()
export const $voice = createStore<Voice>("male")
persist({ store: $voice, key: "voice" })
$voice.on(voiceChanged, (_, v) => v)

export const audioDeviceIdChanged = createEvent<string>()
export const $audioDeviceId = createStore<string>("default")
persist({ store: $audioDeviceId, key: "audioDeviceId" })
$audioDeviceId.on(audioDeviceIdChanged, (_, v) => v)

export const audioEnabledChanged = createEvent<boolean>()
export const $audioEnabled = createStore<boolean>(false)
persist({ store: $audioEnabled, key: "audioEnabled" })
$audioEnabled.on(audioEnabledChanged, (_, v) => v)

export const roleChanged = createEvent<Role>()
export const $role = createStore<Role>(null)
persist({ store: $role, key: "role" })
$role.on(roleChanged, (_, v) => v)

export const isInterpreterChanged = createEvent<boolean>()
export const $isInterpreter = createStore<boolean>(false)
persist({ store: $isInterpreter, key: "isInterpreter" })
$isInterpreter.on(isInterpreterChanged, (_, v) => v)

export const $userPreferences = combine({
  firstName: $firstName,
  lastName: $lastName,
  language: $language,
  voice: $voice,
  audioDeviceId: $audioDeviceId,
  audioEnabled: $audioEnabled,
  role: $role,
  isInterpreter: $isInterpreter,
})

export const $isConnectionParametersValid = combine($userPreferences, RoomGate.state, (preferences, room) => {
  const { firstName, lastName, audioDeviceId, audioEnabled } = preferences
  const { roomId } = room

  const cleanRoomId = roomId?.trim().replaceAll(/[^A-Z0-9]/g, "")

  return firstName.trim() && lastName.trim() && audioDeviceId.trim() && audioEnabled && cleanRoomId?.length === 6
})

// MARK: Connection details
export const resetConnectionDetails = createEvent()
export const $connectionDetails = createStore<ConnectionDetails | null>(null)

export const loadConnectionDetailsFx = attach({
  source: $userPreferences,
  effect: async (preferences, params: { roomName: string }) => {
    const { firstName, lastName, language, voice, isInterpreter, role } = preferences
    const response = await HttpClient.post(
      `${config.api}/tokens`,
      {
        roomName: params.roomName,
        participantName: `${firstName} ${lastName}`,
        metadata: JSON.stringify({ language, voice, isInterpreter, role }),
      },
      {
        headers: {
          "Content-Type": "application/json",
        },
        timeout: 30000,
      },
    )

    return response.data
  },
})

export const interruptAIFx = attach({
  source: { connectionDetails: $connectionDetails, userPreferences: $userPreferences },
  effect: async ({ connectionDetails, userPreferences }) => {
    const { role } = userPreferences
    if (role !== "interpreter") {
      return
    }
    const response = await HttpClient.post(
      `${config.api}/interrupt-session`,
      {
        roomName: connectionDetails?.roomName,
      },
      {
        headers: {
          "Content-Type": "application/json",
        },
        timeout: 30000,
      },
    )

    return response.data
  },
})

// store connection details
$connectionDetails.on(loadConnectionDetailsFx.doneData, (_, data) => data)
$connectionDetails.reset(resetConnectionDetails)

// toast on error
sample({
  clock: loadConnectionDetailsFx.failData,
  fn: (error) => error.message ?? "Failed to get connection details",
  target: toastError,
})

// MARK: Start interpreting
const startInterpretingFx = attach({
  source: { connectionDetails: $connectionDetails, userPreferences: $userPreferences },
  effect: async ({ connectionDetails, userPreferences }) => {
    if (!connectionDetails) {
      throw new Error("Connection details not found")
    }

    const { roomName } = connectionDetails
    const { voice } = userPreferences

    await HttpClient.post(
      `${config.api}/start-interpreting`,
      {
        roomName,
        voice,
      },
      {
        headers: {
          "Content-Type": "application/json",
        },
      },
    )
  },
})

// start interpreting when connection details are loaded
sample({
  clock: loadConnectionDetailsFx.done,
  target: startInterpretingFx,
})

// toast on error
sample({
  clock: startInterpretingFx.failData,
  fn: (error) => {
    console.log({ error })
    if (typeof error === "string") {
      return error
    }

    const defaultMessage = "Failed to start interpreting"

    if (error instanceof HttpError) {
      return error.response?.error ?? defaultMessage
    }

    if (error instanceof Error) {
      return error.message ?? defaultMessage
    }

    return Reflect.get(error, "error") ?? defaultMessage
  },
  target: toastError,
})

export const $interpreterLanguage = createStore("en")

type SwapTracksParams = {
  room: string
  previousLanguage: string
  language: string
}

export const swapTracksFx = createEffect(async (params: SwapTracksParams) => {
  await HttpClient.post(
    `${config.api}/swap-tracks`,
    {
      room: params.room,
      language: params.language,
    },
    {
      headers: {
        "Content-Type": "application/json",
      },
    },
  )
})

sample({
  clock: swapTracksFx,
  fn: ({ language }) => language,
  target: $interpreterLanguage,
})

sample({
  clock: swapTracksFx.failData,
  fn: (error) => error.message ?? "Failed to swap tracks",
  target: toastError,
})

sample({
  clock: swapTracksFx.fail,
  fn: ({ params }) => params.previousLanguage,
  target: $interpreterLanguage,
})
