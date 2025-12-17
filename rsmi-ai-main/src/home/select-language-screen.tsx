import {
  IonButton,
  IonContent,
  IonHeader,
  IonIcon,
  IonPage,
  IonSelect,
  IonSelectOption,
  IonToolbar,
} from "@ionic/react"
import { defineMessages, useIntl } from "react-intl"
import { $language, languageChanged } from "../meetings/units.ts"
import type { Language } from "../types.ts"
import { useUnit } from "effector-react"
import { config } from "../config.ts"
import { Link } from "react-router-dom"
import { globeOutline } from "ionicons/icons"
import { useRef } from "react"

const messages = defineMessages({
  title: {
    id: "select_language.title",
    defaultMessage: "Please select language",
  },
  preferredLanguageLabel: {
    id: "user_preferences.preferred_language_label",
    defaultMessage: "My language",
  },
  nextLabel: {
    id: "select_language.nextLabel",
    defaultMessage: "NEXT",
  },
  // settings: {
  //   id: "home.settings",
  //   defaultMessage: "Settings",
  // },
})

export function SelectLanguageScreen() {
  const intl = useIntl()
  const language = useUnit({ value: $language, onChange: languageChanged })

  const langSelectRef = useRef<HTMLIonSelectElement>(null)

  return (
    <IonPage className="settings-screen">
      <IonContent>
        <IonHeader collapse="fade">
          <IonToolbar />
        </IonHeader>

        <div className="relative">
          <div className="heading-block title flex h-96 w-full flex-row items-center justify-center text-center">
            <div>
              <p>{intl.formatMessage(messages.title)}</p>
            </div>
          </div>

          <div className="flex w-full flex-col gap-4 px-4">
            <IonSelect
              id="language"
              name="language"
              value={language.value}
              onIonChange={(inputEl) => language.onChange(inputEl.target.value as Language)}
              labelPlacement="stacked"
              label={intl.formatMessage(messages.preferredLanguageLabel)}
              interface="action-sheet"
              ref={langSelectRef}
            >
              <IonButton slot="start" fill="clear" onClick={() => langSelectRef?.current?.open()}>
                <IonIcon icon={globeOutline} size="xl" />
              </IonButton>
              {config.languages.map((language) => (
                <IonSelectOption key={language.value} value={language.value}>
                  {language.label}
                </IonSelectOption>
              ))}
            </IonSelect>
          </div>

          <div className="fixed bottom-0 left-0 flex w-full flex-col p-4">
            <Link to={`/select-role`}>
              <IonButton expand="block" fill="solid">
                <div className="flex w-full flex-row items-center justify-center">
                  <div className="mx-2 text-center text-xl">{intl.formatMessage(messages.nextLabel)}</div>
                </div>
              </IonButton>
            </Link>
          </div>

          {/*<IonButton className="mt-auto place-self-start" fill="clear" routerLink="/settings">*/}
          {/*  <IonIcon slot="start" icon={settings}></IonIcon>*/}
          {/*  <div className="ml-2">{intl.formatMessage(messages.settings)}</div>*/}
          {/*</IonButton>*/}
        </div>
      </IonContent>
    </IonPage>
  )
}
