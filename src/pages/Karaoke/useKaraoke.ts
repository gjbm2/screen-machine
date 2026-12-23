// The karaoke's state, polled, and act(): do something, say how it went, look again. For the karaoke page and the Room
// page's karaoke block (KaraokeBlock.tsx).

import { useCallback, useEffect, useRef, useState } from "react";
import { karaoke, type KaraokeState } from "@/shared/api/karaoke";
import { setPhotos } from "./Singer";

const POLL_MS = 1500;

export type Act = (fn: () => Promise<unknown>, ok?: string) => Promise<void>;

/** `seen`: polls only while the tab can be seen (the Room page's block). */
export function useKaraoke({ seen = false }: { seen?: boolean } = {}) {
  const [st, setSt] = useState<KaraokeState | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  /** True during a drag: nothing is polled meanwhile. */
  const draggingRef = useRef(false);

  // The server's clock minus this one (s), from the reply's midpoint: the scrub bar runs on it between polls.
  const skewRef = useRef(0);
  const refresh = useCallback(async () => {
    if (draggingRef.current) return;
    try {
      const sent = Date.now();
      const s = await karaoke.state();
      skewRef.current = s.now - (sent + Date.now()) / 2000;
      if (!draggingRef.current) setSt(s);
      setPhotos(s.singer_photos, s.singer_riffs ?? {});
      setErr(null);
    } catch (e) {
      setErr(String((e as Error).message || e));
    }
  }, []);

  useEffect(() => {
    const poll = () => {
      if (!seen || document.visibilityState === "visible") void refresh();
    };
    poll();
    const t = window.setInterval(poll, POLL_MS);
    if (seen) document.addEventListener("visibilitychange", poll);
    return () => {
      window.clearInterval(t);
      document.removeEventListener("visibilitychange", poll);
    };
  }, [refresh, seen]);

  const act: Act = useCallback(
    async (fn, ok) => {
      try {
        await fn();
        if (ok) setToast(ok);
      } catch (e) {
        setToast(String((e as Error).message || e));
      }
      void refresh();
    },
    [refresh],
  );

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(null), 3500);
    return () => window.clearTimeout(t);
  }, [toast]);

  return { st, setSt, err, toast, act, skewRef, draggingRef };
}
