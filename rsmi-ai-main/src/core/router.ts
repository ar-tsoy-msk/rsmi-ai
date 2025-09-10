import type { History, LocationDescriptor } from "history"
import { attach, createEvent, sample } from "effector"
import { createGate, useGate } from "effector-react"
import { useHistory } from "react-router-dom"

export const RouterHistoryGate = createGate<History>()

export const RouterHistoryHolder = () => {
  const history = useHistory()

  useGate(RouterHistoryGate, history)

  return null
}

export const push = createEvent<LocationDescriptor<unknown>>()
export const replace = createEvent<LocationDescriptor<unknown>>()

export const pushFx = attach({
  source: RouterHistoryGate.state,
  effect: (history, location: LocationDescriptor<unknown>) => history.push(location),
})

export const replaceFx = attach({
  source: RouterHistoryGate.state,
  effect: (history, location: LocationDescriptor<unknown>) => history.replace(location),
})

sample({
  clock: push,
  target: pushFx,
})

sample({
  clock: replace,
  target: replaceFx,
})
