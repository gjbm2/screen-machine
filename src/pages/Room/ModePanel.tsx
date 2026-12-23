// The panel under the mode tiles, drawn from data only (panelData.ts): for each room showing a scene a mode holds, its
// siblings to choose among and that scene's own settings; then what the mode itself lists ("panel" in modes.json):
// room targets, or a purpose-built block. Nothing to show: nothing drawn. A new mode, scene or setting needs no code
// here; only a new block does (BLOCKS).

import { lazy, Suspense, useEffect, useState, type ComponentType, type ReactNode } from "react";
import { Check, ChevronDown, RotateCcw } from "lucide-react";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { cn } from "@/lib/utils";
import { shortNames } from "@/components/room/TodayCard";
import { explainError, type RoomApi } from "./api";
import { Notice, Spinner } from "./bits";
import { panelItems, type PanelItem, type PanelRoom } from "./panelData";
import { ParamForm } from "./ParamForm";
import { eachOf, type LiveMember } from "./roomFx";
import { editable, Folded, inWords, ValueControl, type Schema } from "./SchemaControls";
import { CARD_CLASS, THEME_CLASS } from "./theme";
import { Thumb } from "./Thumb";
import type { Catalog, LibraryScene, ModeDef, RoomDescribe, RoomStatus, SchemaProperty, ZoneStatus } from "./types";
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

/** The scene's own picture; null while it has none and would borrow its plug-in's, which shows another scene. */
const ownThumb = (s: LibraryScene) => (s.thumb?.includes(`/${s.name}.png`) ? s.thumb : null);

/** A scene in the drop-down: its picture and name. With no picture of its own, the name alone. */
function SceneLine({ scene, label, api, busy }: { scene: LibraryScene | undefined; label: string; api: RoomApi; busy?: boolean }) {
  const thumb = scene && ownThumb(scene);
  return (
    <>
      {thumb && <Thumb src={api.thumbUrl(thumb)} className="aspect-video w-16 shrink-0 rounded-md" />}
      <span className="min-w-0 flex-1 text-[15px] font-medium leading-snug">{label}</span>
      {busy && <Spinner />}
    </>
  );
}

/** The sibling scenes to choose among, as a drop-down (owner, 23 Dec: a row that scrolled sideways hid half of them). */
function SceneSelect({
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
  const shown = pending ?? (room.on.length === 1 ? room.on[0] : null);
  const now = room.strip.find((s) => s.name === shown);
  const label = now?.label ?? "Each screen its own scene";
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        disabled={disabled}
        data-testid="scene-select"
        data-scene-on={pending === null ? shown ?? undefined : undefined}
        aria-label={`${room.name}: scene, ${label}. Change scene`}
        aria-busy={pending !== null || undefined}
        className="flex min-h-12 w-full items-center gap-2.5 rounded-xl border border-stone-300 bg-white px-2 py-1.5 text-left hover:bg-stone-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
      >
        <SceneLine scene={now} label={label} api={api} busy={pending !== null} />
        <ChevronDown className="h-5 w-5 shrink-0 text-stone-500" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        className={cn(THEME_CLASS, "max-h-[var(--radix-dropdown-menu-content-available-height)] w-[var(--radix-dropdown-menu-trigger-width)] overflow-y-auto rounded-2xl p-1.5")}
      >
        {room.strip.map((s) => {
          const on = room.on.includes(s.name);
          return (
            <DropdownMenuItem
              key={s.name}
              data-scene={s.name}
              aria-current={on || undefined}
              onSelect={() => onPick(s.name, s.label)}
              className={cn("min-h-11 gap-2.5 rounded-lg px-2 py-1", on && "bg-teal-50")}
            >
              <SceneLine scene={s} label={s.label} api={api} />
              {on && <Check className="h-4 w-4 shrink-0 text-teal-700" aria-label="on now" />}
            </DropdownMenuItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** A live screen's frame rate drawn on it, on or off: the same setting as the switch in the screen's card
 *  (diag.<screen>, LiveDetails.tsx). */
function FrameRateSwitch({ screen, name, label, api, status, connected, addLog, reportError }: Shared & { screen: string; name: string; label: string }) {
  const [want, setWant] = useState<boolean | null>(null); // a tap the room hasn't shown yet
  const [error, setError] = useState<string | null>(null);
  const hud = status.screens?.[screen]?.hud;
  const on = hud?.wanted === "fps";
  useEffect(() => {
    if (want === null) return;
    if (want === on) return setWant(null);
    const t = setTimeout(() => setWant(null), PENDING_MS);
    return () => clearTimeout(t);
  }, [want, on]);
  const id = `mp-fps-${screen}`;
  const failed = error ?? (on ? hud?.failed : null);
  const toggle = (v: boolean) => {
    setWant(v);
    setError(null);
    api
      .setTargets({ [`diag.${screen}`]: v ? "fps" : false })
      .then(() => addLog({ type: "ui", summary: `${name}: frame rate on the screen ${v ? "on" : "off"}` }))
      .catch((e) => {
        setWant(null);
        setError(explainError(e));
        reportError(e);
      });
  };
  return (
    <div data-testid={`fps-${screen}`}>
      <div className="flex min-h-11 items-center gap-3">
        <Label htmlFor={id} className="flex min-h-11 min-w-0 flex-1 items-center text-[15px] font-medium leading-snug">
          {label}
        </Label>
        <Switch id={id} checked={want ?? on} disabled={!connected} onCheckedChange={toggle} />
      </div>
      {failed && <Notice tone="bad">{failed}</Notice>}
    </div>
  );
}

/** One for each live screen of a room, in sight in every live mode (owner, 23 Dec: "it can be per screen, but it needs
 *  to be visible"). */
function FrameRates({ members, ...shared }: Shared & { members: LiveMember[] }) {
  const short = shortNames(members.map((m) => m.name));
  return (
    <div>
      {members.map((m, i) => (
        <FrameRateSwitch key={m.id} screen={m.id} name={m.name} label={members.length > 1 ? `Show FPS on ${short[i]}` : "Show FPS on the screen"} {...shared} />
      ))}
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
  return (
    <div className={card("space-y-2")} data-testid={`modepanel-${room.id}`}>
      {named && <Caption>{room.name}</Caption>}
      {room.strip.length > 0 && <SceneSelect room={room} api={api} pending={pending} disabled={!connected} onPick={pick} />}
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
      <FrameRates members={room.members} api={api} status={status} connected={connected} addLog={addLog} reportError={reportError} />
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
  live,
  refresh,
  catalog,
  describe,
  mode,
  zones,
  ...shared
}: Shared & {
  rooms: PanelRoom[];
  /** Every room (or lone screen) with a live screen, whatever is on it. */
  live: { room: { id: string; name: string }; members: LiveMember[] }[];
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
  const others = live.filter((l) => l.members.length > 0 && !rooms.some((r) => r.id === l.room.id));
  if (!rooms.length && !others.length && !items.length && !zoned.length) return null;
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
      {others.map((l) => (
        <div key={l.room.id} className={card()}>
          <FrameRates members={l.members} {...shared} />
        </div>
      ))}
      {zoned.map((z) => (
        <ZoneItems key={z.zone.room} zone={z.zone} panel={z.mode?.panel} {...shared} />
      ))}
    </section>
  );
}
