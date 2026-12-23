# Jellies: how the bell, arms, tentacles and water should move

23 Dec 2026. **V** = opened, run or measured here; **R** = reported second hand; **G** = guess or my choice. Code: `prototypes/jelly-bell/`.

1. **Build the hybrid.** Muscle drives the bell as far as 83 % of the way to the rim; the last 17 % is a thin springy margin that only the water bends. That one choice gives the flared brim, the lag and the wobble, with nothing keyframed.
2. **Hold each meridian as joint angles** (a flat elastic rod), not a net of springs. It cannot stretch, one implicit step cannot blow up, and it is smooth.
3. **Tentacles and arms: chains carried by the water**, pulled to length from the tip up, then from the root down. Frills are made in the shader.
4. **Water: smoothed vortex rings with an exact closed formula.** One is shed per beat, one is held under the bell. The same formula runs in numba and in a shader.
5. **It works as lines and dots.** Filmed, watched and corrected over five rounds: the tentacles drape while the bell opens, are thrown out as it closes, then gather under it, as in real footage.
6. **Cost: 40 animals of 400 strand points took 2.7 ms a step at best, 4.3 ms typically,** on a core shared with a very busy machine (V). 60 would not fit in 3 ms without the savings below.
7. **What makes a jellyfish look dead:** an even sine pulse; a rim driven directly; tentacles that wave by themselves; movement not tied to the beat. The best-known free example does the first two.
8. Not proven: anything in Unreal, the shader cost, frills, steering in a tank, bells touching.

## 1 Prior art, and what to take

| Source | What it does | Take / leave |
|---|---|---|
| Rudolf and Mould 2009, [paper](https://www.scitepress.org/Papers/2009/17924/17924.pdf) (V) | 2D slice of springs in a 50x50 to 100x100 water grid, spun to 3D. Muscle springs shorten on splines, the rim's opening slower. Best at 0.7 Hz for 4 cm. Folds and noise added after | Take: slow opening at the rim, folds from spare tissue. Leave: the grid; steps needed a safety factor of 0.001 |
| [pajama-studio/jellyfish](https://github.com/pajama-studio/jellyfish), MIT (V, read) | The same in full 3D on the GPU: two layers of 16x32 points, 8 substeps, 64x88x64 water, 42,000 specks | **Even this one adds a made-up jet push** (`jetK`): its grid is too coarse for the bell to swim. One animal takes a whole GPU's attention |
| [particulate-medusae](https://github.com/milcktoast/particulate-medusae), Artistic 2.0 (V, read) | Rings and ribs as distance limits with a minimum and a maximum, not one length | **Take the arm trick:** outer edge 2.4 times longer than the inner, so it must frill. Leave: symmetrical sine pulse, pinned in place, no water |
| ProcDef, Ijiri 2009, [paper](https://kenshi84.github.io/procdef/procdef-pg2009.pdf) (V) | A contraction signal travels through the body and bends it locally; 31 jellyfish in 31.6 ms in 2009 | Take: a travelling signal. No water, no passive rim |
| SoftCon, Min 2019, [paper](https://mrl.snu.ac.kr/publications/ProjectSoftCon/SoftCon.pdf), [code](https://github.com/seheemax/SoftCon) Apache 2.0 (V) | Finite elements, muscles, a trained controller. **No jellyfish** (octopus, starfish, stingray, lamprey, cuttlefish) | Take: drag and thrust per surface piece. Far too slow |
| Lazunin and Savchenko, [paper](https://people.cs.uct.ac.za/~Jgain/wp-content/papercite-data/pdf/crumley2012.pdf) (V) | 2D slice, water as particles, stroke found by search for speed against energy | Nothing we need |
| arodic/Chrysaora, [code](https://github.com/arodic/Chrysaora), no licence (V) | Many animals moved by sines of position | Leave: travel has no link to the beat |
| Tan, Turk and Liu 2011/2012 | Soft swimmers, contact control | R only: the page would not open |
| XPBD, [Macklin 2016](https://matthias-research.github.io/pages/publications/XPBD.pdf); [Small Steps 2019](https://matthias-research.github.io/pages/publications/smallsteps.pdf) (V) | Many short steps of one pass beat one step of many passes | The rule to follow if a cage is ever used |
| [Cosserat rods, Kugelstadt 2016](https://animation.rwth-aachen.de/media/papers/2016-SCA-Cosserat-Rods.pdf); [follow the leader, Mueller 2012](https://matthias-research.github.io/pages/publications/FTLHairFur.pdf) (V) | Rods with twist, 50 passes; hair in one pass | Twist is not needed here. One pass from the root alone looks limp: the tail's drag never straightens what is above it |
| Rasmussen 2009, [vortex particles](https://arxiv.org/abs/0910.3242) (abstract, V) | One stroke type makes two rings, one outside the bell and one inside | The two rings in section 4 |

## 2 The mechanisms that read as life

| Mechanism | Evidence | In the prototype |
|---|---|---|
| Rim bends passively | Bending point at **83 %** of the arc in *Aurelia* (V, [Villanueva 2014](https://doi.org/10.1371/journal.pone.0098310)). A robot without the flap made no net headway (V, [Colin 2012](https://doi.org/10.1371/journal.pone.0048909)) | Muscle fades out from 60 to 80 %; the rest is 5 to 8 times thinner |
| Crown closes first, rim is left behind | My reading of nettle footage, below | Rim angle falls from 48 to 32 degrees as the shoulder closes |
| Ring held under the bell pushes it on | 30 % further per beat; the pause is half the cycle in *Aurelia* (V, [Gemmell 2013](https://doi.org/10.1073/pnas.1306983110)). Already moving: 41 % faster, 61 % further per beat than from rest (V, [Gemmell 2021](https://par.nsf.gov/servlets/purl/10293798)) | A forward push in proportion to that ring's strength |
| Uneven closing turns it | Timing between the two sides predicts the turn best; about 7 degrees from nerve delay alone; 66 % of a turn during closing (V, Costello 2024, [text](https://par.nsf.gov/servlets/purl/10502582)). The far side over-extends, with a 34-fold difference in ring strength (V, [Hoover 2021](https://doi.org/10.1073/pnas.2020025118)) | Inside fires first, outside strokes harder: 4.8 to 7.6 degrees a beat |
| Signal goes round the bell | 0.45 to 1 m/s; about 30 ms side to side at 3 to 4 cm (V, [Pallasdies 2019](https://doi.org/10.7554/eLife.50084)) | 0.06 to 0.08 of a beat. Longer on bigger bells (G) |
| Tentacles swept through the rings | Water is drawn through the tentacles into the held ring, then spun through them by the new one (V, [Katija 2011](https://www.whoi.edu/science/AOPE/people/kyoung/Katija_etal_MarEcolProgSer_2011.pdf)) | Falls out of the water, nothing added |
| Arms cost speed | Simulated swimmers slow greatly with arms (V, [Miles and Battista 2019](https://arxiv.org/abs/1908.04202)) | Not modelled: arms do not pull back on the body |

**Best motion reference found:** [nettles on black, 44 s, public domain](https://commons.wikimedia.org/wiki/File:Chrysaora_hysoscella-Compass_jellyfish.ogv). Looked at frame by frame at 6 a second (V):
- About 2.0 s a beat: opens over about 1.2 s, closes in about 0.5 s. Width falls by about a quarter (by eye).
- Closing: the crown domes first, the rim stays out as a brim, and the tentacle roots are thrown out sideways, hook over, then slap in and drape within half a second.
- Fully open it is nearly a flat dish with a crinkled edge.

## 3 The recipe

**Bell.** 16 meridians, 10 pieces each; the unknowns are the joint angles q. For each meridian, twice per update:

    (M + h C + h^2 K) w' = M w + h [ K_rest (q_open - q) + a K_muscle (q_shut - q) + hoop ] - h J' c u,    q += h w'

- J gives each piece's speed square to itself. M is water carried (0.2 per area). C = J' c J + 0.05 K, with c = 0.9 area (|speed| + 0.25), the drag. u is the body's own speed less the water's.
- K_rest = 26 thickness^3 x s + 0.12, s being how far along from crown (0) to rim (1); thickness 1 at the crown, 0.55 at 60 %, 0.2 at 80 %, 0.13 at the rim. K_muscle = 100 s, fading to nothing from 60 to 80 %. Hoop ties each meridian to its neighbours, 0.05 s.
- a = the pull: rises over 0.06 of a beat, held 0.14, let go over 0.14. It reaches the rim 0.15 later and the far side 0.08 later. **Opening is elastic only,** which is why it is slow without being told to be.
- The 10x10 system is solved exactly. Time is in beats and length in radii, so one tuning serves every size.
- **Body:** drag on the pieces, plus jet = 5 Q|Q| / mouth area (Q = volume pressed out; a fifth of that when refilling), plus 0.8 x the held ring. The 5 and 0.8 are **tuned** to give 0.26 diameters a beat and 1.6 to 2.7 cm/s at 16 cm; nettles do under 2 cm/s (V, `jellies.md`).
- **Folds, in the shader:** the edge cannot shrink, so spare length becomes waves: height = (2/n) sqrt(1 - r/r_open) of the radius for n lobes. Use about half of it, n = 16, rising as u^6 toward the rim.
- **Send:** 16 x 11 points per animal (about 0.7 KB as 16-bit numbers). The shader fits a smooth curve both ways, for this tick and the last.

**Why not a cage of XPBD constraints?** It would fit in time only at about 8 x 16 points (G), needs tuned limits to stop it wobbling, and gives no better picture from 2.7 m. Not built, so this is judgement.

**Tentacles (24 of 14 points) and arms (4 of 16).** Each frame:
1. Take on the water's speed: 0.06 s across the strand, 0.12 s along it, sinking 6 mm/s. Use 60 % of a ring's flow, or they balloon and stay out (seen, then fixed).
2. Two passes from the tip up, each neighbour giving half; then one from the root down that sets exact lengths and bends each piece toward the one before (0.7 at the root, fading by 0.6 a point, floor 0.04).
3. Root direction: half the way the rim points, half straight back. A slight curl that turns slowly, different on every strand.
4. Arms also lean toward the body's axis, or they splay like an octopus (seen, then fixed). No strand may rise through the bell (seen, then fixed).
- **Draw in and let out (not built):** multiply each strand's length by 0.3 to 1, fast in (0.5 s), slow out (10 s or more) (G).

**Frills, in the shader (not built).** Torn and growing edges ripple in generations, each 3.2 times shorter than the last, with **height = 0.15 x wavelength** (V, [Sharon 2002](https://blog.espci.fr/benoitroman/files/2018/04/Sharon02.pdf)). Use three generations growing toward the edge, slide them slowly along the arm, and jitter their phase.

## 4 The water

A ring of radius a, strength G, core e, at radius r and height z from its centre:

    A2 = (r+a)^2 + z^2 + e^2      B2 = (r-a)^2 + z^2 + e^2      m = B2 / A2       c = G / (2 pi sqrt(A2))
    along   = c [ K + (a^2 - r^2 - z^2 - e^2) / B2 * E ]
    outward = c z / r [ (r^2 + a^2 + z^2 + e^2) / B2 * E - K ]
    K = 1.3862944 + .1119723 m + .0725296 m^2 - (.5 + .1213478 m + .0288729 m^2) ln m
    E = 1 + .4630151 m + .1077812 m^2 - (.2452727 m + .0412496 m^2) ln m

- This is exact for the smoothed (Rosenhead-Moore) filament that Padilla 2019 uses for [bubble rings](https://marcelpadilla.github.io/Projects/On_Bubble_Rings_and_Ink_Chandeliers/On_Bubble_Rings_and_Ink_Chandeliers.pdf) (V): the smoothing only adds e^2 to the height squared. Checked against a 20,000-step sum at 200 points: error under 0.01 % of top speed (V). K and E are the standard Abramowitz and Stegun fits.
- **Shed ring:** grows at the rim while closing, G = 0.42 x mouth width x jet speed, plus half the speed squared as it goes. The basis is the slug model with Krueger's 2005 correction, [abstract only](https://doi.org/10.1017/S0022112005006853) (R), a third stronger so that it reads. Core 0.26 of the radius. Let go when the bell turns: one ring a beat.
- **Held ring:** opposite spin, two thirds of the rim's radius, grows while opening, fades in 0.9 of a beat, and is wiped out by the next stroke. Up to 13 and 17 cm^2/s for a 16 cm bell. The held one is stronger in real animals too (V, [rhizostome study](https://eprints.whiterose.ac.uk/139522/)).
- **After shedding,** four points of each ring ride their own and nearby rings' water and a circle is fitted back; the core widens and strength fades over about 7 s. 0.2 ms for 40 animals.
- **The moving bell** adds the flow round a ball 0.42 D across, at 0.35 strength, so specks part ahead of it.

**In the shader.** Specks need memory: a position texture (or Niagara) stepped each frame by the sum over live rings, at most 6 x 40, read from a 240 x 3 texture. About 65 operations a pair: 50,000 specks x 240 rings is under 1 billion a frame, a small job for the RTX 4060 (**G, not timed**). Fade each ring to nothing by 5 radii. On our processor one ring at one point takes 4 ns (V): fine for strands, too slow for all the specks.

**Seen in the film:** in a thin lit sheet with a still camera, each stroke makes a clear pair of opposite swirls beside the rim. In a deep cloud the swirl is hard to see. So light a slab about 10 to 15 cm deep, or brighten specks with speed; keep the window still.

## 5 Time and stability (V, one core, load average 25 to 32)

| 40 animals | ms a frame, best |
|---|---|
| Bells and bodies (half of them each frame, drawn half way between) | 1.45 |
| Rings | 0.21 |
| Strands (water refreshed every second frame) | 1.95 |
| Whole step | 2.71 best, 4.33 middle, 7.96 worst twentieth |

- For 60: far animals every fourth frame, 12 tentacles simulated and 12 interpolated in the shader (G: about 2.5 ms).
- First compile takes minutes on this machine. Build it before a restart.
- Abuse: steps four times too long, muscle three times too strong, all one-sided, 1,200 steps: stayed finite, 20 cm/s at most. Strands stretch 0.001 % at most.

## 6 What is wrong or unproven

- **The stroke is too big for a nettle.** The rim closes 39 %; the footage shows about a quarter, and `jellies.md` measured 15 to 18 % on another species. Lower `strength` and retune the jet. Other species need their own open and shut curves.
- Nothing yet stops bells touching, or strands crossing each other. Specks can pass through a bell.
- Nobody but me has watched the films, and I judged them from still frames, not at speed.

**Run:** `check.py [animals]`, `film.py OUT hero|sheet|tank SECONDS`. Films in scratch only: `/tmp/claude-1000/s/315004999854/scratchpad/jelly-deform/film/` (`hero.mp4`, `sheet.mp4`, `tank.mp4`).
`strip.jpg`: top, one animal over two seconds; bottom, the lit sheet.
