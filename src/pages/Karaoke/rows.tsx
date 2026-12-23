// A song's row on the karaoke page, shared with the Room page's karaoke block (KaraokeBlock.tsx): its cover or its
// preparation ring, its title, artist and state.

import type { ReactNode } from "react";
import { GripVertical, Music } from "lucide-react";
import { cn } from "@/lib/utils";
import type { KaraokeSong } from "@/shared/api/karaoke";

const STATUS_WORDS: Record<KaraokeSong["status"], string> = {
  queued: "Waiting to be prepared",
  fetching: "Getting the song",
  lyrics: "Finding the lyrics",
  separating: "Removing the lead vocal",
  ready: "Ready",
  failed: "Didn't work",
};
/** How far along preparation is, for the ring. */
const STAGE: Record<KaraokeSong["status"], number> = {
  queued: 0.04,
  fetching: 0.2,
  lyrics: 0.4,
  separating: 0.65,
  ready: 1,
  failed: 1,
};

export const mmss = (s: number | null | undefined) =>
  s == null || !isFinite(s) ? "–:––" : `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;


/** A song's cover, or a placeholder tile of the same size (a note on a plain square) when the catalogues had none. */
export function Cover({ src, big }: { src?: string | null; big?: boolean }) {
  const size = big ? "h-11 w-11" : "h-9 w-9";
  return src ? (
    <img src={src} alt="" loading="lazy" className={cn(size, "shrink-0 rounded-md object-cover")} />
  ) : (
    <div
      aria-hidden
      className={cn(size, "flex shrink-0 items-center justify-center rounded-md bg-stone-200/80 text-stone-500")}
    >
      <Music className={big ? "h-5 w-5" : "h-4 w-4"} />
    </div>
  );
}

/** What the careful pass is doing, in a song's line (RowFace). */
const REFINE_WORDS: Record<NonNullable<KaraokeSong["refine"]>["state"], string> = {
  waiting: " · lyrics: waiting for the careful pass",
  working: " · lyrics: careful pass running…",
  done: " · lyrics timed carefully",
  no_better: "",
  failed: "",
  undone: "",
  cancelled: "",
};

/** Preparation as a ring that fills stage by stage, turning while it works. */
function Ring({ song }: { song: KaraokeSong }) {
  const r = 9;
  const c = 2 * Math.PI * r;
  const f = STAGE[song.status];
  return (
    <svg viewBox="0 0 24 24" className="h-6 w-6 shrink-0" role="img" aria-label={STATUS_WORDS[song.status]}>
      <circle cx="12" cy="12" r={r} fill="none" strokeWidth="3" className="stroke-stone-200" />
      <circle
        cx="12"
        cy="12"
        r={r}
        fill="none"
        strokeWidth="3"
        strokeLinecap="round"
        className="stroke-primary transition-[stroke-dasharray] duration-700"
        strokeDasharray={`${f * c} ${c}`}
        transform="rotate(-90 12 12)"
      />
      <circle
        cx="12"
        cy="12"
        r={r}
        fill="none"
        strokeWidth="3"
        strokeLinecap="round"
        style={{ transformOrigin: "12px 12px" }}
        className="stroke-primary/30 motion-safe:animate-spin"
        strokeDasharray={`${0.12 * c} ${c}`}
      />
    </svg>
  );
}

/** One song's row: grip, title, artist and state, then its buttons. Also the dragged copy (lifted). */
export function RowFace({
  song,
  hint,
  grip,
  lead,
  lifted,
  onArtist,
  children,
}: {
  song: KaraokeSong;
  hint?: string;
  grip?: ReactNode;
  lead?: ReactNode;
  lifted?: boolean;
  /** The artist's name opens their songs (ArtistSongs). */
  onArtist?: (name: string) => void;
  children?: ReactNode;
}) {
  const working = !["ready", "failed"].includes(song.status);
  // The cover, else a plain tile of the same size (owner, 26 Nov: "use a placeholder for visual consistency").
  const art = working || lead ? null : <Cover src={song.art} />;
  return (
    <div
      className={cn(
        "flex min-h-[3.25rem] items-center gap-2 py-1.5 pr-1",
        !grip && "pl-1",
        lifted && "rounded-xl bg-card px-3 shadow-lg ring-1 ring-stone-200",
      )}
    >
      {grip ?? (lifted ? <GripVertical className="h-4 w-4 text-muted-foreground" /> : null)}
      {working ? <Ring song={song} /> : (lead ?? art)}
      <div className="min-w-0 flex-1">
        {/* A notch smaller on a phone (owner, 27 Nov: "make fonts slightly smaller for mobile display"). */}
        <div className="truncate text-[15px] font-medium sm:text-base">{song.title}</div>
        <div
          className={cn(
            "truncate text-[13px] sm:text-sm",
            song.status === "failed" ? "text-red-700" : "text-muted-foreground",
          )}
        >
          {song.artist ? (
            <>
              {onArtist ? (
                <button
                  type="button"
                  className="underline-offset-2 hover:text-foreground hover:underline"
                  onClick={() => onArtist(song.artist)}
                >
                  {song.artist}
                </button>
              ) : (
                song.artist
              )}
              {" · "}
            </>
          ) : (
            ""
          )}
          {song.status === "failed"
            ? song.error || STATUS_WORDS.failed
            : song.status === "ready"
              ? mmss(song.audio_s ?? song.duration)
              : `${STATUS_WORDS[song.status]}…`}
          {song.status === "ready" && song.year ? ` · ${song.year}` : ""}
          {song.status === "ready" && song.lyrics?.kind !== "synced" ? " · no timed lyrics" : ""}
          {song.status === "ready" && song.refine ? REFINE_WORDS[song.refine.state] : ""}
          {hint ? ` · ${hint}` : ""}
        </div>
      </div>
      {children && <div className="flex shrink-0 items-center">{children}</div>}
    </div>
  );
}
