// What the panel under the mode tiles shows (ModePanel.tsx), from data only: which rooms show a held scene, its
// siblings, and the mode's own items. A held scene is one the director never picks by itself (tags.auto false) and
// made for a mode (tags.modes): the fires, the aquariums. Pure helpers, no React.

import { isButton, parseSceneSpec } from "./catalog.ts";
import type { LiveMember } from "./roomFx";
import { tagMatches, tagWords } from "./sceneTags.ts";
import type { Library, LibraryScene, ModeDef, Params, SchemaProperty } from "./types";

const words = (v: unknown): string[] => (typeof v === "string" ? [v] : Array.isArray(v) ? v.filter((x) => typeof x === "string") : []);

export function isHeld(s: LibraryScene | undefined): boolean {
  return !!s && s.tags?.auto === false && words(s.tags.modes).length > 0;
}

const sceneOf = (lib: Library | null, name: string) => lib?.scenes.find((s) => s.name === name);

/** The held scenes sharing a mode's word with `name`, itself included, in library order. */
export function siblingsOf(name: string, lib: Library | null): LibraryScene[] {
  const me = sceneOf(lib, name);
  if (!lib || !me || !isHeld(me)) return [];
  const mine = new Set(words(me.tags?.modes));
  return lib.scenes.filter((s) => isHeld(s) && words(s.tags?.modes).some((w) => mine.has(w)));
}

/** A scene spec or picker key as a preset's bare name; null for a plain source. */
export function presetName(spec: Parameters<typeof parseSceneSpec>[0]): string | null {
  const key = typeof spec === "string" && spec.includes(":") ? spec : parseSceneSpec(spec)?.key;
  return key?.startsWith("preset:") ? key.slice(7) : null;
}

export interface PanelRoom {
  id: string;
  name: string;
  /** Its live screens: a scene chosen here goes to each. */
  members: LiveMember[];
  /** The scenes on them, held or not. */
  scenes: string[];
  /** The held ones: ringed in the strip. */
  on: string[];
  /** The scenes to choose among; empty when there is only the one. */
  strip: LibraryScene[];
  /** The scene whose settings show; null while its screens show different held scenes. */
  scene: string | null;
}

/** The rooms (and lone screens) with a held scene on a live screen. `shows`: the scene on a screen, by preset name. */
export function panelRooms(
  rooms: { room: { id: string; name: string }; members: LiveMember[] }[],
  shows: (roomId: string, screenId: string) => string | null | undefined,
  lib: Library | null,
): PanelRoom[] {
  return rooms.flatMap(({ room, members }) => {
    const scenes = [...new Set(members.map((m) => shows(room.id, m.id)).filter((s): s is string => !!s))];
    const on = scenes.filter((s) => isHeld(sceneOf(lib, s)));
    if (!on.length) return [];
    const family = new Set(on.flatMap((s) => siblingsOf(s, lib)));
    const strip = (lib?.scenes ?? []).filter((s) => family.has(s));
    return [{ id: room.id, name: room.name, members, scenes, on, strip: strip.length > 1 ? strip : [], scene: on.length === 1 ? on[0] : null }];
  });
}

/** What the mode puts live on each screen. */
function livesOf(def: ModeDef | undefined): unknown[] {
  const targets = (def as { targets?: Record<string, { value?: unknown } | null> } | undefined)?.targets ?? {};
  return Object.entries(targets).flatMap(([k, t]) => {
    const live = k.startsWith("screens.") ? (t?.value as { live?: unknown } | null | undefined)?.live : undefined;
    return live ? [live] : [];
  });
}

function namedScene(live: unknown): string | null {
  const spec = typeof live === "object" && live && "scene" in live ? live.scene : live;
  return presetName(spec as Parameters<typeof presetName>[0]);
}

/** The mode puts a held scene on a screen (its targets name one). */
export function modeHoldsScene(def: ModeDef | undefined, lib: Library | null): boolean {
  return livesOf(def).some((live) => {
    const name = namedScene(live);
    return !!name && isHeld(sceneOf(lib, name));
  });
}

/** The scenes a mode can be started on, in library order: the siblings of the scene it holds; else the ones its
 *  scene_tags let the director choose from; else the ones made for it by name (tags.modes). None for a mode that draws
 *  on the whole library, or with only the one. */
export function scenesOfMode(mode: string, def: ModeDef | undefined, lib: Library | null): LibraryScene[] {
  const family = new Set<string>();
  for (const live of livesOf(def)) {
    const name = namedScene(live);
    const tags = words((live as { scene_tags?: unknown }).scene_tags);
    const its = name
      ? siblingsOf(name, lib)
      : (lib?.scenes ?? []).filter((s) => (tags.length ? tags : [`modes:${mode}`]).some((t) => tagMatches(tagWords(s.tags), t)));
    its.forEach((s) => family.add(s.name));
  }
  return family.size > 1 ? (lib?.scenes ?? []).filter((s) => family.has(s.name)) : [];
}

export type PanelItem = { target: string } | { block: string };

/** A mode's panel list as what can be drawn, in order: the targets this site has, and the blocks the page knows. */
export function panelItems(panel: unknown, targets: Record<string, unknown> | null | undefined, blocks: Record<string, unknown>): PanelItem[] {
  if (!Array.isArray(panel)) return [];
  return panel.flatMap((x): PanelItem[] => {
    if (typeof x === "string") return targets && x in targets ? [{ target: x }] : [];
    const b = (x as { block?: unknown } | null)?.block;
    return typeof b === "string" && Object.keys(blocks).includes(b) ? [{ block: b }] : [];
  });
}

/** The scene's own values: each setting's default. A button has none. */
export function settingDefaults(settings: Record<string, SchemaProperty> | undefined): Params {
  return Object.fromEntries(
    Object.entries(settings ?? {}).flatMap(([k, p]) => (isButton(p) || p.default === undefined ? [] : [[k, p.default]])),
  );
}

/** What is changed from the scene's defaults: the room's stored values, then what the finger just set. */
export function changedValues(settings: Record<string, SchemaProperty> | undefined, stored: Params | undefined, held: Params): Params {
  return Object.fromEntries(
    Object.entries({ ...stored, ...held }).filter(([k]) => !!settings && k in settings && !isButton(settings[k])),
  );
}
