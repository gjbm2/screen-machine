# Art direction: the first aquarium scene, as a buildable brief

23 Dec 2026. For whoever writes the layout, material, light and world-service contracts.

Claim marks: **VERIFIED** = I read the source file, paper text or dataset, or measured the image or computed from it;
**REPORTED** = from a search summary or a page read through a summariser, URL given; **GUESS** = my judgement, tune by eye.
Numbers in tables are GUESS unless marked. Units: metres, seconds, linear sRGB albedo unless stated.

## 0. The answer in ten lines

1. **One place, one time**: a sheltered Indo-Pacific reef, 3 to 6 m deep, mid-morning, clear water (25 m visibility).
   A coral bommie, a sand groove beside it, a lower spur opposite, open blue behind.
2. **Living coral is dark brown, not pastel.** Measured mean reflectance is about 2.5% in blue and 8% in yellow to red.
   The current test render's corals are far too pale. This is the largest single fix.
3. **White-balance the water like a cameraman does.** Neutral at 2 m from the glass, going blue with distance. The
   current render has no warm pixels at all; the reef photographs have 12 to 32%.
4. **Real blacks.** A reef is full of holes. Darkest 1% of pixels near 0.1 to 2% luminance; the render's is 4.7%.
5. **Cover it.** Coral touches coral. No isolated colonies standing on clean sand.
6. **Everything soft moves on one wave.** One surge field drives fans, leather corals, fish and specks together.
7. **Caustics flicker faster than they do now** (0.7 to 1 Hz at a point) **but with less contrast** (15 to 25%, not 40%).
8. **The sparkle comes from many small real things**: orange anthias, fish flanks turning, pale coral tips, specks.
9. **About 600 fish on screen, 80% of them small and close to the coral.** One large visitor at a time, rarely.
10. **An hour never repeats**: slow random drifts and events with minimum gaps, no loops.

## 1. Evidence worth designing from

### Reef photographs I measured
Wikimedia Commons; statistics in linear light over the whole image, resized to 640 px. VERIFIED (measured). They are
photographs with unknown processing (the Red Sea set is a GoPro and looks strongly graded), so treat as ranges.

| Image | Y 1% | Y median | Y 99% | Warm pixels | Median saturation |
|---|---|---|---|---|---|
| [Red Sea reef 1](https://commons.wikimedia.org/wiki/File:20150309--GOPR1886_(16809280336).jpg) | 0.001 | 0.114 | 0.66 | 23% | 0.86 |
| [Red Sea reef 2](https://commons.wikimedia.org/wiki/File:20150309--GOPR1887_(16835146925).jpg) | 0.001 | 0.123 | 0.68 | 26% | 0.69 |
| [Red Sea reef 3](https://commons.wikimedia.org/wiki/File:20150309--GOPR1888_(16212799694).jpg) | 0.001 | 0.111 | 0.58 | 12% | 0.65 |
| [Table corals, shallow](https://commons.wikimedia.org/wiki/File:Acropora_hyacinthus_232799223.jpg) | 0.021 | 0.104 | 0.40 | 24% | 0.18 |
| [Reef slope with sea snake](https://commons.wikimedia.org/wiki/File:Aipysurus_laevis_23225579.jpg) | 0.006 | 0.116 | 0.54 | 22% | 0.18 |
| [Surgeonfish on reef](https://commons.wikimedia.org/wiki/File:Acanthurus_sohal.jpg) | 0.005 | 0.152 | 0.86 | 32% | 0.23 |
| **Our `compare/unreal_4k.png`** | **0.047** | **0.173** | **0.54** | **0%** | **0.76** |

"Warm" = sRGB R > 1.02 G and R > 1.15 B. The Unreal frame also had its sun's red and blue swapped (README section 5), so
part of its zero is that bug.

Red Sea set, by region (VERIFIED): water at the top Y 0.26 to 0.32, mid frame 0.18 to 0.19, low against the reef 0.11 to
0.13. So **open water is 2 to 3 times brighter at the top of frame than at the reef line**. Near reef: mean Y 0.11 to 0.16,
standard deviation / mean 1.2 to 1.8. Our render: the reef half has mean 0.20 and 0.66. The mean is not the problem; the
missing darks are.

What the eye gets from the best of them (Red Sea 2), and what to copy:
- The reef fills the lower half as one continuous knobbly mass with a sloping crest. No sand visible between colonies.
- A second reef mass 10 to 15 m back is a pale blue ghost with no detail.
- 100 or more orange anthias, 5 to 9 cm, all within about 1 m of the coral, pointing in different directions.
- A looser band of larger grey-blue fish (fusiliers, unicornfish) higher and further back, nearly silhouettes.
- Only two or three real colour accents (yellow fire coral and encrusting patches, purple-brown Pocillopora).
In the table coral image: pale growing rims on every plate, soft wide caustics (not a fine net), black shadow under plates.

### Water, light and surfaces
- **Coral reflectance** averages about 2.5% at 400 to 500 nm and about 8% at 550 to 650 nm (Hochberg et al. 2004, 5,199 in
  situ spectra). REPORTED: https://link.springer.com/doi/10.1007/s00338-003-0350-1
- **Measured benthic spectra** (HydroLight bottom files: Bahamas CoBOP, and Maritorena, Morel and Gentili 1994), read and
  converted to linear sRGB under D65. VERIFIED: https://misclab.umeoce.maine.edu/ftp/classes/OO2011/incoming/Fernanda/HE5/data/botmrefl/

| Surface | Linear sRGB | Hex |
|---|---|---|
| Hochberg mean coral (approximate curve from the two figures) | 0.094, 0.064, 0.019 | #564826 |
| "Average coral", Bahamas | 0.230, 0.142, 0.044 | #84693B |
| Brown algae | 0.098, 0.056, 0.020 | #584327 |
| Red coralline algae | 0.193, 0.077, 0.069 | #794E4A |
| Turf algae | 0.215, 0.163, 0.088 | #807054 |
| Green algae | 0.205, 0.239, 0.036 | #7D8635 |
| Coral sand | 0.565, 0.448, 0.327 | #C6B29B |
| Ooid sand (very clean) | 0.665, 0.589, 0.447 | #D5CAB2 |
| Hardpan (rock with film) | 0.447, 0.373, 0.245 | #B2A488 |

- **Clear-water coefficients**, Jerlov type IB, averaged over camera-like bands (R 605, G 540, B 465 nm; Gaussian sigma
  30, 32, 28), per metre. VERIFIED (computed from the tables in https://pypi.org/project/jerlov/ : Williamson and Hollins
  2022 for a and b, Jerlov 1976 for Kd):

| | R | G | B |
|---|---|---|---|
| absorption a | 0.218 | 0.071 | 0.040 |
| scattering b | 0.118 | 0.123 | 0.133 |
| beam c = a + b | 0.336 | 0.194 | 0.173 |
| downwelling Kd | 0.240 | 0.079 | 0.038 |

  c at 550 nm is 0.188, and visibility is about 4.8 / c = **25 m**. The present layout's `sigma_t` [0.42, 0.13, 0.10] is
  redder-absorbing and clearer in blue than this; its `kd` red of 0.40 is much too strong.
- **Caustic contrast falls with depth.** Standard deviation / mean of downward irradiance at 532 nm: 0.54 at 0.86 m, 0.38 at
  1.7 m, 0.22 at 2.8 m, 0.16 at 3.8 m, 0.08 at 6.7 m, 0.05 at 9.6 m. VERIFIED in the same package's table of Darecki et
  al. 2011 (values read off a figure by its author). One site, one set of winds.
- **Caustic flicker** at a fixed point peaks at 1.54 Hz at 1 to 2 m, 0.83 Hz at 4 m, 0.80 Hz at 6 m, 0.67 Hz at 10 m
  (Sabbah and Hawryshyn 2013, a lake). REPORTED: https://bmcbiol.biomedcentral.com/articles/10.1186/1741-7007-11-77
- **Our caustic texture** through the present formula (`min()` of two taps, power 2): standard deviation / mean 0.40, 99th
  percentile 2.7 times the mean. VERIFIED (computed from `caustic_tile.png`, flat, no blur). Right for about 1.5 m of
  water, twice too strong for 3 to 4 m. It drifts at 0.05 m/s (`layout.py`, `speed_mps`), which with filaments 0.2 to 0.4 m
  apart gives roughly 0.1 to 0.3 Hz: several times too slow (derived).

### Reef structure
- **Protected spur and groove**: spurs 1.5 to 4 m high and 3 to 12 m wide with 80 to 90% coral cover, dominated by branching
  and plating Acropora, Isopora, Pocillopora; grooves 2 to 10 m wide with steep or overhanging walls, floored with rippled
  carbonate sand and some rubble. Exposed spurs are lower (1 to 2.5 m), with encrusting and corymbose corals and coralline
  algae. VERIFIED: Duce et al. 2016, https://researchonline.jcu.edu.au/43935/
- **Cover varies widely**: nearby Raja Ampat reefs range 10 to 86% hard coral. REPORTED: https://peerj.com/articles/17132
- **Colony sizes are skewed**, close to log-normal: many small, a few large carry the cover. In the Maldives, dead tissue
  averaged 27% of a staghorn colony, 11% of Porites, 3% of tables, and rose with size in those three groups. VERIFIED:
  Pisapia et al. 2016, https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5046149/ . Its size table is ambiguous about units, so I
  took only the shape. **Big old colonies must have dead patches.**
- **Juveniles** (under 5 cm): 5.5 to 11.8 per m2 on the Great Barrier Reef. REPORTED: https://pmc.ncbi.nlm.nih.gov/articles/PMC4444195
- **Largest measured Porites**: 10.4 m across, 5.3 m high. REPORTED: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8376919/ . A 2.5 m bommie is ordinary.
- **Fish density**: 4,428 individuals per 500 m2 transect on Red Sea reefs (8.9 per m2); blue-green chromis 54%, sea goldies
  35%. REPORTED: Khalaf et al. 2014, https://pensoft.net/J_FILES/1/articles/5476/5476-G-1-layout.html
- **Anthias**: females to 7 cm, males to 15 cm, aggregations above outcrops, up to 10 females per male. REPORTED:
  https://fishbase.se/summary/6568 , https://fishesofaustralia.net.au/Home/species/4402
- **Specks**: aggregates over 0.5 mm number "a few per litre" in ocean surface water. REPORTED (Alldredge review).
- **Surge**: a sea plume sways at the wave frequency, with only tiny fast branch vibration on top. VERIFIED (abstract and
  text): https://arxiv.org/abs/2009.11764 . Linear wave theory, wave 0.4 m high, 7 s period, 5 m deep: water at the bed moves
  **0.27 m either way, 0.24 m/s peak**, and the wave is 46 m long. VERIFIED (computed).

### Tanks, films and games
- **Okinawa Churaumi's Coral Sea** is the best model for our subject: 300 m3, about 400 colonies of about 80 kinds, open to
  direct sun, laid out from a dive on the reef outside. REPORTED: https://churaumi.okinawa/en/area/the-coral-reef/coral-sea .
  Georgia's Pacific reef: 164,000 gallons, over 200 colonies, crashing wave overhead. REPORTED: https://www.georgiaaquarium.org/?p=878
- **Pixar's five signs of being underwater**: lighting (caustics and beams), particulate matter, surge and swell, murk, and
  reflection and refraction. Surge drove the grass, soft coral and particles from one system. They then pulled back from
  photorealism and over-saturated; we should take the five and not the last step. REPORTED:
  https://www.cgw.com/Publications/CGW/2003/Volume-26-Issue-5-May-2003-/Cover-Story-Depth-Perception.aspx
- **Framestore's Hope Reef** (approved by a marine scientist): species-specific corals grown and reseeded so none repeats;
  foreground colour true, fading with distance; surface light separated from seabed light; any species that would not drift
  that far from the coral was removed; no camera move that feels like CG. REPORTED:
  https://www.cgw.com/Press-Center/In-Focus/2021/Framestore-Creates-Stunning-CG-Underwater-Enviro.aspx
- **Abzu**: water made clearer than life; fish turn individually, not all at once; subsurface light and the glow at kelp
  edges mattered. REPORTED: https://www.gamedeveloper.com/design/-i-abzu-i-and-the-challenge-of-conveying-emotions-through-game-design
- **Subnautica 2** designers name placed light, empty space as breathing room, and lines or movement that draw the eye.
  REPORTED: https://mein-mmo.de/en/exclusive-why-we-hate-underwater-levels-but-love-subnautica-2-heres-what-6-of-the-game-designers-say,1570132/
- **Divers' practice**: set white balance on a grey card or neutral sand at the subject's depth, again every 3 to 5 m;
  strong foreground plus a background with depth; balance the opposite side. REPORTED:
  https://www.scubadiving.com/how-to-use-white-balance-card-for-underwater-video , https://uwphotographyguide.com/node/1063

I did not watch any footage. The Abzu GDC talk, BBC behind-the-scenes and QUT Living Reef gave no usable technical detail.

## 2. The window

**Decision to take early: a true window has a narrow view.** A 65 inch screen is 1.44 x 0.81 m. From 2.5 m that is 32 degrees
wide and 18.5 high (computed). The test scene used 60 degrees. A true window looks like a telephoto documentary shot, which
helps realism, but the scene must be composed for it.

- **Design eye** 2.5 m from the glass, centred, screen upright. Keep it configurable per screen.
- **World scale 1.6**: the pane is 2.30 x 1.30 m of reef and the virtual eye 4.0 m behind it. The field of view is unchanged; the
  scene simply looks like a bigger tank. At 1.0 the bommie would not fit; above 2 the fish become too small across a room.
- **Frame size at distance d behind the glass** (65 inch, scale 1.6): width 0.576 (4 + d), height 0.324 (4 + d).

| d | 0.5 | 1.5 | 3 | 6 | 10 | 18 |
|---|---|---|---|---|---|---|
| Frame, m | 2.6 x 1.5 | 3.2 x 1.8 | 4.0 x 2.3 | 5.8 x 3.2 | 8.1 x 4.5 | 12.7 x 7.1 |

- **The water surface is never in frame.** It is 4.4 m above the pane's centre and would enter only beyond about 23 m, where it is
  fogged out. So drop the surface mesh, Snell's window and reflections from the first scene and spend the time elsewhere.
  Its effects stay: caustics, shafts, brightness from above.
- **What is big on screen** (4K pixels): 8 cm anthias at 3 m, 76; 25 cm fusilier at 6 m, 167; 20 cm surgeonfish at 1.5 m, 242;
  1.2 m Napoleon wrasse at 8 m, 667. Only animals within about 3 m need close-up skin.
- No camera movement at all. A tank window does not drift.

Axes used below: x right, y up from the pane's centre, d into the scene; metres. Pane centre is 4.4 m deep; the sand is
1.2 m below it (5.6 m deep); reef crests reach 0.3 to 0.9 m above it (3.5 to 4.1 m deep).

## 3. Composition, first window

Shape: a heavy mass left of centre, a pale S-curve of sand leading in from lower right, a lower mass right, open blue in the
upper right. Reef 50 to 55% of the picture, open water 35 to 40%, sand 8 to 12%.

| Layer | d | What | Size and place |
|---|---|---|---|
| Sill | 0.2 to 1.2 | Dark dead framework with coralline algae, small encrusting corals, Christmas tree worms, one clam; stays low and in half shadow | Bottom 8 to 10% of frame; rises to 25% at the far left |
| Near accent | 1.3 to 1.8 | One sea fan, 0.8 m, three-quarters on, partly cropped by the left edge | x -1.4, y -0.9 to -0.1 |
| **Hero bommie** | 2.2 to 5 | Old Porites head overgrown on top: 2.6 m wide, 2.0 m high. One 1.5 m table coral jutting right from its shoulder with black shadow under it; a cave at the base 0.6 m wide | Centre x -0.7; crest y +0.6 at x -1.0, sloping down right |
| Sand groove | 1 to 12 | Rippled sand, ripple spacing 8 to 15 cm, rubble against the edges, 1.2 m wide near, 3 m wide far | From x +0.9 at d 1.5, curving to x +0.3 at d 10 |
| Right spur | 3.5 to 9 | Lower: staghorn thicket 2.2 m across, leather corals, second table 1.1 m, soft corals under the ledge | Crest y -0.35 at d 4, rising to y +0.4 at d 9 |
| **The stage** | 4 to 12 | Open water; fusiliers, visitors, shafts | Upper right third; keep empty of coral |
| Back spur | 11 to 16 | Same kit, low detail, contrast 10 to 5%, three or four recognisable plates and heads on its skyline | Full width, broken by a gap at x +1.5 |
| Ghost | 18 to 24 | One bommie shape and a slope, contrast 3 to 1% | Left of the gap |

Rules:
- The hero's crest line crosses the blue, so coral tips and anthias are seen against bright water. Best contrast in the frame.
- Overlap each layer with the next. Every depth change must be readable from overlap and haze alone.
- Darkest place: under the table and in the cave. Brightest: sand at d 2 to 4 and pale coral tips on the crest. Put both near
  each other, about a third in from the left.
- Every colony sits on framework, wall, or another colony. On the sand: rubble, mushroom corals, two or three small heads only.
- Leave one plain area (the blue, and part of the sand). The eye needs it for hours of viewing.

### The second window
- Build one world, not two sets: a sand basin with reef around it, the room standing in the basin. The sun has one position.
- Lay the hero spur so it runs on past the first pane's edge and appears in the second pane as its near mass.
- The second pane gets its own quieter subject (a wall with fans and soft corals, a cleaning station) and its own blue gap. If it
  faces more towards the sun it will be backlit: more shafts, more silhouettes, edge-lit fans. Let it be different.
- Populate the hidden wedge between the panes. Fish leaving one pane must arrive in the other after distance / speed: 4 m at
  0.5 m/s is 8 s. That single effect sells "one world" more than anything.
- **Not found**: TV sizes and positions for either deployment. The layout above assumes 65 inch; it needs the real geometry.
- Before the second pane exists, keep reef at least 4 m beyond both edges, for shadows and off-axis views.

## 4. The reef's contents

### Cover (looking at reef surfaces, not sand)
Hard coral 50% (60 on crests, 30 on walls), turf-covered dead framework 17%, coralline algae crust 12%, soft coral and
fans 10%, rubble and sand pockets 8%, sponges and other 3%.

### Colonies within 12 m
About 60 m2 of reef surface. Draw diameters from a log-normal: median 18 cm, sigma(ln) 0.85, cut at 5 and 220 cm. That gives
4.4 colonies per m2 at 45% cover, 37% of them under 15 cm, and the 8% over 60 cm carrying 56% of the cover (computed).
Then add 5 to 10 recruits per m2 (1 to 5 cm) as cheap instances. The present test has 120 corals in the whole scene.

| Coral | Count | Size | Where | Albedo, tissue (linear) |
|---|---|---|---|---|
| Table Acropora (hyacinthus type) | 4 | 0.9 to 1.6 m | Crest shoulders | 0.15, 0.095, 0.032; rim 4 cm wide 0.45, 0.40, 0.28 |
| Staghorn Acropora | 60 in 3 thickets | colonies 25 to 60 cm, thickets 1.2 to 2.2 m | Right spur, bommie foot | 0.15, 0.095, 0.032; tips 0.45, 0.40, 0.28 |
| Bushy and finger Acropora | 70 | 10 to 45 cm | Everywhere bright | half brown as above; quarter 0.12, 0.105, 0.035; quarter 0.07, 0.085, 0.16 with lavender tips 0.30, 0.26, 0.36 |
| Pocillopora | 55 | 8 to 35 cm | Crest and gaps | 0.17, 0.085, 0.085 |
| Massive Porites | 22 | 15 to 120 cm, plus the bommie | Base, walls | 0.21, 0.15, 0.065 |
| Finger Porites | 6 patches | 40 to 90 cm | Spur sides | 0.21, 0.15, 0.065 |
| Brain and star corals | 60 | 8 to 50 cm | Walls, everywhere | two thirds brown; a third 0.075, 0.12, 0.045 with darker valleys |
| Plates (Montipora, Echinopora, Pachyseris) | 30 | 20 to 80 cm, in tiers | Shaded flanks | 0.13, 0.075, 0.035, pale rim |
| Encrusting Montipora and others | 45 | 10 to 60 cm | Over framework | 0.13, 0.075, 0.035; six at 0.26, 0.17, 0.035 |
| Fire coral | 5 | 25 to 60 cm | Crest, one near the hero | 0.26, 0.17, 0.035, white tips |
| Goniopora (long polyps, moving) | 8 | 20 to 50 cm | Lower wall near d 2 | 0.13, 0.12, 0.05 |
| Mushroom corals | 14 | 8 to 20 cm | Rubble | brown |
| Leather corals | 20 | 15 to 60 cm | Right spur | 0.24, 0.19, 0.11 |
| Soft tree corals (Dendronephthya) | 10 | 10 to 35 cm | Under ledges only | 0.42, 0.09, 0.12 |
| Sea fans | 5 | 0.4 to 1.1 m | Edges facing across the surge | 0.20, 0.06, 0.09 |
| Barrel sponge, feather stars, clams | 1, 6, 2 | 0.7 m, 15 cm, 25 cm | Sand edge, high perches, sill | dull browns; clam mantle may be vivid |

About 420 colonies. Albedos are GUESS, scaled to sit inside the measured spectra of section 1. Vary each colony +/-15% in
value and +/-4 degrees in hue, and vary within the colony: tops lighter, bases darker, rims pale.

**Colour budget** (restraint): browns, olives and tans on at least 80% of coral surface; strong colour (red, yellow, violet) on no
more than 5% of the picture, never in more than three places. Colour comes from fish.

Asset notes:
- The Smithsonian scans are bleached skeletons. As they are, they will look like a dead reef. Use shape and normals from them and
  replace the colour: tissue albedo above, multiplied by cavity and by the scan's own detail normalised to mean 1.
- Suitable shapes in the manifest: Madrepora hyacinthus (table), Acropora valenciennesi, Madrepora formosa (staghorn), Madrepora
  humilis, Porites lobata, P. cylindrica, Pocillopora meandrina and damicornis, Goniastrea favulus, Diploastrea heliopora,
  Pachyseris torresiana, Montipora danae, Echinopora, Fungia, Tridacna squamosa. VERIFIED (titles read; shapes not viewed).
- Live-coloured Sketchfab scans need a token and carry the water's cast and baked light. Fish: the CC0 scans have fusiliers,
  bannerfish, angelfish, parrotfish, snappers, but **no anthias, damselfish or surgeonfish** (see `Aquarium assets/sources.md`).
  Those three are the core of this scene. At 50 to 100 px they can be modelled well enough; the surgeonfish needs care.
- Avoid tube sponges in bamboo-like clumps: in the current render they are the most artificial thing on screen.
- Do not mix oceans. The owner's reference has a Caribbean reef, but the available fish, most corals and the Churaumi model are
  Indo-Pacific. Take its light and fish density, not its species. If the lead prefers Caribbean, change the species table whole.

### Substrate
- **Sand**: 0.565, 0.448, 0.327, darker by 40% in ripple troughs and where rubble collects; coarse grains and shell bits within 3 m;
  faint tracks and pits. Not a flat plane: +/-10 cm over 2 m, banked against the reef.
- **Rubble**: broken staghorn sticks 3 to 12 cm, 0.28, 0.22, 0.14, some pink with crust; 100 to 200 per m2 in a 30 cm band where reef
  meets sand, thinning out over a metre. This band hides the join that gives CG reefs away.
- **Framework** (no bare rock anywhere): turf 0.215, 0.163, 0.088 on lit faces, fuzzy at 3 to 8 mm; coralline crust 0.193, 0.077, 0.069 on
  steep and shaded faces, in patches 5 to 40 cm; sediment dust on ledges.
- **Partial death**: turf patches on 10 to 25% of the area of colonies over 60 cm, less on tables.

## 5. Light and water

- **Sun**: 45 to 50 degrees up, so 30 to 32 degrees from vertical under water. From upper right and slightly ahead: 60 to 70 degrees to the
  side of the view axis. This rakes the coral, puts shadow gaps between colonies, and slants shafts down to the left.
- **Light colour at the reef** before white balance (Kd above, slant path 5.2 m): 0.29, 0.66, 0.82. Relative to its value 2 m from the glass,
  colour by viewing distance (absorption only, VERIFIED computed):

| Distance from glass | 2 | 4 | 6 | 8 | 12 | 16 | 24 |
|---|---|---|---|---|---|---|---|
| R | 1 | 0.74 | 0.56 | 0.43 | 0.28 | 0.19 | 0.09 |
| G | 1 | 0.88 | 0.78 | 0.69 | 0.54 | 0.43 | 0.27 |
| B | 1 | 0.92 | 0.85 | 0.78 | 0.66 | 0.55 | 0.40 |

- **How to do it simply**: make the sun near white at reef depth (1.0, 0.97, 0.93) and the ambient blue (0.55, 0.80, 1.0), then apply distance
  attenuation with c per channel and add the veil. Measure distance from the glass, not from the virtual eye 4 m behind it:
  there is no water in the room. Any fog must start at the pane.
- **Contrast left at distance** (exp(-c d), R G B): 3 m 0.37 0.56 0.60; 5 m 0.19 0.38 0.42; 8 m 0.07 0.21 0.25; 12 m 0.02 0.10 0.13; 16 m 0.01 0.05
  0.06; 22 m 0.00 0.01 0.02.
- **Open water on screen**, display-referred linear: top 0.020, 0.30, 0.62 (#2795CE); middle 0.013, 0.19, 0.50 (#1E79BC); at the reef line 0.010,
  0.10, 0.34 (#19599E). Close to the Red Sea photographs, pulled back a little. The horizontal gradient is brighter by 15 to 25%
  towards the sun side. No banding: dither, or blend in fine noise, before the 8-bit encode.
- **Sun to ambient** on an upward face at the crest: 3 to 4 to 1. In crevices ambient falls to under 5% of open. Contact shadows between
  colonies matter more than bounce light.
- **Exposure**: lit coral tissue on the crest near Y 0.12 to 0.20, sand 0.40 to 0.55, only speculars and caustic peaks on sand over 0.75. Under
  0.1% of pixels clipped. Bloom barely visible. No vignette, lens dirt, chromatic aberration or depth of field.
- **Specular under water is weak** (about 0.4% at normal incidence for wet mineral, as the layout already has). Coral is matt. Only fish are shiny.

## 6. Motion

**One surge field**, the same function for everything, evaluated from position and time:
`u(x, t) = A(t) cos(k.x - w t)` along one horizontal direction, period 7 s wandering 6 to 8.5, wavelength 46 m, water displacement 0.27 m
either way at A = 1. A(t) wanders 0.35 to 1.0 over 60 to 120 s (sets and lulls). Add 25% of a second wave at 4.3 s, 20 degrees off.

Because the wave is 46 m long, neighbours move almost together (8 degrees of phase per metre). **Do not give each colony a random phase.**
Give each species a lag, and +/-10 degrees per colony.

| What | Response at A = 1 | Lag |
|---|---|---|
| Sea fan | bends 6 to 10 degrees at the tip, base fixed; bends as a sheet | 20 degrees |
| Leather coral lobes, soft corals | 10 to 18 degrees at the tip | 45 |
| Goniopora polyps, anemone | 20 to 35 degrees, with a travelling ripple | 60 |
| Feather star arms | 10 to 15 degrees | 40 |
| Turf fuzz | 3 to 5 mm | 0 |
| Hovering fish | carried 0.10 to 0.18 m either way, holding their heading | 0 |
| Specks | carried the full 0.27 m, plus drift 2 to 4 cm/s | 0 |
| Hard corals | nothing | |

- **Caustics**: broad soft cells, 0.5 to 1.2 m on the sand and 0.3 to 0.6 m on the crest. Contrast (standard deviation / mean over time or area):
  0.20 at 3.5 m deep, 0.10 to 0.12 at 5.6 m. For the owner's "scintillating" it may go 1.3 times above physics, not 3. Flicker at one point peaks at
  0.7 to 1.0 Hz. The pattern must change shape, not slide: either compute it from a few travelling waves, or run the two texture layers
  in different directions at 0.25 to 0.4 m/s each with a slow warp. Present on fish backs and on specks as well as on the reef.
- **Shafts**: from the same field at 3 to 5 times the scale. Brightness +4 to 8% of the water behind; width 0.15 to 0.6 m; each lives 2 to 5 s;
  strongest in the upper half, gone by the reef line. If a visitor notices the shafts before the fish they are too strong.
- **Specks**: 3,000 within 4 m of the glass; 0.3 to 1.2 mm, median 0.5; so 1 to 3 pixels, never over 4. About 40 catch light at once. No bokeh discs, no
  bubbles. Fewer than you think.
- **Hard limit on wobble**: no screen-space distortion. A real window does not shimmer.

## 7. Fish

| Group | Count on screen | Size | Where | Behaviour |
|---|---|---|---|---|
| Sea goldies (anthias) | 180 to 240, 1 male in 10 | 5 to 8 cm, male 10 | within 1 m of the hero crest | hold facing the current, dart 10 to 20 cm for food, dive in together when a big fish passes |
| Blue-green chromis | 140 to 200 | 4 to 7 cm | over staghorn thicket | the same; hide between branches |
| Other damselfish, dascyllus | 30 | 5 to 8 cm | own coral head each | short defended patrols |
| Fusiliers | 60 to 120 when passing | 20 to 28 cm | d 6 to 14, upper right | loose stream, 0.6 to 1.0 m/s, crosses in 15 to 30 s |
| Surgeonfish | 6 to 10 | 15 to 25 cm | over framework | glide on pectorals, peck, move on |
| Butterflyfish, bannerfish | 3 pairs | 12 to 18 cm | hero wall, d 2 to 4 | pairs stay within 1 m |
| Wrasses, parrotfish | 6 to 10 | 10 to 35 cm | over reef and sand | pectoral rowing, body stiff, always going somewhere |
| Angelfish, sweetlips, grouper | 3 | 25 to 45 cm | under the table, cave | mostly still |
| Cleaner wrasse, gobies, anemonefish | 6 | 5 to 9 cm | fixed stations | for people who look closely |
| Rare visitor (turtle, reef shark, ray, Napoleon) | 0 or 1 | 0.8 to 1.6 m | d 5 to 12, along the groove | slow, one pass |

- 500 to 650 in view at rest. Keep an area without fish.
- **Orientation**: planktivores all roughly face the current but spread +/-35 degrees, and re-aim one at a time.
- **Rest rate**: at any instant most fish barely move. Drift, brake with pectorals, tilt, then one or two tail beats.
- **Flank flash**: silvery fish change brightness 5 times or more as they roll 10 to 20 degrees through the light. This is the best honest source of
  sparkle. Fusilier streams should flicker along their length as they turn.
- **Turning bends the body**; the head leads and the body follows the path. Eyes are sharp and dark with a small highlight.
- Fins and tails pass light. Colour is counter-shaded: dark back, pale belly.

## 8. The hour

Everything is a slow random process, not a timeline. Seed from the clock.

| Thing | Range | Time scale |
|---|---|---|
| Surge height A | 0.35 to 1.0 | 60 to 120 s |
| Cloud over sun | direct light falls 15 to 45%, caustics and shafts fade with it, ambient hardly changes | arrives over 10 to 25 s, lasts 40 s to 4 min, every 5 to 12 min |
| Visibility | 21 to 28 m, veil brightness follows | 20 to 40 min |
| Current direction and strength | turns the planktivores and speck drift | 15 to 25 min |
| Sun | azimuth 15 degrees an hour, elevation follows; clamp to 35 to 60 degrees up, wander back | the hour |
| Anthias and chromis height above coral | 0.2 to 1.2 m | 3 to 8 min |
| Fusiliers pass | either direction, differing size and depth | gaps 4 to 10 min, random |
| Surgeonfish group grazes through | 15 to 30 fish | gaps 12 to 25 min |
| Anthias dive for cover | 1 to 2 s, back over 15 to 30 s | caused by a passing predator, else at most every 10 min |
| Rare visitor | one kind, one pass, 20 to 50 s | gaps 25 to 70 min |
| Quiet | nothing but surge, light and small fish | at least 40% of the hour, spells of 2 to 5 min |

- Never two headline events within 60 s. Nothing enters at the frame edge nearest the viewer's centre of attention by surprise.
- **Day following**: later, tie sun height and colour to the clock, with dusk and moonlight. Not in the first scene.
- Repeat test: 20 s clips taken 10 and 20 minutes apart must differ in light, fish places and activity.

## 9. Scored checklist for the reviewer

Compare with real footage side by side at the same size, then from 3 m away. Score each 0 (wrong), 1 (noticeable), 2 (passes at a
glance), 3 (passes when looked for). Pass: total 28 of 39 or more, and no item in bold below 2.

| # | Item | How to see it | Pass (2) |
|---|---|---|---|
| 1 | **Coral colour** | Frame: lit coral within 4 m, linear Y | mean 0.08 to 0.20, brown and olive dominate, pale only at tips and rims |
| 2 | **White balance over distance** | Frame: warm pixels (R > 1.02 G and R > 1.15 B in sRGB); sand near and far | 10 to 30% of the frame is warm, nearly all nearer than 6 m; sand neutral at 2 m, blue by 10 m |
| 3 | **Blacks and relief** | Frame: 1st percentile Y; reef area standard deviation / mean | 1st percentile 0.001 to 0.02; ratio 0.8 to 1.5 |
| 4 | **Cover and joins** | Frame, zoomed | no bare rock, no floating or clean-based coral, rubble and turf at every join |
| 5 | Sizes and variety | Frame: list colonies | few large, many small; no two identical neighbours; big ones partly dead |
| 6 | **Depth layers** | Frame | four or more separate depths; back spur contrast 5 to 12%; ghost shape just visible |
| 7 | Open water | Frame: column through the blue | top 2 to 3 times brighter than the reef line; smooth, no bands; no cyan or green cast |
| 8 | Caustics | 10 s clip: a patch of sand and a patch of crest | contrast 0.10 to 0.28; peak 0.6 to 1.2 Hz; changes shape, no visible sliding or tile |
| 9 | **Surge** | 10 s clip | fans, soft corals, hovering fish and specks move together on a 6 to 8.5 s beat; hard coral still |
| 10 | **Fish movement** | 10 s clip: follow five fish | glide and beat, bodies bend in turns, no sliding, no unison turns, no intersections |
| 11 | Fish placing | Frame | small fish within 1 m of coral, large ones further out; clear area without fish |
| 12 | Fish skin | Clip: a silver or orange fish crossing | brightness changes with roll, caustics cross its back, fins pass light, eye is alive |
| 13 | Restraint | Frame and clip from 3 m | under 5% of pixels strongly coloured apart from the blue; first thing noticed is the reef or a fish, not an effect |

Items 1, 2, 3, 7 and 8 can be computed automatically by a small script on a still and a clip, as was done for section 1. Run that script on two or
three real clips first: if real footage does not pass, the limits are wrong. The photograph set here is too small to be the last word.

## 10. What gives CG reefs away, and the cure

Seen in our own render, in the sources above, or GUESS from general practice.

| Giveaway | Cure |
|---|---|
| Pastel or white coral | Measured albedos; pale only at growing edges |
| Specimens spaced out on clean sand | Continuous framework, 50% cover, rubble band |
| One flat cyan-green over everything | White balance at 2 m; fog starts at the pane |
| Grey shadows, no holes | Real gaps in the framework, strong occlusion, low ambient in crevices |
| Every caustic the same everywhere, sharp and strong | Contrast and softness by depth; none in shade or on undersides |
| Caustic texture sliding | Shape change; two directions; right flicker rate |
| Soft corals waving at random like grass | One surge field with small lags |
| Hard corals moving | Mask by species |
| Fish as sliding rigid models, or all wagging constantly | Glide and beat states, bending turns, pectorals |
| Schools turning as one | Individual turn delays |
| Fish spread evenly through the water | Tie each species to its place |
| Matt fish or mirror-chrome fish | Angle-dependent flank over a dark back, soft highlight |
| Same three coral meshes, same scale and up direction | 4 to 6 shapes a kind, log-normal sizes, growth towards light, tilt on slopes |
| Smooth coral surface close up | Polyp and corallite detail normal at 1 to 5 mm within 4 m |
| Snow globe specks, bokeh, bubbles, lens dirt | 1 to 3 pixel specks carried by the surge |
| Searchlight god rays | 4 to 8% contrast, upper half only |
| Hard horizon where sand meets water | Reef or haze across it: the sand must never be seen beyond 14 m |
| Constant spectacle | 40% quiet, one event at a time |

## 11. Build order by value for effort

1. Albedos, white balance, fog from the pane, water gradient. Hours of work, largest change.
2. Framework and packing to 50% cover, rubble band, narrow window view, dark crevices.
3. Surge field shared by corals, fish and specks.
4. Caustic contrast and rate; faint shafts.
5. Anthias and chromis (small, many, close to coral), then fusiliers with flank flash.
6. The slow programme; then the surgeonfish and one rare visitor.
7. The second pane's own subject.

Performance side effects: no surface or reflections; narrow view, so fewer instances in frame; fewer than 40 objects need transparency-like fins
at close range; back spur and ghost can be low detail, with most of their contrast gone.
