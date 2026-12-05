// Aim the spots (the Light setup page's tab; gigbar-setup-kit's aim panel made permanent): the words and numbers
// behind it. Nothing imported at run time, so aim.test.ts runs it under plain node (--experimental-strip-types).

import type { Caps, LightRow, RoomSpace, Target } from "./lib";

/** How far a drag or an arrow moves a head: the step picked at the top (the kit's 1°, 5° and 15°). */
export const AIM_STEPS = [0.5, 2, 10] as const;   // owner, 5 Dec: the arrows moved too much at 5°
export type AimStep = (typeof AIM_STEPS)[number];
export const AIM_STEP_DEFAULT: AimStep = 2;
const PER_PX: Record<AimStep, number> = { 0.5: 0.05, 2: 0.15, 10: 0.6 };

/** The pad's numbers for a step: an arrow nudges by the step, a drag moves `perPx` degrees a pixel. */
export function stepScale(step: AimStep): { nudge: number; perPx: number } {
  return { nudge: step, perPx: PER_PX[step] };
}

export function isAimStep(v: unknown): v is AimStep {
  return typeof v === "number" && (AIM_STEPS as readonly number[]).includes(v);
}

/** Every 20 s a held head is told again, well inside show_service's idle hand-back (lights.jog.idle_s, 60 s). */
export const AIM_KEEP_MS = 20_000;

/** The heads to aim: the rig's lights that turn and tilt, by name (numbers in order). */
export function aimHeads(rows: LightRow[]): LightRow[] {
  return rows.filter((r) => r.caps?.moves).sort((a, b) => a.label.localeCompare(b.label, undefined, { numeric: true }));
}

/** The room's named places and areas (GET /rig/space targets), the row of place buttons. */
export function aimPlaces(space: RoomSpace | null): Target[] {
  return (space?.targets ?? []).filter((t) => (t.kind === "point" || t.kind === "region") && t.at);
}

/** GET /rig/fixtures/{id}/aim's answer. */
export interface AimAnswer {
  pan: number;
  tilt: number;
  reachable: boolean;
  from: "saved" | "guess" | "room";
  rms_deg: number | null;
  worst_point: string | null;
}

export function parseAim(v: unknown): AimAnswer | null {
  if (!v || typeof v !== "object") return null;
  const o = v as Record<string, unknown>;
  const n = (x: unknown) => (typeof x === "number" && Number.isFinite(x) ? x : null);
  const pan = n(o.pan);
  const tilt = n(o.tilt);
  if (pan === null || tilt === null || (o.from !== "saved" && o.from !== "guess" && o.from !== "room")) return null;
  const fit = o.fit && typeof o.fit === "object" ? (o.fit as Record<string, unknown>) : {};
  return {
    pan,
    tilt,
    reachable: o.reachable !== false,
    from: o.from,
    rms_deg: n(fit.rms_deg),
    worst_point: typeof fit.worst_point === "string" ? fit.worst_point : null,
  };
}

/** A card's line after a place is picked: its saved aim, a guess, or why there's neither. */
export function aimWords(a: AimAnswer | null, refusal?: { code: string; samples?: number | null }): string {
  if (a) {
    if (a.from === "saved") return "Saved aim";
    if (a.from === "room") return a.reachable ? "Rough: from where its bar hangs" : "Rough: out of its reach";
    const within = a.rms_deg !== null ? ` (±${Math.max(1, Math.round(a.rms_deg))}°)` : "";
    return a.reachable ? `Guess${within}` : `Guess${within}: out of its reach`;
  }
  if (refusal?.code === "not_taught") {
    const n = refusal.samples ?? 0;
    return n > 0 ? `Not aimed here yet · ${n} of 3 places` : "Not aimed here yet";
  }
  if (refusal?.code === "no_guess") return "Not aimed here yet · its places are too alike to guess";
  return "Not aimed here yet";
}

/** After "✓ On <place>": how many places it has learnt, and show_service's words for its fit. */
export function teachWords(samples: number, words: string | null | undefined, rms: number | null | undefined): string {
  const fit = words ? ` ${words}` : "";
  return `Learnt ${samples}.${fit}${typeof rms === "number" && samples >= 3 ? ` (${rms.toFixed(1)}°)` : ""}`;
}

/** POST/GET /rig/circle's answer. */
export interface CircleView {
  running: boolean;
  heads: string[];
  left_s: number;
}

export function parseCircle(v: unknown): CircleView {
  const o = v && typeof v === "object" ? (v as Record<string, unknown>) : {};
  return {
    running: o.running === true,
    heads: Array.isArray(o.heads) ? o.heads.filter((h): h is string => typeof h === "string") : [],
    left_s: typeof o.left_s === "number" && Number.isFinite(o.left_s) ? o.left_s : 0,
  };
}

/** The values a head is held at: where it points, and lit white with no pattern (the kit's) or dark. Colour and
 *  pattern only for a light that has them; the pattern is its wheel's Open slot (else 0, as the kit sent). */
export function heldValues(pan: number, tilt: number, lit: boolean, caps: Caps | null, hex = "#ffffff"): Record<string, unknown> {
  const v: Record<string, unknown> = { pan, tilt, intensity: lit ? 1 : 0 };
  const attrs = caps?.attrs ?? [];
  if (attrs.includes("colour")) v.colour = hex;
  if (attrs.includes("gobo")) v.gobo = caps?.gobo_slots.find((s) => s.open)?.slot ?? 0;
  return v;
}

/** The colours a head can show while it is aimed: its wheel's slots with a colour, white first. */
export function aimColours(caps: Caps | null): { name: string; hex: string }[] {
  const out: { name: string; hex: string }[] = [{ name: "White", hex: "#ffffff" }];
  for (const s of caps?.colour_slots ?? []) {
    const hex = (s.hex ?? "").toLowerCase();
    if (/^#[0-9a-f]{6}$/.test(hex) && !out.some((c) => c.hex === hex)) out.push({ name: s.name, hex });
  }
  return out;
}

/** Each head its own colour while it is aimed (owner, 5 Dec: "distinguish between which is which"): the n-th head
 *  takes the n-th of red, green, blue, yellow, magenta, cyan, orange its wheel has, else white. */
export function defaultAimColour(caps: Caps | null, n: number): string {
  const want = ["#ff0000", "#00ff00", "#0000ff", "#ffff00", "#ff00ff", "#00ffff", "#ff8000"];
  const have = new Set(aimColours(caps).map((c) => c.hex));
  const usable = want.filter((h) => have.has(h));
  return usable.length ? usable[n % usable.length] : "#ffffff";
}
