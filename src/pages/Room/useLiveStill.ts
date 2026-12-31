// The small picture of what a live screen is showing now (owner, 23 Dec: "a (small, perhaps not perfectly fluent)
// snapshot of the current screen on each of these live panels"): room_service's still.jpg, asked for again a few
// seconds after the last one came, only while the card is on view in a page that's being looked at. The last picture
// stays until the next has loaded, so it never blinks; null until the first, or when none can be had.

import { useEffect, useState, type RefObject } from "react";

const AGAIN_MS = 4000;
const AFTER_A_MISS_MS = 12000;

export function useLiveStill(url: string | null, session: string | null, box: RefObject<HTMLElement>): string | null {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    setSrc(null); // another session: the old one's picture says nothing about it
    if (!url || !session) return;
    let timer: number | undefined;
    let loading: AbortController | null = null;
    let shownNow: string | null = null;
    let onView = typeof IntersectionObserver === "undefined";

    const next = (ms: number) => {
      window.clearTimeout(timer);
      timer = window.setTimeout(load, ms);
    };
    const load = async () => {
      if (loading || !onView || document.hidden) return; // coming back on view starts it again
      const mine = (loading = new AbortController());
      let ok = false;
      try {
        const r = await fetch(`${url}?t=${Date.now()}`, { signal: mine.signal });
        const pic = r.ok ? await r.blob() : null;
        if (loading !== mine) return;
        if (pic) {
          const was = shownNow;
          setSrc((shownNow = URL.createObjectURL(pic)));
          if (was) window.setTimeout(() => URL.revokeObjectURL(was), 1000); // once the new one is up
          ok = true;
        }
      } catch {
        if (loading !== mine) return;
      }
      loading = null;
      next(ok ? AGAIN_MS : AFTER_A_MISS_MS);
    };
    const shown = () => {
      if (!document.hidden) next(0);
    };
    document.addEventListener("visibilitychange", shown);
    let io: IntersectionObserver | undefined;
    if (onView || !box.current) {
      onView = true;
      next(0);
    } else {
      io = new IntersectionObserver((es) => {
        onView = es[es.length - 1].isIntersecting;
        if (onView) next(0);
      });
      io.observe(box.current);
    }
    return () => {
      loading?.abort();
      loading = null;
      if (shownNow) URL.revokeObjectURL(shownNow);
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", shown);
      io?.disconnect();
    };
  }, [url, session, box]);

  return src;
}
