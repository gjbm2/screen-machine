# The jellyfish mesh: what exists, and what we build from

23 Dec 2026. **V** = I opened it, ran it or measured it. **R** = reported second hand. **G** = guess or my design choice. Links and licences only: nothing downloaded is in the repo.

## 1 Conclusions

1. **Build our own mesh, on the layout of one free model.** The model is "Crystal Jellyfish (Leptomedusae)" by *n-* on Sketchfab (CC BY). It is our animal, and drawn as pure added light it already looks like one (V, §3). Copy its parts list, not its mesh: it is hand-painted, coarse, and driven by 78 bones in a fixed loop.
2. **A jelly is separate sheets, not one body.** An outer dome, an inner sheet that carries all the drawing, a stomach, a rim line and strands. Models built that way glow correctly; solid "sculpted" ones show their polygon edges (V, §3).
3. **Hero: crystal jelly (*Aequorea*).** Boston's own photo of it gives the shape we must hit (V, §4). **Second: moon jelly (*Aurelia*)**, because it is the same bell with a different drawing and four frilled arms. The glow note prefers a flower hat jelly as an occasional visitor: a free CC BY model shows how to lay one out (§2).
4. **The bell needs a cage of 8 rings by 16 spokes, smoothed by a spline.** Measured: worst error 0.9 % of the bell's width with the rim closing by a third and buckled; straight interpolation is twice as bad (V, §6).
5. **The rim must not stay round.** In the photo it folds inward in two places. A bell that only grows and shrinks will look like an animation. This is the detail most prior work misses (V, photo; the judgement is G).
6. **Fine lines are drawn by formula in the material, not by geometry or by picture:** the spokes, the broken green ring, the branching canals. A formula can stay sharp near the glass and fade evenly far away (G).
7. **Frills come from an edge that is longer than its root.** In particulate-medusae the free edge of each arm is 2.4 times as long as the inner edge, so it has to fold (V, code). Pelagic has the same look as a short formula, under MIT, which suits us better (V, code).
8. **Budget: about 15,000 triangles for a near animal, 5,000 middle, 1,600 far;** 55 animals come to about 0.2 million (V, arithmetic). The cost to watch is overlapping glow, not triangles (G).
9. **Proved here on the processor only:** a 100-line generator made both species from one 8 x 16 cage, and the crystal jelly seen from below reads as the animal in Boston's photo (V, §7). **Not proved: anything in Unreal, and any motion.**

## 2 What exists

Swept: GitHub (18 searches), Sketchfab's search (31 terms, 280 free models listed, 40 pictures looked at), Zenodo, Dryad, Figshare, MorphoSource, Smithsonian 3D (V). NIH 3D's search did not answer.

**Code that runs, with source**

| Source | Licence | What is inside (all V, read in the code) | Use |
|---|---|---|---|
| **rand-monster/jellyfish**, github.com/rand-monster/jellyfish | MIT | Simulated shell of two layers, 16 rings x 32 spokes; drawn as 33 x 64 per layer by a **Catmull-Rom spline over the 4 x 4 nearest nodes, in the vertex shader**, with exact normals; a band joins the layers at the rim. Muscle: 20 % of the beat closing, wave from crown to rim. Gel 0.09 at the crown on a 1.4-wide bell | **Copy the cage-to-surface method.** Its look is soft and hazy (V, its picture) |
| **Pelagic**, github.com/Denoax/pelagic-jellyfish-webgl | MIT code, CC BY media | Built on aurelia (below). `anatomy/mantle.js`, 57 lines: rim effects grow as t^5; **`membraneSection`: pleats plus edge flutter around a simulated spine**; three levels of detail that share one state; additive glow on many parts | **Copy the arm formula and the detail levels.** Dark water, glowing blue animals: the closest picture to the brief (V, frames of its film). Bells too glassy, tentacles like string |
| **aurelia**, github.com/holtsetio/aurelia | MIT | Bell a contracting hemisphere on an icosphere of 40 divisions, so no pinch at the crown; phase lags towards the rim; **last band of the bell is a simulated cloth, 200 x 8**; 4 arms of 5 x 35 points; 20 tentacles of 20 points, 6-sided tubes; each drawn vertex is the average of 4 points | Soft rim done well. Spokes are a formula in the material |
| **particulate-medusae**, github.com/milcktoast/particulate-medusae | Artistic 2.0 | 20 ribs x 36 points held by minimum and maximum lengths; 3 groups of 36 tentacles, up to 120 long; 12 arms in 3 groups, inner edge step 1, outer edge step 2.4 | Idea only: frills from excess length |
| **Chrysaora**, github.com/arodic/Chrysaora; older **jellyfish**, github.com/arodic/jellyfish | none stated; MIT | Painted bell picture, moving light pattern, bright edge | Superseded |
| Blender nodes: github.com/diasMariana/jellyfish-blender-model | MIT | Looked at its film: crumpled bell, tangled arms, straight tentacles | No |
| Houdini course: github.com/CIS-566-Fall-2023/hw02-jellyfish; SideFX "Jellyfish Project", sidefx.com/tutorials/jellyfish-project | course text; tutorial | Bell = a curve bent and spun; canals = shortest paths over the surface; arms = swept strips then cloth (V, course text; R, SideFX) | Same recipe as ours. No scene file in either |
| "Luminescence", shadertoy.com/view/4sXBRn, by BigWings | not checked | Credited by aurelia; the site refuses scripts, so not opened | - |

**Meshes, free**

| Source | Licence | Size and build (V unless marked) | Verdict |
|---|---|---|---|
| **Crystal Jellyfish**, sketchfab.com/3d-models/38ac0d91213d447eb3366f615298ce8f | CC BY | 10,392 faces in 3 sheets: dome 928, ribbed inner sheet 4,608, tentacles 4,852. 78 bones, one loop. Open sheets, not watertight. Height 0.41 of width; walls 0.18 of width apart at the crown, 0 at the rim | **Best. Copy its layout** |
| **Jellyfish_002**, .../5837cbfa2930455184234f772735d913 | CC BY | 31,232 faces, no rig. Many rounded ribs that stop short of the rim, ring stomach, frilled mouth, about 60 looping tentacles | Second look at the same animal: best stomach and mouth |
| **Simple Moon Jellyfish**, .../3d911c511f2744ec9bfb99d46d2d6e14 | CC BY | 5,484 faces in **8 sheets**: dome, inner wall, canals, stomach, gonads, arms, arm frills, fringe. 206 bones | Best parts list for the second species. The branching canals are one picture |
| **Flower Hat Jellyfish**, .../412cb3ad7b51430aa479b5bbae372fdc | CC BY | 15,236 faces: 82 short tentacles standing on the dome, 16 round the rim, 53 bones | Layout for the visitor |
| Simple Spotted Jellyfish, .../d5006697ad3c4bc1ac814110cde19af2 | CC BY | 10,352 faces, 165 bones | Solid arms; facets show under added light |
| Jellyfish_001 (d89af687...), Cozy (4db370f8...), Prins (3cfe9d40...), Liriope (6649338c...) | CC BY | 4,448 to 156,782 faces | Cozy is sculpted in 60 pieces with badly joined edges. None beats the above |
| MBARI laser scans of **living** animals: Alatina (2427587e...), Solmissus (5af0277a...) | CC BY-NC-SA | Alatina 150,970 faces, over 1,300 pieces, 11,600 open edges | Real surfaces, but rough shells of other animals. Shape reference only |
| Blaschka glass moon jelly, CT scan: zenodo.org/records/10337530 | CC BY-NC-SA | 733,816 faces, 54 MB | Glass, not flesh. No |

- **No scan of a living or preserved Aequorea, Aurelia, Chrysaora, Pelagia, Mastigias or Phyllorhiza was found.** MorphoSource's public search returned 0 for seven names, 1 for "Cnidaria", and that one is a wrong match (V). Micro-CT papers exist for *Rhizostoma* and *Cotylorhiza* canals, without meshes that I found (R).
- **Paid, as yardsticks, not opened (R):** Chrysaora fuscescens for Maya, TurboSquid 2530836, $289; moon jelly, CGTrader, $29.90; a Blender generator, blendermarket.com/products/proceduraljellyfish. None needed.
- **Film (R):** Pixar's word for the *Finding Nemo* jellyfish is "transblurrency", see-through that also blurs what is behind. In black water there is nothing behind to blur, so we lose nothing.
- **The Sketchfab key is not on this PC** (`.env` has no `SKETCHFAB_API_TOKEN`). I used Allen AI's Objaverse, huggingface.co/datasets/allenai/objaverse, which gives out the same models under the same ids and licences without an account.

## 3 Which hold up when brightness adds

Method (V): points spread evenly by area over each posed model, weighted by its painted opacity, summed along the view. That is what additive drawing of thin glowing skin gives.
- **Crystal and moon: excellent.** Dome a faint edge, ribs and canals bright, tentacles a soft curtain. The layers can all be read, and nothing needs sorting.
- **Flower hat: very good,** the coloured tips carry it. **Liriope: good.**
- **Spotted jelly and Jellyfish_001: poor.** Every fold and flat facet of the thick arms becomes a bright line.
- Lesson: few, smooth, open sheets; no closed tubes for thin things; no second hidden wall.

## 4 What the real animal looks like (V)

Boston's photo, `neaq_CrystalJellies-16.png` from neaq.org (all rights reserved: look, never copy):
- **A thick, smooth, faint dome,** deepest at the crown: 0.19 of the width there, nothing at the rim. No markings on it at all.
- **The inner sheet is a separate, deeper bowl.** All the detail is on it: soft violet ribs with gaps between, crowding into a bright band where the sheet turns edge-on.
- **The stomach** is a wide pale disc at the bottom of that bowl, with ribs starting at its edge.
- **The rim is a broken green line,** about 20 uneven dashes along the near half, gaps where tentacles attach.
- **The rim is not a circle.** It has two sharp inward folds.
- **Tentacles** are hair-fine, few in view, curling, some knotted. Not a regular curtain.

## 5 Anatomy, in numbers

Main source: A. G. Mayer, *Medusae of the World*, 1910, public domain, archive.org/details/medusaeofworld02mayo and medusaeofworld03mayo (V, text read). Shares are of bell width.

| | Bell | Inside | Rim | Hangs down |
|---|---|---|---|---|
| ***Aequorea*** | 5 to 10 cm in Puget Sound (V, Mills), related ones 7 to 40 cm. Height 0.14 to 0.33; contracted deeper | Stomach 0.33 wide, up to 0.67. **60 to 100 unbranched canals** in *A. victoria*, 60 to 200 in relatives; gonads run along them; frilled mouth, short and wide | Narrow velum. Green protein only here (V, Mills; Haddock 2001, PMC58698) | **50 to 150 tentacles**, from half a width to very long, not all the same length |
| ***Aurelia*** | 14 to 25 cm, height about 0.36. Flatter than a half ball open, a half ball closed. Thick at centre, thin at edge | 4 horseshoe gonads, each about a third of the bell's radius; branching, rejoining canals | 8 broad lobes, 8 notches | **4 arms as long as the radius,** frilled at both edges, broad at the root; fringe of very many short tentacles set just above the edge |
| ***Pelagia*** | 5 cm wide, 4 high; a little narrower at the rim than above it; warts in radiating lines | 16 pouches, 4 folded gonads | 16 lappets, 8 sense organs | 8 tentacles, about 2 widths at rest; 4 arms 1.3 widths, up to 3 bell heights |
| ***Chrysaora*** | Nearly a half ball; 17 to 19 cm; one 3 cm kind is 0.25 to 0.3 thick | 16 pouches | 32 lappets and 24 tentacles, or 48 and 40 (V, PMC5642265) | Arms: `jellies.md` |
| ***Mastigias*** | Oval pale spots | 8 straight canals, ring canal, fine net outside it | 80 lappets | 8 stiff arms as long as the radius, each ending in a club up to one width long |
| ***Phyllorhiza*** | Up to 50 cm; **gel 0.1 thick**; flatter than a half ball; whitish spots | As Mastigias | 112 lappets, some joined in pairs | 8 three-leaved arms, 0.67 of width, with filaments |

I found no measured crown-to-rim thickness curve for any of them. The photo gives 0.19 at the crown for *Aequorea*. For *Aurelia* take 0.12 to 0.14 (G).

## 6 The mesh to build

**The cage.** 8 rings x 16 spokes on the outer wall plus the crown point. Bunch the rings towards the rim: arc share u = 1 - (1 - k/8)^2, k = 1 to 8. The inner wall is the outer wall minus thickness along the normal, **thickness = 0.20 (1 - u^2)^0.9** of the width (0.13 for the moon jelly), so it needs no points of its own.

| Cage (rim closing by a third, buckled) | Typical error | Worst, spline | Worst, straight |
|---|---|---|---|
| 6 x 12 | 0.42 % | 1.82 % | 2.61 % |
| **8 x 16** | **0.18 %** | **0.89 %** | 1.77 % |
| 10 x 16 | 0.17 % | 0.77 % | 1.60 % |
| 12 x 24 | 0.07 % | 0.28 % | 1.02 % |

(V, `cage2.py`, share of width. With evenly spaced rings 8 x 16 is a third worse.) Sent as four 16-bit numbers a point it is about 1 KB an animal, 55 KB a tick for 55, 3.3 MB/s at 60 Hz (V, arithmetic). The shader keeps this tick's and the last tick's.

**What drives it.** The ring curves of `jellies-motion.md`, plus slow sideways waves of 2, 3 and 5 lobes round the rim growing as u^5, strongest while it closes. The simulation may replace the curves later without touching the mesh.

**Parts, near / middle / far (triangles; G)**

| Part | Near | Middle | Far | How |
|---|---|---|---|---|
| Dome | 3,072 (24 x 64) | 1,024 | 384 | One outer sheet, front faces only. Brightness = thickness(u) / max(facing, 0.35), so it looks solid rather than like a bubble |
| Inner sheet | 6,144 (32 x 96) | 2,048 | 768 | Both sides. Carries spokes, stomach, canals. 1 / facing gives the bright turned edge for free; cap it at about 4 |
| Stomach, mouth, velum | 1,920 | 384 | 0 | A short frilled skirt at the stomach's edge; velum a narrow, very faint inward ring |
| Rim | 384 | 192 | 96 | Ribbon that turns to the eye, 0.012 wide, never thinner than one pixel |
| Tentacles | 3,456 (72 x 24) | 1,152 (48 x 12) | 384 (24 x 8) | Ribbons that turn to the eye |
| **Crystal jelly** | **14,976** | **4,800** | **1,632** | |
| Moon jelly instead of mouth and long tentacles | 4 arms of 48 x 16 = 6,144, fringe 1,800 | 1,500 | 400 | Arms: simulated spine, Pelagic's pleat formula, frills only near the edge |

5 near, 15 middle, 35 far: 204,000 triangles (V, arithmetic).

**Fine detail**
- **Spokes:** a formula in angle, 60 to 90 an animal, each with its own small shift, width and brightness from its number. Real ones are uneven; mine, evenly spaced, looked machine-made (V).
- **Fade by size:** spokes stand about width / 24 apart at the rim. Below 3 pixels apart, replace them by their average brightness.
- **Dashes:** 45 to 60 (glow note), uneven lengths, gaps at tentacle roots.
- **Canals of the moon jelly:** a small baked map of angle and radius (16 roots, each forking twice), drawn by us.
- **Frills:** two or three ruffle lengths, growing with (distance from spine)^1.6. The edge needs about twice the spine's length.
- **Thin strands:** hold one pixel wide and dim them instead of narrowing further. The usual cure for wires (R: Persson, "Wire Antialiasing", GPU Pro 5).

**In Unreal.** Unlit, additive, no sorting. The upscaler needs movement: an additive material writes none unless **Output Depth and Velocity** is ticked (`bOutputTranslucentVelocity`, `Engine/Public/Materials/Material.h:1120`; V, source). That option also writes depth, so a near bell may cut a hole in one behind it: test this first (G). Compute every vertex twice, now and last tick.

## 7 The prototype, and what is not proved

`proto.py`, `cage2.py`, `emit.py` and the picture `out/proto.jpg` are in `/tmp/claude-1000/s/315004999854/scratchpad/meshart/` until that folder is cleared. All our own code; copy it if wanted.
- **Good (V):** the crystal jelly from below matches the photo's reading: dark dome, ribbed bowl, green broken rim out of round. The moon jelly comes from the same bell.
- **Wrong (V):** dome too bright and too even; spokes too many, too thin, too regular; mouth spiky, not soft; tentacles a comb; gonads crossed instead of four separate horseshoes; rim folds too gentle beside the photo.
- **Not proved:** motion; Unreal's look, speed and upscaling; how additive light bands in our video link in near-black blue; the 0.35 and 4 limits above.

**Order of work (G):** 1. generator writes the three detail levels, with u, angle, part and strand number per vertex; 2. spline from the cage in the vertex shader, still picture against the photo; 3. movement writing tested with two overlapping bells; 4. beat; 5. rim folds; 6. strands; 7. moon jelly.
**Credit if we ship a formula or method:** Pelagic and rand-monster (MIT: keep the notice with the code).
