# The reef: SDR contrast and HDR headroom together (25 Dec, 04:45 to 06:00)

The ask (the reef's lead, on the first run's proposal in `README.md`): keep the SDR gains, but keep the sun patches at about 2.5 to 3 times SDR white
for HDR. Either contrast from darker shadows and water at today's exposure (route a), or the lower exposure plus more light where it is bright (route b).
This note is the reef's part. **Nothing here is live.** Nothing was saved or published.

## The answer

- **Route a, and the reef's exposure goes back to 0.** The water gets its depth from its own light instead: the reef's veil (the water's glow from all
  round, which is also the far wall and the surface's mirror) at 0.6 of today's. Everything else in the proposal stays: fill 0.30 with sand below,
  sun bounce 0.5, bloom threshold 1, local exposure detail 1.5.
- **HDR:** the sun patches on the sand peak at **2.95x** SDR white (5x5 blur 2.80x, p99.9 of the sand band 2.02x). Today: 2.88 / 2.77 / 2.02.
  The first run's proposal (-0.25): 2.70 / 2.54 / 1.76.
- **SDR:** whole window **8.11 / 1.12 / 0.0026** (1-99 stops / local / darkest 1%). The first run's proposal gives 8.01 / 1.10 / 0.0027 on the same frame. Today: 6.53 / 0.87 / 0.0081.
  It meets the platform check. The water half (top) is 2.38 / 0.33 / 0.074 against the proposal's 2.40 / 0.33 / 0.078, so it misses the check, as before.
- **By eye it is the best of the five tried.** The water is as deep a blue as the proposal's (middle sRGB 0,124,171 against 0,119,170). The coral is brighter and keeps
  its colour, with the same modelled shade. The shafts read more against the darker water. The sand is as bright as today's.
- **No `Film*` change.** Nothing goes to `grade.py`.
- **The first run's -0.25 already kept the reef in range** (2.70x peak, 2.54x blur). The clash is in the scenes at the shared -0.75, not here.
  Route a gives back the last 0.1 to 0.25 stop, and the coral looks better for it.

## How headroom was measured

- **The lead's figure, reproduced.** Frame 785 of the lead's open-ocean clip (`renders/unreal/hdr_film`, the clip's brightest frame in `ocean.json`), through `grade.py`'s
  own `Grade()` (white 203, peak 1000, knee 0.6): **581.6 nits = 2.87x white**, the brightest pixel's MaxRGB in display light. The same as the lead's 582.
  On that frame the 5x5 blur gives 2.84x and p99.9 gives 2.31x. Over the clip's 840 frames the per-frame peak has a median of 450 nits (2.2x).
  So "2.9x" is the peak of a clip. A single still gives one frame's peak.
- Statistics used here, all as MaxRGB display light / 203 nits: the brightest pixel (the lead's statistic), the brightest 5x5 box mean (no lone glint),
  and the 99.9th percentile of a band. Bands: surface 0-30% down, reef 55-86%, sand 86-100%.
- **On the reef, the bright parts are the sand's sun patches, not the surface.** The brightest point is at the bottom edge (x 1827, y 1423) in every still.
  The surface's shards are white in SDR but only 1.14x in HDR today (p99.9 0.92x). They never had HDR headroom.
- SDR figures: `aquarium/tools/look_contrast.measure_array` on the SDR picture made from the same EXR with the engine's curve (`look_tone_sweep`'s copy).
  Every row below uses that method, so the rows compare. This method gives the proposal 8.01; the README's 8.11 came from shifting the -0.75 EXR offline.

## The stills

All in one queue job, `25-051635-reef` (P4000, after the fishing boat's wash material, job `25-050038-reef`), reef `--t 40`, 2560x1440, half the lines,
quality laptop. Each still is a scene-linear EXR: `C:\Users\Greg\sm-aquarium\renders\unreal\hdrreef2_<name>_x\0000.exr`.
Light changed in memory by the light part's `light_try.py` and put back at the end of the job. Post values and the MPC were put into the PIE world
by a copy of `look_tone_hook.py` that also sets `MPC_Aquarium` (scratch `look-hdr/reef/hook_mpc.py`). In the editor the plug-in's subsystem never runs,
so the MPC holds what the hook gives it. The hook read it back each time (Sky.w 1 -> 0.6, Caustics 1 -> 1.5, Sun.w 1 -> 3).

| still | what | bias | sand peak / blur5 / p99.9 (x white) | sand over white | surface peak / p99.9 | SDR whole | SDR water half | middle sRGB |
|---|---|---|---|---|---|---|---|---|
| today | as live | 0 | 2.88 / 2.77 / 2.02 | 4.2% | 1.14 / 0.92 | 6.53 / 0.87 / 0.0081 | 1.57 / 0.21 / 0.164 | 37,151,195 |
| P | the first run's proposal | -0.25 | 2.69 / 2.54 / 1.76 | 2.2% | 1.00 / 0.81 | 8.01 / 1.10 / 0.0027 | 2.40 / 0.33 / 0.078 | 0,119,170 |
| P, offline | the tone part's exposure | -0.5 | 2.44 / 2.27 / 1.52 | 1.2% | 0.89 / 0.74 | 8.32 / 1.14 / 0.0020 | 2.56 / 0.35 / 0.060 | 0,106,157 |
| **a1** | **P's light, veil x0.6 (MPC Sky.w 0.6)** | **0** | **2.95 / 2.80 / 2.02** | **3.6%** | **0.83 / 0.71** | **8.11 / 1.12 / 0.0026** | **2.38 / 0.33 / 0.074** | **0,124,171** |
| a1, offline | | -0.1 | 2.85 / 2.69 / 1.92 | 3.0% | 0.80 / 0.69 | 8.25 / 1.14 / 0.0023 | 2.44 / 0.34 / 0.067 | 0,119,166 |
| a2 | P's light, veil x0.75 | 0 | 2.95 / 2.80 / 2.02 | 3.6% | 0.94 / 0.78 | 7.95 / 1.10 / 0.0029 | 2.25 / 0.32 / 0.087 | 0,126,175 |
| b1 | P + caustics 1.5 | -0.25 | 2.80 / 2.71 / 2.09 | 3.7% | 1.01 / 0.81 | 8.09 / 1.10 / 0.0026 | 2.41 / 0.33 / 0.078 | 0,119,170 |
| b1, offline | | -0.5 | 2.54 / 2.44 / 1.83 | 2.5% | 0.89 / 0.74 | 8.49 / 1.14 / 0.0019 | 2.56 / 0.36 / 0.060 | 0,106,157 |
| b2 | P + the sun's disc x3 (MPC Sun.w 3) | -0.25 | 2.70 / 2.54 / 1.76 | 2.2% | 1.02 / 0.81 | 8.01 / 1.10 / 0.0027 | 2.41 / 0.33 / 0.078 | 0,119,170 |
| b3 | b1 + b2 | -0.25 | 2.80 / 2.71 / 2.09 | 3.7% | 1.02 / 0.81 | 8.09 / 1.10 / 0.0026 | 2.42 / 0.33 / 0.078 | 0,119,170 |

"Offline" = the same EXR times 2^shift (manual exposure is a plain gain). Checked: the engine's P at -0.25 against the first run's -0.75 EXR shifted to -0.25,
sand 2.70 / 2.54 / 1.76 against 2.69 / 2.53 / 1.77. Today's still here against the tone part's `look_tone_reef_e0`: within 0.03x and 0.01 stop.

By eye (sheets in scratch: `look-hdr/reef/sheet_sdr.jpg`, `sheet_hdr.jpg` (HDR two stops down), `crop_surface.jpg`, `crop_sand.jpg`, `crop_coral.jpg`):
- **a1:** described above. The surface's mirror is a little darker and its shards a little greyer than the proposal's. That reads as clearer water, not as a fault.
- **a2 (veil x0.75):** halfway. The water is lighter than the proposal's (middle 0,126,175; the water half 2.25 stops). Not enough.
- **b1 (caustics 1.5):** the sand gets heavy dark blotches rather than a net of light. It looks worked-up, so it is dropped. 1.25 was not tried.
- **b2 (sun disc x3):** no change at all. From this camera the sun's own glint is not in the surface's window. There is nothing to raise there.
- **Route b in general:** the only bright thing in the reef that route b can raise is the sand's caustics, and raising them looked worse. The surface's
  window light (the `SKY` constant) could not be raised on its own in memory: its only live lever, Sky.w, also raises the veil. Not measured.

## The change, against the first run's patches (for the combine stage)

The reef's lines in `look-real-platform.patch` change as follows. The rest of that patch stays as it is.

| file | in the first run's patch | instead |
|---|---|---|
| `aquarium/unreal/Python/aq_level.py` | `REEF_EXPOSURE = -0.25` | `REEF_EXPOSURE = 0.0` (still needed: the shared default is -0.75) |
| `aquarium/scene/day.yaml` | `built: exposure.bias: -0.25` | **no change**: stays 0.0. `sky.intensity: 0.30` stays |
| `aquarium/unreal/Python/aq_materials.py` | (none) | `LOOK`: `VEIL_TOP` (0.0156, 0.120, 0.252), `VEIL_MID` (0.0078, 0.0312, 0.111), `VEIL_LOW` (0.0042, 0.0168, 0.066), `SKY` 1.02 (each 0.6 of today's) |

```diff
-    "VEIL_TOP": (0.026, 0.200, 0.42), "VEIL_MID": (0.013, 0.052, 0.185), "VEIL_LOW": (0.007, 0.028, 0.110),
+    "VEIL_TOP": (0.0156, 0.120, 0.252), "VEIL_MID": (0.0078, 0.0312, 0.111), "VEIL_LOW": (0.0042, 0.0168, 0.066),   # 0.6 of 24 Dec: the depth from the water's light, not the exposure (look/hdr-reef.md)
...
-    "SKY": 1.7, "REEF_LIGHT": 0.9,
+    "SKY": 1.02, "REEF_LIGHT": 0.9,                                   # 0.6 of 1.7, with the veil (look/hdr-reef.md)
```

- `LOOK` is the reef's alone. The veil (`aq.hlsl`) reaches the reef's water volume, its backdrop, the surface's mirror and the reef fishes' room light.
  `SKY` is read only by `surface.hlsl` (the reef's surface and the boat's close sea). The open-water family and the big tank have their own.
- This is a material change: the reef's materials need building again (the lead), then the level. **The constants themselves were not tried**: the still
  used the MPC's Sky.w 0.6. That also took 0.6 off the snow's sky share (35% of its light), the boat's wash and the fishes' top sheen, which the constants
  do not. These are small and were not measured apart.
- **Untried, possibly better for HDR:** veil x0.6 with `SKY` left at 1.7. The shards would then likely stay at today's 1.14x against darker water (clearer
  water does not dim the sky through the window). Not measured, because there is no in-memory lever for it.
- **Nights:** the exposure no longer changes, so the night rows keep their exposure. But the veil is 0.6 at every hour, so night water is about 0.74 stop
  darker where it is the veil's light. To keep tonight's night water, multiply the night rows' `water` by 1.67 (hours 0.0, 4.4, 19.6, 20.6; 5.4 and 18.6 in part).
  That is a guess and **not measured**; the reef's lead decides.

## Not measured

- A moving picture, HEVC, the TVs.
- The reef's second window; nights and dawn/dusk.
- The veil and `SKY` as built constants (the MPC stood in for them); the veil without `SKY`; caustics 1.25.
- The other scenes (their parts' notes).

## How to repeat

Scratch, `/tmp/claude-1000/s/881950641706/scratchpad/look-hdr/reef/`: `add_jobs.py` (the queue job), `hook_mpc.py` (the hook with the MPC), `hm.py`
(headroom and SDR figures from an EXR with `grade.py`'s mapping: `aquarium/tools/builder_cpu.sh python hm.py EXR_DIR[:frame] NAME --bias=0,-0.25 --png OUT`),
`show.py`, `m2_*.jsonl` (the numbers above). The first job, `25-050257-reef`, set no MPC (the hook named the wrong Python class) and was made again.
