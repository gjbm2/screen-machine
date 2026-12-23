# Animals: how the world service should simulate and animate reef life

23 Dec 2026. Labels: **VERIFIED** = read in the paper or source itself, or measured here. **REPORTED** = abstract,
species page or search summary only. **GUESS** = my choice, tune by eye. A prototype (numpy, no GPU) was run in a scratch
folder to test the equations; its numbers are marked MEASURED. The important code is in section 9.

## 1. The answer

- **Region: Caribbean** (it is what the owner's reference photo shows). So **no clownfish**: anemonefish do not live there.
  The Caribbean equivalents are cleaner gobies on coral heads and cleaner shrimps with anemones.
- **Two controllers, not one.** (a) *Schoolers*: the Gautrais 2012 fitted model (persistent turning walker plus attraction
  and alignment), speed control after Katz 2011, a long-range attraction zone after Couzin 2002. (b) *Residents*: straight
  bouts and sharp turns, with rates by body length from stereo video of 48 reef species (Satterfield 2023). A reef where
  everything "boids" looks wrong; most reef fish potter.
- **Vertical is separate and weak.** Fish swim nearly level: yaw is steered, height is a damped spring to a preferred depth.
  The one data-fitted 3D fish model does this (PLoS Comput Biol 2026, 10.1371/journal.pcbi.1014544).
- **Decide at 10 Hz, integrate at 60 Hz.** 0.1 s is the response latency Couzin used. Stagger 1/6 of fish each tick.
- **Cost is a non-issue: 1.15 ms mean, 2.3 ms p99 per 60 Hz tick for 1500 fish**, one core, numpy + `cKDTree`, including
  neighbours, SDF and steering (MEASURED on the laptop at nice 19). No numba, GPU or threads needed.
- **The world service must own the beat phase** (integrate it, send it). The present shader computes `f * t`
  (`aquarium/godot/shaders/fish.gdshader`, `ph = 2pi*(f*t + ...)`): when f changes, the phase jumps.

## 2. Schooling models and their published constants

| Model | Constants | Status |
|---|---|---|
| Reynolds 1987 | separation, alignment, cohesion; no measured constants | background |
| Couzin 2002 (J Theor Biol 218:1), Table 1 | r_r = 1 unit; orientation width 0-15; attraction width 0-15; field of view 200-360 deg; turn rate 10-100 deg/s; speed 1-5 units/s; error SD 0-0.2 rad; step 0.1 s; N 10-100 | VERIFIED [couzin] |
| Gautrais 2012 (Kuhlia mugil), eqs 4-5 | xi 0.024 m, sigma 28.9 m^-1 s^-1/2, k_W 0.94, k_P 0.41 m^-1 s^-1, k_V 2.7 m^-1 | VERIFIED [gautrais] |
| Calovi 2014 | same constants; adds front weighting (1 + cos theta), which makes milling possible; interacts with first Voronoi shell | VERIFIED [calovi] |
| Katz 2011 (golden shiners) | neighbour usually 1.5-2 BL away, within +-60 deg of the heading; rarely < 1 BL or > 4 BL. Repulsion is mostly by **changing speed**; turning is attraction to the side; no explicit alignment force | VERIFIED [katz] |
| Burst-and-coast school, R Soc Open Sci 2025 | glide decay tau_0 0.8 s; kick interval ~0.5 s (up to 1.5); anisotropy 0.8; range 3; each fish attends to only 1-2 most influential neighbours; (att, ali) = (0.6, 0.6) swarm, (0.22, 0.6) school, (0.37, 0.2) mill | VERIFIED [bc-school] |
| Couzin 2005 (Nature 433:513) | a few informed fish steer the group; the larger the group, the smaller the fraction needed | REPORTED (abstract) |
| Tu & Terzopoulos 1994 | priorities below | VERIFIED [tu94] |
| QUT Living Reef | ~20 species, ~10,000 animals, a rule set per species, emergent schooling; it replaced an earlier version that used pre-set paths | REPORTED (press); its page refused the fetch, engine unknown |

Correction to the brief: the *persistent turning walker* is Gautrais et al. 2009 (J Math Biol,
10.1007/s00285-008-0198-7), not Weitz. Weitz 2012 (PLoS ONE e0038588) is a paper on method.

**Tu & Terzopoulos's intention order (worth copying as the state machine):** avoid collision > escape (if fear > f0;
f0 in 0.1-0.5; if the worst predator is still mild and the fish schools, school instead) > eat / mate if above threshold >
wander or leave. A one-item memory resumes an interrupted intention, which prevents dithering. Fear per predator =
min(D0/d, 1).

## 3. Field data

### Speed, turns and bouts by body size (the most useful single source)
Satterfield et al. 2023 (Functional Ecology, 10.1111/1365-2435.14227), stereo video, 48 undisturbed Indo-Pacific reef
species, Fig. 2 natural-log regressions, SL in cm. VERIFIED (read off the figure):

    speed        v  = 2.80 * SL^0.86   cm/s     (r 0.80)
    sharp turns  R  = 0.93 * SL^-0.30  per s    (turn = near-instant change > 45 deg; r -0.38)
    straight run D  = 2.14 * SL^1.16   cm       (r 0.84)

| SL cm | v cm/s | SL/s | turns/s | run cm |
|---|---|---|---|---|
| 5 | 11 | 2.2 | 0.57 | 14 |
| 10 | 20 | 2.0 | 0.47 | 31 |
| 15 | 29 | 1.9 | 0.41 | 50 |
| 20 | 37 | 1.8 | 0.38 | 69 |
| 30 | 52 | 1.7 | 0.34 | 111 |
| 40 | 67 | 1.7 | 0.31 | 154 |

Body shape and swimming mode did not predict routine speed. The jack (*Caranx melampygus*) was **slow** for its size.

Other field speeds:
- Fulton 2005 (Proc R Soc B), 1293 timed swims: Acanthuridae 29.9-68.8 cm/s (1.0-4.3 TL/s, mean TL 19.5 cm);
  Labridae 20.3-55.6 (0.7-6.8); Pomacentridae 10.2-36.1 (1.7-6.6, mean 8.9 cm). VERIFIED.
- Wainwright 2002, field TL/s: *Thalassoma lunare* 3.11 (12 cm), *T. jansenii* 4.00, *Scarus schlegeli* 1.62 (30 cm),
  *S. frenatus* 2.08 (22 cm), *S. niger* 2.06 (26 cm), *Chlorurus sordidus* 3.55 (16 cm). Pacific congeners; the table gives
  no speeds for its Caribbean species. VERIFIED.
- These timed only fish in steady straight travel, so they are faster than a fish's average. Use Satterfield for pottering
  and these for transits.
- Caribbean reef shark, wild (Kajiura 2022): 0.36 +- 0.06 BL/s (0.26-0.50), tail beat 0.53 +- 0.075 Hz, tail amplitude
  0.20 BL peak to peak, head yaw 0.11 BL at 0.62 Hz. VERIFIED. Filmed round a baited boat, so perhaps slow. Blacktip
  sharks on migration: 0.75 BL/s, 0.82 Hz, 0.26 BL.
- Green jack *Caranx caballus*: critical speed 4.6 FL/s; wavelength 0.737 TL; tail 0.171 TL, head 0.046 TL. REPORTED (abstract).
- Rays (cownose, bullnose): wingbeat clustered at 1 Hz, independent of speed, 0.3-0.9 m/s (Heine 1992); cownose 0.4 waves per
  fin length, *D. sabina* / *D. say* 1.3 (Rosenberger 2001). REPORTED. No eagle ray data found: the cownose is the stand-in.

### Spacing and groups
- Spacing ~1 BL (Tu & Terzopoulos citing the literature; Pitcher & Partridge 1979: a school fills about N x BL^3, REPORTED);
  1.5-2 BL in pairs (Katz); about 2 BL predicted for big Kuhlia groups (Gautrais). Use 1 BL for polarised schools, 1.5-3 for loose shoals (GUESS for the split).
- French grunts: large inactive daytime schools at the same elkhorn / finger coral sites for years; off to seagrass at
  dusk by the same routes, back at dawn (Ogden & Ehrlich 1977). REPORTED. School counts per site: not found.
- Blue tang: three modes. Territorial (slow, feed most), schooling (fast, midday), wandering (visit cleaners most). They pose
  for cleaners **head down**. REPORTED (Wikipedia, from Morgan & Kramer).
- Not found, so GUESS wherever used: cleaning visit durations, flight distances in cm, plankton pick rates, counts per
  100 m2, home radii.

## 4. Species table (Caribbean, 1484 animals in 14 species, plus barracuda and visitors)

Lengths and habits: FishBase summary pages (REPORTED). Cruise: S = Satterfield regression with SL = 0.8 TL, rounded; W =
Wainwright congener; K = measured on the species. Counts, group sizes, heights and radii are art direction (GUESS)
consistent with the habit column. `f` = beat frequency at cruise = v/(0.7 L) for tail swimmers, v/(0.65 L) for
pectoral swimmers.

| # | Species | TL m | Count | Groups | Controller | Gait | Cruise TL/s | m/s | f Hz | Spacing BL | Height above reef m | Range m | Habit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Brown chromis *Chromis multilineata* | 0.11 (max .20) | 450 | 3 x 150 | hover cloud | pectoral, tail for darts | 0.4 hover, 1.6 transit (S) | .04 / .18 | 1.5 / 2.5 | 2.5 | 0.8-3 | 2.5 round a coral head | plankton over reef tops |
| 2 | Blue chromis *C. cyanea* | 0.10 (max .15) | 60 | 6 x 10 | hover cloud | same | 0.4 / 1.6 (S) | .04 / .16 | 1.5 / 2.5 | 3 | 0.3-1.5 | 1.5 | mixes with #1; dives into crevices when scared |
| 3 | Bluehead wrasse *Thalassoma bifasciatum* | 0.09 (max .25) | 220 | 8 x ~27 | resident, loose group | pectoral flapping | 1.7 (S); 3.1 dash (W) | .15 / .28 | 2.6 / 4.8 | 3 | 0.1-1 | 3 | picks plankton and parasites, always moving |
| 4 | Sergeant major *Abudefduf saxatilis* | 0.14 (max .23) | 60 | 2 x 30 | loose shoal | pectoral + tail | 1.6 (S) | .22 | 2.3 | 2 | 1-3 | 4 | feeding groups, up to several hundred |
| 5 | French grunt *Haemulon flavolineatum* | 0.17 (max .30) | 240 | 3 x 80 | resting school | tail | 0.3 rest, 1.5 move (S) | .05 / .26 | 0.9 / 2.1 | 1 | 0.2-0.8 | 1.5 at one coral | hangs by elkhorn coral all day |
| 6 | Blue tang *Acanthurus coeruleus* | 0.22 (max .39) | 120 | 1 x 90, 30 single | school + graze; territorial singles | pectoral, tail in school | 1.5 (S); Fulton range 1.0-4.3 | .33 | 2.2 | 1.3 | 0.1-1.5 | school 12, single 2 | sweeps, drops to graze, lifts, moves on |
| 7 | Striped parrotfish *Scarus iseri* | 0.18 (max .35) | 40 | 4 x 10 | resident, group | pectoral | 1.5 (S) | .27 | 2.3 | 2.5 | 0-0.6 | 5 | grazing parties, one male with females |
| 8 | Stoplight parrotfish *Sparisoma viride* | 0.35 (common .38) | 8 | 1-2 | resident | pectoral | 1.4 (S) | .49 | 2.2 | - | 0-0.8 | 7 | bites coral, sand puffs |
| 9 | Yellowtail snapper *Ocyurus chrysurus* | 0.35 (common .40) | 40 | 2 x 20 | loose shoal | tail | 1.3 (S less) | .46 | 1.9 | 2 | 2-4 | 10 | midwater, well above the bottom |
| 10 | Horse-eye jack *Caranx latus* | 0.45 (common .60) | 60 | 1 x 60 | school, visitor | tail, carangiform | 1.2 | .54 | 1.7 | 1.2 | 2-4 | whole world | circling, polarised, approaches divers |
| 11 | Foureye butterflyfish *Chaetodon capistratus* | 0.10 (max .15) | 10 | 5 pairs | resident pair | pectoral + tail | 1.7 (S) | .17 | 2.6 | 2 | 0.1-0.5 | 4 | pairs, pecking |
| 12 | French angelfish *Pomacanthus paru* | 0.28 (common) | 4 | 2 pairs | resident pair | pectoral | 1.2 (S less) | .34 | 1.9 | 2 | 0.2-1 | 8 | stately pairs near sea fans |
| 13 | Cleaner goby *Elacatinus evelynae* | 0.03 (max .04) | 12 | 6 pairs | station | sits, hops | - | - | - | - | 0 | 0.1 | on one coral head: the cleaning station |
| 14 | Creole wrasse *Clepticus parrae* | 0.18 (common .22) | 160 | 1 x 160 | school, visitor | pectoral flapping | 2.0 (S 1.5; faster when streaming, GUESS) | .36 | 3.1 | 1.2 | 2-5 | whole world | streams along the reef edge; needs depth 8 m+ |
| V1 | Great barracuda *Sphyraena barracuda* | 1.1 (common 1.4) | 2 | 1 | hang and drift | tail | 0.3 | .33 | 0.4 | - | 2-4 | 15 | near the surface, almost still |
| V2 | Caribbean reef shark *Carcharhinus perezi* | 1.8 (max 3.0) | 0-1 | 1 | event | tail | 0.40 (K .26-.50) | .72 | 0.55 | - | 0.8-3 | crosses | near drop-offs; may rest on bottom |
| V3 | Spotted eagle ray *Aetobatus narinari* | disc 1.4 wide | 0-1 (or 3) | 1 | event | wing flap + glide | - | .6 | 1.0 | 1.5 discs | 1-3 | crosses | close to surface or bottom |
| V4 | Southern stingray *Hypanus americanus* | disc 0.9 wide | 1 | 1 | bottom | fin undulation | - | .35 | 1.2 | - | 0-0.2 | 12 | half buried by day; bar jacks may follow it |

Individual length: normal, SD 8% (schools assort by size), clipped at +-20%. Terminal-phase colours: 1 in 15 of
blueheads, 1 per striped-parrotfish party. Rows V1-V4 are extra to the 1484.

**Depth:** `aquarium/tools/layout.py` has the surface at 5.2 m. That suits everything but creole wrasse (usually 8 m or
deeper). Either deepen the scene to 8-12 m or leave #14 out and give its 160 to #1.

## 5. State per fish (float32 arrays, one row per fish)

`x[3]` m; `phi` yaw; `w` yaw rate; `vy` climb; `v` speed through the water; `L`; `v0`; `beat` phase 0..1; `amp` 0..1;
`pect` pectoral phase; `bend`; `pitch`; `roll`; `fear` 0..1; `hunger` 0..1; `mode` (int8); `timer`; `home[3]`; `goal yaw`;
`species`, `group`, `informed` (bool). Per group: waypoint, waypoint timer, mode, y preference.

Axes: use the layout's metres, Y up (`layout.py` header). Convert once when packing for Unreal: X_u = -Z, Y_u = X, Z_u = Y, x100.

Wire (32 bytes a fish is enough): position 3 x f32, yaw / pitch / roll 3 x i16, beat u16, pectoral u16, amp u8,
bend i8, speed (TL/s) f16, id u16, species u8, flags u8. 1500 x 32 x 60 = 2.9 MB/s. Unreal needs last frame's beat and pose to
make motion vectors for the upscaler, or the tails will smear: keep the previous packet.

## 6. Update equations

Scale by size: s = L / 0.20 m (Kuhlia's length: GUESS from Calovi's 0.8 m/s and 0-4 BL/s range). xi' = xi s, k_V' = k_V / s,
k_P' = k_P / s, sigma' = sigma / s. This keeps heading diffusion fixed at (sigma xi)^2 / 2 = 0.24 rad^2/s. The scaling is GUESS.

**6.1 Decide (10 Hz).** k = 7 nearest in the same group. d horizontal distance, theta bearing to the neighbour, dphi
heading difference:

    w* = mean_j (1 + cos theta) [ 0.41/s min(d, 5L) sin theta + 2 x 2.7/s v sin dphi ]     Gautrais + Calovi; cap mine
       - sum_j 6 max(0, 1 - d/L) sign(side)                                                 repulsion inside 1 BL
       + mean_far 1.5..3 clip(d/R - 0.8, 0, 1.5) sin theta_far                              attraction zone, section 6.2
       + 1.5 sin(goal - phi)     only for informed fish (10%)                               Couzin 2005
       + wall term, 6.4;   clip to +-8 rad/s
    vertical ay = 0.4 dy for neighbours beyond 1.5 BL, minus 3.6 L (1 - d/L) sign(dy) inside 1 BL, plus 0.15 dy to far members
    speed push = v0 mean_j g:  d < 1 BL: -sign(front) 1.5 (1 - d/L);  beyond 1.5 BL: 0.5 sign(front) clip((|front| - 1.5)/2.5, 0, 1)

**6.2 The finding that matters.** With nearest neighbours only, schools fall apart: RMS radius grew from under 2 m to 8-20 m
in 90 s (MEASURED), because once a clump splits no one sees the other half. The published cure is an attraction zone (Couzin).
Cheap version: each decision, each fish also looks at **4 random members of its own school** and turns towards them when
they are beyond about R = 1.2 L N^(1/3). Same cost, and the schools hold:

| Variant (5 schools of 40-300, mean over 60-120 s) | spacing BL | polarisation | RMS radius m |
|---|---|---|---|
| 7 nearest only | 1.5-1.7 | 0.14-0.37 | 7.5-20 |
| + 4 random far members | 1.0-1.1 | 0.41-0.73 | 0.9-1.3 |
| + heading noise x 0.25 | 1.0 | 0.79-0.86 | 0.8-1.1 |
| + alignment x 2 | 1.0 | **0.89-0.95** | 0.7-1.1 |

So: **alignment gain is the shoal / school dial, noise is the calm / nervous dial.** Loose shoal = row 2, travelling school = row 4.
Spacing scales with the repulsion radius (set it to `Spacing BL` x L).

**6.3 Integrate (60 Hz).**

    tau_w = max(xi' / v, 0.12 s)           the paper's value is ~0.03 s: too twitchy to watch, unstable at dt = 1/60 with Euler
    a = exp(-dt / tau_w);  w = w* + (w - w*) a + sqrt(2 D) / tau_w sqrt(tau_w (1 - a^2) / 2) N(0,1);   D = 0.06 rad^2/s (0.24 raw)
    phi += w dt
    v  += dt [ (v0 - v) / 0.8 + push / 0.5 ],   0.2 v0 <= v <= 3 v0      0.8 s = the glide decay of the burst-coast paper
    vy += dt [ -vy / 0.5 + 0.15 (y_pref - y) + ay ],   |vy| <= 0.35 v
    x  += dt (v cos phi, vy, v sin phi) + surge
    beat += dt v / (0.7 L);   pect += dt v / (0.65 L), floor 1.5 Hz when hovering

Always use the exact exponential step, not Euler.

**6.4 Rocks, corals, glass.** One signed distance grid, 0.125 m (24 x 5.7 x 26 m = 1.9 M cells x 4 floats = 30 MB), distance and
gradient, trilinear. Build it from the placed meshes in the layout: voxelise surfaces, `scipy.ndimage.distance_transform_edt`,
negative below the reef's skin (meshes are not watertight, so do not trust mesh signs). Sea fans and soft corals: leave out;
fish go through and between them.
Wall term is Gautrais's own: **k_W / t_wall** with k_W = 0.94, i.e. governed by time to impact, not distance. Sample at the
fish and at x + heading (0.8 v + L); turn to the side the gradient favours; add lift. Every third tick push out any fish with
sdf < 0.35 L. MEASURED: no fish was inside a rock in any snapshot
(taken at the end of each 2 min run, and every 15 s in one); not checked every tick, and with sphere rocks, not the real reef.
**The TV glass goes in the same grid as a wall**, with 0.5 m clearance, so fish turn away from the viewer as at a real tank.
Water surface and world edge: same.

**6.5 Residents.** Hold a goal yaw. Each tick, probability R dt of a new one: half the time towards home +- 0.7 rad, else +-
(0.8 to 2.6) rad. w* = 3 sin(goal - phi) + wall. MEASURED for 10 cm fish: median 0.9 m from home after 60 s, 95% within
2.7 m, yaw rate 95th percentile 2.9 rad/s. Make Range by changing the home probability.
- *Hover cloud*: home = own slot in the cloud, face the current, v ~ 0.4 TL/s against it, dart 0.1-0.3 m at 3-5 TL/s every
  2-6 s (a plankton pick), drift back. Height rises when calm, drops when afraid.
- *Graze*: choose a rock point with sdf ~ 0, approach, pitch 30-60 deg down, 3-10 bites at ~1 Hz, lift, next. Tang school: the
  group waypoint sits on rock; all graze 15-40 s, then lift off within 2-3 s of each other.
- *Rest school (grunts)*: v0 = 0.3, all facing the current within +-20 deg, alignment high.
- *Cleaning station*: a client within 3 m with p = 0.02/min diverts, stops, poses (blue tang **head down 60 deg**, others tilt
  20-30 deg), holds 10-40 s, one goby hops on. One client at a time, others queue.
  (All numbers in these bullets GUESS.)

**6.6 Surge.** Everything floating rides one shared horizontal sway: 0.10-0.20 m amplitude, 6-8 s period, less with depth, two
incommensurate sines. Send the same vector to Unreal for soft corals and particles. Fish positions include it; the tail beat does not.
It ties animals, plants and water together for almost nothing. (Wave physics standard; amplitudes GUESS.)

## 7. Body motion for the shader

s = 0 snout to 1 tail tip. Lateral offset in body lengths:

    y(s) = amp h(s) sin(2 pi (beat - s / lambda)) + bend (s - 0.3)^2 sign(s - 0.3)
    h(s) = half of (0.05 - 0.13 s + 0.28 s^2) = 0.025 - 0.065 s + 0.14 s^2

The bracket is the global **peak-to-peak** fit over 44 species (Di Santo 2021, PNAS; VERIFIED) and explains 60% of the
variance. Swimming "modes" did not separate in that data, so one curve for all bony fish is right, with these changes:

| Swimmer | half-amplitude h(s) | lambda (BL) | f | Source |
|---|---|---|---|---|
| Subcarangiform (grunt, snapper, chromis dart) | 0.025 - 0.065 s + 0.14 s^2 | 0.93 | v/(0.7L) | Di Santo medians VERIFIED |
| Carangiform (saithe) | 0.02 - 0.0825 s + 0.1625 s^2 (0.02 snout, 0.01 at 0.2, 0.10 tail) | 0.95-1.05 | v/(0.7L) | Khalid, after Videler VERIFIED |
| Jack | saithe curve x 0.86 (tail 0.171 peak to peak) | 0.74 | v/(0.7L) | green jack REPORTED |
| Thunniform | saithe curve, motion held to s > 0.6 | 1.14 (tuna 1.17) | v/(0.7L) | lambda VERIFIED; shape GUESS. None in the cast |
| Reef shark | 0.055 - 0.13 s + 0.175 s^2 (0.055 head, 0.10 tail) | 0.9 | 0.53 Hz, nearly fixed; amplitude carries speed: peak to peak = 0.80 v - 0.093 | ends VERIFIED; middle and lambda GUESS |
| Labriform (wrasse, parrotfish, tang, angel) | body 0.1-0.2 of the curve; fins do the work | - | 2.4-4 Hz at 40-80 cm/s for a 24 cm parrotfish | Korsmeyer 2002 Fig. 1 VERIFIED |
| Eagle ray | z = 0.30 b eta^1.5 sin(2 pi (beat - 0.4 s)), eta 0 root to 1 tip, b half span | 2.5 chords | 1 Hz, fixed | waves and f REPORTED (cownose); amplitude and power GUESS |
| Stingray | z = 0.08 D eta sin(2 pi (beat - 1.2 s)) | 0.83 disc | 1.2 Hz | relatives' 1.3 waves REPORTED; rest GUESS |

- **Beat rate.** U = 0.7 L f across ~1200 individuals, fish to whales, good to a factor of 2 (Nat Commun 2023,
  10.1038/s41467-023-41368-6; VERIFIED). The reef shark's own data gives 0.68.
  **Do not use Bainbridge (V = L(3f - 4)/4) here:** its author gives linearity only above 5 beats/s (VERIFIED via USGS
  abstract), and reef cruising is 1-3 Hz. It gives 2.7 Hz at 1 BL/s where 0.7 gives 1.4.
- **Amplitude** hardly varies with speed (Di Santo; Li 2021): fade `amp` to 0 only below ~0.5 BL/s.
- **Gait change.** Pectoral swimmers fold the fins and switch to tail burst-and-coast above 3-3.5 TL/s (VERIFIED, parrotfish).
  Blend over 0.15 s. This is the visible cue that a fish has been startled.
- **Pectoral stroke.** Wrasse: flap mostly up and down, stroke plane 20 deg from vertical, tip traces a thin figure of eight
  (Walker & Westneat 1997, REPORTED). Tip travel plateaus at 0.35-0.40 SL (surfperch, REPORTED). Both fins together when
  cruising; alternate when hovering and turning (GUESS). Needs fin vertices tagged in the mesh (a vertex colour mask).
- **Burst and coast.** Small fish: cycle 0.23-0.35 s, duty rises with speed (Li 2021, VERIFIED, 4 cm tetras). Larger: kick
  every ~0.5-1 s, speed decays with tau 0.8 s. Use for snapper, tang, barracuda, startled fish. During coast amp -> 0, body straight.
- **Turning.** Body follows its path: bend = clip(0.5 w L / v, +-0.35). Bend fast (0.08 s), straighten slowly (0.25 s): the
  asymmetry is Tu & Terzopoulos's, times GUESS. The head leads, the tail follows. Tightest radii are small: sharks 3-11% of body length
  (REPORTED). Routine yaw cap 3 rad/s schools, 6 residents. Startle peak: dogfish 434-1023 deg/s (REPORTED); use ~600 for 0.1 s.
- **Bank.** Bony reef fish stay upright: roll <= 10 deg in turns. Sharks 15-25, eagle ray up to 40. All GUESS.
- Rotate each body slice by atan(dy/ds) as well as shifting it, or bent fish go thin and normals light wrongly.

## 8. In view, but never a loop

1. **World bigger than the window.** At least 24 x 26 m around the view, with fog hiding the back (~20 m visibility). Offstage =
   outside *both* screens' frusta or beyond 22 m. Only visitors travel offstage; residents never teleport.
2. **Waypoints, not paths.** Each school picks its next point from a list of reef features (gap, bommie, overhang, sand
   channel), weighted by distance, time since last visit and whether the window is short of fish. Dwell: gamma, shape 4, mean 20 s
   travelling, 60-180 s grazing. Only the informed 10% know it, so turns ripple through the school.
3. **Quota by persuasion.** Keep a visible-count target (say 150-400 with one large school most of the time). When under, raise
   the weight of in-view waypoints. Never move fish.
4. **Events from a shuffled bag with random gaps**, never a timetable. Gap = 90 s minimum + exponential, mean 4 min. Bag:
   shark 1, eagle ray 2, jacks sweep 3, creole wrasse stream 3, tang graze-through 4, close pass at the glass 3, cleaning visit 5,
   barracuda drift 2, all-quiet 2. Not the same twice running. That gives a shark about every 2.3 hours: rare enough to matter.
   A `trigger(event)` call lets the app's macros or the owner start one.
5. **Slow drift over the day**: chromis height, tang school size (peaks midday), grunts leave at dusk, parrotfish go to sleep.
   Tie to the room's clock.
6. **Fear.** Shark within ~3 m of any fish: residents drop 0.5 m towards cover, chromis cloud collapses onto its coral, schools open.
   Barracuda half that. Distances GUESS.

**Shark through a school (MEASURED, 300 fish, 15 cm).** Inside R = 1.5 m, blend out the social term by min(1, 2f), f = 1 - d/R; steer to the
shark's heading +-120 deg on the fish's own side (the "fountain": round the flank and close up behind); speed push 3 f v0.
Result: a hole opens (closest 0.45 m to the shark's centre), peak speed 3 x v0, polarisation 0.96 -> 0.2 -> 0.9 about 18 s after closest approach,
spacing back to 1.0 BL. Raise R to 2-2.5 for 1.8 m sharks: 0.45 m would touch its flank fins.

## 9. Implementation notes and cost

- **Neighbour search:** one `scipy.spatial.cKDTree` for every fish, on 4 columns: x, y, z and `group * 200 m`. The fourth column makes
  groups invisible to each other, so one query serves all species. Build with `balanced_tree=False, compact_nodes=False`,
  every 6th tick; query a sixth of the fish per tick with k = 8. Different-species collisions: a second light query, or ignore.
- MEASURED, 1500 fish, single thread: staggered 1.08-1.16 ms mean, 2.2-2.9 p99, 5 max. All fish every 6th tick: 0.84 mean but 4.5 p99,
  6.9 max. Stagger. Budget is 16.7 ms, so 5000+ fish is feasible by extrapolation (not measured). PC22 not measured.
- Set `OMP_NUM_THREADS=1`. Sleep to an absolute schedule; if a tick is late, run fixed steps to catch up (max 4), never vary dt.
- **Determinism:** fixed dt = 1/60; step counter, not wall clock; one seeded `np.random.Generator` per subsystem (motion, events,
  residents), drawn for all rows every tick whatever the branch; `workers=1`. MEASURED: two runs with one seed gave
  identical bytes after 600 ticks. Expect that on one machine and library set only; across machines test statistics.
- Tests: same seed -> same hash; after 120 s each school has spacing within 25% of its table value, polarisation > 0.75 when travelling,
  RMS radius < 2.5 R; no fish with sdf < 0; residents within 2 x Range of home; R and v within 20% of section 3; no yaw step
  over 0.15 rad a tick outside startle; beat never jumps by more than f dt; no event repeats back to back over 24 simulated hours.

Core of the decision step (tested form):

```python
key = np.c_[x, group * 200.0]                      # metres; groups cannot see each other
tree = cKDTree(key, balanced_tree=False, compact_nodes=False)   # every 6th tick
d, j = tree.query(key[I], k=8, workers=1); d, j = d[:, 1:], j[:, 1:]
ok = (d < 100) & np.isfinite(d); j = np.where(ok, j, I[:, None])
D = x[j] - x[I][:, None]
fr = D[..., 0]*c + D[..., 2]*sn;  lt = -D[..., 0]*sn + D[..., 2]*c       # c, sn = cos, sin of own yaw
dh = np.sqrt(fr*fr + lt*lt) + 1e-4;  sc = L[I][:, None] / 0.20
att = 0.41/sc * np.minimum(dh, 5*L[I][:, None]) * lt/dh
ali = align_gain * 2.7/sc * v[I][:, None] * np.sin(phi[j] - phi[I][:, None])
ws = ((att + ali) * (1 + fr/dh) * ok).sum(1) / np.maximum(ok.sum(1), 1)
m = first[g] + (rng.random((len(I), 4)) * count[g]).astype(int)           # 4 random schoolmates: the attraction zone
E = x[m] - x[I][:, None]; fd = np.sqrt((E**2).sum(-1)) + 1e-4
wt = np.clip(fd / (1.2 * L[I] * np.cbrt(count_of_group))[:, None] - 0.8, 0, 1.5)
ws += gather_gain * 1.5 * (wt * (-E[..., 0]*sn + E[..., 2]*c) / fd).mean(1)
```

## 10. Risks and gaps

- Nobody has looked at this moving. Prototype numbers say cohesive and smooth, not beautiful.
- The model was fitted on one 2D tank species; size scaling and the 2 x alignment, 0.25 x noise settings are mine.
- Caribbean species speeds are inferred from Pacific relatives and body length.
- Pectoral-fin swimming needs fish meshes with separate, tagged fins. A scanned or one-piece fish cannot do it, and 10 of the 14
  species swim that way at least part of the time. Check this **before** choosing fish assets.
- The prototype did not test: grazing, cleaning, hover clouds, the glass wall, quotas, events.

## Sources

[couzin] https://www.cs.princeton.edu/courses/archive/fall24/cos597C/bib/couzinKJRF.pdf (Table 1, p. 4) |
[gautrais] https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1002678 (eqs 4-6, p. 4) |
[calovi] https://arxiv.org/pdf/1308.2889 (eqs 1-4) |
[katz] https://kops.uni-konstanz.de/entities/publication/7f02074e-bea1-4ce3-83af-0af209c47832 (10.1073/pnas.1107583108) |
[bc-school] https://pmc.ncbi.nlm.nih.gov/articles/PMC12067314 (Table 1) |
3D pair model https://pmc.ncbi.nlm.nih.gov/articles/PMC13466055 |
Couzin 2005 https://doi.org/10.1038/nature03236 |
[tu94] https://www.cs.princeton.edu/courses/archive/spr15/cos426/papers/Tu94.pdf |
QUT https://www.qut.edu.au/news?id=157128 |
Satterfield 2023 https://fishlab.ucdavis.edu/wp-content/uploads/sites/397/2023/08/Satterfield-et-al-2023-Functional-Ecology.pdf (Fig. 2) |
Fulton 2005 https://fishlab.ucdavis.edu/wp-content/uploads/sites/397/2020/05/Fulton-et-al-2005.pdf (Table 1) |
Wainwright 2002 https://fishlab.ucdavis.edu/wp-content/uploads/sites/397/2020/06/Wainwright-et-al-2002.pdf (Table 1) |
Reef shark https://par.nsf.gov/servlets/purl/10328655 (Table 1) |
Green jack https://doi.org/10.1111/j.1095-8649.2012.03302.x |
Di Santo 2021 https://sites.harvard.edu/glauder/files/2022/02/DiSanto.Goerig.etal_.megakinematics.ALL_.2021.pdf (pp. 2-3) |
Saithe envelope https://arxiv.org/pdf/1912.09646 |
Beat scaling https://arxiv.org/pdf/2301.10466 |
Bainbridge https://www.umesc.usgs.gov/data_library/fisheries/fish_passage/bainbridge.html |
Parrotfish fins https://www.vliz.be/imisdocs/publications/ocrd/33891.pdf (Fig. 1) |
Bird wrasse https://doi.org/10.1242/jeb.200.11.1549 | Surfperch https://cob.silverchair.com/jeb/article/199/10/2235/7171 |
Burst-coast https://www.nature.com/articles/s42003-020-01521-z |
Rays https://doi.org/10.1242/jeb.204.2.379 ; Heine thesis via https://www.scribd.com/document/640389375/Untitled |
Shark turning https://pmc.ncbi.nlm.nih.gov/articles/PMC9845744 ; dogfish rates https://cob.silverchair.com/jeb/article-pdf/207/13/2339/1248820/2339.pdf |
Grunts https://digitalcommons.usf.edu/bin_facpub/407 |
Blue tang https://en.wikipedia.org/wiki/Acanthurus_coeruleus | Species pages https://www.fishbase.se/summary/<Genus>-<species>.html
