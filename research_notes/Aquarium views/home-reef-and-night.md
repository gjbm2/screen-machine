# Living-room reef tank, and the reef's dusk and moonlight

**In ten lines**

1. `home-reef` is **doubtful until one test passes**: a bubble-tip anemone, moving, with a clownfish pushing through it, in plain white light, beside a real clip. Section A8 says exactly how.
2. The target picture exists and is free to compare against: a static 1080p clip of black ocellaris in a bubble-tip anemone (Commons, CC BY-SA 3.0). It is about 2.7 times finer than our screen needs.
3. At life size a tentacle is about 9 px across and 60 to 100 px long. The hard part is less surface detail than flesh, crowding and movement.
4. Tentacles in a tank wander slowly (under 0.2 Hz) and mostly independently beyond 15 to 30 mm. The reef's shared 0.43 Hz sway would look wrong there.
5. No usable anemone or fleshy coral model was found, free or paid. One tentacle generator of our own covers the anemone, torch, hammer, Goniopora and zoanthids.
6. The blue-light glow can be drawn with no engine work: bake each material's colour under white light and under blue light, then blend. A glow added as emission would look fake.
7. The reviewer is right that you would not see coral glow by moonlight, but the reason is that moonlight is too dim for colour vision. The coral shader's constant glow term must be dimmed with the sun.
8. The reef's dusk is the strong find: about an hour of real, minute-by-minute documented events around sunset, using the reef and most of the cast already in build.
9. Moonlight is good if it is kept readable like film moonlight. Real moonlight would be a black screen. It needs a check on the real TVs.
10. The reef's sun, water and sky colours are fixed inside the shaders, so any time of day needs those moved to live parameters first.

Marks: **V** = VERIFIED, source, code, clip or image opened. **R** = REPORTED, search summary or second hand. **G** = GUESS, including design choices and things from memory. "Calc" is my own arithmetic from the stated inputs.

**The list changed while I worked.** `docs/AQUARIUM_VIEWS.md` section 1, as agreed with the owner on 23 Dec, still has `night-reef` as a view with "glowing corals, plankton sparks, an octopus, lionfish", and `home-reef` with tangs and a cleaner shrimp. Folding the night into the reef is only a recommendation there (V). My brief dropped the octopus, seahorse and mandarin fish, so they are not covered. Glowing corals by moonlight would be an artistic choice, not a real sight (part B4).

---

# Part A. `home-reef`: the living-room reef tank

## A1. The picture

One bubble-tip anemone (*Entacmaea quadricolor*) fills the middle third of a tank at life size. It has cream translucent bases, brown shafts and pale pink tips, with a pair of clownfish nested in it. Around it are a few other soft-tentacled corals on dark rock with black-blue water behind. Early evening is blue-white; later the white fades and the corals carry the colour.

| Reference | What it gives | Mark |
|---|---|---|
| Commons, `File:Wuppertal - Zoo - Amphiprion ocellaris 02 (0) ies.webm`, CC BY-SA 3.0, 1920x1080, 25 fps, 44.7 s, camera still | **The target.** Finger-shaped tentacles with small pale-pink tips, barely swollen, in white light, with a clownfish | V; the species name is my identification by eye |
| Commons, `File:Wuppertal - Zoo - Premnas biaculeatus 01 (0) ies.webm`, CC BY-SA 3.0, 20.7 s | Long tentacles with a clownfish pushing about inside. The reference for contact | V |
| Commons, `Amphiprion frenatus 2016 8 29.webm`, CC BY 4.0, 20 s | A tank under strongly blue light: the white bar turns blue, the reds go nearly black | V |
| iNaturalist observations 215178198, 392527685, 329058866 (CC BY); 546 CC0 or CC BY *E. quadricolor* records in all | The same species with fully swollen bulbs: fine radial stripes, a magenta or pink nipple | V |
| Commons, `Coral (Euphyllia glabrescens), Anilao, Filipinas, 2023-08-22, DD 04` and `64`; `Coral (Euphyllia ancora) ... DD 292`, CC BY-SA 4.0, about 50 MP | Torch and hammer coral: brown shafts with white ball or anchor tips | V |

Gap, partly closed by the check: Commons, `Fluorescent coral in aquarium.jpg`, CC BY-SA 4.0, 6,000 px wide, shows one stony coral glowing green on black (V, looked at). It has no blue in it, so it was probably taken through a filter: use it for how the glow follows the polyps' form, not for how a blue-lit tank looks. No open photograph of a whole tank under blue LEDs was found.

## A2. Setting and composition

- **World scale 1.0**, not the reef's 1.6. The glass is the picture: 1.66 x 0.93 m. A tank 0.6 m deep behind it holds about 900 litres (calc).
- Water behind flat glass looks nearer by the refractive index, 1.33. Model a 0.6 m deep tank as 0.45 m deep. This is cheap and true for a viewer near the axis (calc).
- **Pixels** (calc; eye at 2.75 m):

| Thing | Size | 4K output, 0.3 m behind the glass (2,085 px/m) | Drawn at 1440p (1,390 px/m) |
|---|---|---|---|
| Anemone | 0.25 m | 520 px | 350 px |
| Clownfish | 75 mm | 156 px | 104 px |
| Tentacle, across | 5 mm | 10 px | 7 px |
| Swollen bulb, if that form is used | 12 mm | 25 px | 17 px |
| Bulb stripe | 0.6 mm | 1.3 px | 0.8 px |

  The laptop's 2560x1440 render gives at most 1,542 px/m at the glass, so it never reaches the brief's 1,700. The stripes are at the limit: bake them, and let mipmaps soften them.
- **Layers.** Front: 0.1 m of sand and one low rock, partly out of frame. Middle, 0.15 to 0.30 m in: the anemone, a little left of centre on a rock shoulder. Back, to 0.45 m: two rock islands with a gap of open water. Then a back panel, dark blue to black.
- **Light.** One overhead fixture with two lamp colours, white (about 14,000 K) and royal blue (about 450 nm). Ripples on the water make sharp moving caustics at this depth. Short water path: almost no haze, no sun shafts.
- **Surface.** Crop the picture below the waterline. Then there is no meniscus, pump or lamp to model (G, recommended).
- **Target brightness** (measured on the target clip, linear, V): median 0.034, 90th percentile 0.46, 99th 0.84, mean 0.13. Colours, linear RGB:

| Tip | Mid shaft | Base | Rock | Sand | Open water |
|---|---|---|---|---|---|
| .177 .136 .121 | .197 .093 .033 | .230 .158 .104 | .026 .044 .044 | .27 .54 .50 | .010 .020 .017 |

  For a TV in a room, lift the median to about 0.05 and keep sand under 0.6 (G).

## A3. Cast

Sizes and habits in this table are from memory (G) unless marked.

| Species | Count | Size | Speed and beat | Place and habit |
|---|---|---|---|---|
| Ocellaris clownfish, *Amphiprion ocellaris* | 2 | 75 and 55 mm | Hover with a waggle; short darts | Never more than about 0.3 m from the anemone. The larger leads |
| Banggai cardinalfish, *Pterapogon kauderni* | 3 | 60 mm | Nearly still, fins spread | Mid-water near the anemone, 0.1 m apart |
| Yellow tang, *Zebrasoma flavescens* | 1 | 120 mm | 1 to 2 body lengths/s, rows with its pectorals | Circles the rock, picks at it; about 250 px |
| Firefish, *Nemateleotris magnifica* | 2 | 60 mm | Hovers, flicks its dorsal spine | 0.1 m over the sand; bolts into a hole |
| Bubble-tip anemone | 1 | 0.25 m, 250 to 300 tentacles | See A4 | Centre |
| Torch and hammer coral, *Euphyllia* | 3 heads | 0.10 to 0.15 m | Slower, stiffer | Right-hand rock |
| Goniopora or star polyps, zoanthids | 3 patches | 0.10 m | Small, quick tremble | Rock faces |

Clownfish in an anemone, by day and night:

- *A. ocellaris* takes *E. quadricolor* in home tanks although it is not one of its usual wild hosts (G, from memory). The target clip shows the pairing.
- At night the pair stays in the anemone and spends most of the time moving, fanning and wedging themselves in. Measured for *A. bicinctus* with *E. quadricolor* (Szczebak 2013, J Exp Biol 216:970, abstract, V).
- *E. quadricolor* partly closes its disc in the dark; heads poke out while tails fan among the tentacles (Herbert 2017, PMC5529556, V).

**Shrimps, the short note.** A paid cleaner shrimp looks good: Nestaeric, Fab `367000e5-d0a1-4ac8-a117-3234b0e1e2da`, £33.59, rigged, GLB 34 MB (V, listing and pictures). The cost is the legs. Our 32-byte record has no bones. It would need Unreal's instanced skinned meshes driven at run time, about 40 to 60 bones, and a foot-planting walk in Python. That buys an animal of about 5 cm, 85 to 100 px. A shrimp that stands still and only sweeps its antennae could be done with a vertex shader (G). Leave shrimps until the view exists.

## A4. Logic

**What serves already** (V, `aquarium/service/world/brain.py`): `_anemone` (hold and move within a dome over the anemone, about 10% excursions, dive and hide on fright), `_hover` for the cardinalfish, `_resident` for tang and firefish. `programme.py` has random event clocks. Neither knows the time of day.

**How real tentacles move.** I tracked points on two clips. Scale comes from an assumed fish length, so allow 20 to 30%. About two thirds of points were lost, which favours slow ones: treat these as lower limits (V as measurements of those clips).

| | Short tentacles (the target clip, 33.6 s of it) | Long tentacles (Premnas clip, 20.7 s, two scale settings) |
|---|---|---|
| Wander, rms | 0.7 mm (90th pct 1.4) | 8 to 12 mm (90th pct 15 to 17) |
| Range over the clip | 3.4 mm (90th pct 7.8) | 28 to 40 mm (90th pct 47 to 58) |
| Speed, median | 0.4 mm/s (90th pct 2.0) | 3 to 4 mm/s (90th pct 8 to 10) |
| 90% of displacement power below | 0.18 Hz | 0.10 Hz |
| Velocity correlation at 3-8 / 8-15 / 15-30 / 30-60 mm | .48 / .23 / .17 / .14 | .7 / .50 / .3 / .2 |

In flow, published work adds this. Tentacle velocity leads the water by about a quarter period because of elasticity, most strongly below 3.2 cm/s (Malul 2020, Proc R Soc B, 10.1098/rspb.2020.0180, abstract V). On a wave-swept reef tentacles flutter at the wave frequency (R, SICB abstract). So the reef's sway is right for the reef and wrong for a tank.

**The clownfish push, as seen in the Premnas clip (V).** The fish nests in a hollow. Tentacles lie over its body and hook across its flank. They slide along it rather than spring apart. The hollow stays open for some seconds after it leaves. The fish turns in about 0.4 s.

**New controller: tentacle strands** (design, G). 250 to 300 tentacles of 10 nodes, in Python with numpy at the world's tick:

- Over-damped: each node moves by `dx = dt * (F_shape + F_flow) / gamma`, then constraints. No momentum, so no bounce.
- Shape: `F_shape = k * (x_rest(t) - x)`, with `gamma / k` = 1.0 s near the base and 2.5 s at the tip. This sets how slowly the hollow closes.
- Rest shape wanders: each tentacle's bend angles follow `d(theta) = -theta/T dt + s * sqrt(2/T) dW`, T = 5 to 10 s. The noise is blurred over neighbours with an 18 mm length. Set `s` to match the table.
- Flow: a pump current of 2 to 5 cm/s with slow swings, drag by local speed, about 0.7 at the canopy edge falling to 0.2 inside.
- Fish: each clownfish is three ellipsoids along its bent body. A node inside one is pushed to the surface plus the tentacle radius, and keeps 60 to 80% of the fish's sideways slip. That friction is what drapes tentacles over the fish.
- Length constraints, 3 passes; tentacle-to-tentacle separation by a coarse grid, 1 pass.
- The fish must feel it too: slow it to about 40% inside the canopy, and let it settle in the hollow.

**Events and time**

- Minutes: the tang passes, a clownfish goes out for a speck and returns, the pair swap places, a firefish bolts.
- Rare, once in one to three evenings: the anemone shrinks and re-inflates over 10 to 20 minutes. It needs a size parameter per tentacle. Feeding time: a drift of food, and everything comes up (G).
- An evening: white and blue at 18:00, white fading out over an hour, blue only from about 21:00, then a dim blue "moon" with the fish asleep and the anemone half closed (G).
- Weeks: nothing grows unless we do it on purpose. A slow walk of the anemone's place by a few centimetres would be real (G).

### Fluorescence: the data

Peak excitation / emission in nm, and quantum yield (V: Alieva 2008, PLoS ONE e2680, table in PMC2481297, and the FPbase API):

| Protein | From | Ex / em | Yield | Colour |
|---|---|---|---|---|
| eqFP611 | *Entacmaea quadricolor*, our anemone | 559 / 611 | 0.45 | Red |
| amilCFP | *Acropora* | 441 / 489 | 0.90 | Cyan |
| sarcGFP | *Sarcophyton* leather coral | 483 / 500 | 0.96 | Cyan-green |
| amilGFP | *Acropora* | 503 / 512 | 0.67 | Green |
| Kaede | *Trachyphyllia* | 508 / 518, turns to 572 / 580 | 0.88, 0.33 | Green to orange-red |
| EosFP | *Lobophyllia* | 506 / 516, turns to 571 / 581 | 0.70, 0.55 | Green to orange-red |
| zFP538 | *Zoanthus* | 528 / 538 | 0.42 | Yellow |

In living tissue the yield is lower: 4 to 6% in three strongly glowing specimens, under 1% for the red of chlorophyll (R, Mazel 1997, 10.1117/12.266450).

**What that means under a 450 nm lamp** (calc: modelled band shapes, 70% peak absorption; those inputs are G). Luminance against a white card under the same lamp:

| | Cyan 477/495 | Green 503/512 | Green 512/524 | Yellow | Red | Brown tissue, no glow |
|---|---|---|---|---|---|---|
| Upper limit: purified protein's yield, half the light escaping | 1.3 | 0.9 | 0.35 | 0.06 | about 0 | 0.03 |
| **With Mazel's 4 to 6% measured on living coral** | 0.2 to 0.3 | 0.11 to 0.16 | 0.06 to 0.09 | 0.01 to 0.02 | about 0 | 0.03 |

- The first version of this note used only the top row, which contradicts the living-tissue figure just above it. Use the lower row as the honest starting point.
- So a strongly glowing coral is a good deal **darker** than the sand beside it, but 3 to 10 times brighter than brown tissue, and green on deep blue. It stands out by colour, not by brightness.
- Red proteins are barely excited by 450 nm directly. Hobby pictures of red corals rely on some violet, cyan or white in the lamp, or energy passed on from green proteins (G). So keep 5 to 10% white in "blue" mode for reds and for the clownfish.
- Both the lamp's blue and the glow's greens lie outside the TV's sRGB range (calc). Clip greens to R = 0, G = 1, B = 0 to 0.3 in hue and hold them at linear 0.25 to 0.5. This is a chosen look, two to four times stronger than the measured efficiency supports.

**How to draw it.** Every light in the tank has one of two spectra. For each material compute, offline, the colour the eye sees under each lamp, reflection plus re-emitted light:

`C_L = integral[ L(w) R(w) xyz(w) dw ] + integral[ L(w) a(w) dw ] * q * integral[ e(w) xyz(w) dw ]`, turned to RGB and divided by the lamp's white-card luminance

Here `a` is absorption by the pigment, `e` its emission shape, `q` the escaping yield (0.04 to 0.06 measured; up to about 0.3 as a chosen look). Bake `C_white` and `C_blue` as two base-colour textures and use `lerp(C_white, C_blue, mix)`. Send the lamp as neutral white light with the right strength. Shadows, caustics and bounce light then act on the glow correctly, which emission can't do. Limits: base colour stops at 1, so scale the set to its brightest; bounced light is treated as lamp light, a small error.

## A5. Assets, gaps, routes

Sketchfab search works without a token; downloads need one. No token was found in `~/.config/screen-machine` (V).

| Asset | Source, licence, id | Data | Verdict from its picture |
|---|---|---|---|
| Snakelocks Anemone, PortMatt | Sketchfab, CC BY-NC, `7e7d9128415448438ffc5f5da019bd81` | 31k faces, 1K, animated | Plain, game-like. No |
| Rock-pool anemone scan, jtressle | Sketchfab, `a0d2cd71cab745aa90a860507d352622` | 160k, static | Not this kind. No |
| Golden anemone, Xavi | Fab, £5.46, `dfcc11da-3314-4e4f-9bd4-82384dde063c` | Low poly, static | No |
| Translucent Pink Coral Anemone, 4DMax | Fab, $5.99 | Static | Cold-water form, probably AI-made. No |
| Lobophyllia, sgfrance | Sketchfab, BY-NC-SA, `e5632c071dce4574bb73f7eee79b0d40` | 439k, 4K, dead skeleton | Good skeleton, no flesh |
| Goniopora, Smithsonian | CC0, `6b652ae52c4d4232b26cfb5b900f7d8a` | Dead skeleton | As above |
| Steinhart reef wall, vizstudio | Sketchfab, BY-NC, "Philippine Reef Buddha Wall" | 345k, static | Possible backdrop rock only |
| **Orange Clownfish, Nestaeric** | Fab, £28.12 personal, `e0bfc032-f9ce-4a26-af75-56993b10bc87` | Rigged, animated, GLB 15 MB | Very good. Would cover 156 px |
| Animated clownfish, ernielo18 | Sketchfab, BY-NC, `fd393e0b695842629bc8e861d6499c09` | 5k faces | Game-grade. No |
| Our own clownfish | `sm-aquarium/assets/fish/clownfish/clownfish.glb` | Static, moved by shader | Not judged at this size |

**Flat gaps:** a live bubble-tip anemone; live torch, hammer, Goniopora, zoanthids. Searches by those names and by *Entacmaea*, *Heteractis*, *Stichodactyla* returned nothing usable.

| Route for the anemone | Chance of reaching the bar (G) |
|---|---|
| **Our own tentacle generator** (A8) | About 40 to 50%. The only route that can also move |
| Photogrammetry of a live one | Under 10%. It moves, it is thin, it is see-through |
| AI image to 3D | Under 10%. Fuses tentacles into a lump and can't be animated |
| Buying one | None found |

**Without a token:** everything the view needs: generator corals, our fish, rock. **With one:** nothing decisive for this view, only live-coloured scans to sit behind. The £28 clownfish is worth buying only if the test passes and ours fails beside the photo.

## A6. Engine

| Need | Does 5.9 have it | We write | Cost and fallback |
|---|---|---|---|
| Move 3,000 strand nodes each frame | Runtime texture updates: `Source/Runtime/Engine/Classes/Engine/Texture2D.h:299` (V) | A new message type: 3,000 x 3 x 16-bit is 18 kB a tick, about 1.1 MB/s at 60 (calc). Current and previous textures | Tiny. Fallback: pass fish positions, now and 0.2 and 0.6 s ago, and push tentacles in the shader. Good enough for the reef's distant anemone |
| Bend meshes along strands | World position offset works on Nanite within a stated limit: `Shaders/Private/Nanite/NaniteClusterCulling.usf:152` (V) | A shader that follows a smooth curve through the nodes, with last frame's position for motion blur | About 2,000 triangles each, 500,000 in all (G). Moving geometry redraws its shadows every frame: measure it |
| Flesh | Subsurface shading models: `EngineTypes.h:712-718`, `ShadingModels.ush:717-749` (V) | Thickness from tentacle radius; specular near zero | Already used by `M_CoralSoft` |
| Two-lamp colour | Plain material blend | The bake, and one `LampMix` parameter | Nothing |
| Shadows inside the crown | Virtual shadow maps, contact shadows (V) | Tuning only | Fallback: bake darkness by depth in the crown |
| A second scale, second tank | One global 1.6 today (V, `docs/AQUARIUM.md:42`) | Scale and light per view | Must be done for any tank |

The 32-byte record can't carry a strand, a tentacle's inflation, or a fish's contact with one. The colour buffer clamps base colour to 0..1 (V, `DeferredShadingCommon.ush`).

## A7. What gives it away

| Tell | Cure | Check |
|---|---|---|
| Wet plastic shine | Flesh nearly matches water, so almost no specular. The clip shows none on tentacles; one flash photo does show glints | Highlights absent in white light |
| All tentacles sway together | Strand wander, 18 mm neighbour length | Same tracker on our clip; correlation under 0.35 beyond 15 mm |
| Tentacles pass through the fish | Contact in the simulation, on the drawn fish shape | Step frame by frame through 5 pushes: none |
| Every tentacle alike | Own length, taper, kink, bulb and stripe per tentacle | No repeated shape found in a still |
| Black gaps, or flat brown noodles | Light passing through; bright cream bases showing between dark shafts, as in the clip | Brightness percentiles against A2 |
| Glow with no shadow on it | Two-lamp bake, not emission | Pass a fish over a coral: the glow must darken |
| Clownfish still orange under blue | Same bake for the fish: orange goes dark, white bars go blue | Beside the `frenatus` clip |
| A showroom: spotless rock, no life | Coralline patches, algae film, snails, a few specks in the water | Owner's eye |

## A8. The first spike, and what kills the view

**Subject.** One bubble-tip anemone: 0.25 m wide, 250 to 300 tentacles, 35 to 60 mm long, 5 mm thick, with small pale-pink tips. Copy the finger form in the clip; swollen bulbs are a later variant, with stripes too fine for our screen. One black ocellaris, 70 to 75 mm, to match the clip. Dark rock, plain dark water.

**Method.** A script builds the tentacles: spiral packing on the disc, own length, taper, kinks and tip. Material runs cream, brown, pink from base to tip, with fine grain. Strands move it as in A4. No bought assets.

**Reference.** The Wuppertal ocellaris clip, reduced to 1,700 px/m. That leaves the whole frame at about 694 x 391 px, 0.30 m wide on the TV (calc, assuming a 70 mm fish). Render the same crop, angle and light. Put both through the same video path to the real TV, at 25 fps, on the same background.

**Steps**

1. A still in **white light**. No blue, so nothing hides behind the glow.
2. Movement in white light, no fish, 10 s.
3. The fish pushes in, settles, turns, leaves. Compare with the Premnas clip for contact.
4. Only then the blue light, compared with the `frenatus` clip for how colours shift.

**Pass: all of these**

| Check | Number |
|---|---|
| Eight 10 s pairs, sides shuffled, owner picks the real one | From 2.75 m, 6 or fewer of 8 right. From 1 m he may tell, but calls both alive and names no tell from A7 |
| Movement, same tracker, same length clip | Wander rms 0.5 to 2 mm for short tips; 90% of power under 0.25 Hz; correlation falling below 0.35 by 15 to 30 mm |
| Light | Median and 90th percentile within 25% of the clip; tip, shaft and base colours recognisably the table's |
| Push | No tentacle inside the fish in 5 pushes; tentacles lie over it; the hollow closes over 1 to 4 s |
| Cost | Anemone, shadows included, 4 ms or less at 1440p on the laptop. At 60 fps the frame is 16.7 ms |

**Kill.** After three rounds of fixes, he still picks the real clip 8 of 8 from 2.75 m, or says rubber, noodles or plastic about the white-light version. Then drop `home-reef`, and keep the anemone at reef distance. Don't let a good blue-light picture rescue a failed white-light one.

## A9. Verdict

**Doubtful, with a high ceiling.** If the anemone passes, the rest is ordinary work: small space, no haze, few fish. If it fails, no arrangement around it will save the view. For caution, the reef frame I looked at (`renders/unreal/d2`, 23 Dec 15:01, work in progress) shows corals reading as pale modelling clay at about half this magnification or less.

Shared: the generator and strands improve the reef's own anemone and could serve soft corals, planted-tank stems and jellyfish arms. Life-size scale and an overhead lamp serve `planted`, `discus` and `jelly-cylinder`.

## A10. The owner's questions

- **Ten seconds:** blue and jewel-coloured, a clownfish wriggling into its anemone.
- **Ten minutes:** the pair have places and habits; the hollow opens and closes; the tang's rounds.
- **Tenth week:** the evening light change, the anemone's rare shrink and swell. This view repeats sooner than the reef: few animals, one centre.
- **Lit room:** yes in blue-white. Blue-only is dim to the eye; use it in the late evening.
- **Second screen:** a different tank, never a continuation of this one. A torch and hammer coral garden with cardinalfish and no clownfish, on the same lamp clock.

---

# Part B. The reef's dusk and moonlight

## B1. The picture

**Dusk:** the last sun is low, the water has gone from turquoise to deep blue, and the reef is a dark shape below a still-bright surface. The coloured crowd that filled the water an hour ago is dropping into the coral. Then nothing moves. Then the red soldierfish pour out.

**Moonlight:** soft silver-blue from above, readable coral shapes, a lionfish drifting with fins spread, small fish asleep in the branches, now and then a tiny blue spark behind a tail.

Reference: Commons, `2016, wakatobi, house reef at night, cup corals (31350567801).jpg`, CC BY 2.0 (V). It is torch-lit, so it gives open polyps, not moonlight. I found no usable natural-moonlight photograph. A real exposure would be an art direction in any case.

## B2. Setting and composition

- **Same reef, camera, scale (1.6) and water.** Only light, cast and behaviour change. Pixels at 4K: 1,300 px/m at 0.5 m behind the glass, 990 at 2 m, 760 at 4 m (calc).
- **Low sun underwater never gets low.** Refraction keeps it steep, and the surface reflects more of it away (calc, flat water, index 1.339):

| Sun above horizon | 60° | 30° | 15° | 10° | 5° | 2° |
|---|---|---|---|---|---|---|
| Beam angle underwater | 68° | 50° | 44° | 43° | 42° | 42° |
| Share that gets in | 98% | 94% | 79% | 65% | 41% | 20% |

  So shafts fade out rather than tilt flat. A flat orange beam underwater is a tell.
- **States to start from** (G, to be tuned on the TV). "Signal" is the video level, 0 to 100%.

| State | Sun or moon light | Water colour | Median signal | Brightest large area |
|---|---|---|---|---|
| Day | 1.0 | Today's | 35 to 45% | 80% |
| Late sun, -60 min | 0.6, warm, long caustic ripples | Slightly greener, deeper | 30% | 70% |
| Sunset, 0 | 0.15, no shafts | Deep blue | 20% | 50%, the surface |
| Quiet period, +15 to +30 | Sky only | Blue-violet | 10 to 12% | 30% |
| Moonlight, from +50 | Moon at 40 to 60° up, cool, soft shadows, faint caustics | Desaturated navy | 6 to 9% | 25 to 35%, the surface |

  The real change is about a factor of a million. The eye adapts, so we show the eye's version. Move exposure slowly: no step visible in ten seconds.
- At night keep a faint gradient everywhere and no large near-black areas. Local dimming and 8-bit video are both worst there. Our video path already dithers (V, `stream_service/gpu.py`); 10-bit is possible later (V, `frame-export.md`).

## B3. Cast

**Who does what, in minutes from sunset.** Measured on a Hawaiian reef by Hobson 1972 (Fishery Bulletin 70:715-740, text read, V; [paper](https://spo.nmfs.noaa.gov/sites/default/files/pdf-content/1972/703/hobson.pdf)). The right-hand column maps it to our cast (G).

| Minutes | What Hobson saw | Our reef |
|---|---|---|
| -30 | Smaller wrasses thinning out | Wrasse numbers fall |
| -15 | Small chromis scattered low among rocks; surgeonfish dispersing | Chromis and anthias sink towards the coral |
| 0 to +5 | Last small wrasses gone, cleaners in cover | Cleaning station shuts |
| +5 to +15 | Large mixed groups nearly still, 1 to 2 m up; schools migrating | Surgeonfish and parrotfish gather, then pass through |
| +8 to +10 | Damselfish down to 1 to 2 m above coral | Dascyllus tight over their coral head |
| +10 to +15 | The last day fish drop suddenly to the bottom. The quiet period begins | Everything small vanishes within about 5 min |
| +30 to +35 | Soldierfish suddenly boil out of their caves | Soldierfish burst from the overhang |
| +50 | Night, to the human eye | Moonlight state |
| Dawn | In reverse. Soldierfish in by about -30, first day fish stirring at -25, rising at -20, done by +15 | The morning state |

Another study found the change takes 18 min in the evening and 15 in the morning, with no quiet period (R, Clarke and Dale). So the quiet is real at some reefs, not a law.

**Night cast to add.** Sizes, counts and speeds are G.

| Species | Count | Size | Pixels | Movement and habit |
|---|---|---|---|---|
| Lionfish, *Pterois* | 2 | 0.28 m | about 250 px at 3 m | Hovers, drifts at 0.3 body lengths/s, fins spread, often tilted to a surface. Red Sea *P. miles* is mostly active within 2 h of sunrise and sunset, though some fish peaked up to 6 h away (Gavriel 2021, 10.3389/fmars.2021.790930, V) |
| Soldierfish, *Myripristis* | 24 | 0.18 m | about 160 px at 3 m | Loose group just above the reef, red by day, dark at night |
| Cardinalfish | 30 | 0.07 m | 60 px | Spread out in mid-water, nearly still |
| Moray | 1 | 0.6 m | Head only, about 80 px | By a hole; one swim a night |
| Resting: parrotfish, tang, wrasse, butterflyfish | From the day cast | As now | | In holes, still, breathing |
| Reef shark, trevally | From the day cast | As now | | Shark passes more often at dusk |

- Parrotfish of the kind in our cast sleep in a mucus cocoon, made in under an hour; some species rarely do it (R, Grutter 2011, Biol Lett 7:292). One visible sleeping parrotfish in a cocoon, a thin cloudy veil, is a good tenth-week find.
- Corals open at night: *Favia favus* and *Plerogyra* expand after dark; *Goniopora* and *Stylophora* stay out all day (R, Levy 2003, J Exp Biol 206:4041).
- Plankton starts to rise at sunset within about 4 min (R, Yahel 2005) and nearly doubles at night.

## B4. Logic

**What serves:** all the current controllers, `_flee`, the event clocks. **What is missing:** any clock. Today `daylight` only changes exposure, from -2.2 to +0.4 stops (V, `service/__main__.py:43`).

**New logic**

1. **Reef clock.** One number: minutes from sunset. It drives light, cast and behaviour together. It must be able to run on the room's evening, not London's: December sunset is about 15:52, so a true clock would show night all evening.
2. **Retiring.** Each fish draws its own time `t_i = mu_species + sigma_species * N(0,1)`, with mu from the table and sigma 4 min (1.5 min for the final drop). States: `DAY → LOWER → SHELTER → REST`, and back at dawn. `LOWER` brings the shoal's height down smoothly from -40 min. `SHELTER` uses the existing dive to a reserved hole.
3. **Shelters.** A list of holes and branch gaps from `terrain.py`, each with a size and one owner. Most are out of sight; keep 6 to 10 in view for the sleepers.
4. **Rest.** Speed 0, tail still, slow gills, a slight lean, a small drift with the surge and a correcting fin flick every 20 to 60 s.
5. **Lionfish.** Hover and creep between ledges with a set-back distance of 0.2 to 0.4 m. Hunts at dusk: approach over 20 to 60 s with pectorals spread, then one fast strike. A strike perhaps once or twice an evening (G).
6. **Burst out.** Soldierfish leave one overhang over 60 to 90 s, first few, then most, then stragglers.
7. **Sparks.** Fire at a rate `n * v * area` behind any part moving faster than about 0.3 m/s, capped at 10 a second for the whole view (G). Real flashes are blue, about 475 nm, triggered at a shear of roughly 0.02 to 0.3 N/m², starting in 15 to 22 ms (R). For one measured organism the rise was 77 ± 31 ms and the length 536 ± 288 ms (R; PMC11177854 is the right paper, but the check could not open its tables). Draw 80 ms up and a 150 ms fade, 1 to 3 px, faint.

**Does coral glow by moonlight? The check.**

- I found no source that states it either way for a human observer.
- How strong the glow is compared with reflected light depends on the light's colour, not its strength. In daylight-coloured light a green glow is at most 7% of a white card at the surface, 14% at 10 m and 19% at 20 m, and only about 1%, 2% and 3% at the efficiency measured on living coral, against about 6% for brown coral (calc, corrected). Moonlight is reflected sunlight, so the proportions are about the same.
- Moonlight is 0.05 to 0.1 lux in typical conditions and at most 0.32 (R, Kyba 2017). Coral under it is about 0.003 to 0.01 cd/m² (calc). Human colour vision ends at about 0.001 to 0.005 cd/m², and fades well above that (R). So there is nothing to see but grey.
- **Verdict:** the reviewer is right about the picture. The glow belongs in the tank. The reason given, that coral needs strong blue light to glow, is loose: it needs blue light to stand out from its surroundings, and bright light for us to see its colour.
- **In our code:** `coral.hlsl:31` adds a constant glow that ignores the sun (V). At night every coral would shine. Multiply it by the light level.

**Over an hour:** the whole dusk sequence. **Over a day:** morning, noon, late sun, dusk, night. **Rare:** the shark at dusk, a strike, a swimming moray, the cocoon, an eagle ray crossing the moonlit surface as a silhouette.

## B5. Assets, gaps, routes

| Asset | Source, licence, id | Data | Verdict from its picture |
|---|---|---|---|
| **Luna Lionfish**, *Pterois lunulata* | Sketchfab, ffishAsia-and-floraZia, CC0, `701f33ba0db84058900232bf7ee91fec` | 546k faces, static scan | Superb shape, fins spread, colour pale: retint. **Needs token** |
| Realistic Lionfish Animated | Fab, £15.62, `fb2d4836-3d61-4da8-ab7d-48993c764f3c` | Low poly, 4K, rigged | Usable second choice |
| Brutal Moray, *Gymnothorax kidako* | Same source, CC0, `f7b2e7e06e454392bf7d7ab739658d57` | 1.99M, 4K, static | Very good. **Needs token** |
| Moray, paid | Fab, £12.49, `ecea5901-0372-40b6-89a8-a7924458f442` | | Fallback |
| Bigeye Cardinalfish | Same source, CC0, `374e8f038c3548f7b20e13428d40aed0` | 457k, static | Good. **Needs token** |
| Blackstripe, Amboina Cardinalfish | CC0, `effb5fd106c64024a10a3da2c61330db`, `3d8aa2c1f7674c84bf0758e17409abcd` | 389k, 216k | Good. **Needs token** |
| Soldierfish | None found | | Gap. Our fish generator suits it: plain red, big eye. Likely good at 160 px (G) |
| Cocoon | None | | Generate a thin noisy shell. Likely fine at reef distance (G) |

The scans are of dead fish as far as I know (G), so check their colour against live photographs. **Without a token:** dusk works fully with today's cast plus a generated soldierfish; the lionfish is the paid one. **With one:** the CC0 lionfish, moray and cardinalfish. The lionfish's long fins need their own soft movement in the shader; the present fish movement covers body wave and pectorals only (V, `fish_move.hlsl`).

## B6. Engine

| Need | State today | What to write | Cost and fallback |
|---|---|---|---|
| Live sun and water colour | `@SUN@`, `@SIGMA@`, `@VEIL_*@`, `@SKY@`, `@REEF_LIGHT@`, `@SHAFT_ALBEDO@`, `@SNOW_LIGHT@` are baked into shaders (V). `sun.dir` can be set live, so the two would disagree | Move them to `MPC_Aquarium`, set from the reef clock | No GPU cost. Fallback: four baked looks and a slow crossfade of two, dear to run |
| Moon | One directional light with a caustic light function (V, `aq_level.py`) | Reuse it: change direction while its light is near zero, in the quiet period | None |
| Glow term | Constant (V) | Multiply by light level | None |
| Sky light | Fixed cubemap at 0.30 (V) | Scale and tint live | None |
| Exposure | Manual; `exposure.bias` is live (V) | Drive from the clock, together with light | None |
| Sparks | Nothing | A short list in a new message: place, birth time, strength; instanced cards that add light | Tiny. Will 1 to 3 px flashes survive HEVC? Test |
| Open polyps at night | Baked shape | A slow "open" parameter on a few near corals | Fallback: leave out |

The 32-byte record carries a sleeping fish and a hunting lionfish well enough. It can't carry a raised spine, a flared fin or colour change at night; the spare field could take one of them.

## B7. What gives it away

| Tell | Cure | Check |
|---|---|---|
| Just a dark blue filter over noon | Shafts go, shadows soften, caustics fade, surface becomes the light | Put noon and dusk side by side: shadows must differ |
| Everyone vanishes at once | Own time per fish | Count of visible fish over 60 min: a slope, then the late drop |
| Shut down on a timer | Tie to height and shelter, not fade-outs. No fish may disappear in open water | Follow 10 fish home |
| Glowing coral at night | The shader fix | Coral darker than sand by moonlight |
| Too dark, or grey blocks | Levels in B2, dither | On the TV: lamps on, and off, from 3 m |
| Fairy dust | 10 a second at most, only behind movement | None in still water for a minute |
| Sleeping fish frozen | Breathing, drift, fin flicks | Watch one for a minute |
| Orange sunset underwater | Blue deepens; warmth only near the surface | Compare with real dusk dive footage, still to be found |

## B8. First spike, and what kills it

**Spike 1, light, no new animals.** Five stills of the present reef at the B2 states, then a 60-second run through dusk. Show them on a real Frame TV through the real video path, with the room lit and dark.

- **Pass:** each state looks like a different time, not a filter. By moonlight the owner can point out three corals and a fish from 3 m with a lamp on. No banding or pumping blocks seen from 1 m.
- **Kills moonlight:** at the level needed to be readable it looks like a dim day, or the TV shows bands or halos after dither and 10-bit have been tried. Then stop at the quiet period and make "night" a deep dusk.

**Spike 2, behaviour.** The hour from -40 to +50 at 10 times speed with the retiring rule. Pass: the count curve matches the table, and no fish pops.

Nothing here kills dusk short of the reef itself failing.

## B9. Verdict

**Dusk: good, and superb only if the reef itself is** (lowered by the check). The events are real, dramatic and documented, but they play out on the reef's own corals, which this note calls "pale modelling clay" in A9, and no dusk frame has been drawn. **Moonlight: good,** and subject to the TV test. Together they are the cheapest large gain in variety, once the reef's corals look right. Low light also forgives weak coral, but don't rely on it.

Shared: the clock and live water values serve every wild view (`kelp`, open water). Shelters and rest serve every tank after lights-out. Sparks serve `deep-sea`.

## B10. The owner's questions

- **Ten seconds:** dusk, that the light is going and the fish are sinking. Night, a lionfish.
- **Ten minutes:** the drop, the odd stillness, the soldierfish.
- **Tenth week:** people know what time it is by the reef. The cocoon, the moray's swim, a strike.
- **Lit room:** dusk yes. Moonlight only with lamps low; in a bright room hold it at the quiet-period level.
- **Second screen:** the same reef through a second window, on the same clock. Fish leaving one can arrive in the other. The lionfish belongs to one of them.

---

# What to do, in order

1. Now, while the reef is being built: scale the coral glow by light level, and move the baked sun and water values to live parameters. Everything in part B waits on this.
2. Light spike for dusk and moonlight on a real TV.
3. Reef clock, retiring, soldierfish, then the lionfish.
4. The anemone test, when the owner wants to know if `home-reef` is possible. It stands alone and needs no other view.

**Weakest points of this note:** the clip's scale rests on a 70 mm fish; the glow numbers rest on modelled band shapes; the night levels and chances of success are guesses; I found no blue-lit coral photograph and no natural-moonlight photograph to aim at.

---

# Independent check, 23 Dec 2026

A second reader tried to break this note. Listings, clips and papers were reopened, the tracker and the glow model were run again. No engine run.

**Confirmed**
- Every Sketchfab and Fab id: exists, licence, price and rigging as stated. The ffishAsia lionfish, moray and cardinalfish are CC0 and look as good as described. The Nestaeric clownfish looks very good.
- The Commons clips and photos: size, length and licence.
- The tentacle table for the target clip reproduces exactly (76 of 220 points kept). The fish measures 73 mm at the scale used, and a tentacle about 5 mm.
- Hobson's dusk and dawn times against his text. The protein table against FPbase and Alieva 2008. Malul, Szczebak and Levy against their abstracts.
- Low-sun, pixel and message-size arithmetic. The engine lines cited exist and say what is claimed.

**Corrected in place**
- The glow table used the yield of purified protein, four to seven times what Mazel measured on living coral. Glowing coral is darker than sand, not equal to it. This strengthens the finding that coral glow is invisible by moonlight.
- An openly licensed photograph of a glowing aquarium coral does exist.
- The glow line in `coral.hlsl` is 31. Its strength is 0.6 to 2% of the tissue colour, so it matters only at night levels.
- Dusk lowered from superb to good, because it inherits the reef's own quality.

**Unproven**
- The 40 to 50% chance for the generated anemone, all GPU costs, the night levels, and whether sparks survive the video link.
- The Premnas clip's table was not rerun. "90% of movement below 0.18 Hz" is a weak test alone, since any slow drift passes it: judge by the neighbour correlation and by eye.
- The anemone's species, and the bioluminescence times.
- `home-reef` stays **doubtful**, moonlight **good** subject to the TV test.
