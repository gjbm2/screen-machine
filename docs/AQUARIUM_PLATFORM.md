# One aquarium platform

**The rule (owner, 24 Dec 2026).** "We should generalise most of the stuff which is indeed general (world management, behavioural systems, optics, etc.) The stuff which is tank-specific is not entirely config of course, but we don't want a dozen
completely independently engineered simulations. We want one simulation platform with 12 specialised applications as needed with appropriately configured lighting, behaviours, etc. -- all on the same unreal stack."

Written 24 Dec, late morning, from five side-by-side readings of every scene's code and the answers of the reef, jellies and big tank sessions (`aquarium/handover/wip/platform/sessions.md`).
Corrected by the reef and jellies sessions the same day. Kept by "Aquarium scenes grind planning".

## How it works

- **A scene owns:** its animals' shapes and skins, their habits, its set, its numbers (`aquarium/scene/<view>.json`), and code that is truly nobody else's (a bell, a beach, an anemone).
- **Everything else is a shared part**, with one module and one owning session. A scene imports it and never copies it. What it lacks goes to its owner: one line in `aquarium/handover/platform/asks.md`.
- **A part is shared when at least two scenes do the same thing**, not when two things have the same name. A shared part that would need a switch for each scene is two parts: see "Left apart".
- **New scenes start on the platform. The live scenes move one piece at a time,** by their own session, when the piece is proven and the result comes out the same (same seed: same bytes, or same picture). Nobody rewrites a live scene for tidiness.
- **Nothing here may move a body from outside.** Animals look ahead and swim clear by their own fins; contact is a real touch, a push on the body, last and rare, and counted.

## The parts

State: **have** = use it now; **making** = a builder is on it (24 Dec); **later** = agreed, not begun.

### Running a scene
| Part | Module | Owner | State |
|---|---|---|---|
| Service, plug-in, wire format, publishing, job queue | `service/`, `Plugins/SMAquarium`, `tools/unreal_jobs.py`, `tools/publish.py` | reef | have |
| Scene switch, a scene's record (also `light: module:Class` in place of `day` for a scene with a lamp of its own), "Where you stand" | `exhibits/<view>.yaml` | jellies | have |
| Windows and the eye | `service/panes.py`, `service/views.py` | reef | have |
| **World and Cast:** scene file, roster, clock, settling, events, night, settings, message, report, history; a body's axes into the record | `service/world/base.py` | scenes | have |
| A tank for each TV: its origin and box, a Lab screen that shows the same TV making no second tank | `tanks()` in `service/world/tank_shell.py` | scenes | have |
| What each TV sees in an hour | `tools/encounters.py` | scenes | have |
| The checks every world must pass | `service/tests/test_scenes.py` | scenes | have |
| Kept worlds and recordings for films | `tools/kept.py` | scenes | have |
| A live setting by name (`world.setting(name, value)`), sent once a tick, kept over a restart of the world, forgotten at a change of scene | service, `runner.py` | jellies | have (b491ace37; live after the reef lead's next restart). Called on a World that has it, once for each setting before the first step, then as they change. ValueError and TypeError are logged and the world goes on; `base.World` already does the rest: holds a value within its limits, lists an unknown name in `report()` |

### Bodies
| Part | Module | Owner | State |
|---|---|---|---|
| A body pushing on water; a bending spine; a cruiser's reflexes | `service/world/swim.py` | big tank | have |
| **Rowing side fins:** hold, turn on the spot, back up, rise, brake, hand over to the tail | `service/world/fins.py` | scenes | have |
| **The solids of a set** and the touch: glass, bed, surface, stones, wood | `service/world/solids.py` | scenes | have |
| Points for soft things (strands, sheets) from the world to a mesh | `service/shapes.py`, `SMPointsTexture` | jellies | have; not yet run in the engine by anybody |
| Limp threads and sheets | `service/world/jelly_sheet.py` | jellies | making |

### Behaviour
| Part | Module | Owner | State |
|---|---|---|---|
| **Urges:** clocks and needs, a weighted choice, one thing at a time, temper, rank, night factors, startle, history | `service/world/life.py` | scenes | have |
| **Looking round,** for animals that can stop: one wanted velocity clear of glass, bed, set and each other | `service/world/life.py` | scenes | have |
| **Looking ahead,** for animals that cannot stop | `tools/bigtank_ahead.py` | big tank | making |
| **Common habits:** choose a place, hang, peck in bouts, see off and yield, breathe, rest, look about | `service/world/life.py` | scenes | have |
| A cruising school of a few hundred | `service/world/bigtank_school.py` | big tank | have; its walls are being taken out |
| A school of a thousand and more: neighbours through a grid, compiled | `service/world/shoal_core.py`, `shoal.py` | reef | have, live with 1,000 fish (about 1.8 ms); the open ocean starts from it and tries 5,000 to 20,000. The reef uses it live: a change to the core goes to the reef's lead |

### Water and light
| Part | Module | Owner | State |
|---|---|---|---|
| **Moving water:** swell, tide, eddies, pump gusts, as one velocity at a point | `service/world/flow.py` | scenes | have |
| **The inside of a tank through its glass:** refraction, end mirrors, surface, lamps, haze | `service/world/tank_shell.py`, `aq_tank_shell.py` | scenes | have; being tuned in Unreal; five views |
| **Open water** with a scene's own numbers: colour, loss, haze, surface from below, sun, shafts, caustics on animals | `unreal/Python/aq_open_water.py` | scenes | have; kelp, penguins, open ocean, later deep sea |
| **Bubbles:** trails from a diving or breathing animal, streams from a filter, a splash seen from below | `service/world/bubbles.py`, `Shaders/bubbles_*.hlsl` | scenes | have as a world; being drawn in Unreal; penguins first |
| Drifting specks | in `aq_open_water.py`; the jellies' own stay theirs | scenes | have |
| The day's clock, slow colour drift | `service/daylight.py`, `service/glow.py` | reef, jellies | have; the scene's own table of values later |

### Unreal and tools
| Part | Module | Owner | State |
|---|---|---|---|
| **The scene script:** bring, materials, level, still, live, enter, leave | `unreal/Python/aq_scene.py` | scenes | have |
| **One fish material** for every rowing fish, and the small-fish mesh with the right vertex data | `aq_scene_fish.py`, `Shaders/fins_move.hlsl`, `tools/scene_fish.py` | scenes | have; not yet drawn by Unreal |
| Still driver, import rows, dry run, shader compile | `tools/scene_still.py`, `scene_glb.py`, `unreal_dry.py` | scenes | have; gaps being closed |
| Grey films and sheets beside film | `tools/scene_film.py` | big tank | have |
| A clip in Unreal from any world's own recording | `tools/unreal_run.py`, `aq_fish.py` | reef | later: ask before editing |

"scenes" is "Aquarium scenes grind planning"; its builders cannot be messaged, so write to that session.

## Settled now, so that parts fit

**The fish record.** For every fish with rowing side fins, in every scene but the reef: `phase`, `amp` the tail's beat; `bend` -1..1 of the kind's own full bend; `pect` the fins' stroke, 0..1 round; `pamp` how hard they work;
`k` = left forward, right forward, both up, each -1..1. Beyond the record, only for kinds that need them: `x[0]` **half** of (left up less right up), so left up = `k[2] + x[0]`; `x[1]` brake (fins spread) or the tail's lean. A mesh's second extra UV set says how far along the fin (0..1) and which side (-1, 1; 0 off the fin).
The reef's record means something else by `k` (the spine's curves): never draw a rowing fish with the reef's fish material.

**A mesh is named by its full path,** `/Game/Aquarium/<View>/SM_<View>_<Kind>`, in the scene file: the plug-in loads exactly that text. Its looks are `_v1`, `_v2`.

**How far a vertex moves** (`wpo_cm`) includes the tank's squash: a point is drawn nearer the glass by 0.265 of its depth, 16 cm in a tank 0.6 m deep. The scene script adds it; a scene file gives the body's own movement.

**Numbers live once,** in `aquarium/scene/<view>.json`: animals, habits, set, `water`, eye. The world, the grey film, the counter and Unreal all read them there.

**Rates.** Bodies at the scene's own substeps, compiled. Looking round 10 to 20 times a second, compiled. Urges at most 10 times a second an animal, staggered. A whole step, message and all, within 6 ms at the median on a busy PC.

**Frame budgets** (owner, 24 Dec: "we will have to manage frame budgets on ALL scenes, and do performance testing in due course, but that means isolating the relevant compute resources"). Each scene's note gets a budget in four parts: graphics card, Unreal's render thread, its game thread,
the world's step (`docs/AQUARIUM_NEW_SCENE.md`, "Frame budgets and speed tests"). Every figure so far, these included, was read on a shared, full machine: good for comparing two things that take turns, not as a cost. Proper tests come later, at a time agreed with the owner.

## Left apart, on purpose

- The order of a world's step and its substeps: each scene writes its own `live()`.
- The reef's way of moving fish by kicks, its brain, visitors, night beds, and its whole animals (moray, tree worm, gobies, hawkfish, butterflyfish, anemones).
- Strands: a limp tentacle, a springy anemone finger and a buoyant kelp are three different physics. They share only the way points reach Unreal.
- Wings: manta, turtle and penguin each keep their own stroke on `swim.py`.
- Schools: a stream of visitors, a cruising school, a hanging cloud, kick-and-sit tetras. Nobody writes a fifth: a school of thousands is the reef's core at a larger scale.
- The big tank's lamps and hall; the deep sea's aimed lamps; the penguins' curved window; the jellies' self-glow.

## When a scene goes live

A preset tagged `auto: false`, `modes: [aquarium]` joins the Lab's rotation by itself (a random other scene every 30 minutes, 24 Dec). Give a new scene that tag only when it is fit to be seen.

**How it will be packaged** (the reef's lead, 24 Dec; built, not live yet: `aquarium/handover/wip/fast-start/RESUME.md`). Publishing will cook the slot into a stand-alone program, about 3 minutes, by the lead. Builders keep working in the editor as now. For a scene:
1. Everything it loads by name lies under `/Game/Aquarium`; anything elsewhere is missing from the program.
2. Its level is a `.umap` under `/Game/Aquarium`; the tool names every level there by itself.
3. It uses no engine plug-in (Niagara, for example). If it must, tell the lead.

## When a scene moves over

1. A scene without a world yet starts on `base.py`, `life.py`, `fins.py`, `solids.py`. If a part does not say **Ready** at the top of its note in `aquarium/handover/platform/`, do the scene file, the habits' numbers and the set first.
2. Kelp and the living-room reef gave most of the code: they move over when the parts are ready, with the same counts (touches, visits, share of time doing what) over several seeds, then delete their copies.
3. Movement is judged beside the film again after the move. Tanks must not begin to behave alike: each kind keeps its own numbers, and a scene may replace any habit with its own.
4. The reef, jellies and big tank move by their own sessions' hand, when it pays.

## Light and tone: a real black, measured (keeper, 25 Dec)

**Live (25 Dec: big tank 08:12, reef and open ocean 09:00; the reef's lead applied `look-real-platform.patch`):** from then on every level built through `aq_level.post` or `aq_scene` takes the shared exposure -0.75, bloom threshold 1, local exposure 1.5 and the new fill. A scene's next build will look darker than its earlier stills: that is this change, not a fault, so compare against stills made after it. Kelp and penguins: give your view its own `above.window` (open ocean uses 2.5) if your surface loses its sun patches. Goldfish and planted: check you are not too dark at -0.75. `aquarium/scene/day.yaml` (night rows re-tuned for the lower fill) and `open-ocean.json` (sun 8.75, window 2.5) are the new ones; build from them.

The owner, reading the big tank's study (aquarium/handover/big-tank-rendering.md): flat pictures, 1.3 to 1.6 stops from darkest to brightest against 3.3 to 5.2 in photographs of real tanks; local contrast under half. Every view's Unreal stage meets this, not only the big tank:
- **Light from above, in pools:** narrow lamps or sun pools at the front, dim blue behind; animals brighten as they come to the glass. No even light over everything.
- **Fill that is top-heavy and weak:** the sky light's lower half black or sand-coloured at a few percent; bellies and crevices near the glass go nearly black.
- **Backs that fall into darkness:** far walls dark, matt, unlit; what is behind an animal is the water's own light.
- **Expose and tone for a real black:** manual exposure, middle water near 0.12 linear. The shared post (`aq_level.post`) gives exposure `aq_quality.EXPOSURE` -0.75, `BloomThreshold` 1 and local exposure (bilateral, detail 1.5, blend 0) once the reef's lead applies `aquarium/handover/platform/look/look-real-platform.patch` (until then it gives exposure 0 and none of the rest). A scene whose own light needs another exposure sets its own (the reef: `REEF_EXPOSURE` 0, its depth from its water's light). Get depth from light (darker water, undersides, far walls), not from exposure alone.
- **No `Film*` change by a builder** (toe, slope, shoulder, grain, blue correction, expand gamut). The curve is the reef's lead's, and HDR copies it (constraint 1 below). A scene that seems to need one asks the lead.
- **Wet albedos:** rock 0.06-0.12, sand 0.35-0.45, backs 0.08-0.2, bellies 0.6-0.8. Keep some red near the glass.
- **Bright things are light over white:** a sunlit view keeps its sun patches (surface window, sand caustics, lamps through the surface) at **about 2.5 to 3 times SDR white** in HDR. At -0.75 that takes more light there, not more exposure: the open ocean's `above.window`, the big tank's brighter surface patches.
**The check, on a still of each window as it goes out:** 1st to 99th percentile 3.5 stops or more, local contrast (rms) 0.45 stops or more, darkest 1% under 0.06 linear. The study's section 1 says how it was measured. **And for HDR, on a sunlit or lamp-lit view:** `headroom_x` about 2.5 to 3 (the brightest 9x9 box of grade.py's MaxRGB display light over 203 nits; the lead's 582 nits, one pixel, is 2.87 and 2.84 as a box). Both from the still's scene-linear EXR: `aquarium/tools/builder_cpu.sh python -m aquarium.tools.look_tone_sweep sweep EXR_DIR NAME --bias 0 --hdr` (`sdr` and `hdr.headroom_x`). A view with no sun (jellies, deep sea) gives its figure and has nothing to meet. How it was settled: `aquarium/handover/platform/look/README.md`, "HDR headroom". A view that fails either check does not go to the keeper as ready.

**HDR constraints from the reef's lead (25 Dec, 01:55); every look change keeps them:**
1. Any change to a `Film*` setting, blue correction or expand gamut: send the values to the lead, whose HDR grade (`aquarium/handover/wip/hdr/grade.py`) copies the engine's filmic curve (blue correction 0, expand gamut 0). HDR keeps the same toe and middle and lengthens only the highlights (SDR white at 203 nits).
2. **Local contrast is done on scene-linear colour BEFORE the tonemapper, never clamped at 1.0.** A pass after the tonemapper serves SDR only and is not wanted.
3. **Exposure:** each window takes `AutoExposureBias` from the service (SMView.cpp:115-118, SMParams.cpp:225); when set it overrides the post volume's bias. A still made outside the service must say which bias it had, or it is not comparable.
4. The live render target (`SCS_FinalColorLDR`, `PF_A2B10G10R10`, SMView.cpp:46, 73) is the lead's: never change it.
5. **Baselines:** the lead's "boat" round changes `sun_light`, `water_volume` and `surface` in the shared project. A before-and-after pair is taken wholly before or wholly after that import, never across it; the lead says when it is in.
