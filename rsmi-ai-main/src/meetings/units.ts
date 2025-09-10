import { createEvent, createStore, sample, combine, attach } from "effector"
import { createGate } from "effector-react"
import { CapacitorHttp } from "@capacitor/core"
import { persist } from "effector-storage/local"

import { type ConnectionDetails, type Language, type Role, type Voice } from "../types"
import { config } from "../config"
import { toastError } from "../core/toast"

type RoomGateValue = {
  roomId: string
}

export const RoomGate = createGate<RoomGateValue>()

// MARK: User preferences
export const usernameChanged = createEvent<string>()
export const $username = createStore<string>("")
persist({ store: $username, key: "username" })
$username.on(usernameChanged, (_, v) => v)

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
export const $role = createStore<Role>("doctor")
persist({ store: $role, key: "role" })
$role.on(roleChanged, (_, v) => v)

export const isInterpreterChanged = createEvent<boolean>()
export const $isInterpreter = createStore<boolean>(false)
persist({ store: $isInterpreter, key: "isInterpreter" })
$isInterpreter.on(isInterpreterChanged, (_, v) => v)

export const $userPreferences = combine({
  username: $username,
  language: $language,
  voice: $voice,
  audioDeviceId: $audioDeviceId,
  audioEnabled: $audioEnabled,
  role: $role,
  isInterpreter: $isInterpreter,
})

export const $isConnectionParametersValid = combine($userPreferences, RoomGate.state, (preferences, room) => {
  const { username, audioDeviceId, audioEnabled } = preferences
  const { roomId } = room

  const cleanRoomId = roomId?.trim().replaceAll(/[^A-Z0-9]/g, "")

  return username.trim() !== "" && audioDeviceId.trim() !== "" && audioEnabled && cleanRoomId?.length === 6
})

// MARK: Connection details
export const resetConnectionDetails = createEvent()
export const $connectionDetails = createStore<ConnectionDetails | null>(null)

export const loadConnectionDetailsFx = attach({
  source: $userPreferences,
  effect: async (preferences, params: { roomName: string }) => {
    const { username, language, voice, isInterpreter } = preferences

    const resp = await CapacitorHttp.request({
      url: `${config.api}/tokens`,
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      data: {
        roomName: params.roomName,
        participantName: username,
        metadata: JSON.stringify({ language, voice, isInterpreter }),
      },
    })

    if (resp.status !== 200) {
      throw new Error(resp.data)
    }

    return resp.data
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

    const resp = await CapacitorHttp.request({
      url: `${config.api}/start-interpreting`,
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      data: { roomName, voice },
    })

    if (resp.status >= 300) {
      const message = ["Failed to start interpreting.", resp.data?.error].filter(Boolean).join("\n")
      throw new Error(message)
    }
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
  fn: (error) => error.message ?? "Failed to start interpreting",
  target: toastError,
})
