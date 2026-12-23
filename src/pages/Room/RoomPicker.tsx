// Which room the controls are for, while a room has its own modes (zones.ts placesOf): one button per room with the mode
// it is in, red while one of its screens is live, so both rooms' state is in view whichever is picked. The pick is
// shared with the header's mode menu (roomPick.ts). Without mode zones it isn't drawn.

import { cn } from "@/lib/utils";
import { Spinner } from "./bits";
import type { RoomPlace } from "./zones";

export function RoomPicker({
  places,
  here,
  modeName,
  onPick,
  className,
}: {
  places: RoomPlace[];
  here: RoomPlace | undefined;
  /** A mode's label in that room's own modes. */
  modeName: (room: string | null, mode: string) => string;
  onPick: (room: string | null) => void;
  className?: string;
}) {
  if (places.length < 2) return null;
  return (
    <div role="radiogroup" aria-label="Room" data-testid="room-picker" className={cn("flex gap-1 rounded-2xl bg-stone-200/60 p-1", className)}>
      {places.map((p) => {
        const on = p === here;
        const mode = p.target ?? p.current;
        const live = p.live.length > 0;
        return (
          <button
            key={p.room ?? "_site"}
            type="button"
            role="radio"
            aria-checked={on}
            data-room={p.room ?? "_site"}
            onClick={() => onPick(p.room)}
            className={cn(
              "min-h-12 min-w-0 flex-1 rounded-xl px-3 py-1.5 text-left leading-snug focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              on ? "bg-card shadow-sm" : "hover:bg-white/50",
            )}
          >
            <span className={cn("block truncate text-base", on ? "font-semibold text-stone-900" : "font-medium text-stone-600")}>{p.name}</span>
            <span className="flex min-w-0 items-center gap-1.5 text-sm text-stone-600">
              {p.target && <Spinner className="h-3.5 w-3.5 shrink-0" />}
              <span className="truncate">{mode ? modeName(p.room, mode) : "…"}</span>
              {live && (
                <span className="inline-flex shrink-0 items-center gap-1 font-medium text-red-700">
                  <span aria-hidden className="h-2 w-2 rounded-full bg-red-600 motion-safe:animate-pulse" /> Live
                </span>
              )}
            </span>
          </button>
        );
      })}
    </div>
  );
}
