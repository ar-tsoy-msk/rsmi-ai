import { useMemo, type FormEvent } from "react"
import type { LocalAudioTrack } from "livekit-client"
import { useGate, useUnit } from "effector-react"
import { Track } from "livekit-client"
import { defineMessages, useIntl } from "react-intl"
import { IonButton, IonInput, IonList, IonSelect, IonSelectOption, IonSpinner, IonToggle } from "@ionic/react"

import { config } from "../config"
import { MediaDeviceSelect } from "./media-device-select"
import { IonItem } from "@ionic/react"

import type { Language, Voice } from "../types"
import {
  $audioDeviceId,
  $audioEnabled,
  $isConnectionParametersValid,
  $isInterpreter,
  $language,
  $username,
  $voice,
  audioDeviceIdChanged,
  audioEnabledChanged,
  isInterpreterChanged,
  languageChanged,
  loadConnectionDetailsFx,
  RoomGate,
  usernameChanged,
  voiceChanged,
} from "./units"
import { TrackToggle, usePreviewTracks } from "@livekit/components-react"

const messages = defineMessages({
  micLabel: {
    id: "user_preferences.mic_label",
    defaultMessage: "Microphone",
  },

  enableMic: {
    id: "user_preferences.enable_mic",
    defaultMessage: "Enable microphone",
  },

  disableMic: {
    id: "user_preferences.disable_mic",
    defaultMessage: "Disable microphone",
  },

  userLabel: {
    id: "user_preferences.user_label",
    defaultMessage: "My name",
  },

  userPlaceholder: {
    id: "user_preferences.user_placeholder",
    defaultMessage: "Please enter your name",
  },

  preferredLanguageLabel: {
    id: "user_preferences.preferred_language_label",
    defaultMessage: "My language",
  },

  voiceLabel: {
    id: "user_preferences.voice_label",
    defaultMessage: "My translated voice",
  },

  isInterpreterLabel: {
    id: "user_preferences.is_interpreter_label",
    defaultMessage: "I am an interpreter",
  },
})

const voicesMessages = defineMessages({
  male: {
    id: "user_preferences.voice_male",
    defaultMessage: "Male",
  },

  female: {
    id: "user_preferences.voice_female",
    defaultMessage: "Female",
  },
})

type Props = {
  roomId: string
  onSubmit?: (values: { roomId: string }) => void
  onError?: (error: Error) => void
  submitButtonLabel: string
}

export function UserPreferences({ roomId, onSubmit, onError, submitButtonLabel }: Props) {
  useGate(RoomGate, { roomId })

  const intl = useIntl()

  const username = useUnit({ value: $username, onChange: usernameChanged })
  const language = useUnit({ value: $language, onChange: languageChanged })
  const voice = useUnit({ value: $voice, onChange: voiceChanged })
  const audioEnabled = useUnit({ value: $audioEnabled, onChange: audioEnabledChanged })
  const audioDeviceId = useUnit({ value: $audioDeviceId, onChange: audioDeviceIdChanged })
  const isInterpreter = useUnit({ value: $isInterpreter, onChange: isInterpreterChanged })
  const isSubmitting = useUnit(loadConnectionDetailsFx.pending)

  const tracks = usePreviewTracks(
    {
      audio: audioEnabled.value ? { deviceId: audioDeviceId.value } : false,
      video: false,
    },
    onError,
  )

  const audioTrack = useMemo(
    () => tracks?.find((x) => x.kind === Track.Kind.Audio) as LocalAudioTrack,
    [tracks],
  )

  const isValid = useUnit($isConnectionParametersValid)

  function handleSubmit(event: FormEvent) {
    if (!isValid) {
      return
    }

    event.preventDefault()
    onSubmit?.({ roomId })
  }

  return (
    <div className="mt-4 flex flex-1 flex-col gap-4">
      <IonList>
        <TrackToggle
          initialState={audioEnabled.value}
          source={Track.Source.Microphone}
          onClick={() => {
            audioEnabled.onChange(!audioEnabled.value)
          }}
        >
          {audioEnabled.value ? intl.formatMessage(messages.disableMic) : intl.formatMessage(messages.enableMic)}
        </TrackToggle>

        <IonItem>
          <MediaDeviceSelect
            initialSelection={audioDeviceId.value}
            onActiveDeviceChange={(deviceId) => audioDeviceId.onChange(deviceId)}
            kind="audioinput"
            track={audioTrack}
            requestPermissions={true}
            disabled={!audioEnabled.value}
            label={intl.formatMessage(messages.micLabel)}
          />
        </IonItem>

        <IonItem>
          <IonInput
            id="username"
            name="username"
            type="text"
            value={username.value}
            placeholder={intl.formatMessage(messages.userPlaceholder)}
            onIonChange={(inputEl) => username.onChange(inputEl.target.value as string)}
            labelPlacement="stacked"
            label={intl.formatMessage(messages.userLabel)}
            autocomplete="off"
          />
        </IonItem>

        <IonItem>
          <IonSelect
            id="language"
            name="language"
            value={language.value}
            onIonChange={(inputEl) => language.onChange(inputEl.target.value as Language)}
            labelPlacement="stacked"
            label={intl.formatMessage(messages.preferredLanguageLabel)}
            interface="action-sheet"
          >
            {config.languages.map((language) => (
              <IonSelectOption key={language.value} value={language.value}>
                {language.label}
              </IonSelectOption>
            ))}
          </IonSelect>
        </IonItem>

        <IonItem>
          <IonSelect
            id="voice"
            name="voice"
            value={voice.value}
            onIonChange={(inputEl) => voice.onChange(inputEl.target.value as Voice)}
            labelPlacement="stacked"
            label={intl.formatMessage(messages.voiceLabel)}
            interface="action-sheet"
          >
            {["male", "female"].map((voice) => (
              <IonSelectOption key={voice} value={voice}>
                {intl.formatMessage(voicesMessages[voice as keyof typeof voicesMessages])}
              </IonSelectOption>
            ))}
          </IonSelect>
        </IonItem>

        <IonItem>
          <IonToggle
            id="isInterpreter"
            name="isInterpreter"
            checked={isInterpreter.value}
            onIonChange={(inputEl) => isInterpreter.onChange(inputEl.target.checked)}
          >
            {intl.formatMessage(messages.isInterpreterLabel)}
          </IonToggle>
        </IonItem>
      </IonList>

      <IonButton
        className="mt-auto py-6 text-xl"
        type="submit"
        onClick={handleSubmit}
        disabled={!isValid || isSubmitting}
        expand="block"
      >
        {isSubmitting ? <IonSpinner name="crescent" /> : submitButtonLabel}
      </IonButton>
    </div>
  )
}
