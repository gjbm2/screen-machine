# The window edge (the portal)

Laptop, 23 Dec 2026, 18:30. For someone who has not seen this work.

**In one line:** the frame is finished and in the code. The one to use is the render called `r4`, which is the
workspace's `assets/portal/portal.npz`. That file is **not in git**, so copy it or make it again (below). Nobody has yet seen
it on a television or over the live reef.

## What was asked, and why

The owner, 23 Dec: "the outdoor ones should look as though you're actually, secretly, in an underwater house, looking out of a
portal window". Then: keep it light, a hint of a window and not a piece of scenery. So the reef is not composed round it.

The owner did not give a shape, thickness or material. The rest is the lead session's direction, not the owner's: gently rounded
corners, a slim dark painted-steel edge, a rubber seal, the soft rim of a thick acrylic pane, and no bolts, rivets, gauges or
lettering. At least 95% of the picture is untouched. If in doubt, less.

## How it works

1. `aquarium/tools/make_portal.py` runs once. Blender's Cycles renders how the metal and seal answer to each patch of sea outside
   (a 9 x 4 grid) and to a dim warm room. The bending of light in the pane's rim is traced in numpy, so it has no noise.
2. `stream_service/plugins/_lib/portal.py` runs every frame, on the GPU. It averages the picture over the same grid, eases it a little and sums the
   layers, so the metal is lit by whatever is on screen. Only the listed border pixels are touched.
3. `stream_service/plugins/sources/aquarium.py` (not this builder's file) already calls it, last, for the exhibits in `OUTDOOR` (now only
   `reef`). The scene's `window` setting, 0 to 1, is its strength. Nothing more has to be wired.

Without the file, or if anything fails, it logs one line beginning `portal:` and draws no frame. It never stops the scene.

## The frame to use

| | |
|---|---|
| File | `C:\Users\Greg\sm-aquarium\assets\portal\portal.npz` (WSL: `/mnt/c/Users/Greg/sm-aquarium/assets/portal/portal.npz`) |
| In the workspace now? | Yes, installed 18:20. It is byte for byte the `r4` render |
| Size | 34,652,150 bytes |
| SHA-256 | `6af51e548e872f771bac68e046a405f6b9715238eb91c64c70f95272359ed4f0` |
| Inside | format 2, 3840 x 2160, grid 9 x 4, 353,580 pixels |

**Copy it (best).** `docs/PC22_AQUARIUM.md` step 2 copies the whole of `assets/`, which includes it. Check with `sha256sum`.

**Or make it again.** The settings are the constants at the top of `make_portal.py` as committed; there is no other settings file. From the repo root:

```
flock /tmp/aquarium-gpu.lock ~/.venvs/sm-aquarium-bpy/bin/python -m aquarium.tools.make_portal --gpu --light-only --spp 1024
~/.venvs/sm-aquarium-bpy/bin/python -m aquarium.tools.make_portal --glass-only
```

- The first took 127 s on the laptop's GPU and leaves `light.npy` (191 MB) in the same folder. The second is CPU only: 4 s on a quiet
  machine, about 25 s on a busy one. Afterwards `light.npy` can be deleted; keep it if you mean to change the glass.
- A right result prints `353580 px touched, 4.26% of the picture (33 px at the sides, 26 at top and bottom); under a white sea 0.250 at most, to
  the room 0.0119`, then `portal.npz 35 MB`.
- Without `--out <folder>` it writes into the workspace, and stops if the deployment has no `host.aquarium_workspace`.
- Checked: today's code with r4's `light.npy` gives exactly this file. The Cycles half was **not** rendered a second time, and
  another card may differ in the last digits, so don't expect the same checksum from a fresh render.
- `--gpu` turns on **every** CUDA card. On PC22, choose one that is not driving a live screen:
  `CUDA_VISIBLE_DEVICES=<n>`. Whether Blender 5.3.1 renders on the P4000 is not known. Without `--gpu` it uses the CPU (3 threads; not timed at 1024).
- The laptop logged `OptiX initialization failed ... 7804` and `HIPEW initialization failed`. Both are harmless: it renders with CUDA.

The layers are read each time the scene starts. A change to `portal.py` needs a restart of stream.

## What is done, and how we know

"Measured" is from PNGs made by the real GPU code over still pictures, on the laptop. Colours are 0-255, R/G/B. "noon" is a bright reef
still; "dusk" is the same still darkened to about a tenth.

A critic (a separate agent, stills only) judged it twice; both verdicts were "close". After the second, these were changed. **No critic has
seen r4**; the last column is this handover's reading of the numbers and pictures.

| The second critic's point | Before | r4 | Met? |
|---|---|---|---|
| Sill (bottom) should be 1.5-2 times the head (top) in linear light | 0.96 | noon 1.95, reef 2.03, side-lit 2.12, dusk 1.62 | Yes. On an older, greener still 2.51 |
| Corner plates flat, need a slow gradient and a cool lift by the roll | 21/18/14 all over | top left, noon: 7/6/4 at the very corner, 16/14/10 at 8 px in, 20/17/13 from 22 px; 18/16/14 just before the lit wall | Gradient yes. The cool lift is barely there |
| At dusk the plates outshone the steel; wanted 11/9/7 to 13/11/8 | 21/18/14 | 9/7/5 to 12/10/7; sill 8/13/17, head 6/8/10 | Yes, at the low end. Still a touch brighter than the head |
| Pale line between sand and the seal | peak 136/120/101 (noon, bottom left arc) | peak 103/90/76 | **Softened, not gone** |
| Seal along the top too black; wanted about 9/8/8 | 5/4/3, 3/3/2 | 12/10/7, 5/4/3, 14/12/9 across it | **Partly.** The edges are lifted, the middle is still 5/4/3 |
| Upper side walls too teal | 16/51/62 (left, y 200) | 23/47/55 | Yes, though slightly brighter |
| A sun shaft over the frame should show on it | steel under the shaft 0.70 of its evenly lit level | 0.80, and twice as bright as the steel to its far left | Better, gentle |
| First impression from the sofa is a tablet's bezel, not a wall with depth | | | **Not judged again.** The sill and head differences were the remedy |
| Flat hard-edged surface glints and a square green coral | | | Not the frame's job: `sea.md`, `look.md` |

Also measured on r4, on the laptop's RTX PRO 1000 (8 GB), GPU nearly idle:

| Frame | GPU time, median | 95th percentile | GPU memory |
|---|---|---|---|
| 3840 x 2160 | 0.45 ms | 0.58 ms | 36.1 MB |
| 2560 x 1440 | 0.28 ms | 0.47 ms | 16.4 MB |
| 1920 x 1080 | 0.25 ms | 0.36 ms | 9.1 MB |

The limits set were 1.0 ms and 250 MB at 4K. CPU cost is 30-90 microseconds a frame. **Measure again on PC22.**

- 4.20% of the noon picture changes, and nothing further than 112 px from the edge.
- Steady: a still picture with +-6 of noise moved the steel by at most 1. In 11 s of made-up cloud, shaft and shadow, the biggest step in one
  frame of the mean steel level was 0.18.
- No crawl found: a reef still slid sideways at 0.33 and 1.3 px a frame for 240 frames each (4 s at 60 fps) changed the rim no more than the bare
  picture, at the left middle and the lower right corner.
- The rim of the glass is darker than the previous version's: 0.60-0.64 of the picture just inside it (it was 0.81-0.83). That is the price of
  softening the pale line. Seen on the right side, y 200-900.
- Tests: 15 of 15 pass with the GPU. On the plain `.venv` 9 pass and 6 are skipped, which is right.
- The real `aquarium.py` drew five frames with it at 2560 x 1440, over its poster, because no screen was live.

## Not done, or not known

- **Never seen** on a television, through the video encoder, or over the moving Unreal reef. Everything above is stills or a sliding still.
- The corners' dark brown has never been judged on the real panels. It is meant to be steel in lamplight; it might read as a masked corner.
- The room's lamp is a guess. It dims with the picture, and does not know what the room's real lights are doing.
- It is made for a 65 inch 16:9 screen seen from 3 m, straight on. On another size the steel is the wrong width in millimetres. From well to
  one side it does not shift as a real one would. A frame more than 2% away from 16:9 gets no window and one log line.
- The seal's uneven laying, and the paint's fine texture, cannot be seen even close up.
- The deep-sea view is meant to show a bathosphere's thick glass (`docs/AQUARIUM_VIEWS.md`). It needs its own layers; there is one file and one look today.
- Kelp forest and any other outdoor view must be added to `OUTDOOR` in `aquarium.py` when it exists.

## Next, in order

1. Copy or make `portal.npz`, and check the checksum or the printed line above.
2. Run the tests (commands below). Right: `15 passed`.
3. Show the reef on a real screen and look from the sofa, by day and with the room dark. Right: you feel you are behind a window before you
   notice a frame; no brown triangles, no black outline, no shimmer along the rim when fish pass. The `window` setting at 0 and 1 compares them.
4. If something is off, change as little as possible:

| What you see | Change | Then |
|---|---|---|
| Corners too bright or too warm in a dark room | `ROOM`, or `LOW` / `HALF` in `portal.py` | restart stream |
| All the steel too bright, too dark or too blue | `SEA`, `CHROMA` in `portal.py` | restart stream |
| A bright line where glass meets sand; or the glass too dark at its rim | `DIES`, `LEFT` in `make_portal.py`; `GLINT` in `portal.py` | `--glass-only` for the first two (needs `light.npy`) |
| Sill and head too alike, or too different | `DOWN` in `make_portal.py` | the full render |
| The seal | `SEAL`, `COVE`, and the bead in `seal()` | the full render: it moves the glass too |

`--spp 256` is enough for trying things.

## The checks

In `wip/portal/`, small scripts, all run on the laptop at handover. `_back.py` says which stills they need. They run from the repo root in the stream venv:

```
export SM_DEPLOYMENT=finsbury PORTAL_NOON=<a 4K reef still.png>       # any from: aquarium.tools.unreal_server render
PY=~/.venvs/sm-stream/bin/python; D=aquarium/handover/wip/portal; L=<workspace>/assets/portal
$PY $D/comp.py $L /tmp/portal           # the frame over stills: full size, as from 3 m (_3m), corners, zooms
$PY $D/levels.py /tmp/portal            # the numbers in the table above
$PY $D/bench.py $L                      # time, memory, steadiness
$PY $D/follow.py $L /tmp/portal/follow.png
$PY $D/pan.py $L /tmp/portal/pan.png
$PY $D/room.py /tmp/portal/room.png /tmp/portal/noon_3m.png /tmp/portal/dusk_3m.png
$PY $D/scene.py /tmp/portal/scene.png
SM_GPU_TESTS=1 SM_TEST_GPU=0 $PY $D/gpu_tests.py -q stream_service/tests/test_portal.py
.venv/bin/python -m pytest -q stream_service/tests/test_portal.py     # without a GPU
```

They use GPU 0. The levels depend on the still, so with another one expect the same ratios roughly, not the same codes. The laptop's noon still is
`renders/unreal/f2/0000.png` in the workspace, and `renders/compare/unreal_4k.png` is the greener one; `renders/` is not among the folders PC22 is told to copy.
The laptop's "reef" still was no longer found in the workspace.

## Tried and rejected

- **A glowing corner** (first version): the corner was one sweep turned away from the sea, so only a band by the seal was lit, like neon. It is
  now a real section: flat plate, 5 mm roll, straight wall, cove, seal.
- **Glass rendered in Cycles:** noisy. It is traced in numpy.
- **A mirror inside the pane's side:** made hairlines and dotted pixels. Removed.
- **A room light that never dims:** four brown triangles floated at the corners at dusk.
- **A strong downward sea** (`DOWN` 1.5): the sill came out 3.3 times the head and the whole frame too bright. 0.7 gave 1.56, 0.95 gives 1.95.
- **Killing the rim's light early and hard** (`DIES, LEFT = 0.45, 0.12` with a wider seal, 1.1 mm): the seal read too wide. Now 0.45, 0.20 and 1.0 mm.
- **A coarser grid** (6 x 4, sea 600 mm behind the pane): a narrow shaft hardly showed on the steel. Now 9 x 4 at 420 mm.
- **A wider frame, bolts, more detail:** both critics and the brief say no.

## Two things in the record to ignore

- Earlier reports give `make_portal --gpu --spp 2048` as the command. That was the previous frame, with the previous code.
- Earlier reports say the lamp does not dim and quote 27.6 MB. Both were true of the previous frame only.

## Files

`aquarium/tools/make_portal.py`, `stream_service/plugins/_lib/portal.py`, `stream_service/tests/test_portal.py`, `aquarium/handover/wip/portal/`, and
`assets/portal/` in the workspace.
