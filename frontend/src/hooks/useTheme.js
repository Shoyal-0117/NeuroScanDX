import { useEffect, useState } from "react";

const KEY = "neuroscandx-theme";
const BAR = { dark: "#233140", light: "#ffffff" }; // the header, --color-panel in index.css

function savedTheme() {
  try {
    return localStorage.getItem(KEY) === "light" ? "light" : "dark";
  } catch {
    return "dark"; // some private windows block storage
  }
}

/** Dark is the default. The choice is remembered in this browser. */
export function useTheme() {
  const [theme, setTheme] = useState(savedTheme);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.querySelector("meta[name=theme-color]")?.setAttribute("content", BAR[theme]);
    try {
      localStorage.setItem(KEY, theme);
    } catch {
      // The switch still works for this visit.
    }
  }, [theme]);
  return [theme, setTheme];
}
