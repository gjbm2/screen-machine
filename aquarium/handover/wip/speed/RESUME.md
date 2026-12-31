# Two windows at 60 fps: what limits them, and the changes to try

24 Dec, 02:35. From code, engine source, old profiles and read-only readings of the live card. Nothing here has been built or run. "est." = not measured.

**Done 24 Dec, 05:55.** Measured on the live card, two windows, a thousand fish, 35 s each, one after the other (fps / render thread ms / card ms): as it was 45.8 / 19.9 / 15.3 and at the end again 49.2 / 19.9 / 15.4; `sm.OneFamily=1`
59.0 / 14.5 / 14.3; no occlusion queries 49.1 / 20.0 / 15.1; and no graph checks 58.0 / 16.5 / 15.5; and changes 3 and 4 59.0 / 16.2 / 15.2; and 5 to 7 58.7 / 16.8 / 14.2; all with one family 60.0 / 12.8 / 13.4.
On since then: one family, no occlusion queries, no graph checks. The picture is the same and does not flicker. Not used, because they lower the quality and are not needed: 3 to 7. The rest of this file is the record.

## What limits it

1. **The render thread mostly waits for the card.** In a two-window profile from 23 Dec 22:46 (P4000) its 93.7 ms were 21.4 ms of work and 72.4 ms waiting on the
   last frame's occlusion queries. `rt_ms` counts that wait. The split on the live card has not been measured.
2. **The 4060 is full, and not only with Unreal.** Windows' own counters, live, two windows, three 10 s readings (3D engine):
   Unreal 50 to 55 %, the desktop (dwm) 10 to 14 %, the stream renderer (WSL, draws devtest-l there) 9 to 12 %, Brave 2 %. `nvidia-smi`: 97 % busy, 7.3 of 8.2 GB used.
   At about 35 fps, 55 % is **about 16 ms of Unreal a frame** (est.). With 22 % going to others, 60 fps leaves it about **13 ms**: roughly 20 % less than now.
   So `gpu_ms` (18 to 41 in those minutes) probably includes waiting for the others.
3. **It is drawn at 50 %, not 66 %** (`--resolution 0.5`; the plug-in uses it as it is), the lowest Unreal's upscaler accepts. Two windows are 11 % fewer pixels than one at 4K yet
   cost more, so much of the cost is per window, whatever its size. There is no lower resolution to fall back on, only a smaller `--size-shared`.

**Will this make 60?** Not shown. Patches 1 and 2 should free the render thread. Patches 3 to 7 add up to about 2 ms of GPU (est.), and about 3 are needed. The rest has to come from
patch 8, from moving other work off the 4060, or from a smaller `--size-shared`.

Live before any change: 02:18, 30 readings: fps 44.2, rt 21.2, gpu 20.6, gt 4.8, encode 6.3. About 02:30, just after a restart: fps 24 to 35. The spread is large, so take every comparison back to back.

## The changes, by expected gain

| Patch | Now -> new | Expected (est.) | How sure |
|---|---|---|---|
| 1 no-occlusion-wait | `r.AllowOcclusionQueries` 1 -> 0 | removes the wait; fps then follows the card | wait: measured on the P4000. Size on the 4060: unknown |
| 8 one-family | a family a window -> one (`sm.OneFamily`, off by default) | 25 to 35 % less render-thread work, 0.5 to 1 ms GPU | direction sure, size not. **In the plug-in and live since 24 Dec, 04:09, switched off; not measured** |
| 2 no-graph-checks | `r.RDG.Validation` 1 -> 0 | 1 to 3 ms of render-thread work | on by default in this build; no pixel changes |
| 7 nanite-1.5 | `r.Nanite.MaxPixelsPerEdge` 1 -> 1.5 | 0.3 to 0.8 ms GPU | look at coral edges first |
| 3 lumen-once-a-frame | `UpdateFactor` 64/128 -> times the windows open | 0.3 to 0.4 ms GPU | source: it runs once per family on one shared cache |
| 5 shadow-rays-4 | `SMRT.RayCountDirectional` 8 -> 4 | 0.4 ms GPU | look at shadow edges on the sand |
| 4 no-translucent-light-grid | `r.TranslucencyLightingVolume` 1 -> 0 | 0.3 ms GPU | no lit see-through material found in our Python; compare a still |
| 6 fog-grid-16 | `GridPixelSize` 12 -> 16 | 0.2 ms GPU | look at the light shafts |

- Alternative to 1 if anything goes missing: `r.NumBufferedOcclusionQueries` 1 -> 3. After 1, the picture may be a frame or two later (est.); three encoder places cap it.
- Use 3 or 8, not both: with one family Lumen already runs once.
- Each patch applies to HEAD (`git apply --check` passes). Together: 5, 6 and 7 touch the same lines, so put the second and third in by hand. The settings need no patch to be measured.

## The three questions

**1. One family for both windows.** Already shared today: the scene update, GPU scene and the distance-field scene. Done twice today and once in one family: Lumen's scene update and
lighting, shadow-map page management, per-family set-up. Still once a window either way: shadow clipmaps, Nanite drawing, Lumen's gather, global distance field, fog, upscaling, exposure, history.
Cost: one target cut in two (the converter takes a corner), one resolution fraction (already equal), 150 to 250 MB more on a nearly full card (est.). Exposure and history stay separate.
Watch for: a flicker when one window misses a frame (it falls back to separate families), and shadow pages running out (2048 for both at once).

**2. Components.** Leave them. Everything that depends on their number is about 0.6 ms of 21.4 (P4000), so merging saves under 0.5 ms. Rock and sand tiles already share one material each;
surface, volume, backdrop and snow already cast no shadow. Not checked: whether every fish mesh is Nanite.

**3. Settings.** Parallel set-up and translation are already on by default; nothing to gain. The rest are in the table.

## Measuring plan

Read each run for 60 s, two minutes after both pictures are up. Record fps, rt_ms, gpu_ms, gt_ms, encode_ms, late (service status), 4060 memory, and per-process 3D % (`Get-Counter "\GPU Engine(*engtype_3D)\Utilization Percentage"`).

**A. Live card, no build** (whoever leads the reef; one restart a step). Add to `AQUARIUM_ARGS`, both Lab screens open, then `python3 aquarium/handover/wip/lead/both.py 30`:
0. as it is
1. `--cvar r.AllowOcclusionQueries=0`
2. step 1 and `--cvar r.RDG.Validation=0`
3. step 2 and `--cvar r.LumenScene.DirectLighting.UpdateFactor=128 --cvar r.LumenScene.Radiosity.UpdateFactor=256 --cvar r.TranslucencyLightingVolume=0`
4. step 3 and `--cvar r.Shadow.Virtual.SMRT.RayCountDirectional=4 --cvar r.VolumetricFog.GridPixelSize=16 --cvar r.Nanite.MaxPixelsPerEdge=1.5`; take a still against step 3
5. step 0 again, to see the drift

If step 1 leaves fps alone but rt_ms falls, the card is the limit: go to 8 and to the other work on the 4060.

**B. P4000, one hold, about 10 minutes** (render-thread numbers carry over; its GPU times do not):
- `EX="--extra=-csvCaptureFrames=600 --extra=-csvGpuStats" bash aquarium/handover/wip/look/two.sh <project> base`, then again with `--extra=-dpcvars=r.AllowOcclusionQueries=0,r.RDG.Validation=0`
  added to `EX`. Compare the sum of `Exclusive/RenderThread/*` without `EventWait*`, and the `EventWait` columns.
- One family, still no build: `python -m aquarium.tools.bench --size 2560x1440 --percent 50 --cvar r.SplitScreenDebug.Enable=1 --cvar r.SplitScreenDebug.LumenScene=0 --cvar r.SplitScreenDebug.MultiViewFamily=1`,
  then with `=0`. The difference is what 8 can give. Build 8 only if it is 3 ms of render thread or more, or 1 ms of GPU.

## Not ours to change, worth asking

Moving devtest-l's stream renderer to the P4000 would free about 10 % of the 4060's 3D time. The P4000 also draws the north TV and had 6.8 of 8.2 GB in use, so its owner has to judge.
