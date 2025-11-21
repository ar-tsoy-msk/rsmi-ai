import { defineMessages, useIntl } from "react-intl"

import { UserPreferences } from "./user-preferences"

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
    <div className="flex w-full flex-1 flex-col gap-4 p-4">
      <UserPreferences
        roomId={roomId}
        onSubmit={onSubmit}
        onError={onError}
        submitButtonLabel={intl.formatMessage(messages.joinButton)}
      />
    </div>
  )
}
