# Who has done it convincingly, and how our fish should be drawn

23 Dec 2026. Labels: **VERIFIED** = read in the source itself (paper, talk transcript, engine code). **PAGE** = quoted from the page by
a fetch tool that opened it; I did not see the raw page, so check a quote before repeating it in public. **REPORTED** = second hand, or a search summary only. **MEASURED** = run here, CPU, scratch. **GUESS** = mine. L or BL = body length. [tags] are listed in section 9.
Companion notes: `body-and-fins.md` (the bend and beat maths, HLSL), `individual-behaviour.md` (what one fish decides). This note
does not repeat them; where all three meet they agree.

## 1. The answer

**Keep bending the meshes in the vertex shader; give each fish more state.** Three curvatures instead of one bend, the
midline *integrated* from them, tail effort driven by thrust. Not baked animation textures, not skeletons. Section 5 compares them.

1. That is the route of the most convincing real-time reef shipped: Abzu drew 10,000 fish as static meshes with layered motion in the
   material and a few numbers per fish [abzu] VERIFIED.
2. **Our shader works; it is starved.** Tail strength sent, median: anthias and chromis 0.14, dascyllus 0.10, surgeonfish, bannerfish and wrasse
   0.06, angelfish, parrotfish, sweetlips and grouper 0.05, snapper 0.08, clownfish 0.50; bend 0.00-0.10 for most (MEASURED, 23 Dec; the
   code is being edited, so these move). At 0.06 the
   tail sweeps 0.6% of body length each side: a rigid slab.
3. **Three habits separate the convincing ones from the rest,** each found independently by several teams:
   - tail effort follows **acceleration (thrust), not speed**: flick, then coast [abzu][satoi];
   - the body **curls along the path it swims**, and never pivots like a board [abzu][nemo][sub];
   - a fish **never moves without something visibly pushing it** [nemo], and only ever chooses targets ahead of itself [satoi].

## 2. What they did, in their own words

### Abzu (Giant Squid, 2016) [abzu]: transcript read in full, frames 4:50-7:30 seen; VERIFIED unless marked

- About 200 species, 10,000 fish on screen. Skeletal rigs (60-100 joints) allowed about 30. So: instanced static meshes, small data per fish.
- Layers in the material, each a curve along the body, offset in time from the next:
  1. side-to-side shift of the whole body; 2. yaw about a pivot; 3. roll that travels ("pans") down the spine; 4. yaw that travels down the spine.
  **3 and 4 are masked to the back half** (seen: mask black at the head, white at the tail, on a trevally).
- **One control sets the strength of all of it, driven "with the acceleration of the fish in a simulation, not the velocity"**. Result: "flickers of
  the tail when he's accelerating and then he'll coast", "much more lifelike". Each fish has its own beat timing.
- **Turn curl.** Without it "they spin around like a board", worse the longer the fish. Curling fish "along the path that they swim on" was "really really
  important": he says it of a shark on a **skeleton**, whose spine is curled along its path. For the instanced fish they imitated it with additive poses:
  four directions, in-betweens, and a corrective shape, because side plus up made the tail "twice as long". The travelling yaw also distorts long bodies. **Both faults come from adding offsets; integrating curvature has neither** (section 5).
- Bite: a short sequence of mouth shapes (open, reach, close, pull back).
- Schools: neighbours found by sorting in memory; align, avoid, chase; spirals appear by themselves. "We studied a lot of actual fish behavior."
- The programmer, Brian Balamut [balamut] PAGE: in a turning school "each individual fish makes its own semi-unique rotation", rather than every
  fish tilting at once. They read the schooling papers. Schools "break apart and coalesce" into bait balls. One draw call per mesh.

Godot's manual gives the technique with numbers [godot] VERIFIED: pivot angle 0.1 cos(t); wave cos(t + body); twist 0.3 cos(t + body);
mask smoothstep(1 - body); each fish its own phase and 0.5-1.5 x speed.

### Finding Nemo and Finding Dory (Pixar) [nemo][dory]: PAGE unless marked; no footage studied

- **Rowers and flappers.** Their adviser, Adam Summers, sorted the cast: clownfish *row* with the pectorals, blue tangs *flap* them.
- "If a fish turns its head, the whole body might turn with it." "Fish can travel three feet in a flash": they studied slow motion for
  "crisp timing". They also let fish "drift a bit more".
- **Fins follow the body.** "Wigglet" looked at how the body moved from frame to frame and bent the fins from that. The fin package was
  written twice before it could row, flap and ripple.
- **Surge and swell is one system** with speed and timing controls. It moves grass, soft coral and "even makes the fish move in place", and animators could
  set how much each fish took ("Snst"). So fish and plants must share one water field.
- Summers: a fish moving with no visible propulsive device "really offends the eye". An early Marlin looked as if he swam in air; Lasseter asked why Dory
  hardly moved her tail, and they added a slight wiggle. REPORTED (search summaries only; pages did not open).
- Per-fish swimming "blueprints" on Nemo; on Dory an "animation recipe" that made swimming "more automatic" [dory].

### Subnautica (Unknown Worlds): the useful failure [sub] PAGE (its forum)

- Developer: making creatures swim like fish is surprisingly difficult; it is "non-holonomic locomotion" (it can only go where it points).
- `SwimRandom` gave a push in a random direction every 0.4 s. The pushes cancelled, so **fish rotated on the spot**. That is our station-holding fault.
- Spine on a spline looked good in a test, but "rollercoasters don't handle dynamic obstacles and currents very gracefully". Plan: spline moves the
  fins, physics moves the body.
- A player who had studied it: real fish "lead with their 'torso' and pectoral fins"; the tail is limp until the body is placed, then thrusts.
- Players: "They rotate on the spot, without a turning animation"; giants "turn on a dime"; too fast for their size; clip through terrain.
- What shipped (REPORTED, through the community's creature library [ecc]): acceleration 10 m/s2; new swim target every 5 s; vertical range 20-25% of
  horizontal; forward bias 0.5 (large 1.0-1.2); pitch at most 30 deg, lean 45, damping 0.5 s; tail bones trail and snap back at rate 5;
  fleeing tires at 0.2/s; school leader followed within 2 m, dropped at 20 m. Tuned for a game, not for real fish.

### Satoi et al., SIGGRAPH 2016 [satoi]: paper and supplement read in full, VERIFIED

The best published planner. Decide once per *motion unit*, then swim it.

- **Target from a Gaussian ahead of the fish.** Reach r is clipped to [Umin, Umax] x TMU, so it cannot be behind. Its angular spread grows with the
  forward distance, "to avoid cases where the fish turn too much when moving slightly forward". A slow fish cannot spin.
- Table 4 (adult / young / fry; length unit not stated in the paper): TMU 0.5 / 0.1 / 0.06 s; Umax 6 / 3 / 0.8; sprint above 2 / 1 / 0.25; Umin 0.15 / 0.075 / 0.03.
- Tiredness: OD += (u - Usprint)^2 dt while sprinting.
- Wave: y = A exp(alpha (s - 1)) sin(k (s - V t)), with V taken from the *resultant force: acceleration plus drag*. Same idea as Abzu's.
- Turn: joint angle theta(d) = theta0 exp(-lambda d), a bow strongest near the head.
- Rowers: at rest and slow, pectorals beat, **left and right at different speeds in a turn**, body bows; going fast, fins stop and the body waves; rest to fast,
  or escape, a C-start.
- Unity, 500 fish at 18 fps. Their stated gaps: fins do not open and close; large fins do not ripple.

### Predators: Podila & Zhu 2017 [podila] VERIFIED

States: compact, inspect, avoid, skitter, fast avoid, fountain, flash, split, hide. 1-15% of the school inspects, at 4-6 predator lengths. The whole school
reacts once 16% do. Flash is said to be twice as frequent as fountain (their pseudo-code draws `random(0,4) < 3`, which is not 2:1).
In their Unity units: escape speed x3, distance x2, view +-150 deg.

### The others

| Work | What is known | Use to us |
|---|---|---|
| QUT Living Reef, Brisbane [qut] PAGE | about 10,000 animals; "We didn't program the fish to swim in lines or on train tracks like many applications"; simple rules per fish; researchers checked each creature. Engine not found | rules, not rails; check each species by eye |
| WebGL Aquarium [webgl] VERIFIED, code read | offset = m^2 sin(t + m wave) bend, m = z / length. Wave 1, -2, -2, -1, -0.7; bend 2, 2, 2, 0.5, 0.3 on length 10; beat rate rises with speed; fixed sine paths | the floor: no turn bend, no coast, on rails |
| DeepFoids 2022 [deepfoids] VERIFIED | sensing 2 BL (yellowtail), 3 BL (salmon, seabream); 0.59 fish/m3 swarms, 14.7 mills; roll kept small, sudden pitch penalised; one training run ended with all salmon circling the same way, bodies aligned: "unnatural", so they retuned it | density changes the pattern; keep dissenters |
| CBIL 2025 [cbil] VERIFIED | skeleton with a hand-made controller; purely attraction-driven schools look "unnaturally rigid" | same |
| Gritt, MSc 2010 [gritt] VERIFIED | spring-mass fish: "only able to swim sinusoidally forward", no turns | springs not worth it |
| teamLab [teamlab], Monterey Bay bait ball (16,000 sardines, REPORTED) | neighbour rules, live; stylised or tiny fish | schooling only |
| SideFX vertex animation textures [sidefx] REPORTED | limits named: texture memory, little live interaction | section 5 |

## 3. What reads as fake: use as the check list

| Fault | Who names it | Ours, 23 Dec |
|---|---|---|
| moves with nothing pushing it | Summers (REPORTED) | **yes**: strengths of 0.05-0.14 |
| turns on the spot, or like a board | Subnautica players, Nava | **yes**: bend is a small echo of yaw |
| moves tail-first | owner | was 28-33% of the time; the code has moved since: 4-12% (`individual-behaviour.md`) |
| beat strength follows speed, never coasts | Nava, Satoi | partly |
| whole school tilts or turns at once | Balamut | check |
| school too stiff, or everyone circling the same way | CBIL, DeepFoids | check |
| too fast, or turns too sharply, for its size | Subnautica players | check sharks, grouper, ray |
| runs on rails; same path again | QUT, LumpN | no |
| stretches as it bends | Nava | **yes**: +15% at amp 1, bend 1 |
| fins stiff through a move | Pixar | **yes**: mirrored pair, no follow-through |
| passes through things | Subnautica players | guarded |

## 4. What to copy

1. **Effort from thrust.** One signal per fish, along its nose and through the *water*:

       need   = max(0, dv/dt + v / tau)            m/s2; tau = glide time, the same one the movement model coasts with
       effort = clip(need / (v_ref / tau), 0, 1)   v_ref = the species' brisk speed (GUESS for the scaling; the idea is Abzu's and Satoi's)
       amp    -> effort: 0.05 s up, 0.2 s down     GUESS

   For tail users: beat fully, or coast. For the size of a beat, its frequency and the hovering values use `body-and-fins.md` 0.3 and section 2, and
   `individual-behaviour.md` 8D. **Correction to `Aquarium build/animals.md`:** it fades the beat by speed, below 0.5 BL/s. That is wrong: a fast coasting
   fish is still, and a slow one starting off beats hard.
2. **Curl along the path, head first.** The front bends, then the body turns, then the tail follows. Longer fish turn more slowly and show more curl.
3. **Forward only.** Targets lie ahead (Satoi). Water carries fish *and* plants with one field (Pixar); everything else is swum. Judge
   "backwards" by motion through the water, not over the ground.
4. **Three kinds of propulsion, each always visible** (kinds from Summers; the sorting beyond clownfish and tang is GUESS from general biology):

   | | Species | At ease | When it hurries |
   |---|---|---|---|
   | rows | clownfish, dascyllus, chromis, angelfish, bannerfish | pectorals fore and aft, body bows in turns, left and right differ | tail joins, fins fold |
   | flaps | powder-blue surgeonfish, wrasse, parrotfish, cleaner wrasse | pectorals up and down, body nearly straight: right for them | tail joins, fins fold |
   | tail | anthias, fusilier, trevally, snapper, sweetlips, grouper | beat and coast; pectorals only steer, brake, hover | longer runs of beats |
   | whole body / wings | sharks / eagle ray | steady wave, never stops / flap and glide | faster |

5. **Nobody in step.** Own phase, own beat rate, own turn delay.
6. **Fins trail the body** (Wigglet): tip lag from the body's own sideways and turning motion. Later stage.
7. **Crisp darts.** Three feet "in a flash": speed changes in tenths of a second, never eased over a second.
8. **Rules, not rails;** states for escapes (Podila), scaled by our species' speeds.

## 5. How to draw it: the three routes for our case

717 animals, about 17 species, meshes of 10-24 thousand triangles with **no skeletons**, a pose computed afresh in Python 60 times a second.

| | A. Curvature in the vertex shader | B. Baked textures (AnimToTexture, SideFX) | C. Instanced skinned meshes, our bones |
|---|---|---|---|
| Any bend we compute | yes, in the body's plane | **no**: clips only, 30 samples/s by default | yes, plus jaws and fins |
| Data a frame, 717 fish | +4 floats: **11 kB** | about the same | 12 bones x 48 B = **0.41 MB**, twice that with last frame's |
| Assets | none | rig, weight and animate every species, then bake | rig and weight every species |
| Nanite, motion vectors | in use now | stretched meshes reported with Nanite; cure is instance-space transforms [nanitevat] | supported; motion vectors from last frame's bones |
| Bounds | one displacement limit, must grow | baked | from the asset only: must be widened by hand |
| Python and wire | 32-byte record unchanged | new | bones built in C++ from the same three curvatures |
| Maturity | shipping | Experimental 2.1; Epic's far crowds [epicvat] | new; Epic's advice for crowds from 5.8, with "always a possibility for bugs" [epiciskm] PAGE |

**B is out**: a fish that must follow its own path cannot play clips. **C is real, and would work**, but costs rigging of every mesh and about 36 times
the data to show the *same three curvatures*. **A wins.** Keep C for one or two hero animals (shark, ray, a grouper that yawns) if real joints are ever wanted: Abzu
too kept a skeleton for the shark it showed. One gap in A: it bends only sideways. Abzu's curl also went up and down; ours would pitch the whole body.

### Engine facts, UE 5.9 source on this machine, all VERIFIED (paths under `Engine/Source/Runtime/`)

- `Engine/Classes/Components/InstancedSkinnedMeshComponent.h`: per-instance and previous transforms, custom floats, `AnimationIndex`, `SetTransformProvider`,
  `PrimitiveBoundsOverride`.
- `Engine/.../AnimRuntimeTransformProviderData.h`: **bone matrices supplied by the CPU**, per track: `CreateAnimRuntimeTransformProviderData`, `AllocateTrack`, `UpdateTrack`,
  `SubmitChanges`. Exported from the installed `UnrealEditor-Engine.dll`. Reports no animation bounds. Only user found in the engine: the experimental UAF rig unit.
- `AnimSequenceTransformProvider*`: GPU clip playback, blend spaces, layers with bone masks. Clips, not free poses.
- `SkinningDefinitions.h`: `USE_COMPRESSED_BONE_TRANSFORM 0`, so 48 bytes a bone. `ANIM_BANK_SAMPLE_RATE 30`.
- `r.Nanite.AllowSkinnedMeshes` is on by default. Custom floats per instance: up to 255; we use 12.
- Curve skinning is for hair. Nanite spline meshes are one cubic per component; no instanced spline mesh was found. No fish or boids sample in the install;
  Mass gives crowds, not bodies.
- Reports against C, REPORTED (forums): GPU memory leak in 5.8's track pool [leak]; instances stuck in the reference pose [refpose]; 5.7 preview, up to
  100 ms of game thread at 35-85 thousand instances, far beyond our count, one user's figures [iskmperf] PAGE.

### Route A, checked here (MEASURED, numpy)

| Test | Present shader | Integrated from curvature |
|---|---|---|
| spine length: amp 1 / bend 1 / both | 1.033 / 1.077 / 1.149 | 1.000 |
| spine length at a C-start (bend 3 / 5) | 1.52 / 2.10 | 1.000 |
| most bend, nose to tail, that the wire can carry | about 40 deg (bend is capped at 1) | about 200 deg (K1-K3 at +-7) |

- Use the HLSL in `body-and-fins.md` section 1: bumps at s = 0.30, 0.55, 0.80, about the centre of mass at 0.38, four midpoint steps. Re-run here against
  a 48-point integral: worst error 0.005 L in the 156 deg turn, 0.0015 L at 0.3 of it (that note gives 0.014 L for its own test). Four-point
  Gauss is hardly better (0.004). Keep the midpoint steps.
- **Displacement limits.** That turn moves a point of the spine up to **0.66 L**, plus 0.1 L of beat. `wpo_cm` allows 0.55-0.72 of the largest
  fish's length today: raise it to about **0.85 x the longest individual** (GUESS for the margin). The fish material's own cap of 60 cm (`aq_materials.py`) is
  enough for all but the shark, whose hardest turn would need about 1.3 m; its `wpo_cm` of 95 already exceeds that cap.
- **Do not chain three lags for long curves.** A bend sent down three first-order lags arrives blunted: peaks 2.54, 1.40, 0.88 where 2.67 was due at
  each; and early: mid 1.43 s for 1.58, tail 1.65 for 1.92. Keep a ring buffer of path curvature (90 ticks) and read it at the delay s L / v: 717 fish, 3 reads,
  median 0.06 ms (one run). This replaces `hold_2`, `hold_3` in `body-and-fins.md`; the pulse table there stands.

### What changes, in order

1. **No engine change:** proper tail effort (section 4.1), bend that leads the turn. Most of the visible gain.
2. **K1, K2, K3:** `bend` becomes K1; `spare` (2 bytes, never used) becomes K2 and K3 as i8, +-127 = +-7/L. Record stays 32 bytes. Version byte up on both sides.
   Plug-in rebuild: custom floats 12 -> 16. New now/previous pairs go *before* `Seed`, because the copy loop in `SMSchool.cpp` stops there; the material
   indices for seed and variant move in `aq_materials.py` and `aq_fish.py`.
3. **Fins:** `speed` (2 bytes, read by nothing in the engine) becomes fin spread and left/right lead. Floats 16 -> 20.
4. **Fin follow-through,** then mouths as a shape per bite.

Do not try to get C-starts in step 1 by enlarging what a `bend` of 1 means: the present shader stretches the fish instead.

## 6. How to judge it

- Side and top films of one fish per species, 10 s: hide the background. Can you see what pushes it? Does the head lead every turn?
- Tail effort against dv/dt should correlate; against speed alone it should not, in the kick-and-coast species.
- Share of time moving through the *water* faster than 0.25 BL/s tail-first: near 0, except backing fin swimmers.
- Spread of heading change in a school's turn: not one step in all fish on the same tick.
- Spine length constant to 1% in every pose.

## 7. Where the sources disagree

- **Turn curl:** Abzu blends whole poses; Satoi decays from the head; filmed fish show a travelling pulse with a tail counter-swing (`body-and-fins.md`). Follow the
  filmed fish: three curvatures can also draw the other two.
- **Splines:** Pixar lays paths (a director chooses); QUT and Subnautica's developer reject them for live scenes. We are live.
- **Crowds in Unreal:** in 2025 Epic staff advised baked textures; in 2026 they said it "will likely be" Mass with instanced skinned meshes. Both are about people playing clips.

## 8. Not found, not settled

- BluEarth, theBlu, any NVIDIA fish demo, the 2003 Nemo schooling sketch, a fish-specific SideFX document: nothing usable found.
- Pages that did not open, and are not relied on beyond the REPORTED lines: awn.com, howstuffworks, bluemedia.
- Only 160 s of Abzu's talk was seen; the rest is its automatic transcript. No reef or film footage was watched.
- GPU cost of the four-step loop was not measured: up to about 717 x 10-24 thousand triangles before Nanite culls. Bench it before it goes live.
- Satoi's length unit; Subnautica's true values (library, not game source).
- Whether the runtime bone provider behaves in a packaged or `-game` run: compiled symbols were confirmed, nothing was run.

## 9. Sources

- [abzu] Nava, "Creating the Art of ABZU", GDC 2017: https://www.youtube.com/watch?v=l9NX06mvp2E . Also https://80.lv/articles/interview-with-the-creative-director-of-abzu
- [balamut] https://www.gamedeveloper.com/design/-i-abzu-i-and-the-challenge-of-conveying-emotions-through-game-design
- [godot] https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html
- [nemo] https://www.cgw.com/Publications/CGW/2003/Volume-26-Issue-5-May-2003-/Cover-Story-Depth-Perception.aspx
- [dory] https://www.slashfilm.com/543680/the-tech-of-finding-dory/
- [sub] https://forums.unknownworlds.com/discussion/comment/2223760 , /2222431 , /2265050
- [ecc] https://github.com/LeeTwentyThree/ECCLibrary
- [satoi] https://www.entcomp.iit.tsukuba.ac.jp/en/project/unified-motion-planner/file/UnifiedMotionPlanner_Paper.pdf
- [podila] https://graphicsinterface.org/wp-content/uploads/gi2017-18.pdf
- [deepfoids] https://proceedings.nips.cc/paper_files/paper/2022/file/74fa9e6bc36aa567fe7cf002b733a30d-Paper-Conference.pdf
- [cbil] https://arxiv.org/pdf/2504.00234
- [gritt] Adam Gritt, MSc thesis, Bournemouth University, 2010: https://nccastaff.bournemouth.ac.uk/jmacey/MastersProject/MSc10/05AdamGritt/Adam_Gritt_Procedural_Fish_Animation.pdf
- [webgl] https://github.com/WebGLSamples/WebGLSamples.github.io/tree/master/aquarium
- [qut] https://www.abc.net.au/news/2020-01-17/3d-great-barrier-reef-mirrors-nature-in-brisbane/11862940
- [teamlab] teamLab, "Way of the Sea": https://www.teamlab.art/ew/way-of-the-sea-crystal (REPORTED)
- [sidefx] https://www.sidefx.com/docs/houdini/nodes/out/labs--vertex_animation_textures-3.0.html
- [epiciskm] https://forums.unrealengine.com/t/animbank-and-instanced-skinned-mesh-component/2734825
- [epicvat] https://forums.unrealengine.com/t/instanced-skeletal-mesh-animation-bank-example/2655952
- [nanitevat] https://forums.unrealengine.com/t/enabling-nanite-on-animtotexture-crowd-assets-causes-stretched-vat-animations/2623531
- [leak] forums.unrealengine.com/t/2742508 ; [refpose] /t/2743519 ; [iskmperf] /t/2658958?page=3
