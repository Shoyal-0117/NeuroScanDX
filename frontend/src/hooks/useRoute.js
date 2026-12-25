import { useSyncExternalStore } from "react";

function subscribe(listener) {
  window.addEventListener("hashchange", listener);
  return () => window.removeEventListener("hashchange", listener);
}

/** The page name from the address, for example "history" from "#/history". */
export const useRoute = () =>
  useSyncExternalStore(subscribe, () => window.location.hash.replace(/^#\/?/, "") || "home");

export const goTo = (page) => {
  window.location.hash = `/${page}`;
};
