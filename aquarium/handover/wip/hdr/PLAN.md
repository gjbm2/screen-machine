# HDR live, from Unreal to the TV page

25 Dec 2026. The plan as written before any of it was built; the part "Built" comes first. "Read" = read in the source; "worked out" = arithmetic on sizes or on
published measurements; "assumed" = nobody has tried it. How the recorded clips beside this are made: the first lines of `record.py`, `film.py`, `grade.py`, `encode.py`.

## Built (25 Dec, morning): way 3, off everywhere
How it works and its words on the wire: `docs/AQUARIUM.md`, "HDR". All of it is in the repo, the plug-in since 4b83694c3, and that is built in the shared
project (25 Dec 09:03), not published. The plug-in as it was live before: `<workspace>/unreal/plugin-before-hdr/`. To switch it on: publish, restart, and `"hdr": true` in one screen's `live` block.
A level with its tone curve off (the jellies) is never drawn in HDR: its record says `hdr: false`; and the pass itself keeps to the view's `ToneCurveAmount`, so it is not tone-mapped twice either.
Nor is the cichlid tank, for now: its level leaves the engine's blue correction and expand gamut on, which our pass does not have, so its colours would be others. Turn both off there (as `aq_level.post` does) and its `hdr: false` can go.
The reef is not asked for in HDR while its window's edge is drawn (`want_hdr` in `plugins/sources/aquarium.py`): it would only be turned back to SDR, and beside an SDR window that costs pictures (below).

It differs from the plan in this: the scene goes on decoding and turns each picture back to SDR, so there is always one to draw on. That costs the decode that way 3 was to save, and buys a change
of route in any frame, with no black. SDR to HDR is a change inside the running stream (`changeType`), not a new session.

**Measured** (P4000, open ocean; `live_check.py`, `aquarium/tools/private_engine.py`, `aquarium/tools/hdr_replay.py`):
| | |
|---|---|
| Beside an SDR window of the same frames | at a high rate (190 Mbit/s, 1080 lines) mid-tones within 0.2 % and the same colours by eye; at 40 (26 sent, 1440 lines) average light within 0.5 %, mid-tones within 0.7 %; peaks 454 to 539 nits, 0.3 to 0.4 % of a frame over white |
| The new look of 08:12 (1440 lines, 80 Mbit/s asked for) | peaks 513 to 554 nits, 0.1 to 0.4 % of a frame over white; mid-tones 1 % darker by mean, 0.5 % by median |
| An SDR window, original plug-in and patched | the stream's headers the same to the byte; a still differs as much as two stills of one build do (68 and 70 % of pixels equal, 99 % within 1 code) |
| One window SDR, HDR, SDR in a running engine | each a good stream; the new encoder opens in 0.1 s |
| 4K, SDR / HDR in turns, twice | card 16.3, 15.9 / 16.6, 17.4 ms; encoder 8.0, 8.2 / 12.2, 12.5 ms (preset P4 instead of P1); memory 2.68 / 2.83 GB |
| Two HDR windows, 1080 lines, one family | work; 42 pictures a second each |
| Decode with the way back to SDR | 5.0 ms a picture at 1440 lines, SDR alone 5.4; 0.5 to 0.9 of an 8 bit code from the engine's own SDR on average |
| Replay through the real renderer and encoder | three changes to HDR and three back, 501 samples with no gap and no overlap, every stretch plays; at 12 a second, for the queue's processor cores are full |
| Rate at 4K | colours beside a 458 Mbit/s original, 99 % of them within 0.117 at 40, 0.106 at 60, 0.099 at 80, 0.080 at 120 Mbit/s; by eye blotched at 40, slightly at 80 |

**The shared build beside the live slot (Live_b, 25 Dec 09:00), HDR off**, P4000, both Lab windows, the same recorded animals, the reef with the boat starting its engine (`moment.py`, `private_engine --play`;
old plug-in, new, old again). In all five scenes the stream's headers are the same to the byte, and the new plug-in's still is no further from an old one than two old ones are from each other:
| | average difference old to new, in 8 bit codes | old to old | average light old / new |
|---|---|---|---|
| reef, both windows | 0.80, 1.18 | 2.76, 2.64 | 83.05 / 83.00, 104.91 / 104.85 |
| open ocean | 3.98, 1.26 | 5.28, 2.12 | 56.68 / 56.70, 67.18 / 67.18 |
| big tank (one window) | 0.70 | 0.85 | 82.93 / 82.93 |
| jellies | 0.12, 0.12 | 0.12, 0.12 | 23.72 / 23.72, 25.16 / 25.16 |
| cichlid | 1.22, 1.23 | 1.40, 1.25 | 47.45 / 47.44, 47.43 / 47.42 |

Card time a picture is within 1.3 % of the old plug-in's in every scene. Memory is the same in four; the reef's one new run showed 3676 MB against 3544 in both old ones (not looked into).

**HDR on, the other scenes** beside an SDR window of the same frames:
| | peak, nits | of the picture over white | mid-tones to SDR's, by mean |
|---|---|---|---|
| big tank | 533 to 549 | 1.7 to 2.2 % | +0.7 to +0.8 % |
| open ocean, its look of 09:00 | 483 to 618 | 1.0 to 5.1 % | -0.1 to -0.6 % |
| reef (its edge is stream_service's, so not in this) | 466 to 520 | 0.4 to 0.5 % | +0.5 to +0.6 % |
| jellies, HDR forced on them | 264 to 267, thread ends only | 0.03 % | -0.4 % |

By eye only the lit surface opens, and in the reef the sun's ripples on the sand; animals and water are SDR's; the jellies are as they are today. Nothing broke that open ocean had not shown, but for the cichlid's colours (above).

**One window in HDR and one in SDR costs pictures.** Two windows are drawn as one family (`sm.OneFamily`), and only alike ones can share it. Cichlid tank, 720 lines, in turns, twice: both SDR 56.9, 57.4
pictures a second; one of each 49.8, 50.5 (the render thread 13.2 ms instead of 8.9); both HDR 55.0, 55.9. So turn both TVs over together, or accept that both drop by an eighth.

The encoder ignores a finer step for the colours (`pps_cb_qp_offset` stays 0 on the P4000), so rate is all there is. The TVs' PC is on powerline, 170 to 190 Mbit/s for both TVs: hence 80 for all HDR windows together.

**With a wire** (not to be had now: the infrastructure notes call a cable to the drawing room impossible): the kiosk's port is a gigabit one, some 900 Mbit/s of use against 188 over the mains, so the
rate would be a matter of the picture alone. `--bitrate-hdr-mbps 240` gives each of two windows the 120 at which 99 % of the colours are within 0.080, and a single one 240. What would then be the limit is
the kiosk's decoder, which has been given no more than today's rates (not tried above them). The same holds for a faster powerline pair or Wi-Fi: only this one number changes.

**The window's edge** keeps the reef in SDR. It is on by default: the preset sets no `window`, and `Aquarium`'s own default is 1.0. To have it in HDR the engine must draw it, for a picture that is sent on untouched
passes nobody else. That is `_lib/portal.py`'s four kernels as compute passes on the HDR view's target, before `SMAddP010Pass`: PQ to light, the same sums (they are in linear light already, 1 = white, and need
only lose their clamp at 1), light to PQ. They touch 4.3 % of the picture; the layers are 33 MB on the card at 4K; the eased light of 36 patches is kept from frame to frame, a set for each view. Files: a new
`SMPortal.cpp/.usf` (some 250 lines, most of them a translation), `portal.npz` written once more as a plain file the plug-in can read, `view_open`'s `edge` and an op for the slider and the fade-in, a word in the
hello line that the edge is in the picture, and in stream_service `direct_ready` and the draw step going by that word (the way back to SDR must not draw it twice). The room's brightness has to reach the edge
too: `view_gain` acts before it. Card time well under 1 ms (assumed: a twentieth of the pixels). The alternative, blending it in stream_service, means a decode, a P010 kernel and a second Main10 encode a
picture (5 + 12 ms on the P4000, measured) and a second loss; it is worth that only when other things are to lie over HDR as well. Without any work: `window: 0` shows the reef in HDR with no edge.

**Not tried:** a scene's change of map in a running engine with an HDR window open; the RTX 4060, which draws the live scenes; `changeType` in the kiosk's Chrome; 80 Mbit/s over the powerline for hours; 60 a second through the replay.

## Step 0: a screen that shows it
The TVs are driven by the kiosk (an N95 PC; from our notes: sway 1.9, Chrome 136), and that desktop has **no HDR output**. Chrome there turns any PQ
video, clip or live, into SDR, so on the TVs of today every route below looks like SDR. Needed first: sway 1.12 or later (its release notes give HDR10
with the Vulkan renderer), a Chrome that hands HDR video to Wayland, the TV's input with Input Signal Plus on, and 10 bit over the N95's HDMI: at 4K60 that
fits only as 4:2:0 (worked out; not tried). A quicker first look: `hdr.html` on a Windows PC with an HDR display, or the clips in the TV's own player from USB.

## Unreal (the same for every route)
**Where the HDR picture is taken.** After the engine's tonemap pass has done exposure, bloom, local exposure, grading and sharpening, but with its film
curve left out, and before FXAA:
1. `SMView.cpp`, line 73: for an HDR view `SceneCaptureSource = SCS_FinalColorHDR` instead of `SCS_FinalColorLDR`. The engine then selects
   `HDR_LinearNoToneCurve` (`PostProcessTonemap.cpp`, `GetTonemapperOutputDeviceParameters`): scene-linear, not clamped, in a float texture.
2. A scene view extension of ours, subscribed after `EPostProcessingPass::Tonemap`, draws one pass: the engine's SDR film curve, times a light gain that is 1 below the knee
   (as `rows` in `grade.py`), Rec.709 to BT.2020, PQ;
   luma in alpha, since FXAA reads it there. FXAA then works on a signal like the eye's; on linear light with values of 50 it would leave
   bright edges jagged. The target stays `PF_A2B10G10R10` (line 46), now with PQ codes. (Read; that FXAA is good on PQ is assumed.)
3. `SMConvert.cpp`, `SMRgbToNv12.usf`: BT.2020 matrix, `PF_R16` and `PF_R16G16` (P010), dither of half a 10 bit code.
4. `SMEncoder.cpp`: `DXGI_FORMAT_P010`, `NV_ENC_BUFFER_FORMAT_YUV420_10BIT`, Main10 profile, `pixelBitDepthMinus8 = 2`, colour 9/16/9 in the VUI, mastering
   and light-level data on each key frame. The hello line says `p010, bt2020-pq`; `service/link.py:166` and `service/hub.py:179` must let that through.

Do not use the engine's own ST2084 output: with the film curve it applies its own "automatic HDR" stretch, and the mid-tones would no longer be those of SDR (read).

**Tone settings shared with SDR, one value for both:** exposure bias, bloom, all colour grading, local exposure and contrast, sharpening, blue
correction, expand gamut, and the film curve's slope, toe, shoulder, black clip and white clip. **HDR's own, three numbers:** SDR white in nits (203), the peak (1000),
and the knee (0.6 of white in display light): below the knee the HDR curve *is* the SDR curve; above it, where SDR squeezes, it opens. So a look tuned in SDR
carries over. The colour is the SDR picture's own, only its light is raised:
opened channel by channel, the white patches of the surface turned aqua (seen in the trial frames). Two consequences for the tone and local-contrast trial (`platform/look/`): its pass must sit before the tonemapper and not clamp at 1; and a change of a `Film*`
value, blue correction or expand gamut must reach our pass. Live it reads them from the view's own post-process settings, so there is one copy; only `grade.py` has them written out.
State of that trial (`platform/look/tone.md`, `local.md`, 25 Dec; proposed, not live): the film curve is unchanged, and its settings act before the curve, so both carry over. But its exposure of -0.75 also
takes 0.75 stop off the highlights: by its own figures the open ocean's brightest point is then 1.2 to 1.4 times SDR white, against 2.9 in our clip (today's exposure). With it, HDR has little left to show unless the surface's own light is raised.

Cost: the extra pass and 16 bit planes, about 0.2 to 0.4 ms at 1440 lines (assumed, from the size of the work: one full-screen pass); encoder textures 11 MB
a frame instead of 5.5, three a view, so +17 MB a view (worked out). NVENC Main10 is a hardware mode of both cards; its speed next to Main is not measured.
The capture source belongs to the view family, and two windows may share one family and target today: while one window is HDR and the other SDR they need a family and a target each (read; its cost is not measured).

What there is to win in the open ocean (measured, 840 frames): the scene's own light reaches 2.4 to 6.3 before the curve, frame by frame, in the sun patches of the surface; SDR puts
all of 1 and up into its top quarter. Placed as above the clip peaks at 582 nits, with 0.2 to 5.6 % of a frame over SDR white. A trap met on the way: ffmpeg cuts EXR at 1.0 in any pixel format conversion; read it as `gbrapf32le`.

## Through stream_service: three ways
| | 1. Real float compositor | 2. Packed 10:10:10:2 | 3. The aquarium's own HEVC straight to the page |
|---|---|---|---|
| What | every frame half float, linear or PQ | `uchar4` becomes one 32 bit word of PQ | the service's Main10 pictures are wrapped in fMP4 and sent, nothing decoded |
| Files | `gpu.py`, `renderer.py`, `layers.py`, `hud.py`, `lyric_band.py`, `encode/nvenc.py`, `profiles.py`, `encode/fmp4.py`, and **221 plug-ins** (97 sources, 83 effects, 41 transitions name `uchar4`) | the same, and every kernel unpacks and packs | `aquarium_feed.py` (hand on the raw pictures), `renderer.py`/`sessions.py` (a session with no compositor), `profiles.py` (codes 9/16/9), `encode/fmp4.py` (`mdcv`, `clli`), `bitstream.py` (10 bit in the SPS rewriter), page `caps.ts` |
| Card time | now 5.7 ms (4060) and 4.5 ms (P4000) for a 4K frame (README); expect 1.3 to 2 times that (assumed, twice the bytes) | about as now plus unpacking (assumed) | **less than now**: no decode, blend or second encode |
| Memory | 4K frame 66 MB instead of 33; 1440 lines 29 instead of 15; decoded aquarium frames 11 instead of 5.5, 22 of them, +121 MB a screen (worked out) | frames as now, the same +121 MB | about -120 MB a screen (the 22 decoded frames go) |
| Breaks | every effect that thinks in 0 to 255; the 4060 usually has under 1 GB free | the same, and alpha has 2 bits: layers and soft masks are lost | whatever needs our pixels, below |

**What breaks in way 3, and the answer.** Crossfades: aquarium to anything else is already through black (`heavy = True`), so the page fades. Effects, HUD, lyric
band: none while passing; when one is asked for, the session goes back to the ordinary SDR route. Light gain (`rt.level`): no pixels to multiply, so send it to
the plug-in, which applies it in the pass of point 2 before PQ. The light mask lies only on the art in the page, so it is untouched. Loading water: the page's fade, or stay SDR
until the aquarium runs. Debanding: not needed at 10 bit. Joining: ask for a key frame (`idr`, exists), as the group of pictures is endless. Pace: samples carry the
engine's own times, since 55 pictures a second no longer become 60 by repetition. Bit rate: the link runs at 120 Mbit/s and the TV's profile at 25; HDR views need a figure
between, about 40 (assumed), and at NVENC's fastest preset that must be looked at. Nothing asks for a lower rate when the network is slow.

**SDR scenes in PQ.** They need a place only if one screen's stream stays HDR throughout. The cheap way is one kernel beside `rgba_to_nv12`: sRGB to linear, times
203 nits, BT.2020, PQ, P010 (`rgba_to_p010`). No plug-in changes: SDR scenes stay `uchar4` and look as today (the artwork pair shows it), at the cost of one kernel's maths
(about +0.5 ms for 4K, assumed). The debanding thresholds and the HUD work on 8 bit codes and need their 10 bit form.

## The TV page: what assumes SDR
- `control/caps.ts` asks only for 8 bit Main (`hvc1.1.6.L153.B0`); add Main10 (`hvc1.2.4.L153.B0`) and `matchMedia("(dynamic-range: high)")`, so that a screen without HDR is never sent PQ.
- `live/MseLivePlayer.ts:318` ends the session when the codec string changes, so SDR to HDR is a new session through black, not a change in the running one. The TV itself may blank for a second or two when its input goes to HDR (assumed).
- Art, karaoke and HUD are page elements in SDR over the video. Chrome places them by the display's SDR white, which must be set near 203 nits or they jump against the video.
- The video needs no filter, opacity fade or canvas on it: each may take it off the direct HDR path (assumed). `ArtMedia` and `MediaDisplay` copy video through a 2D canvas to JPEG: SDR stills only.

## Recommended
1. Step 0 with the recorded clips. If the TV does not show the difference, stop here.
2. **Way 3 for one scene (open ocean) on one Lab screen**, chosen per screen (`"hdr": true` in its `live` block), falling back to today's route whenever anything is laid over it or the page says it has no HDR.
3. Then `rgba_to_p010`, so an HDR screen stays in PQ for all scenes and the plug-ins stay as they are; overlays can be blended over the aquarium's P010 in that last kernel.
4. A float compositor only if another scene should itself be brighter than white. Not way 2: it costs the same rewrite and loses alpha.
