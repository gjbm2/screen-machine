// /settings/lights, Light setup: add, place and identify the room's lights (contract D), and the appliances worked by
// remote. A sub-page of Settings (setup lives in Settings; /lights works the lights, Control.tsx): the app's one header
// (PageHeader) with "‹ Settings" back to Settings › Lights.
// Every light show_service's rig knows (GET /show/api/v1/rig, polled every 2 s while the page is visible): the DMX
// lights on Art-Net boxes, which are added, edited and removed here, and the Hue lamps from the Hue bridge, whose
// status and colour come from room_service (it drives them). Lights are grouped by room (rooms.json), each row with its
// kind; names drop their room's name; where a light is comes from the Room map once it's placed there. Each row has
// Identify. Add a light is the page's main action (LightForm.tsx; Move it inside it). A light bar's lights have a card
// of their own under the room's, headed by the bar's name and where it is, its parts by kind (lib.groupByBar).
// "Lights | Room" at the top (?tab=3d, else remembered on this device) switches to the room editor (RoomTab.tsx: the
// room in 3D, walked through, orbited or seen as a plan from above; three.js is loaded only when shown). The Room map
// is its plan view now (?tab=map still opens it there). "Aim the spots" (?tab=aim, AimTab.tsx) points the moving heads
// at the room's places and teaches them, one card per head.
// ?light=<id> opens that light's row (from a light's "Set up this light ›"). What a light does is chosen on /lights and
// the Room page, not here. Same light, warm skin as /room (its theme and pieces).
// Under the lights, Appliances worked by remote (RemoteControls.tsx): added from a device type (glitterball, pinspot),
// each button learned and tested through the RM4 Pro, removed. Then Smart plugs (PlugControls.tsx; docs/PLUGS.md), then
// the Hazer's set-up (Hazer.tsx: how thick Light is and how fast the haze clears, by eye; /settings/lights#hazer).

import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Plus } from "lucide-react";
import { AppMenu } from "@/components/nav/AppMenu";
import { settingsUrl } from "@/components/nav/appNav";
import { PageHeader, type HeaderStatus } from "@/components/nav/PageHeader";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { RoomApi, storageGet, storageSet } from "@/pages/Room/api";
import { Notice, Spinner, Unroll } from "@/pages/Room/bits";
import { DeviceList } from "@/pages/Room/Devices";
import { CARD_CLASS, RoomThemeStyle, TAP_BUTTON_CLASS, THEME_CLASS } from "@/pages/Room/theme";
import type { Fixture } from "@/pages/Room/types";
import { useFixtures } from "@/pages/Room/useFixtures";
import { LightsApi } from "./api";
import { LightSheet } from "./LightForm";
import { LightItem, type LightView } from "./LightItem";
import {
  doingWords,
  fixtureStatus,
  fixtureSwatch,
  groupByBar,
  kindWords,
  lightInModes,
  modeUseLines,
  roomOfLight,
  screenSpots,
  shortName,
  statusOf,
  swatchOf,
  whereWords,
  type LightRow,
  type ModeUse,
  type Placeable,
} from "./lib";
import { AimTab } from "./AimTab";
import { DmxBoxes } from "./DmxBox";
import { RemoteControls } from "./RemoteControls";
import { PlugControls } from "./PlugControls";
import { HazerSetup } from "./Hazer";
import { hazerPresent, useHaze } from "./haze";
import { useLightTypes, useRig, useRoomFacts, useSpace } from "./useRig";

const RoomTab = lazy(() => import("./RoomTab"));

type Tab = "lights" | "3d" | "aim";
const TAB_KEY = "lights.tab";

/** The tab last shown on this device (Room's storage helpers: a blocked store reads as none). */
function storedTab(): Tab {
  const t = storageGet(TAB_KEY);
  return t === "map" || t === "3d" ? "3d" : t === "aim" ? "aim" : "lights";
}

/** The tab title while on this page, put back on the way out. */
function usePageTitle(title: string) {
  useEffect(() => {
    const prev = document.title;
    document.title = title;
    return () => {
      document.title = prev;
    };
  }, [title]);
}

const byPlace = (a: LightRow, b: LightRow) =>
  Number(b.hue) - Number(a.hue) ||
  (a.zone ?? "~").localeCompare(b.zone ?? "~") ||
  a.label.localeCompare(b.label, undefined, { numeric: true });

interface Group {
  key: string;
  title: string;
  roomId: string | null;
  rows: LightRow[];
}

export default function LightsPage() {
  usePageTitle("Light setup · screen/machine");
  const [params, setParams] = useSearchParams();
  const api = useMemo(() => new LightsApi(), []);
  const roomApi = useMemo(() => new RoomApi(api.roomUrl), [api]);
  const rig = useRig(api);
  const types = useLightTypes(api);
  const facts = useRoomFacts(api.roomUrl, true);
  const fixtures = useFixtures(roomApi, true);
  const space = useSpace(api);
  const haze = useHaze(api.roomUrl, 3000);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [editing, setEditing] = useState<LightRow | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const focusId = params.get("light");
  const [tab, setTabState] = useState<Tab>(() => {
    const asked = params.get("tab");
    return focusId || window.location.hash === "#hazer"
      ? "lights"
      : asked === "map" || asked === "3d"
        ? "3d"
        : asked === "aim"
          ? "aim"
          : storedTab();
  });
  const [mapNav] = useState(() => params.get("tab") === "map");     // an old Room map link: the plan view
  const [mapSelect, setMapSelect] = useState<string | null>(null);
  const setTab = (t: Tab) => {
    setTabState(t);
    storageSet(TAB_KEY, t);
    const next = new URLSearchParams(params);
    next.delete("light");
    if (t !== "lights") next.set("tab", t);
    else next.delete("tab");
    setParams(next, { replace: true });
  };
  // The map's words change when something is moved there: read the room again when coming back to the list.
  const reloadSpace = space.reload;
  useEffect(() => {
    if (tab !== "3d") reloadSpace();
  }, [tab, reloadSpace]);

  const rows = useMemo(() => rig.rows ?? [], [rig.rows]);
  const dmxCount = rows.filter((r) => r.dmx).length;
  const hueById = useMemo(() => {
    const m = new Map<string, Fixture>();
    for (const f of fixtures.view?.fixtures ?? []) if (f.kind === "hue") m.set(f.id, f);
    return m;
  }, [fixtures.view]);
  const bridge = fixtures.view?.hue?.bridge ?? null;
  const lampColours = useMemo(() => Object.fromEntries([...hueById].map(([id, f]) => [id, fixtureSwatch(f)])), [hueById]);

  const spots = useMemo(() => screenSpots(space.space, rig.all, facts.screenNames), [space.space, rig.all, facts.screenNames]);
  const describe = facts.describe;

  /** The modes that set a light: its own entry, else (a light the room hasn't picked up yet) its kind's. */
  const inModes = useMemo(
    () =>
      (id: string, dmx: boolean): ModeUse[] => {
        const target = dmx ? `light.${id}` : id;
        const room = roomOfLight(facts.rooms, id, dmx);
        const known = !!describe?.targets?.[target];
        const kinds = known || !dmx ? [] : ["light", ...(room ? [`${room.id}:lights`, `${room.id}:light`] : [])];
        return lightInModes(describe?.modes, target, kinds);
      },
    [describe, facts.rooms],
  );

  const viewOf = (r: LightRow): LightView => {
    const room = roomOfLight(facts.rooms, r.id, r.dmx);
    const f = r.hue ? hueById.get(r.id) : undefined;
    return {
      name: shortName(r.label, room?.name),
      kind: kindWords(r),
      where: whereWords(r.id, space.space, spots, r.placement, r.zone),
      status: f ? fixtureStatus(f) : statusOf(r),
      swatch: f ? fixtureSwatch(f) : { hex: swatchOf(r) },
      doing: f?.status_text || doingWords(r),
      modes: describe ? modeUseLines(inModes(r.id, r.dmx)) : null,
    };
  };

  // By room (rooms.json), the rooms with lights only; lights no room lists last.
  const groups = useMemo((): Group[] => {
    const out: Group[] = [];
    const taken = new Set<string>();
    for (const room of facts.rooms) {
      const mine = rows.filter((r) => !taken.has(r.id) && roomOfLight(facts.rooms, r.id, r.dmx)?.id === room.id);
      if (!mine.length) continue;
      mine.forEach((r) => taken.add(r.id));
      out.push({ key: room.id, title: room.name, roomId: room.id, rows: [...mine].sort(byPlace) });
    }
    const rest = rows.filter((r) => !taken.has(r.id)).sort(byPlace);
    if (rest.length) out.push({ key: "_rest", title: out.length ? "Not in a room" : "Lights", roomId: null, rows: rest });
    return out;
  }, [rows, facts.rooms]);

  // The map: lights by their short names, screens by the screen's own name.
  const mapThings = useMemo(
    (): Placeable[] =>
      rig.all.map((t) => {
        if (t.kind === "screen") return { ...t, label: (t.screen && facts.screenNames[t.screen]) || t.label };
        const room = roomOfLight(facts.rooms, t.id, rows.find((r) => r.id === t.id)?.dmx ?? false);
        return { ...t, label: shortName(t.label, room?.name) };
      }),
    [rig.all, rows, facts.rooms, facts.screenNames],
  );

  const status: HeaderStatus | null = rig.error
    ? rig.rows
      ? { tone: "warn", word: "Reconnecting", sentence: rig.error, pulse: true }
      : { tone: "bad", word: "Offline", sentence: rig.error }
    : rig.at
      ? null
      : { tone: "muted", word: "Connecting" };

  const openAdd = () => {
    setEditing(null);
    if (!types.types) types.reload();
    setSheetOpen(true);
  };
  const openEdit = (r: LightRow) => {
    setEditing(r);
    if (!types.types) types.reload();
    setSheetOpen(true);
  };

  return (
    <div className={cn(THEME_CLASS, "min-h-screen bg-background text-base text-foreground antialiased")}>
      <RoomThemeStyle />
      <div className={cn("mx-auto w-full px-4 pb-16 sm:px-6", tab === "lights" ? "max-w-3xl" : "max-w-[1500px]")}>
        <PageHeader
          title="Light setup"
          current="settings"
          onMenu={() => setMenuOpen(true)}
          back={{ to: settingsUrl("lights"), label: "Settings" }}
          status={status}
        />

        <main className="space-y-5 pt-2">
          <div role="tablist" aria-label="Show" className="grid grid-cols-3 rounded-full border border-stone-200 bg-card p-1 shadow-sm" data-testid="lights-tabs">
            {(
              [
                ["lights", "Lights"],
                ["3d", "Room"],
                ["aim", "Aim the spots"],
              ] as [Tab, string][]
            ).map(([t, words]) => (
              <button
                key={t}
                type="button"
                role="tab"
                aria-selected={tab === t}
                onClick={() => setTab(t)}
                className={cn(
                  "min-h-10 rounded-full text-[15px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  tab === t ? "bg-teal-600 text-white" : "text-stone-700 hover:bg-stone-100",
                )}
              >
                {words}
              </button>
            ))}
          </div>

          {tab === "aim" ? (
            rig.rows === null ? (
              <p className="flex items-center gap-2 py-3 text-base text-muted-foreground">
                <Spinner /> Finding the lights…
              </p>
            ) : (
              <AimTab api={api} rows={rows} ui={rig.ui} space={space.space} onTaught={() => { rig.refresh(); reloadSpace(); }} />
            )
          ) : tab === "3d" ? (
            <Suspense
              fallback={
                <p className="flex items-center gap-2 py-3 text-base text-muted-foreground">
                  <Spinner /> Drawing the room…
                </p>
              }
            >
              <RoomTab api={api} space={space} things={mapThings} lamps={lampColours} selectId={mapSelect} plan={mapNav || !!mapSelect}
                onSettings={(id) => { const r = rows.find((x) => x.id === id); if (r) openEdit(r); }} />
            </Suspense>
          ) : (
            <>
              <div className="space-y-2">
                <Button onClick={openAdd} className={cn(TAP_BUTTON_CLASS, "w-full sm:w-auto")} data-testid="add-light">
                  <Plus aria-hidden /> Add a light
                </Button>
                <p className="text-[15px] text-muted-foreground">
                  {rig.rows !== null && dmxCount === 0
                    ? "No DMX lights yet. Plug one into an Art-Net box on the house network, then add it here."
                    : "Plug it into an Art-Net box on the house network, then tell the room what it is and where."}
                </p>
              </div>

              {rig.error && (
                <Notice tone={rig.rows ? "warn" : "bad"} className="text-base">
                  {rig.error}
                </Notice>
              )}

              {rig.off !== null && (
                <Notice tone="warn" className="text-base">
                  <p>The lights side isn't driving any lights right now, so they won't follow the music or identify.</p>
                  {rig.off && (
                    <Unroll title={<span className="text-sm">Details</span>} className="mt-1">
                      <p className="pb-1 text-sm">{rig.off}</p>
                    </Unroll>
                  )}
                </Notice>
              )}

              <DmxBoxes boxes={rig.boxes} api={api} place="top" onDone={rig.refresh} />

              {rig.rows === null ? (
                !rig.error && (
                  <p className="flex items-center gap-2 py-3 text-base text-muted-foreground">
                    <Spinner /> Finding the lights…
                  </p>
                )
              ) : (
                groups.map((g) => {
                  const byBar = groupByBar(g.rows, space.space, spots);
                  const item = (r: LightRow, over?: Partial<LightView>) => (
                    <LightItem
                      key={r.id}
                      row={r}
                      view={{ ...viewOf(r), ...over }}
                      api={api}
                      types={types.types ?? []}
                      focus={focusId === r.id}
                      onEdit={openEdit}
                      onChanged={rig.refresh}
                    />
                  );
                  return (
                    <section key={g.key} aria-label={g.title} data-testid={`lights-group-${g.key}`}>
                      <h2 className="text-lg font-semibold text-stone-800">{g.title}</h2>
                      {g.rows.some((r) => r.hue) && (
                        <p className="mb-2 text-sm text-muted-foreground">
                          The Hue lamps come from the Hue bridge{bridge ? ` (${bridge})` : ""} and are named in the Hue app.
                        </p>
                      )}
                      {byBar.rest.length > 0 && (
                        <div className={cn(CARD_CLASS, "mt-2 px-3 py-2 sm:px-4")}>
                          <DeviceList>{byBar.rest.map((r) => item(r))}</DeviceList>
                        </div>
                      )}
                      {byBar.bars.map((bar) => (
                        <div key={bar.id} role="group" aria-label={bar.label} data-testid={`bar-${bar.id}`}>
                          <h3 className="mt-4 text-base font-semibold text-stone-700">
                            {bar.label}
                            {bar.where && <span className="font-normal text-muted-foreground"> · {bar.where}</span>}
                          </h3>
                          <div className={cn(CARD_CLASS, "mt-2 px-3 py-2 sm:px-4")}>
                            <DeviceList>
                              {bar.rows.flat().map(({ item: r, name }) => item(r, { name, where: viewOf(r).where ?? `On ${bar.label}` }))}
                            </DeviceList>
                          </div>
                        </div>
                      ))}
                    </section>
                  );
                })
              )}

              <DmxBoxes boxes={rig.boxes} api={api} place="list" onDone={rig.refresh} />

              <RemoteControls api={roomApi} />

              <PlugControls api={roomApi} />

              {hazerPresent(haze.view) && <HazerSetup api={haze.api} view={haze.view} error={haze.error} describe={describe} onView={haze.setView} />}

              {rig.problems.length > 0 && (
                <Unroll title="Things to check" hint={`${rig.problems.length}`} testId="lights-problems">
                  <ul className="list-disc space-y-1 pb-2 pl-6 text-[15px]">
                    {rig.problems.map((p) => (
                      <li key={p}>{p}</li>
                    ))}
                  </ul>
                </Unroll>
              )}
            </>
          )}
        </main>
      </div>

      <LightSheet
        open={sheetOpen}
        onOpenChange={setSheetOpen}
        editing={editing}
        api={api}
        rows={rows}
        types={types}
        ui={rig.ui}
        inModes={describe ? (id) => inModes(id, true) : undefined}
        onSaved={rig.refresh}
        onShowOnMap={(id) => {
          setMapSelect(id);
          setTab("3d");
        }}
      />

      <AppMenu open={menuOpen} onOpenChange={setMenuOpen} current="settings" />
    </div>
  );
}
