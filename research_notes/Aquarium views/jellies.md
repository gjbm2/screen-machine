# Jellyfish (`jellies`), and the deep-sea candidate

1. **Build orange sea nettles first** (*Chrysaora fuscescens*), moon jellies second, as a separate tank. Never both in one tank: nettles eat moon jellies.
2. Nettles win on contrast (amber on blue), on engine safety (bells and arms can be drawn as opaque surfaces) and on time (the long arms never fall the same way twice). Moon jellies win only on simple motion.
3. A first scripted nettle, bell and arms from code alone, already reads as a sea nettle in a CPU-rendered still (§5). So no model has to be bought. It says nothing yet about motion.
4. The risk is the arms: about 350 simulated points per animal in Python, ribbons built on the GPU. The Python step ran in 1.4 ms for 20 animals on one busy laptop core.
5. The 32-byte animal record can't carry arm shapes. One new message type and one position texture are needed.
6. Pulse measured from Monterey footage: about 2.6 s per beat, width change 15 to 18 %, closed quickly, **held closed**, opened slowly. That is not the symmetrical in-and-out most animations use.
7. Unreal 5.9's order-independent transparency (AVBOIT) is off for our kind of mesh by default, and stores colour coarsely enough to risk bands in pale blue. The nettle design does not need it; moon jellies can avoid it by sorting.
8. "Exhausted in ten minutes" is right for a loop of pulsing bells, and mostly right for moon jellies. It is answered by the arms and the circulation, not by events. This stays a mood, not a story.
9. Verdict (lowered by the independent check): nettles **good until the arm spike passes**, superb is the ceiling; moon jellies **good**; deep sea **doubtful** until the TV test in Part B.
10. What kills nettles: arms that look like string or cloth in a 60 s clip, or that crawl and sparkle at 1280x720 internal resolution.

Marks: **V** = VERIFIED (source, code, image or API reply opened, or measured here), **R** = REPORTED (second hand), **G** = GUESS or my design choice. Engine paths are under `/mnt/c/Program Files/Epic Games/UE_5.9/Engine/`.

---

# Part A: `jellies`

## Which hero first

| | Sea nettles | Moon jellies |
|---|---|---|
| Across a lit room | Amber bells, near-black threads, cream arms on blue: strong in both hue and brightness (V, photos) | Pale blue-white on blue; low contrast unless side-lit (V, photos) |
| See-through layers | Bells nearly opaque from the side in the footage, with blue showing only through thin parts (V) | Everything is see-through: 2 to 4 layers per animal, crowds overlapping (V, footage) |
| What moves | Bell, 4 frilled arms, 24 tentacles, each trailing differently | Bell, short arms, a short fringe |
| Free model | None (V: Sketchfab search "sea nettle", downloadable, 0 results) | One, 5,484 faces, stylised (V) |
| Hardest part | Arm simulation and ruffles | Shading of translucent flesh |
| In ten minutes | Composition still changing | Seen it |

**Nettles first.** Their hard part is ordinary programming that can be tested on its own. The moon jelly's hard part is the engine's weakest area and our video link's weakest area together.

## 1 The picture

A field of smooth blue, brighter at the top. Eight to fourteen amber bells at different depths, **nearly all pointing down**, with cream frilled arms and dark threads streaming **up** and curving over in the current.

- The one to aim for: https://www.flickr.com/photos/21203533@N00/6655437173 (Monterey; V, looked at).
- Close detail, bell and frills: https://www.flickr.com/photos/21203533@N00/133024998 (V). Others by the same photographer: 133023254, 133024216, 9336523763 (V).
- Motion: https://upload.wikimedia.org/wikipedia/commons/9/94/Sea_Nettle_%28%22Chrysaora_Fuscescens%22%29%2C_Monterey_Bay_Aquarium.ogv (60.9 s, 960x720, CC BY 2.0; V, first 6.5 MB watched as stills and measured).
- Moon jellies: https://www.flickr.com/photos/37804979@N00/15757382421 (best; V), crowd on blue https://www.flickr.com/photos/8398907@N02/15874682484 (V).

## 2 Setting and composition

| | Value | Basis |
|---|---|---|
| World scale | **1.0**, life size. Needs the per-view scale the review already asked for | G |
| Tank behind the glass | 3.2 m wide, 1.4 m high, 0.9 m deep; larger than the 1.66 x 0.93 m window so animals come and go | G. Monterey's are up to 3,700 US gal and over 10 ft long (R) |
| Back | A flat, evenly lit blue panel. The care manual says translucent blue acrylic lit from behind gives the "infinite blue" look | V: AZA Jellyfish Care Manual, https://assets.speakcdn.com/assets/2332/aza_jellyfish_care_manual.pdf |
| Blue, top to bottom | sRGB (36, 85, 209) to (12, 33, 149), as filmed. About 0.12 to 0.03 of white in linear light, or 3.5:1 | V: measured in the footage; camera exposure unknown |
| Target on our screen | Keep that hue; raise the top to about 0.18 to 0.25 of white so it holds in a lit room, bottom not below 0.05 | G |
| Key light | One steady soft warm-white light from above and in front; the panel is the fill from behind | G, from the photos |
| Layers | Near 0.1 to 0.3 m behind glass: 2 or 3 animals, one cropped by the frame. Middle 0.3 to 0.6 m: 5 to 7. Far 0.6 to 0.9 m: the rest, tinted toward the panel colour | G |
| Water | Very clear. A few tiny specks at most; no fog volume, no caustics, no sun shafts | G |

At 2560 wide the picture has 1,542 px per metre at the glass. A 22 cm bell 0.3 m behind it, seen from 2.7 m, is about 305 px wide (V, arithmetic). That is half as many at the internal render size of 1280x720.

**Banding on the blue.** The panel spans about 60 blue codes over 0.93 m, so undithered steps would be about 15 mm tall, plainly visible at 2.7 m. `SMRgbToNv12.usf` already dithers by half a code (V). In a CPU test here (x265 8-bit, not our NVENC encoder) at the bit density of 120 Mbit/s, 2560x1440x60, most of that dither survived. At a sixth of that rate it was largely smoothed away: rows with no variation rose from 13 % to 70 % (V, this test only). Keep this view's bit rate high. That test covers one encode only. In the real path stream_service decodes the picture, scales it, sharpens it, dithers it again and encodes it a second time (V, `stream_service/plugins/sources/aquarium.py`), so judge banding on the TV.

## 3 Cast

| | Sea nettle (hero) | Moon jelly (second tank) |
|---|---|---|
| Count | 16 to 20 in the tank, 8 to 14 in frame (G; the best photo is denser) | 25 to 35 (G) |
| Bell | 12 to 26 cm. Wild adults at Monterey 19 to 35 cm; can reproduce at 15 to 20 cm (V, AZA) | 10 to 25 cm; up to 61 cm (V, AZA) |
| Height of bell | 0.81 D^0.72, D in cm: 7.0 cm at 20 cm (V, Yang et al. 2018, mixed species). Nettles are more domed; use 0.45 to 0.5 D (G, photos) | Yang's fit |
| Trailing parts | 4 oral arms up to 6 bell diameters, 24 tentacles in 8 groups of 3, dark red (V, AZA). Use 2.5 to 4 diameters so animals fit the frame (G) | 4 short frilled arms, a fine short fringe |
| Beat | About 0.38 Hz (V, one animal, two beats, below). Yang's mixed-species fit f = 1.1 D^-0.51 gives 0.24 Hz at 20 cm; the same paper has *C. pacifica* 0.40, *C. colorata* 0.49 Hz (V) | 0.24 +/- 0.11 Hz for mature animals (V, Biomimetics 11:810); 0.75 in Yang's smaller ones (V) |
| Speed | Under 2 cm/s against the flow, carried at up to 6 cm/s with it (V, Yang) | Same; about 1 cm per pulse at 6 cm (V, von Montfort 2023) |
| Place | Bell down, working against rising water, most of the time (V, AZA). In a lab tank with flow, mean heading 263 degrees, 270 being straight down; 86 % of frames pointed below horizontal (V, Oregon thesis, *C. fuscescens*) | All angles; many upright or tilted |
| Spacing | Even spread is the keeper's aim; crowding tangles arms (V, AZA). Bells at least 1.2 mean diameters apart, arms may cross (G) | Bells touch and slide past |

**Beat measured from the footage** (right-hand bell, 5.6 to 11.4 s; V, but only one animal, unknown size, handheld camera):

| Phase | Time | Width |
|---|---|---|
| Closing | 0.55 to 0.9 s | 134 to 114 px, then 142 to 116: 15 % and 18 % |
| Held closed | about 0.7 s | flat to within 2 px |
| Opening | about 1.2 s | slow, still widening until the next beat |
| Whole beat | about 2.6 s | |

Yang's amplitude fit, 0.25 D^0.9 cm, gives 18 to 19 % at 15 to 25 cm (V), which agrees. The 50 % pause published for 4 cm *Aurelia* (Gemmell 2013; V) sits at a different place in the cycle and should not be copied onto a big nettle. In the same frames the tentacle roots curl into small hooks as the rim closes. Copy that. The check followed a second bell in the same shot: about 2.5 s per beat too, but it closed over 0.8 s, by 16 %, and opened again **without a hold**. So vary the hold from animal to animal and beat to beat; don't give every bell the same pause.

## 4 Logic

**What serves already:** the clocks and day programme, the neighbour search, the pool and record machinery, and `Water` as a place to put a new flow field. None of the fish controllers fit: they steer by yaw and pitch, which fail for an animal that points straight down. Jellies need quaternions built directly from their axis.

**Flow.** Real stretch kreisels are wider than tall and usually turn as two gentle gyres (V, AZA). With x across the tank (-W/2 to W/2) and y up (0 to H):

    v_up  =  U cos(2 pi x / W) sin(pi y / H)
    v_x   = -U (W / 2H) sin(2 pi x / W) cos(pi y / H)

This rises in the middle, spreads at the top and falls at the sides, and conserves water. U = 4 to 5 cm/s. *C. fuscescens* behaved normally at 4 and 8.5 cm/s in the lab (V, thesis). Add a weak depth component and let U and the centre line wander by 15 % over 5 to 15 minutes (G).

**Bell controller, per animal (G, built on the measurements above):**
- Phase advances at f = 0.38 (D/20)^-0.5 Hz, +/- 12 % per animal and +/- 5 % per beat. Never synchronised.
- Width w(phase) = 1 - 0.17 s(phase). s rises over the first 27 % of the beat, holds to 53 %, and falls slowly to 100 %. The rim lags the shoulder by 6 to 8 % of a beat.
- Thrust along the axis during closing, set so mean speed through the water is 1.5 to 2 cm/s, plus 0.3 to 0.5 cm/s of sinking. Nettles sink when flow stops (V, AZA; the speed is G).
- **Emergent circulation:** where rising water equals swimming plus sinking, the animal hovers. That balance is stable only in the upper half of the rising column. **But the circulation does not close by itself (corrected; simulated by the check).** Near the floor the rising water is slower than swimming plus sinking, so an animal that arrives there facing down can never leave. With the numbers above, 400 points over two hours: **a third end up on the floor for good** (22 % at U = 5 cm/s, half at 4 cm/s or with the fastest swimmers). Either of two small changes cured it in the same model, with nobody stuck:
  - an animal below about 0.35 m turns to swim up. About 6 trips an hour, 68 % of animals in view; or
  - the flow turns in a thin layer at floor and ceiling, as a real tank's inlet jet makes it: replace sin(pi y/H) by 1 - |2y/H - 1|^8, and v_x to match.
  
  Use the first. It was a point model in two dimensions, with no arms, no crowding and hard walls.
- Turning comes from one side of the rim closing earlier. The nerve wave alone gives about 7 degrees per pulse in a 5 cm *Aurelia*, and on average 66 +/- 14 % of a turn happens during closing (V, Costello 2024, N = 23; the 56 % first given here was one example turn). Neither was measured on a nettle. The target axis is against the local flow, limited to 5 to 8 degrees per beat. The orienting took about 4 s in the lab stills (V).
- Soft push-apart between bells; soft walls at the glass and back.

**Arms and tentacles, in Python.** 4 arms of 16 points and 24 tentacles of 12 points: 352 points per animal.
- Follow-the-leader chains (Müller, Kim and Chentanez 2012; V, https://matthias-research.github.io/pages/publications/FTLHairFur.pdf). One pass, no stretch. Velocity correction: v_i = (p_i - x_i)/dt + s (-d_(i+1))/dt, with s about 0.9 (R).
- Drag toward the local water velocity, twice as strong across the strand as along it (standard for slender bodies). Time constants 0.15 s across, 0.30 s along, slight sinking (G).
- Water velocity = tank flow + a pulse behind each bell at closing + a slow swirl. Push points out of nearby bells.
- **Timed here:** 80 arms and 480 tentacles in plain numpy took 0.34 + 1.03 = 1.4 ms per step, no stretching, peak speed under 4 cm/s, 20 s run (V). Without bell collision or wakes; allow 2 to 3 ms with them (G).

**Rare events.** Each uses rules already above.

| Event | How often | What happens |
|---|---|---|
| Two animals tangle and part | About hourly | Two arms weakly linked for 1 to 3 minutes, then slide free. Keepers do see and undo this (V, AZA) |
| Feeding | Twice a day | A faint cloud of tiny prey; tentacles and arms shorten (V, AZA). In *C. quinquecirrha* the beat slowed 17 % and speed rose 87 % (R) |
| A nettle comes close to the glass | Every 10 to 20 minutes | From the wandering flow, not a script |
| Quiet spell | A few times a day | U falls 30 %, animals sink and spread |

**Over an hour:** the busy side changes as the centre line wanders. **Over a day:** the panel dims to a deep blue at night, not black. Constant gallery light made animals stay shrunken (V, AZA). **Over weeks:** animals grow a few percent a week, one retires and a small one appears (G). Save this state.

## 5 Assets, gaps, routes

| Asset | Source, licence | Size | Verdict |
|---|---|---|---|
| Sea nettle | Sketchfab, free | None (V) | **Gap** |
| "Chrysaora Fuscescens Jellyfish Rigged for Maya Animated Set" | TurboSquid 2530836, also CGTrader; $289 | About 15.7k polys, rigged, clips to 6 s (R) | Picture not seen (site refused). Maya rig, looping arms: wrong for us |
| "Jellyfish Chrysaora" | CGTrader, $29.90 | Low-poly, 90-frame loop (R) | Not seen. No |
| "Jellyfish Compass Red" | Sketchfab fb80656f608a4bde91934353d4510ea4, paid, marked NoAI | 10 clips (R) | Another species. No |
| "Simple Moon Jellyfish (Baked Animation)" | Sketchfab 3d911c511f2744ec9bfb99d46d2d6e14, CC-BY, **token needed** | 5,484 faces, 2048 textures, 1 animation, not live-coloured (V) | Glassy and stylised, no frilled arms. Poor beyond about 100 px |
| Blaschka glass moon jelly | Sketchfab 0640443120fe4dbaad45e5ab77b5ea72, CC-BY-NC-SA, token | 733,816 faces, no texture, static (V) | A scan of a glass model. Shape reference only |

This corrects the brief: paid nettle models do exist. I would still not buy one.

**Best route: script it.** Tested here with a throwaway Blender script (CPU, about 90 lines, first working version; static):
- *Good:* recognisable at once as a sea nettle. Scalloped rim, darker edge, frilled cream arms inside and above the bell, dark threads, right colours against the blue.
- *Wrong:* tentacles too evenly spaced and too smoothly curved; bell too brown and too see-through, so blue muddies the amber; a hard line where the inner wall shows through; frills too regular, like ribbon.
- *What it proves:* the form can be made without an artist. *What it does not:* motion, or Unreal's look. The pictures are `/tmp/claude-1000/s/149038344333/scratchpad/jelly/vid/nettle0.png` and `nettle1.png`, with the script in `../py/nettle_bpy.py`. They are temporary and will be lost.

**Parts to generate:**
- **Bell:** a surface of revolution with 32 lappets and 8 sense-organ notches; outer and inner wall. Colour from a painted-by-code map: golden top, faint star of radial streaks, dark rim, fine freckles.
- **Arms:** 3 ruffled membranes around each centreline, wide near the bell and tapering, with three ruffle wavelengths and gaps. Edges paler and more opaque than the root.
- **Tentacles:** flat strips turned toward the eye.
- Budget: about 12k triangles for the bell, 15k for arms, 2.5k for tentacles; 30k per animal, 0.6 million in all (G).

**Likelihood of reaching the bar (G):** at 2.7 m, 80 %. At 1 m, 55 %; the bell's surface is what would look generated. If so, bake colour from the CC BY photos, with credit.

**Token:** nettles need nothing from Sketchfab. Moon jellies would also be scripted, so a token adds nothing essential.

## 6 Engine

**What Python sends.** The existing 32-byte record carries position, axis, beat phase, size of beat, and one-sided closing (in `bend`). It can't carry arms. Add a message type for strands: 352 points x 8 bytes = 2.8 KB per animal, 56 KB per tick for 20, 3.4 MB/s at 60 Hz (V, arithmetic). Use 16-bit integers relative to the bell over +/- 2.5 m, which resolves 0.08 mm. **Do not use half floats:** beyond 1 m they step by about 1 mm, more than a pixel.

**What the plug-in does.** Uploads the points to a small 32-bit float texture, keeping this tick's and the last tick's. `UTexture2D::UpdateTextureRegions` exists (V, `Source/Runtime/Engine/Classes/Engine/Texture2D.h:299`). Our plug-in does not do this today; it is new C++.

**What the GPU computes.** Vertex shader: a smooth curve through the points, strip width, ruffles, tentacle flutter and root hooks. Every one is evaluated twice, now and previous, through `PreviousFrameSwitch`, as the fish already do. Without the previous position the upscaler smears the arms.

**Draw nettles opaque.** The background is a formula, so a surface can fake thinness: colour = mix(panel colour at this pixel, lit flesh, opacity). That needs no transparency, sorts correctly and gives exact motion vectors. It is wrong only where another animal is behind the thin part, which shows blue instead. From the side the footage bells are close to opaque, so this should rarely be noticed (G; check in the spike). For the nearest 2 or 3 bells, a real translucent outer wall lets you see the arms inside.

### Translucency in 5.9

| Question | Answer (all V, from source) |
|---|---|
| Is AVBOIT there and on? | `r.OIT.Method` defaults to 1 (AVBOIT), but `r.AVBOIT.NonNanite` is **0** and `r.Nanite.AllowTranslucency` is 0. Our instanced meshes get ordinary sorting unless we set `r.AVBOIT.NonNanite 1` |
| How fine is it? | Depth stored at 1/8 resolution in 128 slices. Layers in one slice lose their order; edges step at that size; thin threads block light poorly. `Source/Runtime/Renderer/Private/OIT/AVBOIT.md`, `AVBOIT.cpp` |
| Limits | Materials must not read the scene behind (no refraction). Vertex-animated meshes work |
| Colour | Accumulates in R11G11B10, without dither. Blue has 5 mantissa bits, so steps of 1.6 to 3.1 %. In my encode test, rounding a pale-blue ramp this way raised the largest row-to-row step in blue from 0.20 to 0.63 of a code. A risk for moon jellies, not proof of visible bands |
| Alternative | Translucent instances are drawn in the order given (`bPreserveInstanceOrder`, `Source/Runtime/Engine/Private/InstancedStaticMesh.cpp`, about line 1326). So we sort the animals far to near ourselves |
| Inside one bell | Draw the inner wall, then the outer wall, as two components. Correct for a bell. `r.OIT.SortedTriangles` does not support instanced meshes |
| Lighting | Our own emissive shading: panel light through the flesh + soft key + bright rim. Cheaper and more controllable than the engine's blurry volume mode |

**For moon jellies: sort them ourselves; keep AVBOIT as the fallback** for bells that interpenetrate.

### Ghosting under the upscaler (TSR)

- Opaque surfaces with correct previous positions are the well-supported case. Translucent ones can write motion vectors too (`r.Translucency.Velocity` 1 plus the material's own switch), but only one per pixel, and only above an opacity threshold (V, `Shaders/Private/MaterialTemplate.ush`). Overlapping moon jellies therefore smear or shimmer where layers move differently.
- Speeds are kind. 2 cm/s at the glass is 0.5 px per frame, and the rim at closing about 0.75 (V, arithmetic). Mild ghosting at worst (G).
- **The real danger is thin threads.** A 1.5 mm tentacle 0.5 m back is about 2 px in the output, 1 px internally. Never draw one thinner than 1 internal pixel; fade it toward the panel colour instead. TSR's thin-geometry detection is off by default (`r.TSR.ThinGeometryDetection` 0) and is for opaque surfaces only (V). Try it.
- Avoid dithered opacity on arms; it crawls. Use solid strips with modelled frilly edges.

**Cost.** No measurement; nothing was run on a GPU. The scene has no reef, no fog volume, no Lumen need, and few pixels covered, so it should be well under the reef's cost (G). If not, render at 67 % internal resolution, since sharp threads matter more here than anything else.

**Cheaper fallback for arms:** simulate 8 tentacles and interpolate the other 16; 200 points per animal.

## 7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Bells pump evenly in and out, like a toy | The measured curve: quick close, hold, slow open; rim lags | Plot width against time beside the table in §3 |
| Bells beat together, or in one direction | Separate rates, per-beat jitter | Phase spread stays uniform over an hour |
| Arms wave like seaweed (a sine moving down a strip) | Simulated centrelines; ruffles only in the shader | Freeze two animals: no matching curves |
| Tentacles evenly spaced and equally long | 3 per group, lengths varied 3:1, some short or lost | Compare with photo 133024998 |
| Everything points up, as in cartoons | Bell down against rising water | At least 80 % of headings below horizontal |
| Animals slide with no cause | Arms always trail the water's motion relative to the bell | Drift arrows over a clip: arms agree with them |
| Flat blue looks like a screen saver, or bands | Top-to-bottom gradient, dither, a few specks, slight vignette from the panel edge | Photograph the TV; look for steps at 1 m |
| Threads sparkle | Width floor and fade | Freeze the world and watch 5 s: nothing may twinkle |

## 8 First spike

1. In Python alone: 18 animals, flow, beats and strands. Draw centrelines to a plain 2D video, 60 s. Costs no Unreal work and tests the circulation and the arms' weight.
2. In Unreal: one bell and its arms on the blue panel, fed by that simulation, at 1280x720 internal, through the real encoder to a TV. Then all 18.
3. Play it beside the Monterey clip at the same size, viewed from 2.7 m and 1 m.

**The view is killed as nettles** if, after three rounds on the arms, a viewer picks ours as fake within ten seconds because of how the arms move, or threads still crawl at 67 % internal resolution. The result does not transfer: moon jellies would then need their own spike on translucent flesh.

## 9 Verdict

**Good until the arm spike passes; superb is the ceiling** (lowered by the check: nothing has been seen moving, and the circulation needed a fix). It has the strongest single image on the list after the reef, a form that code can make, a cheap frame, slow motion, and a mid-bright picture that suits the TVs. Moon jellies alone: **good**.

**Shared with other views:** per-view scale and water colour (all views); the strand simulation, message and texture (kelp fronds, anemone, goldfish tails, comb-jelly tentacles); direct quaternion pose; two-gyre flow. Not shared with the reef: sun, caustics, fog.

## 10 The owner's questions

**Ten seconds:** colour. Orange on blue, arms pouring upward, and the slow beat.

**Ten minutes, and the reviewer who says they are exhausted.** He is right about the bell: one beat tells you all of it. He is right about most screen jellyfish, because their arms loop. Three things differ here:
- The picture is made by the arms, and they are simulated. Which arms cross, and where the gap of clear blue falls, does not repeat.
- The animals travel. They rise, hang, spill over and return (once the floor rule in §4 is in), so the same one comes back at another depth and size.
- Nothing asks to be followed. People look at a fire the same way.

Events won't rescue it if the arms are dull. **Test:** leave the 18-animal spike on in the room for an evening. If it is not looked at after the first ten minutes, he was right, and jellies should be an occasional mode.

**Tenth week:** individuals have grown, one has gone, a small one has arrived; nights are deeper blue. This is weaker than the reef, which has characters. I expect it to be chosen for a mood, not left on all day (G).

**In a lit room:** yes. This is one of the better candidates: mid-bright, strong colour contrast, no dark areas for the TV to dim. Moon jellies are weaker by day.

**Second screen:** at first, a second window on the same wide tank, 4 m along, with its own animals and the same blue. Later, moon jellies as a neighbouring tank, which is how real galleries must do it. Animals do not need to cross between screens.

---

# Part B: `deep-sea`, a candidate only

**1 The picture.** One or two glassy comb jellies hanging in near-black, with thin lines of rainbow running down eight rows of combs. References (V in the evidence as API results; CC-BY-NC, reference only): iNaturalist observations 64280868 and 157926395 (*Bolinopsis*), 60303138 and 53262923 (*Beroe*).

**2 Setting.** Life size or up to 1.5x. Background not black but a deep blue-black gradient, one light from the side. Target background 0.3 to 1 % of white, animals 10 to 60 %. This is presented as an aquarium's dark tank, so a lamp is honest. In the real deep there would be no light to show the combs.

**3 Cast.**

| Animal | Count | Facts |
|---|---|---|
| *Bolinopsis* or *Mnemiopsis* (lobed) | 3 to 5, about 10 cm (G) | Comb groups beat together (V) |
| *Beroe* | 1, about 10 cm (G) | Rainbow comes from the comb structure and shifts as the combs beat (V, Welch et al. 2006) |
| Bloody-belly comb jelly, *Lampocteis* | 1, rare | At most 16 cm, 250 to 1,500 m (V, MBARI) |

Their beating covers seconds between strokes up to around 20 per second (V, *Pleurobrachia*). Speeds under 2 cm/s (G). No jellies in this tank: the reviewers' view is one with its own hero.

**4 Logic.** Slow glide and turn; eight comb phases with a wave running down each row. Real flashes are rare, about 5 an hour at a 4,700 m lander (R), and blue at about 487 nm (V). So do not have glowing animals pulsing constantly. Hour and day: almost nothing changes, which is a weakness.

**5 Assets.** All need a Sketchfab token.

| Model | Licence, size | Verdict |
|---|---|---|
| Comb Jellyfish baf5d972e1874f9db95fe6bb415c2e37 | CC-BY, 6,932 faces, 1 animation (V) | Diagrammatic. No |
| 3 X Lobate Comb Jellies 45e79262054a4fffafe8916430ce2309 | CC-BY, 54,502 faces, 2048, static (V) | **No** (corrected). A classroom display: a cartoon rock, signs and text boards, with a few small crude jellies round it. The face count is for the whole display |
| Class Nuda (*Beroe* group) d6d71631825647309beebdfa81460281 | CC-BY, 121,210 faces, static (V) | **No.** The same kind of display |
| Aulacoctena 556bf237e52049db91647e5be78de2a7 | CC-BY, 250,000 faces, 4096, static (V) | Real scan, less familiar animal. The only one of the four worth having |

So a token gives no usable *Bolinopsis* or *Beroe*. Script the body and combs from photographs; the form is simple. About 60 % likely to reach the bar (G). Each would span 150 to 250 px.

**6 Engine.** Two or three sorted clear layers plus a comb shader: rainbow colour from viewing angle and comb tilt. The record holds one phase; the eight rows need only offsets. The engine is not the obstacle; the picture path is.

**7 What gives it away.** Grey instead of black; bands around the animal; a halo that follows it; combs that glow like LED strips instead of glinting; constant flashing.

**8 First spike: the near-black test, on both real TVs.** It needs no Unreal. In linear light, one 8-bit code is a 33 % step at code 3 and 12 % at code 8, against 1.1 % at code 200 (V, arithmetic). My x265 test left dither in some near-black rows but not others: 40 to 43 % were flat at our full bit density, 64 to 66 % at a sixth. NVENC and the TV may do better or worse.

Make one 1440p60 test clip and send it **through the real path**: our encoder at the live settings, stream_service, the TV's `/display` page. Not a file played from a stick. TV in its normal picture mode, screen warmed up 10 minutes.

| Patch, 60 s each | Shows |
|---|---|
| A. Vertical ramp, code 0 to 16, full height, dithered by 0.5 code | Banding |
| B. The same with 1 code of fresh noise each frame, and with fixed noise | Whether grain hides bands, or crawls |
| C. The real candidate: blue-black (1, 3, 8) to (3, 10, 24), dithered | The actual look |
| D. As C, with a 12 cm soft ellipse at code 200 drifting at 3 cm/s | Halo, and local dimming pumping |
| E. As C, with specks 2 to 3 px wide at code 20 to 40 | Whether faint detail survives |
| F. Flat code 4 for 10 minutes | Whether the TV dims itself or shows clouding |

View each from 2.7 m and 1 m, in a dark room and with normal evening lights. Film D with exposure and focus locked.

**Pass, all four:**
- no steps visible in B or C from 2.7 m;
- in D, the background 30 cm from the ellipse changes by less than 10 % on the locked film, and no edge follows it;
- specks in E stay steady, neither vanishing nor blinking;
- with the lights on, C still reads as deep water, not a grey panel.

**Kill:** any visible halo or pumping in D, since local dimming can't be turned off. Bands alone are not final: try grain and a higher bit rate once. If it only passes in a dark room, it is a night mode at most.

**9 Verdict: doubtful.** A lovely object on the worst possible ground for this hardware. It shares sorted translucency with moon jellies. **Better home:** put comb jellies on the lit-blue panel as a guest dressing of `jellies`, if they still glint there.

**10 The owner's questions.** Ten seconds: running rainbows in the dark. Ten minutes: little more. Tenth week: rarely chosen. Lit room: probably fails, because the matte screen lifts black to grey (G). Second screen: the same darkness with one animal, or left as art.

---

## Sources for the numbers

- Yang, Lemons and Hu 2018, Theor. Appl. Mech. Lett. 8:147 (large jellyfish at Georgia Aquarium).
- von Montfort et al. 2023, Sci. Rep. 13:9760. Gemmell et al. 2013, PMC3816424. Costello et al. 2024, Bioinspir. Biomim. 19:026005. MDPI Biomimetics 11:810.
- University of Oregon thesis, ch. III, *C. fuscescens* in a pseudokreisel (scholarsbank).
- Prey response of *C. quinquecirrha* (R): https://link.springer.com/article/10.1007/s002270100558
- Arms slow swimming a great deal in simulation (R): Miles and Battista 2019, arXiv 1908.04202. This is why speed is set directly and not derived from thrust.

---

## Independent check, 23 Dec 2026

A second reader tried to break this note. Listings, papers, source and scripts were reopened and the circulation was simulated. No engine run.

**Confirmed**
- Photo and video licences: the five nettle photos, the best moon jelly photo and the Monterey clip are CC BY 2.0.
- The beat measurement reproduces, for that one animal. Yang's fits, *Chrysaora* rates and the 18 to 19 % closing agree with the paper. The lab heading of 263 degrees and 86 % agree with the thesis.
- The strand step: 1.2 ms for 20 animals here, no stretch, peak 3.8 cm/s.
- The flow formula conserves water. Message size, number format, pixel and code-step arithmetic.
- Engine: AVBOIT is the default method but off for non-Nanite meshes; 1/8 resolution, 128 slices, R11G11B10 without high precision; instances of a translucent mesh keep their given order.
- The Blender still does read as a sea nettle. It also looks brown and glassy, as the note says.

**Corrected in place**
- "The circulation follows from the equations" is wrong with the numbers given: a third of the animals settle on the floor. A one-line rule fixes it.
- Two of the three comb jelly "shape sources" are cartoon classroom displays. The Blaschka scan has half the faces stated.
- 56 % of a turn during closing was a single example; the mean is 66 %.
- A second bell shows no held-closed phase, so the hold is not a rule.
- The banding test missed the second encode and the sharpening in stream_service.
- Nettles lowered from superb to good until the arm spike.

**Unproven**
- That the arms look real in motion, and that opaque nettles pass for see-through ones: the two claims everything rests on.
- All GPU costs, crawl on thin threads, and banding on the real TVs.
- The beat for a known size of nettle. The paid nettle models were not seen.
- Everything in Part B's picture path, until its test is run.
