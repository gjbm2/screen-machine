// Which room this device is controlling, while a room has its own modes (zones.ts placesOf): one choice for the Room page
// and the header's mode menu, remembered here. Owner, 23 Dec: "how do I choose which Room I am adjusting ... live mode is
// per room (or per screen) not global".

import { useSyncExternalStore } from "react";
import { storageGet, storageSet } from "@/pages/Room/api";

const KEY = "sm_room_pick";
let picked: string | null | undefined;
const subs = new Set<() => void>();

function get(): string | null {
  if (picked === undefined) picked = storageGet(KEY) || null;
  return picked;
}

/** `room`: a mode zone's id; null: the rooms on the site's modes. */
export function pickRoom(room: string | null) {
  if (get() === room) return;
  picked = room;
  storageSet(KEY, room ?? "");
  subs.forEach((f) => f());
}

export function usePickedRoom(): string | null {
  return useSyncExternalStore((f) => (subs.add(f), () => subs.delete(f)), get, () => null);
}
