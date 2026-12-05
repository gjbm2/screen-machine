// Aim the spots (/settings/lights?tab=aim; owner, 5 Dec: the moving-head set-up done with gigbar-setup-kit's
// throwaway aim panel, made part of the app). The room's places as a row of buttons, one card per moving head.
//   - Picking a place moves every head to its saved aim there, else to a guess once it has learnt 3 places (GET
//     .../aim: show_service's space.guess_pose; never below 3, where two places gave a mirror image).
//   - Each card: Move it's pad (JogPad: drag, arrows, Swap left/right and up/down kept with the light), Turn and Tilt
//     sliders, On/Off, "✓ On <place>" (teach: it points there now), Rest here (its home), Let go (back to the show).
//   - The step at the top (0.5°, 2°, 10°) sets how far an arrow nudges and a drag moves, on every card.
//   - Circle: every calibrated head traces a circle round the dance floor (POST /rig/circle), then goes back to the
//     show.
// A head is held from its first move (jog.ts: latest wins, one in flight), kept held every 20 s, and handed back to
// the show on Let go, Let all go, Circle, or leaving the tab.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Calculator, Check, Eraser, Hand, Home, Orbit, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Slider } from "@/components/ui/slider";
import { cn } from "@/lib/utils";
import { storageGet, storageSet } from "@/pages/Room/api";
import { Dot, Notice, Spinner } from "@/pages/Room/bits";
import { CARD_CLASS } from "@/pages/Room/theme";
import type { Tone } from "@/pages/Room/tones";
import {
  AIM_KEEP_MS,
  AIM_STEP_DEFAULT,
  AIM_STEPS,
  aimHeads,
  aimPlaces,
  aimWords,
  heldValues,
  aimColours,
  defaultAimColour,
  isAimStep,
  parseAim,
  parseCircle,
  stepScale,
  teachWords,
  type AimStep,
  type CircleView,
} from "./aim";
import { explainLightsError, LightsApiError, type LightsApi } from "./api";
import { clampPos, JogPad } from "./JogPad";
import { JogSender } from "./jog";
import { parseLive, parseSetup, type Axis, type LightRow, type LightsUi, type PanTilt, type RoomSpace, type Target } from "./lib";

const STEP_KEY = "lights.aim.step";
const SEG = "min-h-10 px-3 text-[15px] font-medium tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
const TOOL = "inline-flex min-h-10 shrink-0 items-center gap-1.5 rounded-xl border px-3 text-[15px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function storedStep(): AimStep {
  const n = Number(storageGet(STEP_KEY));
  return isAimStep(n) ? n : AIM_STEP_DEFAULT;
}

type Note = { tone: Tone; text: string } | null;

export function AimTab({
  api,
  rows,
  ui,
  space,
  onTaught,
}: {
  api: LightsApi;
  rows: LightRow[];
  ui: LightsUi;
  space: RoomSpace | null;
  /** A head learnt a place: read the rig and the room again. */
  onTaught: () => void;
}) {
  const heads = useMemo(() => aimHeads(rows), [rows]);
  const places = useMemo(() => aimPlaces(space), [space]);
  const [place, setPlace] = useState<string | null>(null);
  const [go, setGo] = useState<{ place: string; n: number } | null>(null);
  const [letGo, setLetGo] = useState(0);
  const [step, setStepState] = useState<AimStep>(storedStep);
  const [start, setStart] = useState<Record<string, PanTilt>>({});
  const [circle, setCircle] = useState<CircleView | null>(null);
  const [circleBusy, setCircleBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const scale = useMemo(() => stepScale(step), [step]);
  const target = places.find((t) => t.name === place) ?? null;

  const setStep = (s: AimStep) => {
    setStepState(s);
    storageSet(STEP_KEY, String(s));
  };

  // Where each head points now (the show has it), so the first move starts from there.
  useEffect(() => {
    const ac = new AbortController();
    api.live(ac.signal).then(
      (raw) => {
        const out: Record<string, PanTilt> = {};
        for (const [id, f] of Object.entries(parseLive(raw).fixtures)) {
          if (f.pan !== null && f.tilt !== null) out[id] = { pan: Math.round(f.pan * 10) / 10, tilt: Math.round(f.tilt * 10) / 10 };
        }
        setStart(out);
      },
      () => {},
    );
    return () => ac.abort();
  }, [api]);

  // The circle: read once, then every second while it runs.
  const running = circle?.running ?? false;
  useEffect(() => {
    const ac = new AbortController();
    const read = () => api.circleStatus(ac.signal).then((raw) => setCircle(parseCircle(raw)), () => {});
    void read();
    if (!running) return () => ac.abort();
    const t = setInterval(read, 1000);
    return () => {
      clearInterval(t);
      ac.abort();
    };
  }, [api, running]);

  const pick = (t: Target) => {
    setPlace(t.name);
    setGo((g) => ({ place: t.name, n: (g?.n ?? 0) + 1 }));
  };

  const toggleCircle = async () => {
    setCircleBusy(true);
    setNote(null);
    try {
      if (running) {
        setCircle(parseCircle(await api.circle({ stop: true })));
      } else {
        setLetGo((n) => n + 1);
        setCircle(parseCircle(await api.circle({})));
      }
    } catch (e) {
      setNote(explainLightsError(e));
    } finally {
      setCircleBusy(false);
    }
  };

  if (heads.length === 0) {
    return <p className="py-3 text-base text-muted-foreground">No moving lights.</p>;
  }

  return (
    <div className="space-y-4" data-testid="aim-tab">
      <div className="flex items-center gap-2 [container-type:inline-size]" role="toolbar" aria-label="Aim the spots">
        <div role="radiogroup" aria-label="Step" className="inline-flex shrink-0 overflow-hidden rounded-xl border border-stone-200 bg-card">
          {AIM_STEPS.map((s) => (
            <button key={s} type="button" role="radio" aria-checked={step === s} onClick={() => setStep(s)}
              className={cn(SEG, step === s ? "bg-teal-600 text-white" : "text-stone-700 hover:bg-stone-100")}>
              {s}°
            </button>
          ))}
        </div>
        <span className="flex-1" />
        <button type="button" onClick={() => void toggleCircle()} disabled={circleBusy} aria-pressed={running} data-testid="aim-circle"
          className={cn(TOOL, running ? "border-teal-300 bg-teal-50 text-teal-900" : "border-stone-200 bg-card text-stone-700 hover:bg-stone-50")}>
          {circleBusy ? <Spinner /> : running ? <Square className="h-4 w-4" aria-hidden /> : <Orbit className="h-4 w-4" aria-hidden />}
          {running ? `Stop · ${Math.ceil(circle?.left_s ?? 0)} s` : "Circle"}
        </button>
        <button type="button" onClick={() => setLetGo((n) => n + 1)} aria-label="Let all go" title="Let all go"
          className={cn(TOOL, "border-stone-200 bg-card text-stone-700 hover:bg-stone-50")}>
          <Hand className="h-4 w-4" aria-hidden />
          <span className="hidden [@container(min-width:400px)]:inline">Let all go</span>
        </button>
      </div>

      {note && <Notice tone="bad" className="text-[15px]">{note}</Notice>}

      {places.length > 0 && (
        <div role="radiogroup" aria-label="Places" className="grid grid-cols-[repeat(auto-fill,minmax(8.5rem,1fr))] gap-2" data-testid="aim-places">
          {places.map((t) => (
            <button key={t.name} type="button" role="radio" aria-checked={place === t.name} onClick={() => pick(t)}
              className={cn("min-h-11 rounded-xl border px-3 py-1.5 text-[15px] font-medium leading-tight transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                place === t.name ? "border-teal-600 bg-teal-600 text-white" : "border-stone-200 bg-card text-stone-700 hover:bg-stone-50")}>
              {t.label}
            </button>
          ))}
        </div>
      )}

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {heads.map((r) => (
          <AimHead key={r.id} api={api} row={r} index={heads.indexOf(r)} ui={ui} scale={scale} place={target} go={go} letGo={letGo}
            start={start[r.id] ?? null} onTaught={onTaught} />
        ))}
      </div>
    </div>
  );
}

function AimHead({
  api,
  row,
  index,
  ui,
  scale,
  place,
  go,
  letGo,
  start,
  onTaught,
}: {
  api: LightsApi;
  row: LightRow;
  index: number;
  ui: LightsUi;
  scale: { nudge: number; perPx: number };
  place: Target | null;
  go: { place: string; n: number } | null;
  letGo: number;
  start: PanTilt | null;
  onTaught: () => void;
}) {
  const id = row.id;
  const caps = row.caps;
  const [pos, setPos] = useState<PanTilt>(() => start ?? row.setup.home ?? { pan: 0, tilt: 0 });
  const [lit, setLit] = useState(true);
  const colourKey = `lights.aim.colour.${row.id}`;
  const [colour, setColour] = useState<string>(() => storageGet(colourKey) ?? defaultAimColour(caps, index));
  const colourRef = useRef(colour);
  colourRef.current = colour;
  const [held, setHeld] = useState(false);
  const [flip, setFlip] = useState(row.setup.jog_flip);
  const [note, setNote] = useState<Note>(null);
  const [busy, setBusy] = useState(false);
  const setup = useMemo(() => ({ ...row.setup, jog_flip: flip }), [row.setup, flip]);
  const latest = useRef({ pos, lit });
  latest.current = { pos, lit };
  const touched = useRef(false);
  const wanted = useRef(false);                 // it should be held (a move was sent and not let go since)
  const sender = useRef<JogSender<Record<string, unknown>> | null>(null);
  const capsRef = useRef(caps);
  capsRef.current = caps;
  const hzRef = useRef(ui.send_hz);
  hzRef.current = ui.send_hz;

  // Where the show has it, until it is first moved here.
  useEffect(() => {
    if (start && !touched.current) setPos(start);
  }, [start]);

  // One sender while the card is shown; held every AIM_KEEP_MS while wanted; handed back on the way out.
  useEffect(() => {
    let alive = true;
    const s = new JogSender<Record<string, unknown>>(
      (v) =>
        api.jog(id, v).then(
          (res) => {
            if (!alive) return;
            setHeld(!!res?.held);
            if (!res?.held && res?.why) setNote({ tone: "bad", text: res.why });
          },
          (e) => alive && setNote({ tone: "bad", text: explainLightsError(e) }),
        ),
      { hz: hzRef.current },
    );
    sender.current = s;
    const keep = setInterval(() => {
      if (wanted.current) s.push(heldValues(latest.current.pos.pan, latest.current.pos.tilt, latest.current.lit, capsRef.current, colourRef.current));
    }, AIM_KEEP_MS);
    return () => {
      alive = false;
      clearInterval(keep);
      s.stop();
      if (sender.current === s) sender.current = null;
      if (wanted.current) void api.jog(id, {}, { release: true }).catch(() => {});
      wanted.current = false;
    };
  }, [api, id]);
  useEffect(() => sender.current?.setHz(ui.send_hz), [ui.send_hz]);

  const moveTo = useCallback((p: PanTilt, l: boolean = latest.current.lit) => {
    touched.current = true;
    wanted.current = true;
    latest.current = { pos: p, lit: l };
    setPos(p);
    sender.current?.push(heldValues(p.pan, p.tilt, l, capsRef.current, colourRef.current));
  }, []);

  const pickColour = (hex: string) => {
    setColour(hex);
    colourRef.current = hex;
    storageSet(colourKey, hex);
    moveTo(latest.current.pos);
  };

  const release = useCallback(async () => {
    wanted.current = false;
    await sender.current?.whenIdle();
    if (wanted.current) return;
    try {
      await api.jog(id, {}, { release: true });
      if (!wanted.current) setHeld(false);
    } catch (e) {
      setNote({ tone: "bad", text: explainLightsError(e) });
    }
  }, [api, id]);

  // A place was picked: its saved aim, else a guess, else say so (and leave it where it is).
  useEffect(() => {
    if (!go) return;
    const ac = new AbortController();
    api.aim(id, go.place, ac.signal).then(
      (raw) => {
        const a = parseAim(raw);
        if (!a) return;
        moveTo(clampPos({ pan: a.pan, tilt: a.tilt }, capsRef.current, setup, false));
        setNote({ tone: a.from === "saved" ? "ok" : "info", text: aimWords(a) });
      },
      (e) => {
        if (ac.signal.aborted) return;
        if (e instanceof LightsApiError && e.status === 409) {
          const samples = typeof e.extra.samples === "number" ? e.extra.samples : null;
          setNote({ tone: "muted", text: aimWords(null, { code: e.code, samples }) });
        } else setNote({ tone: "bad", text: explainLightsError(e) });
      },
    );
    return () => ac.abort();
    // a new pick is a new `go` (n counts them); the setup read is the one at that moment
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api, id, go, moveTo]);

  useEffect(() => {
    if (letGo > 0 && wanted.current) void release();
  }, [letGo, release]);

  /** Hold it where it is shown, then do `fn` once that has landed (teach and Rest here read the held angles). */
  const withHold = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      moveTo(latest.current.pos);
      await sender.current?.whenIdle();
      await fn();
    } catch (e) {
      setNote({ tone: "bad", text: explainLightsError(e) });
    } finally {
      setBusy(false);
    }
  };

  const teach = () =>
    withHold(async () => {
      if (!place) return;
      const res = await api.teach(id, place.name);
      const n = Array.isArray(res?.samples) ? res.samples.length : 0;
      setNote({ tone: "ok", text: teachWords(n, res?.fit?.words, res?.fit?.rms_deg) });
      onTaught();
    });

  const calculate = async () => {
    if (!place) return;
    setBusy(true);
    try {
      const a = parseAim(await api.calculateAim(id, place.name));
      if (a) {
        moveTo(clampPos({ pan: a.pan, tilt: a.tilt }, capsRef.current, setup, false));
        setNote({ tone: "info", text: aimWords(a) });
      }
    } catch (e) {
      if (e instanceof LightsApiError && e.status === 409) {
        const samples = typeof e.extra.samples === "number" ? e.extra.samples : null;
        setNote({ tone: "muted", text: aimWords(null, { code: e.code, samples }) });
      } else setNote({ tone: "bad", text: explainLightsError(e) });
    } finally {
      setBusy(false);
    }
  };

  const forget = async () => {
    if (!place) return;
    setBusy(true);
    try {
      const res = await api.forgetPlace(id, place.name);
      const n = Array.isArray(res?.samples) ? res.samples.length : 0;
      setNote({ tone: "ok", text: `Forgot ${place.label} · ${n} ${n === 1 ? "place" : "places"} left` });
      onTaught();
    } catch (e) {
      setNote({ tone: "bad", text: explainLightsError(e) });
    } finally {
      setBusy(false);
    }
  };

  const rest = () =>
    withHold(async () => {
      await api.setup(id, { home: "here" });
      setNote({ tone: "ok", text: "Rests here" });
      onTaught();
    });

  const onFlip = async (axis: Axis, flipped: boolean) => {
    const next = { ...flip, [axis]: flipped };
    setFlip(next);
    try {
      const res = await api.setup(id, { jog_flip: next });
      setFlip(parseSetup(res?.setup).jog_flip);
    } catch (e) {
      setFlip(flip);
      setNote({ tone: "bad", text: explainLightsError(e) });
    }
  };

  const range = (ax: Axis) => caps?.[ax] ?? { min: ax === "pan" ? -270 : -135, max: ax === "pan" ? 270 : 135 };

  return (
    <section className={cn(CARD_CLASS, "flex flex-col gap-3 p-3 sm:p-4")} aria-label={row.label} data-testid={`aim-head-${id}`}>
      <header className="flex items-center gap-2">
        <h3 className="min-w-0 flex-1 truncate text-base font-semibold text-stone-800">{row.label}</h3>
        <span className="flex shrink-0 items-center gap-1.5 text-sm text-muted-foreground">
          <Dot tone={held ? "live" : "muted"} /> {held ? "Held" : "Show"}
        </span>
        {caps?.attrs.includes("colour") && (
          <Popover>
            <PopoverTrigger asChild>
              <button type="button" aria-label="Colour" data-testid="aim-colour"
                className="size-9 shrink-0 rounded-full border-2 border-white shadow ring-1 ring-stone-300"
                style={{ background: colour }} />
            </PopoverTrigger>
            <PopoverContent align="end" className="w-auto p-2">
              <div className="grid grid-cols-5 gap-2">
                {aimColours(caps).map((c) => (
                  <button key={c.hex} type="button" aria-label={c.name} title={c.name} aria-pressed={c.hex === colour}
                    onClick={() => pickColour(c.hex)}
                    className={cn("size-9 rounded-full ring-1 ring-stone-300", c.hex === colour && "ring-2 ring-stone-800")}
                    style={{ background: c.hex }} />
                ))}
              </div>
            </PopoverContent>
          </Popover>
        )}
        <button type="button" aria-pressed={lit} onClick={() => { setLit(!lit); moveTo(latest.current.pos, !lit); }}
          className={cn("min-h-9 shrink-0 rounded-full border px-3 text-sm font-medium", lit ? "border-amber-300 bg-amber-100 text-amber-900" : "border-stone-200 bg-white text-stone-600")}>
          {lit ? "On" : "Off"}
        </button>
      </header>

      <JogPad pos={pos} caps={caps} setup={setup} ui={ui} free={false} scale={scale} onMove={(p) => moveTo(p)} onFlip={(a, f) => void onFlip(a, f)} />

      {(["pan", "tilt"] as Axis[]).map((ax) => {
        const r = range(ax);
        return (
          <label key={ax} className="grid grid-cols-[2.5rem_1fr] items-center gap-2 text-sm">
            <span className="text-stone-600">{ax === "pan" ? "Turn" : "Tilt"}</span>
            <Slider aria-label={ax === "pan" ? "Turn" : "Tilt"} min={r.min} max={r.max} step={0.1} value={[pos[ax]]} className="py-3"
              onValueChange={([v]) => moveTo(clampPos({ ...latest.current.pos, [ax]: v }, caps, setup, false))} />
          </label>
        );
      })}

      <Button className="h-11 w-full min-w-0 rounded-xl text-[15px]" disabled={!place || busy} onClick={() => void teach()} data-testid="aim-teach">
        {busy ? <Spinner /> : <Check aria-hidden />}
        <span className="truncate">On {place?.label ?? "…"}</span>
      </Button>
      <div className="grid grid-cols-2 gap-2">
        <Button variant="outline" className="h-11 rounded-xl bg-white text-[15px]" disabled={!place || busy} onClick={() => void calculate()} data-testid="aim-calculate">
          <Calculator aria-hidden /> Calculate
        </Button>
        <Button variant="outline" className="h-11 rounded-xl bg-white text-[15px]" disabled={!place || busy} onClick={() => void forget()} data-testid="aim-forget">
          <Eraser aria-hidden /> Forget
        </Button>
        <Button variant="outline" className="h-11 rounded-xl bg-white text-[15px]" disabled={busy} onClick={() => void rest()}>
          <Home aria-hidden /> Rest here
        </Button>
        <Button variant="outline" className="h-11 rounded-xl bg-white text-[15px]" disabled={!held} onClick={() => void release()}>
          <Hand aria-hidden /> Let go
        </Button>
      </div>
      <p className={cn("min-h-5 text-sm", note?.tone === "bad" ? "text-rose-700" : note?.tone === "ok" ? "text-emerald-800" : "text-stone-600")} aria-live="polite">
        {note?.text ?? ""}
      </p>
    </section>
  );
}
