import { IonContent, IonMenu, useIonRouter } from "@ionic/react"
import { useUnit } from "effector-react"
import { $role, roleChanged } from "../meetings/units.ts"
import { menuController } from "@ionic/core/components"

export default function SettingsMenu() {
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
            Settings
          </button>
          <button className="menu-button ion-padding text-start" onClick={logout}>
            Logout
          </button>
        </div>
      </IonContent>
    </IonMenu>
  )
}
