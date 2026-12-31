// Which room the controls are for, while a room has its own modes (zones.ts placesOf): the room's name as a small
// drop-down, first in the Room page's status line and beside "Go to" in the app menu (owner, 23 Dec: "should be a drop
// down inside the 'breadcrumb' style line at the very top and alongside 'Goto' in the burger menu"). Each room is listed
// with the mode it is in, and "Live" while one of its screens is. The pick is shared and remembered (roomPick.ts).
// Without mode zones it isn't drawn.

import { Check, ChevronDown } from "lucide-react";
import { useRoomGlance } from "@/components/nav/useRoomGlance";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { THEME_CLASS } from "@/pages/Room/theme";
import { placeOf, type RoomPlace } from "@/pages/Room/zones";
import { pickRoom, usePickedRoom } from "./roomPick";

/** What a room is doing, in a few words: "Aquarium", "switching to Fireside". */
export function placeWords(p: RoomPlace, modeName: (room: string | null, mode: string) => string): string {
  return p.target ? `switching to ${modeName(p.room, p.target)}` : p.current ? modeName(p.room, p.current) : "";
}

export function LiveDot() {
  return (
    <span className="inline-flex shrink-0 items-center gap-1 text-sm font-medium text-red-700">
      <span aria-hidden className="h-2 w-2 rounded-full bg-red-600 motion-safe:animate-pulse" /> Live
    </span>
  );
}

export function RoomSelect({ places: own, align = "start", className }: { places?: RoomPlace[]; align?: "start" | "end"; className?: string }) {
  const glance = useRoomGlance();
  const picked = usePickedRoom();
  // The Room page hands over the rooms from its own connection: the header's may still be finding the room.
  const places = own ?? glance.places;
  const here = own ? placeOf(own, picked) : glance.here;
  const { modeName } = glance;
  if (places.length < 2 || !here) return null;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        data-testid="room-select"
        aria-label={`Room: ${here.name}. Change room`}
        className={cn(
          "inline-flex min-h-11 shrink-0 items-center gap-0.5 rounded-lg font-medium text-teal-800 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          className,
        )}
      >
        {here.name}
        <ChevronDown className="h-4 w-4 opacity-70" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent align={align} className={cn(THEME_CLASS, "w-64 rounded-2xl p-1.5")}>
        {places.map((p) => (
          <DropdownMenuItem key={p.room ?? "_site"} onSelect={() => pickRoom(p.room)} data-room={p.room ?? "_site"} className="min-h-11 gap-2 rounded-lg text-base">
            <span className="min-w-0 flex-1 leading-snug">
              <span className={cn("block truncate", p === here && "font-semibold")}>{p.name}</span>
              <span className="block truncate text-sm text-muted-foreground">{placeWords(p, modeName)}</span>
            </span>
            {p.live.length > 0 && <LiveDot />}
            {p === here && <Check className="h-4 w-4 shrink-0 text-teal-700" aria-label="this one" />}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
