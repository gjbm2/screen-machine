# Freshwater tank (`freshwater`): one shell, several dressings

1. **Build the dark Amazon dressing first**, after a one-day bare-rock test of the tank shell. Green planted tank second. Short-finned goldfish third. Veiltail only if its fin spike passes.
2. Amazon first because its parts exist: scanned driftwood and leaf litter are free without a login (one arching root, plus gnarled driftwood; §5), a good ten-skin discus pack costs £7.80, and tetras come from our own fish generator. It has almost no fine foliage, which is where the planted tank can fail.
3. The planted tank is brighter and more scintillating, but its verdict hangs on plants. No free set of aquarium plants is good enough as it comes; the best paid ones look plasticky and need our material.
4. A tank must be drawn at **life size (scale 1.0, not 1.6)**, and the viewer's eye moved back x1.33 to stand in for refraction. Both are per-view numbers the code lacks today.
5. Plant rule: real geometry, not cut-out cards, and nothing narrower than about 3 internal pixels (4 mm at 50 % of 1440p). That rules out the classic fine carpets (HC Cuba) and says to use Marsilea, crypts, Java fern and Vallisneria.
6. Unreal 5.9 has useful parts for foliage (Nanite foliage, thin-geometry detection in TSR), but they are experimental or off in our settings, and nobody here has run them.
7. Goldfish answer: **yes in principle, not yet proven by eye.** Simulate a strip of about 14 links per long fin and send its shape. A CPU model shows that a simple delay chain is wrong by 40 to 55 mm on a 100 mm fin, while 4 shape numbers follow the simulated strip to 1.5 to 4 mm rms at plausible stiffness. Short fins need 2 numbers.
8. The same strand message and texture proposed for jellyfish arms (`jellies.md`) can carry goldfish fins. Build it once.
9. The biggest risk of the Amazon dressing is ours, not nature's: smooth dark amber through 8-bit video and local dimming. Keep it mid-dark, textured and lit from above, never black.
10. Verdict (lowered by the independent check): Amazon **good until step 1 passes**, superb is its ceiling; planted **good** with broad leaves only, **doubtful** with moss and stems; short-finned goldfish **good**; veiltail **doubtful**. Two screens means two different tanks.

Marks: **V** = VERIFIED (source, code, listing or image opened, or computed here), **R** = REPORTED (second hand), **G** = GUESS or my design choice. Engine paths are under `/mnt/c/Program Files/Epic Games/UE_5.9/Engine/`. Pictures were judged from listing thumbnails and stills, never from the model itself. Fab prices are Personal / Professional tier, in GBP as the listing API returned them, unless marked otherwise.

---

## Which first

| | (b) Dark Amazon | (a) Green planted | Goldfish |
|---|---|---|---|
| Hero | 5 to 12 discus, about 230 px long each at 1440p | The plants, then 60 to 100 tetras at 46 to 77 px | 4 to 6 fish, 185 px body plus tail |
| Hero asset | Bought for £7.80, or free with a token (V) | No good free set; paid sets need rework (V) | Seven strong CC-BY models, token needed (V); paid Fab ones without a token |
| Fine detail that can shimmer | Little: root hairs, leaf edges | Everywhere | Fin rays |
| New motion | Rowing with the pectorals, turning on the spot | Shoaling by kick and glide | Fin lag and drape |
| Weak spot | Dark gradient on this video link and TV | Plastic plants, crawl | Fins like cloth or like a board |
| Across a lit room | Amber and turquoise, moderate brightness | Strongest | Strong orange |

---

## 1 The picture

**Amazon.** A pale arching root crosses the frame over a floor of rust-brown leaves. Amber water darkens to brown at the back. Turquoise and red discus hang between the roots, side-on, and drift through each other's space. Behind them 40 cardinal tetras each show one line of electric blue. A caustic ripple crawls on the root.

- Cardinals in the wild over litter, amber light, caustics on the wood (V, looked at): JBL field report, https://www.jbl.de/en/blog/detail/791/ . Best single reference: at a distance each tetra is **only its blue line**; the red vanishes in the amber.
- Biotope tank, Igarape Tucano: arched roots, litter, light falling off to one side (V, looked at): https://biotopeaquariumproject.com/bam/igarape-tucano-rio-negro-brazil-lsequeira/ . The composition to copy.

**Planted.** A nature aquarium in Amano's manner: a wood or stone mass off-centre at about one third, low carpet falling to the glass, taller plants behind, open water on one side for the shoal, pale blue-white back.

- Sumida Aquarium, Tokyo, 4 m and 7 m tanks: https://www.adana.co.jp/en/aquajournal/sumida_aquarium_report_08/ (page V; its Glossostigma carpet V). Hundreds of cardinals over an iwagumi layout (R, Practical Fishkeeping).
- The most convincing rendered plant picture I found is the underwater still of the Fab "Aquascape" pack: moss-covered branches and red Barclaya (V, looked at; §5).

**Goldfish.** Three or four fat short-bodied fish in clear water over rounded cobbles, two broad-leaved plants, no ornaments.

## 2 Setting and composition

**Size and scale.** Life size. The pane is 1.66 x 0.93 m, so the tank is a big one: 2.1 m wide, 1.0 m high, 0.7 m deep front to back. Common large display tanks are 1.2 to 1.8 m long (ADA sizes, V), so this is a grand home or lobby tank. At 1.6 a cardinal would be 6 cm and a discus 25 cm, which reads as wrong to anyone who has kept fish (G).

**No side walls in frame.** With the refraction-corrected eye 3.66 m back, the view is 0.99 m either side of centre at the back wall (V, arithmetic). A tank 2.1 m wide hides its ends. Real end panes would act as mirrors; leaving them out avoids drawing that.

**Refraction.** Looking through a flat pane, water looks 1/1.33 as deep. For our angles this equals moving the eye back x1.33 behind the same pane: at the pane's edge, 17 degrees off axis, the slopes agree to 2 % (V, arithmetic). `aquarium/service/views.py` has no such term today (V). Without it the tank looks a third too deep, and fish swell too much as they come forward.

**Height.** The screens hang about 2 m up, so the real eye is some 0.4 to 0.8 m below centre. Two consequences (V, arithmetic for eye 0.3 m below centre, i.e. `strength` 0.5):
- The ground is nearly edge-on at the front. It must rise steeply, from the pane's lower edge to about +0.25 m at the back, as aquascapers do anyway. A flat floor would be a thin line.
- With the water line at +0.50 m (35 mm above the picture), the underside of the surface fills the **top 10 % of the picture** (top 5 % with a centred eye). At those angles it is a total mirror: it shows the tank upside down, rippling. This is the best sign of a real tank, and it must reflect the real contents.

**Layers, front to back (G).**

| Depth | Amazon | Planted |
|---|---|---|
| 0 to 0.12 m | Open sand, a few large leaves, one thin root tip | Carpet of larger leaves, 2 or 3 pebbles |
| 0.12 to 0.4 m | Hero roots; discus work here and just behind | Wood or stone with moss and Java fern; crypts |
| 0.4 to 0.6 m | More roots; tetras between them | Stem bunches, 0.3 to 0.6 m tall |
| 0.6 to 0.7 m | Brown fall-off, root silhouettes | Vallisneria to the surface, then a plain lit back pane |

**Light.** Amazon: one narrow warm lamp above and in front of the hero root, one weak fill; soft shadows and caustics from slight ripple. Planted: a broad even panel, neutral white, bright. Both need a lamp that is not the reef's sun.

**Water colour.**
- Planted: nearly clear. 0.7 m of clean water absorbs almost nothing visible; only a hint of green.
- Amazon: true Rio Negro water is too dark. Its measured absorption by dissolved matter is 1.9 to 20 per metre at 440 nm, about 10 in falling water (V for the paper, https://mdpi.com/2072-4292/16/4/613). With an assumed slope of 0.015 per nm, light surviving 0.7 m (V arithmetic, G slope):

| Absorption at 440 nm | 450 nm | 490 nm | 550 nm | 600 nm | 650 nm |
|---|---|---|---|---|---|
| 10 /m (Rio Negro) | 0.00 | 0.04 | 0.26 | 0.53 | 0.74 |
| 4 /m | 0.09 | 0.27 | 0.58 | 0.78 | 0.89 |
| **2.5 /m (use this)** | 0.22 | 0.44 | 0.71 | 0.85 | 0.93 |

At 10 the blues of discus and cardinals die. At 2.5 it is tea, as in the reference tanks, and blue survives at the front.

**The table counts only the 0.7 m from the back wall to the glass.** Light also comes down from the lamp. At 2.5 /m, lamp to object to glass (checked):

| Total path | 450 nm | 490 nm | 550 nm | 600 nm | 650 nm |
|---|---|---|---|---|---|
| 1.05 m (mid-tank fish) | 0.10 | 0.29 | 0.60 | 0.79 | 0.89 |
| 1.7 m (floor at the back) | 0.03 | 0.13 | 0.44 | 0.68 | 0.83 |

So a turquoise discus in mid-tank keeps under a third of its blue-green. Tune on the full path; 1.5 /m may be the better start (G).

**Brightness (G, to be set on the TV).** Planted: mean 8-bit luma 90 to 120. Amazon: mean 45 to 70, no large area under 16, roots peaking near 190.

## 3 Cast

| Species | Count | Size | Speed and beat | Spacing, place, habits |
|---|---|---|---|---|
| Discus, *Symphysodon aequifasciatus* | 5 to 12 (start with 7) | To 13.7 cm SL (V, FishBase); draw 13 to 16 cm total | No measured kinematics found. Proxy: angelfish rowing with pectorals at 4 cm/s, 0.5 BL/s (R, Blake 1979). Pectoral 1 to 1.5 Hz at rest (G; bluegill 1.2 to 2.1 Hz at 0.3 to 1.0 BL/s, R, Gibb 1994) | "Among roots"; schools except when breeding; keep 5 or more (V, FishBase). 1 to 2 body lengths apart, mid-water, face the same way loosely |
| Cardinal tetra, *Paracheirodon axelrodi* | 30 to 50 (Amazon), 60 to 100 (planted) | 3.0 cm SL (V) | See rummy-nose | Shoals in the middle layers (V) |
| Neon tetra, *P. innesi* | Alternative to cardinals; never mix | 2.5 cm SL (V) | As above | Red runs only along the rear half; on a cardinal it runs full length (G, general knowledge) |
| Rummy-nose tetra, *Hemigrammus rhodostomus* | 25 to 40, planted | 5.0 cm TL (V) | One kick about every 0.5 s, active speed about 0.14 m/s, glide decays over 0.80 s (V, Calovi 2018) | The tightest shoaler. Best for planted; the only one with a full published model |
| Corydoras | 6, sand patch | 4 to 6 cm (G) | Short scoots | Nose in the sand; dash up to gulp air, 1 to 45 an hour (R) |
| Nerite snail | 2 or 3 | 2 cm | 1 to 2 mm/s (G) | On glass, wood, stone |
| Goldfish, short-finned (common, fantail, ranchu, ryukin) | 4 to 6 | 10 to 14 cm body | Fancy tails beat faster, with a shorter stride, than common ones at the same speed (R, Li 2007, Blake 2009). No Hz found | Potter along the bottom, mouth gravel, spit it out |
| Goldfish, veiltail or broadtail moor | 2 or 3, alone | 9 to 11 cm body, tail as long again | Slow, about 0.3 to 0.6 BL/s (G) | Never with fast breeds |

Discus and angelfish should not share the tank: two tall slow cichlids make the picture muddled (G).

## 4 Logic

**Serves already** (V, `aquarium/service/world/animals.py`, `brain.py`): the PECTORAL gait and the `potter` and `hover` controllers for discus and goldfish; TAIL with its beat-then-coast rule for cruising goldfish; obstacle avoidance from the terrain field; surge field for plants, turned far down.

**Must change:** glass clearance is 0.3 m, almost half of this tank; make it a per-view 0.05 m. The top limit is tied to the reef surface. Sun, surface and water colour are the reef's.

**New 1: tetra shoal by kick and glide** (Calovi et al. 2018, arXiv 1703.03801, text read, V). Each fish repeats: pick a heading, kick, glide.

```
glide distance   l = v*tau0*(1 - exp(-tau/tau0))      tau0 = 0.80 s, tau ~ 0.5 s, v ~ 0.14 m/s
new heading      phi += R + W + sum_j (Att_j + Ali_j)
random           R = gR*(1 - a*f_w)*gauss             gR = 0.35 rad, a ~ 2/3
wall             W = gW*sin(th_w)*(1+e(th_w))*f_w(r_w)
attraction       ~ (d - d0)/(1 + (d/lAtt)^2)          d0 = 30 mm, lAtt ~ 200 mm
alignment        ~ (d + d0')*exp(-(d/lAli)^2)         lAli ~ 200 mm
```

Each term is also multiplied by published functions of bearing and relative heading; `gW` was not extracted, so tune it. The model is 2-D and fitted to pairs in a shallow ring tank. For 3-D add a weak pull to a preferred depth, limit pitch to 15 degrees, and use only the 2 or 3 most influential neighbours (G). For cardinals weaken alignment by half: they drift as a loose cloud, not a school (G). Kick and glide is what makes small fish look alive; smooth flocking looks like a screensaver.

**New 2: discus society** (G). A linear pecking order over 7 fish. Every few minutes a senior turns broadside, spreads its fins and advances 1 to 2 body lengths; the junior tips away and yields. No chases. Turning is on the spot: one pectoral rows, the other brakes; 90 degrees in 1 to 2 s; the body yaws rigidly with little bend. State per fish: rank, calm (0 to 1), preferred root.

**New 3: discus colour.** Vertical bars darken with unease and fade with calm (well known to keepers; G here, no source opened). One slow number per fish. The spare 16 bits of the state record can carry it (`docs/AQUARIUM.md`, V).

**New 4: tetra colour by light.** The stripe is a stack of reflecting plates: blue-green by day, deep violet at night while the red fades (R, Lythgoe and Shand 1983, https://link.springer.com/chapter/10.1007/978-94-009-7296-4_10). Plates tilted about 12 degrees look blue, 16 degrees yellow (R, Yoshioka 2011 via Practical Fishkeeping). So shift hue with viewing angle and with lamp level: a free, true dusk effect.

**New 5: pearling, planted only.** Fine bubbles leave leaf edges and rise in thin strings, only while the lamp is on, strongest by afternoon, dying away after lights-out (R, Kratochvil and Pollirer 2017, doi 10.1038/srep44526). Diameter 0.5 to 1.5 mm (G). A 1 mm bubble is 1.5 px at 1440p, so draw it as a small bright sprite with a floor on size, few of them.

**New 6: fins** (Goldfish section).

**Rare events.** Corydoras dash to the surface. A discus blows a jet into the sand and picks through the puff. A dead leaf falls in, rocks down and settles for good (Amazon). A snail lets go of the glass. Feeding: a pinch of flakes, once or twice a day, the whole tank reorganises for two minutes.

**An hour:** shoal splits and rejoins; discus swap roots; one leaf falls. **A day:** lamp ramps up over 30 min, noon, long evening, moonlight; tetras lose their red at night and rest low; pearling builds after noon. **Weeks:** stems grow a few millimetres a day and are trimmed; litter builds up; a new root is moved in. Growth is a per-stem length number, cheap if stems are assembled from nodes.

## 5 Assets, gaps, routes

Pixel sizes: life size at the glass is 1.54 px/mm at 1440p output, 2.31 at 4K, 0.77 at a 50 % internal resolution of 1440p (V). One arc-minute at 2.75 m is 0.8 mm, so 1440p is about the eye's limit from the sofa and visibly soft at 1 m.

### Fish

| Asset | Source, licence, price | Faces, textures, rig | Verdict from its picture | Pixels |
|---|---|---|---|---|
| **Discus 10 Fish** (M. Nesterov) | Fab e8e4e6dd-372f-439e-bb57-b86e9398f249, £7.80 / £15.62 | FBX, Blend, UE; 4K; rigged; 21 clips; 10 skins; not AI. No reviews (V) | Good, painted from photos. **Buy.** Most skins are bred show strains (albino, white, yellow, solid red) and look wrong among roots: use Heckel cross, brilliant turquoise and perhaps leopard | 230 (350 at 4K) |
| Discus symphysodon | Sketchfab f623d69769b249a2b55025c000c97499, CC-BY, **token** | 8,033, 4096, static | Turquoise maze, very good. Best free one | 230 |
| Discus 3 | Sketchfab e284e187712e4e00b001ce773398ad51, CC-BY, **token** | 3,498, 1024, animated | Red checkerboard, good; soft up close | 230 |
| Discus Schooling | Fab 6309c20e-bde8-4d36-904c-de0e70b01162, £15.62 (V, listing; the search's 19.99 is dollars) | 9 discus, FBX | Fallback only | 230 |
| Paracheirodon innesi | Sketchfab 2fabf5db754746b7b81ebfa0bbe99161, CC-BY, **token** | 1,498, 1024, animated | Best neon: clear fins, glowing stripe | 46 |
| Neon Tetra Fish | Fab 026d0494-7b95-4f97-9edf-336eaea70bbc, £23.43 / £31.25 | 11,838 tris, 4K, 11 clips | Decent; poor value at 46 px | 46 |
| Cardinal, rummy-nose | **No good asset** (one 381-face toy) | | **Route: our generator** (`aquarium/scene/assets_fish_shape.py`), outline and colours measured from side photos. Very likely to reach the bar at 46 to 77 px | 46 to 77 |
| Corydoras | Not searched to a verdict | | Generator; likely enough at 60 to 90 px | 60 to 90 |

The stripe must be a masked reflecting layer in the skin shader, not paint. It is the whole fish at 3 m.

### Amazon setting: all free, no token, no account

Quixel Megascans on Fab, by the undocumented no-login route in `Aquarium assets/sources.md`. All V as listings.

| Asset | uid | Verdict |
|---|---|---|
| Forest American Tree Root Mixed Medium 03 | 4fecf201-9af1-4710-ac93-23783f923563 | One arching root, excellent; the hero. 1.17 x 0.49 x 0.40 m. It stands on a slab of soil and moss that must be buried or cut off |
| Same family: Medium 01, 02, 04, 05, Large, Small 01 to 03 | a47b9f0f-2095-4df9-a0fc-7b3cbf7e619a, 3214d5cd-0999-4ea5-9630-6e6f94413f8e and others | **Not usable as roots.** Slabs of forest floor with a thin root lying on them (corrected; pictures looked at) |
| **Coast Rauk Scatter Root Dead L, M** | c257d70d-2b32-4f29-b681-1e96f17b5df6, d77fc156-6c0a-4277-b941-5e3de2daccb1 | Pale gnarled root balls with curving arms: the best match to aquarium wood (added by the check) |
| Tree Branch; Dead Branches | 7309c3c0-65fe-4265-9a71-2c647aae0dff, 435c3ee4-35ad-4a83-b7a2-4113fe696bff | An upturned limb 1.05 m long; five thin forked twigs 0.4 m tall. Good for layers (added) |
| Dead Tree Root | 1907e06d-41b8-4722-be9a-e7392d3dd005 | Black, white and rust, looks charred. Needs recolouring; silhouette only |
| Coast African Debris Driftwood S 01 to S 09 | S 01 4c0e226c-f5a9-436b-817a-a0b9706d4c8b, S 08 432749f2-f1ee-4aae-bbcf-99bfa6362c11, S 09 143018b7-aec9-4f12-a591-147d67e834af | Pale single branches. S 08 and S 09 curve, good. S 01 is a sawn-looking log and S 06 (3db10970) a straight stick |
| Tree Debris Pack | 807c5914-bf82-4199-a5f6-ac6618395b39 | Sticks; some look charred |
| Dry Leaf Scatter (flat texture set) | 1b835338-1f8b-4072-be73-0790605a73c9 | About 45 separate brown leaves: **cut these out as the litter** |
| Dry Leaf Pile | d89aadd4-c3a0-4e87-befe-22b55d86b5f4 | Ground layer beneath loose leaves |
| Dead Leaves (3 models) | 1b8a6ba2-0883-468c-8bdf-b46b93babe59 and two more | Small yellow-green leaflets: wrong look, skip |

Litter recipe: take 20 leaves from the scatter set, mesh each along its outline (about 60 triangles), curl by random amounts, scale to 60 to 150 mm, drop 300 to 600 with a small offline settling pass, darken and gloss them as wet. At 90 to 230 px each they hold still. Likely to reach the bar.

With a token, add "Real Aquarium Wood 3D scan" (Sketchfab c53807eff7c4427faacfde6c1b581532, CC-BY, 40,000 faces, 4096): real aquarium driftwood, excellent.

### Plants: the weak part

**What to buy, and what it is worth**

| Pack | Price | Contents | Verdict |
|---|---|---|---|
| Aquarium Plants Collection (Andrew White), Fab 3bdf1ee1-0c9d-45b3-9420-925383ee2ff3 | £69.54 / £78.13 | UE format only. Anubias, Barclaya, Bucephalandra, Crinum, 2 crypts, 2 Ludwigia, Pogostemon, Rotala, Vallisneria; growth and sway; Nanite; not AI; no reviews (V) | Right species, good shapes, colours saturated and plasticky. Usable **as shapes with our material** |
| **Aquascape, Modular Underwater Scene**, Fab cccd12ad-f943-46bd-b22b-071c5e0e2f7e | £31.25 / £39.06 | UE only. Barclaya, Bucephalandra, Crinum, Ludwigia, mossy driftwood with procedural moss (V) | Best-looking moss and wood found. **Buy this one first** |
| Aquarium Plants Collection 3, TurboSquid 2168168 | about $79 to 89 (R) | OBJ, Max. Vallisneria, Cabomba about 1.1 M polygons, Sagittaria, 2 Elodea (R) | Pictures not seen |
| TurboSquid 2046419 | about $85 (R) | Aponogeton, Pistia, Cryptocoryne, Bucephalandra (R) | Pictures not seen |
| Landscaping Aquatic Plants, Fab 30d9541c-1317-44e7-b955-0d3279b7bc5a | £31.25 / £62.50 | Pond and marsh plants | Wrong plants |

UE-only packs probably need an Epic sign-in to fetch (G). Avoid the AI-made packs from "Ultima Store".

**With a token:** CC0 scans by ffishAsia and floraZia (V listings and pictures). None is Vallisneria, Cryptocoryne, Anubias or Rotala; I searched that account by Latin and Japanese names.

**How each plant would be made**

*Carpet.* Not HC Cuba (1 to 2 mm leaves: about 1 internal pixel, will boil). Use **Marsilea** or a generous Glossostigma.
- Leaf: curved, 8 to 12 triangles, thickness by two-sided shading, 6 to 12 mm wide (5 to 9 internal pixels).
- Clump: a 60 mm tile with 50 to 80 leaves on short stalks from a creeping runner. Eight variants, random turn and size. Scan to copy: Water Clover, 570349406dae41e3b048ffd1e4e81daf (143,436 faces, CC0).
- Lay about 320 clumps at 50 mm spacing over 0.8 m2: some 20,000 leaves, 0.25 M triangles (V arithmetic). Beneath, a dark green mottled ground so gaps never show soil.
- Edges matter: leaves climb the stones and thin out at the glass. An even carpet looks like a lawn mat.
- Chance of reaching the bar: likely (G).

*Stems.* Generated from nodes.
- Per stem: length, node spacing 6 to 15 mm (tighter at the tip), leaf pairs turned 90 degrees at each node (Rotala, Ludwigia) or whorls of 4 or 5 (Egeria), leaf angle opening with age, leaves smallest at the tip, colour green to red with height.
- Leaves 15 to 40 mm long and at least 4 mm wide; three or four leaf shapes with real vein normals, cut from a scan or photo.
- 12 to 25 stems a bunch, all bending slightly to the light, tips at uneven height.
- Real scans to copy: Egeria densa, 27a8b0cd2d1d4619a5929975389568c2 (734,410 faces, 8192, CC0; a true aquarium plant, good); Watercress, fc89e44d959049eb8330ac9ac3283ddb.
- Chance: Ludwigia and Egeria likely; fine-leaved Rotala and Cabomba doubtful (G).

*Moss.* The model is the frond, never the leaf (1 mm leaves are below a pixel).
- Four to six fronds, 20 to 40 mm, flat, triangular, side branchlets 2 to 2.5 mm thick (slightly fat on purpose), bumpy normal map, drooping.
- 15,000 to 25,000 fronds on upward faces of the wood, density by noise, tips lighter, darkened towards the wood. Wood gets a moss colour beneath them.
- Shapes to copy: Beautiful Branch Moss 92c18dc4709547e7a36804564b5f309e and Fern Moss c5fab9bb71a94c26846b67aa834086be (CC0). Without a token: Megascans moss clusters d97d55d3-4dbb-4afd-be86-b42519f8ddb0.
- Chance: good at 2.75 m, doubtful at 1 m (G).

*Fern (Java fern).* Easiest and best plant for the front.
- Generated blade: 100 to 250 mm by 15 to 40 mm, arched midrib, wavy edge, raised net of veins, brown spots under older blades, a few holes and dark tips. Ten to 20 blades from a creeping root on wood.
- Scans to bend and retexture: Ribbon Fern f1c7fd5dd1be4708a1fca41c03303f14 (three blades, closest match), Spear-leaf fern 7cea4e504efc4ea7b4bb551c1a4d4ffc (trident form), both CC0.
- Chance: very likely (G).

*Also easy:* Vallisneria ribbons (5 to 10 mm wide, up to 0.7 m, folding over at the surface) and crypts (30 to 50 mm wavy leaves). Megascans has shapes to start from: Ribbon Grass 6b7af6c8-e24b-4beb-a943-4ddb35d2db87, and real floating Pistia with roots, Water Cabbage ce533acc-79b6-4f6c-9484-795b6812530c.

**One leaf material decides all of it:** light coming through the leaf from above (saturated yellow-green), low shine (under water a leaf has little gloss), veins, algae and brown edges on old leaves, and colour that varies per leaf and per plant. The bought packs fail here, not in shape.

**Token summary**

| | Without a Sketchfab token | With one |
|---|---|---|
| Amazon | Complete, with the £7.80 pack | Free discus as well; real aquarium wood |
| Planted | Generated plants, Megascans leaves, or the two Fab packs | CC0 Egeria, Marsilea, ferns, mosses as source shapes |
| Goldfish | Paid Fab models (goldfish section); or our generator, unproven for fancy bodies | Seven strong breeds |

**AI image-to-3D and photogrammetry.** AI: poor at thin leaves and fins; skip (G). Photogrammetry of a real Java fern or a piece of wood in air works; of moss or fine stems it does not, since they collapse out of water (G).

## 6 Engine

| Need | In 5.9? | What we write | Cost |
|---|---|---|---|
| Life size, x1.33 eye, per-view lamp, water and clearances | Not engine matters | Per-exhibit values in Python and shader look settings | None |
| Bounce light on small things | Lumen by default skips cards under 10 cm: `r.LumenScene.SurfaceCache.MeshCardsMinSize` = 10 (V, `Source/Runtime/Renderer/Private/Lumen/LumenMeshCards.cpp:16`); objects under 20 cm radius also drop out of the global distance field (`r.AOGlobalDistanceField.MinMeshSDFRadius`, `GlobalDistanceField.cpp:196`) | **Try the two settings first:** both are ordinary console variables and can be lowered (V). Only if that fails, send the tank to Unreal enlarged about x5, with absorption divided by 5; side effects on shadows, bounce and exposure are unknown | Unmeasured |
| Fine foliage | `r.Nanite.Foliage`, off by default, experimental, needs restart (V, `RendererSettings.h:1572`). Modes PreserveArea and Voxelize per mesh (V, `EngineTypes.h:3273`) | Set PreserveArea on leaves; try Voxelize on moss | Unmeasured |
| Many leaves from few meshes | Nanite assemblies, callable from Python: `NaniteAssemblyStaticMeshBuilder` in `Plugins/Experimental/NaniteAssemblyEditorUtils` (V) | Assemblies are off unless Nanite foliage is on (V, `StaticMesh.cpp:606`). Start with plain merged meshes, enough for these counts; assemblies only if foliage is switched on | Low (G) |
| Scripted plant growth | Procedural Vegetation Editor, experimental, has Python entry points (V) | Prefer our own 200-line generators; no editor needed | |
| Steady thin detail | `r.TSR.ThinGeometryDetection`, default 0, comes on with Nanite foliage (V, `TemporalSuperResolution.cpp:345`) | Turn on | Unmeasured |
| Steady flicker | `r.TSR.ShadingRejection.Flickering` is on only at High and above (V). Ours runs quality 1, so it is **off** | Set by hand | Small (G) |
| Mirror under the surface | Ours is painted. Planar reflection and scene capture both exist (V, `Classes/Components/`) | Mirrored low-resolution **scene capture**, used only by the surface shader, distorted by ripple. Not the planar reflection: that needs `r.AllowGlobalClipPlane`, off in our project, which adds about 15 % to every base-pass triangle (V, `RendererSettings.h:1014`). In the mirrored view the water colour must use the folded path, fish to surface to glass, not distance from the mirrored eye | 0.5 to 1.5 ms per screen (G). Fallback: Lumen reflections, which our settings turn off altogether (`r.Lumen.Reflections.Allow` 0, `aq_quality.py`, V) and which measured 8.97 ms over the whole frame at high quality (V, `underwater-look.md`) |
| Murk | Volumetric fog cost 4.05 ms on the laptop at the fine grid (8/128) (V, `Aquarium build/underwater-look.md`). Our laptop settings use a coarser one (12/96, V, `aq_quality.py`), put there at about 1.4 ms (G, scaled) | **Leave it off.** Colour and fall-off in materials, as `water_path` does | Saves perhaps 1.4 ms at our settings, not 4 (G) |
| Fish | Instanced meshes with shader swim (V, ours) | Pectoral rowing that looks right at 230 px; stripe layer | Low |

**What stays still under temporal upscaling.** From the source and simple arithmetic; not tested on our build:
- Holds: opaque geometry at least 3 internal pixels wide; leaves with soft low-contrast texture; slow sway. A tip swaying 6 mm at 0.2 Hz moves 0.2 output pixel a frame, well under the 1 output pixel a frame at which TSR starts dropping history (`r.TSR.Velocity.WeightClampingPixelSpeed` = 1, V).
- Boils: cut-out cards, leaves under 2 internal pixels, sharp highlights on normal maps, dense crossed stems against a bright back, and anything moved in the shader without a matching previous-frame position.
- So: bend whole plants about the base with `sway.hlsl`, always pass the previous phase, roughness above 0.45, and blur normal maps with distance.
- Cheap insurance: raise internal resolution. With no fog there may be room for 67 % (G).

**What the 32-byte record can't express:** fin shape, colour state, spread of the dorsal fin, independent left and right pectorals. The spare 16 bits can hold two 8-bit numbers (colour state, fin spread). Left and right rowing during a turn can be derived in the shader from the turn. Goldfish fins need the strand message.

---

## Goldfish: can a trailing fin lag and drape?

**Method.** Python simulates each long fin as an inextensible strip and Unreal only bends the mesh to it. Drag is far larger across the fin than along it; stiffness falls to the tip; the fin is very slightly heavier than water.

**CPU model** (V as a computation; stiffness and drag are G; plan view only; one run per case; temporary script `/tmp/claude-1000/s/149038344333/scratchpad/fin/fin.py`: 14 rigid links, 50 mm wide, drag coefficient 1.6 across and 0.03 along, stiffness falling to 1 % at the tip, reduced added mass, tail beating at 1.6 Hz). A fish swims, turns 90 degrees in 0.7 s, stops.

| Fin | Stiffness at root | What it did | Tip error against the strip, rms / worst |
|---|---|---|---|
| Veil, 100 mm | 5e-5 N m2 | Trailed in a clean curve, folded over the body as the fish stopped, straight only about 2.2 s after the turn | 2 numbers 8.7 / 100 mm; 3: 3.5 / 42; **4: 1.5 / 11** |
| Veil, 100 mm | 1e-5 | Curled into a loop, slow to open | 4: 3.9 / 32 |
| Veil, 100 mm | 2e-6 and less | Crumpled like thread | 4: 7.6 / 36 and worse |
| Short, 35 mm | 1e-5 | Small flick, settled in under 1 s | **2: 1.1 / 13**; 3: 0.5 / 7 |

What this says:
1. **A plain delay chain** (each station follows the one before, one time constant) missed the strip's tip by 40 to 56 mm rms on the veils and 11 mm on the short fin. It is the obvious shortcut and it is not the real motion: it has no overshoot and no opening-out.
2. **Four shape numbers per long fin are enough, two per short fin,** if a real strip is simulated behind them. The errors above were first measured on the run the shapes came from. The check reran it on the slower turn with the shapes fixed: 2.0 / 17 mm and 4.0 / 37 mm for the two stiffer veils, so it holds.
3. **Even the good stiffness folded the fin onto the tail root when the fish stopped,** also with a slower 1.6 s turn. The model has no body to hit and no fan of rays to resist folding. The real solver needs both, plus a limit on bend.

**What to build.**
- Two or three strips across the tail (upper edge, middle, lower edge; left and right lobes for a double tail), one for the dorsal, one each for anal and pelvic fins. 10 to 14 links, position-based solver at 240 Hz, joined across by soft links so the fan stays a fan.
- Send link positions in the strand message proposed in `jellies.md`: about 8 strips x 12 points x 8 bytes = 768 bytes a fish (V arithmetic). Simpler than fitting shape numbers, and shared.
- Shader: each fin vertex stores which strips it lies between and how far along; add a small travelling ripple at the edge; pass the previous tick's points.
- Drape at rest: slight sinking lets lobes sag over 2 to 4 s. The sag matters as much as the lag: a hovering veiltail hangs, it does not stream.

**Breeds.**
- **Common, comet, fantail, ranchu, ryukin with a short tail:** the tail is stiff enough for the present body wave plus one or two lag numbers. No strand system needed. Build these if goldfish is wanted early.
- **Tosakin, broadtail moor, veiltail:** strips needed.

**Models** (Sketchfab, all CC-BY, token needed, rigged with a sample clip; V listings and pictures; all strong, clear rayed fins, the best artist-made fish found):

| Breed | uid | Faces |
|---|---|---|
| Ryukin | df9a7c57c2b34d5a818f360e679b576a | 6,906 |
| Redcap oranda | e530fd4c7f264088ad8dce405349f88e | 11,502 |
| Pearlscale | 060ee37fb02c4bccb4f853a2b7f3a864 | 31,952 |
| Jikin | d0be1a7dd54143fab579d63e4f7cd4db | 16,400 |
| Tosakin | b2f0681c1e2145bcb0289f03ed75ea37 | 19,560 |
| Broadtail moor | e8f3238186914ce5bee41f5518a4b6ff | 6,178 |
| Veiltail | d5040222399e436a9cb1d3379b73b7e1 | 18,536 |

**Not a goldfish:** the CC0 scan 0f6de63d38c1410983b5a6a5c43fb8ea (337,248 faces). Its title says "Common Goldfish", but the author's Japanese text calls it a wild crucian carp from Yamagata, and the picture is a dead brown fish. Don't use it.

**Without a token, on Fab** (corrected; listings and pictures V, movement not seen):

| Model | uid | Price, Personal | Verdict |
|---|---|---|---|
| Goldfish_Variety 1 (fantail) | 949b8d92-5a3f-46a2-be0e-341497ea4e28 | £23.43 | FBX, 4K, animated, not AI. Good; the best route without a token |
| Goldfish Collection Pack, 5 breeds | d34e51f1-9e29-4f64-928e-c1e2a8895e7b | £46.87 | Same maker, Unreal format only, animated, not AI |
| Animated Lowpoly Oranda | da145510-4b44-45cf-b21d-baac8d515f1e | £14.05 | FBX, Blend, 2,112 faces, not AI. Decent |
| Ranchu | 0534d163-9af0-40c4-b5cf-df202d330856 | £13.27 | **Marked AI-generated** by its own listing, and no animation is claimed. Avoid |

**Alternatives rejected.** Chaos cloth: tuned by hand, and each renderer would compute its own fin. Bones on instanced skinned meshes: possible, since 5.9 lets C++ feed bone poses per instance with the previous pose kept (V, `Classes/Animation/AnimRuntimeTransformProviderData.h`, `UpdateTrack`), but not from Python, and more plumbing than a texture. Baked clips: the tail would not answer the turn, which is the whole test.

**Answer.** Physically and technically yes. Whether it convinces is unknown: I found no published veiltail motion data and no prior real-time example, so the judge is side-by-side video of a real fish.

---

## 7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Plants look moulded and all one green | One good leaf material, colour varied per leaf, old and damaged leaves | Still beside the Sumida photo at the same size |
| Foliage crawls while nothing moves | Geometry leaves, 3-pixel rule, flicker setting on | 10 s still-water clip; per-pixel change over time, fish masked out |
| Tetras flow like a screensaver | Kick and glide, unequal pauses | Plot speed over time: must be a sawtooth |
| Discus turn like coasters, or bend like trout | Rigid yaw, pectorals visibly rowing, true 2.5 cm body thickness | One 90-degree turn, 230 px tall, beside footage |
| Stripe is flat turquoise paint | Reflecting layer that shifts with angle, dark when turned away | One tetra turning through 180 degrees |
| Water surface doesn't reflect the tank | Real mirrored view, rippled | A discus rising must meet its reflection |
| Bands or blocks in the brown | Texture everywhere, slight grain, mean luma above 45, no pure dark area | Photograph the real TV in a dark room and a lit one |
| Tank looks a third too deep, or fish are giants | Scale 1.0, x1.33 eye | A 15 cm ruler in the scene measures 15 cm at the glass |

## 8 First spike and the result that kills it

**Step 0, the shell, bare rock.** Sand slope, Megascans Rounded Cobble (b10d4cdf-4438-4309-bb60-23685512cb98), Icelandic Porous Rocks (559ccca3-e4ac-4fbc-8612-4c8ad977cad7), one lamp, mirrored surface, no plants, one fish. It tests scale, the x1.33 eye, small-object lighting and the mirror with nothing hard in the way. This is all that remains of the cichlid idea.

**Step 1, Amazon.** Two roots, 300 leaves, three discus from the £7.80 pack, 30 generated cardinals, water at 2.5 /m. One discus makes a slow 90-degree turn. 20 s through the real encoder to a real Frame TV.
- **Kills it:** visible bands or shifting blocks in the brown after two attempts at grain and brightness; or the discus still read as flat cards while turning.

**Step 2, planted.** One Java fern, one Marsilea patch 0.3 m wide, one Ludwigia bunch, one mossed branch. No fish. 10 s at live settings.
- **Kills it:** crawl seen from 2.75 m with thin-geometry and flicker settings on at 67 %; or a fresh viewer calls the plants plastic. Then use only fern, crypts and Vallisneria on wood, or drop it.

**Step 3, goldfish.** One ryukin and one broadtail moor swim, turn, stop, hang. Beside real footage.
- **Kills the veiltail only:** the fin folds through the body, flips like a flag, or hangs like a board.

## 9 Honest verdict, and what it shares

- **Amazon: good until step 1 passes; superb is the ceiling.** Both conditions (turning discus, dark gradient) are untested, and one is a limit of the TV. Fewest fish, largest, well-supplied assets, a composition with depth.
- **Planted: good with fern, crypts and Vallisneria; doubtful with moss and stems.** Superb needs moss and stems that hold at 1 m, and nothing here proves that.
- **Short-finned goldfish: good,** cheerful, cheap once the shell exists. Best models need the token; usable paid ones do not.
- **Veiltail: doubtful** until its spike.
- **Overall: good, with the Amazon dressing the way to superb.**

**Shared.** Per-view scale, eye, lamp and water (every view after the reef). Strand message and texture (jellyfish arms, kelp). Kick-and-glide shoal (living-room reef tank). Leaf material and thin-geometry settings (kelp). Tank shell and surface mirror (living-room reef tank). Not shared: the reef's sun, fog and depth haze.

## 10 The owner's questions

- **In ten seconds.** Amazon: turquoise discs hanging in amber light among roots. Planted: green, brightness, a shoal turning together.
- **After ten minutes.** Amazon: the discus have an order, and one keeps giving way; the tetras' blue lines go out as they turn. Planted: bubbles rising from leaves, the shoal splitting around the wood.
- **In the tenth week.** Planted ages best: stems grow and are trimmed. Amazon: litter deepens, a new root arrives, a pair takes over a corner. Without slow change both are wallpaper by week three (G).
- **In a lit room.** Planted: yes, the best of the freshwater set. Amazon: adequate by day only if kept mid-dark; at its best in the evening. Test it on the TV before promising it.
- **The second screen.** A different tank. Centres are 4 m apart and a tank is 2 m wide, so no single tank fits both. Best pairing: Amazon on one, planted on the other, same lamp clock, so dusk falls on both together. Until planted is ready: two Amazon tanks, discus in one, cardinals and corydoras in the other. Never the same picture twice, and never fish crossing between them.

---

## Independent check, 23 Dec 2026

A second reader tried to break this note. Every Fab and Sketchfab listing was reopened and its picture looked at. No engine run.

**Confirmed**
- All Sketchfab ids exist, are downloadable and carry the licences stated. All Fab ids exist; the Fab prices given in pounds are right.
- The discus pack: £7.80, 10 skins, 21 clips, 4K, rigged, FBX, not AI, no reviews.
- Engine: card minimum 10 cm, Nanite foliage off and experimental, thin-geometry detection off by default, the flicker setting off at our quality level 1, pose feeding from C++ only.
- Tetra model numbers against the paper's text, FishBase tetra sizes, the Rio Negro paper (its slope is 0.014 to 0.016, so 0.015 is fair).
- Refraction, water-line, pixel and absorption arithmetic.
- The fin model reruns to the same numbers. A plain delay chain still misses by 40 to 56 mm.

**Corrected in place**
- Two of the three "arching root" scans are slabs of forest floor. Better free driftwood was found and listed.
- The CC0 "common goldfish" is a wild crucian carp. The Fab ranchu is marked AI-generated. Paid goldfish that need no token do exist.
- Discus Schooling is £15.62. Most of the discus skins do not suit an Amazon scene.
- The water table left out the light's way down from the lamp.
- Small-object bounce light: lower two settings before enlarging the world. Planar reflection has a standing cost. Lumen reflections are off in our settings. Leaving fog off saves perhaps 1.4 ms at our grid, not 4.
- Amazon lowered from superb to good until its spike. Planted split by plant type.

**Unproven**
- Dark amber through our encoder and the TV; discus turning; every claim about what holds still under temporal upscaling.
- The x5 enlargement, the mirror's cost, Nanite foliage and assemblies in our pipeline.
- The fin's stiffness and drag, and any motion of the bought models. TurboSquid packs were not seen.
- Whether the paid Unreal-only packs can be fetched without the Epic launcher.

`engine-and-tank-optics.md` gives 1.36 for the eye factor (1.33 here; both fit within a few pixels) and advises leaving Nanite foliage off.
