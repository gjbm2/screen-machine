// The hazer (owner, 3 Dec: "build it into the 'lighting' page where I'd expect to see a hazer unit (alongside the other
// machinery in the room) to control its current state, and then if I click set-up its config").
// HazerTile: its tile among the room's machinery on /lights (and the Room page's Lights fold): what it's doing in words,
// On (its socket, the smart plug: owner, 4 Dec: "missing a basic on/off control ... like all the other appliances have
// ... control for the smart plug first and foremost"), a level (Auto follows the mode), "It looks…" to correct the
// room's guess by eye, and Set up ›. Its socket has no tile of its own while this one works it.
// HazeRow: the haze by hand, on the top of /lights under the lamps' dimmer (owner, 4 Dec: "a SIMPLE way to change hazer
// level globally during the course of evening as we're not going to be able to calibrate ... modes can request it ...
// but in practice I'll set a global override"): one slider, the hazer's own output, kept whatever the mode until Auto.
// HazerSetup: Settings › Lights › Hazer: two checks done by eye that teach the room its haze (PUT
// /show/api/v1/haze/calibration, kept by show_service, never in the repo): how thick Light is, and how fast it clears.
// The show's model has no readback, so both are a person looking at the room: "This looks right", "Half gone".
// A check in progress is kept on this device, so a phone that closes the page picks it up again.

import { useEffect, useId, useState } from "react";
import { ChevronRight, CloudFog } from "lucide-react";
import { AppLink } from "@/components/nav/AppLink";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { cn } from "@/lib/utils";
import { explainError, storageGet, storageSet } from "@/pages/Room/api";
import { Notice, Spinner, Unroll } from "@/pages/Room/bits";
import { DeviceDisc } from "@/pages/Room/Devices";
import { LightPanel, LightTile } from "@/pages/Room/Fixtures";
import { CARD_CLASS, TAP_BUTTON_CLASS } from "@/pages/Room/theme";
import type { RoomDescribe } from "@/pages/Room/types";
import {
  allowedLevels,
  autoWords,
  barAt,
  cap,
  HAZE_LEVELS,
  hazeBlocker,
  hazeStatus,
  minutesLeft,
  type HazeApi,
  type HazeLevel,
  type HazeView,
} from "./haze";

export const HAZER_SETUP_URL = "/settings/lights#hazer";

const CHOICE = "flex min-h-11 items-center justify-center gap-1.5 rounded-xl border px-2 text-[15px] transition-colors disabled:opacity-60";
const chosen = (on: boolean) => (on ? "border-teal-300 bg-teal-50 font-semibold text-teal-900" : "border-stone-200 bg-white hover:bg-stone-50");
/** How long a switch just flipped shows before the room has reported it (as the other appliances: Room/Effects.tsx). */
const PENDING_MS = 8000;

/** The hazer's socket (its smart plug), as the room has it: on or off (null: not known), and how to switch it. */
export interface HazerSocket {
  on: boolean | null;
  /** Can't be switched now (not reachable), in words; null: it can. */
  why: string | null;
  set: (on: boolean) => Promise<unknown>;
}

const LINK = "min-h-9 text-sm text-stone-600 underline underline-offset-2 hover:text-stone-900 disabled:opacity-50";

/** How hazy the room is by the model's guess: a bar marked clear · light · medium · thick, the aim as a tick. */
export function HazeBar({ v }: { v: HazeView }) {
  const at = barAt(v.estimate_ml_m3, v.levels);
  const aim = v.want !== "off" ? barAt(v.target_ml_m3, v.levels) : null;
  return (
    <div aria-label="How hazy, by the room's guess" data-testid="haze-bar">
      <div className="relative h-2.5 rounded-full bg-stone-100">
        <div className="absolute inset-y-0 left-0 rounded-full bg-stone-400/70 transition-[width] duration-700" style={{ width: `${at * 100}%` }} />
        {aim !== null && <div className="absolute -inset-y-1 w-0.5 rounded bg-teal-600" style={{ left: `calc(${aim * 100}% - 1px)` }} title="Aiming for" />}
      </div>
      <div className="mt-1 flex justify-between text-[12px] text-muted-foreground">
        {["Clear", "Light", "Medium", "Thick"].map((w) => (
          <span key={w}>{w}</span>
        ))}
      </div>
    </div>
  );
}

/** The tile on /lights among the room's machinery, and its controls on a tap. */
/** The haze by hand: Auto (the mode's own level) or the hazer's output on a slider, which stays whatever the mode
 *  until Auto is pressed. In Auto the slider shows what the hazer is putting out now. Sliding it up while its socket
 *  is off switches the socket on too (as a level picked on its tile does). */
export function HazeRow({
  api,
  view,
  connected,
  socket,
  onView,
}: {
  api: HazeApi;
  view: HazeView;
  connected: boolean;
  socket?: HazerSocket | null;
  onView: (v: HazeView) => void;
}) {
  const hand = typeof view.by_hand === "number" ? Math.round(view.by_hand * 100) : null;
  const [n, setN] = useState<number | null>(null);      // moving, or sent and not reported yet
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (n !== null && !busy && hand === n) setN(null);  // the show agrees: its value again
  }, [hand, n, busy]);
  useEffect(() => {
    if (n === null || busy) return;
    const t = window.setTimeout(() => setN(null), 8000);  // never stuck on a guess
    return () => window.clearTimeout(t);
  }, [n, busy]);
  const send = async (pct: number | null) => {
    setBusy(true);
    setErr(null);
    try {
      if (pct && socket && socket.on === false && !socket.why) await socket.set(true);
      onView(await api.setOutput(pct === null ? null : pct / 100));
      if (pct === null) setN(null);
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
      setN(null);
    } finally {
      setBusy(false);
    }
  };
  const auto = hand === null && n === null;
  const shown = n ?? hand ?? Math.round((view.output ?? 0) * 100);
  const off = view.power?.on === false;
  const note = err
    ? err
    : off && !auto && shown > 0
      ? "The hazer is switched off, so nothing comes out."
      : !off && view.warming_s > 0 && (auto ? view.want !== "off" : shown > 0)
        ? `Warming up: no haze yet (${minutesLeft(view.warming_s)}).`
        : null;
  return (
    <div className={CARD_CLASS} data-testid="haze-row">
      <div className="flex min-h-11 items-center gap-3 px-3 sm:px-4">
        <span className="shrink-0 text-base font-medium">Haze</span>
        <button
          type="button"
          aria-pressed={auto}
          disabled={!connected || busy}
          title={auto ? `Auto: ${autoWords(view)}` : "Back to what the mode asks for"}
          onClick={() => !auto && void send(null)}
          data-testid="haze-auto"
          className={cn("min-h-9 shrink-0 rounded-full border px-3 text-[15px] font-medium transition-colors disabled:opacity-60", chosen(auto))}
        >
          Auto
        </button>
        <Slider
          aria-label="Hazer output by hand"
          className={cn("flex-1 py-3 [&_[role=slider]]:h-6 [&_[role=slider]]:w-6", auto && "opacity-60")}
          min={0}
          max={100}
          step={5}
          value={[shown]}
          disabled={!connected}
          onValueChange={([v]) => setN(v)}
          onValueCommit={([v]) => void send(v)}
        />
        <span className="flex w-14 shrink-0 items-center justify-end gap-1 font-mono text-[15px] tabular-nums text-stone-700">
          {busy && <Spinner />}
          {shown}%
        </span>
      </div>
      {note && (
        <p className={cn("flex flex-wrap items-center gap-x-2 px-3 pb-2 text-sm sm:px-4", err ? "text-rose-700" : "text-muted-foreground")}>
          {note}
          {!err && off && socket && !socket.why && (
            <button type="button" className={LINK} disabled={!connected || busy} onClick={() => void socket.set(true)}>
              Switch it on
            </button>
          )}
        </p>
      )}
    </div>
  );
}

export function HazerTile({
  api,
  view: seen,
  describe,
  connected,
  open,
  onToggle,
  onView,
  socket,
}: {
  api: HazeApi;
  view: HazeView;
  describe: RoomDescribe | null;
  connected: boolean;
  open: boolean;
  onToggle: () => void;
  onView: (v: HazeView) => void;
  /** Its smart plug, when the room has one for it: the On switch. */
  socket?: HazerSocket | null;
}) {
  const panelId = useId();
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  // a flip shows at once and holds until the room reports it, or for PENDING_MS
  const [sent, setSent] = useState<{ on: boolean; at: number } | null>(null);
  useEffect(() => {
    if (!sent) return;
    if (socket?.on === sent.on) return setSent(null);
    const t = window.setTimeout(() => setSent(null), Math.max(50, sent.at + PENDING_MS - Date.now()));
    return () => window.clearTimeout(t);
  }, [sent, socket?.on]);
  const socketOn = socket ? (sent ? sent.on : socket.on) : null;
  // the haze view is read every few seconds: the socket's own state is the room's, which reports at once
  const view: HazeView = socket && socketOn !== null ? { ...seen, power: { ...seen.power, on: socketOn } } : seen;
  const power = async (on: boolean) => {
    if (!socket) return;
    setBusy("power");
    setErr(null);
    try {
      await socket.set(on);
      setSent({ on, at: Date.now() });
    } catch (e) {
      setErr(explainError(e));
    } finally {
      setBusy(null);
    }
  };
  const run = async (what: string, fn: () => Promise<HazeView>) => {
    setBusy(what);
    setErr(null);
    try {
      onView(await fn());
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };
  const status = hazeStatus(view);
  const blocker = hazeBlocker(view, describe, !!socket);
  const levels = allowedLevels(view);
  const byHand = typeof view.by_hand === "number";
  const pick = byHand ? "hand" : (view.pick ?? "auto");
  const summary = byHand
    ? `By hand at ${Math.round((view.by_hand ?? 0) * 100)}% (the Haze slider), whatever the mode, until Auto.`
    : view.pick === null
      ? `Auto: ${autoWords(view)}.`
      : `Set by hand to ${view.pick} until the mode changes.`;
  const live = status.tone === "live";
  return (
    <>
      <LightTile
        testId="hazer-tile"
        visual={
          <DeviceDisc active={live} className="h-7 w-7">
            <CloudFog className={cn("h-4 w-4", status.pulse && "motion-safe:animate-pulse")} />
          </DeviceDisc>
        }
        name="Hazer"
        status={status}
        hint={summary}
        open={open}
        controls={panelId}
        onToggle={onToggle}
      />
      {open && (
        <LightPanel
          id={panelId}
          name="Hazer"
          summary={summary}
          badge={
            <AppLink href={HAZER_SETUP_URL} className="inline-flex min-h-11 shrink-0 items-center gap-0.5 rounded-xl px-2 text-[15px] font-medium text-teal-800 hover:bg-stone-100/70 hover:underline">
              Set up <ChevronRight className="h-4 w-4" aria-hidden />
            </AppLink>
          }
        >
          {socket && (
            <div className="flex min-h-11 items-center justify-between gap-3" data-testid="hazer-on-row">
              <span className="flex items-center gap-2 text-base font-medium">On {busy === "power" && <Spinner />}</span>
              <Switch
                aria-label="Hazer on"
                data-testid="hazer-on"
                checked={socketOn === true}
                disabled={!connected || !!socket.why || !!busy}
                onCheckedChange={(v) => void power(v)}
              />
            </div>
          )}
          {socket?.why && <p className="text-sm text-rose-700">{socket.why}</p>}
          {blocker && <Notice tone="muted" className="text-[15px]">{blocker}</Notice>}
          {view.power?.on !== false && view.warming_s > 0 && view.want !== "off" && (
            <p className="text-[15px] text-stone-700">
              Warming up: no haze for a while yet ({minutesLeft(view.warming_s)}).{" "}
              <button type="button" className={LINK} disabled={!connected || !!busy} onClick={() => void run("warm", () => api.looksLike({ warm: true }))}>
                It's already warm
              </button>
            </p>
          )}

          <div>
            <span className="flex items-center gap-2 text-base font-medium">How thick {busy === "level" && <Spinner />}</span>
            <div role="radiogroup" aria-label="Hazer level" className="mt-2 grid gap-1.5" style={{ gridTemplateColumns: `repeat(${levels.length + 1}, minmax(0, 1fr))` }}>
              {(["auto", ...levels] as const).map((l) => (
                <button
                  key={l}
                  type="button"
                  role="radio"
                  aria-checked={pick === l}
                  disabled={!connected || !!busy}
                  onClick={() =>
                    void run("level", async () => {
                      // a haze level picked while it's off switches it on too (as a setting of any appliance does)
                      if (socket && socketOn === false && !socket.why && l !== "auto" && l !== "off") {
                        await socket.set(true);
                        setSent({ on: true, at: Date.now() });
                      }
                      return api.setLevel(l === "auto" ? null : (l as HazeLevel));
                    })
                  }
                  className={cn(CHOICE, "px-1 text-[14px]", chosen(pick === l))}
                >
                  {cap(l)}
                </button>
              ))}
            </div>
          </div>

          <HazeBar v={view} />

          <div>
            <span className="flex items-center gap-2 text-base font-medium">It looks… {busy === "looks" && <Spinner />}</span>
            <div role="group" aria-label="It looks" className="mt-2 grid grid-cols-4 gap-2">
              {HAZE_LEVELS.map((l) => (
                <button
                  key={l}
                  type="button"
                  disabled={!connected || !!busy}
                  onClick={() => void run("looks", () => api.looksLike({ level: l }))}
                  className={cn(CHOICE, chosen(false))}
                >
                  {l === "off" ? "Clear" : cap(l)}
                </button>
              ))}
            </div>
            <p className="mt-1 text-sm text-muted-foreground">Tell it what you see; it carries on from there. Nothing is sent to the hazer.</p>
          </div>
          {err && <p className="text-sm text-rose-700">{err}</p>}
        </LightPanel>
      )}
    </>
  );
}

// -- set-up -------------------------------------------------------------------------------------------------------------

/** A check under way: what it is, when it started, and the level it asked the show to hold. */
type Check =
  | { kind: "light"; hold: HazeLevel; at: number; tooThick?: boolean }
  | { kind: "clear"; hold: "off"; at: number };
const CHECK_KEY = "lights.hazer.check";

function storedCheck(): Check | null {
  try {
    const c = JSON.parse(storageGet(CHECK_KEY) ?? "null");
    return c && (c.kind === "light" || c.kind === "clear") && typeof c.at === "number" ? (c as Check) : null;
  } catch {
    return null;
  }
}

function clock(s: number): string {
  const t = Math.max(0, Math.round(s));
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
}

function useTick(on: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!on) return;
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [on]);
  return now;
}

function Badge({ measured }: { measured: boolean }) {
  return (
    <span className={cn("shrink-0 rounded-full px-2 py-0.5 text-[13px]", measured ? "bg-teal-50 text-teal-900" : "bg-amber-50 text-amber-900")}>
      {measured ? "Measured" : "Starting guess"}
    </span>
  );
}

export function HazerSetup({
  api,
  view,
  error,
  describe,
  onView,
}: {
  api: HazeApi;
  view: HazeView | null;
  error: string | null;
  describe?: RoomDescribe | null;
  onView: (v: HazeView) => void;
}) {
  const [check, setCheckState] = useState<Check | null>(storedCheck);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const now = useTick(!!check);
  const setCheck = (c: Check | null) => {
    setCheckState(c);
    storageSet(CHECK_KEY, c ? JSON.stringify(c) : null);
  };
  useEffect(() => {
    if (window.location.hash === "#hazer") document.getElementById("hazer")?.scrollIntoView({ block: "start" });
  }, []);

  const run = async (what: string, fn: () => Promise<void>) => {
    setBusy(what);
    setErr(null);
    try {
      await fn();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };
  /** Ends a check: the haze goes back to what the mode wants. */
  const finish = async (msg: string | null) => {
    onView(await api.setLevel(null));
    setCheck(null);
    setDone(msg);
  };

  /** Stop a check; when the mode already took the hazer back, nothing is sent (the pick is someone else's now). */
  const stop = async () => {
    if (lostNow()) setCheck(null);
    else await finish(null);
  };
  const lostNow = () => !!check && !!view && view.pick !== check.hold;

  if (!view) {
    return (
      <section id="hazer" aria-label="Hazer" className="scroll-mt-20 space-y-2" data-testid="hazer-setup">
        <h2 className="text-lg font-semibold text-stone-800">Hazer</h2>
        {error ? <Notice tone="warn" className="text-base">The show isn't answering just now: {error}</Notice> : (
          <p className="flex items-center gap-2 text-base text-muted-foreground"><Spinner /> Asking the show…</p>
        )}
      </section>
    );
  }

  const cal = view.calibration;
  const blocker = hazeBlocker(view, describe);
  const socketOff = view.power?.on === false;
  const levels = allowedLevels(view);
  const lost = !!check && view.pick !== check.hold;     // the mode changed under the check: the pick went with it
  const elapsed = check ? (now - check.at) / 1000 : 0;
  const lightCheck = check?.kind === "light" ? check : null;
  const clearCheck = check?.kind === "clear" ? check : null;
  const thicker = lightCheck ? levels[levels.indexOf(lightCheck.hold) + 1] : undefined;

  return (
    <section id="hazer" aria-label="Hazer" className="scroll-mt-20 space-y-3" data-testid="hazer-setup">
      <div>
        <h2 className="text-lg font-semibold text-stone-800">Hazer</h2>
        <p className="text-sm text-muted-foreground">
          The room can't measure its haze, so it keeps a guess. Two checks by eye teach it what your room is like: how
          thick Light looks, and how fast the haze clears. Medium and Thick follow from Light.
        </p>
      </div>
      {done && <Notice tone="ok" className="text-base">{done}</Notice>}
      {err && <Notice tone="bad" className="text-base">{err}</Notice>}
      {lost && (
        <Notice tone="warn" className="text-base">
          The mode changed, so the room took the hazer back. Start the check again when you're ready.
        </Notice>
      )}

      {/* How thick is light? */}
      <div className={cn(CARD_CLASS, "space-y-3 px-3 py-3 sm:px-4")} data-testid="hazer-check-light">
        <div className="flex items-start gap-2">
          <h3 className="flex-1 text-base font-semibold text-stone-900">How thick is Light?</h3>
          {cal && <Badge measured={cal.light_from === "calibrated"} />}
        </div>
        {!lightCheck ? (
          <>
            <p className="text-[15px] text-stone-700">
              Start with the room clear of haze. The hazer fills the room slowly; tap <b>This looks right</b> when the
              light beams show but the room still looks clear.
            </p>
            {blocker && <Notice tone="muted" className="text-[15px]">{blocker}{socketOff && " Then come back here."}</Notice>}
            <Button
              className={cn(TAP_BUTTON_CLASS, "w-full sm:w-auto")}
              disabled={socketOff || !!check || !!busy}
              onClick={() =>
                void run("start-light", async () => {
                  await api.looksLike({ level: "off" });
                  onView(await api.setLevel("light"));
                  setDone(null);
                  setCheck({ kind: "light", hold: "light", at: Date.now() });
                })
              }
            >
              {busy === "start-light" && <Spinner />} The room is clear: start
            </Button>
          </>
        ) : (
          <>
            <p className="text-[15px] text-stone-700">
              {lightCheck.tooThick
                ? "The hazer is off and the haze is clearing. Tap This looks right when it's thinned to Light."
                : view.warming_s > 0
                  ? `The hazer is warming up (${minutesLeft(view.warming_s)}); the haze starts after that.`
                  : "Filling. Look at the light beams and the far wall."}{" "}
              <span className="text-muted-foreground">{clock(elapsed)}</span>
            </p>
            <HazeBar v={view} />
            <div className="grid gap-2 sm:grid-cols-2">
              <Button
                className={cn(TAP_BUTTON_CLASS, "w-full")}
                disabled={!!busy || lost}
                onClick={() =>
                  void run("right", async () => {
                    onView(await api.calibrate({ light_ml_m3: "now" }));
                    await finish("Saved. Light is now what you saw; the hazer is back with the mode.");
                  })
                }
              >
                {busy === "right" && <Spinner />} This looks right
              </Button>
              {!lightCheck.tooThick && thicker && (
                <Button
                  variant="outline"
                  className={cn(TAP_BUTTON_CLASS, "w-full")}
                  disabled={!!busy || lost}
                  onClick={() =>
                    void run("thicker", async () => {
                      onView(await api.setLevel(thicker));
                      setCheck({ ...lightCheck, hold: thicker });
                    })
                  }
                >
                  {busy === "thicker" && <Spinner />} Still too thin: keep filling
                </Button>
              )}
              {!lightCheck.tooThick && (
                <Button
                  variant="outline"
                  className={cn(TAP_BUTTON_CLASS, "w-full")}
                  disabled={!!busy || lost}
                  onClick={() =>
                    void run("thick", async () => {
                      onView(await api.setLevel("off"));
                      setCheck({ ...lightCheck, hold: "off", tooThick: true });
                    })
                  }
                >
                  {busy === "thick" && <Spinner />} Too thick already
                </Button>
              )}
            </div>
            <button type="button" className={LINK} disabled={!!busy} onClick={() => void run("cancel", stop)}>
              Stop the check
            </button>
          </>
        )}
      </div>

      {/* How fast does it clear? */}
      <div className={cn(CARD_CLASS, "space-y-3 px-3 py-3 sm:px-4")} data-testid="hazer-check-clear">
        <div className="flex items-start gap-2">
          <h3 className="flex-1 text-base font-semibold text-stone-900">How fast does it clear?</h3>
          {cal && <Badge measured={cal.half_life_from === "calibrated"} />}
        </div>
        {!clearCheck ? (
          <>
            <p className="text-[15px] text-stone-700">
              Do this with haze in the room (Medium on the Lights page, or straight after the check above). Tap{" "}
              <b>Stop the hazer</b>, then <b>Half gone</b> when the haze looks half as thick. Keep doors as they
              usually are.
            </p>
            {view.estimate_ml_m3 <= 0 && (
              <p className="text-sm text-muted-foreground">By the room's guess there's no haze in the air just now.</p>
            )}
            <Button
              className={cn(TAP_BUTTON_CLASS, "w-full sm:w-auto")}
              disabled={!!check || !!busy}
              onClick={() =>
                void run("start-clear", async () => {
                  onView(await api.setLevel("off"));
                  setDone(null);
                  setCheck({ kind: "clear", hold: "off", at: Date.now() });
                })
              }
            >
              {busy === "start-clear" && <Spinner />} Stop the hazer and start timing
            </Button>
          </>
        ) : (
          <>
            <p className="text-center font-mono text-3xl tabular-nums text-stone-800" aria-live="off">{clock(elapsed)}</p>
            <p className="text-center text-[15px] text-stone-700">The hazer is off. Watch the beams fade.</p>
            <Button
              className={cn(TAP_BUTTON_CLASS, "w-full")}
              disabled={!!busy || lost}
              onClick={() =>
                void run("half", async () => {
                  const s = Math.round(elapsed);
                  if (s < 5) throw new Error("That was very quick. Give it a moment and tap Half gone again.");
                  onView(await api.calibrate({ half_life_s: s }));
                  await finish(`Saved: the haze halves in about ${clock(s)}. The hazer is back with the mode.`);
                })
              }
            >
              {busy === "half" && <Spinner />} Half gone
            </Button>
            <button type="button" className={LINK} disabled={!!busy} onClick={() => void run("cancel", stop)}>
              Stop the check
            </button>
          </>
        )}
      </div>

      {cal && (cal.light_from === "calibrated" || cal.half_life_from === "calibrated") && (
        <div className="space-y-2">
          {!confirmReset ? (
            <button type="button" className={LINK} disabled={!!busy || !!check} onClick={() => setConfirmReset(true)}>
              Back to the starting guesses
            </button>
          ) : (
            <div className="space-y-2 rounded-xl bg-amber-50/60 p-3">
              <p className="text-base">Forget what you measured and go back to the starting guesses?</p>
              <div className="grid grid-cols-2 gap-2">
                <Button
                  variant="outline"
                  className={cn(TAP_BUTTON_CLASS, "w-full")}
                  disabled={!!busy}
                  onClick={() =>
                    void run("reset", async () => {
                      onView(await api.calibrate({ light_ml_m3: null, half_life_s: null }));
                      setConfirmReset(false);
                      setDone("Back to the starting guesses.");
                    })
                  }
                >
                  {busy === "reset" && <Spinner />} Yes, forget
                </Button>
                <Button variant="outline" className={cn(TAP_BUTTON_CLASS, "w-full")} onClick={() => setConfirmReset(false)}>
                  Keep them
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {cal && (
        <Unroll title={<span className="text-sm">The numbers</span>} testId="hazer-numbers">
          <ul className="space-y-1 pb-2 text-sm text-stone-700">
            <li>
              Light: {fmt(view.levels.light)} ml of fluid per m³ of air ({cal.light_from === "calibrated" ? "measured" : "starting guess"}); Medium{" "}
              {fmt(view.levels.medium)}, Thick {fmt(view.levels.thick)}.
            </li>
            <li>
              Clears by half in {clock(view.half_life_s)} (
              {cal.half_life_from === "calibrated" ? "measured" : cal.half_life_from === "room" ? "the room's setting" : "starting guess"}).
            </li>
            <li>The room's guess now: {fmt(view.estimate_ml_m3)}.</li>
          </ul>
        </Unroll>
      )}
    </section>
  );
}

const fmt = (n: number | undefined) => (typeof n === "number" ? n.toPrecision(2) : "–");
