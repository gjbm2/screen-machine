# Open water (`open-water`): research note, 23 Dec 2026

1. **Verdict: good, and superb only if the hero animal is.** The picture is one large slow animal against blue. Nothing else on screen can hide a poor one.
2. **Scale is settled: life size, 1.0**, with the camera eye 2.0 m behind the glass. Two things in our code must change to get that (section 2). Animals mostly swim 3 to 12 m in, and one comes to 1 to 1.5 m now and then.
3. The disagreement assumed the shark touches the glass. At 3 m a 2.1 m shark covers half the screen, at 8 m a quarter. More space comes from moving the eye, not from shrinking the animals.
4. **The manta is the first hero.** It is slow, dark, simple-skinned, reads as a silhouette, and has the best published motion. A shark is second: its eye, gills and skin are harder.
5. **A whale shark can work, as a rare passer only:** a 5.5 m juvenile 6 to 10 m in, nose to tail in frame. Not a resident, and not near the glass.
6. **Assets decide it.** The best animals are on Sketchfab (needs the owner's free token). Fab has one manta worth trying, in the Ocean Stingray Pack at $24.99; the two Fab mantas first listed here are poor. Without either there is no hero: our own generated shark and eagle ray fail at this size.
7. **Motion: keep the shader swim**, extended with independent wings and a held glide. Use a skeleton only if the first spike shows the manta's wing failing.
8. **Logic is new:** residents circling a tank all day, not visitors. Published tank behaviour gives the rules: each animal has its own direction and a narrow speed, and lower ranks give way.
9. **Two screens are one tank.** An animal leaves one TV and reaches the other about 4 to 7 s later. Keep the eye blend at 0.5; below about 0.42 the same shark shows on both at once.
10. **Banding: the moving dither we already have survived two 8-bit encodes in a CPU test.** It has not been tried on NVENC or a TV. If it bands there, go 10-bit all the way, not on the link alone.

Marks: **V** verified (source, API reply, code or picture opened by me or the evidence file). **R** reported (search summary or second hand). **G** guess, or a design choice of mine. "Computed" means arithmetic from stated inputs.

---

## 1 The picture

**Aim for this one:** Georgia Aquarium, Ocean Voyager. A manta sits mid-frame, dark against blue. Soft slanting beams come from the upper right, sand glows lower right, rock is dark and low, and trevally and one shark are small and pale behind. https://www.flickr.com/photos/95913958@N06/9790370346 (V; BY-NC-SA, reference only).

| Reference | What to take | Water, sRGB top / middle / bottom; median luminance |
|---|---|---|
| The aim picture (V) | Composition, beams, sand pool | [0,120,201] / [0,107,188] / [0,97,156]; 0.148 |
| Churaumi whale shark with trevally, https://www.flickr.com/photos/75299599@N00/1086966522 (V) | Escorts, pale sand, bright water | [45,127,182] / [43,127,184] / [56,176,221]; 0.195 |
| https://www.flickr.com/photos/42292964@N07/6237793062 (V) | How deep the blue may go | about [4,45,191]; 0.063 |
| https://commons.wikimedia.org/w/index.php?curid=1055395 (V) | Bubble columns | about [37,150,224]; 0.275 |
| https://commons.wikimedia.org/w/index.php?curid=533742 (V) | An animal on plain blue with nothing else | - |

Common to all of them (V): **one hero; everything else is mid-distance or far, pale and low in contrast.** Beginners do the opposite: every animal crisp and evenly lit.

## 2 Setting and composition

### Real tanks

| Tank | Size | Mark |
|---|---|---|
| Churaumi, Kuroshio | 35 x 27 x 10 m, 7,500 m3; https://churaumi.okinawa/sp/en/area/the-kuroshio/kuroshio/ | V |
| Georgia, Ocean Voyager | 82.3 m long, 36.6 m wide at one end, 6.1 to 9.1 m deep; https://www.frontiersin.org/articles/10.3389/fmars.2024.1418002/full | V |
| Osaka Kaiyukan | 5,400 m3, 34 m long, 9 m deep | R |
| Lisbon | 5,000 m3, 7 m deep | R |

**Build (G):** 34 m along the glass, 25 m deep into the picture, 8 m of water. It is Churaumi's size, so the published behaviour applies. The pane is set in the long side with its centre 2 m above the sand.

### Scale: the disagreement settled

Two separate knobs were being argued as one:
- **World scale** sets how big an animal is at the glass, and so whether its speed and tail beat look right for its size.
- **Eye distance** sets how fast things shrink with depth, and so how much space is seen.

Today's reef uses scale 1.6 and an eye 0.906 pane widths back, a 58 degree field, for a screen on its own (V, `views.py`). The true eye is about 2.75 m back.

**On finsbury's pair it is different** (V, `windows()` run by the checker). The eye comes out 2.40 m back with a 40 degree field, for two reasons. Both must be fixed before "life size, eye 2.0 m" means anything:
- **The room file records each picture as 2.0 m wide.** A 75 inch panel is 1.66 m. At scale 1.0 everything would be drawn as if through a pane 20% wider than the real one.
- **The eye blend also moves the eye back.** The shared eye sits at half the span of both screens, about 2.8 m, so asking for 2.0 m at a blend of 0.5 gives about 2.4 m. Blend the sideways position only, or set the distance after blending.

Width of a 2 m shark, as a share of the screen (computed):

| Choice | 1 m in | 1.5 m | 3 m | 5 m | 8 m | 12 m | Width of water seen 5 m in |
|---|---|---|---|---|---|---|---|
| Life size, true eye 2.75 m | 88% | 78% | 58% | 43% | 31% | 22% | 4.7 m |
| Scale 1.6, true eye | 61% | 56% | 45% | 35% | 27% | 20% | 5.7 m |
| **Life size, eye 2.0 m (chosen)** | **80%** | **69%** | **48%** | **34%** | **24%** | **17%** | **5.8 m** |
| Life size, eye 1.5 m | 72% | 60% | 40% | 28% | 19% | 13% | 7.2 m |
| Scale 1.6, eye 1.5 m (reef today) | 53% | 46% | 34% | 24% | 17% | 13% | 8.2 m |
| Scale 4, true eye | 28% | 27% | 24% | 21% | 17% | 14% | 9.7 m |

**Choose life size with the eye 2.0 m back.** It shows the same width of water as scale 1.6 does from the true eye, and a close animal stays life size. That is the one thing a 75 inch screen can do that a photograph cannot. At scale 4 the depth cue has gone (28% to 14% over 11 m) and the sharks are toys.

The cost: from a sofa 2.75 m away, depth looks stretched by 2.75 / 2.0 = 1.4 times. In empty water nothing shows it (G). Keep both numbers per view so the owner can compare 1.0 with 1.25 on the wall.

### Pixels per animal, life size, eye 2.0 m (computed, 3840-wide picture)

Each cell is share of screen width / pixels / seconds from first nose to last tail.

| Animal | 1 m | 1.5 m | 3 m | 5 m | 8 m | 12 m |
|---|---|---|---|---|---|---|
| Sardine 0.18 m, 0.35 m/s | 7% / 278 / 8 | 6% / 238 / 9 | 4% / 167 / 12 | 3% / 119 / 17 | 2% / 83 / 24 | 2% / 59 / 34 |
| Trevally 0.6 m, 0.6 m/s | 24% / 925 / 5 | 21% / 793 / 6 | 14% / 555 / 8 | 10% / 397 / 11 | 7% / 278 / 15 | 5% / 198 / 20 |
| Eagle ray 1.3 m disc, 0.6 m/s | 52% / 2005 / 6 | 45% / 1718 / 7 | 31% / 1203 / 9 | 22% / 859 / 12 | 16% / 601 / 16 | 11% / 430 / 22 |
| Shark 1.6 m, 0.65 m/s | 64% / 2467 / 6 | 55% / 2115 / 7 | 39% / 1480 / 9 | 28% / 1057 / 11 | 19% / 740 / 15 | 14% / 529 / 20 |
| Shark 2.1 m, 0.65 m/s | 84% / 3239 / 7 | 72% / 2776 / 8 | 51% / 1943 / 10 | 36% / 1388 / 12 | 25% / 972 / 16 | 18% / 694 / 21 |
| Manta 3.0 m span, 0.75 m/s | overfills | overfills | 72% / 2776 / 10 | 52% / 1983 / 12 | 36% / 1388 / 15 | 26% / 991 / 19 |
| Whale shark 5.5 m, 0.7 m/s | overfills | overfills | overfills | 95% / 3635 / 16 | 66% / 2545 / 20 | 47% / 1818 / 24 |

**Texture needs (computed).** The picture has 1,542 px per metre of animal at 1 m, 925 at 3 m, 463 at 8 m.
- Shark side at 1 m: about 3,200 texels nose to tail for one texel a pixel. One 4K map laid along the body just does it; 8K gives room.
- Manta at 3 m: 2,800 across the span. 4K is enough.
- Whale shark at 6 m or more: 4K is enough.
- One pixel at 1 m is 0.65 mm. Skin denticles are finer than that, so they belong in roughness and sheen. What must be painted is 5 to 50 mm detail: mottling, scars, pores on the snout, gill edges, a dirty fin margin.
- The laptop sends 2560 across and draws 1280 inside (V, contract), so it sees half to two thirds of this. Judge skin at the finsbury setting.

### Layers and light

| Depth into the water | What is there |
|---|---|
| 0 to 1 m | Fine drifting specks only. No animal: it would be all flank and no shape |
| 1 to 3 m | The rare close pass |
| 3 to 12 m | Where sharks, rays, trevally and the manta live |
| 6 to 14 m | The school, off centre |
| 12 to 20 m | Second animals as pale shapes, one bubble column |
| 20 to 25 m | Back rockwork, barely there |

**Sand and surface (computed).** With the eye 0.16 m below the pane centre, as now, sand 2 m down enters the bottom edge from about 10 m in and fills a hazed band up to about a fifth of the height. The surface 6 m up comes in at the top from about 18 m in, as glow. This needs watching: finsbury's TVs are about 2 m up, so a true seated eye is below the bottom edge and would see no floor at all. Recommend a drop of 0.15 to 0.25 m: some upward look for white bellies, and still a floor.

**Water.** The reef's water (beam attenuation 0.19 per metre in blue, `art-direction.md`) is too thick here: it leaves 10% contrast at 12 m and 3% at 18 m. **Use about 0.11 (G)**: 72% at 3 m, 58% at 5 m, 41% at 8 m, 27% at 12 m, 14% at 18 m, 6% at 25 m (computed; an earlier version had these one column out, making the water look thicker than it is). The back wall then just vanishes. Mid-distance animals keep more contrast than first thought; if they look too crisp, 0.16 gives 28% at 8 m. Filtered tanks are photographed clearly across 27 m (V, references).

**Colour and level.** Linear targets from `art-direction.md`: top 0.020, 0.30, 0.62; middle 0.013, 0.19, 0.50; low 0.010, 0.10, 0.34. Median luminance 0.13 to 0.18, close to the aim picture. The brightest thing is sand or a white belly, never the water.

**Beams.** Three to five broad, soft, slow ones, not a comb. Tank depth washes caustics out: contrast is 0.16 at 3.8 m and 0.05 at 9.6 m (V, `art-direction.md`), so sand 8 m down gets a slow shimmer, not a net.

**Not the reef.** At thumbnail size the reef is warm, detailed and full to the edges. This must be mostly empty blue with one dark shape.

## 3 Cast

| Animal | Count | Size | Speed | Beat | Spacing and place | Sources |
|---|---|---|---|---|---|---|
| Manta | 1, later 2 | 3.0 m span, body 1.6 m | 0.2 to 2.25 body lengths/s over 152 aquarium runs (three plotted animals averaged 0.29, 0.36 and 0.76); 0.72 to 0.75 m/s wild | f = 0.189 + 0.223 U Hz (U in body lengths/s; loose fit, r = 0.59); tip travel 0.82 ± 0.23 body lengths peak to peak at any speed. Wild travelling mantas beat faster: 0.49 Hz at 0.75 body lengths/s, where the formula gives 0.36 | Upper half, wide laps, 3 to 9 m in | Fish 2016 https://www.mdpi.com/2226-4310/3/3/20 (V); Fong 2022 https://doi.org/10.3390/drones6050111 (V) |
| Grey or sandbar-type shark | 3 | 1.8 to 2.1 m | 0.64 m/s (0.60 to 0.67), sandbar 2.1 m | 0.4 to 0.7 Hz (from the bull shark's 0.74 lengths a beat; 0.41 Hz at 0.64 m/s and 2.1 m); tail 0.16 to 0.20 lengths peak to peak | Middle and lower water, single file at most | Weihs 1981 (V); Webb and Keyes 1982 (V) |
| Blacktip reef shark | 2 to 3 | 1.3 to 1.5 m | 0.80 body lengths/s | 1.13 Hz, tail 0.18, wave 1.07 lengths | Upper water; livelier than the big ones | Webb and Keyes 1982 (V) |
| Spotted eagle ray | 2 to 3 | 1.2 to 1.4 m disc | 0.6 m/s (G) | 0.6 to 0.8 Hz (G) | Loose pair, all depths, dips to the sand | Three searches found no measurements for this animal. Cownose ray: about 1 Hz at any speed (V, `animals.md`) |
| Giant or bigeye trevally | 20 to 40 | 0.5 to 0.8 m | 1 to 1.5 body lengths/s (G) | from speed | A file or loose drum; some ride with the manta | Reef controller; Churaumi picture (V) |
| Golden trevally, juvenile | 3 to 8 | 0.1 to 0.2 m | the host's | fast | Round the host's mouth and snout | 30 to 150 mm fish found on most whale sharks: Sheaves 2023 https://www.publish.csiro.au/pc/pc23004 (R) |
| Sardine school | about 2,000 | 0.18 m | see `kelp-and-school.md` | | Centre of the tank | A Rotterdam shark tank holds about 2,000 herring (V, https://delta.tudelft.nl/en/article/shooting-fish-barrel-no-aquarium) |
| Whale shark, juvenile | 0 or 1, one visit every 1 to 3 hours | 5.5 m | 0.67 m/s, sd 0.19 | 0.35 to 0.65 Hz (wild); glides 5 to 20 s | Upper half, 6 to 10 m in | Georgia paper (V); Gleiss 2015 https://www.frontiersin.org/articles/10.3389/fmars.2015.00064 (V) |

Eight to ten large animals in all. **At any moment show none to three nearer than 12 m.** Empty water between them is what makes it vast. Simulated by the checker with ten animals on the rings of section 4: the near half of the tank holds 0.8 on average and is empty 45% of the time, which is right. Counting pale far ones too, 3.5 are in view and more than three half the time. If that looks busy, use six (2.0 in view).

**Whale shark: yes, as an event.** For: size is the wonder of these tanks, the skin pattern is lovely, and an excellent model exists. Against: at 3 m it is 133% of the screen, a wall of spots with no shape. A 5.5 m animal needs 6 to 10 m of water, and an 8 m adult more than 9 m (computed). By then haze has taken half to two thirds of its contrast, which suits it. The tank holds it: Churaumi keeps whale sharks in this volume (R). Build it last.

## 4 Logic

### What the reef already has (V, code)
- `streams.py`: spline routes and passes, for animals that arrive unseen and leave. Right for the whale shark and the attack; wrong for residents.
- `animals.py`: second-order yaw, pitch and roll; shark and wing gaits; bend from turn rate. Keep it all, with new constants.
- `programme.py`: random clocks and quiet minutes. `water.py`: drift.

### What tanks do, published
- **Each animal keeps its own direction.** Sand tigers in US aquaria turned one way a median 99.7% of the time and glided 0.6% (Tate 2013, https://escholarship.org/uc/item/1sp623k5, V). Whale sharks varied: 98%, 64%, 60% and 55% clockwise (Georgia, V).
- **Speed barely varies:** three sharks of 2.0 to 2.3 m averaged 62, 64 and 72 cm/s, single runs 56 to 83, day and night alike (Weihs, V).
- **Rank decides who gives way**; lower ranks steer round higher ones (Weihs, V).
- **Whale sharks stay in the upper half**, and speed up about 30 minutes before a feed (Georgia, V).
- **Mantas** turn slowly: radius median 1.75 m, mean 5.8 m; 18 degrees/s mean; bank 3 to 80 degrees; the outer wing sweeps 1.7 times the inner; glides are held at the top of the stroke with wings raised (Fish 2018, https://wordpress.lehigh.edu/kwm213/files/2017/01/Fish_2018-12qj0ve.pdf, V; measured on wild animals).

### New: the resident circulator (design, G unless marked)
1. **Lap field.** `phi(x,z) = (|x|/a)^4 + (|z|/b)^4` over the tank plan. Animal `i` holds its own ring `phi_i` and sense `s_i` (+1 or -1, fixed for life for sharks; 60/40 for the others). With `e` the distance off its ring:
   `heading_wanted = tangent(s_i) - atan(0.4 e)`; `turn rate = clip((wanted - heading)/2.5 s, +-v/R_min)`.
   `R_min`: 1.2 body lengths for sharks, 1.75 m for the manta.
2. **Wandering ring.** `phi_i` drifts slowly (Ornstein-Uhlenbeck, 90 s) so no lap repeats the last. Every 4 to 9 minutes it steps outward for one lap: that is the close pass.
3. **Speed.** `v_i` fixed per animal, plus drift of sd 6%, time constant 20 s. Beat follows speed by the formulas in section 3. Sharks almost never glide.
4. **Depth.** A preferred level per animal, sd 0.6 m, climb under 10 degrees. Eagle rays drop to the sand now and then.
5. **Giving way.** If two will pass within 1.2 lengths inside 3 s, the lower rank turns up to 20 degrees and shifts 0.5 m in depth.
6. **Escorts.** Trevally hold slots round a host with a 1 to 2 s lag. They swap hosts when two hosts cross.
7. **Stage balance.** If nothing large has been in view for 25 s, or four are nearer than 12 m, nudge a ring drift. Never nudge an animal that can be seen.

A lap is about 77 m, so about 2 minutes at 0.65 m/s (computed). With ten animals something large enters view about every 12 to 20 s, and a manta or close pass is worth waiting for.

### How the school fits
- **Same tank, same simulation.** The school keeps the middle, 6 to 14 m in, as a slow turning drum. The large animals circle outside it, so some pass in front as silhouettes and some go behind and fade.
- **Everyday response:** it opens round a passing shark and closes in about 18 s. The constants are in `animals.md` section 8; widen the reaction radius from 1.5 m to 2 to 2.5 m for 2 m sharks. In the Rotterdam tank the herring split, ring and plunge together near predators (V).
- **Tight ball and attack:** driven by `kelp-and-school.md`. This note supplies the hunters. Use giant trevally, not the resident sharks: residents ignoring the school is what makes the day calm. During an attack the circulators widen their rings and carry on.
- **Contract between the two:** the circulator publishes position, velocity, length and a threat level per large animal; the school publishes its centre, radius and state.

### Over time
- **Minutes:** encounters, escorts changing host, the manta banking overhead.
- **An hour:** a whale shark visit, a manta feeding loop, a chase, a stir of sand.
- **A day:** beams move round and shorten. Before two feeds (Georgia's are at 10:30 and 15:00, V) everything quickens and rises. At night, deep moonlit blue and the same slow laps, because sharks do not sleep still. Night is the hardest case for banding.

## 5 Assets, gaps, routes

All Digital Life 3D files are CC BY-NC, on Sketchfab and fresh-coloured. The site reports one animation on each of them except 113 and 115 (V). ffishAsia files are CC0, photogrammetry, static. **Every Sketchfab download needs a token, and there is none on this machine (V).** Non-commercial terms suit a private home.

| Asset | uid or listing | Faces / textures | Verdict from its picture (V) |
|---|---|---|---|
| **Manta, swimming (84B)** | `73e539c7ac5940e5aad4c58257df9725` | 17k / 8K x3, animated | Very good, seen at 1920 px. From a real 2.5 m *Mobula* cf. *birostris*, so an oceanic type and not a reef manta. **Head fins are open and forward, as when feeding;** a cruising manta rolls them, so reshape them. Skin is smooth and nearly plain, and 8,568 vertices is thin for 2,776 px: subdivide it. **First hero** |
| Manta, feeding (84A) | `7dfe925693d24f7395ea8166c3de042c` | animated | Same animal, for the loop event |
| **Bronze whaler (87)** | `0dcb30735efc4472a68bc4ae4f6b9ed8` | 168k / 8K x2 | Best shark: real gills, slit pupil, clean mouth line. At 1920 px it still reads as a good model and not a photograph: bright yellow eye, a painted green patch on the flank, fins smooth as plastic. Repaint skin and eye; expect to keep it beyond 2 to 3 m |
| Caribbean reef shark (54A) | `210302e0e0e74c36834fb00aaa14c7c2` | 21k / 4K | Convincing grey requiem shark with dark fin edges; closest to a grey reef shark. Wrong ocean by name, right in shape |
| Blacktip (9A) | `3bdfcf9c47134d4b9dc9888963622be9` | 22k / 4K | Built from live-animal photography; mid-distance |
| **Whale shark (99A)** | `8893d07e44964a8a934521e06cf51854` | 157k / 8K x3, animated | Excellent pattern and head. Good from 6 m |
| Great hammerhead (73A) | `77d52f2b0e084fe7bcefbc86b920f080` | 14k / 4K | Possible rare visitor |
| Tiger shark (112) | `9e50430cc59348bbbe74331ce5c37a38` | 151k / 8K x3, animated | Good, but would eat the cast |
| Zebra shark (113), sand tiger (115) | `4bb0e687e77c4a0c9ee373dc70e8fd20`, `dbf13551c99948d09968b898e973e7be` | 91k, 221k / none | Shape only; would need painting |
| Bigeye trevally, ffishAsia | `cad0abfc668e4e3486e930491ac0d840` | 539k / 8K | Good shape, but a dead fish: jaw open, the side fin a dark shrivelled stub, yellow-orange flank. Needs a new side fin and silver paint. Far fish only |
| **Giant trevally, ffishAsia** | `e6446df50ba746ed8ce8a3dd66b3b8e8` | 483k / 4K | Better of the two: mouth shut, fins whole but folded. Still olive and yellow; repaint silver |
| Remora, ffishAsia | `4f1f4012d2d74e4a8f7b240476346bfc` | static | Usable, small |
| Sharks scanned by ffishAsia | e.g. `c8c0853a047e4fefa0ce98be353bcf6a` | 1.97M / 4K | **No.** Dead specimens: jaw open, belly and fins bloodshot |
| Japanese eagle ray scan | `b2a2da49b65c4bfd8e037ac1b528b2e8` | static | **No.** Wings curled |
| Fab: Spotted Eagle Ray, Nesterov, $24.99 | `1cd6cc8b-2ed7-4ddd-b32d-58df2b4d0c25` | FBX and Unreal, 12 clips, 4.9k vertices, 4K | **Best eagle ray found,** but a game model: glossy, with evenly stamped spots. Keep it beyond 3 m |
| **Fab: Ocean Stingray Pack, Etherion, $24.99** | `ff70bf85-ab3b-4a7b-b0a7-8ee4920fa5eb` | Unreal only, lists 5.9; manta 2,690 vertices, 4K textures | **Best manta for sale, found by the checker.** Wrinkled, scarred skin, white shoulders, gill slits and belly spots, shown close up in water. Head fins open. Very few vertices, so the outline needs subdividing. Also has two stingray skins for the sand flat |
| Fab: Manta, Bilalov, $29.99 | `c3b55c46-7154-4872-a43c-9ca67000762a` | FBX and Unreal, 11k triangles, 2K | **No.** Thick body, short stubby wings, visible polygons; 2K is under the 2,800 texels this note asks for |
| Fab: Giant Manta, Nesterov, $23.99 | `06fc0d66-020b-4205-9ecc-1ebda0ad814d` | FBX, no Unreal version | Better shape than Bilalov's, broad smooth white bands. Third choice |
| Fab: Shark Pack, Bilalov, $149.99; Bull Shark, Viverna, $34.99; Whale Shark, Bilalov, $29.99 | `c393312c-9a5d-4875-a423-b19fd09e223c`; `de373d39-5d1f-4537-b9ef-cebfe725e4a5`; `9bbda14f-5923-4ce9-ac5c-7d4e8fd48b30` | FBX and Unreal | Prices V. Bilalov's are 2K game models; his whale shark is 11.5k triangles with a pointed head and polka dots: **no.** The Bull Shark (4K, 16k triangles) has its jaw open and teeth showing: a monster, not a resident |
| **Our generated shark and eagle ray** | `aquarium/` | 1.6 MB shark | **No, near the glass.** CPU render: corrugated fan fins, louvre gills, bull's-eye eye, slab ray. Fine as the reef's small distant passer |
| Sand, rock | Poly Haven (CC0), Megascans (free on Fab) | 4K to 8K | Enough; far and hazed |

Pixels for each animal are in section 2.

**With a token:** manta, two or three shark species, whale shark and trevally, all at a high standard and at no cost. Buy only the eagle ray. Chance of reaching the bar about 60% (G; was 70% before the models were seen large).
**Without a token:** buy the Ocean Stingray Pack and the eagle ray, about $50. No calm shark or whale shark good enough was found on Fab, though the same maker's Great White and Hammerhead ($19.99 each) were not looked at closely. The trevally and sardine scans need a token too, so this is a tank of rays, and any school would need another source. About 35% (G). Fab also needs the owner's Epic account.
**With neither:** do not build it. Fab's free animals are toys (V).

**Gaps with no good free asset:** textured grey reef shark, sandbar, whitetip, zebra shark, spotted eagle ray. Routes: recolour 54A or 87 for grey reef and sandbar (likely, since they share one body plan); buy the eagle ray; leave out whitetip and zebra shark. AI image-to-3D of a shark: unlikely at 2,000 px or more (G), perhaps for a far one.

**Unknown:** whether the downloads carry a skeleton (the API gives only an animation count), and whether each model's rest pose is straight. The shader swim needs a straight one.

### Close skin and eyes
- **Shark skin:** dark, matt, faintly silky. No clear coat and no fish glitter: the reef's silver film must be off. Roughness about 0.45 to 0.6 with a broad weak sheen (G), and a soft irregular edge where the grey meets the white.
- **Light sells it more than texture:** moving soft light on the back, blue fill from the side, sand light on the belly.
- **Eye:** a separate glossy ball with a slit pupil, a dark rim, and one small highlight from the surface. Unreal's eye model is not needed at about 25 px (a 15 to 20 mm eye at 1 m, computed). A dead or painted-on eye is the first thing people see. Mantas: a dark eye on the side of the head; easier.
- **Mouth and gills:** still is acceptable on a cruising shark. A slow gill flutter of 2 to 4 mm would lift a close pass. A manta's rolled head fins must be right and can be static.

## 6 Engine

| Need | In 5.9? | What we write | Cost and fallback |
|---|---|---|---|
| Shader swim for sharks | Yes, ours: `fish_move.hlsl` | A nose-led curve: `half_amp = 0.055 - 0.03 s + 0.075 s^2` (computed; quietest at 0.2 lengths as Webb and Keyes found, tail 0.20 peak to peak). Today's is quietest at 0.37 | Small |
| Shader wing for the manta | Partly | `lift = BL * [0.41 A_side r^1.8 sin(2 pi (phase - 0.35 r - 0.3 s)) + D r^1.5]`, with `A_side` per wing and `D` the held dihedral. The 0.41 is half of Fish's 0.82; the exponents and wave numbers are G | Small. **Raise the displacement limit:** the tip moves about 66 cm each way plus dihedral, and `aq_materials.py` caps it at 60 cm (V) |
| Skeleton, a few heroes | Yes: `Engine/Classes/Components/PoseableMeshComponent.h`, `SetBoneTransformByName`; the base class keeps previous transforms (V, source) | A bone chain and skin weights by script; feed the same swim curve to the bones | Fine for ten animals (G) |
| Skeleton, many | Yes: `InstancedSkinnedMeshComponent.h` with `AnimRuntimeTransformProviderData.h`, bones from the CPU, current and previous (V, source) | A C++ provider | Not needed here |
| Nanite on skinned meshes | `r.Nanite.AllowSkinnedMeshes`, default 1 (V, `NaniteResources.cpp`) | Nothing | Ordinary meshes are fine for ten animals |
| Beams in water | Yes: volumetric fog with one directional light function | Thinner water, start distance, broader pattern | 4.05 ms at the finer grid (V, `underwater-look.md`). Fallback: beams in a material |
| Per-view sun, water, eye, scale | **No: fixed in our shaders and `views.py`** | Move them to per-view settings | Needed by every view after the reef |

Paths are under `/mnt/c/Program Files/Epic Games/UE_5.9/Engine/Source/Runtime/`.

**Skeleton or shader? Shader first.** Our swim is a measured curve; a bought clip is an animator's loop that repeats, ignores speed and cannot bank into a turn. The shader keeps phase continuous through any speed change and already has correct motion vectors. Bones win for three things: a tight S-turn, a jaw, and a wing that keeps its thickness when raised steeply. If the manta's wing shears or thins, give the manta alone about 16 bones and drive them from the same equation. Never play the shipped clips, but do compare against them.

**What the 32-byte record cannot say** (V, code): left and right wings differing, held dihedral, head fins, mouth, gills, eye, head yaw on its own, an S-bend. The unused 16-bit field carries the first two at 8 bits each. That is enough to start.

**Cost.** Far fewer meshes than the reef and almost no overdraw, so it should be the cheapest view (G). Fog and upscaling dominate. The full reef measured 28.7 ms at 4K output (V, `underwater-look.md`), so 60 fps on two screens from one RTX 4060 is unproven. That run itself is flagged as short, and its bounce-light time looked too low. Fallback order: fog grid, internal resolution, beams in a material.

### Smooth blue without bands
- **The problem:** at the target colours, screen luma runs from code 85 to 127, only 42 steps over the height, or one every 51 px at 4K. One stop darker, 32 steps, one every 68 px (computed).
- **What exists (V):** `SMRgbToNv12.usf` adds moving noise of half a code before the link. `stream_service/gpu.py` then debands, adds a fixed pattern and encodes again at 8 bits, about 40 Mbit/s at 4K60.
- **Test run today** (V as run; CPU, x265, a still gradient at 1280x720 and 48 frames, bit rates scaled by area; it leaves out stream_service's own deband and pattern). Error is the 8 px average against the ideal, in codes:

| Chain | After the link: rms / peak | After the final encode: rms / peak | Biggest 8 px step (ideal 0.58) |
|---|---|---|---|
| 8-bit, no noise | 0.158 / 0.32 | 0.160 / 0.35 | 1.00: plain bands |
| **8-bit, moving noise (as built)** | 0.034 / 0.17 | 0.080 / 0.39 | 0.72 |
| 8-bit, noise plus grain of 1 code | 0.160 / 0.70 | 0.181 / 0.81 | 0.98 |
| 10-bit all the way | 0.030 / 0.14 | 0.041 / 0.20 | 0.62 |
| 10-bit link, 8-bit final with plain random noise | 0.030 / 0.14 | 0.157 / 0.53 | 0.97 |

- **Meaning:** the moving noise is worth keeping. Coarse grain makes it worse, because the encoder turns it into blocks. A 10-bit link alone buys nothing unless the last 8-bit step uses the same fine noise. The whole picture will compete for bits, NVENC is not x265, and local dimming can add steps of its own.
- **Order of work:** (1) this gradient, moving slightly, through the real path on a Frame TV, by day and dark; (2) if it bands, use the moving noise at the final encode instead of the fixed pattern; (3) then 10-bit from the drawing to the TV, if its browser plays Main10 (not checked).
- **Help from the picture:** beams, specks and drifting brightness of 3 to 5% break up a gradient in a way that belongs there.

### Two screens
- One tank, two panes 4 m apart (gap between inner edges 2.34 m).
- With today's eye blend of 0.5, the unseen gap is 2.3 m at the glass, 2.8 m at 4 m in and 3.8 m at 12 m in: **3.6 to 5.9 s at 0.65 m/s** (computed for a 2.75 m eye; the chosen 2.0 m gives 3.6 to 6.7 s, and 1.5 m gives 3.6 to 7.8 s).
- At full blend it is 9 s at 4 m in and 19 s at 12 m, too long to connect the two sightings. With separate eyes the same animal is on both screens beyond 4 m, which is wrong. The change comes at a blend of about 0.42. **Keep 0.5.**
- **In the gap the animal simply swims on.** Nothing is scripted. No turn, change of speed or close-pass step may begin there; anything begun in view may finish there. People learn the delay and start turning their heads, and that is the best thing about two screens.
- The manta should cross both about one lap in two. Bubble column, sand and beams must line up across the gap.

## 7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Animals too crisp and too saturated far off | Water that takes red and contrast by distance | Contrast at 8 m about 41% of near; thumbnail beside the aim picture |
| A stiff front half, tail wagging | Nose-led curve, nose and tail out of phase | Track nose and tail in a clip: 0.11 and 0.20 lengths peak to peak |
| Manta flapping like a bird, evenly | 0.2 to 0.4 Hz, wave running out along the wing, glide held at the top, outer wing larger in turns | Overlay on the aquarium footage in Fish 2016 |
| Plastic skin, dead eye | Matt skin with moving light; a real glossy eye | Still at 1 m, asked cold: photograph or not? |
| Traffic: evenly spaced, or all the same way round | Own direction, own ring, giving way, empty spells | An hour's log: gaps between passes vary at least fivefold; both directions present |
| The same pass again | Wandering rings, no clip loops | No two passes within 30 minutes match in depth, height and speed together |
| Flat blue card behind | Beams, specks near the glass, sand band, haze gradient | Cover the animals: does it still look like water? |
| Bands or crawling blocks in the blue | Section 6 | Real TV, dark room, from 1 m |

## 8 First spike, and what kills the view

**Spike: one manta, empty blue water, one pane, 60 seconds.** Digital Life 84B (or the Ocean Stingray Pack's manta), shader wing, water at 0.11, broad beams, sand band, life size, eye 2.0 m. It comes in at 9 m, banks at 3 m showing its belly, and leaves. Then the bronze whaler, recoloured, passing at 1.2 m. Put it on a real Frame TV through the real video path.

Before that, two cheap checks: download one model and look at its rest pose and skeleton; run the gradient on the TV.

**Kill it if** either holds after one round of fixes:
- the owner, shown the clip cold at 2.75 m, says "good graphics" and not "is that a film?";
- the blue bands on the Frame and 10-bit cannot be delivered.

**Do not kill it for** the shark alone failing at 1.2 m. Keep sharks beyond 3 m and let the manta come close.

## 9 Honest verdict, and what it shares

**Good with the Sketchfab token; doubtful without it. Superb needs three things together:** the Digital Life manta or its equal, a wing that moves like the footage, and clean blue. It has the simplest scene of any view, the best-measured animals and the strongest use of two screens. Its weakness is that it has nowhere to hide: a viewer studies one animal for ten seconds at 2,000 pixels.

- **Shares with the reef:** water, fog, beams, sand, specks, trevally, encoder, feed.
- **Shares with kelp and school:** the school, its fear response, thinner water, a leopard shark on the same swim curve.
- **Shares with jellies:** the banding work and the thin-water settings.
- **Pays for, on behalf of the later views:** scale, eye, sun and water set per view; wing asymmetry in the record; residents.

## 10 The owner's questions

- **Ten seconds:** depth and quiet. One big dark animal, and how slowly it moves.
- **Ten minutes:** that they are individuals. One shark always comes from the left, the small ones follow the manta, the school opens and closes. On two screens, that you can guess when it will reappear.
- **Tenth week:** the whale shark you have seen four times; the stir before feeding; the light by time of day. If every animal is on screen most of the time, it is wallpaper by week three.
- **A lit room:** yes, better than most. The target is mid-bright blue with pale sand, and silhouettes survive glare. The night version will not: show it only when the room is dark.
- **The second screen:** the same tank 4 m along. Often it is just blue with a distant shape, and that is right. On a single TV everything works except the waiting.

## Independent check, 23 Dec 2026

**Confirmed**
- 14 of the 15 Sketchfab models in section 5 answered live: they exist, are marked downloadable, and match on licence, faces and animation count. Only `c8c0853a…` did not (the site rate-limited); it matches a reply saved earlier the same day.
- All Fab listings exist at the stated prices (US price tiers; the site shows pounds).
- Fish 2016 and 2018, Weihs, Webb and Keyes, Tate, the Georgia whale shark paper, Gleiss and Fong, read against the figures here. Exceptions are corrected above.
- The scale, pixel and crossing-time tables, recomputed. So was the shark curve: 0.11 at the nose, 0.20 at the tail, quietest at 0.2.
- Engine: poseable mesh, skinned instances with previous bones, skinned Nanite on by default, and the 60 cm movement cap in `aq_materials.py`.

**Corrected**
- Water contrast at 0.11 per metre: every figure was one column out.
- The eye and field that finsbury's screens really get, and the wrong picture width in the room file.
- The Fab manta named as the no-token hero is not good enough. A better one was missed.
- Verdicts on the trevally, the bronze whaler and the manta's head fins; the no-token odds and shopping list.
- Manta speed range, shark tail beat, shark speeds, crossing times.

**Unproven**
- Whether any download carries a usable skeleton or a straight rest pose. The API gives only an animation count.
- That any of these animals passes for film at 2,000 px or more. The previews are renders at 1920 px or less.
- The shader wing, the banding result on NVENC or a TV, life size on the wall, and 60 fps on two screens.
- Eagle ray speed and beat; the 0.11 water figure; every percentage marked G.
