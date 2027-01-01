# Moon jelly: the anatomy and the look, against the owner's picture of 1 Jan

1 Jan 2027. **V** = I opened it, read it or measured it. **R** = reported second hand. **G** = guess, fit or my reading.
Adds to `jellies-mesh-prior-art.md` (§5 anatomy table, §6 mesh), `jellies-glow-reference.md` (§3 what glows) and `jellies-deformation.md` (frills); does not repeat them.
The owner's picture is `C:\Users\Greg\sm-aquarium\review\jelly-target.png` (554 x 554; his, never in the repo). Ours is `renders/unreal/jellies_black27/0000.png`.
W = the bell's widest width, R = W / 2. Pixel values are linear 0 to 1 unless "shown" (0 to 255).

## 1 Conclusions

1. **The target's tones come from light that saturates, ours from light that only adds.** In the target a clear dome seen face-on is 0.33, its silhouette edge 0.75, the brightest fold 0.85: a range of 2.5 to 1 with next to nothing burnt: 1.3 % of animal pixels reach 250 in any channel and 0.04 % are white. In ours the face of the bell is the brightest part, 3.9 % reach 250 and 1.1 % are white (V, §3).
2. **The hue must pale with density.** In the target thin parts are blue (R/B 0.22 to 0.27) and dense parts near white (R/B 0.7 to 0.9). Ours is one hue (R/B 0.33) until the grade clips it to white (V, §3).
3. **The closest prior art does exactly this:** Pelagic's tissue material takes a thickness profile, divides by the facing angle, and puts it through 1 - exp(-1.7 x path); its own comment says this replaced "concentric additive shells" (V, code, §5).
4. **Our shader already adds up thickness the right way** (front and back distances). What is missing is the saturating step and the pale ramp after it, and they can go in the grade, so nothing about sorting or movement changes (G, §5).
5. **Canal lines: ours 32 at the rim, a real animal about 105 to 115, the target about 80 to 100** (V, §2, §3).
6. **The target is not a true animal in three places** (my reading: it looks computer-made). Arms about twice life length, canals drawn unbranched, gonads drawn as an E and a 3. Its bell shape, gonad size and place, and margin are true to life (V, §2, §3).
7. **Under one coloured lamp a real moon jelly is one hue everywhere, gonads included;** they are denser, not warmer (V, photo, §6). Peach gonads are a white-light colour. I found no evidence that anything in an adult moon jelly fluoresces a colour of its own.
8. **A real moon jelly in a blue flood is milky, not glassy** (V, §6). The glass look of the target needs the gel to be thin optically: face-on opacity about a third.

## 2 Anatomy in numbers (adult *Aurelia aurita* and near kin)

| Part | Numbers | Source |
|---|---|---|
| Bell | 10 to 40 cm, usually to 25. "Thick and thins toward the edge". At rest a flat saucer; contracted, 0.57 as tall as wide (V, measured on a real side view, Commons "Aurelia aurita (auge24eu)") | V MarLIN; V photo |
| Gonads: shape | Four rings, "rounded to flattened horseshoe-shaped or heart-shaped", **free ends pointing to the centre**. "Horseshoe or near-circle": on a real animal face-on they are nearly closed rings | V Gershwin 2001; V MarLIN; V photo |
| Gonads: size, place | Each r/4 to r/3 across (up to 2r/5 in some species). On the real photo: 0.30 R across, band 0.04 R thick, ring centres 0.27 to 0.37 R from the axis, outer edge at 0.45 to 0.5 R | V Dawson 2003 table 3 (after Mayer); V photo |
| Gonads: colour | Mature females pale pinkish or brownish; mature males dark purple, often white when ready to spawn. Other accounts: mauve, violet, reddish, pink, yellowish, "purple-blue"; colour also follows food | V Gershwin; V MarLIN, Naturalis |
| Under each gonad | A round subgenital pit opening on the underside: the dark hole seen inside each ring | V Naturalis, Dawson |
| Canals leaving the stomach | **16: 4 perradial and 4 interradial, branched; 8 adradial, straight and unbranched.** Old large animals: 5 to 7 canals from each gonad (20 to 28 in all); *A. labiata* 9 to 15 from each | V MarLIN, Song 2023, Gershwin (Naturalis' "16 adradial" disagrees; I take the other three) |
| Branching | Young: each branched canal is a three-pronged fork. With growth new canals sprout **from the ring canal inward** and join the youngest neighbour (80 % of cases), about 4, then 8, then more: a tree, with loops in old animals. Never quite regular | V Song 2023 |
| Canal ends at the rim | **About 105 to 115 round the bell (25 to 30 a quarter); about 70 at 0.6 to 0.7 R; about 97 at 0.78 R.** Counted by program on one face-on aquarium animal | V, Commons "Aurelia aurita Moon Jellyfish 0099 02" |
| Ring canal | One, all round the rim; every canal ends in it | V Song, MarLIN |
| Margin | 8 broad lobes, "shallowly, almost imperceptibly, cleft"; *A. labiata* 16 scallops (a second notch between each pair). 8 rhopalia, one in each notch, on the perradial and interradial lines | V Naturalis, Gershwin |
| Marginal tentacles | **A few hundred to more than 1,000**, thread-like, hollow, set almost at the edge. Length 1 to 5 cm (R, one search extract). In two real tank photos the fringe reaches only 0.02 to 0.05 W | V Naturalis; V photos |
| Oral arms: length | **About the bell's radius**: "as long as umbrella radius", "slightly shorter than the radius", 4r/5 to 9r/10 in the common aquarium kind, up to 5r/4 in others; "about one-half the bell diameter". *A. labiata*: a third of the diameter. Held out sideways when young, hanging when older | V Naturalis, MarLIN, Dawson, Gershwin |
| Oral arms: build | Four, unbranched, tapered, **V-shaped in section**: a thick firm midrib with a groove along it, and two thin folded lips, "much-crenulated", edged with tentacle-like processes about 2 mm long. On a real close-up the lip's edge is a bright crimped line with a fuzz of fine fingers; the flat is faint and milky | V Naturalis, MarLIN; V Commons "Circuits and Lace" |
| Manubrium | *A. aurita*: none to speak of, the four arms meet at the mouth. *A. labiata*: fleshy, a third of the bell's diameter wide, 17 to 37 % of it long | V Gershwin |
| Gel's clearness | Jelly of hydromedusae lets 66 % of light at 480 nm through, of comb jellies 41 %; clearer towards red, by 0.17 % of that a nanometre on average, so **it scatters violet and blue most**. I found no moon jelly in its text | V Johnsen and Widder 1998 |

A real arm hangs about 0.25 to 0.3 W below the rim of a contracted bell (V, same side view).

## 3 The target picture, measured

Teal water has been taken away from each value (its own light = pixel - nearby water), so the figures say what the animal adds on black. Scripts: scratch `jl/m1.py` to `m4.py` (gone after cleanup; the numbers below are the record).

**Shape (V)**
- Bell 340 px wide, crown at the top. The margin is an ellipse 300 by 93 px: seen from about 18 degrees below. **Height about 0.53 W** (a contracted bell; real, see §2). The rim is turned in: the margin's diameter is 0.88 W and the widest girth sits 0.16 W above it.
- Gel (outer skin to the inner bowl): 0.10 W at the crown, 0.076 W at the flank, nothing at the rim.
- Gonads: four loops, each 0.17 to 0.18 W across (0.35 R), band 0.024 W thick; the group reaches 0.49 R from the axis. Open towards the middle by roughly a quarter to a third of a turn (G, by eye).
- Margin line: 2 to 3 px thick (under 0.01 W), beaded, with 4 cusps in view, which fits 8 lobes.
- Lines on the inner bowl: 16 to 20 counted across a visible quarter (the middle is hidden), 5 to 7 px apart (1.5 to 2 % of W), bunching to 4 px where the sheet turns edge-on: **about 80 to 100 round the bell** (G from the count). Unbranched.
- Fringe: 24 to 29 hairs a quarter, 4 px apart (1.2 % of W): 120 to 140 round the rim, which is all a picture this small can show. Each about 1 px (0.3 % of W). **Length 0.13 to 0.16 W below the near rim, up to 0.24 W where it streams at the sides.** They hang, curve outward and cross.
- Arms: **0.85 to 0.95 W long from the mouth (1.7 to 1.9 R), hanging 0.67 W below the near rim.** Each is a ribbon 0.13 to 0.18 W wide with a smooth middle and a line along it, and a frilled band 0.035 to 0.05 W wide on both edges. Frill pitch about 0.03 W with folds of about 0.1 W over it; depth about half the pitch (G, by eye). They widen in the lower third, then end in a point.

**Light (V).** Linear; "x" is against the dome's gel over the crown.

| Part | Own light (R, G, B) | Y | x | Shown on black | R/B |
|---|---|---|---|---|---|
| Water (its median; on black this is 0) | (.001, .032, .063) | .027 | | | |
| Fringe hair | (.03, .07, .10) | .066 | 0.20 | (44, 77, 90) | .25 |
| Arm, faintest quarter | (.04, .13, .19) | .113 | 0.34 | (56, 100, 119) | .22 |
| Between the canal lines | (.09, .17, .22) | .155 | 0.46 | (86, 114, 130) | .42 |
| Dome gel, thin flank | (.07, .20, .27) | .179 | 0.53 | (77, 124, 143) | .27 |
| Arm, flat (median) | (.13, .24, .31) | .223 | 0.67 | (101, 135, 150) | .42 |
| **Dome gel over the crown** | (.23, .35, .43) | .334 | 1.00 | (133, 161, 175) | .55 |
| Canal line | (.34, .42, .48) | .407 | 1.22 | (157, 173, 185) | .70 |
| Silhouette edge, dim side / lit side | (.36, .52, .68) / (.59, .78, .88) | .50 / .75 | 1.5 / 2.2 | (162, 191, 215) / (201, 229, 241) | .53 / .67 |
| Margin line, dim side / lit side | (.54, .57, .61) / (.84, .76, .76) | .57 / .78 | 1.7 / 2.3 | (194, 199, 204) / (237, 226, 226) | .89 / 1.1 |
| Gonad | (.81, .61, .52) | .642 | 1.9 | (232, 204, 191) | 1.56 |
| Arm, folded edge (brightest 3 %) | (.74, .87, .95) | .849 | 2.5 | (223, 240, 249) | .78 |

- **Inward from the silhouette** (Y with water, median over the top of the dome, px 0 to 20): .69 .76 .66 .63 .59 .56 .55 .52 .50 .49 .46 .44 .42 .41 .41 .39 .37 .35 .35 .35 .34. A crisp line 1 to 2 px wide, then a fall to the plateau over 16 px (5 % of W). Peak to plateau 2.2 to 1.
- One side of the animal is lit about 1.5 times the other (edges .50 against .75, margin .57 against .78).
- A single arm sheet is nearly nothing (.02 to .11) and a fold of it is the brightest thing in the picture: 8 to 1 and more.
- Animal pixels: middle value .27, 95th hundredth .73, 99th .87. Colour strength (1 - least / most channel) .62.

**Ours, same readings (V):** animal pixels' middle value .065, 95th .74, 99th .97: a long dim tail and a burnt top, nothing between. 3.9 % of animal pixels at 250 or more (1.1 % pure white). Colour strength .93; mean R/B .33, G/B .42. The face of the bell is white and the gel outside it a flat blue. Canals: the shader's own comment says sixteen, each forking once, so 32 at the rim (V, `jellies_light.hlsl`; not counted in a picture).

**In our grade's terms (G).** The grade shows (1 - exp(-1.25 v))^(1/2.1). The target's parts would be these v before it: hair .06, faint arm .11, flank .17, arm flat .22, crown gel .35, canal line .45, edges .6 to 1.15, margin .7 to 1.3, gonad .9, fold 1.6.

## 4 A real animal under a blue lamp, measured (V)

Commons "Aurelia aurita Moon Jellyfish 0099 02" (ImagePerson, CC BY 4.0, Toronto): face-on, blue light, black water. Our case, in life.
- Water .006 to .008. Bell face between canals .065 to .08: the **dimmest** part of the animal. Canal lines 1.35 to 1.6 times that. Arm 2.9, arm's edge 5, margin line 4.7 to 5.6, gonad band 5.3 and clipping.
- From the middle out: .2 to .4 over the stomach, gonads and arms (to 0.45 R); .08 from 0.55 to 0.8 R; rising to .17 at 0.92 R; then the line.
- **One hue throughout:** R/B .00 to .01 everywhere. The gonads are brighter, not another colour.
- Side view, Commons "Aurelia aurita (auge24eu)" (A. Augstein, CC BY 3.0): in a strong blue flood the dome is evenly milky (.40 to .54, edge .46 to .49), the margin 1.7 times it, the arms 6 times dimmer (.07). The camera's blue is clipped, so these are squeezed. This is nearer our picture than the target.
- Young animals on black (Commons "Setting Sail", "Flying Saucers", incidencematrix, CC BY 2.0): the dome is clear with a brighter edge and covered in fine even dots (stinging-cell warts); few canals. Not adults.

## 5 How the look is made

**Clear gel**

| Technique | Source | What it gives | Cost |
|---|---|---|---|
| **Optical depth, then 1 - exp.** path = thickness(u) / max(facing, 0.24); opacity = 0.40 x (1 - exp(-1.7 x path)) + 0.08, held between 0.025 and 0.62; colour runs from deep blue to pale (.60, .78, .89) with the same quantity | Pelagic, `src/scene/materials/JellyTissue.js`, MIT (V, read) | Faint face, brighter edge, a ceiling that is the tissue's own pale colour. Its comment: "Recover the old blue/violet personality in the approved tissue, not in concentric additive shells" | One exp a pixel. One draw, no extra buffer |
| Glass material, drawn inside first | aurelia, `medusaBellGeometry.js`, MIT (V, read): physical material, transmission 0.7, roughness 0.4, bell opacity 0.4 to 0.8 by pattern, arms up to 0.5, tentacles about 0.2; inner sheet render order 20, outer 23 | Reflections give the glassy read | Needs an order within the animal and an environment to reflect |
| **Emission with absorption** | Max 1995, "Optical models for direct volume rendering" (R: the paper did not load; this is its standard result). Light along a ray = behind x T + C x (1 - T), T = exp(-depth). Emission alone is the limit of small depth and grows without bound | Why additive burns where sheets pile up, and the cure: the sum can only approach C | None beyond the blend |
| Thickness by adding back faces' distance and taking away front faces' | G. James, "Rendering Objects as Thick Volumes", ShaderX2, and NVIDIA's slides: "the difference of the sums is the total thickness", then "samples color ramp, converts thickness to color" (V search extract; chapter not read) | The true way through the gel for any shape, in any order. **`jellies_light.hlsl` already does this** (`Gel`, `Front`) | Already paid |
| Coverage exact, colour averaged, any order | McGuire and Bavoil 2013, weighted blended OIT (V, author's page): one buffer adds colour x alpha, a second multiplies by (1 - alpha) | For sheets of unlike colour. Tuned for alpha 0.2 to 0.9 | Two render targets and a full-screen pass |
| Engine blend "AlphaComposite": result = source + behind x (1 - source opacity) | Epic's blend-mode page (R: the formula from its Chinese copy; English copy says it helps "saturation and visibility in bright scenes compared with Additive") | With every sheet the same colour this is order-free and saturating by itself | As additive. Known fault UE-254066: with the engine's OIT on it blends as Translucent |

- **Why a thin shell is bright at its edge.** A sheet of thickness t crossed at angle a is t / cos a deep. On a ball that is 5 times the face-on depth only in the outer 2 % of the radius, so it draws a line about 1 % of W wide: the target's crisp edge (V, arithmetic). The broad fall behind it (5 % of W) is gel. **Solid gel alone gets darker at the very edge**, since the way through a lens goes to nothing there; so the edge line must come from the skin, not the gel (V, geometry).
- **A fit to the target's edge (G):** skin depth about 0.1 to 0.2 face-on, over cos, capped at about 8; gel by the way through it, about 0.4 at the crown; both through 1 - exp. That gives face .33, edge .7 to .8.
- **For us (G).** Keep adding (no sorting, swimming untouched). Let the sheets add depth, not finished colour; in the grade turn depth into light by 1 - exp and into colour by a ramp from the lamp's hue (thin) to pale (dense), with a ceiling near .85 so only the margin and fold lines reach the top. Today the grade's own 1 - exp works on each colour channel, which is what turns cobalt to white. A second quantity is needed if anything is to differ in hue.

**Fine regular lines (canals)**
- Draw them by formula and **filter them by the pixel's footprint**: the average of the pattern over `fwidth`, in closed form (V, Quilez, "filterable procedurals", with code for a grid). Near: crisp lines. Far: their mean, with no shimmer. One expression, no extra samples. Our shaders may use `fwidth`.
- Pelagic's canals: cos(angle x 16)^7, plus a map of branches cos(8a)^22 and cos(16a + 23v)^32 with mip levels (V). Too few and too even for a moon jelly; the pattern to copy is §2's: 16 roots, forks, about 110 ends, sprouting inward from the rim, each a little off.

**Frilled ribbons**
- More length at the edge than along the middle, so it must ruffle (`jellies-mesh-prior-art.md` §1.7, `jellies-deformation.md` §3). The amount: a sine ruffle of half-height A and length L makes the edge (pi A / L)^2 longer; at A = 0.15 L that is 22 %, and three sizes of ruffle together about 1.8 times (V, arithmetic; agrees with the "twice" already noted).
- The target's frill is deeper than that: depth about half its pitch, a band 0.035 to 0.05 W wide on a 0.13 to 0.18 W ribbon (G, by eye).
- The real arm is not a flat ribbon but a V: midrib with a groove, two lips. The lip's edge reads as a bright crimped line because it is a sheet seen edge-on, with 2 mm fingers along it (V, photo). So a frill's brightness should come from the same depth rule as the bell, not from a painted hem.
- Why ours pile to white: a fold stacks 3 to 6 sheets, each already lifted edge-on by up to 3.8 times (bell) or 4.5 (arms), and the sum has no ceiling before the grade (V, `jellies_light.hlsl` read; G, count of sheets).

**Hair-fine fringes**
- **Never let a hair go under a pixel: hold its width at one pixel and dim it by true width / drawn width** (R: Persson, "Phone-wire AA", SIGGRAPH 2012 and GPU Pro 5; his site refused this session, so from memory of the published demo). Cost: a few lines in the vertex shader. The slides say multisampling alone "helps but not that much".
- Where hairs are closer than about 2 pixels, draw their mean as a faint sheet (the same footprint rule as the canals) (G).
- The target's hairs are dim: a fifth of the crown's gel, a tenth of the edge. Ours read as fat streaks partly because they are too bright (V target; G ours).
- Our scene smooths within each frame only (`r.AntiAliasingMethod 1`), so nothing hides a crawling sub-pixel line: the one-pixel rule carries all of it (V, `jellies.md`).

## 6 Under black light: what is true

- **The lamp.** Black-light tubes peak at 365 to 370 nm (one phosphor 350) and leak visible violet from the mercury line at 404 nm: "a dim violet glow" (V, Wikipedia "Blacklight"). Cameras show that violet as blue.
- **What a moon jelly does with it.** It scatters it. The gel scatters short wavelengths most (V, Johnsen and Widder), and under a blue lamp a real animal is the lamp's hue all over (V, §4). Denser tissue (gonads, margin, lips, canals) scatters more and is brighter.
- **Does anything fluoresce?** Not shown. No green fluorescence in moon jelly ephyrae (R, Kubota 2011, search extract). Oregon Coast Aquarium says only "Moon jellies glow under black light" (V, one line, no detail). A 2023 study found some fluorescence in polyps, ephyrae and larvae, peaks not given in what I could read (R, PubMed 37683432). Collagen, which the gel is made of, glows faint blue under UV-A in general (R, from memory: about 330 to 370 nm in, 400 to 450 out; the pages refused).
- **So, pale and still true (G):** thin tissue in the lamp's hue; dense tissue paler, towards a cool white. That is both what a camera does to a bright violet and what a faint broad blue glow of the tissue would add; it is the target's own behaviour (thin R/B .25, dense .8). One hue family, no second colour.
- **Peach gonads are not true to a black-light tank.** They are the white-light colour of a female's gonads (V, Gershwin). Under one lamp they would be the same hue, 5 times the bell's face. If the picture's warmth is wanted, it is a choice against the physics, and the owner has said colour must not distract. A mild version: let only the densest tissue lean a little warm of the pale white.

## 7 Not found

- A measured thickness curve of the bell from crown to rim. Dawson measured it at fifths of the radius; the values are in a supplement I could not get. The target gives 0.10 W at the crown and 0.076 W at the flank.
- The width of an oral arm, and of a tentacle, as numbers. Dawson measured arm width at half length (supplement again). The target gives 0.13 to 0.18 W for the arm; tentacle width I have only as "under 0.3 % of W" from the picture.
- A count of marginal tentacles against bell size; only "a few hundred to more than 1,000".
- Any spectrum, or filtered photograph, of an adult moon jelly under UV. Whether its gel, gonads or gut contents fluoresce is **not known**.
- Gonad colour by food, beyond the general statement that colour follows diet.
- How much of the target's look is lens blur and grading; and who made it. My reading is that it is computer-made.
- Texts I could not open: Max 1995, Persson's slides, McGuire and Bavoil's paper itself, Liang and Mahadevan on rippled leaf edges, the collagen paper, Kubota's note.
- I did not run anything in Unreal, and did not look at our meshes.

## Sources

- Gershwin 2001, Biol. Bull. 201: 104-119, archive.org/download/biostor-11072/biostor-11072.pdf (V)
- Dawson 2003, Marine Biology 143: 369-379, thescyphozoan.ucmerced.edu/tsPDF/Dawson_2003.pdf (V)
- Song et al. 2023, Frontiers in Physics 10: 966327, frontiersin.org/articles/10.3389/fphy.2022.966327/full (V)
- MarLIN, marlin.ac.uk/species/detail/2089; Naturalis, ns-zooplankton.linnaeus.naturalis.nl, taxon 131594 (V)
- Johnsen and Widder 1998, Biol. Bull. 195: 337-348, archive.org/download/biostor-10903/biostor-10903.pdf (V)
- Commons, looked at and measured, none copied into the repo: File:Aurelia_aurita_Moon_Jellyfish_0099_02.jpg (CC BY 4.0); File:Aurelia aurita (auge24eu).jpg (CC BY 3.0); File:Circuits and Lace (22270230889).jpg, File:Setting Sail (22467985171).jpg, File:Flying Saucers (21834340974).jpg (CC BY 2.0)
- Pelagic, github.com/Denoax/pelagic-jellyfish-webgl (MIT); aurelia, github.com/holtsetio/aurelia (MIT) (V)
- Quilez, iquilezles.org/articles/filterableprocedurals/ (V)
- McGuire, casual-effects.blogspot.com/2014/03/weighted-blended-order-independent.html (V); paper jcgt.org/published/0002/02/09/
- James, NVIDIA slides, nvidia.com/docs/IO/8230/D3DTutorial_EffectsNV.pdf (search extract)
- Epic, dev.epicgames.com/documentation/unreal-engine/material-blend-modes-in-unreal-engine; issues.unrealengine.com/issue/UE-254066 (search extract)
- Wikipedia "Blacklight" (V); Oregon Coast Aquarium, aquarium.org/animals/moon-jelly/ (V)
- Kubota 2011, Kuroshio Biosphere 7, repository.kulib.kyoto-u.ac.jp/dspace/handle/2433/179226 (search extract)
