# `penguins`: the round window on a zoo's penguin pool

Written 23 Dec 2026. Nothing here has been built or run in Unreal.

## Ten-line summary

1. **What it is:** a big round window at the end of a thick pale rim, set in dark sculpted rock, looking into a bright turquoise penguin pool. Nobody in front of it.
2. **The match picture** is the owner's photo of London Zoo (in the aquarium workspace, `references/penguins-london-zoo-window.png`; somebody's photo, so not in git).
3. **The owner calls the window hemispherical. Build a dome:** it brings the surface and the pale floor into one picture. Whether the real one is a dome is not proven.
4. **Recommended frame:** a ring 1.10 m across on the TV, its top in view, the lowest sixth cut off by the bottom edge. Water fills 39% of the picture.
5. **The price of a dome:** penguins are drawn at about half life size. A 65 cm bird 1 m out is 34 cm long on the TV.
6. **Birds:** Humboldts, as at London Zoo. A cast of 24 to 30, with 6 to 12 in the water by day and regular flock swims. Film of London's own pool shows about 17 at once.
7. **Motion is the good news:** free 3D measurements of swimming penguins exist (CC0). A penguin rolls its belly to the *inside* of a turn, the opposite of an aeroplane.
8. **Make our own bird.** Nothing free or for sale shows a wet, swimming Humboldt. Our trial is recognisable but not good enough within about 3 m. Buy nothing now.
9. **Hardest:** a wet bird beating its wings past the window 1 m out and being taken for film. Shoulder, stroke and living surface all have to work together.
10. **First test:** the empty window as a still on the real TV, beside the photo. If it doesn't read as a hole in a wall, no penguin will save it.

**Marks:** V = the source was opened, looked at or computed for this research. R = reported, link given, only an extract seen. G = guess or design choice.
Read with `gaps-and-answers.md` (sections 2, 4 and 5). Sums assume a 1.65 x 0.93 m TV and an eye 2.75 m from it.

## 1. The reference, and what the window really is

### In the photo (V, looked at and sampled; brightness 0 to 1, linear)

| Part | Look | Brightness | Colour, R G B |
|---|---|---|---|
| Surface, top of the window | Pale, streaked, rippling. **As bright as the floor** | 0.79 to 0.84 | 0.35 to 0.52, 0.89 to 0.93, 0.83 to 0.89 |
| Middle water | Clear turquoise | 0.58 to 0.72 | 0.12 to 0.20, 0.71 to 0.86, 0.73 to 0.82 |
| Floor | Pale, faint algae. **Banks climb both sides to about mid-window, in a deep U** | 0.75 to 0.80 | 0.51 to 0.62, 0.81 to 0.85, 0.77 to 0.82 |
| Rim | Cyan-lit pale concrete, chipped, brightest at the bottom | 0.29 top, 0.32 side, 0.58 bottom | |
| Top edge | Broken orange-brown stain or old paint | 0.08 | 0.20, 0.05, 0.005 |
| Rock | Dark brown, broad soft lumps, cut cracks | 0.015 to 0.03 | |

- **A bird at the surface is joined to its own upside-down double.** An autumn leaf floats near it.
- Two thin bright lines run round the glass, with a blue-green glowing sill at the bottom: probably thick acrylic seen edge-on (G).
- The rim looks thicker at the bottom than the top, so the camera was a little *above* the window's centre.
- The picture looks colour-graded. It is still the target, because the owner will compare with it.

### What it is
- The porthole hidden under a timber bridge at Penguin Beach, London Zoo, opened in May 2011. A design article describes it (V, [fxdesign](https://www.fxdesign.co.uk/news/penguin-beach-at-zsl)) and two visitor films show it (V, [2:42](https://www.youtube.com/watch?v=uCC9KDb4xN4&t=162s), [40:34](https://www.youtube.com/watch?v=OMH7-oYzKQo&t=2434s)).
- **Dome or flat? Likely a dome, not proven: about 65 to 70% (G).** Texture near the edge is squeezed and slides less than the middle as the visitor walks. But a bowl-shaped floor would explain part of that, and the growth of the picture on walking closer fits flat glass as well. No document calls it a dome. **Build a dome because the owner says so and because it helps the picture.**
- Size: not published. From the photo's proportions, a ring of 1.4 to 1.7 m and glass of 1.2 to 1.5 m (G).
- **Pool:** 1.5 m deep on average (V, same article); 450,000 litres and "1,200 m2" (R, [London Zoo](https://londonzoo.org/chill-out-penguin-beach-summer)). Those don't fit together: 450,000 litres at 1.5 m is 300 m2 of water (V, arithmetic).
- The zoo's other underwater windows are long flat glass (V, [film](https://www.youtube.com/watch?v=XK9cKF_HklI)).
- **Second reference:** the round "viewing bubbles" for Humboldts at Woodland Park Zoo, Seattle (V, [ZooLex](https://zoolex.org/gallery/show/1221/)). Good for water and bird, weak for the rim.
- **Best film of the birds in London's water:** [flock underwater, August 2011](https://www.youtube.com/watch?v=dI62MB6XfCw) (V, looked at).

The films and photos are other people's work: look at them, keep them out of git.

## 2. The picture on the TV

### Why a dome (V, computed)
For a pane 1.12 m wide, 0.45 m behind the TV:

| | Flat glass | Dome |
|---|---|---|
| Readable surface (within 5 m), share of the pane's height | 17% | 34% |
| Floor | 35% | 44% |
| 65 cm bird at 1 / 1.5 / 3 / 6 m | 45 / 41 / 33 / 23 cm | 35 / 29 / 19 / 11 cm |

A dome shrinks and widens; flat glass enlarges and narrows. **Past a shallow bulge, birds hardly shrink further.** So bird size is no reason to refuse a full hemisphere.

### Two bulges to show the owner (V, computed for the recommended ring)

| | **0.66 of the pane's radius (0.34 m)** | Full hemisphere (0.51 m) |
|---|---|---|
| 65 cm bird at 0.7 / 1 / 1.5 / 2 / 3 / 4 / 6 m | 40 / 34 / 28 / 24 / 18 / 14 / 10 cm | 41 / 35 / 28 / 23 / 17 / 14 / 10 cm |
| Looks up / down | 25 / 24 degrees | 36 / 29 degrees |
| Middle of the picture stretched by | 1.23 | 1.47, so softer |
| Edges | Gently squeezed | Strongly squeezed; plainly a dome |

**Recommend 0.66 first with the hemisphere beside it.** The owner's word was "hemispherical", so this choice is his.

### The frame (V, computed)

| Ring on the TV | Circle's height shown | Water | Looks down | Floor seen from | |
|---|---|---|---|---|---|
| 0.90 m | all | 27% | 28 deg | 0.6 m | Truest shape; most of the TV is rock |
| **1.10 m** | **82%** | **39%** | **24 deg** | **0.6 m** | **Recommended** |
| 1.20 m | 75% | 43% | 19 deg | 1.0 m | Most water; loses floor |

The photo's water is about 42% of its picture (V, by eye).

**One window. Earlier working notes had two; use only this:**

| Setting | Value |
|---|---|
| Ring | 1.10 m across at the TV's surface, top edge 3 cm below the top of the TV |
| Glass | 1.03 m across, 0.45 m behind the TV |
| Drawn eye | 20 cm above the ring's centre, 30 cm towards the middle of the room (opposite ways on the two screens) |
| Shares | Water 39%, rim 16%, rock 46% |
| Rim seen | 8 cm at the top, 14 at the bottom, 7 on one side, 15 on the other |
| World | Life size, scale 1.0, no shared lean |

- **Why off centre:** a central eye makes the rim an even ring, like a target. An uneven rim is the best depth cue a fixed camera has.
- **There is no parallax.** Someone who walks past sees nothing shift. Depth must come from the uneven rim, light dying away along it, and birds cut off by it.
- Nothing is ever drawn in front of the TV's surface. It would be cut by the bezel and give the trick away.
- **Rock:** let real pool light, with a faint moving ripple, reach the first 20 cm round the ring. Fade the outer 10 cm so it sinks into the bezel. Never pure black. Nearly half the TV is rock, and on a matte panel in a lit room it may go flat grey (G).
- A rough sketch of this frame with a bowl floor looks much closer to the photo than the earlier, lower-eyed one did (V, looked at; a sketch, not a render).

## 3. The pool and its light

| Thing | Use | Basis |
|---|---|---|
| Size | 300 m2, say 22 x 14 m, 13 m or more to the far side | Area V arithmetic; shape G |
| Depth | 1.5 m average, trough to about 2.1 m | Average V; rest G |
| Water level | 0.8 m above the glass's centre; floor 0.7 m below it | G |
| Floor | **A bowl:** banks up both sides to mid-window, falling to a trough. Pale render with streaks and patches of dark algae | V, photo and films |
| Fittings | A dark rectangular floor grille; an inlet with bubbles | Grille V, film; inlet G |
| Water loss per metre | Start at red 0.35, green 0.06, blue 0.06, then **fit to the photo** | G |

**The surface from below**
- Water mirrors completely beyond 48.6 degrees from vertical. This window looks up only 25 degrees, so there is **no round patch of sky ("Snell's window")**. Don't draw one (V).
- By geometry it would mirror the floor. But a floor mirrored through 5 m of water keeps only 14 to 23% of its red, and the photo's surface is as red and bright as the floor (V). So **fit it by eye:** steep little ripples that let sky through, rings, and a top quarter at least as bright as the floor.
- Every bird near the surface needs its double.

**Weather: mostly bright cloud, never still.** The photo and most films show cloud and no dancing light (V). But quiet spells need movement, so keep a faint moving pattern under cloud, and let the sun through for a few minutes several times an hour (G).

**Shadows:** low birds throw soft shadows on the floor (V, London film). They set the bird in the pool; plan them from the start.

**The glass must be findable, not noticeable:** a faint curved reflection of the bright rim near the edge, a few fine scratches, dried drips following the curve. Bare acrylic reflects 4% in the middle, 6 to 7% at the edge of the shallower dome, 16 to 30% near a hemisphere's edge (V).

## 4. The birds, and an hour in the pool

**Humboldt penguin,** 65 to 70 cm long. London had 75 in January 2026 (R, [stocktake](https://www.goodnewspost.co.uk/london-zoos-annual-stocktake-2026)).

**Marks to get right** (V, [London Zoo photo](https://commons.wikimedia.org/wiki/File:Humboldt_penguin_London_Zoo_2024-05-01.jpg) and films): bare pink skin at the bill and round a small dark eye; one black breast band running down the flank; a narrow, clean white flank line; brown-black back with worn patches; spotted belly. A coloured band on one flipper says "zoo". Two young birds: grey head, no breast band (R).

### How many
- Daytime share of time in water: 24.6% at one UK park over 262 days (V, [Goodenough](https://eprints.glos.ac.uk/11908/)); 2 to 23% in other colonies (V). A quarter of 75 birds would be about 18 (V, arithmetic; London's own share is not known).
- London's film shows about 17 birds in one frame, thinning and refilling within a minute (V). How often that happens is unknown; it may have been near a feed.
- What it means on the TV, for birds wandering at random (V as arithmetic, crude G inputs):

| Birds under water | Some bird in view | One at least 25 cm long on the TV | Such passes a minute |
|---|---|---|---|
| 4 | 84% of the time | 3% of the time | 1.7 |
| 8 | 98% | 7% | 3.6 |
| 12 | 100% | 10% | 4.9 |
| 16 | 100% | 13% | 6.9 |

So a handful of birds gives a nearly empty disc. **Use 24 to 30 birds, and steer many paths to 1 to 2.5 m from the glass.**

### The hour (rates G; the behaviours are observed)
- **By day, 6 to 12 in the water,** some floating, some under. Never empty for more than a couple of minutes.
- **Flock swim,** two or three times an hour: 12 to 20 birds lapping loosely one way for 2 to 5 minutes, passing both windows.
- **At the surface:** floating, head under and scanning, preening on one side. From below: a white hull joined to its double. This is the everyday picture.
- **Two to four together,** 6 to 10 times an hour, matched in speed but not in stroke.
- **A look in,** 4 to 6 an hour. The bird turns 1 to 1.5 m out, stops stroking, spreads flippers and feet, and slides past at 0.5 to 0.8 m/s with one eye to the glass (V for the pass, [Bremerhaven film](https://commons.wikimedia.org/wiki/File:Humboldt_Penguin_underwater_zoo_Bremerhaven_Germany.ogv)). Now and then it curls back, or hangs and peers for a few seconds.
- **A chase,** two or three an hour, mostly the young. **A leap or a plunge from the bank,** one or two.
- **The leaf:** young Humboldts go for floating things (V). One tugs at it every couple of hours.
- **Once a day: the feed.** Fish fall, everyone is in. A visitor guide says 15:30 (V on [that page](https://penguin-penchan-co.pages.dev/en/guides/london-zoo-penguin-beach/); not confirmed with the zoo).
- **Lulls are carried by** surface ripples, the light on the slope, the leaf, hulls overhead, a shadow arriving before its bird. Not by bubbles: those glow in Bremerhaven's dark water, but would mostly vanish against bright turquoise (G).

**Night:** real pools are nearly empty: 28 swims in about 63 nights at Chicago (V, [O'Brien & Cronin](https://doi.org/10.3390/jzbg4030040)). The room is used in the evening, so **recommend shifting the pool's clock,** with its afternoon falling in the owner's evening (G). His choice, as are the seasons (moult, breeding).

## 5. Motion

**Drive it from measured data, not hand animation:** [Harada & Tanaka](https://zenodo.org/records/7439667), body, beak, tail and both flippers in 3D at 60 a second. **CC0, confirmed in Zenodo's and Dryad's own records** (V). It is gentoo, not Humboldt, from an aquarium in Nagasaki. No full Humboldt set was found.

| Fact | Value | Mark |
|---|---|---|
| Speed | 0.83 to 2.07 m/s | V, [Harada 2021](https://doi.org/10.1242/jeb.242140) |
| Wingbeat | 1.43 to 2.50 a second; roughly 1.49 + 0.36 x speed (weak fit) | V |
| Flipper swing | -37 to +36 degrees; twists to +7 going up and -26 going down; bends most on the way up | V |
| Push | Both halves of the stroke. Speed surges about 8% each way within a beat | V |
| Turn | **Belly to the inside.** Bank about 6 degrees in gentle turns, 15 in tight ones, 28 at most in this data | V |
| Heading | Changes in steps, about 63% of it on the upstroke | V |
| Inside flipper | Rises to about 58 degrees; the outside one only 34 | V |
| Sharpest Humboldt turn | 0.14 m radius | R, [Hui 1985](https://pubs.usgs.gov/publication/1007505) |
| Leaving the water | From about 3 m/s, at 32 degrees | R, [Hui 1987](https://doi.org/10.1139/z87-031) |

**Curves for code** (V, our fit; degrees; t = 0 to 1 from the start of the upstroke):
flap = -3 + 38 cos(360t + 156); sweep = 37 + 13 cos(360t - 15); twist = -10 + 21 cos(360t - 101). Vary every beat.

- **Gliding:** above about 1.25 m/s a level swimmer beats steadily (V, [San Diego Zoo sheet](https://ielc.libguides.com/sdzg/factsheets/africanpenguin/behavior-page); the speed is R). Glides belong to slow swimming, turns and passes at the glass.
- **Bubbles come from the plumage, not the beak** (V, [Davenport 2011](https://cora.ucc.ie/items/e9f00a4c-089c-4502-8714-5f30b3185e7c)). A burst on going under, then a thin chain from the back that stays where it was made and rises. Still trickling after 8 s (V, film).
- **A bird that stops, floats up.** It never hangs in mid water.
- Feet trail together under the tail and fan out to steer. They don't paddle under water (V, film).

**On the TV** (V, computed; recommended window, 4K, 30 frames a second):

| Distance out | Movement at 1.5 m/s | Time to cross at 1.2 m/s |
|---|---|---|
| 1 m | 63 pixels a frame | 1.7 s |
| 1.5 m | 51 | 2.1 s |
| 3 m | 32 | 3.4 s |

- Keep fast birds 1.5 m or more out, and closer ones slow.
- A stroke gets only 12 frames. **Motion blur is off in the project today** (V, `DefaultEngine.ini`). Test it on the first bird; it is a decision for this view.
- Distances are from the flat plane of the ring. The dome stands 0.34 m into the pool, so no bird comes nearer than about 0.6 m.

## 6. Assets

The owner's rule: make our own first. No third-party model was opened; all were judged from listing pictures, two of them also turned round in Sketchfab's viewer.

### The bird: our own
A trial from curves alone, one script, rendered in Blender (`prototypes/penguin/`). **Verdict (V, looked at): plainly a banded penguin side-on, not near-photoreal.** Worst first:
1. The flipper is stuck on. Build the shoulder as one skin with the body, wing half raised.
2. The eye is an orange bead in black skin. It should be small and dark, with lids, in pink skin that joins the bill.
3. The white patches are cotton wool with one ragged edge everywhere. The real flank line is narrow and clean.
4. The back is even grey leather. It should be brown-black, in soft rows, with worn patches.
5. Feet are spikes; the bill is too smooth.

At 1 m the bird is about 800 pixels long at 4K, and one internal pixel covers about 1.8 mm of it (V). Feather rows can be hinted in the surface maps; 4K maps are ample. A freshly dived back flashes silver where it turns away from you, because trapped air mirrors past 48.6 degrees (V). Vary markings by seed, so no two birds match.
The flipper's section is published: thickest at 18.6% of its width, 30% back from the front edge (V, Harada's thesis).

### Free models, for checking shape (Sketchfab, V)

| Model | uid | Licence | Verdict |
|---|---|---|---|
| African penguin | `9e59070815fe451d93398e2ebdb9bb92` | CC BY | 4,124 faces, 1K, rigged, 8 clips including a swim. **Best free one.** Wrong species, plumage like hammered plaster. Shape check only |
| Rockhopper museum mount | `a3866027d797445c9188cd4e05798320` | CC BY-NC | 103,228 faces, 4K. **Truly in a swimming pose. Best guide to body, feet and shoulder.** Lumpy, wrong species |
| Humboldt, Darwin Museum | `57c6a33fe3a949d3923e406465b3c91a` | CC BY-NC | 98,060 faces. Right species, dried-out mount. Markings and bill only |
| "Underwater Penguin Glide" | `24e2c11812eb4710a6ae9ad1c89becca` | CC BY | AI-made, markings muddled. No |

### For sale (Fab, V, prices personal / professional). Recommend: none

| Model | uid | Price | Verdict |
|---|---|---|---|
| Humboldt, BeshMesh | `04fa01cd-7fee-44c5-bd77-9fe05d36dc6c` | £39.06 / £117.20 | Head and markings better than ours today. But it stands, no rig is mentioned, the tail is a lump. Tagged "no AI use": read the terms first |
| African, Nestaeric | `411d76dd-3ad5-4a4d-8b3d-f4c2bf300b5e` | £33.59 / £50.78 | Lovely feathers, but dry and shaggy. 9 clips, all idle or walking |
| King, RifatBilalov | `411d0928-3110-404e-9ebe-c92215b0e9fa` | £23.43 / £70.32 | Swims, but the wrong bird and plain |

**If our head fails twice,** BeshMesh's is the fair thing to propose, for its head and markings only, shown to the owner beside our best.

### The shell: our geometry, free surfaces (CC0 unless noted)

| Part | From |
|---|---|
| Rock | Our own sculpt. Poly Haven `rock_face_03` darkened, `seaside_rock` for grain. **The part most likely to look wrong:** zoo rock is trowelled concrete, rounder and more regular than a cliff (G) |
| Rim | A turned ring; `rough_concrete` or `grey_plaster`. Chips, drips, painted orange stain along the top |
| Floor | One bowl; `concrete_wall_008` or `painted_concrete_02`, recoloured. Algae from our own mask, with `concrete_moss` as pattern |
| Leaf | ambientCG `LeafSet027` or `LeafSet028`, real maple leaves |
| Beach above | Not modelled: blurred sand, rock and sky colours for the ripples to pick up |

Two screens need two rock sculpts, not one mirrored.

## 7. Engine work

### Drawing the dome
**One moved eye plus one fixed lookup table. No second camera, no real glass.** Traced for the recommended frame (V, computed, 4K, birds 0.8 to 8 m out):

| | 0.66 bulge | Hemisphere |
|---|---|---|
| Water camera, from the glass's centre: out / up / sideways | 1.08 / 0.06 / 0.09 m | 0.81 / 0.05 / 0.08 m |
| Error with no lookup | 96 px | 174 px |
| **With the lookup, worst / 95% within** | **10 / 6 px** | **13 / 9 px** |

- **The lookup must be two-dimensional.** Two working notes proposed a radial one, which only holds with the eye on the dome's axis. This eye is 36 cm off it. A 2D table costs no more.
- **Do not also apply the 1/1.36 depth squash** in `gaps-and-answers.md`: that is for flat glass.
- **Where the bend happens:** Unreal's own upscaler can apply it (`LensDistortion::SetLUTUnsafe`; V in source, untried from our views, in an Internal folder Epic may change). If that fails, bend the finished picture at the output stage: a little softer.
- **Rim and rock are a separate still layer,** rendered once offline from the real eye, laid over last. Two light layers, pool and gallery, tinted live, plus a faint moving ripple, dimming as a bird passes close.
- **Draw only the window's patch.** It is 47% of the TV: 3.9 million pixels at full 4K sharpness, against 3.7 million for a whole 2560 x 1440 view (V, arithmetic). Spend that on the stretched middle.
- Water must start at the glass, not at the TV: one factor of 3.2 / 2.75 = 1.16 in `aq.water_path()` and `snow_move.hlsl` (V, project code). If the patch is drawn alone from the moved eye, set it from that camera instead.

### Flippers
A vertex shader, not bones: everything seen here swims or floats. The record becomes 32 + 32 = 64 bytes, about 115 kB/s for 30 birds (V).

**One layout of 16 numbers** (settles two versions): left and right flap, sweep, twist, bend (8); neck side, neck up-down, neck reach (3); body bend up-down (1); feet pitch, feet spread (2); tail up-down, tail side (2). Sideways body bend is already in the record (V, `protocol.py`). Send this tick and last. Air shed goes in the spare bytes.

### Reused and new

| Piece | State | Work | Cost to draw |
|---|---|---|---|
| Link, clock, video, sun and sky, light patterns | Reef | New, shorter waves. The pattern matches a ray trace at 0.99 in a calm 1.5 m pool (V) | None extra |
| Surface | Reef | **Rewrite what it mirrors:** pale bowl, bird doubles, rings, brightness fitted to the photo. Medium | Low |
| Record tail, events, own eye and scale | Planned for all views | This would be a first real user | None |
| **Flipper shader** | Fish shader as pattern | Medium to large | Low |
| **Dome bend** | Unreal's hook | Medium; least proven | Very low (G) |
| Rim and rock still | New | Medium, mostly art | Almost none |
| Bird shadows on the floor | New | Small: the same simple rounded shapes as the doubles | Low (G) |
| Bubbles, splashes | Snow as pattern | Medium. Nearest 12 birds only | 0.1 to 0.2 ms (G) |
| Volumetric fog, shafts, sway | Reef | **Not used** | Saves about 1 ms a view (G) |

**Time (G):** 12.6 ms for one view and 22.8 for two, at 67% resolution. Fits 30 frames a second for finsbury's two screens; 60 does not. These rest on one short laptop run and allowed for 12 birds. Nothing has been measured with 30, blur, doubles and shadows.

## 8. What gives a fake away

| Tell | Cure |
|---|---|
| A round picture on a brown screen | Uneven rim, light dying along it, pool light on the first rock, birds cut by the rim |
| Dark green ceiling | Surface as bright as the floor, broken by sky |
| Flat floor with a straight horizon | The bowl, streaked algae, a grille, soft bird shadows |
| Banking like an aeroplane | Belly to the inside |
| Metronome stroke, flat stiff flippers | Measured curves, varied; tip lags the root; the two sides differ in turns |
| Smooth rail paths, constant speed | Heading steps with strokes; surge and bob |
| Birds hanging still in mid water | They float up |
| Bubbles from the beak, or stuck to the bird | From the back, left behind in the water |
| No birds at the surface, no doubles | Make them the everyday picture |
| Endless parade at one depth, all in step | Bouts, curved paths, different birds |
| Clean black and white, glassy eyes | Brown worn backs, spots, small dark eyes |
| Shoulder crease | One skin, wing modelled half raised |
| Every bird staring in | A look, one eye at a time, under 2 s |

## 9. Tests, in order

**1. The empty window (first; offline in Blender, no Unreal).** Bowl floor, lit rim, rock, surface, leaf. A still on the real TV at life size, beside the photo, room lit and dark.
- Show rings of 0.90, 1.10 and 1.20 m, and both bulges. The owner picks.
- **Pass:** asked "what is this?", a person says a window into a pool, and the rim looks deep.
- **Stop:** if it fails, fix rim, rock and surface. No bird work until it passes.

**2. Ten minutes of plain grey birds in that frame,** 6, then 12, then 20. Almost free.
- **Pass:** people keep glancing at it. **Stop:** if it bores, change numbers and paths first; no skin will save it.

**3. One bird, 10 seconds, still offline.** Driven by the free data, crossing at 1 m, turning belly-in, leaving. 30 frames a second with blur, beside the London film and the Bremerhaven pass at the same size.
- **Pass:** at a glance it is taken for film.
- **Stop after two failures:** keep birds beyond 2.5 m, and ask the owner whether the view is still worth having.

**4. The dome in Unreal.** A 10 cm grid in the pool against traced rays. **Pass:** within 12 px at 4K (15 for a hemisphere). **If the upscaler's hook fails,** bend at the output stage.

**5. The empty pool in Unreal,** beside the still that passed test 1. **Stop** if it is clearly worse.

**6. One bird in Unreal,** with and without blur. Pose matches Python; no smear mid-beat; shoulder holds at 1 m.

**7. The flock, both screens, on PC22 for 20 minutes.** **Pass:** steady 30 frames a second. If not, cut bubbles and doubles before birds.

## 10. Two screens

**One pool, two windows.** Finsbury's screens are 3.98 m apart on one wall (V, `space.added.yaml`).

| Bird's distance out | Hidden between windows, 0.66 bulge | Hemisphere |
|---|---|---|
| 1 m | 2.1 m | 1.4 m |
| 1.5 m | 1.6 m: about 1.1 s at 1.5 m/s | 0.6 m |
| Both windows see it beyond | 3.3 m | 1.9 m |

(V, computed, eyes drawn towards the middle of the room.)

- **The best crossing is 1 to 2 m out:** large in one window, gone for about a second, large in the other. Send flock laps that way; the birds' real paths do the rest.
- Far birds seen in both at once, from different angles, are right.
- **Two windows on one pool can still look like the same picture,** which breaks the owner's rule. Different stains are not enough. Recommend different scenes: **south** with the beach slope climbing close on one side; **north** with the deep trough, the grille and the inlet's bubbles. Opposite eyes, different rock, different wear.
- On one screen (the laptop), use the south window.

## 11. The owner's choices (recommendations, not decisions)

1. The shallower dome first; or the full hemisphere he described.
2. A 1.10 m ring; or the whole circle at 0.90 m.
3. The pool's clock shifted, so evenings are lively; or an honest, nearly empty night.
4. **His own pictures at the window** would help more than any model: the face and shoulder of a passing bird, the rim from the side, and a short film walking past, which might also settle whether it is a dome.

## 12. Not known

- Whether the real window is a dome; its size, depth, maker and glass thickness.
- How often London's pool holds a flock; how often a bird passes any zoo window; how long dives last. No figures found.
- Humboldt-only stroke angles, and the share of time spent gliding.
- Whether the photo's pale surface is sky light or colour grading.
- Whether Unreal's bend works from our own views, and any real frame time.
- Whether a shader-bent shoulder holds up at 1 m, and whether our bird looks as good in Unreal as in Blender.
- Whether nearly half a TV of dark rock looks like rock or like grey on the real panel.
- Seat distance and true screen height: `views.py` says the recorded heights are not reliable (V).
- Free high-resolution film of Humboldts under water: none found. Bremerhaven's is 320 x 240 (CC BY-SA). A scan of sculpted zoo rock: none found.
- TurboSquid was not searched; CGTrader was seen only in search results.
