// A room target set by hand from its own schema's control: the page shows the finger's value while it is on its way
// (a slider is sent once it rests), then the room's again. Used by the Screens row and the panel under the modes.

import { useEffect, useRef, useState } from "react";
import type { RoomApi } from "./api";
import { jsonKey } from "./SchemaControls";

const REST_MS = 350;       // the slider has stopped: send
const HOLD_MS = 6000;      // how long the page keeps showing what was sent before it trusts the room again

export function useTargetValue(
  api: RoomApi,
  target: string,
  now: unknown,
  { onSent, onRefused }: { onSent?: (v: unknown) => void; onRefused?: (e: unknown) => void },
) {
  const [held, setHeld] = useState<{ v: unknown } | null>(null);
  const send = useRef<number | null>(null);
  const drop = useRef<number | null>(null);
  useEffect(() => {
    if (held && jsonKey(held.v) === jsonKey(now)) setHeld(null);
  }, [now, held]);
  useEffect(
    () => () => {
      if (send.current) window.clearTimeout(send.current);
      if (drop.current) window.clearTimeout(drop.current);
    },
    [],
  );
  const change = (v: unknown) => {
    setHeld({ v });
    if (send.current) window.clearTimeout(send.current);
    if (drop.current) window.clearTimeout(drop.current);
    send.current = window.setTimeout(() => {
      api
        .setTargets({ [target]: v })
        .then(() => onSent?.(v))
        .catch((e) => {
          setHeld(null);
          onRefused?.(e);
        });
      drop.current = window.setTimeout(() => setHeld(null), HOLD_MS);
    }, REST_MS);
  };
  return { value: held ? held.v : now, change };
}
