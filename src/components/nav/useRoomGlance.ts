// The room at a glance, for every page's header (PageHeader.tsx, AppNav's mode menu, the app menu): the mode it is in
// (and going to), and whether a screen is live. Read from the shared room link (roomLink.ts: one probe and one events
// socket for the page, started by any user), so it costs no polling. The modes themselves (labels, icons) are read once
// from room_service and again when modes.json changes. While a room has its own modes, all of it is the room picked on
// this device (roomPick.ts), and `places` lists the rooms.

import { useEffect, useState } from "react";
import { liveStateOf, roomApi, useRoomLink } from "@/components/room/roomLink";
import { usePickedRoom } from "@/components/room/roomPick";
import type { ModeDef } from "@/pages/Room/types";
import { placeOf, placesOf, zoneOf, type RoomPlace } from "@/pages/Room/zones";
import { modeLabel } from "@/pages/Room/words";

/** Each room's modes as last read ("" = the site's). */
const read = new Map<string, { rev: string; modes: Record<string, ModeDef> }>();
const loading = new Set<string>();
const subs = new Set<() => void>();

function loadModes(room: string | null, rev: string) {
  const key = room ?? "";
  if (loading.has(key) || read.get(key)?.rev === rev) return;
  loading.add(key);
  const api = roomApi();
  void (room ? api.forRoom(room) : api)
    .modes()
    .then((m) => {
      const v = m?.modes;
      if (v && typeof v === "object") {
        read.set(key, { rev, modes: v });
      }
    })
    .catch(() => {
      /* the mode's plain name will do */
    })
    .finally(() => {
      loading.delete(key);
      subs.forEach((f) => f());
    });
}

export interface RoomGlance {
  /** The room answers this page (so Room, Music and Lights links work from here). */
  onLan: boolean | null;
  /** A screen is live (or going live): the running mode's label, e.g. "Party". Null when every screen shows art. */
  liveMode: string | null;
  /** The mode the room is in, and the one it's switching to (null when not switching). Null without the room. */
  current: string | null;
  target: string | null;
  /** The modes, in the file's order (null until read). */
  modes: Record<string, ModeDef> | null;
  /** This page may switch the room. */
  canControl: boolean;
  /** The rooms to pick from ([] unless a room has its own modes), and the one all this is about. */
  places: RoomPlace[];
  here: RoomPlace | undefined;
  /** A mode's label in that room's modes. */
  modeName: (room: string | null, mode: string) => string;
}

export function useRoomGlance(): RoomGlance {
  const room = useRoomLink();
  const [, bump] = useState(0);
  const status = room.status;
  const places = placesOf(status);
  const here = placeOf(places, usePickedRoom());
  const mode = here?.room ? zoneOf(status, here.room)?.mode : status?.mode;
  const current = mode?.current ?? null;
  const modes = read.get(here?.room ?? "")?.modes ?? null;
  const live = Object.entries(status?.screens ?? {}).some(([id, s]) => {
    if (here && !here.screens.includes(id)) return false;
    const ls = liveStateOf(s);
    return ls === "live" || ls === "entering";
  });
  // "room revision" per room, as one string: what to read again
  const revs = [` ${status?.config?.revision ?? ""}`, ...places.flatMap((p) => (p.room ? [`${p.room} ${zoneOf(status, p.room)?.config?.revision ?? ""}`] : []))].join("\n");
  useEffect(() => {
    const fn = () => bump((n) => n + 1);
    subs.add(fn);
    if (current && room.canControl)
      for (const r of revs.split("\n")) loadModes(r.slice(0, r.indexOf(" ")) || null, r.slice(r.indexOf(" ") + 1));
    return () => {
      subs.delete(fn);
    };
  }, [current, revs, room.canControl]);
  return {
    onLan: room.onLan,
    liveMode: live ? (current ? modeLabel(current, modes) : "Live") : null,
    current,
    target: mode?.target && mode.target !== current ? mode.target : null,
    modes,
    canControl: room.canControl,
    places,
    here,
    modeName: (r, m) => modeLabel(m, read.get(r ?? "")?.modes ?? null),
  };
}
