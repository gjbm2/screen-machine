// The room's haze, as show_service models it (show_service/atmosphere.py; GET /show/api/v1/haze through room_service):
// the client, the view's shape, and the plain words the Hazer card (/lights) and its set-up (Settings › Lights) use.
// There is no readback from a hazer: everything here is the model's estimate, corrected by eye ("It looks…").

import { useCallback, useEffect, useRef, useState } from "react";
import type { Tone } from "@/pages/Room/tones";
import type { RoomDescribe } from "@/pages/Room/types";

export const HAZE_LEVELS = ["off", "light", "medium", "thick"] as const;
export type HazeLevel = (typeof HAZE_LEVELS)[number];

export interface HazeCalibration {
  light_ml_m3: number | null;
  half_life_s: number | null;
  light_from: "calibrated" | "guess";
  half_life_from: "calibrated" | "room" | "guess";
  guess: { light_ml_m3: number; half_life_s: number };
}

export interface HazeView {
  want: HazeLevel;
  phase: "off" | "clearing" | "filling" | "holding" | "resting" | "warming";
  target_ml_m3: number;
  estimate_ml_m3: number;
  share: number | null;
  output: number;
  half_life_s: number;
  max: HazeLevel;
  why: string | null;
  warming_s: number;
  power: { target: string | null; on: boolean | null };
  levels: Record<string, number>;
  calibration?: HazeCalibration;
  pick: HazeLevel | null;
  /** The hazers' output set by hand, 0..1 (kept across mode changes); null or absent: the mode's level. */
  by_hand?: number | null;
  /** The hazers' fixture ids. */
  hazers?: string[];
  feel: string;
  follows: boolean;
}

export class HazeApi {
  constructor(readonly base: string) {}

  private async req<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
    const res = await fetch(`${this.base.replace(/\/+$/, "")}/show/api/v1/haze${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
      signal,
    });
    const j = await res.json().catch(() => null);
    if (!res.ok) throw new Error((j && typeof j.detail === "string" && j.detail) || `The show answered ${res.status}.`);
    if (j && typeof j.detail === "string" && !("phase" in j)) throw new Error(j.detail);   // show_service not running
    return j as T;
  }

  view(signal?: AbortSignal) {
    return this.req<HazeView>("GET", "", undefined, signal);
  }
  /** A person's level until the mode changes; null: the mode's own again. */
  setLevel(level: HazeLevel | null) {
    return this.req<HazeView>("PUT", "", { level });
  }
  /** The hazers' output by hand, 0..1, whatever the mode asks, until let go (null) or a level is picked. */
  setOutput(output: number | null) {
    return this.req<HazeView>("PUT", "", { output });
  }
  /** What the room IS by eye (only the model's guess changes; nothing is sent to the hazer). */
  looksLike(body: { level?: HazeLevel; warm?: boolean }) {
    return this.req<HazeView>("PUT", "/now", body);
  }
  calibrate(body: { light_ml_m3?: number | "now" | null; half_life_s?: number | null }) {
    return this.req<HazeView>("PUT", "/calibration", body);
  }
}

/** The haze view, read every `everyMs` while the page is visible. */
export function useHaze(base: string, everyMs = 2000) {
  const api = useRef<HazeApi>(new HazeApi(base));
  if (api.current.base !== base) api.current = new HazeApi(base);
  const [view, setView] = useState<HazeView | null>(null);
  const [error, setError] = useState<string | null>(null);
  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      setView(await api.current.view(signal));
      setError(null);
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") return;
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);
  useEffect(() => {
    const ac = new AbortController();
    void refresh(ac.signal);
    const t = window.setInterval(() => {
      if (document.visibilityState === "visible") void refresh(ac.signal);
    }, everyMs);
    return () => {
      ac.abort();
      window.clearInterval(t);
    };
  }, [base, everyMs, refresh]);
  return { api: api.current, view, error, refresh, setView };
}

/** The room has a hazer (one the show knows, or its socket). */
export function hazerPresent(v: HazeView | null): boolean {
  return !!v && (!!v.power?.target || !(v.why ?? "").startsWith("no hazer"));
}

/** The levels this site allows (show.yaml max), off first. */
export function allowedLevels(v: HazeView | null): HazeLevel[] {
  const top = HAZE_LEVELS.indexOf((v?.max ?? "thick") as HazeLevel);
  return HAZE_LEVELS.slice(0, (top < 0 ? 3 : top) + 1);
}

export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export function minutesLeft(s: number): string {
  const m = Math.max(1, Math.ceil(s / 60));
  return `${m} min left`;
}

/** What the hazer is doing, in words (the tile's status). */
export function hazeStatus(v: HazeView): { tone: Tone; text: string; pulse?: boolean } {
  if (v.power?.on === false) return { tone: "muted", text: "Off" };
  if (typeof v.by_hand === "number") {
    if (v.by_hand <= 0) return v.phase === "clearing" ? { tone: "info", text: "Clearing" } : { tone: "muted", text: "Off" };
    if (v.warming_s > 0) return { tone: "warn", text: `Warming up, ${minutesLeft(v.warming_s)}` };
    return { tone: "live", text: `${Math.round(v.by_hand * 100)}% by hand` };
  }
  if (v.want === "off") return v.phase === "clearing" ? { tone: "info", text: "Clearing" } : { tone: "muted", text: "Off" };
  if (v.warming_s > 0) return { tone: "warn", text: `Warming up, ${minutesLeft(v.warming_s)}` };
  if (v.phase === "filling") return { tone: "live", text: `Filling to ${v.want}`, pulse: true };
  return { tone: "live", text: `Holding ${v.want}` };
}

/** "Event and Party": the modes that switch the hazer's socket on. */
export function socketModes(describe: RoomDescribe | null | undefined, target: string | null): string {
  if (!describe || !target) return "";
  const names = Object.entries(describe.modes ?? {})
    .filter(([, m]) => !m.abstract && ["set", "store+set", "set+restore"].includes(m.entries?.[target]?.verb ?? "") && m.entries?.[target]?.value === "on")
    .sort(([, a], [, b]) => (a.order ?? 0) - (b.order ?? 0))
    .map(([id, m]) => m.label || id);
  if (names.length <= 1) return names.join("");
  return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

/** Why it can't do what's asked, in plain words (null: nothing in the way). */
export function hazeBlocker(v: HazeView, describe?: RoomDescribe | null, hasSwitch = false): string | null {
  if (v.power?.on === false) {
    const modes = socketModes(describe, v.power.target);
    // beside its own On switch: only what switches it on by itself
    if (hasSwitch) return modes ? `${modes} switch${modes.includes(" and ") ? "" : "es"} it on by ${modes.includes(" and ") ? "themselves" : "itself"}.` : null;
    return `Its socket is off. ${modes ? `${modes} switch${modes.includes(" and ") ? "" : "es"} it on` : "Its mode switches it on"}.`;
  }
  const why = v.why ?? "";
  if (why.startsWith("no hazer of a type")) return "The room doesn't know how to drive this hazer yet.";
  if (why.startsWith("no hazer")) return "The room has no hazer connected.";
  if (why.includes("can't hold")) return "It can't keep the room this thick: the haze clears faster than it can make it.";
  return null;
}

/** What Auto does now, in words. */
export function autoWords(v: HazeView): string {
  const feel = HAZE_LEVELS.includes(v.feel as HazeLevel) ? v.feel : "off";
  if (feel === "off") return "the mode keeps the air clear";
  if (v.follows) return `follows the music, up to ${feel}`;
  return `the mode wants ${feel}`;
}

/** 0..1 along a bar marked clear · light · medium · thick at equal steps (the levels are 1 : 3 : 12 apart). */
export function barAt(ml: number, levels: Record<string, number>): number {
  const marks = HAZE_LEVELS.map((l) => (l === "off" ? 0 : levels[l] ?? 0));
  if (ml <= 0) return 0;
  for (let i = 1; i < marks.length; i++) {
    if (ml <= marks[i] && marks[i] > marks[i - 1]) return (i - 1 + (ml - marks[i - 1]) / (marks[i] - marks[i - 1])) / (marks.length - 1);
  }
  return 1;
}
