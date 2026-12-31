// A hold on a mode's tile (owner, 24 Dec: "if I press & hold the mode button it shows list of available scenes ... so that
// we can choose one to start mode directly into a selected scene"): its scenes (panelData.ts scenesOfMode), a sheet from
// the bottom on a phone. A pick switches to the mode with that scene (PUT /api/v1/mode {mode, scene}). A mode with no
// scenes of its own has no list, and a hold on it is a tap.

import { useRef, type ComponentProps } from "react";
import { cn } from "@/lib/utils";
import type { RoomApi } from "./api";
import { SceneLine } from "./ModePanel";
import { ActionSheet } from "./overlays";
import type { LibraryScene } from "./types";
import { usePress } from "./usePress";

/** A mode's tile: a tap, or a hold when it has scenes to choose from. */
export function ModeTile({ onTap, onHold, className, ...rest }: { onTap: () => void; onHold?: () => void } & Omit<ComponentProps<"button">, "onClick">) {
  return (
    <button
      type="button"
      aria-haspopup={onHold ? "dialog" : undefined}
      className={cn("touch-manipulation select-none [-webkit-touch-callout:none]", className)}
      {...rest}
      {...usePress(onTap, onHold)}
    />
  );
}

export function ModeScenes({
  open,
  label,
  scenes,
  held,
  api,
  onPick,
  onClose,
}: {
  open: boolean;
  /** The mode's name. */
  label: string;
  scenes: LibraryScene[];
  /** The mode stays on its scene; otherwise the director moves on from it. */
  held: boolean;
  api: RoomApi;
  onPick: (scene: string) => void;
  onClose: () => void;
}) {
  // the finger that opened it is still down: its release never picks what came up under it
  const pressed = useRef(false);
  return (
    <ActionSheet
      open={open}
      onOpenChange={(o) => {
        pressed.current = false;
        if (!o) onClose();
      }}
      title={label}
      description={held ? "Choose the scene to start." : "Choose the scene to start with. It moves on from there by itself."}
      testId="mode-scenes"
    >
      <ul className="-mx-2" onPointerDownCapture={() => (pressed.current = true)}>
        {scenes.map((s) => (
          <li key={s.name}>
            <button
              type="button"
              data-scene={s.name}
              onClick={(e) => {
                if (e.detail > 0 && !pressed.current) return;
                pressed.current = false;
                onPick(s.name);
              }}
              className="flex min-h-12 w-full items-center gap-2.5 rounded-xl px-2 py-1 text-left hover:bg-stone-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <SceneLine scene={s} label={s.label} api={api} />
            </button>
          </li>
        ))}
      </ul>
    </ActionSheet>
  );
}
