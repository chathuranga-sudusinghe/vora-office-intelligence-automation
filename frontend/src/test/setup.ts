import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

const systemThemeListeners = new Set<(event: MediaQueryListEvent) => void>();
let systemPrefersDark = false;

Object.defineProperty(window, "matchMedia", {
  configurable: true,
  value: (query: string): MediaQueryList =>
    ({
      matches:
        query === "(prefers-color-scheme: dark)" && systemPrefersDark,
      media: query,
      onchange: null,
      addEventListener: (
        type: string,
        listener: EventListenerOrEventListenerObject,
      ) => {
        if (type === "change") {
          systemThemeListeners.add(
            listener as (event: MediaQueryListEvent) => void,
          );
        }
      },
      removeEventListener: (
        type: string,
        listener: EventListenerOrEventListenerObject,
      ) => {
        if (type === "change") {
          systemThemeListeners.delete(
            listener as (event: MediaQueryListEvent) => void,
          );
        }
      },
      addListener: (
        listener: ((event: MediaQueryListEvent) => void) | null,
      ) => {
        if (listener !== null) {
          systemThemeListeners.add(listener);
        }
      },
      removeListener: (
        listener: ((event: MediaQueryListEvent) => void) | null,
      ) => {
        if (listener !== null) {
          systemThemeListeners.delete(listener);
        }
      },
      dispatchEvent: () => true,
    }) as MediaQueryList,
});

export function setSystemPrefersDark(matches: boolean): void {
  systemPrefersDark = matches;
  const event = new Event("change") as MediaQueryListEvent;
  systemThemeListeners.forEach((listener) => listener(event));
}

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
  document.documentElement.style.removeProperty("color-scheme");
  systemThemeListeners.clear();
  systemPrefersDark = false;
});
