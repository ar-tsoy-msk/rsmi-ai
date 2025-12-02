import "./ionic"
import "./init"

import "@livekit/components-styles"

import { StrictMode } from "react"
import ReactDOM from "react-dom/client"

import { App } from "./app"

import "./style.css"

const rootElement = document.getElementById("root")

if (!rootElement) {
  throw new Error("Failed to find the root element")
}

if (!rootElement.innerHTML) {
  const root = ReactDOM.createRoot(rootElement)

  root.render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
}
