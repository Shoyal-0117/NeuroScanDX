import { useEffect, useState } from "react";

const KEY = "neuroscandx-theme";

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
    try {
      localStorage.setItem(KEY, theme);
    } catch {
      // The switch still works for this visit.
    }
  }, [theme]);
  return [theme, setTheme];
}
