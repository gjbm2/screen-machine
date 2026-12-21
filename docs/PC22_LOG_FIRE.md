# PC22: the log fire (Fireside): pick up development here (21 Dec 2026)

**Written for a Screen Machine session on PC22. If you have just pulled and this file is new to you, this is a job
waiting for you.** The fire was built on the laptop on 21 Dec, in one long session with the owner watching it at
4K 60 fps. The owner, 21 Dec, 19:40: "commit and push everything INCLUDE handover notes to support PC22
screen-machine instance to create a new mode for fire etc. as needed. we will complete dev on that machine."
So the rest of the development, and finsbury's own mode, are yours. When it is done, say so at the top of this file
and take the pointer out of `CLAUDE.md` ("Deployments").

Nothing below was checked against PC22: it has never run there. This note says what exists, what is unfinished and
what was seen broken. It does not design finsbury's mode.

## What it is

A renderer scene, `log-fire`, and a room mode, **Fireside**, that shows that one scene and nothing else of a show.
The owner's aim, in his words: "we want to make something here which a casual viewer would confuse for a video";
real fire, not filmed fire ("not sure we _want_ fire to look it's been filmed"); "real fire does flicker but it ALSO
wisps a _bit_, and then over the medium term it follows the contours of the fuel state -- so fuel physics matters";
"if we get the fuel physics right, then we can easily offer user a RANGE of fire types e.g. castle, bonfire, palace,
cosy Victorian"; "60fps is important here; and gpu should be able to cope just fine". For the room: the fire's sound
on the room's Sonos, and "lamps shouldn't flicker. they should be off or low / warm. the point isn't to simulate
fire on the lamps, but just to provide ambience (or nothing)".

The fire is simulated, not drawn: gas burning over a pile of logs, at real scale and real speed. The scene file's
own opening comment gives the method and its sources (Nguyen, Fedkiw & Jensen 2002; NVIDIA FlameWorks; Pirk et al.
2017 for wood). In short:

- **Gas:** five vertical sheets through the pile (`NL`, `ZL`), each a 2D simulation (velocity 256x192, fuel / air /
  temperature / soot 512x384), coupled to their neighbours so the fire burns as one body. 240 physics steps a
  second. Fuel comes off the logs where each sheet cuts them.
- **Fuel:** each log has a surface map (moisture, char, heat); it dries, gives off gas, chars, glows, thins, breaks
  in two and crumbles into an ember bed. How the logs lie changes how they burn (measured: the same four logs 20 cm
  apart, 3 cm apart, stacked gave flame tops of 0.40, 0.46, 0.65 m). A new log is laid when the fire runs low.
- **The pile:** rigid bodies in numpy, in a process of its own (`stream_service/plugins/_lib/logpile.py`, started
  by the scene as `logpile.py --serve`, one per playing fire, closed with it; `SM_PILE_INPROC=1` keeps it
  in-process). Logs rest on each other, on the hearth, on a fireplace's planes, and on fixed round bars.
- **Picture:** a ray-traced pre-pass of the fireplace and pile (re-traced in bands when the pile moves), black-body
  colour, a display transform with inset primaries (so bright yellow does not look clipped), sparks, smoke only
  from gas that leaves unburnt, heat haze.
- **Fireplaces:** `style` is one of `hearth` (default, brick), `great_hall`, `victorian`, `palace`, `bonfire`
  (table `FIREPLACES`). Presets: `log-fire`, `log-fire-great-hall`, `log-fire-victorian`, `log-fire-palace`,
  `log-fire-bonfire` (none of them offered to the art director).

## What is in this commit

| Path | What |
|---|---|
| `stream_service/plugins/sources/log_fire.py`, `log_fire.presets.yaml` | the scene and its presets |
| `stream_service/plugins/_lib/logpile.py`, `stream_service/tests/test_logpile.py` | the pile and its tests (28 pass) |
| `stream_service/static/scene-settings.html` | a settings page for whatever scene a screen is playing: `http://<room>:8700/renderer/static/scene-settings.html?screen=<screen>`. Sliders in two groups (Fire, Picture), calibration folded away, a Fireplace drop-down. It PATCHes the screen's live params through room_service |
| `stream_service/tools/fire/` | the development tools (below) |
| `smsound/fire.py`, `room_service/audio_files.py`, `tests/unit/test_room_audio_files.py` | the fire's sound. Replaced on PC22 on 21 Dec: see "The sound" below |
| `room_service/roomstate/schema.py`, `src/pages/Room/modeIcons.ts` | a `flame` icon for a mode's tile |
| `deployments/laptop/room/modes.json`, `deployments/laptop/live/stream_switches.json` | the laptop's Fireside mode; its one screen at 60 fps |
| `deployments/finsbury/room/modes.json` | a Fireside mode for finsbury, **written on the laptop from finsbury's files in git and never loaded on PC22** |
| `stream_service/guard.py`, `stream_service/sessions.py`, `stream_service/tests/test_gpu_guard.py` | two changes to the renderer itself (below). These are in the stream_service owner's area (docs/AV_PROGRAMME.md §11); that session was not on the laptop to tell, so tell it |

The two renderer changes, both after the fire was replaced on screen by another scene while the room was in Fireside
(the owner: "should never happen"):

- `guard.py`: a frame that reads longer than 30 s (`ASLEEP_MS`) is a machine that slept, not a GPU hang, and no
  longer trips the guard. (The laptop hibernated for 15 minutes; one frame read 883 s.)
- `sessions.py` `_recover`: when the art director is off for the session (a mode holding one scene), a scene that
  failed or ran slow is cued again itself, at most three times a minute, in place of a "safe" scene.

## To make it live on PC22

Pull, `python -m smconfig check`, restart room and stream (`scripts/ctl`; tell the other sessions first), and deploy
the frontend for the icon (`git status src/`, then `scripts/deploy-frontend`). No new server, port or Spectre card.

Then finsbury's mode is yours to make right. What is known about the one in git:

- It was never entered on PC22. Its lamp level (Hue 12, 500 mirek), its Sonos volume (22) and its screens were
  chosen on the laptop without the room; the Sonos volume is a guess.
- It names no stream profile. The fire has only been watched at `hevc-2160p60`, on one screen.
- finsbury's `stream_switches.json` holds its screens at 30 fps. The owner judges the fire at 60.
- Two TVs are two fires, each with its own simulation and pile process. The cost on PC22's cards is unmeasured.
  On the laptop's GPU (RTX PRO 1000, 8 GB) a 4K60 fire took about 0.9 ms + 1.15 ms a sheet per frame (five
  sheets: 6.4 ms in a bench, 4.2 to 4.8 ms live), about 1.7 GB of GPU memory.
- (Done 21 Dec: the Sonos URI written out is gone; Fireside's sound is the `ambience.fire` row. See "The sound".)

## Unfinished, and seen broken

1. **Changing the fireplace while it plays can leave the screen black** (owner, 19:09: "faded out...no fade in!").
   Not fixed. What happened, from the logs and the code:
   - On a change of `style` the scene fades its own output to black, then calls `setup()` again inside that one
     `render()` call. That frame took 3265 ms. The guard stops a scene whose single frame reaches 3000 ms
     (`HANG_MS`; the "budget 25 ms" in its log line is only reported). An earlier change took 1319 ms in one frame
     and passed.
   - `_recover` started at once and cued `log-fire` again; the new fire's `setup()` (in `prepare`, off the render
     thread) took 38 s because the laptop's GPU had just dropped to 180 MHz (item 7). The screen was black
     meanwhile.
   - It came back as `hearth`. A params-only PATCH goes to the playing scene and to `scene_spec`, never to
     `current_spec`, and `_recover` cues from `current_spec`; the cue then overwrites `scene_spec`, so every
     live-patched setting is rolled back, not only the fireplace. room_service still holds the fireplace asked for,
     so what it wants and what is on screen disagree, and nothing sends the params again.
   - `_recover` quarantines the scene from the art director for 10 minutes before it looks at whether the session
     is held on one scene, and each late spell adds to `log-fire`'s score in `late_scenes.json`.
   - A PATCH that carries `"scene"` already builds its new instance off the render thread and brings it in with a
     transition (`sessions.py`, `_make_scene`); a params-only PATCH, which is what the settings page sends, does
     not.
   - The fade itself (`FADE_OUT_S`, `FADE_IN_S`, `self.fade`) works in a test with no guard. It counts `dt` capped
     at 0.05 s, so it runs slow when the scene is held to every fourth frame or worse.
   - Read in `logpile.py`, not run: `PileProc._send` treats a full pipe as an exception that a raw non-blocking
     write does not raise, so a command sent to a child that is not reading would be lost without notice. A
     blocking `settle` is at most about 2 s; laying the pile is five of them.
2. **The palace chimneypiece and the light under raised grates were merged minutes before this commit** and are
   checked only as far as the last paragraph of this section says. The owner asked for the palace as "a grand marble or finely
   carved stone surround with lots of nice columnar detailing", and, of raised fires: "why is there no light
   downwards in Victorian etc. fireplace?", "there is obviously a grille under the fire in cases of raised beds, so
   the light should be through slatted metal". He has not seen either. Its author's own notes on it: the
   entablature's proportions, the 24 flutes and the grate bars' sizes are from memory; `room.hearth_bounce` (30) was
   set by eye; bands of light under the bars only show within a few millimetres of the bars as coded, so the hearth
   gets an even glow; the pre-pass now tests up to 54 pieces a ray for the palace and its cost is unmeasured.
3. **The great hall's logs rest on an invisible flat shelf** at the fire-dogs' height (`dogs.top`, 0.12 m). The pile
   can now hold logs on fixed bars and let short pieces fall between them (`Pile(bars=...)`, four tests), but the
   great hall does not use it yet.
4. **Frame cost since the fireplaces went in is not known.** Live readings went from 4.2 ms to about 7 ms, taken
   while other renders shared the GPU.
5. **A burning log thins evenly along its length**; it does not neck where it burns. A piece that is spent sinks
   into the bed over 1.6 s (`CRUMBLE_S`).
6. The fire is the same size in every fireplace, so the great hall's looks small for its opening. Flames and smoke
   do not know about a fireplace's cheeks, canopy or bars. A new log arrives straight down with nothing carrying
   it (the owner: an animation "if needed later"). Heat between logs reaches 4 cm; the ember bed's reaches further
   (`F_BEDR`). The `embers` setting does nothing in the two grates. A thin blue line can show along log edges.
   Log edges are stepped at less than full render scale. True HDR or wide gamut would be a change to the encoder
   and the page, not the scene.
7. Laptop timings after 19:09:31 on 21 Dec are worthless: from then its GPU was under the laptop's own power cap
   (12 to 20 W, 180 to 500 MHz; 50 W and 2700 MHz before), with its battery at 9%. That is the laptop, not the
   fire: the fire then alternated between 10 ms a render and 300 to 480 ms, and the renderer between 30 and
   7.5 fps.

**What was checked on the file as committed** (laptop, stream stopped, 1280x720, under that power cap): each of
the five fireplaces sets up and renders 6 s; the brick hearth's picture at 6 s is the same in every pixel as before
the palace and grate work went in; the renderer's crash check (`fxtest`) says ok for the hearth and the palace (for the palace it reports `crackle`, `embers` and `haze` as changing nothing in its short window). Not run on it: changing fireplace while it plays, the
long burn, 4K, the cost of the palace's pre-pass, and the checks its author wrote but never ran. The pile's tests
and the guard's and the session's pass (28, 29, 19).

## How it was developed (it cost time to learn)

- **Never edit `log_fire.py` in place while it plays.** The renderer reloads a changed plug-in file and the playing
  fire breaks. Edit a copy, test the copy (`LF_SRC=<copy>` with the tools below), then copy it over, restart
  stream, wait about 9 s, re-enter the mode.
- **Stop the live stream before timing anything** (owner: "pause the live test if you're trying to do benchmarking
  otherwise you're competing with yourself"). Numbers taken with it running were up to twice out and reversed
  comparisons. Test renders on the same GPU also make the live fire stutter: one stalled it 400 ms a time.
- The renderer drops a scene to every second frame when it measures over 11.7 ms a render at 60, and brings it back
  only under 9.3 ms for 3 s (`layers.py` `_adapt_rate`). The fire caps a held render at one frame's physics steps
  so that it can come back.
- The owner judges it live, at 4K and 60 fps, in full screen. He said of the settings page: "there are now SO many
  sliders it feels dangerously parameterised"; it shows two short groups since.
- The crash check: `FX_GPU=0 python -m stream_service.tools.fxtest stream_service.plugins.sources.log_fire:LogFire
  --name log_fire --size 1280x720` (look for `"ok": true`). pytest is in `.venv`, not the stream venv.

Tools, in `stream_service/tools/fire/` (run from the repo root with the stream venv's Python; each takes `LF_SRC` to
load a copy of the scene; output under `/tmp/log_fire_dev/` unless `--out`):

- `render.py`: stills (`--t 6,9`), a video (`--video 13`), a bench (`--bench`), at `--size` and `--fps`, with
  `--preset '{"style": "palace"}'`, `--set NAME=v` for a `TUNE` constant, `--mod NAME=v` for a module constant.
- `measure.py <video ...>`: the flicker measures below, on any fire video, real or rendered (needs scipy: `.venv`).
- `diag.py`: the gas itself over 40 s (ribbing in the velocity, air speed, sideways drift, detached tips).
- `kernels.py`: time per kernel.
- `switch_test.py <out> <styles,comma> <burn> <frames>`: change fireplace on a running scene, add a log in each.
- `style_cost.py <styles...>`: how often the pile is awake and the picture is re-traced.
- `pile_burn.py`: a long burn at many times real speed, with stills.

## The owner's reference, and the measures

https://www.youtube.com/watch?v=1ieNfIk3Ruo (a real fire, 12 hours, 25 fps). The owner: "if you sample a number of
bits of that video you get a sense for different plausible expressions and configurations". Six 12 s pieces were
taken (at 600, 5400, 10800, 18000, 28800 and 39600 s); they are not in git.

| Measure (480x270 grey, flickering pixels only) | Real, six pieces | First simulation | Now (five sheets) |
|---|---|---|---|
| picture correlation, one frame apart (at 25 fps) | 0.19 to 0.25 | 0.67 | 0.69 |
| two frames apart | 0.06 to 0.18 | 0.47 | 0.59 |
| share of flicker above 5 Hz | 0.48 to 0.53 | 0.23 | 0.31 |
| flame-top step per frame, of its height | 0.10 to 0.15 | 0.04 | 0.075 |
| frames with a detached piece above | 0.21 to 0.73 | 0.05 | 0.44 |

The simulation sits well on the calm side of the footage on purpose: a version pushed towards the footage's numbers
was, to the owner, "MUCH too jittery ... frenetic and not connected to the fuel", and he asked for it to be wound
back; later, "I'd up the flickeriness a bit too", and "the top flickery parts should be more flickery". The numbers
are a check on a change, not a target; he decides by looking.

What he has said of the picture, in order, on 21 Dec: the first version "silky / wispy / liquidy"; ribbing in the
flames "distracting"; waves "like someone is wafting air" ("in a hearth, quite unlikely"; a drafty room gives "some
mild, usually self-damping wave"); colours "too homogenous"; "fire never has blocks of colour"; smoke "only when
flames die back a bit" ("particulate smoke is a function of incomplete combustion"); more white where flames
overlap, and tongues that "connect up (a bit) at the top"; yellow that "looks like we're just clipping the colour
gamut"; then, of the version that vents from spots at 4K60: "this is now the first time it actually begins to look
a bit like real fire". After that: "logs are floating in the air" (the rigid-body pile), fuel that reduces "in a
weird sudden clumsy way" (breaking and crumbling), fireplaces, and a fade between them.

## The sound (PC22, 21 Dec)

The owner, of the rule-made fire: "the sound effects are SHIT -- they sound nothing like a house fire"; "a
synthesised sfx is fine ONLY IF it's actually GOOD"; "do some research and ensure that it is ACTUALLY GOOD"; "if we
use a looping sample (a) it needs to fit for the accoustics of the room & fire type selected and (b) it needs to
modulate (within appropriate parmeters) for the scale of the fire shown"; and of where it plays: "it should use the
existing general purpose mechanism".

**Research.** Fire is among the hardest sounds to synthesise: listening tests find the crackle's artefacts are what
gives a synthetic fire away (Moffat & Reiss, "Perceptual Evaluation of Synthesized Sound Effects", ACM TAP 2018;
"Sound texture synthesis using RI spectrograms", arXiv 1910.09497). So the fire is now recorded fires, mixed live.

**Measured** (python, 21 Dec: level per 10 s, 50 ms noise floor, band shares, mains hum over its neighbours,
crackles = 1 ms bursts above 2 kHz 12 dB over their 200 ms median):

| | crackles/s | <150 Hz | 150-1k | 1-5k | >5k | hum | 10 s level spread | verdict |
|---|---|---|---|---|---|---|---|---|
| the rule-made fire (v1) | 0.33 | 56 % | 13 % | 15 % | 15 % | 1 dB | ±3 dB | a rumble with the odd pop |
| BBC 07059050 "Open fire burning" | 15.4 | 20 % | 28 % | 31 % | 21 % | 6 dB (50 Hz) | ±1.5 dB | **chosen: the crackle** |
| BBC 07046142 "Roaring wood fire - close" | 9.0 | 54 % | 37 % | 2 % | 5 % | 3 dB | ±1 dB (settled) | **chosen: the roar** |
| BBC 07025148 "Roaring wood fire" | 7.8 | 57 % | 37 % | 2 % | 4 % | 3 dB | ±1 dB | a bonfire's roar |
| BBC NHU05008080 "small fire, loud cracks" | 10.9 | 42 % | 39 % | 15 % | 4 % | 2 dB | ±0.5 dB | good; spare |
| BBC 07044053 "Wood fire, inside stove" | 3.9 | 2 % | 6 % | 24 % | 67 % | 4 dB | ±3 dB | -54 dBFS: mostly tape hiss |
| BBC 07059049 / 07002052 "match struck, fire lit" | 10 | 1 % | 25 % | 58 % | 16 % | 14.5 dB | ±4 dB | hum, a match |
| BBC NHU05002102 "fast burning fire" | 7.2 | 3 % | 6 % | 29 % | 60 % | 1 dB | ±5 dB | hissy, outdoors |

The new fire, 600 s rendered at the hearth's defaults: 14.7 crackles/s, bands 21/28/31/21 %, hum 3.7 dB, level
within ±1.5 dB a 10 s block; a join's 5 ms level step (median 2.5 dB) is smaller than the fire's own (2.9 dB), so the
joins can't be found in the signal. Size 0.15 -> 1.0 moves it -36 -> -21 dBFS; at full size with Sparks up its pops
touch the limiter's knee in under 0.1 % of samples. It costs 2-4 % of a core per listener.

**What is where.** `smsound/fire.py` (the recordings, fetched from the BBC once into the render cache; passages
joined between crackles; the fireplaces' rooms as stereo reverbs; the mix following FireState),
`room_service/fire_watch.py` (each fire's style, fire_size, Sparks and live `scene_state` power and flare, read from
the renderer's sessions once a second while a fire's sound is sent; the scene publishes `scene_state`),
`room_service/adapters/ambience.py` (the `ambience.fire` row: a standard sound output, docs/SOUND.md),
`src/pages/DisplayPage/AmbienceSound.tsx` (a screen's page playing it). Fireside's row: `"ambience.fire": {"set":
{"output": "sonos:drawing-room", "volume": 22}}`; to hear it on a screen instead, set the row's output to
`screen:<id>` (the mode editor, or `PUT /api/v1/room/targets`).

**Heard on devtest (21 Dec):** "bit too crackly for the fire depicted" (the crackle band now -6 dB); "sound vastly
too large for e.g. victorian", "bonfire should roar (a bit) more": the sound now scales with each fireplace's own
fuel (its lay's bark area against the hearth's: Victorian 0.55, palace 1.14, bonfire 1.92, great hall 2.4) x
fire_size x live power. At default size, against the hearth: Victorian -8.7 dB with its rumble (< 250 Hz) much lower
and no roar; bonfire +3.9 dB, roar 0.40 (from 0.27); great hall +7.5 dB, full roar. Still reasoned, not yet tuned by
ear: the per-fireplace rooms (STYLES). The Sonos volume 22 was set for
the old fire (median -30 dBFS); the new one sits at -32 dBFS at size 0.5.

