import { IonContent, IonMenu } from "@ionic/react"
import { config } from "../config.ts"
import { useUnit } from "effector-react"
import { $language, languageChanged } from "../meetings/units.ts"
import type { Language } from "../types.ts"
import { menuController } from "@ionic/core/components"

export default function LanguageMenu() {
  const language = useUnit({ value: $language, onChange: languageChanged })

  const setLanguage = (value: Language) => {
    language.onChange(value)
    menuController.close("language-menu")
  }

  return (
    <IonMenu menuId="language-menu" contentId="main-content">
      <IonContent className="ion-padding">
        <div className="flex w-full flex-col">
          {config.languages.map(({ value, label }) => (
            <button className="menu-button text-start ion-padding" onClick={() => setLanguage(value)} key={value}>
              {label}
            </button>
          ))}
        </div>
      </IonContent>
    </IonMenu>
  )
}
