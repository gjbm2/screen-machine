// Today's art, replayed in the app (owner, 30 Nov: "it should show me a view of the screen in something like Loope view
// and then it should allow me to replay today. Not on the actual screen"). A full-window view of the screen's picture;
// Replay today walks from it round the day's set and back (GET /api/buckets/<screen>/replay-day, the same walk the
// screens' Replay_day trigger makes): each change plays its transition clip to the end, or cross-fades when the pair
// has none, then rests a moment on the new picture. Nothing is sent to the TVs.
import { useCallback, useEffect, useRef, useState } from "react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { ChevronLeft, ChevronRight, Pause, Play, RotateCcw, X } from "lucide-react";
import { requestJson } from "@/shared/http/client";
import { cn } from "@/lib/utils";

interface Step {
  name: string;
  url: string;
  thumb: string;
  transition: { url: string; seconds: number | null; idea?: string | null } | null;
}
interface DayReplay {
  screen: string;
  theme: string | null;
  steps: Step[];
}

const DWELL_MS = 3000; // the rest on each picture, as the screens' replay
const FADE_MS = 1500; // a change without a transition

type Phase = "idle" | "go" | "transition" | "fade" | "dwell" | "done";

export function ReplayDayModal({
  screenId,
  name,
  open,
  onOpenChange,
}: {
  screenId: string;
  name: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const [data, setData] = useState<DayReplay | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [i, setI] = useState(0); // the picture showing
  const [phase, setPhase] = useState<Phase>("idle");
  const [paused, setPaused] = useState(false);
  const [fadeIn, setFadeIn] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clear = () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
  };

  useEffect(() => {
    if (!open) return;
    let alive = true;
    setData(null);
    setError(null);
    setI(0);
    setPhase("idle");
    setPaused(false);
    requestJson<DayReplay>(`/buckets/${encodeURIComponent(screenId)}/replay-day`, { cache: "no-store" }, "Couldn't read today's pictures")
      .then((d) => alive && setData(d))
      .catch((e) => alive && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      alive = false;
      clear();
    };
  }, [open, screenId]);

  const steps = data?.steps ?? [];
  const last = steps.length - 1;
  const next = steps[i + 1];

  // Start the change to i + 1: its transition, else a cross-fade.
  const change = useCallback(() => {
    clear();
    if (i >= last) {
      setPhase("done");
      return;
    }
    if (steps[i + 1]?.transition) setPhase("transition");
    else {
      setFadeIn(false);
      setPhase("fade");
      requestAnimationFrame(() => requestAnimationFrame(() => setFadeIn(true)));
    }
  }, [i, last, steps]);

  const arrive = useCallback(() => {
    clear();
    setI((n) => n + 1);
    setPhase("dwell");
  }, []);

  // The clock: a fade lands after FADE_MS, a dwell moves on after DWELL_MS. A transition lands when its clip ends.
  useEffect(() => {
    if (paused) return;
    if (phase === "fade") timer.current = setTimeout(arrive, FADE_MS);
    else if (phase === "dwell") timer.current = setTimeout(change, DWELL_MS);
    return clear;
  }, [phase, paused, arrive, change]);

  useEffect(() => {
    const v = videoRef.current;
    if (!v || phase !== "transition") return;
    if (paused) v.pause();
    else void v.play().catch(() => arrive());
  }, [phase, paused, arrive]);

  // Replay today: from the first picture (the one the screen shows) straight into the first change.
  const play = () => {
    if (phase === "idle" || phase === "done") {
      clear();
      setI(0);
      setPaused(false);
      setPhase("go");
      return;
    }
    setPaused((p) => !p);
  };
  useEffect(() => {
    if (phase === "go" && i === 0) change();
  }, [phase, i, change]);

  const jump = (to: number) => {
    clear();
    setPhase(phase === "idle" || phase === "done" ? phase : "dwell");
    setI(Math.max(0, Math.min(last, to)));
  };

  const running = phase === "transition" || phase === "fade" || phase === "dwell";
  const cur = steps[i];
  const where = steps.length ? `${Math.min(i + 1, steps.length - 1) || 1} / ${Math.max(steps.length - 1, 1)}` : "";

  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Content
          className="fixed inset-0 z-50 flex h-[100dvh] w-screen flex-col overflow-hidden bg-neutral-950 text-white outline-none"
          onKeyDown={(e) => {
            if (e.key === " ") {
              e.preventDefault();
              play();
            } else if (e.key === "ArrowRight") jump(i + 1);
            else if (e.key === "ArrowLeft") jump(i - 1);
          }}
        >
          <DialogPrimitive.Title className="sr-only">Replay today on {name}</DialogPrimitive.Title>
          <div className="flex items-center gap-3 px-4 py-3">
            <div className="min-w-0 flex-1">
              <div className="text-[15px] font-semibold">{name} · today</div>
              <div className="truncate text-[13px] text-white/60">
                {error ?? data?.theme ?? (data ? `${Math.max(steps.length - 1, 0)} pictures` : "Loading…")}
              </div>
            </div>
            <DialogPrimitive.Close
              aria-label="Close"
              className="grid h-10 w-10 place-items-center rounded-full bg-white/10 hover:bg-white/20"
            >
              <X className="h-5 w-5" />
            </DialogPrimitive.Close>
          </div>

          {/* The screen: 16:9, the picture under, the transition or the next picture fading in over it. */}
          <div className="relative flex min-h-0 flex-1 items-center justify-center px-2">
            <div className="relative aspect-video max-h-full w-full max-w-[calc((100dvh-9rem)*16/9)] overflow-hidden rounded-md bg-black">
              {cur && <img src={cur.url} alt="" className="absolute inset-0 h-full w-full object-contain" />}
              {phase === "fade" && next && (
                <img
                  src={next.url}
                  alt=""
                  className={cn(
                    "absolute inset-0 h-full w-full object-contain transition-opacity ease-in-out",
                    fadeIn ? "opacity-100" : "opacity-0",
                  )}
                  style={{ transitionDuration: `${FADE_MS}ms` }}
                />
              )}
              {phase === "transition" && next?.transition && (
                <video
                  key={next.transition.url}
                  ref={videoRef}
                  src={next.transition.url}
                  muted
                  playsInline
                  autoPlay
                  onEnded={arrive}
                  onError={arrive}
                  className="absolute inset-0 h-full w-full object-contain"
                />
              )}
              {/* the next transition, fetched ahead */}
              {steps[i + 2]?.transition && phase !== "transition" && (
                <link rel="preload" as="video" href={steps[i + 2]!.transition!.url} />
              )}
              {!data && !error && <div className="absolute inset-0 grid place-items-center text-white/60">Loading…</div>}
              {data && steps.length < 2 && (
                <div className="absolute inset-0 grid place-items-center text-white/70">No pictures for today yet.</div>
              )}
            </div>
          </div>

          <div className="flex items-center justify-center gap-3 px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3">
            <button
              aria-label="Previous picture"
              onClick={() => jump(i - 1)}
              disabled={!steps.length || i === 0}
              className="grid h-11 w-11 place-items-center rounded-full bg-white/10 hover:bg-white/20 disabled:opacity-30"
            >
              <ChevronLeft className="h-5 w-5" />
            </button>
            <button
              onClick={play}
              disabled={steps.length < 2}
              data-testid={`replay-day-play-${screenId}`}
              className="flex h-11 items-center gap-2 rounded-full bg-teal-600 px-5 text-[15px] font-semibold hover:bg-teal-500 disabled:opacity-40"
            >
              {phase === "done" ? (
                <>
                  <RotateCcw className="h-5 w-5" /> Replay again
                </>
              ) : running && !paused ? (
                <>
                  <Pause className="h-5 w-5" /> Pause
                </>
              ) : (
                <>
                  <Play className="h-5 w-5" /> {running ? "Resume" : "Replay today"}
                </>
              )}
            </button>
            <button
              aria-label="Next picture"
              onClick={() => jump(i + 1)}
              disabled={!steps.length || i >= last}
              className="grid h-11 w-11 place-items-center rounded-full bg-white/10 hover:bg-white/20 disabled:opacity-30"
            >
              <ChevronRight className="h-5 w-5" />
            </button>
            <span className="w-14 text-center text-[13px] tabular-nums text-white/60">{running || phase === "done" ? where : ""}</span>
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
