import { defineMessages, useIntl } from "react-intl"

import { UserPreferences } from "./user-preferences"
import { MeetingConnectionInfo } from "./meeting-connection-info"

const messages = defineMessages({
  joinButton: {
    id: "pre_join.join_button",
    defaultMessage: "Create visit",
  },
})

type PreJoinProps = {
  roomId: string
  onSubmit?: (values: { roomId: string }) => void
  onError?: (error: Error) => void
}

export function PreJoin({ roomId, onSubmit, onError }: PreJoinProps) {
  const intl = useIntl()

  return (
    <div className="lk-prejoin flex w-full flex-col gap-4">
      <div>
        <MeetingConnectionInfo roomId={roomId} />
      </div>

      <UserPreferences
        roomId={roomId}
        onSubmit={onSubmit}
        onError={onError}
        submitButtonLabel={intl.formatMessage(messages.joinButton)}
      />
    </div>
  )
}
