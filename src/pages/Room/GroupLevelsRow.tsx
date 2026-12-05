// Each light group's level by hand (owner, 5 Dec: "more wash from the pars ... allow global adjustment"): one slider a
// group, 25-300 % of what the scenes give it (100 % = as the scenes have it), on the Lights page and the Room page's
// Lights fold under the dimmer. show_service keeps it across a restart (PUT /show/api/v1/brightness {groups}). A
// change is sent when the slider rests. Not drawn where the show has no such setting or no light groups.

import { useEffect, useRef, useState } from "react";
import { Slider } from "@/components/ui/slider";
import { explainError, type RoomApi } from "./api";
import { CARD_CLASS } from "./theme";

const REST_MS = 300;

export function GroupLevelsRow({ api, connected, reportError }: { api: RoomApi; connected: boolean; reportError: (e: unknown) => void }) {
  const [groups, setGroups] = useState<{ id: string; label: string }[] | null>(null);
  const [levels, setLevels] = useState<Record<string, number>>({});
  const [max, setMax] = useState(3);
  const timers = useRef<Record<string, number>>({});

  useEffect(() => {
    const ac = new AbortController();
    Promise.all([api.lightGroups(ac.signal), api.groupLevels(ac.signal)])
      .then(([sp, b]) => {
        if (!b || b.groups === undefined) return;            // an older show_service: no such setting
        const lg = sp?.light_groups ?? {};
        setGroups(Object.entries(lg).filter(([id, g]) => id !== "*" && (g.members?.length ?? 0) > 0)
          .map(([id, g]) => ({ id, label: g.label || id })));
        setLevels(b.groups ?? {});
        if (typeof b.group_max === "number") setMax(b.group_max);
      })
      .catch(() => {});
    return () => {
      ac.abort();
      for (const t of Object.values(timers.current)) window.clearTimeout(t);
    };
  }, [api]);

  if (!groups || groups.length === 0) return null;
  const change = (id: string, v: number) => {
    setLevels((l) => ({ ...l, [id]: v }));
    window.clearTimeout(timers.current[id]);
    timers.current[id] = window.setTimeout(() => {
      api.setGroupLevel(id, Math.abs(v - 1) < 0.01 ? null : v)
        .then((r) => r?.groups && setLevels(r.groups))
        .catch((e) => reportError(new Error(explainError(e))));
    }, REST_MS);
  };
  return (
    <div className={CARD_CLASS} data-testid="group-levels-row">
      <div className="space-y-1 px-3 py-3 sm:px-4">
        <span className="text-base font-medium">Levels</span>
        {groups.map((g) => {
          const v = levels[g.id] ?? 1;
          return (
            <label key={g.id} className="grid grid-cols-[7rem_1fr_3.5rem] items-center gap-3 text-sm">
              <span className="truncate text-stone-700">{g.label}</span>
              <Slider aria-label={`${g.label} level`} min={0.25} max={max} step={0.05} value={[v]} className="py-3"
                disabled={!connected} onValueChange={([x]) => change(g.id, x)} />
              <span className="text-right tabular-nums text-stone-600">{Math.round(v * 100)}%</span>
            </label>
          );
        })}
      </div>
    </div>
  );
}
