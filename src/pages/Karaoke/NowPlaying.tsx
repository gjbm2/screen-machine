// The karaoke player: the whole card and its slim row, for the karaoke page and the Room page's karaoke block
// (KaraokeBlock.tsx).

import { useEffect, useState, type ReactNode } from "react";
import { Pause, Play, Shuffle, SkipBack, SkipForward, Square, Volume2, VolumeX, WandSparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { cn } from "@/lib/utils";
import { CARD_CLASS } from "@/pages/Room/theme";
import { karaoke, type KaraokeSong, type KaraokeState } from "@/shared/api/karaoke";
import { Cover, mmss } from "./rows";
import type { Act } from "./useKaraoke";

const GUIDES: { label: string; value: number }[] = [
  { label: "Off", value: 0 },
  { label: "Quiet", value: 0.25 },
  { label: "Full", value: 1 },
];

export function NowPlaying({
  st,
  skew,
  songs,
  act,
  part = "full",
  onTop,
  bare = false,
  withVoice = false,
}: {
  st: KaraokeState;
  skew: number;
  songs: Map<string, KaraokeSong>;
  act: Act;
  /** The whole player, or its slim row, pinned on a phone (the song, play and next, a line for where it is). */
  part?: "full" | "row";
  /** The song row's song was tapped: back to the top of the page. */
  onTop?: () => void;
  /** Without the card's frame: inside the pinned card (PinnedPlayer), which is the frame. */
  bare?: boolean;
  /** The slim row with the singer's voice under it (the Room page's block; the pinned card has none). */
  withVoice?: boolean;
}) {
  const p = st.player;
  const song = p.song_id ? (songs.get(p.song_id) ?? null) : null;
  const dur = song?.audio_s ?? song?.duration ?? 0;
  // The scrub bar runs on between polls from the server's clock (skew: the server's minus this one); while a finger
  // is on it, it shows the finger; once let go, it holds there until the server's player has moved (a new rev).
  const [scrub, setScrub] = useState<number | null>(null);
  const [held, setHeld] = useState<{ v: number; rev: number } | null>(null);
  const [, setTick] = useState(0);
  useEffect(() => {
    if (!held) return;
    if (p.rev !== held.rev) return setHeld(null);
    const t = window.setTimeout(() => setHeld(null), 3000); // the seek failed: back to the server's position
    return () => window.clearTimeout(t);
  }, [p.rev, held]);
  useEffect(() => {
    if (p.state !== "playing") return;
    let raf = 0;
    const loop = () => {
      setTick((x) => (x + 1) % 1_000_000);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [p.state]);
  const live = p.state === "playing" ? p.pos_s + Math.max(0, Date.now() / 1000 + skew - p.at) : p.pos_s;
  const pos = scrub ?? held?.v ?? Math.min(dur || Infinity, Math.max(0, live));
  const playing = p.state === "playing";
  const showing = !!song && p.state !== "stopped";
  const anyReady = st.queue.some((e) => songs.get(e.song_id ?? "")?.status === "ready");
  // stopped at a Pause or the End show in the queue
  const halt = showing ? null : p.stop === "break" ? "Paused" : p.stop === "wrap" ? "Show over" : null;

  // The singer's voice (the lead vocal under the backing) and the mute, at the heading's right.
  const voice = (
    <div className="flex items-center gap-2">
      <button
        type="button"
        onClick={() => act(() => karaoke.settings({ muted: !st.settings.muted }))}
        aria-label={st.settings.muted ? "Unmute" : "Mute"}
        aria-pressed={!!st.settings.muted}
        title={st.settings.muted ? "Unmute" : "Mute"}
        className={cn(
          "rounded-full p-1",
          st.settings.muted ? "bg-red-100 text-red-700" : "text-muted-foreground hover:text-foreground",
        )}
      >
        {st.settings.muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
      </button>
      <div className="flex items-center gap-1.5" role="group" aria-label="Singer's voice">
        <span className="text-xs text-muted-foreground" title="The lead vocal under the backing track">
          Voice
        </span>
        <div className="flex rounded-full border border-stone-200 p-0.5">
          {GUIDES.map((g) => (
            <button
              key={g.label}
              type="button"
              onClick={() => act(() => karaoke.settings({ guide: g.value }))}
              className={cn(
                "rounded-full px-2.5 py-0.5 text-xs font-medium",
                Math.abs(st.settings.guide - g.value) < 0.01
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              {g.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
  const scrubBar = showing && (
    <div className="flex items-center gap-2 text-xs tabular-nums text-muted-foreground">
      <span className="w-9 text-right">{mmss(pos)}</span>
      <Slider
        value={[pos]}
        min={0}
        max={Math.max(1, dur)}
        step={0.1}
        onValueChange={([v]) => setScrub(v)}
        onValueCommit={([v]) => {
          setScrub(null);
          setHeld({ v, rev: p.rev });
          void act(() => karaoke.player("seek", { pos_s: v }));
        }}
        aria-label="Position in the song"
        className="flex-1"
      />
      <span className="w-9">-{mmss(Math.max(0, dur - pos))}</span>
    </div>
  );

  const songFace = (
    <>
      <Cover src={showing ? song?.art : null} />
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-semibold leading-tight">
          {showing ? song!.title : (halt ?? (anyReady ? "Stopped" : "Nothing ready yet"))}
        </div>
        <div className="truncate text-xs text-muted-foreground">{showing ? song!.artist : ""}</div>
      </div>
    </>
  );

  // Pinned on a phone (owner, 26 Nov: "the version of the player section that gets pinned may need to be
  // vertically smaller"): one slim row, the song, play/pause and next, a thin line for where it is.
  if (part === "row")
    return (
      <section className={cn(!bare && CARD_CLASS, "overflow-hidden p-2")}>
        <div className="flex items-center gap-2.5">
          {/* The song: back up to the top (owner, 26 Nov: "clicking current song should scroll to top"). */}
          {onTop ? (
            <button
              type="button"
              className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
              onClick={onTop}
              aria-label="Back to the top"
            >
              {songFace}
            </button>
          ) : (
            <div className="flex min-w-0 flex-1 items-center gap-2.5">{songFace}</div>
          )}
          <RoundBtn
            label={playing ? "Pause" : "Play"}
            big
            small
            disabled={!playing && !anyReady && !showing}
            onClick={() => act(() => karaoke.player(playing ? "pause" : "play"))}
          >
            {playing ? <Pause className="h-4 w-4" /> : <Play className="ml-0.5 h-4 w-4" />}
          </RoundBtn>
          {!showing && (
            <RoundBtn label="Skip background song" small onClick={() => act(() => karaoke.player("skip_bg"))}>
              <Shuffle className="h-4 w-4" />
            </RoundBtn>
          )}
          <RoundBtn
            label="Next"
            small
            onClick={() => act(() => karaoke.player("next"))}
            disabled={!showing && !anyReady}
          >
            <SkipForward className="h-4 w-4" />
          </RoundBtn>
        </div>
        {withVoice && <div className="mt-2 flex justify-end">{voice}</div>}
        {showing && dur > 0 && (
          <div className="-mx-2 -mb-2 mt-2 h-1 bg-stone-200">
            <div className="h-full bg-primary" style={{ width: `${Math.min(100, (pos / dur) * 100).toFixed(2)}%` }} />
          </div>
        )}
      </section>
    );

  return (
    <section className={cn(!bare && CARD_CLASS, "p-3 sm:p-4")}>
      {/* The heading, with the singer's voice at its right (it stays put while songs change). */}
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">Now playing</h2>
        {voice}
      </div>
      <div className="mt-2 flex min-h-[2.75rem] items-center gap-3">
        {showing && <Cover src={song.art} big />}
        {showing ? (
          <div className="min-w-0">
            <div className="truncate text-lg font-semibold leading-tight">{song.title}</div>
            <div className="truncate text-sm text-muted-foreground">{song.artist}</div>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            {halt ?? (anyReady ? "Stopped. Play starts the queue." : "Nothing ready in the queue yet.")}
          </p>
        )}
      </div>
      {showing && song.status === "ready" && <RefineLine song={song} act={act} />}
      {playing && p.held && <p className="mt-1 text-xs text-muted-foreground">Starting the sound…</p>}
      {scrubBar && <div className="mt-2">{scrubBar}</div>}
      <div className="mt-2 flex items-center justify-center gap-2">
        <RoundBtn label="Previous" onClick={() => act(() => karaoke.player("prev"))} disabled={!showing}>
          <SkipBack className="h-4 w-4" />
        </RoundBtn>
        <RoundBtn
          label={playing ? "Pause" : "Play"}
          big
          disabled={!playing && !anyReady && !showing}
          onClick={() => act(() => karaoke.player(playing ? "pause" : "play"))}
        >
          {playing ? <Pause className="h-5 w-5" /> : <Play className="ml-0.5 h-5 w-5" />}
        </RoundBtn>
        <RoundBtn label="Next" onClick={() => act(() => karaoke.player("next"))} disabled={!showing && !anyReady}>
          <SkipForward className="h-4 w-4" />
        </RoundBtn>
        <RoundBtn label="Stop" onClick={() => act(() => karaoke.player("stop"))} disabled={!showing}>
          <Square className="h-3.5 w-3.5" />
        </RoundBtn>
        {!showing && (
          <RoundBtn label="Skip background song" onClick={() => act(() => karaoke.player("skip_bg"))}>
            <Shuffle className="h-4 w-4" />
          </RoundBtn>
        )}
      </div>
    </section>
  );
}

function RoundBtn({
  label,
  onClick,
  disabled,
  big,
  small,
  children,
}: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  big?: boolean;
  /** The pinned player's size. */
  small?: boolean;
  children: ReactNode;
}) {
  return (
    <Button
      type="button"
      variant={big ? "default" : "secondary"}
      title={label}
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className={cn("shrink-0 rounded-full p-0", small ? "h-9 w-9" : big ? "h-12 w-12" : "h-10 w-10")}
    >
      {children}
    </Button>
  );
}

// ---------------------------------------------------------------- the careful pass over a song's lyrics

export const refineAsk = (song: KaraokeSong, act: Act) =>
  act(() => karaoke.refine(song.id), `“${song.title}”: the lyrics will be timed carefully (a few minutes)`);

/** Lyrics off (owner, 27 Nov: "a way to refer a song for 2ndary processing -- e.g. more carefully time lyrics"): the
 *  careful pass in the background (every voice taken out, heard, the whole lyrics timed at once); the song plays on
 *  meanwhile and the new timing comes in by itself, even mid-song. */
/** The playing song's line under its title: refer it, how it is going, Undo. */
function RefineLine({ song, act }: { song: KaraokeSong; act: Act }) {
  if (!song.lyrics || song.lyrics.kind === "none") return null;
  const r = song.refine;
  const link = "underline-offset-2 hover:text-foreground hover:underline";
  return (
    <div className="mt-1 flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground">
      {r?.state === "waiting" ? (
        <>
          <span>Lyrics: waiting for the careful pass (after any song being prepared)</span>
          <button type="button" className={link} onClick={() => act(() => karaoke.refine(song.id, { cancel: true }))}>
            Cancel
          </button>
        </>
      ) : r?.state === "working" ? (
        <span className="flex items-center gap-1">
          <WandSparkles className="h-3.5 w-3.5 animate-pulse text-primary" />
          Timing the lyrics carefully… a few minutes; they change over by themselves
        </span>
      ) : (
        <>
          {r?.state === "done" && <span>Lyrics timed carefully.</span>}
          {(r?.state === "no_better" || r?.state === "failed") && <span className="text-red-700">{r.error}</span>}
          <button type="button" className={cn(link, "flex items-center gap-1")} onClick={() => refineAsk(song, act)}>
            <WandSparkles className="h-3.5 w-3.5" />
            {r?.state === "done" ? "Again" : "Lyrics off? Time them carefully"}
          </button>
          {r?.state === "done" && (
            <button
              type="button"
              className={link}
              onClick={() => act(() => karaoke.refine(song.id, { undo: true }), "The first lyrics timing is back")}
            >
              Undo
            </button>
          )}
        </>
      )}
    </div>
  );
}
