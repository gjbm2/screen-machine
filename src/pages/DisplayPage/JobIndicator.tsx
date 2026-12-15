// src/pages/DisplayPage/JobIndicator.tsx
// The pill top-left while a generation job renders to this screen (docs/JOBS.md), drawn by React from the job
// tracker. The ring follows the learned time for this workflow (src/shared/jobs/estimate.ts), the word is
// src/shared/jobs/words.ts. Its look is the art-mode overlays' (routes/overlays/overlay_panel_common_head.html.j2,
// owner 15 Dec): the same dark frosted material, the same edge margin, the "meta" type, and every size a share of
// the screen (the TVs' page is 3840 px wide; the old 16 px text was under 1% of its height).
import React from "react";
import { useJobProgress } from "@/shared/jobs/estimate";
import { useJobs } from "@/shared/jobs/store";
import { STAGE_WORDS, stageLabel } from "@/shared/jobs/words";
import { useScreenJobs } from "./hooks/useScreenJobs";

// The ring eases between the ~500 ms ticks; while a GPU is getting ready its small held slice breathes slowly.
const KEYFRAMES =
  "@keyframes smJobBreathe{0%,100%{opacity:1}50%{opacity:.45}}" +
  "@keyframes smJobIn{from{opacity:0}to{opacity:1}}";

const pillStyle: React.CSSProperties = {
  position: "absolute",
  top: "3vw",
  left: "3vw",
  zIndex: 10000,
  pointerEvents: "none",
  display: "inline-flex",
  alignItems: "center",
  gap: "0.7vw",
  maxWidth: "calc(100% - 6vw)",
  fontFamily: "'Inter', sans-serif",
  fontOpticalSizing: "none",
  fontVariationSettings: "'opsz' 14",
  fontSize: "1.17vw",
  fontWeight: 400,
  letterSpacing: "0.02em",
  lineHeight: 1.3,
  padding: "0.7vw 1.1vw 0.7vw 0.9vw",
  background: "rgba(0, 0, 0, 0.78)",
  color: "rgba(255, 255, 255, 0.75)",
  backdropFilter: "blur(0.6vw)",
  WebkitBackdropFilter: "blur(0.6vw)",
  borderRadius: "0.5vw",
  boxShadow: "0 0.5vw 1.6vw rgba(0, 0, 0, 0.2)",
  animation: "smJobIn 400ms ease",
};

function Ring({ fraction, waiting = false }: { fraction: number; waiting?: boolean }) {
  const p = Math.max(0, Math.min(1, Number.isFinite(fraction) ? fraction : 0)) * 100;
  return (
    <svg viewBox="0 0 36 36" style={{ flex: "none", width: "1.4vw", height: "1.4vw" }}>
      <circle cx="18" cy="18" r="16" fill="none" stroke="rgba(255, 255, 255, 0.3)" strokeWidth="4" />
      <circle
        cx="18" cy="18" r="16" fill="none" stroke="white" strokeWidth="4" pathLength={100}
        strokeDasharray="100" strokeDashoffset={100 - p} strokeLinecap="round" transform="rotate(-90 18 18)"
        style={{
          transition: "stroke-dashoffset 600ms linear",
          animation: waiting ? "smJobBreathe 3s ease-in-out infinite" : undefined,
        }}
      />
    </svg>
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
