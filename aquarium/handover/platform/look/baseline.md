# Light and tone: the baseline (25 Dec, 01:20 to 02:10)

The owner, 25 Dec, 01:45: "if there is local contrast or hdr opportunity to improve realism across the board we should probably pursue that".
The target (docs/AQUARIUM_PLATFORM.md, "Light and tone: a real black, measured"), on a still of each window: **1st to 99th percentile 3.5 stops or more,
local contrast 0.45 stops or more, darkest 1% under 0.06 linear.** This note is where every live scene stands against it today, before any change.

**The tool:** `python -m aquarium.tools.look_contrast PICTURE[::x0,y0,x1,y1] ... [--json] [--check]` (crop in pixels, or fractions 0 to 1). It gives the
big tank study's own figures to the last digit (`aquarium/tools/tests/test_look_contrast.py`; the study's two engine frames and the two uncropped photographs
also match its table exactly). Local contrast: rms of log2 luminance less a Gaussian blur of it, sigma = picture width / 20 (128 px at 2560). For
8-bit sRGB (SDR) pictures only: an HDR frame (PQ, HLG) or EXR needs its own transfer decoding first, and the tool does not do that yet.

## How the stills were made

Every still came through the shared queue, from the build session on the P4000 (Movie Render Queue). The settings were those the live service uses: `--quality laptop`,
2560x1440 a window, half the lines (`r.ScreenPercentage` 50) for the reef, the big tank and the cichlid, and all of them for the open ocean and the
jellies, each with its exhibit's own `render` (open ocean FXAA and sharpen 0.6; jellies FXAA and no volume fog). Windows are the Lab's two, devtest-l and
devtest-r, from each scene's cameras. **Not the live stream itself**: no HEVC, and the animals are each tool's own pose, not the world of the moment:
- reef: `unreal_server render --t 40`, 1,872 animals, 920 in view. **One window only**, the level's saved camera: the render tool has no choice of screen.
- big tank: `bigtank_still --pose sweep`, the manta alone; the left window has it close at the glass, and the right window has no animal at all.
- open ocean: `level(screen, 'b', many=None)`, the school of 9,000 and the sharks. Cichlid: `level(screen, 'b')`. Jellies: the still's 24 animals.

The stills are at `C:\Users\Greg\sm-aquarium\renders\unreal\look_base_<scene>[_l|_r]\0000.png`
(`/mnt/c/Users/Greg/sm-aquarium/renders/unreal/...` from WSL), and copies sit in `/tmp/claude-1000/s/881950641706/scratchpad/look-real/baseline/stills/`.
Queue jobs `25-012021-big-tank`, `25-012022-{reef,open-ocean,cichlid,jellies}`.

## The table

Photographs: crops of the window only, people and hall off (mine: the study did not record its crops; mine land within 0.2 stops of its figures).
"median" = the whole picture's median linear luminance; "middle" = median sRGB of the band 42 to 58% down; warm = share of pixels between 0.01 linear and
the 95th percentile whose red is a tenth of their green or more; r/g 90 = the 90th percentile of linear red over green on those pixels.

| picture | 1-99 | 5-95 | local | darkest 1% | median | middle sRGB | blue/green | warm | r/g 90 | meets the target |
|---|---|---|---|---|---|---|---|---|---|---|
| Georgia, manta and shafts (whole) | 3.30 | 1.65 | 0.45 | 0.0549 | 0.116 | 28,102,161 | 2.8 | 0.40 | 0.158 | no: range |
| Georgia, guitarfish at the glass (0,0,1600,560) | 3.99 | 3.41 | 0.83 | 0.0390 | 0.124 | 56,105,138 | 2.3 | 0.84 | 0.373 | yes |
| Georgia, whale shark (0,0,1600,960) | 4.60 | 3.57 | 0.58 | 0.0288 | 0.227 | 25,106,121 | 1.5 | 0.31 | 0.164 | yes |
| Georgia, tiger shark, dim corner (whole) | 5.21 | 3.71 | 0.52 | 0.0111 | 0.035 | 14,54,95 | 3.2 | 0.67 | 0.200 | yes |
| Churaumi, whale shark (0,0,1600,740) | 3.16 | 1.37 | 0.44 | 0.0265 | 0.054 | 2,59,135 | 5.3 | 0.03 | 0.030 | no: range, local |
| Churaumi, whale shark and shafts (0,0,1600,1000) | 4.04 | 2.43 | 0.46 | 0.0056 | 0.020 | 1,36,71 | 3.3 | 0.08 | 0.076 | yes |
| *big tank, 24 Dec, before the look work (study)* | *1.33 / 1.61* | *0.91 / 0.96* | *0.19 / 0.21* | *0.165 / 0.133* | *0.25 / 0.24* | *12,141,185* | *1.7* | *0.00* | *0.017* | *no* |
| **reef** (one window) | 6.47 | 4.24 | 0.86 | 0.0084 | 0.244 | 38,151,195 | 1.7 | 0.57 | 0.987 | yes |
| **jellies**, left | 7.29 | 4.60 | 0.97 | 0.0018 | 0.004 | 8,13,32 | 3.8 | 1.00 | 0.428 | yes |
| **jellies**, right | 6.93 | 4.70 | 1.05 | 0.0018 | 0.004 | 7,13,32 | 3.8 | 1.00 | 0.411 | yes |
| **big tank**, left (manta at the glass) | 4.47 | 3.01 | 0.54 | 0.0318 | 0.190 | 33,117,179 | 2.0 | 0.56 | 0.291 | yes |
| **big tank**, right (no animal) | 3.57 | 2.30 | **0.38** | **0.0618** | 0.246 | 23,124,198 | 2.2 | 0.53 | 0.276 | **no: local, darkest** |
| **open ocean**, left | 5.00 | 3.42 | 0.47 | 0.0242 | 0.215 | 0,142,156 | 1.2 | 0.09 | 0.093 | yes |
| **open ocean**, right | 5.05 | 3.45 | 0.51 | 0.0241 | 0.212 | 0,144,157 | 1.2 | 0.04 | 0.046 | yes |
| **cichlid**, left | 11.15 | 8.29 | 2.04 | 0.0003 | 0.010 | 1,19,61 | 5.3 | 0.58 | 1.413 | yes (but see below) |
| **cichlid**, right | 11.12 | 8.07 | 2.04 | 0.0003 | 0.010 | 1,17,58 | 5.1 | 0.58 | 1.404 | yes (but see below) |

The water alone (the same tool on a band of the picture):

| band | 1-99 | local | darkest 1% | middle sRGB |
|---|---|---|---|---|
| reef, top half (open water and surface) | **1.57** | **0.21** | **0.164** | 56,161,198 |
| reef, bottom half (coral and sand) | 6.78 | 1.19 | 0.0073 | 63,86,99 |
| open ocean left, top half | 2.59 | 0.42 | 0.138 | 16,161,173 |
| open ocean left, bottom half | 4.23 | 0.53 | 0.0213 | 0,121,138 |
| big tank right, 20 to 80% down | 2.60 | 0.25 | 0.069 | 23,124,198 |
| big tank left, right half, 20 to 80% down | 4.86 | 0.48 | 0.0233 | 15,114,186 |

What the numbers say:
- Two of the real photographs miss the target too (Georgia's manta by 0.2 stops, Churaumi's whale shark by 0.34 and 0.01). The target is at the real tanks' low end, not above them.
- **The whole-picture check passes when one part of the picture is rich and the rest is flat.** The reef's water half is as flat as the big tank was before
  its look work (1.57 stops, local 0.21, darkest 1% 0.164); its coral carries the figure. The big tank passes or fails by where the posed manta is. A
  check of the water band alone, as well as the whole window, would catch this.
- **The three lit scenes are exposed brighter than the real tanks.** Their medians are 0.19 to 0.25 linear, against 0.02 to 0.23 in the photographs (half of them under 0.06).
  The platform's middle water is near 0.12. All three take the shared post's manual exposure at bias 0 (`aq_level.post`, `aq_open_water`).

## What most holds each one back

- **Reef: exposure and tone in the water.** The open water is 0.22 to 0.24 linear (patches mid and upper), a stop over the 0.12 target, and the top half
  spans 1.57 stops with local contrast 0.21. The fill (sky light 0.65, lower half lit) adds to it. The coral half is fine (6.8 stops; a shaded coral 0.04).
- **Jellies: nothing in these numbers.** They meet the target in both windows (7 stops, local about 1, darkest 1% 0.002). The background is a smooth navy gradient with
  no grain (`film_grain_intensity` 0), which is where 8-bit HEVC bands (study, point 10). Banding was **not measured** (these stills are not encoded).
  Their warm share of 1.00 is the violet in the jellies' own glow, not red near the glass.
- **Big tank: fill. Nothing goes dark.** In the right window the darkest rock is 0.12 linear and the rocks read 0.12 to 0.17 against water of 0.18 to 0.20,
  0.6 to 0.9 of it. In the left window the manta's shaded belly is 0.17 to 0.23 against water beside it of 0.10, **1.8 to 2.3 times the water** (real
  tanks: an animal 0.2 to 0.75 of the water behind it). The middle water is 0.20 linear (target 0.10 to 0.14). In code: `AROUND` 0.24 with the sky
  light's lower half lit (`lower_hemisphere_is_black=False`) and `BOUNCE` 1.0. The red is back (warm 0.53 to 0.56; the study's frames had 0.00).
- **Open ocean: fill. The school does not separate from the water.** The core of the school is 0.20 linear against water of 0.22 beside it (0.93); the
  sharks do separate (0.09, about 0.4 to 0.55 of the water). The water is 0.16 to 0.22 linear. There is no red in the lower half at all (r/g 90 of 0.001:
  the "exact zero" the study warns of). Sky light 0.65, lower half lit.
- **Cichlid: far walls and the water's own light. The fault runs the other way.** The water behind the rocks is 0.0085 linear (sRGB 1,20,62), **3.8 stops
  under the 0.12 target**. Lit rock tops are 0.21 to 0.32, 25 to 38 times the water, and rock undersides are 0.0003. That makes 11 stops, twice the widest real tank
  (5.2), and by eye the lit rock and sand stand on black-navy like a studio set. It passes the check but would fail "never harsh, never crushed": the darkest 1% is
  0.0003, and 10% of pixels have red at 0. The study's photographs are public tanks; a home rock tank has no photograph here, so this is not measured
  against its own kind.

Patches were placed by hand on the stills (`patch.py` method: median of a small square; take them as within a third of a stop).

## Shared, in every scene's code (read, 25 Dec)

- Exposure: manual, bias 0 (`aq_level.post`, `aq_open_water`; the big tank adds only `bloom_intensity` 0.45 over it; the jellies' tone curve is off).
- Tone curve: the engine's default (`FilmToe` 0.55, `FilmSlope` 0.88): nowhere set. The big tank tried `film_slope` 0.95, `film_toe` 0.62 and
  contrast 1.08 together on 24 Dec, and that "put the whole picture in the toe: night" (`aq_bigtank.py`, `GRADE`). A steeper toe without less fill and
  exposure makes it darker overall, not deeper. The cichlid sets colour grading of its own (`aq_cichlid.GRADE`).
- Bloom: on every pixel (`BloomThreshold` left at -1) in every scene.
- Fill: every sky light has `lower_hemisphere_is_black=False` (reef 0.65, open water 0.65, big tank 0.24).
- Film grain: 0 everywhere.
