// src/pages/DisplayPage/JobIndicator.tsx
// The pill top-left while a generation job renders to this screen (docs/JOBS.md); the look of the old
// overlay_generating template, drawn by React from the job tracker instead of server HTML. The ring follows the
// learned time for this workflow (src/shared/jobs/estimate.ts), the word is src/shared/jobs/words.ts.
// Small and faint on purpose (owner, 15 Dec: "it was suitably low key"). Its size follows the actual output, never
// the pixel count, by the overlays' rule (routes/overlays/overlay_panel_common_head.html.j2; owner, 16 Dec: "Job
// pill should be similar logic"): the sizes it was built at on a 1920-wide layout (16 px text, 20 px from the
// corner, a 24 px ring), held as a share of the width, so a 3840-wide page shows the same size on the glass and
// not half of it. The 12 px floor is the original one, for a small test window. Everything is in em off the text.
import React from "react";
import { useJobProgress } from "@/shared/jobs/estimate";
import { useJobs } from "@/shared/jobs/store";
import { STAGE_WORDS, stageLabel } from "@/shared/jobs/words";
import type { DisplayController } from "./control/DisplayController";
import type { ArtLoading } from "./control/protocol";
import { useScreenJobs } from "./hooks/useScreenJobs";

// The ring eases between the ~500 ms ticks; while a GPU is getting ready its small held slice breathes slowly.
const KEYFRAMES =
  "@keyframes smJobBreathe{0%,100%{opacity:1}50%{opacity:.45}}" +
  "@keyframes smJobIn{from{opacity:0}to{opacity:1}}";

const pillStyle: React.CSSProperties = {
  position: "absolute",
  top: "1.25em",
  left: "1.25em",
  zIndex: 10000,
  pointerEvents: "none",
  display: "inline-flex",
  alignItems: "center",
  gap: "0.75em",
  maxWidth: "calc(100% - 2.5em)",
  fontSize: "max(12px, 0.8333vw)",
  padding: "0.75em 0.875em",
  background: "rgba(0, 0, 0, 0.3)",
  color: "rgba(255, 255, 255, 0.5)",
  fontWeight: 400,
  backdropFilter: "blur(0.375em)",
  WebkitBackdropFilter: "blur(0.375em)",
  borderRadius: "0.75em",
  boxShadow: "0 0.625em 1.875em rgba(0, 0, 0, 0.2)",
  animation: "smJobIn 400ms ease",
};

function Ring({ fraction, waiting = false, overS = 0.6 }: { fraction: number; waiting?: boolean; overS?: number }) {
  const p = Math.max(0, Math.min(1, Number.isFinite(fraction) ? fraction : 0)) * 100;
  return (
    <svg viewBox="0 0 36 36" style={{ flex: "none", width: "1.5em", height: "1.5em" }}>
      <circle cx="18" cy="18" r="16" fill="none" stroke="rgba(255, 255, 255, 0.3)" strokeWidth="4" />
      <circle
        cx="18" cy="18" r="16" fill="none" stroke="white" strokeWidth="4" pathLength={100}
        strokeDasharray="100" strokeDashoffset={100 - p} strokeLinecap="round" transform="rotate(-90 18 18)"
        style={{
          transition: `stroke-dashoffset ${overS}s linear`,
          animation: waiting ? "smJobBreathe 3s ease-in-out infinite" : undefined,
        }}
      />
    </svg>
  );
}

const LOADING_STALE_MS = 25_000; // room_service says it twice a second, then at each step of the switch (up to ~10 s apart)
const LOADED_WAIT_MS = 4000;

/** The same pill while a live scene loads behind the art (owner, 26 Dec), until the art begins to move (27 Dec: it went away
 *  part way): over the art, then over the live picture that still shows that art. */
export function LoadingIndicator({ controller }: { controller: DisplayController }) {
  const [loading, setLoading] = React.useState<ArtLoading | null>(null);
  React.useEffect(() => {
    let timer = 0;
    const off = controller.onArtLoading((l, end) => {
      window.clearTimeout(timer);
      if (l || !end) return setLoading(l);
      const until = performance.now() + LOADED_WAIT_MS;
      const look = () => {
        const at = controller.shownAt(end.session, end.pts);
        const now = performance.now();
        if ((at !== null && now >= at) || now > until) setLoading(null);
        else timer = window.setTimeout(look, at === null ? 30 : Math.min(100, Math.max(4, at - now)));
      };
      look();
    });
    return () => {
      window.clearTimeout(timer);
      off();
    };
  }, [controller]);
  React.useEffect(() => {
    if (!loading) return;
    const t = window.setTimeout(() => setLoading(null), LOADING_STALE_MS);
    return () => window.clearTimeout(t);
  }, [loading]);
  // drawn from empty first, so that a scene that was loaded already has a ring to fill
  const done = loading ? (loading.done ?? 0) : null;
  const [drawn, setDrawn] = React.useState(0);
  React.useEffect(() => {
    if (done === null) return setDrawn(0);
    const t = window.setTimeout(() => setDrawn(done), 50);
    return () => window.clearTimeout(t);
  }, [done]);
  if (!loading) return null;
  return (
    <div data-sm-loading style={{ position: "fixed", inset: 0, zIndex: 3, pointerEvents: "none" }}>
      <style>{KEYFRAMES}</style>
      <div style={pillStyle}>
        <Ring fraction={drawn} waiting={!loading.done} overS={loading.over_s ?? undefined} />
        <div>{loading.label}</div>
      </div>
    </div>
  );
}

/**
 * `hidden` (frozen or live) hides the pill at once but keeps the subscription; it takes no part in settle.
 * A guest sees one plain stage word beside the ring (owner, 27 Oct): no numbers, no technical words, no raw errors.
 */
export function JobIndicator({ screenId, hidden }: { screenId: string; hidden: boolean }) {
  const view = useScreenJobs(screenId);
  const { clockOffset } = useJobs(screenId);
  const activeJob = view?.kind === "active" ? view.job : null;
  // one small interval, only while a job is active and the pill is showing
  const progress = useJobProgress(activeJob, clockOffset, !hidden);
  if (!view || hidden) return null;

  let body: React.ReactNode;
  if (view.kind === "active") {
    body = (
      <>
        <Ring fraction={progress.fraction} waiting={progress.phase === "waiting"} />
        <div>{stageLabel(view.job, progress.phase)}</div>
      </>
    );
  } else if (view.kind === "published") {
    body = (
      <>
        <Ring fraction={1} />
        <div>{STAGE_WORDS.published}</div>
      </>
    );
  } else {
    body = <div>{STAGE_WORDS.failed}</div>;
  }

  return (
    <>
      <style>{KEYFRAMES}</style>
      <div data-sm-job={view.job.id} style={pillStyle}>
        {body}
      </div>
    </>
  );
}
