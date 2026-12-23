// The screens' art brightness, by hand, on the Lights page and the Room page's Lights fold (owner, 4 Dec: "screens are
// a bit dark in event mode ... a slider and a toggle (relative uplift vs. absolute level) ... so I can move it to the
// right level live"). It is the room's sensor_mask.main target, drawn from its own schema (room_service
// adapters/room.py SensorMaskAdapter): follows the room's light, stays as it was, a set level (0-100 %), or brighter
// than it was by a % (the uplift). A change goes to the room when the slider rests; a mode that sets the art's
// brightness with "remember" (Event) takes the value it was left at when it next starts. Not shown where the room
// has no such setting (an older room_service).

import type { RoomApi } from "./api";
import { ValueControl, inWords, type Schema } from "./SchemaControls";
import { CARD_CLASS } from "./theme";
import type { RoomDescribe, RoomStatus } from "./types";
import type { NewLogEntry } from "./useRoomConnection";
import { useTargetValue } from "./useTargetValue";

const TARGET = "sensor_mask.main";

export function ArtBrightnessRow({
  api,
  status,
  describe,
  connected,
  addLog,
  reportError,
}: {
  api: RoomApi;
  status: RoomStatus | null;
  describe: RoomDescribe | null;
  connected: boolean;
  addLog: (e: NewLogEntry) => void;
  reportError: (e: unknown) => void;
}) {
  const schema = describe?.targets?.[TARGET]?.schema as Schema | undefined;
  const now: unknown = status?.subsystems?.sensor_mask?.members?.main?.believed;
  const { value, change } = useTargetValue(api, TARGET, now, {
    onSent: (v) => addLog({ type: "effect", level: "info", summary: `Screens: ${inWords(schema, v)}` }),
    onRefused: reportError,
  });
  if (!schema?.oneOf?.length || now === undefined || now === null) return null;
  return (
    <div className={CARD_CLASS} data-testid="art-brightness-row">
      <div className="space-y-2 px-3 py-3 sm:px-4">
        <span className="text-base font-medium">Screens</span>
        <ValueControl schema={schema} value={value} onChange={change} disabled={!connected} />
      </div>
    </div>
  );
}
