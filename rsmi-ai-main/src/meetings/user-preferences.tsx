import { type FormEvent, useMemo } from "react"
import type { LocalAudioTrack } from "livekit-client"
import { Track } from "livekit-client"
import { useGate, useUnit } from "effector-react"
import { defineMessages, useIntl } from "react-intl"
import { IonButton, IonInput, IonItem, IonList, IonSelect, IonSelectOption, IonSpinner } from "@ionic/react"

import { config } from "../config"
import { MediaDeviceSelect } from "./media-device-select"

import type { Language, Voice } from "../types"
import {
  $audioDeviceId,
  $audioEnabled,
  $firstName,
  $isConnectionParametersValid,
  $language,
  $lastName,
  $voice,
  audioDeviceIdChanged,
  audioEnabledChanged,
  firstNameChanged,
  languageChanged,
  lastNameChanged,
  loadConnectionDetailsFx,
  RoomGate,
  voiceChanged,
} from "./units"
import { TrackToggle, usePreviewTracks } from "@livekit/components-react"

const messages = defineMessages({
  mic_label: {
    id: "user_preferences.mic_label",
    defaultMessage: "Microphone",
  },
  enable_mic: {
    id: "user_preferences.enable_mic",
    defaultMessage: "Enable microphone",
  },
  disable_mic: {
    id: "user_preferences.disable_mic",
    defaultMessage: "Disable microphone",
  },
  first_name_label: {
    id: "user_preferences.first_name_label",
    defaultMessage: "My first name",
  },
  last_name_label: {
    id: "user_preferences.last_name_label",
    defaultMessage: "My last name",
  },
  first_name_placeholder: {
    id: "user_preferences.first_name_placeholder",
    defaultMessage: "Please enter your first name",
  },
  last_name_placeholder: {
    id: "user_preferences.last_name_placeholder",
    defaultMessage: "Please enter your last name",
  },
  preferred_language_label: {
    id: "user_preferences.preferred_language_label",
    defaultMessage: "My language",
  },
  voice_label: {
    id: "user_preferences.voice_label",
    defaultMessage: "My translated voice",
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

  const firstName = useUnit({ value: $firstName, onChange: firstNameChanged })
  const lastName = useUnit({ value: $lastName, onChange: lastNameChanged })
  const language = useUnit({ value: $language, onChange: languageChanged })
  const voice = useUnit({ value: $voice, onChange: voiceChanged })
  const audioEnabled = useUnit({ value: $audioEnabled, onChange: audioEnabledChanged })
  const audioDeviceId = useUnit({ value: $audioDeviceId, onChange: audioDeviceIdChanged })
  const isSubmitting = useUnit(loadConnectionDetailsFx.pending)

  const tracks = usePreviewTracks(
    {
      audio: audioEnabled.value ? { deviceId: audioDeviceId.value } : false,
      video: false,
    },
    onError,
  )

  const audioTrack = useMemo(() => tracks?.find((x) => x.kind === Track.Kind.Audio) as LocalAudioTrack, [tracks])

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
          {audioEnabled.value ? intl.formatMessage(messages.disable_mic) : intl.formatMessage(messages.enable_mic)}
        </TrackToggle>

        <IonItem>
          <MediaDeviceSelect
            initialSelection={audioDeviceId.value}
            onActiveDeviceChange={(deviceId) => audioDeviceId.onChange(deviceId)}
            kind="audioinput"
            track={audioTrack}
            requestPermissions={true}
            disabled={!audioEnabled.value}
            label={intl.formatMessage(messages.mic_label)}
          />
        </IonItem>

        <IonItem>
          <IonInput
            id="firstName"
            name="firstName"
            type="text"
            value={firstName.value}
            placeholder={intl.formatMessage(messages.first_name_placeholder)}
            onIonChange={(inputEl) => firstName.onChange(inputEl.target.value as string)}
            labelPlacement="stacked"
            label={intl.formatMessage(messages.first_name_label)}
            autocomplete="off"
          />
          <IonInput
            id="lastName"
            name="lastName"
            type="text"
            value={lastName.value}
            placeholder={intl.formatMessage(messages.last_name_placeholder)}
            onIonChange={(inputEl) => lastName.onChange(inputEl.target.value as string)}
            labelPlacement="stacked"
            label={intl.formatMessage(messages.last_name_label)}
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
            label={intl.formatMessage(messages.preferred_language_label)}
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
            label={intl.formatMessage(messages.voice_label)}
            interface="action-sheet"
          >
            {["male", "female"].map((voice) => (
              <IonSelectOption key={voice} value={voice}>
                {intl.formatMessage(voicesMessages[voice as keyof typeof voicesMessages])}
              </IonSelectOption>
            ))}
          </IonSelect>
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
