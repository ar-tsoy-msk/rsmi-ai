import { IonButton, IonContent, IonInput, IonItem, IonList, IonPage, IonSelect, IonSelectOption } from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { useUnit } from "effector-react"
import {
  $audioDeviceId,
  $username,
  $voice,
  audioDeviceIdChanged,
  usernameChanged,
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
  userLabel: {
    id: "user_preferences.user_label",
    defaultMessage: "My name",
  },
  userPlaceholder: {
    id: "user_preferences.user_placeholder",
    defaultMessage: "Please enter your name",
  },
  voiceLabel: {
    id: "user_preferences.voice_label",
    defaultMessage: "My translated voice",
  },
  micLabel: {
    id: "user_preferences.mic_label",
    defaultMessage: "Microphone",
  },
  saveLabel: {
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

  const username = useUnit({ value: $username, onChange: usernameChanged })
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

          {/*<IonItem>*/}
          {/*  <IonSelect*/}
          {/*    id="language"*/}
          {/*    name="language"*/}
          {/*    value={language.value}*/}
          {/*    onIonChange={(inputEl) => language.onChange(inputEl.target.value as Language)}*/}
          {/*    labelPlacement="stacked"*/}
          {/*    label={intl.formatMessage(messages.preferredLanguageLabel)}*/}
          {/*    interface="action-sheet"*/}
          {/*  >*/}
          {/*    {config.languages.map((language) => (*/}
          {/*      <IonSelectOption key={language.value} value={language.value}>*/}
          {/*        {language.label}*/}
          {/*      </IonSelectOption>*/}
          {/*    ))}*/}
          {/*  </IonSelect>*/}
          {/*</IonItem>*/}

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
            <MediaDeviceSelect
              initialSelection={audioDeviceId.value}
              onActiveDeviceChange={(deviceId) => audioDeviceId.onChange(deviceId)}
              kind="audioinput"
              track={audioTrack}
              requestPermissions={true}
              disabled={false}
              label={intl.formatMessage(messages.micLabel)}
            />
          </IonItem>

          {/*<IonItem>*/}
          {/*  <IonToggle*/}
          {/*    id="isInterpreter"*/}
          {/*    name="isInterpreter"*/}
          {/*    checked={isInterpreter.value}*/}
          {/*    onIonChange={(inputEl) => isInterpreter.onChange(inputEl.target.checked)}*/}
          {/*  >*/}
          {/*    {intl.formatMessage(messages.isInterpreterLabel)}*/}
          {/*  </IonToggle>*/}
          {/*</IonItem>*/}
        </IonList>

        <div className="absolute bottom-0 flex w-full flex-col gap-4 p-4">
          <Link to={`/`}>
            <IonButton expand="block" fill="solid">
              <div className="flex w-full flex-row items-center justify-center">
                <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.saveLabel)}</div>
              </div>
            </IonButton>
          </Link>
        </div>
      </IonContent>
    </IonPage>
  )
}
