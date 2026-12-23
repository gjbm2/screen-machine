// The karaoke in a fold on the Room page: the page's own player in its slim row, the next three songs and who sings
// them, and the way to the page. No frame of its own; nothing at all while the karaoke doesn't answer.

import { useEffect, useMemo, useState } from "react";
import { ChevronRight } from "lucide-react";
import { AppLink } from "@/components/nav/AppLink";
import { karaokePageUrl } from "@/components/nav/appNav";
import { NowPlaying } from "./NowPlaying";
import { songsToCome } from "./queueView";
import { RowFace } from "./rows";
import { SingerTag } from "./Singer";
import { useKaraoke } from "./useKaraoke";

const NEXT_SHOWN = 3;
/** Out of reach this long: the block goes (one missed poll doesn't make the page jump). */
const GONE_MS = 5000;

export default function KaraokeBlock() {
  const { st, err, toast, act, skewRef } = useKaraoke({ seen: true });
  const songs = useMemo(() => new Map((st?.songs ?? []).map((s) => [s.id, s])), [st?.songs]);
  const failing = !!err;
  const [gone, setGone] = useState(false);
  useEffect(() => {
    if (!failing) return setGone(false);
    const t = window.setTimeout(() => setGone(true), GONE_MS);
    return () => window.clearTimeout(t);
  }, [failing]);

  if (gone || !st?.player || !st.queue) return null;
  const next = songsToCome(st).flatMap((e) => {
    const song = songs.get(e.song_id ?? "");
    return song ? [{ e, song }] : [];
  });
  const on = st.player.state !== "stopped" && !!st.player.song_id;
  return (
    <div className="min-w-0" data-testid="karaoke-block">
      {(on || next.length > 0) && (
        <NowPlaying st={st} skew={skewRef.current} songs={songs} act={act} part="row" bare withVoice />
      )}
      {next.length > 0 ? (
        <ul className="mt-1 divide-y divide-stone-200/70 px-1">
          {next.slice(0, NEXT_SHOWN).map(({ e, song }) => (
            <li key={e.qid}>
              <RowFace song={song}>
                {e.singers?.length ? <SingerTag singers={e.singers} /> : null}
              </RowFace>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1 px-2 py-1.5 text-sm text-muted-foreground">Nothing queued</p>
      )}
      {toast && (
        <p role="alert" className="px-2 py-1 text-sm text-red-700">
          {toast}
        </p>
      )}
      <AppLink
        href={karaokePageUrl()}
        className="inline-flex min-h-11 items-center gap-1 px-2 text-sm font-medium text-primary hover:underline"
      >
        Open karaoke <ChevronRight className="h-4 w-4" aria-hidden />
      </AppLink>
    </div>
  );
}
