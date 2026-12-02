// The Sonos fold (owner, 2 Dec: "we need to surface basic Sonos controls (volume, stop, start, choose [from recent?]
// playlist, etc.) within the Room page ... because pianist etc. won't have Sonos, but will have the app page on the
// control iPad"). One per Sonos zone the room has (status.subsystems.sonos: "<zone>.playback"); a site has one today.
//   - closed: what plays ("Playing · Easy · 25%"), with Play / Pause at the right of the heading, so it works shut;
//   - open: what plays, Play / Pause, the volume (SonosVolume.tsx), then the music to choose: the household's Sonos
//     playlists and favourites (the room's describe schema for sonos.<zone>.playback: the Sonos's own lists), the ones
//     this device chose last first, with Shuffle.
// Everything is a room target set by hand (PUT /api/v1/room/targets, source web): Play is "playing" (carry on with
// what is queued), Pause "paused", a choice {"sonos_playlist" | "favourite": name, "shuffle"}. A mode's put-back still
// works: the room stores what played before a mode, whoever started it. Nothing names a device or a playlist here.

import { useEffect, useMemo, useState } from "react";
import { ListMusic, Pause, Play, Shuffle } from "lucide-react";
import { Switch } from "@/components/ui/switch";
import { cn } from "@/lib/utils";
import { explainError, type RoomApi } from "./api";
import { Spinner } from "./bits";
import { SonosVolume } from "./SonosVolume";
import type { RoomDescribe, RoomStatus } from "./types";

const RECENT_KEY = "sm_sonos_recent";
const SHUFFLE_KEY = "sm_sonos_shuffle";
const RECENT_MAX = 6;
const PLAYING = ["playing", "transitioning"];
/** A tap shows at once and is held this long, or until the room reports it. */
const PENDING_MS = 8_000;

interface NowPlaying {
  state?: string;
  title?: string;
  artist?: string;
}

export interface SonosZone {
  zone: string;
  volume: number | null;
  playing: boolean;
  paused: boolean;
  title: string;
  /** What the room believes the playback is: "paused" | "stopped" | {sonos_playlist | favourite | uri: ...}. */
  playback: unknown;
}

type Choice = { kind: "sonos_playlist" | "favourite"; name: string };

/** The room's Sonos zones from its status (believed values), in name order. */
export function sonosZones(status: RoomStatus | null | undefined): SonosZone[] {
  const b = (status?.subsystems?.sonos?.believed ?? {}) as Record<string, unknown>;
  return Object.keys(b)
    .filter((k) => k.endsWith(".playback"))
    .map((k) => k.slice(0, -".playback".length))
    .sort()
    .map((zone) => {
      const np = (b[`${zone}.now_playing`] ?? {}) as NowPlaying;
      const v = b[`${zone}.volume`];
      const pb = b[`${zone}.playback`];
      const named =
        pb && typeof pb === "object"
          ? ((pb as Record<string, unknown>).sonos_playlist ?? (pb as Record<string, unknown>).favourite)
          : null;
      const title = [np.title, np.artist].filter(Boolean).join(" · ") || (typeof named === "string" ? named : "");
      return {
        zone,
        volume: typeof v === "number" ? v : null,
        playing: PLAYING.includes(np.state ?? ""),
        paused: np.state === "paused_playback",
        title,
        playback: pb,
      };
    });
}

/** The closed fold's line: "Playing · Easy · 25%", "Paused · 25%", "Nothing playing". */
export function sonosSummary(z: SonosZone | undefined): string {
  if (!z) return "Sonos isn't answering";
  const vol = z.volume == null ? null : `${z.volume}%`;
  if (z.playing) return ["Playing", z.title || null, vol].filter(Boolean).join(" · ");
  if (z.paused) return ["Paused", vol].filter(Boolean).join(" · ");
  return "Nothing playing";
}

/** The Sonos's own playlists and favourites, from the describe schema of sonos.<zone>.playback (its oneOf). */
function choicesOf(describe: RoomDescribe | null, zone: string): Choice[] {
  const schema = describe?.targets?.[`sonos.${zone}.playback`]?.schema as { oneOf?: unknown[] } | undefined;
  const out: Choice[] = [];
  for (const branch of schema?.oneOf ?? []) {
    const props = (branch as { properties?: Record<string, { enum?: unknown[] }> }).properties ?? {};
    for (const kind of ["sonos_playlist", "favourite"] as const) {
      for (const name of props[kind]?.enum ?? []) if (typeof name === "string") out.push({ kind, name });
    }
  }
  return out;
}

const keyOf = (c: Choice) => `${c.kind}:${c.name}`;

function readRecent(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]");
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

/** Play / Pause for one zone: the heading's button (closed fold) and the open fold's big one. */
export function useSonosPlay(api: RoomApi, z: SonosZone | undefined, addLog?: (summary: string) => void) {
  const [pending, setPending] = useState<{ playing: boolean; at: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (pending && z && z.playing === pending.playing) setPending(null);
  }, [pending, z]);
  useEffect(() => {
    if (!pending) return;
    const t = window.setTimeout(() => setPending(null), PENDING_MS);
    return () => window.clearTimeout(t);
  }, [pending]);
  const playing = pending?.playing ?? z?.playing ?? false;
  const toggle = async () => {
    if (!z) return;
    const want = !playing;
    setPending({ playing: want, at: Date.now() });
    setBusy(true);
    setErr(null);
    try {
      await api.setTargets({ [`sonos.${z.zone}.playback`]: want ? "playing" : "paused" });
      addLog?.(want ? "Sonos: play" : "Sonos: pause");
    } catch (e) {
      setPending(null);
      setErr(explainError(e));
    } finally {
      setBusy(false);
    }
  };
  return { playing, busy, err, toggle };
}

export function SonosPlayButton({
  play,
  size = "small",
  className,
}: {
  play: ReturnType<typeof useSonosPlay>;
  size?: "small" | "big";
  className?: string;
}) {
  const Icon = play.playing ? Pause : Play;
  return (
    <button
      type="button"
      onClick={(e) => {
        e.stopPropagation();
        void play.toggle();
      }}
      aria-label={play.playing ? "Pause Sonos" : "Play Sonos"}
      data-testid={size === "big" ? "sonos-play-big" : "sonos-play"}
      className={cn(
        "inline-flex shrink-0 items-center justify-center gap-2 rounded-full font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        size === "big"
          ? "h-12 min-w-32 bg-primary px-5 text-base text-primary-foreground hover:bg-primary/90"
          : "h-11 w-11 border border-stone-300 bg-white hover:bg-stone-50",
        className,
      )}
    >
      {play.busy ? <Spinner /> : <Icon className="h-5 w-5" aria-hidden />}
      {size === "big" && <span>{play.playing ? "Pause" : "Play"}</span>}
    </button>
  );
}

/** The open fold. */
export function SonosPanel({
  api,
  zone: z,
  play,
  describe,
  addLog,
}: {
  api: RoomApi;
  zone: SonosZone;
  play: ReturnType<typeof useSonosPlay>;
  describe: RoomDescribe | null;
  addLog?: (summary: string) => void;
}) {
  const [recent, setRecent] = useState<string[]>(readRecent);
  const [shuffle, setShuffle] = useState<boolean>(() => localStorage.getItem(SHUFFLE_KEY) === "1");
  const [sending, setSending] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [all, setAll] = useState(false);

  const choices = useMemo(() => {
    const list = choicesOf(describe, z.zone);
    const rank = (c: Choice) => {
      const i = recent.indexOf(keyOf(c));
      return i < 0 ? RECENT_MAX + 1 : i;
    };
    return [...list].sort((a, b) => rank(a) - rank(b));
  }, [describe, z.zone, recent]);
  const nRecent = choices.filter((c) => recent.includes(keyOf(c))).length;
  const shown = all ? choices : choices.slice(0, Math.max(nRecent, 6));

  const choose = async (c: Choice) => {
    setSending(keyOf(c));
    setErr(null);
    try {
      await api.setTargets({ [`sonos.${z.zone}.playback`]: { [c.kind]: c.name, ...(shuffle ? { shuffle: true } : {}) } });
      const next = [keyOf(c), ...recent.filter((k) => k !== keyOf(c))].slice(0, RECENT_MAX);
      setRecent(next);
      localStorage.setItem(RECENT_KEY, JSON.stringify(next));
      addLog?.(`Sonos: play ${c.name}${shuffle ? ", shuffled" : ""}`);
    } catch (e) {
      setErr(explainError(e));
    } finally {
      setSending(null);
    }
  };

  return (
    <div className="space-y-3" data-testid="sonos-panel">
      <div className="flex items-center gap-3 px-1">
        <SonosPlayButton play={play} size="big" />
        <p className="min-w-0 flex-1 truncate text-base text-stone-700" data-testid="sonos-now">
          {z.playing ? z.title || "Playing" : z.paused ? `Paused${z.title ? ` · ${z.title}` : ""}` : "Nothing playing"}
        </p>
      </div>
      {play.err && <p className="px-1 text-sm text-rose-700">{play.err}</p>}
      {z.volume != null && (
        <SonosVolume
          baseUrl={api.baseUrl}
          zone={z.zone}
          view={{ volume: z.volume, playing: z.playing }}
          refresh={() => undefined}
          label="Sonos"
          className="px-1"
        />
      )}
      {choices.length > 0 && (
        <div className="space-y-1">
          <div className="flex min-h-11 items-center gap-2 px-1">
            <ListMusic className="h-5 w-5 shrink-0 text-stone-500" aria-hidden />
            <span className="flex-1 text-[15px] font-medium text-stone-700">Choose music</span>
            <label className="inline-flex items-center gap-2 text-[15px] text-stone-700">
              <Shuffle className="h-4 w-4 text-stone-500" aria-hidden />
              Shuffle
              <Switch
                checked={shuffle}
                onCheckedChange={(v) => {
                  setShuffle(v);
                  localStorage.setItem(SHUFFLE_KEY, v ? "1" : "0");
                }}
                aria-label="Shuffle"
              />
            </label>
          </div>
          <ul className="space-y-1">
            {shown.map((c) => {
              const k = keyOf(c);
              return (
                <li key={k}>
                  <button
                    type="button"
                    onClick={() => void choose(c)}
                    className="flex min-h-12 w-full items-center gap-3 rounded-xl border border-stone-200 bg-white px-3 py-2 text-left text-base hover:bg-stone-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    data-testid="sonos-choice"
                  >
                    <span className="min-w-0 flex-1 truncate">{c.name}</span>
                    <span className="shrink-0 text-sm text-muted-foreground">
                      {recent.includes(k) ? "Recent" : c.kind === "favourite" ? "Favourite" : "Playlist"}
                    </span>
                    {sending === k ? <Spinner /> : <Play className="h-4 w-4 shrink-0 text-stone-500" aria-hidden />}
                  </button>
                </li>
              );
            })}
          </ul>
          {choices.length > shown.length && (
            <button
              type="button"
              onClick={() => setAll(true)}
              className="min-h-11 px-1 text-[15px] font-medium text-teal-800 hover:underline"
            >
              All {choices.length}
            </button>
          )}
          {err && <p className="px-1 text-sm text-rose-700">{err}</p>}
        </div>
      )}
    </div>
  );
}
