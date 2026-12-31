// One scene's own settings as state, for the panel under the modes (ModePanel.tsx) and a screen's card: the values
// (the scene's default, then the room's stored one, then what the finger just set) and the writes. The room keeps one
// set per scene for the whole site, so every place that shows a scene shows the same values. A mode's own settings
// (its scenes taking turns) are held and sent the same way: `of` "mode", with that room's api.

import { useEffect, useMemo, useReducer, useRef } from "react";
import { explainError, type RoomApi } from "./api";
import { valuesEqual } from "./catalog";
import { changedValues, settingDefaults } from "./panelData";
import { SettingsWriter } from "./settingsWriter";
import type { Params, SchemaProperty } from "./types";
import type { NewLogEntry } from "./useRoomConnection";

export function useSceneSettings({
  api,
  of = "scene",
  scene,
  settings,
  stored,
  addLog,
  reportError,
}: {
  api: RoomApi;
  of?: "scene" | "mode";
  /** The scene's preset name (or the mode's); null: none (nothing is ever sent). */
  scene: string | null;
  settings: Record<string, SchemaProperty> | undefined;
  /** status.scene_settings[scene] */
  stored: Params | undefined;
  addLog: (e: NewLogEntry) => void;
  reportError: (e: unknown) => void;
}) {
  const [, bump] = useReducer((n: number) => n + 1, 0);
  const told = useRef({ addLog, reportError });
  told.current = { addLog, reportError };
  const writer = useMemo(
    () =>
      new SettingsWriter(async (body) => {
        if (!scene) return;
        try {
          await (of === "mode" ? api.modeSettings(scene, body) : api.sceneSettings(scene, body));
        } catch (e) {
          told.current.reportError(e);
          told.current.addLog({ type: "ui", level: "error", summary: `${scene}: settings refused: ${explainError(e)}`, data: body });
          throw e;
        }
      }, bump),
    [api, of, scene],
  );
  useEffect(() => {
    writer.open();
    return () => writer.close();
  }, [writer]);

  const defaults = useMemo(() => settingDefaults(settings), [settings]);
  // after every render: a status, or a send that has just finished, may have caught up with the finger
  useEffect(() => writer.settle(stored ?? {}, defaults));

  const changed = changedValues(settings, stored, writer.held);
  return {
    values: { ...defaults, ...changed } as Params,
    /** Only what the room or the finger set. */
    changed,
    /** The names whose value isn't the scene's own. */
    differs: new Set(Object.keys(changed).filter((k) => !valuesEqual(changed[k], defaults[k]))),
    busy: writer.busy,
    taken: writer.taken,
    error: writer.error ? explainError(writer.error) : null,
    change: (name: string, value: unknown) => writer.change(name, value),
    press: (name: string) => writer.press(name),
    back: (name: string) => writer.change(name, defaults[name]),
    reset: () => writer.reset(defaults),
  };
}
