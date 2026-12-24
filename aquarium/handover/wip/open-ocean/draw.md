# The open ocean: the fish and what thousands of them cost to draw (part "draw")

**10,000 sardines of 18 cm, filling the window as in the owner's picture, cost 1.4 ms of the Quadro P4000 at 1920 x 1080 and 1.7 ms at 2560 x 1440 (drawn at 50 per cent); 20,000 cost 2.8 and 3.2 ms.** At 67 per cent: 1.9 and 2.3; 3.7 and 4.3.
On the RTX 4060 that shows it live that should be a half to a quarter of it (the only pairs of times we have are the log fire's: 2.2 to 4 times faster): **about 0.5 to 0.8 ms a window for 10,000.** Not measured there.
**The card is not the limit; the processor is.** 10,000 moving fish take about 2.3 ms of Unreal's main thread each frame, 20,000 about 4, once for both windows (below). So: draw 10,000 without a second thought; 20,000 fits a frame of 16.7 ms, but split the plug-in's loop first.
Quality: near (221 triangles) and far look the same school; the flash is a whole flank, five times brighter, about 0.3 s long. Seen in two stills of 10,000 at 2560 x 1440 beside the owner's picture: the same kind of picture.
The machine was full while this was timed (the owner's rule of 24 Dec): these are comparisons within one run, put to one clock, not a benchmark. They came out the same twice (1.39 and 1.37).

Begun 24 Dec 2026, 10:55, by the "draw" builder of "Aquarium scenes grind planning". How a world uses it: `aquarium/handover/platform/open-ocean-draw.md`.
Files: `tools/open_ocean_fish.py` (shape, look, pictures without Unreal), `tools/open_ocean_cost.py` (dry run, the timing, the plug-in's loop imitated),
`unreal/Python/aq_open_ocean.py`, `unreal/Shaders/open_ocean_{light,fish_move,fish_skin,fish_pixel,fish_water}.hlsl`.

## How large a fish is, and what can be seen of it

An 18 cm fish side on, on a 4K TV (3840 wide) seen from the house's eye; the picture is drawn at half that and brought up:

| Metres behind the glass | Long on the TV, px | Deep, px | Long as drawn | Level |
|---|---|---|---|---|
| 3 | 279 | 47 | 140 | near, 221 triangles: outline, forked tail, five fins, an eye |
| 6 | 140 | 24 | 70 | middle, 48: five rings, tail, back fin |
| 10 | 84 | 14 | 42 | far, 14: a spindle and a kite for the tail |
| 15 | 56 | 10 | 28 | far |

With both TVs sharing 2560 x 1440 the last column is two thirds of that. The levels change at 5 m and 9 m; the graphics card chooses for each fish (one mesh, one component: nothing to split by distance).
At 10 m a fish is six pixels deep: the dark back, the streak and the belly are all that can be told apart, so the shader has nothing more than that. No texture.

## The look, in rounds (offline, the shader's own formula)

1. Light behind the fish, mirror nearly flat: black cut-outs in open water. Wrong in kind.
2. Light overhead and a little behind the viewer, the mirror follows more of the body's roundness, the window blurred as a flank blurs it: patches light up and go dark together. Still pure cyan, and the haze lifted the darks.
3. Whiter flashes, less haze, brighter water above. Recognisably the owner's picture.
4. The stand-in cloud's edge made firm. From here on everything is judged through Unreal's film curve, and also in the water builder's own `open-ocean` block (`ball OUT.png open-ocean`): it works there too, bluer.

Beside real film (Sardines reacting to tuna, Monterey Bay, CC BY-SA 4.0): one short pale streak a fish, whitest under the light; a lone fish against bright water is black. Ours does both.

A flash is broad: rolling 28 degrees takes a whole flank from 0.24 to 1.2 of a white card's light (0.03 when it is rolled the other way), above half for 50 degrees of roll. The school's own roll (0.9 rad and back in 0.4 s) is lit for about 0.3 s.
**Confetti is not in the fish but in the school:** neighbours have to lie alike (table in the platform page). Rest rolls of 0.3 to 0.5 rad at random kill the patches whatever the skin.

## The graphics card

The build session draws on the **Quadro P4000** (adapter 1). Each trial is the same picture with and without fish, in one run, 30 frames after 14 to settle, the engine's own profiler (`open_ocean_cost`, tables by `read`). A plain sea, no Lumen, no lamps, no shadow.
The card's clock wandered by up to 1.7 between trials, so all are put to one clock by the upscaler's own time. ms for the fish alone:

| Fish | 1080, 50 % | 1080, 67 % | 1440, 50 % | 1440, 67 % |
|---|---|---|---|---|
| 5,000 | 0.6 | 1.0 | 1.0 | 1.2 |
| 10,000 | 1.4 | 1.9 | 1.7 | 2.3 |
| 20,000 | 2.8 | 3.7 | 3.2 | 4.3 |
| 10,000 as Nanite | 1.4 | 2.4 | | |
| 20,000 as Nanite | 2.2 | 3.4 | 3.5 | 5.7 |
| the picture without fish, all of it | 6.2 | 8.9 | 10.3 | 13.7 |

- Four times the pixels (1080 at 50 to 1440 at 67: 3.2 times) cost only half as much again: most of it is the fish themselves, their corners and triangles, not their pixels.
- Four tenths of it is the engine's second drawing of everything that moves (its velocity, for the upscaler). `r.VelocityOutputPass=1` would write it while drawing the colour; that is a setting of the whole project and was not tried.
- One mesh, one component. Three meshes for three distances would need the plug-in to move fish between them, and gains nothing: the engine picks the level for each fish on the card.
- Nanite is no better at these sizes, and worse the more pixels there are. Plain triangles.
- **Levels of detail: LEVELS**

## The processor: what the plug-in's way costs

`SMSchool.cpp` Pose: one loop over every fish (blend two records, 18 floats and their last values, a double-precision transform kept twice), then `BatchUpdateInstancesTransforms` (two 4 x 4 double matrices a fish, one core)
and `SetCustomData` for all; the renderer then copies all of it to the card. Imitated in C++ on this machine (Xeon W-2255, busy, one core; `open_ocean_cost loop`), median ms:

| Fish | Our loop | The engine's matrices | Handing over (a guess at it) | In all |
|---|---|---|---|---|
| 5,000 | 0.18 | 0.13 | 0.17 | 0.5 |
| 10,000 | 0.56 | 0.27 | 0.48 | 1.3 |
| 20,000 | 1.08 | 0.52 | 1.18 | 2.8 |
| 40,000 | 2.84 | 2.16 | 3.77 | 8.8 |

It is an imitation, and it leaves out the engine's own bookkeeping. **The engine itself, measured** in the same runs (every fish placed again each frame through `BatchUpdateInstancesTransforms`, less the same school standing still), ms a frame:

| Moving fish | Main thread: the call | Main thread: end of frame (gathering the changes) | Main thread with our loop | Other threads: culling |
|---|---|---|---|---|
| 10,000 | 0.44 | 1.3 | **2.3** | 0.8 |
| 20,000 | 0.83 | 2.2 to 2.4 | **4.2** | 2.0 |

So the largest part is neither our loop nor the call but what the engine does with it at the end of the frame. `SetCustomData` was not in these runs (Python cannot call it), so a little more is to be expected.
All of it is done once for both windows of one process.

**Proposal for the plug-in (nothing there has been changed).** Up to about 10,000 fish: leave it. Beyond, in this order:

1. **Split our loop over cores**: `ParallelFor` over I in blocks of 1,024. Every fish touches only its own row of Now, Before and Floats; `Passed` is only read. The seed's skip in `Keep` and the cut at the end stay as they are. Ten lines; takes about 0.4 ms off 10,000 and 0.9 off 20,000.
   While there: `Passed.ContainsByPredicate` for each fish reads another record per tick passed; ask it once a snapshot instead (does any fish of this pool jump?) and skip the loop when none does.
2. **Several components, one a block of 5,000**, each posed by its own task: the engine gathers each component's changes as a job of its own, so its end-of-frame part is spread too (to be measured: the trials here had 2 components for 10,000 and 3 for 20,000). The roster already splits by variant (`_v1` ...); this would be the same split by index. More draw calls (three a component), nothing else.
3. **A compute shader writes the instances.** The engine has the way in: `FSceneInterface::UpdatePrimitiveInstancesFromCompute(Primitive, FGPUSceneWriteDelegate&&)` (SceneInterface.h:610, Renderer/Public/GPUSceneWriter.h), which hands over the read-write buffers of instance data and custom data.
   Upload the two last 32-byte records of each fish (20,000: 1.3 MB a tick, not a frame) and let the shader blend them, now and before. Then neither our loop nor the engine's end of frame touches a fish. Two or three days of care: the bounds must be given by hand and Before must be right, or the smoothing smears. Worth it past 20,000 fish, or if the main thread runs short.

The wire is not the limit: 32 bytes a fish, 20,000 fish at 60 a second = 38 MB/s on this machine's own loopback. The world's thinking is (see `school.md`), and it is a different budget.

## Not good, or not known

- The numbers for the RTX 4060 are a ratio, not a measurement.
- The stills show my stand-in cloud with patches of common heading, not the school. The real school was filmed without Unreal (14:36, 8,000 fish, 9 s, the shared sea): as it turned, one whole side came alight with nobody telling it to; between turns it is a loose sprinkle (neighbours 0.51 alike, 0.8 wanted; the nearest 1.24 lengths off).
  A start given to one fish showed no wave in it.
- Judged in the trial's own plain light. In the water builder's sea it has been drawn only without Unreal.
- The owner's ball is denser and more solid than 10,000 fish spread over seven metres: that is a matter of how close they swim, or of 15,000 to 20,000 of them.
- The near fish is a fish of fourteen rings of ten, without scales, gill cover or a mouth that opens: right from 3 m on; a face against the glass at 1 m would show it.
- Not tried live: no screen was used.
