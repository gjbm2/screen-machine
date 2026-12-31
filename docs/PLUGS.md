# Smart plugs

Wi-Fi plugs the room switches on and off: Christmas lights, a lamp, anything at the wall. Each plug is one room target,
`plug.<id>`, `on` or `off`. A mode sets it like any other target, and it has a card on the Room page. Built 29 Nov for
the Koogeek plugs (owner: "modes which switch plugs off and on"); Tapo plugs and Get keys from Smart Life added 2 Dec.

## 1. What there is

| Piece | Where | What it does |
|---|---|---|
| The plugs | `deployments/<id>/room/plugs.json` | Each plug's id, name, driver and address. Light setup writes it; you can also edit it by hand (room_service reads it when a plug is added or removed, and on start). |
| Their secrets | `~/.config/screen-machine/plugs/<id>.json` (0600) | A Tuya local key, or a HomeKit pairing. Never in git. Stays on the machine that made it. Shared ones start with `_`: `_tapo.json` (the Tapo account, once for every Tapo plug), `_tuya_keys.json` (Smart Life's keys by device id). |
| The adapter | `room_service/adapters/plugs.py` | The `plug` subsystem: one member per plug, read every 10 s, switched and read back. |
| The drivers | `room_service/adapters/plug_drivers.py` | One per protocol: `virtual`, `tuya`, `tapo`, `homekit` (§3). Only the house's own room_service (the one on the machine's own state dir) gets a real one; a test, a probe or a trial copy always gets the virtual one (`make()`, 23 Dec). |
| Smart Life keys | `room_service/adapters/smartlife.py` | Get keys from Smart Life: every Tuya plug's local key by the app's QR login (§3.1). |
| The API | `room_service/plugs_api.py` | List, add, remove, Find plugs (§7). |
| The scanner | `tools/plugs/scan.py` | Finds HomeKit, Tuya and Tapo/Kasa plugs on the LAN. It runs as **Windows** Python, because WSL (NAT) never sees their mDNS or broadcasts. |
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
| `tapo` | TP-Link Tapo plugs (P100, P110, ...) and Kasa. Local (KLAP on TCP 80), no cloud once connected. | `host`, `device_id` (optional), and the Tapo account's `username` and `password` (asked once, kept in `_tapo.json`) | works (`python-kasa` 0.13 installed) |
| `homekit` | HomeKit Wi-Fi plugs: Koogeek P1/P2. Local HAP once paired with the room. | `host`, `port`, `device_id`, `setup_code` (secret) | not built yet (§4; `aiohomekit` installed) |

Koogeek sold both kinds. Its label or box says which: "Works with Apple HomeKit" (with an 8-digit code), or the
Koogeek Life / Smart Life app.

### 3.1 A Tuya plug's local key

The plug only takes commands encrypted with its own **local key**, which the Tuya cloud issues when the plug is paired
in an app.

**The easy way: Get keys from Smart Life** (Light setup › Smart plugs). The plug must be in the **Smart Life** app (a
plug in Koogeek Life: remove it there, pair it in Smart Life). Type the app's User Code (Me › Settings › Account and
Security › User Code), scan the QR code shown with the app, and approve. The room reads the account's devices once
(the Tuya sharing SDK's QR login, as Home Assistant's Tuya integration does it) and keeps every key in
`_tuya_keys.json`. The login isn't kept. Find plugs then names each Tuya plug, and Add needs no key. A re-paired plug
has a new key: fetch again, and the plug picks it up (Smart Life's latest key wins over one pasted by hand).

**By hand (the old way)**, once per plug:

1. Pair the plug in the **Smart Life** app (not Koogeek Life: its accounts can't be linked to the developer site).
   This also puts it on the Wi-Fi.
2. At iot.tuya.com, make a free Cloud project (data centre: Central Europe), and link the Smart Life account to it
   (Devices › Link App Account: scan the QR code with the app).
3. Run `.venv/bin/python -m tinytuya wizard` with that project's Access ID and Secret. It lists every device with
   its id and local key.
4. In Light setup, use **Find plugs** (it shows the address, device id and protocol version), then **Add this one**
   and paste the key.

Re-pairing a plug in the app gives it a new key: put the new one in by removing the plug and adding it again.

### 3.2 Tapo plugs

- In the **Tapo app**: Me › Third-Party Services › **Third-Party Compatibility** must be on. Without it, newer firmware
  speaks only TP-Link's newer protocol (TPAP), which python-kasa can't use. The room then says so on the plug.
- **A plug can go back to TPAP by itself (5 Dec).** Both GigBAR plugs, working the evening before, announced TPAP
  from about 19:08 to 20:10 and every mode switch in that hour failed on them; then they spoke KLAP again. What moves
  them isn't known (a restart from the room doesn't: checked). So the driver no longer depends on the setting: when a
  plug announces TPAP it is worked through the `tapo` library (PyPI, 0.13: speaks TPAP and KLAP) with the same
  account, and goes back to python-kasa when the plug does. **`tapo` isn't installed yet** (`.venv/bin/pip install
  "tapo>=0.13"`; no restart needed after): until it is, a TPAP plug still shows the Third-Party message. Not yet run
  against a plug in TPAP. A plug keeps one local session at a time, so a second program reading the same plug costs
  each side a second per read. `logs/room_service.log` has a `room_service.plugs` line each time a plug stops or
  starts answering.
- The first Tapo plug added asks for the Tapo account's email and password. They are kept in `_tapo.json` and used for
  every Tapo plug after that. A wrong password shows as "the plug refused the Tapo account".
- Once the account is kept, Find plugs reads each Tapo plug's name in the app and whether it is on.
- Found 2 Dec: three P100(UK) plugs (192.168.2.57, 192.168.2.81, 192.168.1.122). .81 already had Third-Party
  Compatibility on; .57 and .122 didn't.
- Give each plug a fixed address in the router (DHCP reservation): a plug is found by its address.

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

## 5.1 The hazer's socket (owner, 2 Dec)

The hazer has two controls, and they are kept apart:
- **Its mains (a plug, `plug.hazer`): the mode.** For example, Normal sets it off and Event sets it on. The director
  never switches it. Mains is a safety and an attendance matter (Antari: never leave it running unattended), not an
  artistic one.
- **Its output (DMX): the atmosphere.** As before, the feel says how thick the air should be, or a person picks a
  level (docs/GIGBAR_RIG.md §1.3).
- show.yaml `lights.atmosphere.power: plug.hazer` joins them. While the room believes the socket is off, the
  atmosphere counts and sends nothing, and `GET /show/api/v1/haze` says why. When it comes on, the warm-up (about
  4.5 min) starts by itself, with no more `{"warm": false}` by hand. With the socket on and the feel's haze off, the
  hazer stays warm on Haze 0, ready to haze at once.

## 5.2 The Christmas lights as a lighting layer (owner, 3 Dec)

"prob. worth adding calibration cycles for tapo smart plug attached to xmas lights. that allows you to turn it off at
chorus or at verse or whatever as a proper lighting layer and still hit the beat. the light sensor will see it when
the room is otherwise unused -- you can run the calibration cycle at ~3am"

- **An appliance of the art director:** show.yaml (finsbury's layer) `lights.appliances.xmas-lights` works
  `plug.smart-plug-a-xmas-lights` (intensity: power), in its own light group `xmas` with the switched scenes
  (config/live/light_scenes.yaml `switched-on` for a chorus, `switched-off` for a verse, `switched-waiting` between
  songs). A mode lets the director use it with the room row `director.xmas-lights: true`, as the glitterball and the
  pinspots (room_service reads show.yaml's appliances at start, so the row exists after a `scripts/ctl restart room`).
- **A mains relay, timed** (its `relay` block; show_service/appliances.py `RelayTimer`): it switches only at a
  section-level change (a section, its return, a drop, a new song; the first pick, the mode's or the moment's change),
  never for a phrase or an effect. It lands on that change's line (the look change's time; too late for it, the next
  bar line), sent early by the plug's measured latency for that edge: on by `on_ms`, off by `off_ms`. With no
  measurement yet it is sent on the line, and the director's view says "no calibration yet". At least `min_hold_s`
  (12) between switches and at most `max_per_hour` (30). The director's snapshot shows each relay under
  `lights.appliances.relays` (what it sent, why, the lead, its next switch).
- **The calibration:** `tools/room/latency_cal/plug_cal.py`, nightly from cron at 02:45 (`scripts/plug-cal-nightly`,
  log `~/.local/state/screen-machine/logs/plug_cal.log`). It runs only while the room is unused (default mode and idle
  an hour, nothing live, recording or singing, no mode setting the plug), switches the plug 16 times while the light
  sensor watches, puts it back, and writes `latency.json` `outputs.plug:smart-plug-a-xmas-lights.power` (on_ms,
  off_ms, jitter, pooled over the last week's runs). See tools/room/latency_cal/README.md, "Smart plugs".

## 6. Deployment and migration notes

**On PC22 (finsbury), 29 Nov:**
- **Capability:** `plugs: true`, with `room/plugs.json` (empty).
- **Code:** room_service (its own process since 29 Nov: `scripts/ctl restart room`), show_service (the 3D room's Smart plug kind) and the frontend.
- **Driver libraries:** installed in the repo's venv on 29 Nov (`tinytuya` 1.21, `aiohomekit` 3.2.20), and on 2 Dec
  `python-kasa` 0.13.0 and `tuya-device-sharing-sdk` 0.2.15 (all in `requirements.txt`). aiohomekit stays below 4: 4.x needs `cryptography>=48`, and runpod needs `<45`.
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
| `POST /api/v1/plugs/scan` | Find plugs (about 15 s): `{"from", "homekit": [...], "tuya": [...], "tapo": [...], "problems": [...]}`. Each find carries `added_as` once it's added, and its app name where the room can read it. |
| `POST /api/v1/plugs/smartlife` | `{"user_code"}`: start Get keys from Smart Life. `{"token", "qr"}` (the QR's text). |
| `POST /api/v1/plugs/smartlife/{token}` | `{"user_code"}`: `{"done": false}` until the app approves, then `{"done": true, "devices": [...]}`, with the keys kept. |
| `PUT /api/v1/room/targets` | `{"plug.<id>": "on"}`: switch it now (what the card and Light setup's switch do). |

By hand on Windows: `py -3.12 tools\plugs\scan.py [--seconds 6] [--from 192.168.1.205]`. It sends mDNS out of the
LAN adapter (by default the default route's). Without that, Windows used Tailscale's adapter and got no answers.
