**27 Dec: the aquarium's HDR is sent at 4K (`--sent-hdr 3840x2160`), live on both TVs.** 1:1 crops of what the TVs play: eyes, gills and edges are there that 1440 lines smear.
Both TVs show 60 of 60 frames, 67 Mbit/s in all, the TVs' chip 54 % drawing and 42 % decoding. The pass (`SMRgbToP010.usf`) reads each pixel once a block now, same picture.
The first minute after a start can drop a few frames (57.6 fps once). The "to measure" list below is done.

**26 Dec: `scenes-sharp.patch` is applied and committed.** `draw_size.py` (how large each scene can be drawn in its time; belongs in `stream_service/tools/`) is parked
until each TV has its own card for the aquarium: that changes what there is room for (owner, 26 Dec). Nothing reads its results yet.

# Sharp 4K on the glass, whatever size a picture is drawn at (25 Dec 2026)

**`aquarium-4k-hdr.patch` goes on after `../one-engine-per-card/service.patch`** (25 Dec). With one engine a card, a TV alone on its card is drawn at 4K by
the engine itself; this patch is then for two windows on one card, and for a card that cannot draw 4K in time.

The owner, 25 Dec: what reaches the screens is always sharp 4K, "irrespective of what res the stuff can actually be computed in".
**The rule: the last thing on a graphics card that touches a picture brings it to 3840 x 2160, with one filter. Nothing after it may scale**
(Chrome on the TVs' PC only stretches, and that PC is too small to do better for two 4K screens).

| Route | Drawn at | Brought to 4K by | State |
|---|---|---|---|
| Art, stills and clips | mostly 4K | not needed | fine |
| Aquarium in SDR | 720 or 1440 lines | `plugins/sources/aquarium.py`, cubic and sharpening | fine since before |
| Aquarium in HDR, sent on as it is | 720 or 1440 lines | nobody: 2560 x 1440 goes to the TV | `aquarium-4k-hdr.patch` |
| The other scenes (481 of 495 below 4K, most at half) | 25 to 75 % | `_lib/upsample.py` and four copies of it: bilinear, soft | `scenes-sharp.patch` |

**The filter**: Catmull-Rom, plus 0.6 of what it has over a cubic B-spline, held to 12 % past the four pixels around. Chosen on seven 4K stills halved and brought back:
SSIM 0.968 at twice the size, 0.985 at 1.5; bilinear 0.950 and 0.976; FSR 1 0.964 and 0.981.

## aquarium-4k-hdr.patch: applied 26 Dec, switched off
**The TVs' PC has room for it (26 Dec, 21:08, Linux 6.17, off screen, the ocean at 30 Mbit/s):** one 4K stream costs its chip 22 to 23 % drawing and 24 % decoding,
one at 1440 lines 20 % and 16 %. Both shown at 56 to 59 a second there. Still open: the engine's side, on both cards.
Built, and run once on the P4000 with HDR at 1440 lines: the picture is right. **Sent at 4K it has never run** (the driver stalled first: `../one-engine-per-card/README.md`).
The measurements below still stand between it and `--sent-hdr 3840x2160`.
- `view_open` takes `sent_w`, `sent_h` (HDR views only) and `preset`; the pass to P010 scales up and sharpens. Without the fields all is as before.
- Service: `--sent-hdr 3840x2160` switches it on, `--preset-hdr N` picks NVENC's preset (default 4). Neither is set in finsbury's `sm-aquarium.env`: add the first after the tests below.
- `aquarium_feed.py`, `aquarium_hdr.py`: the SDR copy of a 4K HDR stream stays at 1440 lines, or its 22 frames would take 150 MB more a screen.
- Run without a card: service tests (37), feed and direct tests (66). The shader compiles (26 Dec). The kernel in `aquarium_hdr.py` has not been run on a 4K stream.

To measure before it goes live, two windows on the RTX 4060:
1. **4K at 40 Mbit/s a window against 1440 lines at 40 stretched by Chrome.** 40 is all the powerline carries. If 4K blotches, try 3200 x 1800 (`--sent-hdr`) before giving up.
2. The encoder: one NVENC, two 4K windows at about 50 a second leave 10 ms a picture. The P4000 took 12.2 at preset 4; lower `--preset-hdr` if the 4060 is late.
3. Memory: the 4060 had about 420 MB free on 25 Dec.

## scenes-sharp.patch: not applied
Plug-ins load themselves into the running renderer when saved, so apply it only after:
1. `test_upsample.py.txt` (to `stream_service/tests/test_upsample.py`) with `SM_GPU_TESTS=1`, on the P4000.
2. Its cost. Measured once, card busy, worst case (noise): 2.95 ms a 4K frame on the P4000 against 0.62 for bilinear; flat parts now take a short way, not timed.
   A scene fitted to its budget by calibration may need a slightly smaller `fit_scale`.
3. `bench.py` on real scenes against true 4K (sharpness, and flicker, which sharpening can raise).
