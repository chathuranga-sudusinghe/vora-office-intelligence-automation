import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { initializeTheme } from "./theme";
import "./styles.css";

initializeTheme();

const container = document.getElementById("root");
if (container === null) {
  throw new Error("The application root element is missing from index.html.");
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
