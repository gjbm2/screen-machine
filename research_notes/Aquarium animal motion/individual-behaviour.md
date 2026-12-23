# The individual: how one reef fish decides and moves from second to second

23 Dec 2026. Labels: **VERIFIED** = read in the paper, its figure or its code. **REPORTED** = abstract, search summary, or another
paper's account. **GUESS** = my choice, tune by eye. **MEASURED** = run here (scratch, CPU). TL total length, SL standard
length (0.8 TL assumed), BL body length (= TL in our code). [tags] are in section 11. No web video was watched.

## 1. The answer

1. **Our fish stand still too much; real ones swim.** In stereo video of 48 undisturbed reef species only 16 ever held
   station, and the fin swimmers (damsels, surgeonfish, wrasses, butterflyfish) spent 0-10% of the time doing it [satt].
   Ours: median speed along the nose of anthias, chromis and dascyllus is **0.03 BL/s** (MEASURED, 23 Dec, present code).
   Field and flume figures for the same species are **2-4 BL/s through the water** [satt][genin23]. "Hold" must be the
   exception for them. It is right for grouper, snapper, sweetlips.
2. **They move in kicks:** a short tail or fin burst with the turn at its start, then a coast. One decision per kick, about
   two a second for a small fish. Measured in tetras [calovi], zebrafish [harpaz], sticklebacks [pike]; it is also how the best
   animation planner works (Satoi's Motion Unit [satoi]). This gives speed changes, sharp turns, bend and tail beat together.
3. **The body goes where the nose points, plus the water it is in.** Aim off for the water (wanted course over ground minus
   water = course through it) and swim out any part that would carry it tail-first. In a prototype that took tail-first travel
   from 12-19% to under 0.2%, even at 55% of the full 0.27 m swell (section 8).
4. **Planktivores face the current, with a scatter that shrinks as it strengthens** (SD 37 deg at 3 cm/s, 26 at 9 [genin24]),
   dart 2-6 cm at 65-77 deg off the flow for 0.3-0.9 s, then swim back up. They are not a cloud all pointing one way.
5. **Hovering needs all fins, all the time.** The tail tip travels 0.5-1 BL every second while a fish hovers [hover]: tail
   strength about 0.4-0.6 of full at 2-3 Hz. We send 0.05-0.14.

**Corrections to `Aquarium build/animals.md`:** its Caribbean cast is superseded; its hover cloud should be a cloud of short
forward swims; its cruise speeds are half the field value for the small damsels; its cleaning visits have a source now
(mean 7.6 s, section 5); the tightest useful source for one fish is Calovi 2018, not Gautrais 2009 (a smooth walker, right for
steady swimmers such as fusiliers and trevally, wrong for pottering reef fish).

**The code moved while this was written.** `animals.py` now carries small fish with 5% of the swell, cancels the current and turns
a holding fish the way it must swim. MEASURED now with the given script: tail-first (>0.25 BL/s) anthias 6.2%, chromis 6.2,
dascyllus 4.3, surgeonfish 5.7, bannerfish 5.5, clownfish 11.6, others under 4. Tail strength is still low: medians 0.14, 0.14, 0.10,
0.06, 0.06, 0.05 (angelfish), 0.05 (parrotfish), 0.06 (wrasse), 0.50 (clownfish).

## 2. How far, how fast, how often it turns

**Satterfield 2023** [satt], calm water, natural-log fits, SL in cm (VERIFIED):

    speed while moving v = 2.80 SL^0.86 cm/s     turns over 45 deg  R = 0.93 SL^-0.30 per s moving     straight run D = 2.14 SL^1.16 cm

With each species' own residual, read off Fig 3 (labels where the species or its near relative is in the set; +-25%):

| Ours (TL cm) | stand-in | speed cm/s (TL/s) | sharp turns /s | run cm | our cruise TL/s |
|---|---|---|---|---|---|
| chromis 5.8 | *C. viridis* itself | 24 (4.1) | 1.3 | 14 | 1.6 |
| anthias 6.8, dascyllus 6, clownfish 7 | fit only | 11-12 (1.8) | 0.55 | 14-17 | 1.5-1.6 |
| cleaner wrasse 8 | itself | 22 (2.8) | 1.2 | 15 | 1.8 |
| wrasse 14 | *T. lunare* itself | 37 (2.6) | 0.8 | 37 | 1.9 |
| bannerfish 16.5 | *Chaetodon auriga* | 25 (1.5) | 0.55 | 41 | 1.1 |
| surgeonfish 18.5 | *A. thompsoni*, *Ctenochaetus* | 28 (1.5) | 0.37-0.51 | 32-67 | 1.5 |
| fusilier 23 | *Caesio xanthonota* | 53 (2.3) | 0.22 | 138 | 3.2 |
| angelfish 28 | *Pygoplites* | 19 (0.7) | 0.21 | 54 | 0.9 |
| parrotfish 30 | *Chlorurus sordidus* | 47 (1.55) | 0.36 | 89 | 1.4 |
| grouper 45 | *Cephalopholis argus* itself | 50 (1.1) when it moves | 0.41 | 85 | 0.6 |
| trevally 50 | *Caranx melampygus* | 59 (1.2) | 0.17 | 221 | 1.5 |
| snapper 23, sweetlips 42 | fit only | 34, 57 when they move | 0.39, 0.32 | 63, 126 | 0.9, 0.6 |

Checks: in a flume *C. viridis* swam 17-24 cm/s through the water, anthias 13-22, dascyllus 12-22 [genin23] VERIFIED, so for these
three use 16-20 cm/s, not the plain fit. Fulton 2005 [fulton], steady straight swimming only: surgeonfish 30-69 cm/s, wrasses and parrotfish 20-56,
damsels 10-36 (1.7-6.6 TL/s) VERIFIED; field speed is 83% of flume maximum there, 70% for fin and 50% for tail
swimmers in a wider review [fulton07] REPORTED. Turning: damsels and butterflyfish turn faster than surgeonfish and
wrasses; to turn faster they go from fins to body and tail, and the radius does not change [gerstner] REPORTED.

**Kick statistics**

| | value | animal | status |
|---|---|---|---|
| kick interval | ~0.5 s, up to 1.5 | 3 cm tetra | VERIFIED [calovi] |
| kick length; peak speed | 70 mm (2.3 BL); 140 mm/s (4.7 BL/s) | same | VERIFIED |
| coast decay time | 0.80 s (tetra); 0.37 s (zebrafish, friction 2.7 /s) | 3 cm | VERIFIED [calovi][harpaz] |
| speeding up; slowing down | 200 +- 104 ms (sigmoid); 250 +- 160 ms (exponential) | zebrafish groups | VERIFIED [harpaz] |
| when it turns | at kick onset; almost none in the coast | both | VERIFIED |
| heading change per kick | 0.35 rad x N(0,1) alone, 0.45 in pairs | tetra | VERIFIED |
| slow fish turn widely, fast fish go straight | concentration = k step^d (Kent distribution), wider sideways than up and down | stickleback, 60 fish | VERIFIED [pike] |
| speed keeps its level | autocorrelation 0.81 over 0.1 s; gamma steps | same | VERIFIED |

The stickleback model passed a test with live fish: they did not tell its tracks from real ones (p 0.86) but did reject
stilted ones (p 0.002). For steady swimmers in 3D the jump walker for zebrafish is typed-in ready [jptw] VERIFIED:
`dw = -3.32 w dt + 3.00 dW + jumps(size 3.27 rad/s, 0.42 per s)`; speed `dv = 0.26(4.49 f(w) - v)dt + 0.62 sqrt(v) dW` cm/s, slowing as it turns.

**Which to believe.** Tanks give kick shape and timing (small bare tanks, 3 cm fish); the reef gives how far and how often. They
agree well: Calovi's kicks are 2.3 BL and Satterfield's straight run is 2.5 BL for chromis. So one or two kicks make a run,
and a sharp turn comes every second or third kick.

## 3. Walls, rock, glass

- Calovi [calovi] VERIFIED: near a wall noise shrinks, `dphi = 0.35 g (1 - 2/3 f)`, and a turn away is added,
  `gW sin(th)(1 + 0.7 cos 2th) f`, `f = exp(-(r/2BL)^2)`; gW 0.40 down to 0.10 as the tank gets flatter (0.15 with company). th = angle between
  heading and the wall normal; r = distance.
- **The part worth taking: the rejection rule.** Draw the whole kick; if the point `l + lc` ahead (lc about 1 BL) is outside, draw
  again; after many failures draw from the full circle. With our distance field: 6 candidate headings per deciding fish, sampled in one
  batch at half and full reach; take the first clear one, else turn along the rock's normal. This *plans* clear of rock, so the
  existing push-out seldom acts, and the push-out is one of the things that shoves fish sideways or backwards.
- Tu [tu94] VERIFIED: a collision box round the fish; size of box = timid or bold. Use 1.0-1.5 BL ahead for damsels, 0.5 BL for wrasses
  and cleaners, which go through holes (GUESS).

## 4. Current and swell

**Facing the flow** (*Pseudanthias*, *Dascyllus marginatus*, *Neopomacentrus*; [genin24] VERIFIED, U in cm/s, 3-21):

    variance of body angle to the flow, deg^2:   anthias 2107 - 644 ln U      dascyllus 1358 - 419 ln U
    SD:  anthias 37, 31, 26 deg at 3, 6, 9 cm/s; dascyllus 30, 25, 21.   Below 3: any direction (GUESS).  Chromis: use anthias (GUESS).

Reefs where *C. viridis* lives flow at 14 cm/s on average, 5-30 for 86% of the time; it feeds most at 25 and spends 4-7x the energy
of steady swimming, because it starts, brakes and turns all the time [ishi] VERIFIED.

**Swell.** Net flow on a sheltered crest 6-12 cm/s, lagoon 17-25, exposed 24-60 [fb05] REPORTED. Our water reaches 0.27 x 0.87 = 23 cm/s at its peak:
an exposed reef. Most fish turn parallel to the flow and use more fins when it is rough [heat] REPORTED.
At each reversal, in a swell-like flume at 0.1-0.3 Hz ([marc] Fig 2.9, VERIFIED):

| | turns round to face it | otherwise |
|---|---|---|
| ***Amphiprion ocellaris*** | 90-100% | - |
| tail swimmer (*Kuhlia*) | 72-100% | - |
| surgeonfish (*Ctenochaetus*) | 5-26% | paddles backwards on the pectorals, beating them faster |
| triggerfish | 4-58% | backs with dorsal and anal fins |

All of them moved *before* the reversal. With more room the same surgeonfish did turn every time [schak] VERIFIED. **So true backing-up
exists but is slow, short, with visible rowing pectorals, in surgeonfish, angelfish, butterflyfish, wrasses; never in fusiliers,
trevally, snapper, sharks, rays.** A small fish sliding tail-first with still fins is never right.

## 5. What they do

**Picking plankton** ([genin23] VERIFIED; figures at 10 / 15 / 20 cm/s)

| | chromis | anthias | dascyllus |
|---|---|---|---|
| strike distance cm | 5.9 / 3.4 / 2.7 | 4.9 / 2.7 / 2.5 | 2.8 / 2.4 / 1.8 |
| of it, up or down cm | 2.2 / 1.3 / 1.3 | 1.8 / 1.2 / 1.0 | 1.4 / 1.0 / 1.0 |
| strike lasts s | .54 / .35 / .28 | .85 / .49 / .39 | .97 / .50 / .40 |
| through the water cm/s | 17 / 20 / 24 | 13 / 17 / 22 | 12 / 17 / 22 |

Sees prey 7-11 cm off, within about 20-25 deg of the nose; strikes run 65-77 deg off the flow; downstream strikes are rare; wide ones take
twice as long. Strikes come 0.5-2 s apart: 0.3 per s in thin food, 0.8-0.95 in thick. Sequence: face the current, wait or creep up,
strike, suck, carry on up. **Our darts (1-3.2 BL, then a pause of up to seconds) are the wide strikes, which should be the rare tail.**
Tilt: aim the body along the strike; atan(vertical/horizontal) gives 25-45 deg, back to level in 0.3 s (derived).

**Grazing.** Powder-blue tang itself [leuco] VERIFIED: bite 0.42 s; gape shuts on the weed, head lifts ~5 deg, body nods down and back,
small sideways flick of the head, second gape; pectorals swing from holding back to sweeping forward. Zebrasoma [pere]
VERIFIED: head-down, near perpendicular to the rock; mouth widest 0.07 s before contact; flick 0.08 s after it, about 10 deg; tail goes to the same side as
the head in 31 of 40 bites (a C, so use body bend, not tail beat). Rates: *Chlorurus sordidus* 75 +- 32 bites in 5 min, forays of
6.3 +- 2.1 bites [parrot] VERIFIED; other surgeonfish ~17,000 bites and ~1,900 chases a day, 10% of time spent on defence [craig] REPORTED. A foray ends
when the head comes up past 45 deg and it swims off [nash] VERIFIED. So surgeonfish: ~25 bites and 2-3 chases a minute (derived for a 12 h day).

    bite at tc:  pitch  -60..-80 deg (tang), -30..-45 (parrotfish);   0.07 s before tc: v -> 0 with pectorals forward
                 tc+0.08: bend +-0.35 (random side), yaw +-10 deg, gone by tc+0.25;   back off 0.1-0.2 BL over 0.2 s on the pectorals
                 next bite after 0.4-0.8 s, within 0.5 BL; after N ~ 1 + Poisson(5.3) bites lift the head, swim a run D, start again

**Cleaning.** Undisturbed video: a clean lasts 7.6 +- 1.2 s (4.4 s with divers near); 1.5 poses a minute at a station; a cleaner is chased for
2.3 s [cryan] VERIFIED. 70-88% of client species pose [bans] VERIFIED. Draw from a lognormal, median 6 s, sigma 0.7; our 14-36 s is the long tail. Pose = head- or
tail-stand with gills flared [bans] VERIFIED; 45-75 deg, nearly still, slowly sinking (GUESS). Cleaner: short jerky swims along the client's side, head nudges,
and a dance that bobs the tail end up and down (REPORTED; 2-3 Hz, pitch +-12 deg GUESS).

**Chases.** Straight rush at a neighbour that came within the territory, 3-5 BL/s, 0.5-1.5 s, ends at the border, then a curve
home; the other flees ~1.2x faster and stops within 1 m (GUESS throughout; only daily counts were found).

**Courtship.** Damsels (chromis, dascyllus): the **signal jump**: the male rises, then swims fast downwards towards his nest, over and over [dasc]
VERIFIED as a description. No heights or rates found. GUESS: up 0.3-0.5 m at 2 BL/s, down at 5-6, 3-6 in a bout. Male anthias: U-shaped dives above the harem with
fins spread, near dusk (REPORTED); depth 0.3-1 m GUESS.

**Hiding and emerging.** Colony dives into the coral as one; first out are few, head first, stop at the edge, then the rest over 5-60 s; the
bigger the scare the longer (GUESS from general habit; the predator note owns this). Surge itself slows escape 1.9-2.4x in slender and
middling damsels [roche] VERIFIED.

**Hovering** (13 species with *C. viridis*, [hover] VERIFIED). Path of each fin tip per second: pectorals 1.2-1.6 BL (up to 2.5), tail 0.5 (deep-bodied) to
1.0 (slender), dorsal 0.6, anal 0.5, pelvic 0.25. Left and right pectorals mostly alternate (140-180 deg), sometimes together. Roll averages 4 deg,
pitch 2, never over 10. Tail half-amplitude = path / (4 f): 0.5 BL/s at 2.5 Hz = 0.05 BL = **strength 0.5**.

## 6. Species: what a diver sees

Numbers without a tag come from section 2 or are GUESS; the habit column is general diving knowledge, REPORTED.

| Animal | What it does | Kick s | Gait | Holds still |
|---|---|---|---|---|
| anthias | loose veil over a coral head, nose to the current, each fish swimming up and across, darting and falling back; the male patrols the edge, rushes, U-swims | 0.5 | tail kicks, fins between; forked tail always busy | 5% |
| chromis | tighter ball by one branching coral, quick, the most turns of any fish here; drops in as one | 0.45 | pectorals; tail in kicks | 5% |
| dascyllus | closest of all to its coral, within 0.3-0.5 m; bobbing, fussy, chases, signal jumps | 0.45 | pectorals; tail in kicks | 10% |
| clownfish | waddling swim on the spot in and over the anemone; turns round to face each surge; short rushes at the glass or a neighbour | 0.5 | big slow tail and body waggle with rowing fins | 0%, never still |
| cleaner wrasse | jerky up-down swims along a client, darting between | 0.4 | pectorals | 0% |
| wrasse (*T. lunare*) | flies on its pectorals with body straight, never stops, constant changes of course, peers sideways at holes | 0.7 | pectorals beating, tail trailing; tail when it bolts | 0% |
| powder-blue tang | rows along its beat, tips head-down to bite in runs, tilts its side to rivals, chases | 0.9 | pectorals; tail in chases | <5% |
| bannerfish | pairs, stately, one follows the other, upright, small pecks | 0.85 | pectorals plus gentle tail | 5% |
| emperor angelfish | slow, glides from hole to hole, turns broadside, stops to look, pecks sponge | 1.1 | pectorals | 10% |
| parrotfish | steady rowing flight, stops, head down 5-7 crunches, a cloud of sand, off again | 1.1 | pectorals, tail trailing | <5% |
| fusilier | a river: steady, few turns, whole school curving | steady | tail always | 0% |
| trevally | long straight passes, sudden arrival, banks as it turns | steady | tail, stiff body, fast small beats | 0% |
| snapper | group hanging in the lee, slow drift, all facing one way, shuffling places. A Caribbean relative rests ~54% of the day [snap] REPORTED | 1.5 | slow tail sculling | 50-60% |
| sweetlips | hangs under a ledge by day, fans its fins; feeds at night | 2 | fins; body wave to move | 70-80% |
| grouper | sits on or just over rock, eyes follow; a short glide to a new perch; one lunge now and then. Among the few that hold station >10% [satt] | 1.5 | tail for a few beats, long glide, pectorals out as brakes | 80% |
| reef shark | never stops, long shallow curves, slight head sway opposite the tail | steady | whole-body wave | 0% |
| eagle ray | slow flaps with pauses to glide, banks to turn, wings held a little up when gliding | steady | wings ~1 Hz | 0% |

**Shark constants** (wild, unprovoked): *C. perezi* 0.36 +- 0.06 BL/s, tail 0.53 +- 0.08 Hz, peak-to-peak 0.20 +- 0.06 BL, head yaw 0.62 Hz and 0.11 BL peak-to-peak [kaj] VERIFIED; *C. limbatus*
0.75 BL/s, 0.82 Hz, 0.24 BL [port] VERIFIED. **Speed goes up through amplitude, not frequency** in *C. perezi*. Sandbar shark: climbs and sinks at 11 deg, 0.65 Hz, glides 13% of
the way down [sand] VERIFIED. For ours (1.45 m): 0.45 BL/s, 0.6 Hz, **strength 1.0 (0.10 BL each side)**, not 0.35 + 0.9 v; head sways about half the tail.
**Eagle ray:** no measured beat for the species found; other gliding rays cluster near 1 Hz REPORTED; glides with wings held still in a slight V [ray] VERIFIED.

## 7. Animation and artificial-life models compared

| | What it is | Take | Leave |
|---|---|---|---|
| **Tu & Terzopoulos 1994** [tu94] VERIFIED | mass-spring fish; intention generator over eight routines; hunger, libido, fear | the order avoid > escape > (school) > eat or mate > wander; **one-item memory**; persistence threshold before changing target; turn = quick bend of the front one way, slow release; pectorals brake; big turns as several small | the springs; it lets fish back up freely |
| Terzopoulos 1999 [terz] VERIFIED | overview, adds learning and cognition | nothing new for motion | |
| **Satoi 2016** [satoi] VERIFIED | 12 swimming styles in one planner. Repeats: where to go (Gaussian target, clipped by walls, neighbours, predators), then how to swim (speed now x speed wanted -> form), then swim one Motion Unit | **the skeleton of the model below**: decide per unit; heading spread that **grows with speed so slow fish do not spin**; form table; oxygen debt that ends a sprint; bow-like body bend for turns in every style | 82 ms for 500 fish as published: use arrays |
| Stephens, Pham & Wardhani 2003 | hunger and fear choose a routine; 50 fish | same idea as Tu, no more | REPORTED, paper not reached |
| Gates 2001 [gates] VERIFIED | steady wave, rapid start (L bend and back), turn (one maximum bend), simple thrust | confirms three body shapes are enough | |
| Calovi, Harpaz, Pike | fitted to real fish | the numbers inside each kick | bare tanks |
| Ozgur et al. | not found | | |

Biology and animation arrive at the same thing: **sense and decide once, burst, coast**. Satoi's unit has a fixed length (0.5 s adult,
0.1 young); ours varies, as in Calovi, or the crowd pulses in step.

## 8. The model to build

State added per fish: `age, T` (time in this kick and its length), `goal` (heading), `peak`, `tired`. Everything vectorised; only fish whose kick
has ended decide (about 1 in 30 small fish per tick), so decisions stagger by themselves.

**A. Intention** (the present Brain modes, 10 Hz). Order: avoid > flee > the current act (feed, graze, clean, chase, court) > potter. An interrupted act is
remembered once and resumed. Change: anthias, chromis and dascyllus potter (B) where they now HOLD; HOLD stays for snapper, sweetlips, grouper, posing clients and sleepers.

**B. Steering, once per kick.** x position, H home, R_h home radius, h nose, w(t) the water *that will really carry this fish* (current + swell x ride), g ~ N(0,1):

    T     = Tk exp(0.35 g - 0.06)                          Tk = 0.5 s (L/0.06)^0.5, at most 1.5
    d     = 0.8 h + 1.2 a min(|a|,1.5) + 1.0 up min(1, U/0.10) [with chance 0.7]      a = (H - x)/R_h,  up = -w/U
            + act (towards prey, bite, client, rival: replaces the rest)
    q     = v d/|d| - w(t + T/2)                           wanted over ground minus water = through the water
    dev   = wrap(angle(q) - yaw)
    turn  = clip(0.5 dev, +-0.6) + 0.35 g                  ordinary kick [calovi]
          = sign(dev) U(45,120) deg (either way if |dev| < 0.3)  with chance 1 - exp(-R T), R from section 2 [satt]
    goal  = yaw + turn;  redraw (up to 6) if the distance field is < 0.5 BL at half or full reach l + 1 BL [calovi]
    peak  = clip(|q|, 0.6v, 3v) / c x exp(0.3 g),   c = tau (1 - exp(-T/tau)) / T      so the mean speed comes out as wanted

In steady current add rheotaxis for pickers: `goal = upstream + N(0, SD(U))` (section 4) on half the ordinary kicks. Vertical: same kick,
pitch = clip(gain (y_home - y)/D) + 5 deg g, at most +-20 except strikes, dives, bites.
Steady swimmers (fusilier, trevally, shark, ray): no kicks; keep the persistent walker and school rules.

**C. Moving, every tick.**

    yaw  += (goal - yaw)(1 - exp(-dt/tr)),   tr = 0.07 s (L/0.07)^0.5,  rate at most 700 deg/s (0.07/L)^0.5
    kick  = peak x min(age/0.12, 1)  until 0.12 s, then peak x exp(-(age - 0.12)/tau),   tau = 0.45 s (L/0.06)^0.5, at most 1.5
    need  = max(0, -w(t + 0.15).h - 0.15 L)                swims out all but 0.15 BL/s of what would carry it backwards, 0.15 s early
    s    -> max(kick, need)   (0.08 s up, tau/2 down);  s >= 0
    x    += (s h + w) dt

  - **Nothing else may move the body.** No free slip; neighbour-avoidance is a turn or a change of speed. Fins may add up to 0.15 BL/s sideways and
    0.3 up or down, and to the rear only for surgeonfish, bannerfish, angelfish, wrasses, parrotfish: <= 0.3 BL/s for < 0.6 s, with pectorals at full strength (back-off after a bite).
  - **When the flow reverses** each fish turns round early (0-0.3 s before) with chance: clownfish 0.95, fusilier, snapper, grouper 0.85, damsels and anthias 0.5 (GUESS), surgeonfish 0.2, angelfish, bannerfish, wrasse 0.3 (GUESS).
  - To come back to a spot: swim to it nose first, or let the water bring it slower than 0.15 BL/s.

**D. Gait** (Satoi's table; speeds through the water: Rest < 0.3 BL/s, Slow to ~3.2, Fast above):

| now -> wanted | fin swimmers | anthias, snapper, fusilier, trevally |
|---|---|---|
| Rest, Slow -> Rest, Slow | pectorals row, tail joins in at kick onset | tail |
| Rest -> Fast | C-start if escaping, else tail | same |
| -> Fast | tail, pectorals folded | tail, pectorals folded |
| Fast -> Rest, Slow | pectorals out as brakes | same |

    tail strength   kick (first 0.25 s): clip(0.5 + 0.12 peak/L, 0.5, 1);    chromis, dascyllus, anthias coasting: 0.25
                    hovering 0.5 at 2.5 Hz (deep-bodied), 0.8 (slender);     wrasse, parrotfish, surgeonfish cruising on fins 0.12-0.2
                    clownfish 0.7-1.0 at 2.3 Hz always;                      shark 1.0;   fusilier, trevally 0.8-1.0 beating, 0.1 gliding
    tail frequency  s/(0.7 L), at least 2.5 Hz (0.06/L)^0.4 when hovering
    tired           += (max(0, s - 5L)/L)^2 dt - 0.3 dt;   above ~8 no more Fast kicks until it falls to 2       (form [satoi], numbers GUESS)

Cruising on fins with a nearly still body is *right* for wrasse, parrotfish and tang. Rigid is wrong when they turn, bite, start or brake, which is where bend must come from.

**E. Body.** Drive bend from the turn still to come, so it leads the path and is let go slowly (Tu's turn, Satoi's bow):

    bend* = clip((goal - yaw)/1.2 rad, +-1)     rise 0.04 s (L/0.07)^0.5, fall 0.15 s (L/0.07)^0.5
    plus bite flick (section 5); C-start = +-1 for 0.05-0.1 s, then the opposite half as strong
    hover: roll 4 deg, pitch 2 deg, slow and random;   yaw recoil 1-2 deg at the tail beat, opposite to the tail

A 20 deg kick then bends 0.3, a 70 deg turn bends fully. Wire format unchanged. One limit: the feed carries one pectoral phase, mirrored, so the alternating hover stroke
cannot be shown unless the sign of a spare value or a species flag puts the right fin half a beat behind.

**MEASURED: prototype of B and C** (numpy, plan view, open water, 200 copies x 55 s, home pull, 4 cm/s current, no rock or neighbours):

| | swell carried | tail-first >0.25 BL/s | mean through water BL/s | sharp turns /s | strays (rms m) |
|---|---|---|---|---|---|
| chromis, nothing cancelled | 0.55 | 11.6% | | | |
| clownfish, nothing cancelled | 0.55 | 19.1% | | | |
| chromis, `need` only | 0.55 | 1.8% | 2.2 | 0.9 | 0.25 |
| clownfish, `need` only | 0.55 | 3.1% | 1.4 | 0.8 | 0.19 |
| all seven species, `need` + aiming off | 0.55 | 0-0.13% | 1.0-3.6 | 0.3-0.96 | 0.2-1.2 |
| ten species at field speeds, both | 0.55 | 0-0.07% | 1.1-5.5 | 0.3-1.1 | 0.2-2.0 |
| the same | 0.25 | 0.00% | 1.0-4.7 | 0.3-1.1 | 0.2-2.0 |

Cost 1-3 us per fish per tick there, so roughly 0.5-1.5 ms for 500; the distance-field redraws are extra and not measured. What it did **not** fix: small fish still
slide *sideways* over 0.5 BL/s 60% of the time at 0.55, 35-40% at 0.25. At the present 0.05 that is a small matter, but then no fish shows the swell.
**Recommended carry: 0.15-0.25 for anthias, chromis, dascyllus, clownfish; 0.05-0.1 for the rest** (a stand-in for sheltered water, 3.5-6 cm/s; GUESS, by eye). At field speeds the mean overshot the
wanted 3.4 BL/s for chromis (4.7-5.5), because aiming off adds speed: start chromis at 16 cm/s. Turning at the reversal made no difference to tail-first travel in the prototype; it is for looks.

**Order of work:** C's rule and E first (they answer both complaints), then B for the three damsel-like species, then D's strengths, then bites and strikes, then courtship.

## 9. Pass marks (24 s of the real World, the same two scripts)

- Tail-first over 0.25 BL/s: under 1% of the time for every species, and no run longer than 0.3 s; over 0.4 BL/s never, outside a bite.
- Anthias, chromis, dascyllus: median speed through the water 1.5-3.5 BL/s (now 0.03); under 0.3 BL/s for less than 10% of the time. Sharp turns 0.5-1.3 per s.
- Tail strength, median: chromis, dascyllus, anthias >= 0.3; clownfish >= 0.7; shark 1.0. Body bend 90th percentile >= 0.5, and sign of bend = sign of the turn that follows 0.05-0.2 s later.
- In a 5 cm/s current, SD of the three pickers' heading about upstream 25-45 deg: not all one way, not random.
- Kick starts across a colony spread evenly in time (no pulsing).

## 10. Not found

Chase speeds and lengths; signal-jump height and rate; anthias U-swim numbers (Popper & Fishelson 1973 is the source to get); clownfish time budget; *Aetobatus* wing beat; time budgets for *Cephalopholis argus*, sweetlips and our snapper; tail beat of blacktip and
grey reef sharks themselves (relatives used). Kick timing for any reef fish: scaled from 3 cm tetras by sqrt(L), GUESS. Fig 3 residuals of [satt] were read by eye. In [genin24] two species' lines may have
swapped labels in the 95th-percentile figure; the variances used here come from the table.

## 11. Sources

VERIFIED (read): [satt] https://fishlab.ucdavis.edu/wp-content/uploads/sites/397/2023/08/Satterfield-et-al-2023-Functional-Ecology.pdf |
[genin23] Ella & Genin https://www.frontiersin.org/articles/10.3389/fmars.2023.1327581/full |
[genin24] https://www.frontiersin.org/articles/10.3389/fmars.2024.1330477/full |
[ishi] https://pmc.ncbi.nlm.nih.gov/articles/PMC12579945/ | [calovi] https://arxiv.org/pdf/1703.03801 | [harpaz] https://arxiv.org/pdf/1703.03065 |
[pike] https://pmc.ncbi.nlm.nih.gov/articles/PMC10477313/ (code https://github.com/thomaswpike/fishsim, not read) | [jptw] https://pmc.ncbi.nlm.nih.gov/articles/PMC5223199/ |
[fulton] Fulton, Bellwood & Wainwright 2005 Proc R Soc B 272:827 | [marc] Marcoux 2016 thesis https://repository.hpu.edu/server/api/core/bitstreams/7efdb952-d155-4982-af55-33114f00cf4d/content |
[schak] Schakmann thesis https://repository.hpu.edu/server/api/core/bitstreams/4badab8e-106a-495c-aeed-f0357a03be41/content |
[hover] Di Santo 2025 https://doi.org/10.1073/pnas.2420015122 | [leuco] https://pmc.ncbi.nlm.nih.gov/articles/PMC10764775/ | [pere] https://par.nsf.gov/servlets/purl/10276352 |
[parrot] https://pmc.ncbi.nlm.nih.gov/articles/PMC5012275/ | [nash] https://researchonline.jcu.edu.au/23464/1/23464-nash-et-al-2012.pdf |
[cryan] Cryan 2025 (Osenberg lab pdf) | [bans] Bansemer 2002 | [roche] Roche 2021 preprint, EcoEvoRxiv 4115 | [dasc] https://orbi.uliege.be/bitstream/2268/1102/1/38dascyllus.pdf |
[kaj] https://par.nsf.gov/servlets/purl/10328655 | [port] https://par.nsf.gov/servlets/purl/10216518 | [sand] https://www.frontiersin.org/articles/10.3389/fmars.2018.00483/full |
[ray] https://pmc.ncbi.nlm.nih.gov/articles/PMC12934353/ (introduction) | [tu94] Tu & Terzopoulos, SIGGRAPH 94 | [terz] CACM 42(8) 1999 |
[satoi] https://www.entcomp.iit.tsukuba.ac.jp/en/project/unified-motion-planner/ | [gates] UBC TR-2001-19

REPORTED: [fulton07] Fulton 2007 Coral Reefs | [gerstner] https://doi.org/10.1139/z99-086 | [fb05] https://doi.org/10.4319/lo.2005.50.1.0255 | [heat] Heatwole & Fulton 2013 | [craig] Craig 1996 |
[snap] https://core.ac.uk/download/484061842.pdf (page refused; search summary only)

Prototype: `/tmp/claude-1000/s/596977375432/scratchpad/motion/ib-proto/{proto,proto2,field,look}.py`, picture `look.png` (scratch, will not last).
