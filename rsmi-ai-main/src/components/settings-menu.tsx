import { IonContent, IonMenu, useIonRouter } from "@ionic/react"
import { useUnit } from "effector-react"
import { $role, roleChanged } from "../meetings/units.ts"
import { menuController } from "@ionic/core/components"
import { defineMessages, useIntl } from "react-intl"

const messages = defineMessages({
  settings: {
    id: "settings_menu.settings",
    defaultMessage: "Settings",
  },
  logout: {
    id: "settings_menu.logout",
    defaultMessage: "Logout",
  },
})

export default function SettingsMenu() {
  const intl = useIntl()

  const router = useIonRouter()
  const role = useUnit({ value: $role, onChange: roleChanged })

  const goToSettings = () => {
    router.push("/settings")
    menuController.close("settings-menu")
  }

  const logout = () => {
    role.onChange(null)
    router.push("/select-language")
    menuController.close("settings-menu")
  }

  return (
    <IonMenu menuId="settings-menu" contentId="main-content">
      <IonContent className="ion-padding">
        <div className="flex w-full flex-col">
          <button className="menu-button ion-padding text-start" onClick={goToSettings}>
            {intl.formatMessage(messages.settings)}
          </button>
          <button className="menu-button ion-padding text-start" onClick={logout}>
            {intl.formatMessage(messages.logout)}
          </button>
        </div>
      </IonContent>
    </IonMenu>
  )
}
