import { IonButton, IonButtons, IonHeader, IonIcon, IonMenuButton, IonMenuToggle, IonToolbar } from "@ionic/react"
import {language} from "ionicons/icons";

export function MainHeader() {
  return (
    <IonHeader collapse="fade">
      <IonToolbar>
        <IonButtons slot="start">
          <IonMenuButton menu="settings-menu" />
        </IonButtons>
        <IonButtons slot="end">
          <IonMenuToggle menu="language-menu">
            <IonButton>
              <IonIcon slot="start" icon={language} />
            </IonButton>
          </IonMenuToggle>
        </IonButtons>
      </IonToolbar>
    </IonHeader>
  )
}