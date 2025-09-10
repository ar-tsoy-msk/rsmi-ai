import {
  IonPage,
  IonContent,
  IonHeader,
  IonToolbar,
  IonTitle,
  IonButtons,
  IonBackButton,
  IonList,
  IonItem,
  IonInput,
  IonSelect,
  IonSelectOption,
  IonToggle,
} from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { config } from "../config"
import { useUnit } from "effector-react"
import {
  $isInterpreter,
  $language,
  $username,
  $voice,
  isInterpreterChanged,
  languageChanged,
  usernameChanged,
  voiceChanged,
} from "../meetings/units"
import type { Language, Voice } from "../types"

const messages = defineMessages({
  title: {
    id: "settings.title",
    defaultMessage: "Settings",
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

export function SettingsScreen() {
  const intl = useIntl()

  const username = useUnit({ value: $username, onChange: usernameChanged })
  const language = useUnit({ value: $language, onChange: languageChanged })
  const voice = useUnit({ value: $voice, onChange: voiceChanged })
  const isInterpreter = useUnit({ value: $isInterpreter, onChange: isInterpreterChanged })

  return (
    <IonPage>
      <IonContent>
        <IonHeader collapse="fade">
          <IonToolbar>
            <IonButtons slot="start">
              <IonBackButton defaultHref="/" />
            </IonButtons>

            <IonTitle>{intl.formatMessage(messages.title)}</IonTitle>
          </IonToolbar>
        </IonHeader>

        <IonList>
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
      </IonContent>
    </IonPage>
  )
}
