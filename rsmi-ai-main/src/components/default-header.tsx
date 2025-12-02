import { IonBackButton, IonButton, IonButtons, IonHeader, IonIcon, IonMenuToggle, IonToolbar } from "@ionic/react"
import {language} from "ionicons/icons";

export function DefaultHeader() {
  return (
    <IonHeader collapse="fade">
      <IonToolbar>
        <IonButtons slot="start">
          <IonBackButton defaultHref="/" />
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