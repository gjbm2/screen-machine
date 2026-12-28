# The aquarium: a living tank seen through the room's screens

A reef simulated in our own Python and drawn by Unreal Engine 5.9, shown as an ordinary scene of the renderer
(`stream_service`) and a mode of the room. Each screen is an off-axis window into one shared world.

This file is the contract between the parts. The reasoning behind it is in `research_notes/Aquarium build/`; where a note
disagrees with this file, this file wins. Building another scene: `docs/AQUARIUM_NEW_SCENE.md`.

## 1. The parts

```
Windows                               WSL
Unreal 5.9, no window                 aquarium service  (scripts/ctl aquarium)              stream_service
  SMAquarium plug-in ---TCP out--->     :8708 link     world simulation, 60 Hz                source "aquarium"
    state, control  <-------------      :8707 API      supervisor: starts and stops Unreal     _lib/aquarium_feed.py
    video (HEVC)    ------------->      view hub  ------ loopback WebSocket ------------->     NVDEC -> CuPy -> render()
```

- A screen showing the scene is what asks for the engine. The service starts Unreal for the first viewer, closes the views when
  the last one leaves, and stops Unreal after `--idle-s` more.
- WSL listens, Unreal connects out to `127.0.0.1`. No firewall rule.
- Unreal only draws. Position, pose and swim phase of every animal come from Python.

| Code | What |
|---|---|
| `aquarium/service/` | the service: `protocol.py` (wire formats), `link.py`, `hub.py`, `supervisor.py`, `views.py`, `world/` |
| `aquarium/unreal/` | the Unreal project: `Source/`, `Plugins/SMAquarium/`, `Python/` (scene and material builder), `Shaders/`, `Config/` |
| `aquarium/tools/` | assets, layout, build, bench, `fake_engine.py` |
| `aquarium/scene/` | what is in the world: `species.json`, `reef.yaml`; what the tools make of it (`reef.json`, `reef_sdf.npz`) is in the workspace's `scene/` |
| `stream_service/plugins/sources/aquarium.py` | the scene; `plugins/_lib/aquarium_feed.py` receives and decodes |

Everything binary lives in the Windows workspace (`host.aquarium_workspace`), not in git.

The tools build in `unreal/Aquarium`. The service runs the copy that `aquarium.tools.publish` last made, in `unreal/Live_a` or
`Live_b` (`unreal/live.txt` names it), with the scene files its map was built with; until something is published it runs
`unreal/Aquarium` itself. A running engine holds its map open, so the two must be apart.

## 2. Space and time

- **World frame**: metres, right-handed, x right, y up, the view looks along **-z**. The glass is the plane **z = 0**; water is
  z < 0, the room is z > 0. y = 0 is the centre height of the main pane.
- **Unreal frame**: centimetres, X = -z, Y = x, Z = y, each x100. Python converts once, when packing. A rotation matrix R becomes
  C R C^T with C = [[0,0,-1],[1,0,0],[0,1,0]] (`aquarium/tools/layout.py`).
- An animal's own axes in Unreal: +X nose, +Y its right side, +Z back (dorsal). Its mesh is 1 m (100 cm) long at scale 1, snout at
  X = +50, tail at X = -50; discs (rays) are 1 m wide.
- **World scale 1.6**: room metres times 1.6 are world metres.
- **The place**: a sheltered Indo-Pacific reef. Water surface at y = +3.0, sand near y = -1.2, crests up to y = +0.9. The surface **is** seen,
  in the upper part of the frame.
- **Time**: world time is seconds since the service started, float64, from `CLOCK_MONOTONIC_RAW`. Unreal keeps its own estimate of it and draws
  50 ms behind, interpolating between snapshots, so a late Python tick never shows.
- **Surge**, one field for everything that floats: `u(x,t) = A cos(k.x - w t + phase)` along one horizontal direction, t the world time. w wanders, and phase with it,
  so both always come from the same message, and w t is worked out in double precision. The service sends its parameters
  in STATE (section 3); soft coral, specks and fish all use them.

### Views

A view is the glass rectangle of one screen and one eye, in world metres: `eye`, `ll`, `lr`, `ul` (lower left, lower right, upper left as
the viewer sees them). `views.py` makes them from the deployment's `lights/space*.yaml`; the eye is the room's point `room-centre` if it is there, else in front of the
screens' mean centre. A screen the room does not place, whose `live.fixture` is one that it does, looks through that one's window: the Lab's
devtest-l stands in for the south TV and devtest-r for the north. `strength` 0..1 blends from each screen straight on (0) to the true shared eye (1). Default: horizontal field
about 58 degrees for a single screen, and an eye a little below the pane's centre so that the surface comes into frame.

Unreal builds the off-axis matrix from those corners. **Near plane = the eye-to-glass distance**: the room holds air, not water. Fog starts there,
and materials measure the water path from the near plane (`ResolvedView.NearPlane / dot(ray, ViewForward)`), so it is right for each screen.

## 3. Wire formats (link port, 8708)

`aquarium/service/protocol.py` is the definition; the C++ copy is `Plugins/SMAquarium/Source/SMAquarium/Private/SMProtocol.h`. Little-endian, packed.

Unreal opens one TCP connection per role, each beginning with one JSON line:

```
{"v":1,"role":"state","pid":1234,"run":"<-SMRun value>"}
{"v":1,"role":"control","pid":1234,"run":"..."}
{"v":1,"role":"video","view":0,"screen":"vj","codec":"hevc","w":2560,"h":1440,"fps":60,"pixfmt":"nv12","matrix":"bt709","range":"limited","epoch":1,"run":"..."}
```

Binary messages have a 32-byte header `<IBBHIIdHHI`:

| magic | version | type | flags | payload bytes | seq | world time | index | reserved | epoch |
|---|---|---|---|---|---|---|---|---|---|
| u32 `SMAQ` | u8 = 1 | u8 | u16 | u32 | u32 | f64 s | u16 | u16 | u32 |

- **Type 1 STATE** (service to Unreal, 60 a second). `index` = number of groups. Payload: a 32-byte SURGE block `<8f`
  (dir x, dir z, amplitude m, wavenumber rad/m, angular frequency rad/s, phase rad, current x, current z; world frame), then per group a 16-byte header `<HHIII`
  (species, record stride, count, first slot, flags = 0) and `count` records of `REC`. The stride is 32, or 32 + n for a species with n numbers of its own (below). Every slot of a species' pool is sent every tick, in slot order.
- **Type 2 ROSTER** (on connect, and whenever it changes; raises `epoch`). Payload: per animal 20 bytes `<IHHf4BI`: slot, species, variant, scale, tint RGBA, seed.
  Unreal ignores STATE whose epoch it has no roster for. Slots run through the whole cast in species id order; an animal's instance is its slot less its species' first slot. Tint is not used.
  Variant n is drawn with the mesh `<mesh>_v<n>` where that exists, else with the species' own.
- **Type 4 SHAPE** (service to Unreal, right after a tick's STATE, only for scenes with soft things): points that a material places vertices from; `flags` = points in a row (1 to 2,048), up to 80 rows,
  a row an animal. `aquarium/service/shapes.py` is the definition, `SMShape.h` its copy; a material reads the asset of class `SMPointsTexture`: rows 0-79 now, 80-159 the frame before. It costs nothing where no loaded material reads it.
- **Type 3 VIDEO** (Unreal to service). `index` = view index; `seq` = frame number on the output rate's grid (a skipped number is a missed frame); `flags` bit 0 = key frame,
  bit 1 = discontinuity; world time = the instant drawn; `epoch` = raised when size or codec changes. Payload: one HEVC access unit, Annex B, at most 16 MB.

`REC`, 32 bytes, Unreal frame:

| field | type | meaning |
|---|---|---|
| p | 3 x f32 | position, cm |
| q | 4 x i16 | rotation quaternion x y z w, x 32767 |
| phase | u16 | tail beat, turns x 65536; the service integrates it |
| pect | u16 | pectoral beat, same |
| amp | u8 | tail amplitude 0..1 x 255 |
| pamp | u8 | pectoral amplitude 0..1 x 255 |
| bend | i8 | the three curvatures of `k` together, x 127. The fish's material reads it only for a mesh with a tall first dorsal (`Crest` above 0): the fire goby's, 0 up to 1 folded |
| flags | u8 | 1 hidden, 2 teleported (no interpolation, previous = current) |
| k | 3 x i8 | curvature of the spine to the right at 0.30, 0.55 and 0.80 of the way from snout to tail, x 127; 1 = 7 per body length |
| spare | u8 | 0 |

A ray's wing beat is `phase` and `amp`; it has no pectorals (`pamp` 0).

Per-instance material values (18 floats, in this order): phase, prev phase, amp, prev amp, bend, prev bend, pect, prev pect, pamp, prev pamp, seed 0..1, variant, k1, prev k1, k2, prev k2, k3, prev k3 (-1..1).
**Numbers of a species' own** (24 Dec), for bodies that need more than the record holds: its `species` row has `"extra": n` (up to 64) and its records are `protocol.rec_with(n)`: `REC`, then `x`, n x i8, 127 = 1.0.
Its material reads them from float 18 on, in pairs again: number i now at 18 + 2i, the frame before at 19 + 2i (-1..1). They are blended between ticks like the rest. A species without them is sent and drawn as before.

"Previous" is the last frame Unreal drew. The fish material picks between the pairs with a PreviousFrameSwitch; without that, tails smear.

**Control** is JSON lines both ways; every request carries `id`, every reply `{"id":..,"ok":true|false,"error":..}`:

| op | fields |
|---|---|
| `species` | `list`: `[{id, name, mesh, capacity, wpo_cm, extra}]` (`extra`: 0 when left out), `mesh` an Unreal asset path; sent before the first ROSTER |
| `view_open` | `view` index, `screen`, `w`, `h`, `fps`, `eye`, `ll`, `lr`, `ul` (world **metres**; the plug-in converts), `resolution` (render fraction), `bitrate` (bits/s); in HDR more (see HDR) |
| `view_gain` | `view`, `gain` (HDR) |
| `view_close` | `view` |
| `idr` | `view` |
| `set` | `path`, `value`, `ramp_s` |
| `get` | `path`; reply `value`, as `set` takes it |
| `cvar` | `name`, `value` |
| `stats` | reply: `fps, gt_ms, rt_ms, gpu_ms, feed_age_ms, late, encode_ms, views, map, maps, vram_mb` (`map`: the level open; `maps`: how many this process has opened; `vram_mb`: what it holds on its card) |
| `shot` | `view`, `path`: one still of the view's render target to a PNG |
| `quit` | |
| `map` | `map`: a level's path. Yes or no at once; after a yes the links end and come back from that level, in the same engine. A scene change goes this way: 3 to 5 s to the big tank, 5 to 7 s to the reef (24 Dec, ten changes, memory +4 MB from the second visit on), against 27 s for a start. Not possible, or no picture in `--change-s` (45): the engine is stopped and started. A level's first 0.6 s are not shown (`SETTLE_S`): the detail is still streaming in. Measure: `python -m aquarium.tools.change_memory` with nobody watching (it changes what every aquarium screen shows) |

`set` paths: `sun.intensity`, `sun.shafts` (how strongly the water shows the beams; 3.4 as built), `sun.color`, `sun.dir`, `sky.intensity`, `sky.color`, `water.color`, `fog.sigma`, `fog.albedo`, `fog.g`, `exposure.bias`, and `mpc.<Name>` for any
scalar or vector of the material collection `/Game/Aquarium/MPC_Aquarium`, and `mpc:<View>.<Name>` for a view's own collection `/Game/Aquarium/<View>/MPC_<View>`. An unknown path is an error, never silence. Colours are linear RGB; `sun.dir` is a world-frame vector towards the sun
**as it stands under water**, after refraction: never lower than 42 degrees above level. `water.color` (1 1 1 as built) multiplies the sky light's colour only as the water and the surface see it (`Sky` below): the reef's shadows can keep light while the water stays dark. The service asks every new engine once (`get`) for the light its level was built with, and sends the day in proportion to it.

The plug-in also sends, unasked, `{"event":"error","error":..,"view":..}`; one with a view has closed that view. A new control connection starts with no view open, so the service sends species, settings and views again.

**One light.** The material collection holds `Sun` (direction towards the sun in Unreal axes; w = the sun's level, 1 = the level's own), `SunColor` (rgb, linear: the sun's light, or the moon's) and `Sky` (rgb colour, w = level). The plug-in writes them from
the level's lights every frame, and caustics, shafts, veil, surface and specks read only those three, so `sun.*` and `sky.*` move all of it at once. `fog.*` moves only the height fog. What differs by place (water
coefficients, surface height, waves) is fixed per map. The plug-in also writes `Surge0` (direction x y, amplitude cm, wavenumber rad/cm), `Surge1` (the swell's angle now and in the last frame, current x y in cm/s),
`Water` (x = the waves' clock, seconds, wrapped at 3000: every wave's frequency is a whole number of turns in 600 s) and `Drift` (cm the current has carried the specks, now and in the last frame, wrapped at 400).
Nothing may multiply a changing current or frequency by the running time: after hours, every small change becomes a race.

**Encoder**: HEVC Main, 8-bit NV12, P1 low latency, no B-frames, no AQ, no lookahead, 120 Mbit/s with a 150 ceiling, infinite GOP, key frame on request and for
every new viewer, parameter sets on every key frame, BT.709 limited in the VUI. Our own shader converts to NV12 with **left-sited chroma** (what `clip_player`'s
kernel expects). Queues never drop a single P-frame: they drop to the next key frame and ask for one.

**Pace**: Unreal runs its own 60 Hz clock (an absolute deadline, not `t.MaxFPS`) and also waits for a free encoder slot.

### The anemones

Two kinds, placed by the reef builder as features (`{"kind": "anemone", "sort": "magnifica" | "quadricolor", "pos": the foot, "normal", "radius": the open crown's}`) and sent as two more species, ids 60 and 61,
with slots after the cast's. They do not swim, so the record means other things for them: `p` and `q` the foot and the rock's normal (+Z), roster scale the crown's width in metres, `phase` how far open (half a
turn = open), `pect` a slow clock of their own, `amp`, `bend` and `pamp` a touch (strength, direction / pi, distance; 1 = the crown's rim), `k` a second one, where a clownfish lies (x, y, strength).

- **When** they open, close and flinch: `service/world/anemones.py`. One closes every couple of minutes, over half a minute or more, and opens again over two or three; one or two usually sit partly shut; at night
  all close by part; a shark that passes within about a metre shuts that one in seconds. A fish that brushes the tentacles makes only those draw in. The clownfish live at `bed(i)`, which goes down with the crown.
- **What it looks like**: `Shaders/anemone_move.hlsl`. The mesh says of every vertex which tentacle it is on and how far along (`tools/make_anemones.py`); the shader works out the body, the tentacle's bend in the
  swell and its place from that. The same text is compiled as C++ for the mesh, the tests and `tools/anemone_clip.py`, which draws the anemones without Unreal: change the shape there first.
  After a change to `KINDS` in `tools/anemone_shape.py` or to the shader, run `make_anemones` and import again.
- **Where they stand**: `pos` is on the rock's face. The magnificent one stands on it with a spread foot; `anemones.py` sinks the bubble-tip by most of its column (`sunk`), so that only the crown shows, and its
  tentacles lie on the rock (`rest` in `KINDS`).
- Known from photographs and field guides: the shapes, the sizes and the closed ball with its tuft. Only aquarium keepers' reports: that they close by part at night, and how often. The rhythm is set for the viewer.

### The settled animals

Like the anemones, five more species live in one place and are no rows of `species.json`: `service/world/settled.py` keeps them in one list. Their slots follow the cast's in this order, and the runner's parent makes the same roster from
the scene, the views and the seed. What is not said below means what it means for a fish. A row without a place, or whose animal is away, is sent hidden. Who they are and what they do: `aquarium/handover/small-animals.md`.

| slots | id, mesh | rows | the record |
|---|---|---|---|
| 1 | 60, 61 anemones | those of the reef | above |
| 2 | 62 `fire_goby` | 4 fish, then 2 holes (variant 1) | a fish's; `bend` = how far the tall fin is folded, 0..1. The holes never move |
| 3 | 63 `moray` | 1, or none if the reef has no hole for it | `p`, `q` the hole's lip and the way out of it (+X); `phase` how far the snout is out (-20 + 180 turns, hundredths of the mesh); `pect` the breath; `pamp` the gape; `k` the neck's S, the head's turn and nod; `bend`, `amp` how the body turns in the hole |
| 4 | 64 `tree_worm` | up to 160 | `p`, `q` the tube's mouth and the coral's normal (+Z); `phase` how far in, half a turn = all the way; the roster's variant is the colour, not a mesh |
| 5 | 65 `watchman_goby`, 66 `pistol_shrimp` | 2; then 2 shrimps and 2 burrows (variant 1) | goby: a fish's. Shrimp: `phase` its gait, `amp` how far it steps, `pect` the swimming legs, `pamp` the claws as a shovel, `bend` the feelers' rise, `k` both feelers and the tail's curl. Burrow: `phase`, `amp`, `pamp`, `pect`, `bend`, `k` the heap of sand on its way out, the spoil and the plug (`Shaders/burrow_place.hlsl`) |

## 4. The service's own port (8707, loopback)

`GET /healthz` is 200 whether or not Unreal runs. Events: shark, eagle_ray, trevally, fusiliers, surgeonfish, cleaning, startle (400 unknown, 409 when the world is not running).
An unknown screen gets the first live screen's window; an unknown exhibit is HTTP 400. **`exhibit` is only checked, not acted on: there is one, the reef.** `GET /api/v1/status`. `POST /api/v1/engine/start|stop`. `POST /api/v1/event {"name":"shark"}`. `POST /api/v1/set {"path","value","ramp_s"}`.

Viewer: `ws://127.0.0.1:8707/v1/view?screen=vj&w=3840&h=2160&fps=60&exhibit=reef`
(`&real=1`: the renderer's own viewers, which are the screens. While one is in use, any other viewer only looks: its `asked` cannot change the scene and its `params` are kept but not acted on.
A tool or a test never sends `real`.)

```
service -> {"state":"starting","why":"engine loading","eta_s":40}            on every change
service -> {"state":"off","why":".."}
service -> {"state":"live","epoch":3,"w":2560,"h":1440,"fps":60,"codec":"hevc","pixfmt":"nv12"}   then binary: 32-byte header + access unit, from a key frame
viewer  -> {"op":"idr"} | {"op":"params","daylight":0.4,"viewpoint":0.5}
```
The size sent is the deployment's render size (`--size`; `--size-shared` for each when several windows are open), not the viewer's: the scene scales it. When the number of windows changes, the views are opened again at the new size.

**How much is drawn, and what is kept of it (28 Dec).** A scene's record may ask for larger views (`size: 3840x2160`). `service/fit.py` then finds, per card and scene, how much of that height the card can draw itself at 60 a second (0.5 to 1; the upscaler makes the rest), and keeps it in the state file `aquarium_fit.json`, so the scene opens at it the next time: every step is a hitch of about 80 ms. A card that is late for 10 s with half of a 4K view goes back to `--size` and does not try again for a month. Nothing is learned for 20 s after a screen joins. Put in another card: delete the file.

| | RTX 4060 (south) | P4000 (north) |
|---|---|---|
| 4K, lines drawn | jellies 2160, open ocean 1900 to 2160, deep sea 1660, penguins 1450, big tank, planted and cichlid 1080 | jellies 1440 |
| 60 a second in 1440p only | reef 965 lines | open ocean 1109 lines (51 to 59) |
| not 60 even at half of 1440p | | penguins 53, big tank 48 to 51, reef 45, cichlid 41, planted 40, deep sea 31 to 34 |
| too much in 4K, not measured in 1440p that night | kelp 48, home reef 51, terrarium 49, goldfish 56 (in 4K) | the same four, 17 to 25 (in 4K) |

**Openings.** While the painting moves, two streams go through the card's one encoder: the engine's and the renderer's. In 4K60 HDR that takes 120 pictures a second; the P4000 does 91 and the 4060 115 at the usual preset. So for those seconds the renderer's is quick (`Profile.beside`, P1) and on the P4000 1440p (`live.beside_size`). The engine's own stream afterwards is marked `relaxed`: the page lets it run 0.8 s ahead instead of jumping to its edge. Measure with `tools/room/start_profile.py`.

`daylight` is the hour on the reef: 1 morning with the sun low on the left, 0.7 noon with it almost overhead, 0.45 golden with it low on the right, 0.2 dusk, 0.1 moonrise, 0 a moonlit
midnight; or `"auto"`, the clock on the wall (`aquarium/scene/day.yaml`, read by `service/daylight.py`). At noon the light is the level's own but for its direction. A jump takes 6 to 8 s: the
sun dims, turns while nobody can see it, and comes back, so that the caustics never sweep over the sand. There is one reef: the last viewer to send a `daylight` sets it for all.

`viewpoint` is where the viewer stands: 0 in front of each screen, 1 the middle of the room, for every scene ("Where you stand" on the Room page; owner, 24 Dec). It goes over the scene's `eye_strength`,
which goes over `--eye-strength`; the last viewer to send one sets it for all. The open views are sent again (`view_open`) with the new eye, at most once a tick, and the video goes on; a step of over 50 cm is a cut.
The world keeps the windows it was started with: after a big change an animal may come or go just inside the new edge of view, until the scene is next started.

Engine command line: `UnrealEditor-Cmd.exe Aquarium.uproject /Game/Aquarium/Reef -game -RenderOffscreen -unattended -nosplash -nosound -NoVerifyGC -SMLink=<this Linux's address>:8708 -SMRun=<id>`. (Not 127.0.0.1: Windows' relay for it, `wslrelay`, fell behind the video and once jammed for good, 24 Dec; `config._own_address`.)

## 5. The scene's states (never black, never raise)

| State | On screen |
|---|---|
| loading (engine off or starting, or no even pictures yet) | dim moving water, "Loading the coral reef" (the record's `label`) and a line that says how far; never the last frame (owner, 24 Dec) |
| live | the due frame, a little behind the newest; a 2 s fade up out of the loading water, begun only after a second of pictures without a gap (or 6 s of uneven ones) |
| holding | the last frame, for up to 3 s without a new one |
| lost | it sinks into the loading water in 1.5 s |

`setup` returns in under 2 s whatever the engine is doing. Without `ctx.screen` (thumbnails, fxtest) it shows the poster, a screen's last good frame with light moving over it, and does not connect.

The window's edge (`_lib/portal.py`, layers from `tools/make_portal.py`) is drawn last over every state, for outdoor exhibits, lit by the picture itself; `window` 0..1.

## HDR

On where the screen's `live` block in `publish-destinations.json` says `"hdr": true` (both TVs). Such a screen gets HDR from the first frame to the last, whatever is on: every scene, transition, effect, the lyric band, the FPS and details panels (owner, 27 Dec: no SDR fall-back anywhere). Anywhere else everything is SDR as it always was. How it is measured: `aquarium/handover/wip/hdr/PLAN.md`.

**The picture.** The colours and brightness of the SDR picture, at 203 nits for its white; only what its film curve squeezes near white opens up, to at most 1,000 nits. The plug-in takes it straight
after the tonemapper (`SMHdr.usf`), so exposure, grade and the film curve are the ones SDR has. 10 bit HEVC (Main10), BT.2020, PQ, limited range, with mastering and light level data on every key frame.

| Where | Words |
|---|---|
| `view_open` | `hdr` true, `gain` 0..1 (the TV's brightness at the start), `hdr_white` 203, `hdr_peak` 1000; `--bitrate-hdr-mbps` (80) is for all HDR windows together, for they may go over the house's network: the TVs' PC is on powerline, 170 to 190 Mbit/s. At 40 the colours of a fine shoal are blotched, at 80 hardly. An SDR view is sent none of these |
| `view_gain` | `view`, `gain`: the engine dims the picture in light, as the renderer does. Each dimmed picture carries its gain in an SEI message (`SMAquarium.gain1`, u16), so that the way back can undo it |
| `view_panel` | `view`, `x`, `y`, `w`, `h` in pixels of what is sent, `serial`, `data`: the FPS badge or the details panel, a byte a pixel (0 to 127 of ink, 128 more on a warning's line), zlib in base64; without `data` none. Written over the finished planes just before the encoder (`SMPanel.usf`), so one encoder does. Each picture that has it says so in an SEI message (`SMAquarium.panel`, the serial) |
| video hello, and `live` on port 8707 | `"pixfmt":"p010","matrix":"bt2020-pq"` |
| viewer | `{"op":"hdr","on":true}`, `{"op":"gain","at":0.5}`, `{"op":"panel", ...}` with `view_panel`'s words. A window is HDR only while everybody who looks at it asked for it; one who did not is never sent an HDR picture |

**The way to the TV** (`stream_service/direct.py`). While nothing lies over the scene, the engine's own pictures are sent on in fMP4, not drawn and encoded again. The scene goes on decoding them, and turns
each into the SDR picture (`_lib/aquarium_hdr.py`), so the first slot with something over it is drawn by the renderer, in the same stream and on the same clock, and in HDR too (below). The FPS badge and the details panel do not stop that: the engine writes them into its pictures
(`Aquarium.direct_panel`; one that does not know the op leaves them to the renderer after a second). Drawn instead: another layer, a crossfade, the lyric band, an effect, the window's edge (`window` above 0, so the reef until that is 0; it is not even asked for in HDR then), and brightness under 0.05. Every scene is in HDR since 27 Dec (owner). The jellies' level has the tone curve off and rolls its own light off to white: the pass opens that end by the same curve (rims and threads to 800 nits, the rest as in SDR). The cichlid tank's blue correction and expand gamut are in the pass too. A record may still say `hdr: false`: it is then never asked for in HDR.

**What the renderer draws itself** (`stream_service/hdr_out.py`) goes out as 4K Main10 PQ at 30 Mbit/s (`profiles.in_hdr`), white at 203 nits. Nothing below about half of white is touched; what is bright gets more light by
what the scene says of itself, `Source.hdr`: `lift` (the default: up to 406 nits at white, none where most of the picture is bright, so a score stays paper), `film` (the aquarium: its film curve undone, so the drawn picture and the
engine's own stream have the same light and change places unseen), `none` (art, photographs, film), or a map the scene draws itself (`Source.hdr_more`, `_lib/hdr_light.py`: the log fire, to 1,000 nits). Under the false painting it is
decided per pixel: the painting's alpha says how much of a pixel is scene (`scene_alpha`), so the scene has all its light as it is uncovered and the painting has none of it. Costs 1.6 to 2.1 ms of the P4000 a frame (SDR 0.65).
The P4000 encodes about 95 such pictures a second (121 at preset P1), so on north the renderer's encoder and the engine's do not both reach 60: what stands over the aquarium for long belongs in the engine's picture, as the panels are.

**The page** says `{"type":"caps","hdr":true}` on the media socket when `(dynamic-range: high)` holds and it can play Main10 PQ. Where the drawn picture and the scene's own stream change places it gets a new `config` with
`"follows": true` and goes on in the same buffer with `changeType`.

## 6. Performance

PC22 (RTX 4060, 23 Dec): one window at 3840x2160, 12.4 ms of GPU a frame, 59.9 fps. Two at 2560x1440 each, 33 to 46 fps: Unreal's render thread takes 21 to 32 ms with two views (10 to 13 with one) and the card 14 to 18. Pausing our own builders' jobs changed nothing (measured 21:55), so the time is the engine's own work, not a crowded processor.

Laptop (RTX PRO 1000, 8 GB): 28.7 ms of GPU a frame at 4K output with every feature on (23 Dec), so the laptop renders at **2560x1440** and the scene scales up. Render size, rate, resolution
fraction and quality are per deployment (`services/sm-aquarium.env`), never in code. Anything that uses the GPU for a test holds the lock: `flock /tmp/aquarium-gpu.lock <command>`.

**Long runs**: `python -m aquarium.tools.soak --minutes N --name X --screens <screen>` joins the running service as a viewer (which starts Unreal) and writes a line of numbers a minute, a picture a minute and
a verdict to `<workspace>/renders/soak/X/`: exit code 0 pass, 1 fail, 3 too short to judge, so give it an hour or more. Its limits are at the top of the file.
**Looking at an hour**: `python -m aquarium.tools.day_stills 0.7 0.1 --name X` renders the reef in the build session lit as the service would light it.
