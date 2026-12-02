// Record session (owner, 2 Dec: "record the pianist's entire set on midi for future ref ... for the entire evening
// not just for a single track"; "record session should be both mp4 of live audio AND midi"). show_service's
// session_tape.py through room_service's /show pass-through:
//   GET  /show/api/v1/session          {recording, id, elapsed_s, box, fetch, sessions, error}
//   POST /show/api/v1/session {on}     Record session / Stop
//   GET  /show/api/v1/session/files/<id>/<name>   a saved session's .m4a or .mid
// The recording is made on the drawing-room sender's own disk (the mic and the piano's MIDI), so the house network or
// a restart can't punch holes in it; "box" is that sender's own word (from its mic heartbeat). Stop asks first (an
// evening's recording ends there), then the files are fetched and made (audio as AAC in MP4, the MIDI as a .mid that
// also shows in Recordings). The row sits at the top of the Room page's Piano fold.

import { useCallback, useEffect, useMemo, useState } from "react";
import { Circle, Download, Square } from "lucide-react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { cn } from "@/lib/utils";
import type { RoomApi } from "./api";
import { Spinner } from "./bits";
import { clock } from "./RecordButton";

interface SessionBox {
  id?: string;
  s?: number;
  notes?: number;
  audio_s?: number;
  rec_audio?: boolean;
  err?: string | null;
  age_s?: number;
}

interface SessionFetch {
  state: "idle" | "waiting" | "running" | "done" | "failed";
  id?: string;
  audio?: string | null;
  audio_s?: number | null;
  silence_s?: number | null;
  midi?: string | null;
  notes?: number | null;
  why?: string | null;
  error?: string;
}

export interface SessionView {
  recording: boolean;
  id: string | null;
  elapsed_s: number | null;
  box: SessionBox | null;
  fetch: SessionFetch;
  sessions: { id: string; title: string; files: string[]; audio_s?: number | null; notes?: number | null }[];
  error: string | null;
}

const POLL_REC_MS = 2_000;
const POLL_IDLE_MS = 10_000;

async function call<T>(baseUrl: string, method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const r = await fetch(`${baseUrl}${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!r.ok) throw new Error(r.status === 404 ? "The music side doesn't have Record session yet" : `HTTP ${r.status}`);
  return (await r.json()) as T;
}

/** The session's state, polled every 2 s while recording or saving, else every 10 s (only while the page shows). */
export function useSession(api: RoomApi): [SessionView | null, (v: SessionView) => void] {
  const [view, setView] = useState<SessionView | null>(null);
  const busy = !!view && (view.recording || view.fetch.state === "waiting" || view.fetch.state === "running");
  useEffect(() => {
    let stop = false;
    let timer: number | undefined;
    const ac = new AbortController();
    const poll = async () => {
      if (document.visibilityState === "visible") {
        const v = await call<SessionView>(api.baseUrl, "GET", "/show/api/v1/session", undefined, ac.signal).catch(() => null);
        if (stop) return;
        if (v) setView(v);
      }
      timer = window.setTimeout(() => void poll(), busy ? POLL_REC_MS : POLL_IDLE_MS);
    };
    void poll();
    return () => {
      stop = true;
      ac.abort();
      window.clearTimeout(timer);
    };
  }, [api, busy]);
  return [view, setView];
}

/** The Piano fold's closed line while a session records: "● Recording the session · 1:23:45". */
export function sessionSummary(v: SessionView | null): string | null {
  return v?.recording ? `● Recording the session · ${clock(v.elapsed_s ?? 0)}` : null;
}

function boxWords(v: SessionView): { text: string; ok: boolean } {
  const b = v.box;
  if (!b || b.id !== v.id) return { text: "Waiting for the drawing-room box to start recording…", ok: false };
  if (b.err) return { text: `The box: ${b.err}`, ok: false };
  const notes = `${(b.notes ?? 0).toLocaleString()} notes`;
  const audio = b.rec_audio ? `audio ${clock(b.audio_s ?? 0)}` : "no audio right now (is the Mic switched off?)";
  return { text: `On the box: ${notes} · ${audio}`, ok: !!b.rec_audio };
}

export function SessionRecord({ api, view, setView, className }: {
  api: RoomApi;
  view: SessionView | null;
  setView: (v: SessionView) => void;
  className?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  const files = useCallback(
    (id: string, name: string) => `${api.baseUrl}/show/api/v1/session/files/${encodeURIComponent(id)}/${encodeURIComponent(name)}`,
    [api],
  );
  const send = async (on: boolean) => {
    setBusy(true);
    setErr(null);
    try {
      setView(await call<SessionView>(api.baseUrl, "POST", "/show/api/v1/session", { on }));
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const last = useMemo(() => {
    const f = view?.fetch;
    if (!f || f.state === "idle") return null;
    return f;
  }, [view]);
  if (!view) return null;
  const box = view.recording ? boxWords(view) : null;
  const saved = last?.state === "done" && last.id ? view.sessions.find((s) => s.id === last.id) : undefined;

  return (
    <div className={cn("space-y-2", className)} data-testid="session-record">
      <div className="flex flex-wrap items-center gap-3">
        {view.recording ? (
          <button
            type="button"
            onClick={() => setAsking(true)}
            className="inline-flex h-12 items-center gap-2 rounded-full bg-rose-600 px-5 text-base font-medium text-white hover:bg-rose-700"
            data-testid="session-stop"
          >
            {busy ? <Spinner /> : <Square className="h-4 w-4 fill-current" aria-hidden />} Stop session
          </button>
        ) : (
          <button
            type="button"
            onClick={() => void send(true)}
            className="inline-flex h-12 items-center gap-2 rounded-full border border-stone-300 bg-white px-5 text-base font-medium hover:bg-stone-50"
            data-testid="session-start"
          >
            {busy ? <Spinner /> : <Circle className="h-4 w-4 fill-rose-600 text-rose-600" aria-hidden />} Record session
          </button>
        )}
        <p className="min-w-0 flex-1 text-[15px] text-stone-700">
          {view.recording ? (
            <>
              <span className="font-medium text-rose-700">● {clock(view.elapsed_s ?? 0)}</span> · the room's audio and the piano, all evening
            </>
          ) : (
            "The room's audio and the piano's MIDI, as long as it runs"
          )}
        </p>
      </div>
      {box && <p className={cn("px-1 text-sm", box.ok ? "text-muted-foreground" : "text-amber-700")}>{box.text}</p>}
      {last && (last.state === "waiting" || last.state === "running") && (
        <p className="flex items-center gap-2 px-1 text-sm text-muted-foreground">
          <Spinner /> Saving the session (fetching it from the box and making the files)…
        </p>
      )}
      {last?.state === "failed" && (
        <p className="px-1 text-sm text-rose-700">
          Saving didn't finish: {last.error || "unknown"}. Nothing is lost: it is still on the box.{" "}
          <button
            type="button"
            className="font-medium underline"
            onClick={() => last.id && void call<SessionView>(api.baseUrl, "POST", `/show/api/v1/session/fetch/${last.id}`).then(setView)}
          >
            Try again
          </button>
        </p>
      )}
      {saved && (
        <div className="space-y-1 px-1 text-sm text-stone-700">
          <p>
            Saved: {saved.title}
            {last?.audio_s != null ? ` · audio ${clock(last.audio_s)}` : ""}
            {last?.notes != null ? ` · ${last.notes.toLocaleString()} notes` : ""}
            {last?.midi ? " · the MIDI is in Recordings" : ""}
          </p>
          {last?.why && <p className="text-muted-foreground">{last.why}</p>}
          <div className="flex flex-wrap gap-3">
            {saved.files.map((f) => (
              <a key={f} href={files(saved.id, f)} className="inline-flex min-h-11 items-center gap-1.5 font-medium text-teal-800 hover:underline">
                <Download className="h-4 w-4" aria-hidden /> {f.endsWith(".m4a") ? "Audio (.m4a)" : "MIDI (.mid)"}
              </a>
            ))}
          </div>
        </div>
      )}
      {(err || view.error) && <p className="px-1 text-sm text-rose-700">{err || view.error}</p>}
      <AlertDialog open={asking} onOpenChange={setAsking}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Stop recording the session?</AlertDialogTitle>
            <AlertDialogDescription>
              {clock(view.elapsed_s ?? 0)} so far. It's then saved as audio and MIDI; a new Record session starts a new
              one.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep recording</AlertDialogCancel>
            <AlertDialogAction onClick={() => void send(false)}>Stop and save</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
