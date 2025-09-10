import { Share } from "@capacitor/share"
import { QRCode } from "antd"
import { defineMessages, useIntl } from "react-intl"
import { config } from "../config"
import { IonButton, IonIcon } from "@ionic/react"
import { shareOutline } from "ionicons/icons"
import { toast } from "../core/toast"
import { useUnit } from "effector-react"

const messages = defineMessages({
  qrCodeDescription: {
    id: "meeting_id.qr_code_description",
    defaultMessage: "Scan this code to create interpreter session",
  },

  meetingIdTitle: {
    id: "meeting_id.title",
    defaultMessage: "Meeting ID",
  },

  share: {
    id: "meeting_id.share",
    defaultMessage: "Share",
  },

  copied: {
    id: "meeting_id.copied",
    defaultMessage: "Copied to clipboard",
  },
})
type Props = {
  roomId: string
  description?: string
}

export const MeetingConnectionInfo = ({ roomId, description }: Props) => {
  const intl = useIntl()

  const showToast = useUnit(toast)

  const meetingUrl = `${config.webAppUrl}/#/join?room=${roomId}`

  const desc = description ?? intl.formatMessage(messages.qrCodeDescription)

  return (
    <div className="mt-2 flex flex-row justify-between gap-4 rounded-lg bg-gray-100 p-2">
      <div>
        <QRCode value={meetingUrl} />
      </div>

      <div className="flex flex-1 flex-col gap-2">
        <div className="flex flex-row justify-between gap-2 text-lg font-bold text-gray-500">
          {intl.formatMessage(messages.meetingIdTitle)}

          <IonButton
            onClick={async () => {
              await Share.share({
                title: "Share Meeting ID",
                text: meetingUrl,
              })
            }}
            fill="outline"
            size="small"
          >
            <IonIcon slot="start" icon={shareOutline} />
          </IonButton>
        </div>

        <div
          className="text-3xl font-bold"
          onClick={() => {
            navigator.clipboard.writeText(meetingUrl)
            showToast(intl.formatMessage(messages.copied))
          }}
        >
          {roomId}

          <div className="text-sm text-gray-500">{desc}</div>
        </div>
      </div>
    </div>
  )
}
