// "Throttle GPU" (owner, 4 Dec: "a user-controllable toggle ... leave it off for now, but then I can flip on
// 'throttle gpu' if I need to on the night"): with the director's controls in the Room page's Look fold, as it only
// changes what the director picks (owner, 23 Dec: "it should be within the a.d. control panel"). On = the
// screens' own picks take the scenes and effects that are heavy on the room's slowest GPU far less often (the
// renderer's throttle.py; ones rated well in the Scene library are left alone, nothing is banned, a person can still
// pick anything). It changes the picks that follow; what is on a screen now stays. Read every 15 s while the page is
// visible (GET /renderer/api/throttle through room_service's pass-through); a tap shows at once and is sent.
// A site with no renderer answers nothing, and the row is not drawn.

import { useCallback, useEffect, useState } from "react";
import { Switch } from "@/components/ui/switch";
import { explainError, type RoomApi } from "./api";
import type { ThrottleGpuView } from "./types";

const POLL_MS = 15_000;

export interface ThrottleGpu {
  /** null until the renderer has answered once (or it has no such switch). */
  view: ThrottleGpuView | null;
  on: boolean;
  err: string | null;
  set: (on: boolean) => void;
}

export function useThrottleGpu(api: RoomApi, enabled: boolean): ThrottleGpu {
  const [view, setView] = useState<ThrottleGpuView | null>(null);
  const [want, setWant] = useState<boolean | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!enabled) return;
    let alive = true;
    let ctl: AbortController | null = null;
    const read = async () => {
      if (document.visibilityState === "hidden") return;
      ctl?.abort();
      ctl = new AbortController();
      try {
        const v = await api.throttleGpu(ctl.signal);
        if (alive && v && v.available !== false) setView(v);
      } catch {
        /* can't tell: keep what it last said */
      }
    };
    void read();
    const id = window.setInterval(() => void read(), POLL_MS);
    const onVis = () => document.visibilityState === "visible" && void read();
    document.addEventListener("visibilitychange", onVis);
    return () => {
      alive = false;
      ctl?.abort();
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", onVis);
    };
  }, [api, enabled]);
  const set = useCallback(
    (on: boolean) => {
      setWant(on);
      setErr(null);
      api
        .setThrottleGpu(on)
        .then((v) => {
          if (v) setView(v);
          setWant(null);
        })
        .catch((e) => {
          setWant(null);
          setErr(`That didn't go through: ${explainError(e)}`);
        });
    },
    [api],
  );
  return { view, on: want ?? !!view?.on, err, set };
}

export function ThrottleGpuSwitch({ t, className }: { t: ThrottleGpu; className?: string }) {
  if (!t.view) return null;
  return (
    <div className={className} data-testid="throttle-gpu">
      <label className="flex min-h-11 items-center justify-between gap-3 rounded-xl border border-stone-200 bg-white px-3 py-1.5">
        <span className="min-w-0">
          <span className="block text-[15px] font-medium">Throttle GPU</span>
          <span className="block text-sm leading-snug text-muted-foreground" data-testid="throttle-gpu-line">
            Picks heavy scenes less often, to stop stutter.
          </span>
        </span>
        <Switch aria-label="Throttle GPU" data-testid="throttle-gpu-switch" checked={t.on} onCheckedChange={t.set} />
      </label>
      {t.err && <p className="mt-1 text-sm text-rose-700">{t.err}</p>}
    </div>
  );
}
