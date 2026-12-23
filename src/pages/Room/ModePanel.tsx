// The panel under the mode tiles, drawn from data only (panelData.ts): for each room showing a scene a mode holds, its
// siblings to choose among and that scene's own settings; then what the mode itself lists ("panel" in modes.json):
// room targets, or a purpose-built block. Nothing to show: nothing drawn. A new mode, scene or setting needs no code
// here; only a new block does (BLOCKS).

import { lazy, Suspense, useEffect, useRef, useState, type ComponentType, type KeyboardEvent, type ReactNode } from "react";
import { RotateCcw } from "lucide-react";
import { cn } from "@/lib/utils";
import { explainError, type RoomApi } from "./api";
import { Notice, Spinner } from "./bits";
import { panelItems, type PanelItem, type PanelRoom } from "./panelData";
import { ParamForm } from "./ParamForm";
import { eachOf } from "./roomFx";
import { editable, Folded, inWords, ValueControl, type Schema } from "./SchemaControls";
import { CARD_CLASS } from "./theme";
import { Thumb } from "./Thumb";
import type { Catalog, ModeDef, RoomDescribe, RoomStatus, SchemaProperty, ZoneStatus } from "./types";
import { useDescribe } from "./useDescribe";
import type { NewLogEntry } from "./useRoomConnection";
import { useSceneSettings } from "./useSceneSettings";
import { useTargetValue } from "./useTargetValue";
import { friendlyName } from "./words";

/** A block that doesn't load (the app was updated under this page) leaves its place empty. */
const block = (load: () => Promise<{ default: ComponentType }>) => lazy(() => load().catch(() => ({ default: () => null })));

const BLOCKS: Record<string, ComponentType> = {
  karaoke: block(() => import("@/pages/Karaoke/KaraokeBlock")),
};

/** A chosen scene that never arrives is let go after this long. */
const PENDING_MS = 15_000;
const NO_NAMES: ReadonlySet<string> = new Set();

interface Shared {
  api: RoomApi;
  status: RoomStatus;
  connected: boolean;
  addLog: (e: NewLogEntry) => void;
  reportError: (e: unknown) => void;
}

const card = (...more: string[]) => cn(CARD_CLASS, "mt-3 px-3 py-2.5 empty:hidden sm:px-3.5", ...more);

function Caption({ children }: { children: ReactNode }) {
  return <h3 className="mb-2 text-[15px] font-semibold leading-snug text-stone-700">{children}</h3>;
}

// ── A room's scene ───────────────────────────────────────────────────────────

/** The sibling scenes as picture tiles in one sideways-scrolling row; the one on is ringed. */
function SceneStrip({
  room,
  api,
  pending,
  disabled,
  onPick,
}: {
  room: PanelRoom;
  api: RoomApi;
  pending: string | null;
  disabled: boolean;
  onPick: (scene: string, label: string) => void;
}) {
  const row = useRef<HTMLDivElement>(null);
  const lead = pending ?? room.on[0];
  useEffect(() => {
    // the one on in view, moving the row only, never the page
    const el = row.current?.querySelector<HTMLElement>(`[data-scene="${CSS.escape(lead)}"]`);
    if (el && row.current) row.current.scrollLeft = el.offsetLeft - (row.current.clientWidth - el.offsetWidth) / 2;
  }, [lead]);
  const onKeyDown = (e: KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const tiles = [...(row.current?.querySelectorAll<HTMLElement>("[role=radio]") ?? [])];
    const at = tiles.indexOf(document.activeElement as HTMLElement);
    tiles[(at + step + tiles.length) % tiles.length]?.focus();
  };
  return (
    <div
      ref={row}
      role="radiogroup"
      aria-label={`${room.name}: scene`}
      onKeyDown={onKeyDown}
      className="relative -mx-3 flex gap-2 overflow-x-auto overscroll-x-contain px-3 py-1 [scrollbar-width:none] sm:-mx-3.5 sm:px-3.5"
    >
      {room.strip.map((s) => {
        const on = room.on.includes(s.name);
        const coming = pending === s.name;
        return (
          <button
            key={s.name}
            type="button"
            role="radio"
            aria-checked={on}
            aria-busy={coming || undefined}
            tabIndex={s.name === lead ? 0 : -1}
            data-scene={s.name}
            disabled={disabled}
            onClick={() => onPick(s.name, s.label)}
            className={cn(
              "w-[7.25rem] shrink-0 rounded-xl p-1 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60",
              coming ? "bg-amber-50 ring-2 ring-amber-400" : on ? "bg-teal-50 ring-2 ring-teal-600" : "hover:bg-stone-100",
            )}
          >
            <span className="relative block">
              <Thumb src={api.thumbUrl(s.thumb)} className="aspect-video w-full rounded-lg" />
              {coming && (
                <span className="absolute inset-0 grid place-items-center rounded-lg bg-black/30 text-white">
                  <Spinner />
                </span>
              )}
            </span>
            <span className="mt-1 line-clamp-2 px-0.5 text-[13px] font-medium leading-tight">{s.label}</span>
          </button>
        );
      })}
    </div>
  );
}

function RoomScene({
  room,
  named,
  settings,
  refresh,
  api,
  status,
  connected,
  addLog,
  reportError,
}: Shared & {
  room: PanelRoom;
  named: boolean;
  settings: Record<string, SchemaProperty> | undefined;
  /** Read the room's live screens again. */
  refresh: () => void;
}) {
  const [pending, setPending] = useState<string | null>(null);
  const [refused, setRefused] = useState<string | null>(null);
  const arrived = pending !== null && room.scenes.length === 1 && room.scenes[0] === pending;
  useEffect(() => {
    if (pending === null) return;
    if (arrived) return setPending(null);
    const t = setTimeout(() => setPending(null), PENDING_MS);
    return () => clearTimeout(t);
  }, [pending, arrived]);

  const ss = useSceneSettings({
    api,
    scene: room.scene,
    settings,
    stored: room.scene ? status.scene_settings?.[room.scene] : undefined,
    addLog,
    reportError,
  });

  const pick = (scene: string, label: string) => {
    if (pending || (room.scenes.length === 1 && room.scenes[0] === scene)) return;
    setPending(scene);
    setRefused(null);
    eachOf(room.members, (m) => api.cue(m.id, { to: scene, at: "now" }))
      .then(() => addLog({ type: "ui", summary: `${room.name}: changing scene to ${label} accepted` }))
      .catch((e) => {
        reportError(e);
        const msg = explainError(e);
        setPending(null);
        setRefused(msg);
        addLog({ type: "ui", level: "error", summary: `${room.name}: changing scene to ${label} refused: ${msg}` });
      })
      .finally(refresh);
  };

  const rows = room.scene && settings && Object.keys(settings).length > 0;
  const error = refused ?? ss.error;
  if (!room.strip.length && !rows) return null;
  return (
    <div className={card("space-y-2")} data-testid={`modepanel-${room.id}`}>
      {named && <Caption>{room.name}</Caption>}
      {room.strip.length > 0 && <SceneStrip room={room} api={api} pending={pending} disabled={!connected} onPick={pick} />}
      {rows && (
        <ParamForm
          key={room.scene}
          compact
          idPrefix={`mp-${room.id}`}
          schema={{ properties: settings }}
          values={ss.values}
          overridden={NO_NAMES}
          onChange={(k, v) => (settings[k]?.["x-ui"]?.widget === "button" ? ss.press(k) : ss.change(k, v))}
          onReset={ss.back}
          disabled={!connected || pending !== null}
          emptyText={null}
        />
      )}
      {error && <Notice tone="bad">{error}</Notice>}
      {rows && ss.differs.size > 0 && (
        <button
          type="button"
          onClick={ss.reset}
          disabled={!connected || pending !== null}
          className="-mb-1 ml-auto flex min-h-11 items-center gap-1.5 rounded-xl px-2 text-sm text-muted-foreground hover:bg-stone-100 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
        >
          <RotateCcw className="h-3.5 w-3.5" aria-hidden /> Reset
        </button>
      )}
    </div>
  );
}

// ── What the mode lists ──────────────────────────────────────────────────────

/** A room target, from its own schema; one with parts (off, or on with an output and a volume) folds to a line. */
function TargetRow({ target, describe, api, status, connected, addLog, reportError }: Shared & { target: string; describe: RoomDescribe }) {
  const d = describe.targets[target];
  const schema = d?.schema as Schema | undefined;
  const label = schema?.["x-ui"]?.label ?? d?.label ?? friendlyName(target);
  const [subsystem, ...rest] = target.split(".");
  const m = status.subsystems?.[subsystem]?.members?.[rest.join(".")];
  const [error, setError] = useState<string | null>(null);
  const { value, change } = useTargetValue(api, target, m?.believed ?? m?.desired ?? schema?.default, {
    onSent: (v) => {
      setError(null);
      addLog({ type: "effect", level: "info", summary: `${label}: ${inWords(schema, v)}` });
    },
    onRefused: (e) => {
      setError(explainError(e));
      reportError(e);
    },
  });
  if (!schema || schema["x-ui"]?.hidden || !editable(schema)) return null;
  const control = <ValueControl schema={schema} value={value} onChange={change} disabled={!connected} />;
  const parts = !!schema.oneOf?.length || schema.type === "object" || schema.type === "array" || !!schema.properties;
  return (
    <div data-target={target} className="space-y-1.5">
      {parts ? (
        <Folded title={label} summary={inWords(schema, value)}>
          {control}
        </Folded>
      ) : (
        <>
          <p className="text-[15px] font-medium leading-snug">{label}</p>
          {control}
        </>
      )}
      {error && <Notice tone="bad">{error}</Notice>}
    </div>
  );
}

function ModeItems({ items, describe, name, ...shared }: Shared & { items: PanelItem[]; describe: RoomDescribe | null; name?: string }) {
  const targets = items.flatMap((x) => ("target" in x ? [x.target] : []));
  const blocks = items.flatMap((x) => ("block" in x ? [x.block] : []));
  return (
    <>
      {describe && targets.length > 0 && (
        <div className={card("space-y-3")}>
          {name && <Caption>{name}</Caption>}
          {targets.map((t) => (
            <TargetRow key={t} target={t} describe={describe} {...shared} />
          ))}
        </div>
      )}
      {blocks.map((b) => {
        const Block = BLOCKS[b];
        return (
          <div key={b} className={card()}>
            <Suspense fallback={null}>
              <Block />
            </Suspense>
          </div>
        );
      })}
    </>
  );
}

/** A mode zone's own mode's items, from that room's own targets. */
function ZoneItems({ zone, panel, ...shared }: Shared & { zone: ZoneStatus; panel: ModeDef["panel"] }) {
  const { describe } = useDescribe(shared.api.forRoom(zone.room), zone.config?.revision, true);
  return <ModeItems items={panelItems(panel, describe?.targets, BLOCKS)} describe={describe} name={zone.name || zone.room} {...shared} />;
}

export function ModePanel({
  rooms,
  refresh,
  catalog,
  describe,
  mode,
  zones,
  ...shared
}: Shared & {
  rooms: PanelRoom[];
  refresh: (roomId: string) => void;
  catalog: Catalog | null;
  describe: RoomDescribe | null;
  /** The site's current mode. */
  mode: ModeDef | undefined;
  /** Each mode zone with its current mode. */
  zones: { zone: ZoneStatus; mode: ModeDef | undefined }[];
}) {
  const items = panelItems(mode?.panel, describe?.targets, BLOCKS);
  const zoned = zones.filter((z) => Array.isArray(z.mode?.panel) && z.mode.panel.length > 0);
  if (!rooms.length && !items.length && !zoned.length) return null;
  return (
    <section aria-label="Mode settings" data-testid="mode-panel">
      {rooms.map((r) => (
        <RoomScene
          key={r.id}
          room={r}
          named={rooms.length > 1}
          // (no scene_settings in the status: this room_service has nowhere to keep them)
          settings={r.scene && shared.status.scene_settings ? catalog?.presets?.scenes?.[r.scene]?.settings : undefined}
          refresh={() => refresh(r.id)}
          {...shared}
        />
      ))}
      <ModeItems items={items} describe={describe} {...shared} />
      {zoned.map((z) => (
        <ZoneItems key={z.zone.room} zone={z.zone} panel={z.mode?.panel} {...shared} />
      ))}
    </section>
  );
}
