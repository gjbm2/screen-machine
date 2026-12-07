// The DMX box that is shared with other set-ups (fixtures.yaml nodes.<id>.reconfigure; docs/GIGBAR_RIG.md §2.5). It
// goes out to other networks and comes back set up for them. The lights side sets it up for this network by itself
// when a mode with these lights starts; "Set it up" here does the same when asked (POST
// /show/api/v1/rig/nodes/{id}/reconfigure, up to about 20 s). `place="top"` shows only a box that isn't answering, as a
// warning with the button; `place="list"` shows the ones that answer, as a quiet card.

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Notice, Spinner } from "@/pages/Room/bits";
import { CARD_CLASS, TAP_BUTTON_CLASS } from "@/pages/Room/theme";
import { explainLightsError, type LightsApi } from "./api";
import type { SharedBox } from "./lib";

/** A result is shown for this long after the set-up ran. */
const RESULT_SHOWN_S = 600;

export function DmxBoxes({
  boxes,
  api,
  place,
  onDone,
}: {
  boxes: SharedBox[];
  api: LightsApi;
  place: "top" | "list";
  onDone: () => void;
}) {
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const shown = boxes.filter((b) => (place === "top" ? !b.answering : b.answering));
  if (shown.length === 0) return null;

  const setUp = (id: string, force = false) => {
    setBusy(id);
    setErr(null);
    api
      .reconfigureBox(id, force)
      .catch((e) => setErr(explainLightsError(e)))
      .finally(() => {
        setBusy(null);
        onDone();
      });
  };
  const result = (b: SharedBox) =>
    b.last && b.last.words && (b.last.at === null || Date.now() / 1000 - b.last.at < RESULT_SHOWN_S) ? b.last : null;
  const working = (b: SharedBox) => busy === b.id || b.running;

  if (place === "top") {
    return (
      <>
        {shown.map((b) => {
          const r = result(b);
          return (
            <Notice key={b.id} tone="warn" className="text-base">
              <div data-testid={`dmx-box-${b.id}`}>
                <p>
                  <strong>The DMX box isn't answering,</strong> so the lights on it won't work. If it has been used
                  somewhere else, it is probably still set up for that network.
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-3">
                  <Button className={TAP_BUTTON_CLASS} disabled={working(b)} onClick={() => setUp(b.id)}>
                    {working(b) ? (
                      <>
                        <Spinner className="mr-2" /> Setting it up…
                      </>
                    ) : (
                      "Set it up for this network"
                    )}
                  </Button>
                  {working(b) && <span className="text-sm">This takes up to 20 seconds.</span>}
                </div>
                {!working(b) && r && !r.ok && (
                  <p className="mt-2 text-sm">
                    {r.words}{" "}
                    {r.did === "other_box" && (
                      <button type="button" className="underline" onClick={() => setUp(b.id, true)}>
                        Send it anyway
                      </button>
                    )}
                  </p>
                )}
                {!working(b) && err && <p className="mt-2 text-sm">{err}</p>}
              </div>
            </Notice>
          );
        })}
      </>
    );
  }

  return (
    <section aria-label="DMX box" className="space-y-2" data-testid="dmx-boxes">
      <h2 className="text-lg font-semibold text-stone-800">DMX box</h2>
      <p className="text-sm text-muted-foreground">
        This box is shared with other set-ups. When it comes back, it is set up for this network by itself as soon as a
        mode uses these lights.
      </p>
      {shown.map((b) => {
        const r = result(b);
        return (
          <div key={b.id} className={cn(CARD_CLASS, "px-3 py-3 sm:px-4")} data-testid={`dmx-box-${b.id}`}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-base">
                <span className="mr-2 inline-block h-2.5 w-2.5 rounded-full bg-emerald-500" aria-hidden />
                <span className="font-medium">{b.name ?? b.id}</span>
                <span className="text-muted-foreground"> · connected{b.ip ? ` at ${b.ip}` : ""}</span>
              </p>
              <Button variant="outline" className="h-10 rounded-xl px-4" disabled={working(b)} onClick={() => setUp(b.id)}>
                {working(b) ? (
                  <>
                    <Spinner className="mr-2" /> Checking…
                  </>
                ) : (
                  "Set it up again"
                )}
              </Button>
            </div>
            {!working(b) && r && (
              <p className="mt-2 text-sm text-muted-foreground">
                {r.auto ? "Set up by itself: " : ""}
                {r.words}
              </p>
            )}
            {!working(b) && err && <p className="mt-2 text-sm text-red-700">{err}</p>}
          </div>
        );
      })}
    </section>
  );
}
