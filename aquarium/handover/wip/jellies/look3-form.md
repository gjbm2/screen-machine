# Jellies, the third look: form and imperfection

1 Jan 2027, evening. A study with prototypes on the processor. No file of the scene was changed, no Unreal job queued, nothing committed.
Answers the owner's "still doesn't look very realistic -- too synthetic ... MUCH more sophistication is required" for one angle only: the **shapes**. Light, lens and depth are other studies'.
**V** = I looked at it or measured it. **R** = reported, or from memory. **G** = my design or reading. R = the open bell's radius, W = its width.
Classes as in `look2-diagnosis.md`: **(A)** shaders and numbers on today's meshes and points, **(B)** new or finer meshes on today's points, **(C)** more points from the world, **(D)** the simulation.

Pictures and the five scripts that made them: `C:\Users\Greg\sm-aquarium\renders\check_jellies_look3_form\` (also in scratch `jl4/form/`, which a reboot clears).
They are drawn by a small renderer of my own (`lib.py`): every sheet adds depth x its own area / the pixel's area, which is depth / cos, then the scene's own `1 - exp(-1.25 x sum)` and its three colours. Shapes are worked out at mesh vertices only and joined straight, so a picture shows what a mesh of that size can bend; the depth pattern is worked out per sample, as a pixel shader would. All on the world's own points: animal 10 of `moment-a.npz`.
**Check on that renderer (V):** a port of today's `arm()` and arm pattern drawn in it (`arms_pair_10.png`, left) gives the same saw-tooth paper strips as the Unreal still `jellies_look_n3`. So the strips are the shape's fault, not Unreal's.

## 0 In short

1. **The arms are wrong in kind, not in amount.** Today's hem is already 1.4 to 1.9 times as long as its midrib (V, measured): the extra length is all there, spent on one even sine pushed straight out of a flat strip. Seen from the side a sine is a zigzag. A real arm is a thick, smooth, V-folded blade, and only its two thin lips are gathered (V, photographs, section 1).
2. **A gathered hem is a meander, and that has a closed form.** A curve too long for its seam that cannot stretch swings its direction as w x sin(phase). Its height, its sideways overhang (the curl) and the length it uses all follow from the one number w, through three short polynomials (section 2). With it the same mesh that gave saw-teeth gives rounded ruffles and loops (`arms_pair_10.png`, right; `arms_pair_zoom.png`).
3. **Triangles are not the shortage.** 200 x 14 an arm, today's count, carries the two larger ruffle sizes; 288 x 20 only rounds the tightest loops; bending the finest size as geometry (576 x 28) adds little over drawing it as shading (`arms_mesh_10.png`, V). The arm needs a new formula, a few more steps along, and a second thin lip for layering.
4. **The bell needs bodies inside it.** Gonads as four crinkled tubes lying in the gel over their pouches, each its own size, opening and hooked ends; canals that sprout from the rim inward and bend over to join an older neighbour; a margin of eight unequal lobes that turns in here and flares there; a dent in some (`animal_face_10_2.8.png`, `animal_side_10_2.8.png`).
5. **One plain error found (V):** the four gonads are drawn at the same angles as the four arms (`jellies_light.hlsl`, `a = t - four * 1.5707963 - 0.7853982`; the arms' roots in the kept moment sit at turns 0.12, 0.33, 0.57, 0.88 on animal 10 and 0.11, 0.37, 0.64, 0.89 on animal 3, the shader's rings at 0.125, 0.375, 0.625, 0.875; read from the points and the shader's text, not proved on an Unreal still). In life the gonads lie **between** the arms, 45 degrees round, which is why a real animal seen face-on shows a cross of arms between four clear rings. Ours hangs each arm across a ring. One number: add 1/8 turn.
6. **Every animal gets its own numbers from its own number** (section 6): 23 of them, all by `die()` of the seed the shader already has. Nearly all class A.
7. **Honest result.** Beside the target (`beside_target.png`) the prototype is clearly better than the Unreal still in the arms and in the bell's depth, and clearly short of the target: its arms are still stringier and busier, its gonads smaller and a little beaded, and it is still a sharp line drawing, because lens and light were not in this study. Nothing was seen moving.

## 1 What real ones look like (V: looked at, kept in scratch `jl4/form/ref/`, none in the repo)

Wikimedia Commons, by file name: "Aurelia aurita (Cnidaria) Luc Viatour (cropped).jpg" (side, on black: the best single reference), "Circuits and Lace (22270230889).jpg" (a lip and canals close up, CC BY 2.0), "Aurelia aurita Moon Jellyfish 0099 02.jpg" (four face-on in blue light, CC BY 4.0), "OhrenqualleGonaden.jpg" (gonads close up), "Moon Jellies blacklight.jpg", "Common jellyfish (Aurelia aurita) in The San Sebastián Aquarium, Spain.jpg" (dozens at every angle), "Moon Jellyfish, SEALIFE Sydney ... 01.jpg", "Aurelia aurita (auge24eu).jpg", "Ротовые лопасти медузы Aurelia aurita.jpg" (a young animal's four arms from below), "Moonjelly crosssection.png". Licences of those not marked: not checked. Text: Fox, Invertebrate Anatomy OnLine, lanwebs.lander.edu/faculty/rsfox/invertebrates/aurelia.html.

- **Arm.** A blade like a pea pod: thick and smooth, folded in a V along a midrib, 0.12 to 0.18 W wide, with a rounded boat-shaped end. "Two frilly, ribbonlike ridges that run its length" enclose "a deep, ciliated brachial groove" (Fox). The frill is **only the free edge of each lip**: a bright crimped line, pitch about 0.02 to 0.03 R, over a few big soft waves about 0.3 R long, with a fuzz of fingers about 0.01 R long. The flat is faint and milky; the edge is the brightest thing. Some arms are twisted half a turn along their length. Young arms are short folded troughs held out sideways.
- **The target's arm** is the same animal with far more gather: both lips frilled all the way down in a band 0.07 to 0.1 R wide, pitch about 0.06 R with folds of about 0.2 R over it, curling right over in places (`jellies-anatomy-look.md` section 3).
- **Bell.** The gel is thick: at the silhouette the inner bowl sits about 0.1 W inside the outer skin, and the margin is a thin lip that turns in. Never a circle face-on: ovals, flats, a corner where it kinks, a bite out of one side; in the tank picture one is folded nearly in half.
- **Gonads.** Nearly closed rings, not C's: rounded triangles, kidneys, hearts; the four differ in size by a quarter; the band's width changes along it by half; both ends curl inward; inside each is a thin folded clear membrane. They almost touch. Some animals' are barely visible.
- **Canals.** Not ruled lines: each wobbles by a fraction of the gap to its neighbour, with small sideways jogs; they fork and a few rejoin.
- **Fringe.** Short (0.04 to 0.10 R in two real photos; the target's is 0.26 to 0.32 R), uneven, in loose clumps, curving both in and out; a few long wisps.

## 2 The arm

### 2.1 The shape (vertex shader, in place of `JELLY::arm`; A, with B for the counts)

From the world's 28 x 5 points, with the same B-spline as today, read all five columns of the four rows round the place (20 texels, today 16): the middle line C, the edges E0 and E1, the frame t (along), b (across), n, the half width, and **how long each edge is against the middle, here and now** (`|dE/ds| / |dC/ds|`).

1. **A pod's outline.** Half width x (0.42 + 0.58 smoothstep(0, 0.22, s)) x sqrt(1 - ((s - 0.86) / 0.14)^2) past s = 0.86 x (0.85 + 0.3 bumps(3 s)). Use the whole of the world's sheet across (today the middle 0.72), because the fold takes width away.
2. **The V.** Fold angle phi(s) = 1.00 - 0.62 smoothstep(0.03, 0.30, s) + 0.45 smoothstep(0.80, 1, s) + 0.40 (bumps(3.1 s) - 0.5), held to 0 .. 1.3 radians: shut at the mouth, open along the middle, shut again at the tip. With g = sqrt(w^2 + 0.09) - 0.3 (a rounded keel), w = -1 .. 1 across: place = C + b' x side x half x (|w| - (1 - cos phi) g) + n' x half x sin phi x g.
3. **A slow twist.** b', n' are b, n turned about t by 0.6 x (bumps(2.2 s) - 0.5) x smoothstep(0.05, 0.45, s) radians (at most 17 degrees each way).
4. **The gathered lip, as a meander.** q = clamp((|w| - 0.55) / 0.45): the lips' share. For each size j, with wavelength L_j and gather w_j:
   - out of the lip: `-(J1 / (pi J0)) L_j (cos th + (J3 / (3 J1)) cos 3th)`; along the arm: `+(J2 / (2 pi J0)) L_j sin 2th`;
   - `J0 = 1 - w^2/4 + w^4/64 - w^6/2304`, `J1 = w (1/2 - w^2/16 + w^4/384)`, `J2 = w^2 (1/8 - w^2/96 + w^4/3072)`, `J3 = w^3 (1/48 - w^2/768)`, good to w = 1.9;
   - the hem is then 1 / J0 times its seam: w 0.5 gives 1.07, 1.0 gives 1.31, 1.2 gives 1.49, 1.5 gives 1.95, 1.8 gives 2.94. Past w = 1.57 the loops overhang.
   - **Sizes** (L_j in R, w_j at the hem, power of q): (0.50, 0.50, 1.4), (0.17, 1.30, 1.8), (0.055, 1.25, 2.6). Each about a third of the last and nearer the hem (Sharon and others 2002, R, as in the prior-art note). The third is drawn, not bent (2.2).
   - **No two waves alike:** th = 2 pi (c s - 0.30 c cos(2 pi v1 s + k) / (2 pi v1) - 0.16 c cos(2 pi v2 s + 2k) / (2 pi v2)) + 5k, c = arm length / L_j, v1 = 2.3 + 1.7 j, v2 = 5.1 + 2.3 j: the wavelength strays a third each way. k differs by arm, by lip and by animal.
   - **Gathered in bunches:** w = w_j x (0.45 + 0.95 smoothstep(0.22, 0.78, bumps((3.5 + 2.5 j) s + k))) x fullness x smoothstep(0.06, 0.30, s) x q^power x response, held under 1.9. Here deep, there hardly any.
5. **Response to the simulation (2.3).** response = clamp(1 + 1.6 (1.12 - edge length / middle length), 0.4, 1.7).

Measured on the four arms of the moment (V): hem / midrib 1.3 to 2.3 with two sizes, 2.2 to 2.5 with three; today's 1.4 to 1.9. Sheet area 1.28 times today's.

**First try, which failed (V):** amplitudes by guess (up to 0.24 R) and a sideways part of half the height gave thorns and stars, as the builder's own comment warns. The meander fixes the ratio of sideways to height (J2 / 2 J1: 0.21 at w = 1.5) and the heights (0.014 R for the fine size, 0.04 R for the broad one), and the thorns went. One star-shaped knot was still seen where two overhanging sizes crossed: let only the middle size pass w = 1.57, or hold the sum of sideways shifts under 0.35 of the smaller wavelength.

### 2.2 What the pixel shader draws on it (A; in place of `part == 3`)

- **Depth:** base x ((1 + 2.2 exp(-(w / 0.12)^2) + 0.8 exp(-(w / 0.45)^2)) x (1 - 0.55 q) x shade + 6 x band). A dense middle, a sheer lip, a rolled hem.
- **The finest ruffle as shading only.** Its steepness along the arm is 2 J1 / J0 x sin th. Tilt the normal by that along `way` (which `arm()` already hands on) before taking the cosine: shade = sqrt((c^2 + floor) / (c'^2 + floor)). Its folds then show as fine lines running in from the hem wherever they turn edge-on, with no geometry. Where a wave is under about 3 pixels, fade the tilt out and multiply by its mean, 1 / J0.
- **A scalloped hem:** the sheet ends at |w| = 1 - (0.018 / half width) x (0.5 - 0.5 cos th) x w, with a pixel-soft edge as the bell's `body` has; the bright band is the last 0.03 to 0.075 inside that.
- **Fingers:** short hairs 0.005 to 0.016 R long every 0.009 R along the hem. I drew them as lines; in the scene they belong in the pattern, as a comb in a thin outer band of the sheet, by the fringe's own rule (their share of the pixel; their mean when crowded).
- **A torn arm:** nothing beyond s = cut + 0.05 (bumps(4 w) - 0.5) + 0.02 sin(23 w), and twice the depth in the last 0.03 (healed).

### 2.3 How it must move

The ruffle is fixed to the sheet: it travels with the arm and never waves by a clock (nothing staged). What keeps it alive:
- **It breathes with the cloth (A, no state, no time).** On the inside of a bend the world's edge is shorter than its middle, so the lip there gathers deeper; on the outside it is pulled smoother; an arm drawn out straight loses its frills and gets them back as it slackens. That is item 5 above. Every change comes from the world's points, which are continuous, so it cannot pop. **Not seen moving**: its range (0.4 to 1.7) is a guess to be judged beside the film.
- **Lips that trail (C, small, the best buy):** two limp strands along each arm's lips, simulated exactly as the rim's threads are (carried by the water where they are, held only by tension): 8 strands of 14 points, 112 more points, row 1,232 to 1,344. The vertex shader hangs each lip between the blade's edge and its strand. Then the frill follows late and streams where the arm has been, from the physics that already pleased the owner in the rim threads. Contract section 0 changes: tell the lead first.
- **Finer arm points (C, dear):** 40 x 7 an arm makes the world carry folds down to about 0.12 R with true lag. Row about 1,792, message about 14 kB an animal a tick, and the arms' share of the world's step up by about a half. Only if the two above still look pasted on.
- **A cheap lean (A, doubtful):** the texture holds last frame's rows, so a vertex can lean its lip back by its own speed x 0.05 s x q^2. It may tremble with the blend of ticks. Try it in the check tool before anything else is built on it.

### 2.4 Layers

The V already gives two frilled hems an arm, eight in all, lying over each other. A **second lip** hung inside each (from |w| = 0.5 out, fold 0.25 radians more, its own phases, no dense middle) gives the target's lush layering (`arms_layers_10.png`: flat ribbon, V, V with second lips). It adds 0.72 of today's arm area to the overdraw (V), so: nearest level only.

### 2.5 Mesh (B)

| an arm | hem off the true curve: mean, worst (R; a pixel is 0.0033 at 300 px a radius) |
|---|---|
| 200 along | 0.0015, 0.026 (8 px in the tightest loops) |
| 240 | 0.0010, 0.018 |
| 288 | 0.0007, 0.014 |
| 432 | 0.0003, 0.008 |

(V, measured on arm 0.) Take **240 x 18**, columns closer towards both hems (|w|^0.8), an odd count of vertices across so that the keel is a column. Second lips 200 x 5. Below 8 steps a wave a level must not bend that size: fade its w out with the number of steps a wave (6 to 12), by what the mesh has, as `wide` and `fine` do now.

## 3 The bell

| what | numbers and noise | needs |
|---|---|---|
| **Thickness** | gel = T (1 - u^2.2)^0.8 x (1 + 0.16 (bumps(3 turn, 2 u) - 0.5)) + 0.010 R; T = 0.19 R x (0.85 .. 1.15) an animal. The target: 0.20 R at the crown, 0.15 at the flank, nothing at the rim. Today `Gel.x` 0.17, (1 - u^2)^0.75, every animal alike | A |
| **Thin margin that turns** | for u > 0.80, along the normal: curl x ((u - 0.80) / 0.20)^2 x (0.075 (bumps(5 turn) - 0.62) + 0.03 (bumps(13 turn) - 0.5)) R, curl 0.5 .. 1.3 an animal: mostly turned in (the target's margin is 0.88 W across), flaring in places | A; the under sheet's rows are already closer at the rim |
| **Eight lobes, none alike** | edge(turn) = 1 - deep_k exp(-(d / 0.0075)^2) - 0.012 (0.5 + die_k) exp(-(d / 0.03)^2) - 0.008 (bumps(41 turn) - 0.5); d = turns from the nearest notch; notches at x = 8 turn + 0.06 sin(2 pi 3 turn + seed) (unevenly spaced); deep_k = 0.022 x notch (0.6 .. 1.4 an animal) x (0.4 + 1.2 die(k)). A small bright body in each notch (the sense organ). Today all eight are the same depth | A, `NOISE::edge` |
| **A healed cleft** | one animal in six: edge -= 0.11 exp(-(dc / 0.012)^2) at its own turn, with a raised lip 0.03 turn to each side | A |
| **Oval, leaning, dented** | oval: radially, up to 0.05 u cos(2 (a - a0)); crown off the middle: up to 0.07 R (1 - u^2); a dent in 40 % of animals: up to 0.10 R deep, 0.18 to 0.30 wide, at u 0.35 to 0.75. The same shift for both sheets, so the gel's adding still holds | A, in `JELLY::bell` |
| **Sag and kinks while it swims** | lopsided strokes, a margin that lags and folds: the stroke itself | D: not proposed |
| **Inner skin and stomach seen through** | under sheet as now; the stomach's cloud 0.09 + 0.25 x fed (how much food is in it); the swimming muscle as faint rings was tried and read as a contour map: leave it out | A |

## 4 Gonads, canals, fringe

**Gonads: bodies in the gel (B near, A far).** Each a tube on a loop round its own centre, lifted 0.055 R above the under sheet (so that it shifts against the canals and the outline as the bell tilts: the cheapest strong sign of a volume):
- centre 0.335 +- 0.018 R out, at (g + 0.5) / 4 **+ 1/8** turn +- 0.0125;
- loop radius 0.148 R x (0.82 .. 1.18), shaped by 1 + 0.16 cos(f - f1) + 0.10 cos(2f + f2) + 0.05 cos(3f + f3) (egg, kidney, rounded triangle), x (1 - 0.30 exp(-(e / 0.45)^2)) near its ends (e = radians from the nearer end: hooked in);
- half the opening 0.15 + 0.70 die^1.5 radians: most nearly closed, a few open like the target's;
- tube radius 0.026 R x (0.45 + 0.75 x fullness) x (0.85 .. 1.15) x (0.75 + 0.5 bumps(1.1 f)); crinkle +0.004 sin(13 f) + 0.002 sin(29 f) R; lift wavers by 0.02 sin(2f);
- inside it a thin folded membrane (its pouch) at depth 0.03 (1 + 2 x fed).
Mesh: 4 tubes of 48 x 8 and 4 pouch fans: about 4,600 triangles, a new part placed by `bell()` and its normal. Further off: today's arc in the pixel shader with the **same per-gonad numbers**, and the lift as a shift of the lookup along the view (held to 0.08 R so that it cannot run away at a grazing angle).
Seen (V): as tubes they brighten along both edges by themselves. With crinkle 0.006 and a grain of 40 % they looked like strings of pearls; the numbers above are the calmer second try, still a little beaded.

**Canals that grow (A).** Keep the builder's four ranks (16, then the odd 32nds, 64ths, 128ths) and its filter. Change three things:
- a canal of rank 2 to 4 starts **on an older neighbour**, not in mid-gel: turn(r) = own slot + (neighbour's turn at r - own slot) x (1 - smoothstep(join, join + 0.10 .. 0.17, r)), join at 0.52 to 0.66, 0.64 to 0.80, 0.78 to 0.92 of the radius by rank. It runs in along its own slot from the rim and bends over to join: a fork. Never onto one of the eight adradial canals, which stay single (MarLIN, Fox).
- each strays: 0.22 of its gap as a fixed offset, and gap x wander (0.6 .. 1.4 an animal) x (0.07 sin((11 .. 20) r) + 0.025 sin((37 .. 62) r) + 0.035 (bumps(22 r) - 0.5)). At 0.10 / 0.05 / 0.06 they read as cracks (V); these are the calmer numbers.
- how many of the late ranks exist grows with age: 0.55 .. 1.0 of them. 93 ends at the rim for a middling animal (V, counted), about 100 for an old one; a real one has 105 to 115, so let 0.72 of the last rank grow, not 0.62.
Cost: each rank also works out its neighbour's stray: about half as much again as the canal loop costs now.

**A fringe that clumps (A, and B for crossing).** In the curtain's comb: length lognormal (median 0.47 of the strand, sigma 0.42, held to 0.12 .. 1) x the animal's own 0.55 .. 1.15; 6 % are 1.9 times longer; clumps of 3 to 11 hairs whose tips lean to the clump's middle by pull x along^1.4, pull 0.3 .. 0.9 an animal x 0.2 .. 1 a clump; each strays sideways by 0.006 turn x along^2, 15 % three times that. In the pixel shader a hair's root is found back from the pixel: root = (turn - centre x pull x along^1.4) / (1 - pull x along^1.4), for its own clump and the two beside it. One curtain is one surface, so its hairs never pass in front of each other: a second curtain hung 0.03 R inside with its own numbers (5,120 triangles) gives real crossing. Seen (V): clumps and uneven lengths read as hair at once; from below the roots made an even picket of ticks round the rim, so the first tenth of a hair wants the same unevenness.

## 5 Differences between animals

All from `die(seed + k)`; the shader has `seed` in 1,000 steps. `who()` in `bell.py` is the list as drawn.

| what | range | where |
|---|---|---|
| Size | the world's own | world |
| Age 0 .. 1 | drives gonads, canals, arm fullness | A |
| Gel over the crown | 0.16 to 0.22 R | A |
| Oval; crown off the middle | 0 to 5 %; 0 to 0.07 R | A |
| A dent | 40 % have one, to 0.10 R | A |
| Margin: curl, notch depth, a cleft | 0.5 to 1.3; 0.6 to 1.4; one in six | A |
| Gonads' fullness | 0.25 (young or spent: thin and faint) to 1.0 | A |
| Gonads' hue | peach (1, 0.6, 0.4) to mauve (0.8, 0.5, 0.9), at `Warm`'s strength x 0.3 .. 1. Real ones: females pinkish brown, males purple, white when ripe (Gershwin). Held small: colour must not distract. **Not drawn here** (G) | A |
| What it has eaten | fed = die^2: stomach and pouches denser by up to 0.25, a trace warmer | A |
| Late canals grown; their wander | 0.55 to 1.0; 0.6 to 1.4 | A |
| Fringe let out; clumping | 0.55 to 1.15; 0.3 to 0.9 | A |
| Arms' gather (fullness) | 0.65 to 1.35: from a nearly smooth pod to the target's frills | A |
| A torn arm | one animal in five, one arm, cut at 0.35 to 0.80 of its length. Drawing only: the world still carries the whole arm | A |
| Arm length, how the arms are held | the world's rest shape | D: not proposed |

Seen (`animal_six_10.png`, V): six numbers on one pose. Gonads, fringe and canals differ plainly; the outlines differ little, because all six share the world's one pose, which sets most of the outline. In the scene every animal has its own pose as well. At a glance they are cousins, not strangers: if more is wanted, raise oval, dent and curl.

## 6 Triangles and cost at 4K (reckoned, not measured)

| nearest level | today | proposed |
|---|---|---|
| bell, fringe curtain, threads, rim | 14,500 | 14,500 (+ 5,120 if a second curtain) |
| arms | 22,400 (200 x 14) | 34,600 (240 x 18) |
| second lips | - | 16,000 (8 of 200 x 5) |
| gonads and pouches | - | 4,600 |
| **all** | **about 37,000** | **about 69,700** (74,800 with the curtain) |

- At 4K nearly every animal is on the nearest level (it takes over at 190 lines; by my reckoning, for a screen about 0.8 m tall, a bell at the back of the tank is 250 to 400). 24 animals: 0.89 M triangles today, about 1.7 M. Put a step between: the second lips, the gonads' tubes and the second curtain only above about 450 lines. Then a typical picture is 1.3 to 1.4 M.
- Vertex work: an arm vertex reads 20 texels, not 16, and does about twice the arithmetic. About 28,000 arm vertices an animal, 13 M reads a frame for 24: less than two reads for each pixel of one 4K pass. Small on the 4060, small but not nothing on the P4000.
- Pixel work is the cost. Arm area x 1.28 (x 2.0 with second lips), and about 1.6 times the arithmetic on each arm pixel. If arms are a third of the animals' pixels, the animals cost about a quarter more without second lips. Against the notes' figures (`look2-diagnosis.md` section 4: 4060 9.1 ms at full 4K, 7.5 ms to spare; P4000 at 0.77 of the lines with little room): the 4060 holds 60; **the P4000 may give up one step of sharpness**. That needs a timed run on it.
- Memory: meshes only, a megabyte or two more. No texture.
- Triangles under two pixels waste pixel work four-fold and sparkle: at 240 steps an arm 750 px long has steps of 3 px, so the count is also the ceiling.

## 7 What could shimmer or crawl, and the cure

1. **Loops seen edge-on**, bright lines that sweep as an arm turns: the floor under the cosine by the pixel's size, which the shader has. Piles of folds are bounded by the grade's `1 - exp`.
2. **A level change moving the hem:** the gather of each size fades by how many steps a wave the mesh has, not by a switch. Worst case to watch: the middle size at the second level (64 steps an arm: it must be fully out there).
3. **The drawn crimp and its scallop:** fade to the mean under 3 pixels a wave; the cut edge a pixel soft.
4. **Fingers and hairs:** never geometry thinner than a pixel; their share of the pixel, and their mean when crowded.
5. **The response to bending** pumping the frill at every beat: narrow its range before giving it up. Unknown until seen moving.
6. **Gonad tubes far away:** under a pixel thick, so beyond the nearest level they are the pixel shader's arcs with the same numbers.
7. **Anything keyed to the world or the clock:** nothing here is. Every noise is keyed to the sheet's own coordinates and the animal's number, which is sent in steps.
8. **Two overhanging ruffle sizes crossing** into a knot (seen once, V): only the middle size overhangs.

## 8 In order

| # | what | class |
|---|---|---|
| 1 | Gonads 1/8 turn round, between the arms | A, one number |
| 2 | `JELLY::arm` as the folded blade with meander lips (2.1), and its pattern (2.2), on today's 200 x 14; judge in `jellies_shader_check` beside `arms_pair_10.png` | A |
| 3 | Each animal's own numbers: gonads, canals that join, lobes, curl, dent, oval, fringe lengths and clumps | A |
| 4 | Arm mesh 240 x 18 with closer columns at the hems; gonads as tubes; second lips above about 450 lines | B |
| 5 | A clip beside the film: does the breathing frill read as cloth | look, moving |
| 6 | Two lip strands an arm from the world | C: the lead first |
| 7 | Finer arm points; arm length and taper; the stroke's sag | C, D: not now |

## 9 Not done, not known

- **Nothing was seen moving.** Every claim about movement (2.3, section 7) is design. The owner's rule is to judge movement beside film.
- Nothing ran in Unreal, and none of this is HLSL yet. `ddx`/`ddy` are not used; the tilted-normal shading needs only `way` and the cosine.
- My renderer has no floor under the cosine but the pixel, no focus, no bloom, no lamp direction. Its gel is 16 stacked sheets and shows faint contour bands: mine, not the design's.
- The prototype's arms still fall short of the target's: narrower where the pose bunches them, busier, less of a smooth broad flat. Fullness 1.3 and a wider `LIP` were not tried.
- Costs are reckoned from counts and areas; no frame was timed on either card.
- The six individuals share one pose. Sizes, ages and torn arms were not drawn as a group in a tank.
- Whether the real animal's far shorter fringe and arms (about 1 R) or the target's long ones are wanted is the owner's picture against life; this note keeps the world's lengths.
