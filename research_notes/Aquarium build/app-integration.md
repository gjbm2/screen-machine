# Aquarium in the app: the scene, the service, the mode

What must change in this repo so the aquarium is a first-class scene and mode. Read with `world-feed.md` (what Unreal
does with the animals and the camera). No repo file has been changed by this work.

Marks: VERIFIED = read in source (file:line) or measured on this laptop on 23 Dec; REPORTED = docs/web; GUESS.

## 1. Answer

```
Windows                              WSL2
UnrealEditor-Cmd / packaged exe      aquarium service (new, scripts/ctl aquarium)       stream_service (existing)
  SMAquarium plug-in   --TCP out-->    :8708 link (0.0.0.0, NAT)                          source "aquarium"
    state in  <------------------        world simulation, 60 Hz                            _lib/aquarium_feed.py
    video out ------------------>        video hub (relays encoded frames)  <--TCP, 8707--    NVDEC -> CuPy ring
                                         supervisor (starts/stops Unreal)                     render(): copy newest due
                                       :8707 /healthz, /api, viewer sockets (loopback)
```

Corrections to the intended design:

1. **Unreal's video goes to the aquarium service, and the service relays it to the scene.** The plug-in's connection
   is what asks for the engine: connected = a screen shows the aquarium. The service then needs no polling of
   sessions, the scene knows nothing about Windows, a screen joining or leaving does not disturb Unreal, and the last
   key frame can be replayed. The cost is one loopback copy of about 6-25 MB/s.
2. **The scene's `setup` must not wait for Unreal.** It has about 2 s (section 2.4). It starts on a poster and
   crossfades to live when frames arrive.
3. **`SimpleDecoder` and `ThreadedDecoder` cannot be used**: they take a file with a container. Use `CreateDecoder`
   fed with raw `PacketData`. That exact path has not been run yet: smoke test it first (section 2.2).
4. **No shared clock is needed.** The two clocks agree to 0.4 ppm here (measured). Play frames out by count from a
   small ring, with one drop or repeat if the depth drifts.
5. **WSL listens, Unreal connects out.** No firewall rule or port proxy.

## 2. The Source plug-in

### 2.1 The contract it must meet (all VERIFIED)

- `Source.setup(ctx, params)` on a worker thread, `render(t_local, dt, out)` into a CuPy uint8 (H, W, 4) sRGB frame
  with alpha 255, `update`, `close` (`stream_service/plugins/base.py:273-288`).
- **`render` must never raise.** `SourceLayer.render` answers an exception with solid black for good, plus a recovery
  cue (`stream_service/layers.py`). A held session re-cues the same scene at most 3 times a minute
  (`sessions.py` ~3294-3320).
- A scene whose CPU or GPU cost passes 0.7 of the frame period has its rate cut (`layers.py` `_adapt_rate`). A copy
  kernel is far below that.
- `renderer.prepare` (`renderer.py:376`) runs `setup`, then one throwaway `render(0, 0, scratch)`. The first render
  therefore must not count as "shown".
- No per-frame allocation, host copy or `synchronize` in `render` (CONVENTIONS.md).
- `live_state` (a dict, replaced whole) appears as `scene_state` in `/api/sessions` (`renderer.py:1474-1482`,
  `sessions.py:3362`).
- `ctx` gives `width, height, fps, cp, device, kernels, screen, new_frame()`. Without `ctx.screen` (fxtest,
  thumbnails) the scene must stay on its poster and **not** connect, as live_art does. Otherwise a thumbnail run
  would start Unreal.
- Sources are rescanned every 20 s; `_lib` modules need `scripts/ctl restart stream`.

### 2.2 Decoder

PyNvVideoCodec **2.2.3** is in `~/.venvs/sm-stream`. Present, by import with no GPU visible: `CreateDecoder`
(returns `PyNvDecoder`), `CreateDemuxer`, `SimpleDecoder`, `ThreadedDecoder`, `PacketData`, `DecodedFrame`,
`GetDecoderCaps`, `OutputColorType{NATIVE,RGB,RGBP}`, `DisplayDecodeLatencyType{NATIVE,LOW,ZERO}`,
`VideoPacketFlag{ENDOFSTREAM=1,TIMESTAMP=2,DISCONTINUITY=4,ENDOFPICTURE=8,NOTIFY_EOS=16}`. VERIFIED.

```python
dec = nvc.CreateDecoder(gpuid=gpu, codec=nvc.cudaVideoCodec.HEVC, cudacontext=ctx_ptr, cudastream=stream.ptr,
                        usedevicememory=True, maxwidth=w, maxheight=h,
                        outputColorType=nvc.OutputColorType.NATIVE,          # NV12 planes
                        latency=nvc.DisplayDecodeLatencyType.LOW)
buf = np.frombuffer(au, np.uint8)            # one Annex B access unit; keep it alive across Decode
p = nvc.PacketData()
p.bsl_data, p.bsl, p.pts = buf.ctypes.data, buf.size, frame_no
p.decode_flag = int(nvc.VideoPacketFlag.ENDOFPICTURE.value)
for f in dec.Decode(p):                      # with LOW and no B-frames: the frame just fed
    y, uv = f.cuda()[0].__cuda_array_interface__, f.cuda()[1].__cuda_array_interface__
```

- `PacketData` is default-constructible and its fields take ints (tested; `bsl_data` refuses `bytes`). VERIFIED.
- NVIDIA's `samples/advanced/decode_with_low_latency.py` sets `ENDOFPICTURE` for LOW/ZERO, but on packets from a
  demuxer. **Nothing in the samples or docs feeds hand-made packets.** GUESS that it works: the class is a thin
  wrapper over `cuvidParseVideoData`, which takes exactly this.
- **First GPU test** (needs permission to use the GPU): encode 300 frames with `stream_service/encode/nvenc.py`,
  split them into access units, feed them as above, and check that 300 frames come out, one per packet, in order, and
  match the input. Then check that a mid-stream key frame starts a fresh decoder. Fallback: `CreateDemuxer` with a
  callback, which adds probing and latency.
- Needed from the Unreal encoder: HEVC Main 8-bit, Annex B, no B-frames, no lookahead, VPS/SPS/PPS repeated on every
  IDR, infinite GOP with IDR on request, VUI BT.709 limited, even sizes.
- Dark blue water will band at 8 bits. Carry `pixfmt` in the hello so Main10 (P016 planes from the same decoder) can
  be added with a second kernel and dither. The final encode already debands (`gpu.py` `rgba_to_nv12`).

### 2.3 Reuse `clip_player`'s pattern

`stream_service/plugins/_lib/clip_player.py` already does NVDEC to CuPy with a shared player per screen, beside a live
render loop. Its docstring reports a p99 render-loop gap of about 1.4 ms beside a 4K decode. Take from it:

| Piece | Where | Use |
|---|---|---|
| NV12 to RGBA kernel, bilinear, letterbox | `clip_nv12_rgba`, lines 55-88 | import `clip_player._SRC`; same call |
| BT.709 limited coefficients | `yuv_coeffs("bt709", False)`, line 94 | same |
| slot with holders and release events | `_Slot`, `ClipReader.commit` | copy the pattern |
| decoded planes are valid on the per-thread default stream | `ptds_ev.record(cp.cuda.Stream.ptds); stream.wait_event(ptds_ev)` in `fill` | **needed for correct pixels** |
| only the decode thread synchronizes | `fill` | same |
| low-priority CUDA stream | `gpu.priority_stream(cp, LOW_PRIORITY)` | same |
| stop decode threads at exit | `_stop_all` + atexit | **needed**: a daemon thread killed in the decoder aborts the process |
| 20 s grace with no reader | `GRACE_S` | same: a rebuild of the scene reuses the decoder and the connection |

`gpu.py` has only RGBA to NV12. There is no other NV12 to RGBA kernel for live frames.

New file `stream_service/plugins/_lib/aquarium_feed.py`:

```python
class AquariumFeed:            # one per (gpu, screen, W, H) in this process; acquire()/release() as clip_player
    # thread "aq-net":    connect to 127.0.0.1:<ports.aquarium>, hello, read access units into a bounded queue
    # thread "aq-decode": Decode -> kernel into a free slot -> synchronize -> slot.ready, slot.no = frame number
    slots: 6 x RGBA (H, W, 4)  # 4K: 33 MB each, 200 MB. Use 5 if the laptop's 8 GB is short
    state: "off" | "starting" | "live" | "lost"

class FeedReader:              # render thread; the pattern of ClipReader
    def pick(self, n_src: int) -> slot | None
    def commit(self, stream) -> None
    def close(self) -> None
```

New file `stream_service/plugins/sources/aquarium.py`:

```python
class Aquarium(Source):
    name = "aquarium"
    PARAMS = {**standard_scene_params(palette=None, render_scale=1.0),
              "exhibit": enum(["reef"], "reef", "Exhibit"),        # structural: goes in the hello
              "daylight": num(0.0, 1.0, 0.7, "Daylight"), ...}     # sent to the service when changed, eased there
    def setup(self, ctx, params):
        super().setup(ctx, params)
        # poster buffer + previous-frame buffer (allocated here), kernels compiled, reader events made
        # if ctx.screen: self.feed = acquire(...); wait at most 1.0 s for a first frame (a warm engine: live at once)
    def render(self, t_local, dt, out):
        # picked = reader.pick(...); mix(poster_or_last, picked, fade) -> out; reader.commit(stream). Never raises.
```

`energy`, `pulse` and the other standard parameters must exist, but bind nothing: like the fire, the tank does not
follow the music.

### 2.4 Before, during and after the engine

Why `setup` cannot wait: `Session.start` builds the scene before `engine.start` (`sessions.py:1046`), and
room_service gives a session `session_ready_s` = **7 s** (laptop has the default; finsbury sets 15) and
`switch_to_live_s` = 15 s. An Unreal cold start takes about a minute (`aquarium/tools/unreal_server.py` docstring).

| State | On screen | Leaves when |
|---|---|---|
| off / starting | the poster: this screen's last good frame of this exhibit, with a slow light movement over it; if there is none, a moving water-light gradient in the exhibit's colours | 3 good frames in the ring: 2 s crossfade to live |
| live | the due frame | nothing new for 0.25 s |
| holding | the last frame, still | frames return: 0.5 s crossfade; or after 3 s: lost |
| lost | 3 s crossfade from the held frame to the poster | frames return: 2 s crossfade |

- Save the poster from the decode thread, not `render`: about 10 s after going live and every 10 minutes, as a JPEG
  in `$STREAM_STATE_DIR/aquarium/<exhibit>-<screen>.jpg` (`taste.py:48` STATE_DIR), written atomically.
- Never black, never another scene. The log fire's owner note says a blank or other scene "should never happen".
- Publish `live_state = {"engine": state, "fps": , "latency_ms": , "depth": , "repeats": , "drops": , "why": }`.

### 2.5 Pacing two 60 Hz clocks

Measured over 70 s: WSL `CLOCK_MONOTONIC_RAW` (the renderer's `pace_clock`, `renderer.py:134`) against Windows QPC
differs by **0.4 ppm**, one frame in about 11 hours. `CLOCK_MONOTONIC` differed by 1.1 ppm today, though the code notes
it has run 2 % fast on this host. The job is therefore jitter, not drift.

Policy, by frame count (not by arrival time or timestamps):

- On going live: `cur = newest - 2` (33 ms of buffer).
- Each render tick: `cur += round(dt * src_fps)` with the remainder carried (1 at 60 fps, 2 at a 30 fps session).
- If `cur` is not decoded yet: repeat the last frame, do not advance, count a repeat.
- Watch the smallest depth `newest - cur` over 1 s. Below 1: repeat one frame. Above 3: skip one. At most one
  correction a second.
- After a gap over 0.25 s: re-centre in one step.
- **Every P-frame must be decoded, even one that will not be shown.** Skip pictures after decoding, never packets. If the
  packet queue passes 30, drop to the next IDR and ask for one.

Under load Unreal will miss 60. Two fixes belong on its side: stamp and send every frame it renders with a frame
number on the 60 Hz grid (so a skipped number is a repeat, not a speed-up), and prefer a locked 30 over a wavering 45.
Test with a synthetic feed at 60, 59.9, 45 and 30 fps with 10 ms jitter.

Latency, GUESS: encode 5-8 ms, transport under 1, decode 5-8, buffer 33: about 50 ms, plus the 50 ms interpolation in
`world-feed.md`. Nothing in the tank responds to people, so this is free.

## 3. Network

- `wslinfo --networking-mode` = **nat**, no `.wslconfig`. WSL is 172.24.247.243/20 and changes at restart. VERIFIED.
- Measured, Windows Python client to a WSL listener on 0.0.0.0, no prompt and no firewall change:

| Path | Throughput | RTT p50 / p99 / max |
|---|---|---|
| WSL's own address | 10.95 Gbit/s | 0.38 / 0.78 / 1.09 ms |
| 127.0.0.1 (WSL's localhost relay) | 3.35 Gbit/s | 0.54 / 0.94 / 3.06 ms |

- Two views at 200 Mbit/s need 0.4 Gbit/s. **Use 127.0.0.1**: it is steady across WSL restarts (`world-feed.md` agrees)
  and has the room. Let `--link-host` choose the WSL address if the relay ever misbehaves. Raw 4K60 NV12 would be
  5.97 Gbit/s: not over the relay, and not worth it.
- `TCP_NODELAY` both ends; 4 MB socket buffers on video.
- PC22's networking mode is unknown from here. Run `wslinfo --networking-mode` there; 127.0.0.1 works in both modes.
- The existing resolver for the other direction is `show_service/receiver.py:325 windows_host()`. Not needed here.

### 3.1 One link port, three roles

Unreal opens three sockets to **8708**, each starting with one JSON line that names its role. That keeps state and control as
`world-feed.md` has them and needs one port:

```
{"v":1,"role":"state","pid":1234,"run":"<run id from the command line>"}      then binary STATE/ROSTER from the service
{"v":1,"role":"control","pid":1234,...}                                          then JSON lines both ways
{"v":1,"role":"video","view":"vj","codec":"hevc","w":3840,"h":2160,"fps":60,"pixfmt":"nv12","matrix":"bt709","range":"limited"}
```
`run` only lets the service recognise a leftover engine from an earlier run and tell it to quit. It is not a password.

Video messages reuse the 32-byte `SMAQ` header of `world-feed.md` section 8 (`<IBBHIIdHHI`): type 3 = one access unit;
flags bit 0 = IDR, bit 1 = discontinuity; seq = frame number on the 60 Hz grid; world time; groups = view index;
epoch = raised whenever size or codec settings change. Reject a payload over 16 MB.

Control ops to add: `{"op":"view_open","view":..,"w":..,"h":..,"eye":..,"ll":..,"lr":..,"ul":..}`, `view_close`,
`{"op":"idr","view":..}`, `{"op":"quit"}`.

Viewer side, on loopback **8707** (same listener as the HTTP API; a WebSocket with binary messages is simplest, since
stream_service already has aiohttp):

```
GET ws://127.0.0.1:8707/v1/view?screen=vj&w=3840&h=2160&fps=60&exhibit=reef
  service -> {"state":"starting","why":"engine loading","eta_s":40}   on every change
  service -> {"state":"live","epoch":3,"w":..,"h":..,"fps":60,...}     then binary messages: the 32-byte header + the access unit
  viewer  -> {"op":"idr"} | {"op":"params","daylight":0.4}
```

### 3.2 Encoder and decoder load

NVIDIA's table (REPORTED, Video Codec SDK 13.0 application note,
https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/nvenc-application-note/index.html), HEVC, 1080p 8-bit
4:2:0, **per NVENC engine** at the test card's top video clock, Blackwell column: P1 low-latency CBR 1134 fps, P3 529,
P5 506; P3 high-quality VBR 947. 4K60 is 240 fps of 1080p.

So on one engine, the link at P1 takes about 21 % and the show's own P4 encode 25-47 % (P4 is not in the table; P3 and P5 are): about 46-68 % in all. It fits, on
paper; the laptop chip's video clock may be lower. Consumer cards are limited to 8 sessions per system. **Use P1 or P2, low latency, on the link**,
at 120-200 Mbit/s: this is an intermediate, and starving it shows twice. A second 4K view adds one link and one show encode;
on a one-engine chip that would not fit safely, so it is for PC22.

## 4. The service

### 4.1 Shape

```
aquarium/service/__main__.py     flags, logging, aiohttp app on --host 127.0.0.1 --port (ctl passes it), signal handling
                 link.py         the 0.0.0.0:8708 listener, roles, framing
                 hub.py          per view: viewers, codec config, IDR wait, relay queue (drop to next IDR when full)
                 supervisor.py   the engine's state machine
                 views.py        screen -> glass corners + eye, from the deployment (section 6)
                 world/          the simulation (its own thread or process: see below)
                 protocol.py     header struct, shared by service, tests and tools (stream_service keeps its own 10 lines)
                 tests/
```

Run the world step in a **separate process** (or at least keep its step under 4 ms): numpy in the relay's event loop
would add jitter to video. GUESS on the size of the effect; the two-frame ring hides about 30 ms.

`GET /healthz` (needed by ctl) answers 200 whether or not Unreal runs: idle is healthy. `GET /api/v1/status` gives engine
state, pid, uptime, viewers, fps, link rate, world step ms. `POST /api/v1/engine/{start|stop}` is for the card and for
warming up.

`~/.venvs/sm-aquarium` has numpy, scipy, pillow, trimesh and pyyaml but **no aiohttp**: `pip install aiohttp`. VERIFIED.

### 4.2 Supervisor

```
OFF --first viewer--> STARTING --video hello + first IDR--> LIVE --last viewer gone--> IDLE --timeout--> STOPPING --> OFF
STARTING: no hello in 180 s -> kill, FAILED     LIVE: link lost or no video for 5 s -> kill, STARTING
FAILED: retry after 10, 30, 60, 60 s while a viewer is waiting        IDLE: a viewer returns -> LIVE at once
```

- Idle timeout 600 s by default: long enough to change modes and come back, and then the GPU is free. While idle, tell
  Unreal `view_close` so that it stops rendering the views; 60 W and 8 GB matter on this laptop.
- Stop: `quit` over control, 10 s, then terminate.
- **Start it as a direct child through WSL interop** and keep the handle. Tested here with a sleeping Windows Python: SIGTERM or
  SIGKILL to the WSL-side process ended the Windows process within a second, both times. VERIFIED for a console program.
  So start `UnrealEditor-Cmd.exe` (console) in development; for the packaged exe repeat this test. This avoids orphans when
  the service is killed. Keep `taskkill.exe /PID <pid from the hello> /T /F` as the fallback. Never `pkill`, never by image name:
  the owner or another session may have an Unreal editor open.
- `subprocess.Popen(..., start_new_session=True)` and `PR_SET_PDEATHSIG` for the case where the service itself is SIGKILLed.
- Working directory must be a Windows path (`/mnt/c/...`), or interop warns about UNC paths.
- Command (development):

```
<host.unreal_engine>/Engine/Binaries/Win64/UnrealEditor-Cmd.exe <workspace>\unreal\Aquarium\Aquarium.uproject <map>
  -game -RenderOffscreen -Unattended -NoSplash -NoSound -NoLiveCoding -NoP4 -ResX=3840 -ResY=2160 -ForceRes
  -SMLink=127.0.0.1:8708 -SMRun=<run id> -log -AbsLog=<workspace>\logs\aquarium.log
```
  Project path as `unreal_run.proj_dir()` gives it. `-RenderOffScreen` makes the null application, so there
  is no desktop window (`ApplicationCore/Private/Windows/WindowsPlatformApplicationMisc.cpp:172-177`, VERIFIED in source, not seen running). `-Cmd`
  is still a console program: start it with its output piped, so no console opens.
- Set the Windows priority to below normal, so the desktop stays usable.

### 4.3 The repo's service plumbing

| File | Edit |
|---|---|
| `smconfig/__init__.py` CAPABILITIES (after `"dot"`) | `"aquarium": "the aquarium service: the living tank's world and its Unreal renderer on this machine (docs/AQUARIUM.md)",` |
| same, DEFAULT_PORTS | `"aquarium": 8707,  # aquarium service: API and the scene's video (loopback)` and `"aquarium_link": 8708,  # Unreal connects here from Windows` |
| `smconfig/check.py:17` REQUIRED | `"aquarium": ("services/sm-aquarium.env",),` Also, when on, report a missing `host.unreal_engine`, `host.aquarium_workspace` |
| `smconfig/tests/test_no_site_paths.py:19`, `test_no_site_values.py:37` SCAN_DIRS | add `"aquarium"` |
| `deployments/laptop/deployment.yaml` | `aquarium: true`; ports `aquarium: 8707, aquarium_link: 8708`. Host keys are already there (uncommitted, not mine) |
| `deployments/finsbury/deployment.yaml`, `deployments/example/deployment.yaml` | `aquarium: false` |
| `deployments/laptop/services/sm-aquarium.env` | new, below |
| `scripts/ctl` | below |
| `tests/ops/test_ctl.sh` | line 11: add `CTL_PORT_AQUARIUM=18707`; after line 15: `printf 'AQUARIUM_ARGS=""\n' >"$CTL_ENV_DIR/sm-aquarium.env"`; the port loop at line 24; the comment at line 2; one check that `start all` skips aquarium on `example`. (The test runs as finsbury, where it is off, so it is skipped there) |

`deployments/laptop/services/sm-aquarium.env`:

```
# sm-aquarium.env: the aquarium service's flags for the laptop, read by scripts/ctl (KEY=VALUE, never sourced).
# The engine starts when a screen shows the aquarium and stops --idle-s after the last one leaves.
AQUARIUM_ARGS="--link-port ${PORT_AQUARIUM_LINK} --idle-s 600 --engine-fps 60 --log-level INFO"
PYTHONUNBUFFERED=1
```
`${PORT_<SERVICE>}` works for names with an underscore (`scripts/ctl:108`, `${PORT_SHOW_BUS}`). VERIFIED.

`scripts/ctl`:

```bash
    aquarium)                                                               # in svc_def, after dot (line 49)
      SESSION="sm-aquarium$SUFFIX"; MODULE=aquarium.service; PY="$HOME/.venvs/sm-aquarium/bin/python"
      KEY=AQUARIUM; CAP=aquarium; LOG="$LOG_DIR/aquarium_service.log"; WAIT=15 ;;
...
    all) list="room stream show dot aquarium"; ALL=1 ;;                     # line 233
    room|stream|show|dot|aquarium) list="$target" ;;
```
plus the two "unknown service" messages (lines 50, 235), the header (lines 2, 10-11, 20) and the `ports` table. `scripts/wsl-boot.sh`
needs nothing: it runs `ctl start all`, which skips a service whose capability is off. ctl waits up to 15 s for a SIGTERM, so the
service must stop Unreal inside that.

Spectre card: on this laptop the Spectre folder has no source, so the card (`screen-machine-aquarium`, calling
`scripts/ctl ... aquarium`, probing 8707) is made on PC22 when it runs there. Windows GPU-clock floor and Carbonite pause there already follow live sessions.

## 5. Scene, mode, icon

`stream_service/plugins/sources/aquarium.presets.yaml`:

```yaml
# auto: false: the art director never picks it for music. The Aquarium mode names it. No bindings.
aquarium-reef:
  label: Aquarium, coral reef
  source: aquarium
  params: {exhibit: reef}
  tags: {auto: false, modes: [aquarium]}
```
`auto: false` keeps the director away (`director.py:400-405`). The shared `modes` tag makes later exhibits
appear together in the live panel's picker (`LivePanel.tsx:135`), as the fireplaces do. Add an exhibit only when it exists.

`deployments/laptop/room/modes.json`, after `fireside`:

```json
"aquarium": {
  "label": "Aquarium",
  "icon": "fish",
  "_note": "A window onto a living tank: the renderer's aquarium scene and nothing else. No art director, no effects, nothing bound to the music. The lamps low, blue and steady.",
  "state": {
    "screens": {"live": {"scene": "aquarium-reef", "auto": false,
                         "transitions": {"in": "crossfade-3s", "out": "crossfade-3s"}, "profile": "hevc-2160p60"}},
    "page": true,
    "light.house-*": {"set": {"hex": "#2f7fd0", "bri": 10}}
  }
}
```
The lamp colour is my choice, for the owner to judge. For finsbury copy its own `fireside` entry (it has hue, tv, mirror ball, `voice`)
once the capability is on there.

| File | Edit |
|---|---|
| `room_service/roomstate/schema.py:73-74` ICONS | add `"fish"`. An unknown icon is a config problem (`model.py:687-690`) |
| `src/pages/Room/modeIcons.ts` | import `Fish`; `fish: Fish,` in MODE_ICONS; in `guessIcon`, before the others: `if (/\b(aquarium|fish|reef|ocean|sea)\b/.test(s)) return Fish;` |
| `room_service/tests/golden/{laptop,example}_*.json` | re-record. The icon list changes `*_describe`; the mode changes laptop's `modes`, `describe`, `revision` and probably `inputs` |
| `docs/PORTS.md` | rows for 8707 and 8708; "8709 and up are unallocated"; the boot line |
| `docs/OPS_CONTROL.md` lines 10, 25, 28, 37 | name the service |
| `deployments/README.md` lines 69, 91, capability table (~152), host keys | service file, ports, capability, `unreal_engine`, `aquarium_workspace`, `aquarium_python` |
| `README.md` lines 48, 76, 109, 180, 200, 206, 266, 274 | process row, capability, venv row (`~/.venvs/sm-aquarium`: numpy scipy pillow trimesh pyyaml aiohttp) |
| `stream_service/README.md` | the `aquarium` source, one paragraph |
| `docs/AQUARIUM.md` | new: what it is, how to run, protocol, measured numbers |
| `CLAUDE.md` | only when it goes to PC22: the card, and a "job waiting" line |

No change needed: `stream_service/renderer.py`, `sessions.py`, `layers.py`, `config/live`, `room.yaml` timeouts,
TV pages and URLs. Frontend: `git status src/`, then `scripts/deploy-frontend`.

Sound is a later step: `scene_state` is already how room_service follows a scene (`room_service/fire_watch.py:32`), so a tank ambience could take the
same route as `ambience.fire`.

## 6. Room geometry for two windows

Recorded in `deployments/<id>/lights/space.yaml` (by hand) under `space.added.yaml` (written by the app). Metres, x east, y north,
z up, origin at the south-west floor corner (docs/LIGHTS.md section 3). A screen is
`appliances.<fixture>: {at: [x,y,z], plane: {normal, up, size: [w,h]}}`; right vector = up x normal (docs/LIGHTS.md:486). The fixture's screen id is in
`lights/fixtures.yaml` (`screen.north` is `north-screen`).

| Deployment | Recorded | Quality |
|---|---|---|
| finsbury | room 5x10x5; `screen.north` at [0, 7.17, 2.11], `screen.south` at [0, 3.19, 2.03], normals +x, both 2.0 x **1.0** m | placeholders: not 16:9, and the file says nothing is measured |
| laptop | room 5x10x4; `screen.vj` at [2.35, 10, 2], normal [0,-1,0], 2.0 x 1.125 m | marked PROVISIONAL (the venue rig) |
| example | no space file | none |

**Enough to build and test both windows; not enough for a true picture.** Missing: a viewer's eye point anywhere; the finsbury screens'
real width, height and centre; a second screen on the laptop (use a synthetic one in tests).

`aquarium/service/views.py`: width from `size[0]`, height = width x 9/16, centre from `at`. Eye from an optional
`points.aquarium-eye` in space.yaml, else the mean of the views' centres, 3.0 m out along the normal, 1.6 m up. With no geometry
at all: a 2.0 m screen centred on the eye at 3 m. `points.<name> {label, at, device}` takes any name (`show_service/space.py:14, 631`).
Corners LL, LR, UL then go to `world-feed.md` section 6.

Worked frusta at unit distance (the 2.0 x 1.0 size as recorded for finsbury), useful as test values:

| View | Eye | left | right | bottom | top |
|---|---|---|---|---|---|
| finsbury north | [3.0, 5.18, 1.6] | 0.330 | 0.997 | 0.003 | 0.337 |
| finsbury south | [3.0, 5.18, 1.6] | -0.997 | -0.330 | -0.023 | 0.310 |
| laptop vj | [2.35, 7.0, 1.6] | -0.333 | 0.333 | -0.054 | 0.321 |

Seen from between them, each finsbury screen is wholly to one side: strongly off-axis, up to 45 degrees. That is correct for one
standing point and will look stretched from elsewhere. Offer a strength setting (0 = each screen straight on, 1 = true) and expect to use
less than 1. The tank must also be about 6 m wide at the glass for both windows to look into one world.

## 7. Tests

New, no GPU and no Unreal:

- `stream_service/tests/test_aquarium_source.py`: playout as a pure function with synthetic feeds (60, 59.9, 45, 30 fps, jitter, a 1 s gap, a new
  epoch); random sequences never show an older frame after a newer one; no connection without `ctx.screen`; `setup` under 2 s with nothing listening.
- `aquarium/service/tests/`: framing round trip and bad headers; hub (late viewer waits for an IDR, slow viewer drops to the next IDR); supervisor against
  a fake engine script (normal, never says hello, dies, idle stop, viewer returns while idle); `views.py` against the table above.
- `aquarium/tools/fake_engine.py`: connects to 8708 and sends a pre-encoded HEVC loop. **Write this first**: the scene, the service and the mode can then
  all be finished and shown in the app before Unreal's encoder works.

Existing tests, baseline today with nothing changed:

| Command (from the repo root) | Today |
|---|---|
| `.venv/bin/python -m pytest -q -p no:cacheprovider room_service/tests/test_golden.py smconfig/tests tests/unit/test_deployment_api.py tests/unit/test_site_topology.py` | 104 pass, **2 fail already**, 138 s |
| `PYTHONPATH=<dir with pytest> ~/.venvs/sm-stream/bin/python -m pytest -q -p no:cacheprovider stream_service/tests/test_plugins.py stream_service/tests/test_presets.py stream_service/tests/test_plugin_discovery.py stream_service/tests/test_layers.py` | 35 pass, 14 s (with `CUDA_VISIBLE_DEVICES=-1`) |
| `SM_DEPLOYMENT=<id> .venv/bin/python -m smconfig check` for laptop, finsbury, example | ok |
| `tests/ops/test_ctl.sh` | not run |
| `.venv/bin/python -m pytest room_service/tests tests/unit` in full; `stream_service/tests/test_live_art.py` if clip_player is touched | not run |
| `SM_GOLDEN_RECORD=1 .venv/bin/python -m pytest room_service/tests/test_golden.py -k "laptop or example"`, then read the diff | to re-record |
| `FX_GPU=0 ~/.venvs/sm-stream/bin/python -m stream_service.tools.fxtest stream_service.plugins.sources.aquarium:Aquarium --name aquarium` | uses the GPU |

The two existing failures: `test_golden[finsbury]` (its modes.json, room.yaml and rooms.json changed after the last recording; leave it to PC22) and
`test_no_finsbury_values_in_code` (`src/pages/Room/SessionRecord.tsx:108`). `~/.venvs/sm-stream` has no pytest: I installed it to a scratch folder.

## 8. Order of work

1. Contracts: header, roles, viewer socket, control ops.
2. `fake_engine.py` and the GPU smoke test of raw-packet decode. This is the only unproven step on the Python side.
3. In parallel: service (link, hub, supervisor); source + feed; smconfig + ctl + mode + icon + goldens + docs; Unreal plug-in.
4. Swap the fake engine for Unreal.

## 9. Risks

- **Raw-packet decode is unproven** (section 2.2).
- **One laptop GPU does everything**: Unreal, NVDEC, two NVENC encodes, CUDA compositing, in 8 GB and 60 W. Memory on the CUDA side alone is
  about 0.2 GB for the ring plus the renderer's own. Unreal at 4K60 beside this is not shown. CUDA work queued behind Unreal's could also delay the show's
  own frames; not measured.
- Two lossy encodes in a row, on dark gradients. Judge banding on a TV; Main10 on the link is the first remedy.
- Interop kill was tested on a console program, not on Unreal.
- finsbury geometry is not measured.
- The world step sharing a process with the video relay (section 4.1).
