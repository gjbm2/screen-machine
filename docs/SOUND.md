# Sound: where it plays and how late it is heard

One vocabulary of sound outputs, one store of their delays, one calibration, for every part of the app (owner, 27 Nov:
"control of output device (for sound) isn't standard across karaoke mode vs other modes ... generalise this and ensure
it's properly engineered and exposed in a consistent standard way ... latency calibration itself should also be
generalised across the app and sensibly exposed").

## Outputs (`smsound/outputs.py`)

| id | what plays it | who can use it |
|---|---|---|
| `screen:<screen id>` | that screen's own display page (Web Audio in its browser: the TV, HDMI, Bluetooth or the computer's speakers) | karaoke, the fire (its own screen's) |
| `pc22` | the Windows host's speakers (show_sender's Windows synth, or piano_render's WASAPI player); only with `host.windows_python` | the piano and Music |
| `sonos:<zone>` | a zone of `deployments/<id>/room/sonos.json` (with an `ip`), through room_service; only with the `sonos` capability | karaoke, the piano, Music and the fire |
| `device:<id>` | a phone or tablet playing it itself (show_service piano_live; dynamic) | the piano and Music |
| `none` | nothing | everyone |

Every list of outputs is built from `smsound.outputs` as rows of one shape: `{id, kind, kind_label, label, room, hint,
calibrate, latency}`. A consumer says which kinds it can play to (`routes/sound/api.py` `CONSUMERS`). The ones it can't
are still listed, marked `available: false` with `why`. The pickers:

- **Karaoke's Sound** (`/karaoke` › Settings) uses `components/sound/SoundOutputSelect.tsx` over `GET
  /api/karaoke/outputs`, which is `GET /api/sound/outputs?for=karaoke`. The choice is `settings.output`. Unset, it means
  the karaoke screen's own page; the old word `"screen"` means the same.
- **The piano's and Music's Play on** (`src/pages/Room/PlayOn.tsx`) uses show_service's `GET /api/v1/test` and `GET
  /api/v1/player` `choices.outputs`. Those answers are now standard rows with their latency (`smsound.outputs.standard`).
  Which outputs the piano offers is still show_service's (`sources.py`: Sonos only with a rendered sound).
- **The fire's sound** (21-22 Dec) is made by the scene and placed by the app, as karaoke's is made by its player
  and placed by its Sound setting (owner, 22 Dec: "the sound is originally generated as a function of what is playing,
  notwithstanding where it gets emitted ... it must be TIED to the scene control").
  - **Made by the scene** (`room_service/scene_sound.py`): screen control is what puts a scene on a screen, and it
    alone makes a scene's sound. While it has a session live on a screen showing a scene that makes a sound (today
    every fireplace: the scenes the `log_fire` plug-in draws), that session has a sound, `/audio/scene/<session id>.wav`, mixed live to that session's fire
    (`smsound/fire.py`). When the screen goes back to art or the session moves to another scene, the sound ends and
    its address answers 404. Nothing else can start one.
  - **Placed by the app** (`room_service/adapters/ambience.py`): the room row `ambience.fire` says only where a
    fire's sound is heard: `"screen"` (the default: the screen showing the fire, on its own display page), `{"output":
    "<output id>", "volume"?: 0-100}` (a Sonos, or one named screen when it is the one showing a fire), or `"off"`.
    A mode sets it (Fireside: `sonos:drawing-room` at 22), or `PUT /api/v1/room/targets`; the Room page's mode editor
    offers the outputs by name, and `GET /api/sound/outputs?for=fire` marks what it can't play on. With no fire on a
    screen the row plays nothing.
  - On a Sonos it goes through the Sonos adapter (music already playing is left alone; when the fire goes, the volume
    and what was there are put back). On a screen, room_service tells that screen's display pages (`sound.ambience`
    on the control socket, and in the welcome) and the page plays it (`src/pages/DisplayPage/AmbienceSound.tsx`; a
    browser needs one click on the page first).
- **The false painting's motor** (27 Dec) is always heard on the screen the painting moves on: its own display page plays
  it, in time with its picture. The renderer says when the painting begins to move, which way and for how long
  (`session.panel`; any transition that covers the scene and names a `sound`), room_service passes it to the page that is that screen (never one that only watches it, as the Room page's previews do)
  (`sound.panel`) unless the room row `ambience.motor` is `"off"` (or sets `{"volume": 0-100}`), or the Sonos in
  that room, karaoke or the piano is playing, and `src/pages/DisplayPage/PanelSound.tsx` starts `GET
  /audio/panel/<sound>-<way>-<ms>.wav` (`smsound/panel.py`: two BBC recordings, cut to the move's length, their pitch and
  loudness following the panel's speed, `smsound/travel.py`) on the move's own frame. A page nobody has clicked is silent, except where the browser is started allowed to play. On the TVs' mini-PC
  `kiosk-sound.service` (`media-server/remote-scripts/wayland/hdr/kiosk-sound`) keeps each page's sound on its own TV: the
  kernel's HDMI device numbers change places when the mini-PC starts, so it asks the sound chip, and while unsure is silent.
- **Settings › Sound & timing** lists them all.

## Latency (`smsound/latency.py`)

**One rule:** milliseconds, and + means the room hears (or sees) it that much after the moment it was scheduled. The
consumer starts that much earlier, or shows that much later.

**One store:** the deployment's `calibration/latency.json` (schema v2: `screens`, `outputs`, `sources`). Sound outputs
sit beside the lights and screens:

```json
"outputs": {
  "screen:vj":    {"sound": {"delay_ms": 134, "trim_ms": 10, "method": "chirp", "measured_at": "...", "spread_ms": 3}},
  "sonos:living": {"sound": {"delay_ms": 480, "method": "chirp", ...}},
  "hue":          {"intensity": {...}}
}
```

**The effective delay** is `delay_ms + trim_ms`. If nothing is measured, the kind's default applies (Sonos: 500 ms,
measured by hand on 21 Oct, or the zone's older `start_ms`). Failing that it is `null`, and the player uses its own
figure: a browser's reported output latency. The page tells the app that figure (`PUT /sound/outputs/<id>/browser`)
so the lights and the lyric feeds use it too; it is kept in this machine's runtime state
(`~/.local/state/screen-machine/sound/browser_latency.<deployment>.json`), never in `latency.json`, because it
moves with every page load and audio device.

**What each output's delay means:**
- **A screen:** from the display page's schedule (the server's clock) until the room hears it.
- **Sonos:** from room_service's play request until the room hears the file's start. This is piano_render's
  `start_ms`, which now comes from here (`piano_render/sonos.py start_ms_for`). While it plays, the Sonos's own
  position (RelTime) still corrects the clock.
- **`pc22`:** measured live by the piano while it plays (`piano_render/calibrate.py`, its own state file).
- **A device:** measured by its own browser (`src/pages/Room/deviceLag.ts`).

**Who applies it:**
- **Karaoke:** `/api/karaoke/now` `settings.audio_delay_ms` is the output's effective delay. It is 0 on a Sonos, whose
  clock sonos_out.py anchors to what the room hears, and 0 with no sound. The display page's lyrics, stream_service's
  lyric feed and show_service's karaoke feed all read it, so they agree whichever output plays.
- **The piano on Sonos:** `start_ms_for`.

## Calibration (`smsound/chirps.py`, `routes/sound/calibrate.py`)

`POST /api/sound/calibrate {output}` measures a screen or a Sonos:

- **Ten coded chirps** (rising and falling sweeps over different bands) at uneven times, after a quiet noise bed that
  wakes the speaker. Each chirp is found on its own in the room mic's signal (show_service `WS /v1/levels?wave=2048`).
  The first three are dropped while the speaker settles. The median of the rest must agree within ±25 ms, or nothing
  changes.
- **A screen** plays them from its display page (`DisplayPage/SoundCalibration.tsx`, polling `GET /api/sound/calibrate`)
  at their server times.
- **A Sonos** plays them as a file through `piano_render.sonos.SonosOutput`, exactly as a piece or a song. The zone's
  delay becomes its current one plus however far the chirps were off.
- **While it runs:** show_service turns the room mic on (`show_service/sound_cal_feed.py`, a mic want), and karaoke
  pauses its song (a `before` hook).
- **The result** goes into latency.json; the trim is kept.

**Where it's exposed:**
- `GET /api/sound/outputs[?for=]`, `GET /api/sound/latency` (every latency the deployment knows: sound outputs,
  screens' picture-to-light, lights, sound sources), `PUT /api/sound/outputs/<id>/latency {trim_ms | delay_ms |
  forget}`, and `POST`/`GET /api/sound/calibrate`. Writes need an admin where sign-in is on (`config/auth/gates.yaml`).
- **Settings › Sound & timing:** each output with its delay, Calibrate and trim, plus the other timing read-only, each
  with what it measures and the tool that measures it.
- **Karaoke › Settings:** the same control for the karaoke's output. `POST /api/karaoke/calibrate` measures the
  karaoke's output.

**Measured here with this device's camera** (`src/components/sound/CameraCalibration.tsx`; docs/calibration/README.md):
each light's response and each screen's picture delay. **The sound coming in** (the beat clock's own lateness): the
chirps from this device's speaker (`output: "in"`). **Still measured elsewhere**: Hue (`tools/room/latency_cal/hue_cal.py`)
and the light-sensor screen run (`tools/room/latency_cal/calibrate.py`).
- The piano's live sink delay: `piano_render/calibrate.py`.
- Room audio levels: `tools/room/audio_cal`.
