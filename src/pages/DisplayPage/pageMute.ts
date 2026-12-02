// This page's own mute (owner, 2 Dec: "we need a mute toggle on the mouseover screen control"): the hover panel's
// Sound toggle. Silences what this page plays (the karaoke's songs and its background music) on top of the karaoke's
// own mute (settings.muted), with the clocks running on. For this tab only (sessionStorage): a reload keeps it, a
// closed tab forgets it, so a screen is never left silent by a mute nobody can see.
import { useSyncExternalStore } from "react";

const KEY = "sm-display-muted";
let muted = (() => {
  try {
    return sessionStorage.getItem(KEY) === "1";
  } catch {
    return false;
  }
})();
const subs = new Set<() => void>();

export const pageMuted = (): boolean => muted;

export function setPageMuted(m: boolean): void {
  if (m === muted) return;
  muted = m;
  try {
    sessionStorage.setItem(KEY, m ? "1" : "0");
  } catch {
    /* private mode: this page load only */
  }
  subs.forEach((f) => f());
}

export function onPageMute(f: () => void): () => void {
  subs.add(f);
  return () => subs.delete(f);
}

export const usePageMuted = (): boolean => useSyncExternalStore(onPageMute, pageMuted);
