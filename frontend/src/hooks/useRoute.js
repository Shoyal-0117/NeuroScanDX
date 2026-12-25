import { useSyncExternalStore } from "react";

function subscribe(listener) {
  window.addEventListener("hashchange", listener);
  return () => window.removeEventListener("hashchange", listener);
}

/** The part of the address after "#/", for example "history" or "patients/12". */
export const useRoute = () =>
  useSyncExternalStore(subscribe, () => window.location.hash.replace(/^#\/?/, "") || "home");

export const goTo = (page) => {
  window.location.hash = `/${page}`;
};
