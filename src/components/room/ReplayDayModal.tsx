// Today's art, replayed in the app (owner, 30 Nov: "it should show me a view of the screen in something like Loope view
// and then it should allow me to replay today. Not on the actual screen"). A full-window view of the screen's picture;
// Replay today walks from it round the day's set and back (GET /api/buckets/<screen>/replay-day, the same walk the
// screens' Replay_day trigger makes): each change plays its transition clip to the end and fades off it onto the new
// picture, as the TV page does (or cross-fades when the pair has none), then rests a moment. Nothing is sent to the TVs.
//
// No flicker between steps: every picture is in the page from the start (stacked, only the current one shown), so a
// change never waits on a load; the clip fades in once it is actually playing, over the picture it starts from, as it
// does on the TVs (owner, 8 Dec: "I'd have expected a smooth cross-fade between still and mp4"; it cut in at once, so
// any difference between the drawn clip and its picture showed as a jump).
import { useCallback, useEffect, useRef, useState } from "react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { ChevronLeft, ChevronRight, Maximize, Minimize, Pause, Play, RotateCcw, X } from "lucide-react";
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
  day: string;
  /** The days it can replay, newest first (YYYY-MM-DD). */
  days: string[];
  theme: string | null;
  steps: Step[];
}

const DWELL_MS = 1000; // the rest on each picture, as the screens' replay (owner, 1 Dec: shorter)
const FADE_MS = 1500; // a change without a transition
const IN_MS = 1200; // the clip's fade in over the picture it starts from (the TV page's TransitionLayer IN_MS)
const OUT_MS = 1800; // the fade off a transition's last frame onto the picture (the TV page's TransitionLayer OUT_MS)
const CLIP_MS = 15000; // a clip whose length isn't known (transitions.PLAY_S)

// idle: the screen's picture, not playing. transition: the clip plays. out: it fades off onto the new picture.
// fade: the new picture fades in (no clip). dwell: resting on the picture. done: back where it started.
type Phase = "idle" | "transition" | "out" | "fade" | "dwell" | "done";

/** "Today", "Yesterday", else e.g. "Sat 28 Nov". */
const dayLabel = (d: string) => {
  const t = new Date();
  const iso = (x: Date) => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
  if (d === iso(t)) return "Today";
  t.setDate(t.getDate() - 1);
  if (d === iso(t)) return "Yesterday";
  return new Date(`${d}T12:00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
};

const fmt = (ms: number) => {
  const s = Math.max(0, Math.round(ms / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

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
  const [day, setDay] = useState<string | null>(null); // null: today
  const [error, setError] = useState<string | null>(null);
  const [i, setI] = useState(0); // the picture showing
  const [phase, setPhase] = useState<Phase>("idle");
  const [paused, setPaused] = useState(false);
  const [clipOn, setClipOn] = useState(false); // the clip has a frame up (until then the picture shows through)
  const [fadeOn, setFadeOn] = useState(false); // the fading layer has started its fade
  const [progress, setProgress] = useState(0); // ms into the whole replay
  const videoRef = useRef<HTMLVideoElement | null>(null);
  // Full screen (owner, 30 Nov: "where is the full screen button?"): the whole view, controls included.
  const rootRef = useRef<HTMLDivElement | null>(null);
  const [full, setFull] = useState(false);
  useEffect(() => {
    const on = () => setFull(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange", on);
    return () => document.removeEventListener("fullscreenchange", on);
  }, []);
  const toggleFull = () => {
    if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
    else void rootRef.current?.requestFullscreen?.().catch(() => undefined);
  };
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  // The phase's own clock, stopped while paused: elapsed = now - start (start moves on by each pause's length).
  const phaseStart = useRef(0);
  const pausedAt = useRef<number | null>(null);
  // Speed (owner, 30 Nov: "add a speed controller"): clips play faster, rests and fades are shorter. The phase clock
  // counts the replay's own time (real time x speed), so a change of speed mid-phase carries on from where it was.
  const [speed, setSpeedState] = useState(1);
  const speedRef = useRef(1);
  const setSpeed = (x: number) => {
    const now = pausedAt.current ?? performance.now();
    const done = (now - phaseStart.current) * speedRef.current;
    phaseStart.current = now - done / x;
    speedRef.current = x;
    setSpeedState(x);
  };

  const clear = () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
  };
  const phaseElapsed = () => ((pausedAt.current ?? performance.now()) - phaseStart.current) * speedRef.current;

  useEffect(() => {
    if (!open) setDay(null);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    let alive = true;
    setData(null);
    setError(null);
    setI(0);
    setPhase("idle");
    setPaused(false);
    setProgress(0);
    const q = day ? `?day=${encodeURIComponent(day)}` : "";
    requestJson<DayReplay>(`/buckets/${encodeURIComponent(screenId)}/replay-day${q}`, { cache: "no-store" }, "Couldn't read the day's pictures")
      .then((d) => alive && setData(d))
      .catch((e) => alive && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      alive = false;
      clear();
    };
  }, [open, screenId, day]);

  const steps = data?.steps ?? [];
  const last = steps.length - 1;

  // The plan, for the progress bar: change k (k = 1..last, from picture k-1 to k) takes its clip and the fade off it
  // (or the cross-fade), then the rest (none after the last).
  const clipMs = (k: number) => {
    const t = steps[k]?.transition;
    return t ? (t.seconds ? t.seconds * 1000 : CLIP_MS) : 0;
  };
  const changeMs = (k: number) => (steps[k]?.transition ? clipMs(k) + OUT_MS : FADE_MS);
  const stepMs = (k: number) => changeMs(k) + (k < last ? DWELL_MS : 0);
  const before = (k: number) => {
    let s = 0;
    for (let j = 1; j < k; j++) s += stepMs(j);
    return s;
  };
  const total = last > 0 ? before(last + 1) : 0;

  const go = useCallback((p: Phase) => {
    clear();
    phaseStart.current = performance.now();
    pausedAt.current = null;
    setPhase(p);
  }, []);

  // Start the change to i + 1: its clip, else a cross-fade.
  const change = useCallback(() => {
    if (i >= last) return go("done");
    setClipOn(false);
    setFadeOn(false);
    if (steps[i + 1]?.transition) go("transition");
    else {
      go("fade");
      requestAnimationFrame(() => requestAnimationFrame(() => setFadeOn(true)));
    }
  }, [i, last, steps, go]);

  // The clip ended: the new picture goes up under its last frame, which fades away.
  const clipEnded = useCallback(() => {
    setI((n) => n + 1);
    setFadeOn(false);
    go("out");
    requestAnimationFrame(() => requestAnimationFrame(() => setFadeOn(true)));
  }, [go]);

  const landed = useCallback(() => {
    setI((n) => n + 1);
    go("dwell");
  }, [go]);

  // The timed phases, resumed with what is left of them after a pause.
  useEffect(() => {
    if (paused) return;
    const left = (ms: number) => Math.max(0, ms - phaseElapsed()) / speedRef.current;
    if (phase === "fade") timer.current = setTimeout(landed, left(FADE_MS));
    else if (phase === "out") timer.current = setTimeout(() => go(i >= last ? "done" : "dwell"), left(OUT_MS));
    else if (phase === "dwell") timer.current = setTimeout(change, left(DWELL_MS));
    return clear;
  }, [phase, paused, landed, change, go, i, last, speed]);

  useEffect(() => {
    const v = videoRef.current;
    if (!v || phase !== "transition") return;
    v.playbackRate = speed;
    if (paused) v.pause();
    else void v.play().catch(clipEnded);
  }, [phase, paused, clipEnded, speed]);

  // The bar, about ten times a second.
  useEffect(() => {
    if (phase === "idle") return setProgress(0);
    if (phase === "done") return setProgress(total);
    const tick = () => {
      const e = phaseElapsed();
      let at: number;
      if (phase === "transition") at = before(i + 1) + Math.min(clipMs(i + 1), (videoRef.current?.currentTime ?? 0) * 1000);
      else if (phase === "fade") at = before(i + 1) + Math.min(FADE_MS, e);
      else if (phase === "out") at = before(i) + clipMs(i) + Math.min(OUT_MS, e);
      else at = before(i) + changeMs(i) + Math.min(DWELL_MS, e); // dwell, on picture i
      setProgress(Math.min(total, at));
    };
    tick();
    const id = setInterval(tick, 100);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, i, total]);

  // Replay today: from the first picture (the one the screen shows) straight into the first change.
  const [kick, setKick] = useState(0);
  const isToday = !data || dayLabel(data.day) === "Today";
  const play = () => {
    if (phase === "idle" || phase === "done") {
      clear();
      setI(0);
      setPaused(false);
      setKick((n) => n + 1);
      return;
    }
    if (paused) {
      if (pausedAt.current !== null) phaseStart.current += performance.now() - pausedAt.current;
      pausedAt.current = null;
      setPaused(false);
    } else {
      pausedAt.current = performance.now();
      setPaused(true);
    }
  };
  useEffect(() => {
    if (kick && i === 0) change();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kick]);

  const jump = (to: number) => {
    const k = Math.max(0, Math.min(last, to));
    clear();
    setI(k);
    setClipOn(false);
    setFadeOn(false);
    if (phase === "idle") return;
    go(k >= last ? "done" : "dwell");
  };

  const running = phase !== "idle" && phase !== "done";
  const fadingIn = phase === "fade" ? i + 1 : -1; // the picture fading in over the current one
  const clip = phase === "transition" || phase === "out" ? steps[phase === "transition" ? i + 1 : i]?.transition : null;

  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Content
          ref={rootRef}
          className="fixed inset-0 z-50 flex h-[100dvh] w-screen flex-col overflow-hidden bg-neutral-950 text-white outline-none"
          onKeyDown={(e) => {
            if (e.key === "f" || e.key === "F") toggleFull();
            else if (e.key === " ") {
              e.preventDefault();
              play();
            } else if (e.key === "ArrowRight") jump(i + 1);
            else if (e.key === "ArrowLeft") jump(i - 1);
          }}
        >
          <DialogPrimitive.Title className="sr-only">Replay a day on {name}</DialogPrimitive.Title>
          <div className="flex items-center gap-3 px-4 py-3">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 text-[15px] font-semibold">
                <span>{name}</span>
                {data && data.days.length > 0 ? (
                  <select
                    aria-label="Day to replay"
                    data-testid={`replay-day-pick-${screenId}`}
                    value={data.day}
                    onChange={(e) => setDay(e.target.value)}
                    className="rounded-lg border border-white/20 bg-white/10 px-2 py-1 text-[14px] font-semibold text-white"
                  >
                    {(data.days.includes(data.day) ? data.days : [data.day, ...data.days]).map((d) => (
                      <option key={d} value={d} className="bg-neutral-900">
                        {dayLabel(d)}
                      </option>
                    ))}
                  </select>
                ) : (
                  <span className="text-white/60">· today</span>
                )}
              </div>
              <div className="truncate text-[13px] text-white/60">
                {error ?? data?.theme ?? (data ? `${Math.max(last, 0)} pictures` : "Loading…")}
              </div>
            </div>
            <button
              onClick={toggleFull}
              aria-label={full ? "Leave full screen" : "Full screen"}
              title={full ? "Leave full screen" : "Full screen"}
              data-testid={`replay-day-full-${screenId}`}
              className="grid h-10 w-10 place-items-center rounded-full bg-white/10 hover:bg-white/20"
            >
              {full ? <Minimize className="h-5 w-5" /> : <Maximize className="h-5 w-5" />}
            </button>
            <DialogPrimitive.Close
              aria-label="Close"
              className="grid h-10 w-10 place-items-center rounded-full bg-white/10 hover:bg-white/20"
            >
              <X className="h-5 w-5" />
            </DialogPrimitive.Close>
          </div>

          {/* The screen: 16:9; every picture stacked (only the current one shown), the clip over them. */}
          <div className="relative flex min-h-0 flex-1 items-center justify-center px-2">
            <div className="relative aspect-video max-h-full w-full max-w-[calc((100dvh-11rem)*16/9)] overflow-hidden rounded-md bg-black">
              {steps.map((s, k) => (
                <img
                  key={k}
                  src={s.url}
                  alt=""
                  decoding="sync"
                  className={cn(
                    "absolute inset-0 h-full w-full object-contain",
                    k === i ? "z-10 opacity-100" : k === fadingIn ? "z-20 transition-opacity ease-in-out" : "z-0 opacity-0",
                    k === fadingIn && (fadeOn ? "opacity-100" : "opacity-0"),
                  )}
                  style={k === fadingIn ? { transitionDuration: `${FADE_MS / speed}ms` } : undefined}
                />
              ))}
              {clip && (
                <video
                  key={clip.url}
                  ref={videoRef}
                  src={clip.url}
                  muted
                  playsInline
                  autoPlay
                  preload="auto"
                  onPlaying={() => setClipOn(true)}
                  onLoadedMetadata={(e) => (e.currentTarget.playbackRate = speedRef.current)}
                  onEnded={clipEnded}
                  onError={() => (phase === "transition" ? clipEnded() : undefined)}
                  className={cn(
                    "absolute inset-0 z-30 h-full w-full object-contain transition-opacity ease-in-out",
                    phase === "out" ? (fadeOn ? "opacity-0" : "opacity-100") : clipOn ? "opacity-100" : "opacity-0",
                  )}
                  style={{ transitionDuration: `${(phase === "out" ? OUT_MS : IN_MS) / speed}ms` }}
                />
              )}
              {/* the next clip, fetched ahead */}
              {steps[i + 2]?.transition && <link rel="preload" as="video" href={steps[i + 2]!.transition!.url} />}
              {!data && !error && <div className="absolute inset-0 z-40 grid place-items-center text-white/60">Loading…</div>}
              {data && steps.length < 2 && (
                <div className="absolute inset-0 z-40 grid place-items-center text-white/70">No pictures for today yet.</div>
              )}
            </div>
          </div>

          <div className="flex items-center justify-center gap-3 px-4 pt-3">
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
                  <Play className="h-5 w-5" /> {running ? "Resume" : isToday ? "Replay today" : "Replay the day"}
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
            <div role="group" aria-label="Speed" className="ml-2 flex rounded-full bg-white/10 p-0.5" data-testid={`replay-day-speed-${screenId}`}>
              {[0.5, 1, 2, 4].map((x) => (
                <button
                  key={x}
                  onClick={() => setSpeed(x)}
                  aria-pressed={speed === x}
                  className={cn(
                    "h-10 min-w-[2.75rem] rounded-full px-2 text-[13px] font-semibold tabular-nums",
                    speed === x ? "bg-white text-neutral-900" : "text-white/75 hover:bg-white/10",
                  )}
                >
                  {x === 0.5 ? "½×" : `${x}×`}
                </button>
              ))}
            </div>
          </div>

          {/* The whole replay: a mark at each picture, time so far and in all. */}
          <div className="px-4 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3">
            <div className="mx-auto max-w-3xl">
              <div
                className="relative h-1.5 w-full overflow-hidden rounded-full bg-white/15"
                role="progressbar"
                aria-label="Replay progress"
                aria-valuemin={0}
                aria-valuemax={Math.round(total / 1000)}
                aria-valuenow={Math.round(progress / 1000)}
                data-testid={`replay-day-progress-${screenId}`}
              >
                <div
                  className="absolute inset-y-0 left-0 rounded-full bg-teal-500"
                  style={{ width: total ? `${(progress / total) * 100}%` : "0%" }}
                />
                {total > 0 &&
                  Array.from({ length: Math.max(last - 1, 0) }, (_, n) => (
                    <div
                      key={n}
                      className="absolute inset-y-0 w-px bg-neutral-950/70"
                      style={{ left: `${(before(n + 2) / total) * 100}%` }}
                    />
                  ))}
              </div>
              <div className="mt-1.5 flex justify-between text-[12px] tabular-nums text-white/60">
                <span>{fmt(progress)}</span>
                <span>{last > 0 ? `${Math.min(Math.max(i, 1), last)} of ${last}` : ""}</span>
                <span>{fmt(total)}</span>
              </div>
            </div>
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
