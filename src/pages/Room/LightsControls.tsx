// The room's lights, worked from the Room page's Lights fold and the Lights page (/lights): one dimmer for them all
// (RoomLightsRow.tsx), then each room's lamps (Fixtures.tsx) and its appliances worked by remote (Effects.tsx: the
// glitterball, pinspots), with the hazer's tile among them (Lights/Hazer.tsx: show_service's haze, not a room target;
// in the room whose effects list its socket, else the first). Operating only; setting them up is in Settings (the
// light setup page).

import { ChevronRight } from "lucide-react";
import { AppLink } from "@/components/nav/AppLink";
import { lightSetupUrl } from "@/components/nav/appNav";
import { HazerTile } from "@/pages/Lights/Hazer";
import { hazerPresent, useHaze } from "@/pages/Lights/haze";
import { EffectsSection } from "./Effects";
import { LightsSection } from "./Fixtures";
import { rigLightIds } from "./lightStates";
import { RoomLightsRow } from "./RoomLightsRow";
import type { Section } from "./sections";
import type { RoomApi } from "./api";
import type { RoomDescribe, RoomStatus } from "./types";
import type { FixturesState } from "./useFixtures";
import type { NewLogEntry } from "./useRoomConnection";

export function LightsControls({
  api,
  connected,
  addLog,
  reportError,
  fixtures,
  status,
  describe,
  groups,
  lampIds,
  flat,
}: {
  api: RoomApi;
  connected: boolean;
  addLog: (e: NewLogEntry) => void;
  reportError: (e: unknown) => void;
  fixtures: FixturesState;
  status: RoomStatus | null;
  describe: RoomDescribe | null;
  /** The rooms with lights or appliances (sections.ts). */
  groups: Section[];
  /** The lamps the room has (null while loading). */
  lampIds: string[] | null;
  /** No rooms (an older room_service): one flat list. */
  flat: boolean;
}) {
  // the dimmer acts on the Hue lamps and the DMX lights alike (brightness.lamps)
  const anyLights = lampIds === null || lampIds.length > 0 || (rigLightIds(status) ?? []).length > 0;
  const haze = useHaze(api.baseUrl, 3000);
  const hazer = hazerPresent(haze.view) && haze.view ? haze.view : null;
  const sock = hazer?.power?.target ?? null;
  // its DMX fixture isn't also a light tile while the Hazer tile works it
  const hazerLights = new Set((hazer?.hazers ?? []).map((id) => `light.${id}`));
  const lightsOf = (ids: string[]) => (hazerLights.size ? ids.filter((id) => !hazerLights.has(id)) : ids);
  const hazerRoom = hazer ? (groups.find((g) => !!sock && g.effects.some((e) => e.power === sock)) ?? groups[0])?.key : undefined;
  const hazerExtra = hazer
    ? [
        {
          id: "hazer",
          render: (open: boolean, onToggle: () => void) => (
            <HazerTile api={haze.api} view={hazer} describe={describe} connected={connected} open={open} onToggle={onToggle} onView={haze.setView} />
          ),
        },
      ]
    : undefined;
  return (
    <>
      {anyLights && (
        <RoomLightsRow
          api={api}
          status={status}
          view={fixtures.view}
          onChanged={fixtures.refresh}
          addLog={addLog}
          reportError={reportError}
        />
      )}
      {!flat && groups.length === 0 && (
        <p className="px-1 text-base text-muted-foreground" data-testid="no-lights">
          No lights yet ·{" "}
          <AppLink href={lightSetupUrl()} className="font-medium text-teal-800 underline-offset-4 hover:underline">
            Set up lights <ChevronRight className="inline h-4 w-4 align-[-2px]" aria-hidden />
          </AppLink>
        </p>
      )}
      {!flat ? (
        groups.map((sec) => (
          <div key={sec.key} className="space-y-3">
            {sec.lights && lightsOf(sec.lights).length > 0 && (
              <LightsSection
                api={api}
                connected={connected}
                addLog={addLog}
                reportError={reportError}
                fixtures={fixtures}
                only={lightsOf(sec.lights)}
                title={sec.title}
                showTitle={groups.filter((g) => !!g.lights).length > 1 ? true : undefined}
                sub
              />
            )}
            {status && (sec.effects.length > 0 || hazerRoom === sec.key) && (
              <EffectsSection
                effects={sec.effects}
                status={status}
                describe={describe}
                api={api}
                connected={connected}
                addLog={addLog}
                reportError={reportError}
                extras={hazerRoom === sec.key ? hazerExtra : undefined}
              />
            )}
          </div>
        ))
      ) : (
        <LightsSection
          api={api}
          connected={connected}
          addLog={addLog}
          reportError={reportError}
          fixtures={fixtures}
          title="Lights"
          sub
        />
      )}
    </>
  );
}
