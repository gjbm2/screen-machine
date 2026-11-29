# Smart plugs

Wi-Fi plugs the room switches on and off: Christmas lights, a lamp, anything at the wall. Each plug is one room target,
`plug.<id>`, `on` or `off`. A mode sets it like any other target, and it has a card on the Room page. Built 29 Nov for
the Koogeek plugs (owner: "modes which switch plugs off and on").

## 1. What there is

| Piece | Where | What it does |
|---|---|---|
| The plugs | `deployments/<id>/room/plugs.json` | Each plug's id, name, driver and address. Light setup writes it; you can also edit it by hand (room_service reads it when a plug is added or removed, and on start). |
| Their secrets | `~/.config/screen-machine/plugs/<id>.json` (0600) | A Tuya local key, or a HomeKit pairing. Never in git. Stays on the machine that made it. |
| The adapter | `room_service/adapters/plugs.py` | The `plug` subsystem: one member per plug, read every 10 s, switched and read back. |
| The drivers | `room_service/adapters/plug_drivers.py` | One per protocol: `virtual`, `tuya`, `homekit` (§3). |
| The API | `room_service/plugs_api.py` | List, add, remove, Find plugs (§7). |
| The scanner | `tools/plugs/scan.py` | Finds HomeKit and Tuya plugs on the LAN. It runs as **Windows** Python, because WSL (NAT) never sees their mDNS or broadcasts. |
| Light setup | `src/pages/Lights/PlugControls.tsx` | Settings › Light setup › **Smart plugs**: Find plugs, Add a plug, try it, remove it. |
| The 3D room | `show_service/space.py` (`ROOM_DEVICE_KINDS["plug"]`), `RoomTab.tsx`, `Room3D/scene.ts` | A **Smart plug** you can place in the room and connect to `plug.<id>`. It's drawn as a small socket box; what's plugged into it isn't drawn. |
| The capability | `plugs` in `deployment.yaml` | Off: plugs are placeholders and Light setup has no Smart plugs section. finsbury: on. laptop: off. |
| Tests | `room_service/tests/test_plugs.py` | The adapter on the virtual driver, a plug down, the file and the secret kept apart, add and remove live. |

## 2. plugs.json

```json
{
  "_note": "...",
  "plugs": {
    "xmas-tree": {"label": "Christmas tree", "driver": "tuya", "host": "192.168.1.60", "device_id": "bf12...", "version": "3.3"},
    "garland":   {"label": "Garland", "driver": "virtual"}
  }
}
```

- **id:** `a-z`, `0-9` and `-`, up to 32 characters. Light setup makes it from the name. It's the target's name, so
  changing it means changing every mode that uses it.
- **driver:** `virtual`, `tuya` or `homekit`. The other keys are that driver's non-secret fields (§3). Tuya also takes
  `"switch": 2` for the second socket of a multi-socket plug.
- **Adding a plug in Light setup** also gives it a card in its room in `rooms.json`
  (`{"power": "plug.<id>", "settings": []}`), so it appears on the Room page. Removing it takes the card away, and is
  refused while a mode still sets it.
- **No plugs.json:** the site has no plugs. The old `plug.dmx_power` placeholder (MaestroDMX's power, never real)
  stays only for the tests' example config.

## 3. Drivers

| Driver | For | Fields | On this machine |
|---|---|---|---|
| `virtual` | No device: the room keeps the state (`plugs_virtual.json` in its state dir). Build and try modes before a plug is wired, then remove it and add the real one with the **same name**: the id, and so the modes, stay the same. | none | works |
| `tuya` | Tuya Wi-Fi plugs: Koogeek's "Koogeek Life" models (e.g. KLUP1), Smart Life and many others. Local TCP 6668, no cloud. | `host`, `device_id`, `local_key` (secret), `version` (optional, default 3.3) | works (`tinytuya` installed) |
| `homekit` | HomeKit Wi-Fi plugs: Koogeek P1/P2. Local HAP once paired with the room. | `host`, `port`, `device_id`, `setup_code` (secret) | not built yet (§4; `aiohomekit` installed) |

Koogeek sold both kinds. Its label or box says which: "Works with Apple HomeKit" (with an 8-digit code), or the
Koogeek Life / Smart Life app.

### 3.1 A Tuya plug's local key

The plug only takes commands encrypted with its own **local key**, which the Tuya cloud issues when the plug is paired
in an app. Getting it, once per plug:

1. Pair the plug in the **Smart Life** app (not Koogeek Life: its accounts can't be linked to the developer site).
   This also puts it on the Wi-Fi.
2. At iot.tuya.com, make a free Cloud project (data centre: Central Europe), and link the Smart Life account to it
   (Devices › Link App Account: scan the QR code with the app).
3. Run `.venv/bin/python -m tinytuya wizard` with that project's Access ID and Secret. It lists every device with
   its id and local key.
4. In Light setup, use **Find plugs** (it shows the address, device id and protocol version), then **Add this one**
   and paste the key.

Re-pairing a plug in the app gives it a new key: put the new one in by removing the plug and adding it again.

## 4. HomeKit plugs (still to build)

A HomeKit plug is worked by pairing the room with it as a HomeKit controller, using the 8-digit setup code. After
that it's local HAP with no iPhone involved. The driver, `homekit`, is listed but refuses until it's built. Building
it needs a plug in hand to try it on (`aiohomekit` is installed, §6).

Getting a HomeKit plug ready:
- It joins the Wi-Fi through the Home app (or Koogeek's app) on an iPhone or iPad.
- It can then have only one controller: remove it from the Home app, and it stays on the Wi-Fi.
- Find plugs then shows it as "not paired", with its address, port and HomeKit id.

## 5. Modes and the Room page

- **In a mode:** `"plug.xmas-tree": "on"` switches one plug; `"plug": "off"` switches every plug. Use the Room
  page's mode editor, or `room/modes.json` by hand (it hot-reloads).
- **On the Room page:** each plug's card switches it now, until the next mode change.
- **Reads:** a plug that doesn't answer shows as unknown and the others carry on. A failed switch is retried by the
  room like any other target. A plug this machine can't drive (its driver isn't installed) is refused, not retried.

## 6. Deployment and migration notes

**On PC22 (finsbury), 29 Nov:**
- **Capability:** `plugs: true`, with `room/plugs.json` (empty).
- **Code:** room_service (its own process since 29 Nov: `scripts/ctl restart room`), show_service (the 3D room's Smart plug kind) and the frontend.
- **Driver libraries:** installed in the repo's venv on 29 Nov (`tinytuya` 1.21, `aiohomekit` 3.2.20; both in
  `requirements.txt`). aiohomekit stays below 4: 4.x needs `cryptography>=48`, and runpod needs `<45`.
  On a new machine: `.venv/bin/pip install -r requirements.txt` (or just those two), then `scripts/ctl restart room`.
- **Windows Python** (3.12) needs nothing extra for the scanner: the standard library, plus `cryptography`, which it
  already has.

**On another machine (the laptop):**
1. In `deployments/<id>/deployment.yaml`, set `plugs: true`.
2. Create `deployments/<id>/room/plugs.json` as `{"plugs": {}}`.
3. Run `python -m smconfig check`.
4. Install the driver library (above), then `scripts/ctl restart room`.
5. Add the plugs in that machine's Light setup.

A plug's secret is made on the machine that added it. To move a Tuya plug to another machine, copy
`~/.config/screen-machine/plugs/<id>.json` across (0600) with its `plugs.json` entry, or add it again there with the
key. A HomeKit pairing belongs to the room that made it: on another machine, pair again (remove it there first).

**Upgrading code that predates plugs:** nothing to migrate.
- A deployment without `plugs.json` behaves as before.
- The `plug.dmx_power` label in finsbury's `modes.json` was removed. No mode used it, and it named MaestroDMX's
  power, which is gone.

## 7. API (room_service, `:8700`)

| Route | What |
|---|---|
| `GET /api/v1/plugs` | Every plug: room, driver, address, last problem, what the room believes. Also the drivers (fields, whether this machine can drive each) and the rooms. |
| `POST /api/v1/plugs` | `{"label", "room", "driver", "fields": {...}}`. 201 `{"id", "target"}`; 409 `plugs_off`; 400 for a missing field. |
| `DELETE /api/v1/plugs/{id}` | Remove the plug: its entry, secret and card. 409 `in_modes`. |
| `POST /api/v1/plugs/scan` | Find plugs (about 12 s): `{"from", "homekit": [...], "tuya": [...], "problems": [...]}`. Each find carries `added_as` once it's added. |
| `PUT /api/v1/room/targets` | `{"plug.<id>": "on"}`: switch it now (what the card and Light setup's switch do). |

By hand on Windows: `py -3.12 tools\plugs\scan.py [--seconds 6] [--from 192.168.1.205]`. It sends mDNS out of the
LAN adapter (by default the default route's). Without that, Windows used Tailscale's adapter and got no answers.
