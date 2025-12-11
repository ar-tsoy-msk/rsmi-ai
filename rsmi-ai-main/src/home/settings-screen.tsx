import { IonButton, IonContent, IonInput, IonItem, IonList, IonPage, IonSelect, IonSelectOption } from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { useUnit } from "effector-react"
import {
  $audioDeviceId,
  $firstName,
  $lastName,
  $voice,
  audioDeviceIdChanged,
  firstNameChanged,
  lastNameChanged,
  voiceChanged,
} from "../meetings/units"
import type { Voice } from "../types"
import { Link } from "react-router-dom"
import { MediaDeviceSelect } from "../meetings/media-device-select.tsx"
import { usePreviewTracks } from "@livekit/components-react"
import { useMemo } from "react"
import { type LocalAudioTrack, Track } from "livekit-client"
import { DefaultHeader } from "../components/default-header.tsx"

const messages = defineMessages({
  title: {
    id: "settings.title",
    defaultMessage: "Please provide some details",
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
  voice_label: {
    id: "user_preferences.voice_label",
    defaultMessage: "My translated voice",
  },
  mic_label: {
    id: "user_preferences.mic_label",
    defaultMessage: "Microphone",
  },
  save_label: {
    id: "user_preferences.save_label",
    defaultMessage: "SAVE",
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

export function SettingsScreen({ onError }: { onError?: (error: Error) => void }) {
  const intl = useIntl()

  const firstName = useUnit({ value: $firstName, onChange: firstNameChanged })
  const lastName = useUnit({ value: $lastName, onChange: lastNameChanged })
  const voice = useUnit({ value: $voice, onChange: voiceChanged })
  const audioDeviceId = useUnit({ value: $audioDeviceId, onChange: audioDeviceIdChanged })
  const tracks = usePreviewTracks(
    {
      audio: true,
      video: false,
    },
    onError,
  )

  const audioTrack = useMemo(() => tracks?.find((x) => x.kind === Track.Kind.Audio) as LocalAudioTrack, [tracks])

  return (
    <IonPage className="settings-screen">
      <IonContent>
        <DefaultHeader />

        <div className="heading-block title flex h-96 w-full flex-row items-center justify-center text-center">
          {intl.formatMessage(messages.title)}
        </div>

        <IonList class="pr-4">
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
          </IonItem>
          <IonItem>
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

          <IonItem>
            <MediaDeviceSelect
              initialSelection={audioDeviceId.value}
              onActiveDeviceChange={(deviceId) => audioDeviceId.onChange(deviceId)}
              kind="audioinput"
              track={audioTrack}
              requestPermissions={true}
              disabled={false}
              label={intl.formatMessage(messages.mic_label)}
            />
          </IonItem>
        </IonList>

        <div className="absolute bottom-0 flex w-full flex-col gap-4 p-4">
          <Link to={`/`}>
            <IonButton expand="block" fill="solid">
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.save_label)}</div>
              </div>
            </IonButton>
          </Link>
        </div>
      </IonContent>
    </IonPage>
  )
}
