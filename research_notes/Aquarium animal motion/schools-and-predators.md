# The school and the hunter

23 Dec 2026. Goes on from `../Aquarium build/animals.md` (section 6) and corrects it.
**V** = read in the paper or code. **R** = reported by an abstract, a search extract or another paper. **G** = guess. **M** = measured here on a scratch numpy prototype (free water: no rock, glass, current or swell; 1-2 seeds unless said). Links are in section 9.
L = body length. Angles in radians unless marked. P = polarisation |mean heading|, 0 to 1. M_rot = |mean rotation about the middle|, 0 to 1. NND = distance to the nearest neighbour.

## 1. What to build

**One rule for every group, set by one length and two dials, plus a four-state machine for danger.**

1. **Steering**: the Gautrais 2012 / Calovi 2014 turning rule in Filella 2018's dimensionless form. The shoals already use a version of it (`streams.py`, `Pass._company`); the hovering clouds do not.
2. **Speed**: Katz 2011. Catch up with those ahead, wait for those behind.
3. **Personal space**: from the ONE nearest fish only (HoPE, StarEscape). Attraction and alignment use 7.
4. **States**: calm, alert, escape, rest (StarEscape 2026), entered by seeing the hunter or by copying a neighbour.
5. **Flight direction**: straight away from the hunter, turned 30 degrees towards its tail (Bartashevich 2024). Flash expansion, vacuole and fountain come out of this one line; none needs its own script.

**The rule that ends tail-first swimming:** every term gives a turn rate, a speed or a pitch. No term moves the body sideways or backwards. Home, neighbours, hunter and station are all "turn towards or away, then swim". Backward and sideways travel through the water is then zero by construction. What is left is water movement carrying the fish (current, swell), which should be common to neighbouring fish. Today's `slip` and `shove` are the opposite of this.

## 2. The rule, ready to type

Per decision, fish i, horizontal plane. d = distance, th = bearing of neighbour off my nose, ph = its heading minus mine. f = 1 + cos(th) (weight on those in front; Calovi says this is what makes milling possible, V).

    ell   the group's length scale, m           In   noise dial          I    alignment dial
    turn* = (v/ell) * [ sum f*min(d/ell,4)*sin(th) / sum f   +   I * sum f*sin(ph) / sum f ]
    noise : heading += In*sqrt(v0/ell)*sqrt(dt)*N(0,1)
    dturn/dt = (clip(turn*, wmax) - turn)/tau_w

This is the published rule with kp = v/ell^2, kv = I/ell, sigma = In*(v*kp)^(1/4). Filella's units are length sqrt(v/kp) and time 1/sqrt(v kp) (V). To change a school's size, change ell. To change its mood, change In and I. Slide the dials over 2-5 s (G) and the group changes by itself.

- Neighbours: 7 nearest for both terms, **plus 4 random fish of the same group for attraction only**. M: with the 4, 90 fusiliers stay within a radius (90th percentile) of about 1.2 m; without them the school falls apart (25 m after 60 s). Published models get this from Voronoi neighbours, which cost more.
- Nearest one: press = clip(1 - d1/(sep*L), 0, 1); turn away from its side, and speed*(1 - 0.5*press*cos(th1)). Prototype gain: 2*press*(v0/L)*sqrt|sin th1|.
- Speed target: v0*pace*(1 + 0.5*clip(A,-0.8,1.2) - 0.5*press*cos(th1) + 0.8*alarm), A = front-weighted mean of clip(d*cos(th)/(4*ell),-1,1), pace = N(1,0.1) fixed per fish. Rise time 0.5 s, fall 0.8 s. The form is Katz's (speed depends on front-back distance, turning on left-right, V). The gains are G, tested M. The fall time matches two sources: glide 0.8 s (burst-and-coast 2025, V) and damping 0.0819 per frame at 15 fps (Herbert-Read 2015, V).
- Height: weak. pitch* = 0.35*clip(0.05*dy/ell - 0.8*press*sign(dy1) + own depth), limit 0.5 rad. dy = mean height of neighbours minus mine. Pairs swim nearly level and pull each other only weakly in height (3D pair model, V). M: gain 0.6 gave a pancake (height s.d. 0.10 m at radius 1.2 m); 0.05 gave 0.25 m at 1.05 m.
- Home (clouds, resting shoals): out = clip(r/R - 0.7, 0, 1.5); turn* += 2.5*out*(v0/ell)*sin(bearing of home). It turns the fish; it never drags it. (G, M: cloud stays in its radius.)
- tau_w = 0.35*sqrt(L/0.2) s (G; the small-fish value in animals.md scaled up).
- Decide a quarter of the fish per tick (15 Hz); escaping fish half per tick. StarEscape uses 50 ms calm, 25 ms alarmed (V).

**Burst and coast.** The 2025 school model (V) fixes the heading during each glide, decides at each kick (kick about 0.1 s, kicks 0.5-1.5 s apart, speed decays with 0.8 s) and attends only to the 1-2 most influential neighbours. Good for anthias, chromis and dascyllus: update `turn*` and noise only at the kick, and send a strong tail beat then and little between. Same dials. Not prototyped here.

### Dials that give each pattern

| pattern | In | I | source |
|---|---|---|---|
| swarm / cloud | 0.8 | 0.5 | V Filella, N=100, no water coupling needed |
| school | 0.5 | 9 | V Filella |
| mill (torus) | 0.3 | 1.5 | V Filella; **did not appear in ours, see below** |
| polarised and circling | 0.2 | 4 | V, only with Filella's hydrodynamic term |

Filella's map: school for I above about 2; mill for I below about 2 and In below about 0.5; else swarm (V).

M, ours, 90 fusiliers of 0.23 m, v 0.55 m/s, ell 0.45 m, means over 45 s:

| In / I | P | M_rot | NND/L | r90 |
|---|---|---|---|---|
| 0.8 / 0.5 | 0.11 | 0.06 | 0.84 | 1.77 m |
| 0.5 / 9 | 0.79-0.82 | 0.14-0.18 | 0.73 | 1.2-1.3 m |
| 0.3 / 9 (height 0.05) | 0.88 | 0.11 | 0.81 | 1.05 m |
| 0.3 / 1.5 | 0.75 | 0.20 | 0.70 | 1.2 m |

**Milling needs a guide in our tank.** With 7 neighbours, personal space and speed control, mills came and went (at most 22% of the time) from every setting tried. The models need about 60 fish or more (Calovi, V) and we have 26 trevally. Real shiners agree: 30 fish mill 3% of the time, 70: 18%, 150: 36%, 300: 45% (Tunstrom, V). So add one weak term for a mill: turn* += g*(v0/ell)*sin(tangent round the group's middle - heading), g = 0.3. M: 26 trevally P 0.20, M_rot 0.87, milling 87% of the time, r90 1.5 m; 90 fusiliers 100%. g = 0.6 gives 100% for trevally. The published dials still set the texture. Direction: draw it at random (no handedness, Tunstrom V).

Natural switching (Tunstrom V): 2.0 changes a minute at 30 fish, 1.4 at 70, 1.2 at 150, 0.8 at 300; longest mill 17 s at 30, 110 s at 70. Mills break when edge fish peel off or a wall squeezes them; they start when the front meets the back.

## 3. The four states

| state | in | does | out |
|---|---|---|---|
| calm | | section 2 | |
| alert | hunter noticed; alarm 0-1, falls with a 4 s time constant (G) | ell and sep x (1 - 0.45*alarm), speed up to x1.8, decide twice as often | alarm fades |
| escape | own trigger, or copied | section 4 | hunter beyond 1.6 x reaction distance and 0.5 s gone |
| rest | after escape | section 2, cannot be set off | 2.5 s (StarEscape 2 s, V) |

- **Alarm changes spacing, not touchiness** (Sosna 2019, V): NND 1.23 L calm to 0.68 L alarmed, floor about 0.3 L. Hence 0.45. Order of events in Magurran and Pitcher 1987 (V, abstract): loose shoals close into one compact school when the predator is seen; a few fish inspect it; the school avoids and skitters while stalked; flash expansion and fountain only at a strike; then scattered fish hide.
- **Own trigger.** Wild reef fish respond to how fast the threat's image grows, and less when many neighbours are in view (Hein 2018, V): p = 1/(1+exp(-D)), D = delta + alpha*S'*exp(-beta*S)*exp(-gamma*N), S = angular size, S' = its rate, N = angular size of neighbours on that side. The fitted numbers are only in the supplement (not obtained). Use instead: reaction distance x (1 + 0.3*cos(angle between its course and the way to me)), so a hunter coming at the fish is noticed earlier than one leaving (form after Hein; gain G).
- **Copying** (Rosenthal 2015, V): link i<-j = 1/(1+exp(-0.302 + 1.421*ln(d_cm) + 0.126*rank)), rank = 1 for the neighbour that looks biggest. Scale d to shiner size: d_cm = 4.5*d/L (G; ln is my reading, check before relying on absolute values). Each escaping neighbour adds a dose for 0.5 s in proportion to its link divided by the sum of my links; memory 1 s; my threshold uniform (Sosna, Poel, V). `spread` multiplies the dose. Latency 0.084 s (V, shimmer model).
- M, one false alarm in the middle of 90 fusiliers, 6 runs: spread 1: 2-8 fish respond; 2: 3-34; 3: 15-77; 5: 47-90. From an edge fish at spread 3: 1-14. Real schools: most alarms stay small, a few run through (Rosenthal, Sosna, Poel, V). **Use spread 1 calm, 3 while a hunter is within 3 reaction distances** (G within that range).

## 4. Escape

    away  = direction from the hunter's body (nearest point of its axis) to me
    aim   = away turned by flee towards the hunter's tail
    turn* = 0.35*turn* + 10*sin(clip(aim - heading, +-1.5))      wmax x3
    speed = top * clip(1.4 - d/(1.6*react), 0.5, 1),   top = clip(hunter speed / 1.85, v0, dash*v0)

Social terms go on acting at 0.35 (G), and that is what brings the school back together.

- **flee**: published best 30 degrees, good from 15 to 30, for a hunter at twice the prey's speed (V). Field: 136 marlin attacks on about 100 sardines; 67 of 104 classed responses were fountains; marlin 3.35 m/s, sardines 1.83 m/s, ratio 1.85 (1.51-2.14); fish swam at 120-160 degrees to the marlin's course (V).
- **The ratio matters more than the angle.** If the fish are faster than the hunter it never passes them and there is no fountain, only a chase. M: with fusiliers bolting at 1.9 m/s from a 1.0 m/s shark, a school hit from the front took 11 s to realign and scattered to 8.6 m. So cap flight at hunter speed/1.85, never below cruise.
- **Slow shark**: it cannot be 1.85 x faster than fusiliers that cruise as fast as it does. Use flee 60 degrees then (G, chosen by test).

M, 90 fusiliers (In 0.3, I 9, NND 0.83 L, r90 1.4 m), hunter straight through the middle, one seed, height gain 0.2 (the attack runs came before 0.05 was chosen):

| hunter | from | flee | swim angle | P low | realigned after it passed the middle | school whole again |
|---|---|---|---|---|---|---|
| dash 2.4 m/s | side | 30 | 105 | 0.25 | 0.5 s | 3.4 s |
| dash 2.4 | behind | 30 | 101 | 0.04 | 4.5 s | 2.4 s |
| dash 2.4 | front | 30 | 86 | 0.05 | 14 s | 2.4 s |
| dash 2.4 | side | 0 | 64 | 0.33 | 9.8 s | 8.1 s |
| dash 2.4 | side | 60 | 147 | 0.14 | 4.6 s | 1.3 s |
| shark 0.8 | side | 30 | 96 | 0.31 | 3.7 s | 15 s |
| shark 0.8 | side | 60 | 138 | 0.05 | 0 s | 3.9 s |
| shark 0.8 | front | 60 | 152 | 0.05 | 4.7 s | 2.5 s |
| shark 0.8 | behind | 60 | 139 | 0.14 | 0.7 s | 5.4 s |

The trend agrees with the field: side attacks recover fastest, front and back attacks break order most (V). At 30 degrees our swim angle is below the field's 120-160; **45 is the sensible start for a dash, 60 for a cruising shark**, both to be tuned by that angle. Fault seen: in frontal passes the closest fish came within 0.04-0.08 m of the shark's axis, that is, through its body. The existing body-to-body push must stay on.

### Which pattern comes from what

| pattern | what makes it |
|---|---|
| flash expansion | fast hunter close to the middle, flee, spread 3. 25% of falcon attacks on starlings (V) |
| vacuole | hunter inside, slower than the ratio. Hole reaches 50-100 cm behind 15 cm trout; prey rarely nearer than 20 cm, 1.3 predator lengths (Handegard, V). For our 1.45 m shark that would be 1.9 m; reaction distance 2.0-2.5 m fits |
| fountain | section 4 with ratio 1.5-2 |
| split and join | off-centre pass, or sharp turn by an edge fish; rejoins through the 4 random mates. Without them it may never |
| compaction, ball | alert only (alarm 1, no escape); add mill g 0.3 for a turning ball (G) |
| hourglass, bend, herd, dive | recorded in herring under killer whales with split, vacuole and fountain: 54 events, one per 3.9 min (R). Hourglass = two lobes with a thin neck: a split that does not finish. No equation found; do not script it |
| agitation wave | section 5 |
| cruising parabola | open, curved front of hunting tuna (Partridge 1983, R; dimensions not obtained). For 26 trevally: slots 1 to 1.5 L apart on z = -0.25*x^2/L (G). A travelling look only |

**Clouds do not fountain; they dive.** When jacks appear "the entire assemblage abruptly closes ranks and dives headlong toward the reef" (Hobson, V). Steps (Hein, V): turn away from the threat's side for 0.2-0.3 s, then steer to shelter: turn = k1(t)*sin(angle to threat) + k2(t)*sin(angle to shelter), gains up to about 10 rad/s. Chromis viridis, 3.3 cm: first response 7.5-12.5 ms, turns 3480-5530 deg/s, 18-33 mm in the first 42 ms (V). At 60 Hz that is one tick to react and 0.5-1 L in the next 2-3 ticks. Alignment falls about 17% within 30 ms and does not come back by 100 ms (Bacchus 2023, V). Time to come out again: **no measurement found**; use 5-20 s, bold fish first, staying lower for a minute (G). Small species stay nearest to cover: C. vanderbilti rarely above 0.5 m, C. ovalis 2-5 m up (V).

## 5. Waves

A dose model gives a slow, patchy wave (M: 0.2-1.2 m/s). Shimmer needs **copying the first neighbour seen to do it** (V, PLoS ONE 2023: reacting only to the predator gives no wave).

    if calm and any of 12 nearest began a manoeuvre 0.084-0.584 s ago: do it too
    manoeuvre: turn +a then -a, a = 20-30 deg over 0.4 s, with a roll of 40-60 deg and back (sizes G; zig-zag form from StarEscape, V)

No displacement worth speaking of, so the school keeps its shape. Weaken the copy with distance from the hunter (R).

M, 90 fusiliers: copying among 7 often stalls because the nearest-7 links break into islands (sizes 5, 33, 90, 90, 90, 90 from 5 starters). Among 12: 52, 77, 90, 90, 90, 90; front 2.5-4.1 m/s, across the school in 0.4-1.0 s. (Tested with full flights as the copied act; the zig-zag itself is not.) Real anchovy under sea lions: 7.45 m/s in schools moving at 0.3 m/s (Gerlotto, R). Wave speed is about neighbour spacing/latency, so ours is right for its spacing. Sulphur mollies repeat waves every 3-4 s for up to 2 min (R); while the hunter circles, start one every 3-4 s from the fish nearest to it.

## 6. The hunters

- **Reef shark, cruising** (nearly always): slow line through or past; schools open and close, no strike. Blacktips do circle inside schools of silversides in the Maldives (R); no distances are published.
- **Trevally** (Caranx melampygus). They may keep company with schooling prey for hours, then suddenly take a vulnerable one; groups charge to scatter and isolate (Hobson, V). Mostly fast midwater attacks, 25-50 a day for 1-2 prey (Sancho, V in part). So per visit: patrol or mill with scare off (reaction 0.3 x), at most one or two charges, usually none.
- **Charge**: lines of up to 5 abreast or in file, 4-5 L apart (trout, V); speed 1.85 x prey flight speed; aim at the nearest, the middle or the most isolated fish (Demsar 2014, V abstract). Dash 1-2 s, pass through, glide out, turn 4-8 s later (G). Never catch. A second charge before the school is whole keeps it broken (V): leave 15 s or more for the reform to be seen.
- **Hour**: attacks few at midday, most in the 20 min "quiet period", 15-35 min after sunset; planktivores sink towards the reef as light fades (V). Hook for `night.py`: raise charge rate at dusk, zero later.
- **Grouper**: hovers in view, prey ignore it; hides among grazers (V). Reaction distance 0.3-0.5 m (G) unless it lunges.
- **Eagle ray**: eats shellfish; fish step aside only: alarm at most 0.3, no escape (G).

## 7. Values for the cast

v0, L and counts stay as in `species.json` (the dimensionless form carries over; M runs used 0.55 m/s for fusiliers and 1.5 L/s for clouds). react = distance from a cruising shark; halve for a passing trevally, x1 for a charge. All react values G, held near 2.0-2.5 m for the shark by Handegard's 1.3 predator lengths.

| animal | group form | ell | In | I | sep (L) | wmax rad/s | dash | react m | danger |
|---|---|---|---|---|---|---|---|---|---|
| fusilier (90) | school, moving | 2 L = 0.45 m | 0.3 (0.5 looser) | 9 | 1.0 | 5 | 3.5 | 1.8-2.2 | fountain, waves |
| fusilier feeding | loose cloud, a minute at a time | 3 L | 0.7 | 1 | 1.2 | 5 | 3.5 | 2.2 | closes into school first |
| anthias (260) | cloud on a head | 3 L = 0.20 m | 0.8 | 0.5 | 1.4 | 8 | 7 | 1.2 | dive |
| chromis (200) | cloud | 3 L = 0.17 m | 0.8 | 0.5 | 1.4 | 8 | 7 | 1.2 | dive into branches |
| dascyllus (4 x 9) | tight cloud on one coral | 2.5 L | 0.8 | 0.3 | 1.4 | 8 | 6 | 0.8 | into its coral |
| snapper (28) | hanging shoal | 2.2 L = 0.5 m | 0.4 | 2.5 | 1.1 | 3 | 5 | 1.5 | closes up, slides off as one |
| trevally (26) | school / mill | 1.8 L = 0.9 m | 0.4 / 0.3 | 5 / 1.5 + g 0.3 | 1.0 | 3 | 4 | none | hunter |
| powder-blue surgeonfish (30) | loose grazing raid | 2.5 L | 0.5 | 3 moving, 0.5 grazing | 1.2 | 5 | 5 | 1.5 | turns off, then cover |
| bannerfish (6) | pair or small group | 2 L | 0.5 | 3 | 1.0 | 4 | 4 | 1.2 | cover |
| sweetlips (4) | hanging, faces current | 1.5 L | 0.3 | 2 | 1.0 | 2 | 3 | 1.0 | drifts under ledge |
| parrotfish (6), wrasse (16), angelfish (3), cleaners, clownfish | no group rule; states only | | | | | 4-8 | as cast | 1.0-1.5; clownfish 0.5 | cover; clownfish anemone |

Sources: dials from Filella for the four modes; in-between values and everything for snapper, surgeonfish, bannerfish and sweetlips are G (no field tracking found). M for snapper row: P 0.84-0.94, NND 0.74 L, r90 0.4-0.5 m (a bit tight; ell 0.65 for a looser shoal). Trevally In 0.4 / I 5: P 0.91, NND 0.8 L, r90 1.6-1.9 m. Anthias and chromis: P 0.07-0.12, NND 0.92 L with r90 0.70 and 0.55 m; for airier clouds raise ell to 4 L and R with it.

Individuals (V unless marked): faster fish go to the front, sharper turners to the middle and back (Couzin); edge fish start and pass on more alarms (Rosenthal); the same fish tend to react first (Marras 2013); so give each fish a fixed pace and a fixed alertness.

## 8. Cost, and how to know it is right

M, thread CPU time per tick, one core, nice 19, **on a machine loaded to 22**: 717 fish calm median 1.3 ms (mean 2.3), all scared 2.0 (4.2); 1500 fish 2.7 (3.7) and 5.3 (6.0). In the same minute today's whole world took median 7.5 ms, mean 8.3. So the rule costs about a fifth to a quarter of today's tick, and the p99 figures (13-22 ms, against 22 for today's) are the machine's, not the rule's. Measure again when it is quiet. The neighbour search can be shared with `sim._crowd`, which already builds the tree. The peak is everyone escaping at once: cap decisions at a third of the fish per tick.

Checks (all cheap on the CPU):

| what | wanted |
|---|---|
| travel towards own tail faster than 0.25 L/s, **relative to the water** | 0% (now 28-33% for the clouds) |
| fusiliers calm | P 0.8-0.93, NND 0.7-1.3 L. Not 0.99: that looks drilled |
| clouds calm | P under 0.35 (Tunstrom's swarm limit) |
| alarm | NND falls to about 0.7 L in 1-2 s |
| hunter through school | P falls below 0.4; nearest fish outside its body; swim angle 100-160 deg; P back in 1-5 s; whole in 2-15 s |
| wave | 2-4 m/s; crosses in under 1.2 s |
| false alarm | mostly under 10 fish |

## 9. Sources: agreement, corrections, code

**Where authors disagree.** Alignment: Gautrais, Calovi and Couzin use an explicit term; Katz and Herbert-Read 2011 (R) find little or none in shiners and mosquitofish, where order follows from attraction and speed. For the picture it does not matter, and the explicit term is the usable dial. Number of neighbours: 7 (HoPE, StarEscape), 1-2 most influential (burst-and-coast 2025), one nearest (Herbert-Read 2011, R), all visible (Rosenthal). We need 7 for smooth headings, 1 for space, 12 for waves. Averaging damps the response (Katz, V), another reason to copy single fish in danger.

**Corrections to `animals.md` section 6.** (a) The shark response "+-120 degrees from its heading" has no source; use section 4. (b) It has no copying, states or rest, so no waves and no false alarms; `sim._look_out` scares each fish by distance alone. (c) Couzin's zones give a torus only in a narrow band (orientation zone about 1.5-2.5 body units, 270 degree view, V) and with hysteresis, so they are a poor dial. (d) Calovi 2014's stated beta 2.24 and gamma 0.71 fit v = 0.4 m/s although its alpha fits 0.8 (my arithmetic); do not copy them. Use Filella's numbers.

**Code** (read only).
- StarEscape, https://github.com/marinapapa/StarEscape-model : MIT, C++/OpenGL, about 9k lines, clean. Best model for the states and copying. Weights align 0.5, cohesion 1 (code 1.5), separation 0.5 within 0.8 m of one neighbour, noise 0.1, view 270 deg; escape 3 s, rest 2 s; alertness 0.5*exp(-d/5 m) a step, decaying 1/s. Port the ideas; the forces are for flight.
- HoPE, https://github.com/marinapapa/HoPE-model : same family, no licence file seen: do not copy.
- Neither is numpy. The rule in section 2 is about 60 lines.

**Read (V):** Filella 2018 https://arxiv.org/pdf/1705.07821 . Calovi 2014 https://arxiv.org/pdf/1308.2889 . Couzin 2002 https://www.cs.princeton.edu/courses/archive/fall24/cos597C/bib/couzinKJRF.pdf . Tunstrom 2013 https://pmc.ncbi.nlm.nih.gov/articles/PMC3585391/ . Katz 2011 https://kops.uni-konstanz.de/server/api/core/bitstreams/b55a8e41-1b10-4a1d-9cb0-2e25fbaaa730/content . Burst-and-coast 2025 https://pmc.ncbi.nlm.nih.gov/articles/PMC12067314 . 3D pairs https://pmc.ncbi.nlm.nih.gov/articles/PMC13466055 . Rosenthal 2015 https://kops.uni-konstanz.de/server/api/core/bitstreams/165c8c91-ff62-4008-a6b5-124ff27bf24a/content . Sosna 2019 https://pmc.ncbi.nlm.nih.gov/articles/PMC6789631 . Poel 2022 https://pmc.ncbi.nlm.nih.gov/articles/PMC9217090 . Bartashevich 2024 https://pmc.ncbi.nlm.nih.gov/articles/PMC11603345 . Handegard 2012 https://kops.uni-konstanz.de/server/api/core/bitstreams/ace4afbd-ed5c-427b-974a-a6d9532457da/content . StarEscape 2026 https://pmc.ncbi.nlm.nih.gov/articles/PMC13448496 . HoPE 2022 https://pmc.ncbi.nlm.nih.gov/articles/PMC8782486 . Shimmer 2023 https://pmc.ncbi.nlm.nih.gov/articles/PMC10361475 . Storms 2019 (starlings) https://pmc.ncbi.nlm.nih.gov/articles/PMC6404399 . Herbert-Read 2015 https://pmc.ncbi.nlm.nih.gov/articles/PMC4448869 . Hein 2018 https://kops.uni-konstanz.de/server/api/core/bitstreams/39f4d7e5-48d4-4fe9-a9e7-90d702775dae/content . Chromis viridis https://pmc.ncbi.nlm.nih.gov/articles/PMC8292327 and Bacchus 2023 https://www.frontiersin.org/articles/10.3389/frish.2023.1294259 . Marras 2013 https://pmc.ncbi.nlm.nih.gov/articles/PMC3680440 (abstract and introduction). Hobson 1979 https://swfsc-publications.fisheries.noaa.gov/publications/CR/1979/7914.PDF . Repeated attacks keep schools broken, 2026 https://pmc.ncbi.nlm.nih.gov/articles/PMC13670074 .
Chen and Kolokolnikov 2014 https://arxiv.org/pdf/1403.3250 : smallest predator-swarm model; predator held in a ring (vacuole) for c = 0.22-0.76, chase above (a 1, b 0.2, p 3). It has no headings, so not for us, but shows that a vacuole is what a slow hunter gets.

**Abstract, extract or record only:** Magurran and Pitcher 1987 https://doi.org/10.1098/rspb.1987.0004 . Hall 1986 https://doi.org/10.1007/bf00397579 . Gerlotto 2006 https://www.documentation.ird.fr/hor/PAR00001167 . Nottestad and Axelsen 1999 https://doi.org/10.1139/z99-124 . Partridge 1983 https://doi.org/10.1007/BF00692374 . Inada and Kawachi 2002: order climbs steeply from 1 to 3 neighbours. Zheng 2005 https://doi.org/10.1016/j.jtbi.2004.12.025 . Demsar 2014. Herbert-Read 2011 https://pmc.ncbi.nlm.nih.gov/articles/PMC3219133 . Major 1978 https://doi.org/10.1016/0003-3472(78)90142-2 . Sulphur mollies https://www.sciencedaily.com/releases/2021/12/211222153134.htm . Maldives sharks https://exc.uni-konstanz.de/collective-behaviour/research/structure/b-aggregation-in-the-collective-1/loopy-loops-and-sharky-sharks .

**Not obtained:** Lee 2006, Nishimura, Radakov, Pitcher and Parrish 1993 and Partridge 1982 in full; Puckett; Hein's fitted numbers; Jolles 2017 beyond its opening (slower, more sociable fish sit closer together, V); any field tracking of fusiliers, anthias or reef snapper; time for a cloud to come back out; distances of reef sharks to schools. No video was watched.

**Not tested here:** rock, glass, current and swell; the dive to cover; burst-and-coast kicks; the roll of the wave; trevally charging in lines; mixed seeds for the attack table. The prototype is scratch (`/tmp/claude-1000/s/596977375432/scratchpad/motion/schools/school.py`) and may be cleared.
