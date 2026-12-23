# Body and fins: how the cast bends, beats and brakes

Read 23 Dec 2026. V = read in the source (paper text or its figure), M = I fitted it from the authors' published data or figure,
R = reported (abstract or quoted by another paper), GUESS = mine. s = 0 snout to 1 tail tip; L = body length; curvature K in 1/L
(a radian of bend per body length). Sources are numbered and listed at the end. Nothing here has been run in the aquarium; the
curvature model in section 1 was checked in numpy against a filmed fish, with the errors given.

## 0. What to change, most visible first

1. **Send the body's bend as three numbers, not one** (front, middle, tail curvature), driven by discrete turn pulses that run down
   the body. A turn is then: front bends in, tail swings the *other* way (S), tail follows (C or J), straight again. Section 1.
2. **Let the turn come from the bend.** Yaw rate = the bend in the front and middle of the body. Today yaw is worked out first and
   the bend is a lagged echo of it, so the body looks like a rigid thing being rotated.
3. **The tail either beats properly or not at all.** Amplitude hardly depends on speed (V [1]); only the beat rate does. A fish that
   is using its tail moves it 0.18-0.2 L side to side, +34% when accelerating (V [2]). Strengths of 0.05-0.15 describe no
   real gait. Slow is not "small beats": it is fins only, or a few full beats and then a glide.
4. **A fish holding its place is never still.** All its fins work all the time and the body stays nearly straight (V [3]). Pectoral
   tips cover about 1.6 L of path a second. Left and right fins are more often opposite than together.
5. **Going backwards is a real gait but rare and slow:** 0.2-0.7 L/s (mean 0.34), body straight, pectorals alternating, dorsal, anal and
   tail fins all beating at about 2 Hz (V [4]). So: cap it at 0.35 L/s, never without the fins showing it, and for further than
   about half a length turn round instead (the cut-offs are GUESS).
6. **The shader pins the snout** (`Bend*35*s*s`), so the head never turns in. It must bend about the centre of mass (s = 0.38).

## 1. The body model

### Why curvature pulses

- Every routine and escape turn is built from independent head-to-tail "curvature pulses", which can be linked in series; size and
  duration of the pulse set direction change and acceleration (R [5]; V in the follow-up [6], which adds "straight is the natural
  state; swimming, turning and gliding are pulses"). [6] drives a robot with them, and finds them to recoil less and accelerate
  more than a constant bias added to the swimming wave, which is what one sine plus one bend is.
- The same idea in simulation: K = A(s) sin(2 pi t/Tp - 2 pi s/L) + A(s) sum_j b_j m((t - t_j)/Tp - s/L), where m is a clamped cubic
  bump of width 1/2 (V [7] eqs 14, 17, 18). Pulses simply add.
- Muscle fires along the whole body at once in a C-start, but the bend always runs tailward and later than the muscle (V [8]). The
  bending-moment wave runs at more than twice the speed of the curvature wave (V [9]). So the lag is body elasticity and
  water load, not nerves: it belongs to the body, whatever the brain asks.
- The tail's counter-swing is measured by two groups. Zebrafish routine turns: mid-body to the turn side while the tail bends the other way, then
  all one way, then straight (V [10], figures seen). Zebrafish C-turns: at t/T 0.15 and 0.28 "the caudal peduncle-to-tail region
  moves opposite to the overall bending direction ... passive deformation of the tail fin" (V [11]).
- Three nodes are enough: half of 44 species' swimming midlines need three straight segments and 83% fewer than five (V [12]).

### The pulse, typed in from a filmed turn

[11] Fig. 5 gives K(s) of a 156 degree zebrafish turn (T = 0.195 s) at eight moments. I read the curves off the figure (to about
0.2/L) and fitted three bumps. Worst error of the whole midline, any moment: **0.010 L** (M). Table is K / 6.27:

| t/T | K1 (s 0.30) | K2 (s 0.55) | K3 (s 0.80) |
|---|---|---|---|
| 0 | 0 | 0 | 0 (figure: -0.09, set 0) |
| 0.15 | 0.364 | 0.196 | **-0.581** |
| 0.28 | 0.721 | 0.782 | -0.052 |
| 0.41 | 0.771 | 1.000 | 0.484 |
| 0.51 | 0.465 | 0.875 | 0.889 |
| 0.64 | 0.123 | 0.501 | 0.862 |
| 0.82 | 0.006 | 0.228 | 0.527 |
| 1 | 0 | 0 | 0 (figure: 0.03, 0.08; let the last tenth ease out) |

Interpolate with a monotone cubic into a 65-row table once at start-up; per tick it is one lookup per live pulse.

**Size.** Largest bend angle along the body against the angle turned, 80 turns: `bend_max = 1.223 turn + 31.1 deg`, R2 0.84,
for 60-210 deg (V, printed on [11] Fig. 6c). The table at scale 1 is 202 deg of bend. So

    bend_max = 1.223 turn + 31.1       turn >= 60 deg
             = 1.74 turn               below (GUESS: joins it at 60; the paper's own small C-turns stay near 100 deg of bend)
    peak K   = 6.27 bend_max / 202     clip at 6.5: curvature tops out and longer turns use more of the body (V [11])

A 20 degree correction is then a peak K of 1.1, a 60 degree turn 3.2. Routine turns in the other zebrafish study: commonest angle 21 deg, 90%
under 70; turn angle goes with front bend (R2 0.69) and middle (0.64), not tail (0.01) (V [10]).
*Do not use "turn = K L"* (Danos & Lauder's simple model): their own fish turned 82 deg on average where it predicted 13 (V [13]).

**Yaw.** `yaw_rate = turn * max(K1 + K2, 0) / (0.770 * peakK * T)`: integrates to the turn asked for (0.770 is the table's own integral, M).
It peaks at 0.41 T. That the yaw follows the front bend is supported ([10]; bluegill reach top turning speed just before they
are most bent, V [14]), but this exact form is GUESS.

**Duration.** Hardly varies with angle (V [10], [11]). Zebrafish 0.1-0.4 s, commonest 0.2 (V [10]). For our sizes
`T = 0.25 (L / 0.07)^0.6 s` (GUESS): 0.25 s chromis, 0.45 surgeonfish, 0.6 parrotfish, 0.76 grouper, 1.5 shark. It lands near bluegill,
180 deg at 181 +- 41 deg/s fast and 96 +- 35 slow (V [14]), and bonnethead 150 deg/s, turning 37 deg at a time (V [15]).
Turns over about 70 deg by a calm fish: chain two or three pulses, each starting at 0.6-0.7 T of the one before; two slots per fish, added.

**Long curves** (circling shark, school wheeling) are not pulses. The body lies along its path, each part where the head was:

    hold_1 = clip(yaw_rate L / max(v, 0.9 L), -2, 2)              low-passed at 0.1 L/v
    hold_2 follows hold_1, hold_3 follows hold_2, each a first-order lag of 0.25 L / max(v, 0.9 L)
    K_j = clip(hold_j + sum of pulses, -7, 7)

Feed `hold` only with the yaw rate that did not come from a pulse, or the turn is counted twice. The lag needs `1 - exp(-dt/tau)`, as `ease` does.

**Escape.** Same table, squeezed: 0-0.41 T is stage 1. T = stage 1 / 0.41; then an opposite pulse of 0.5-0.7 the size, starting at 0.5 T,
for stage 2 (bluegill head: 3.6 deg/ms in stage 1, 2.5 deg/ms the other way in stage 2, V [16]).

**Braking and backing.** Braking adds an S: K = (0, +1.5, -1.5) for the last 0.10-0.12 s (S-shape and time V [17]; size GUESS).
Backing: K = 0.

### What the vertex shader computes

Per fish: `Phase, Amp` (tail beat), `K1 K2 K3`. Bumps are raised cosines at c = 0.30, 0.55, 0.80, half width W = 0.25. They have closed integrals,
and four steps along the midline are enough. Checked against exact integration in the mass frame, all eight moments of
the 156 deg turn: worst error of the midline 0.014 L (M). Without the clamp on the first `dot` it is 0.04 L at full bend.

    // bend angle from the snout to s, rad
    float Bent(float s, float3 K) {
        float3 u = clamp((s - float3(.30, .55, .80)) * 4, -1, 1);
        return dot(K, .25 * (.5 * u + .5 + sin(PI * u) / (2 * PI)));
    }
    float a0 = clamp(dot(K, float3(.0183, -.0552, -.0107)), -.22, .22) - Bent(.38, K);     // the mass axis stays along the instance's nose
    float2 c = float2(0, dot(K, float3(-.0071, -.0046, -.0005)));        // midline, L: x tailward from s = .38, y
    float ds = (s - .38) / 4;
    for (int i = 0; i < 4; ++i) { float a = Bent(.38 + ds * (i + .5), K) + a0; c += ds * float2(cos(a), sin(a)); }
    float A = Bent(s, K) + a0;                                           // slope of the slice
    // the tail beat, laid across the bent midline
    float th = 2 * PI * (Phase - s * Wave.w), e = Wave.x + Wave.y * s + Wave.z * s * s;
    c += float2(-sin(A), cos(A)) * Amp * e * sin(th);
    A += atan(Amp * ((Wave.y + 2 * Wave.z * s) * sin(th) - e * 2 * PI * Wave.w * cos(th)));
    // mesh frame: x = 12 - 100 c.x, y = 100 c.y; turn the slice by Turn = -A (the present sign of Turn).
    // the pectorals' own fore-and-aft offset is added to x as now

- Signs: K > 0 brings head *and* tail to +y (the fish's right), so it turns right. That is the sign of today's `bend`.
- The mass constants assume mass spread as exp(-((s - 0.37)/0.2)^2), centre 0.38. Measured centres: bluegill 0.40 L (V [18]) and 0.35 SL (V [16]).
  How much the constants change for other mass spreads was not tested.
- `Turn` stays the slice's rotation, so skin normals keep working. Bounds must grow: at K = 6 the tail comes 0.5 L out to the side.
- Length is kept because it integrates cos and sin. The present s^2 form stretches a fish as it bends.
- Cost: 5 sines and cosines per step more than now, per vertex. Not measured.

### The numbers to send: still 32 bytes

| Field today | Becomes | Notes |
|---|---|---|
| phase u16, amp u8 | same | amp 255 = the accelerating amplitude: put 1.34 x the envelope in species.json and send 0.75 for steady swimming |
| bend i8 | **K1**, i8 | +-127 = +-7 /L (step 0.055, under a degree of bend) |
| spare u16 | **K2, K3**, two i8 | same scale. Unused today |
| pect u16, pamp u8 | same | right fin's phase; brake = phase held with fins forward (0.75 in today's shader) |
| speed u16 | **fins** u8, **lead** i8 | nothing in the engine reads speed (checked: only the protocol test does). fins: 0 folded, 128 cruising, 255 erect. lead: left fin's phase ahead of the right, +-127 = half a beat: 0 together, 127 opposite |

K1-K3 are the must. fins and lead are the second step. Custom floats per instance go 12 -> 16 (K2, K3 with their last-frame values), 20 with
fins and lead; every one goes through the PreviousFrameSwitch, or TSR smears the tail. The version byte must go up on both sides together.
The plug-in mixes two ticks linearly, which is right for all of these.

What could avoid the plug-in change: deriving K2 and K3 in the shader from K1 and last frame's K1. It cannot make the counter-swing, so I advise against it.

## 2. The tail beat

### Envelopes, side to side amplitude halved for species.json

Fitted by me to the raw midlines behind [1] (Zenodo 4623882), medians per species. n (in brackets) is small.

| Ours | From | half_amp a, b, c | tail, side to side |
|---|---|---|---|
| snapper | *Lutjanus griseus* (3) | .037, -.115, .169 | .172 |
| sweetlips | *Haemulon aurolineatum* (4) | .023, -.093, .163 | .192 |
| trevally | *Caranx hippos* (3) | .027, -.115, .189 | .211 (a second set of 4: .128) |
| fusilier | *Decapterus macarellus* (5), likeness GUESS | .021, -.100, .167 | .198 |
| bannerfish, angelfish, surgeonfish | *Chaetodipterus faber* (1), likeness GUESS | .020, -.039, .086 | .178 |
| chromis, dascyllus, anthias, clownfish | all 44 species | .023, -.071, .139 | .18 |
| grouper | *Micropterus dolomieu*, likeness GUESS | .036, -.067, .140 | .18 |
| wrasse, cleaner, parrotfish (tail gait) | all species | .023, -.071, .139 | .18 |
| sharks | *Sphyrna tiburo* .036, -.095, .177 | see blacktip below | .234 |

The printed global curve is 0.05 - 0.13 s + 0.28 s^2 **side to side**, 60% of the variance (V [1]). Least movement is at s 0.2-0.33, not at the snout.

- **Wavelength** (V [1]): sub-carangiform median 0.93, eel-like 0.75, tuna-like 1.14. Trevally: crevalle jack filmed at 1.05, tail 0.178, hardly
  changing from 1 to 4 L/s, upper tail tip 13% more than lower (V [19]). **Change species.json's trevally from 0.74 to 1.05.** 0.74 is from an abstract on
  another jack.
- **Rate** f = v/(0.7 L). Strouhal check: f A / v = 0.18/0.7 = 0.26; measured median 0.29, quartiles 0.24-0.35 (V [1]). Good.
- **Accelerating:** tail amplitude steps from 0.181 to 0.244 L, about +34% whatever the acceleration, and head yaw from about 10 to 20 deg (V [2]).
  Deep fish reach 0.24, long thin ones 0.19 (V [2]). Raise amp to 1.0 within one beat whenever wanted speed is above actual by more than a tenth.
- **Kick and glide.** Kick then glide 0.16 s in small bluegill, tail returned to the midline, tail fin closing from 6.4 to 4.5 cm (V [20]).
  Bursts are about 3 beats then a glide in *Cymatogaster* (V [21]). Do not fade amp slowly: stop at the zero crossing.
- **Gliding speed** falls as 1/v = 1/v0 + h t, not exponentially; h = C S rho / 2m with C about 0.024 for adults (V [22]).
  A fish of mass 0.011-0.02 rho L^3 and skin area 0.45-0.7 L^2 has S rho/m near 40 / L, so h is about **0.5 / L** (GUESS from those shape
  figures): with v in L/s, `v = v0 / (1 + 0.5 v0 t)`, half speed after 2/v0 seconds. At 2 L/s that is 1 s, close to the notes' 0.8 s; but a slow glide lasts
  longer and a fast one brakes sooner than an exponential says. Fins held out add drag on top.

### Who swims how

| Fish | Slow (most of the time) | Tail takes over at | Then |
|---|---|---|---|
| dascyllus, chromis, clownfish | pectorals, opposite below about 3 L/s and together above (juvenile *Pomacentrus pavo* and 10 other reef species, R [23]) | 8 L/s in juveniles (R [23]); short bursts well below that when they dart (GUESS: any wanted speed over 3 L/s) | fins tucked, full beats, glide |
| anthias, fusilier | tail, small steady beats of full amplitude, pectorals open and shut to steer (GUESS) | always | kick and glide |
| parrotfish | pectorals together; under about 1.5 L/s only unsteady manoeuvring | 3-3.5 L/s, burst and glide with fins flat, under 10 min (V [24]) | |
| wrasse, cleaner wrasse | pectorals up and down, 1-6 L/s in *Gomphosus* (R [25]) | about 5-6 L/s (GUESS from the top of that range) | |
| surgeonfish | no measurements of *Acanthurus* found. Family splits into deep-bodied, wing-finned pectoral swimmers and shallow, high-aspect-tail ones (V abstract [26]); treat as pectoral with frequent tail strokes (GUESS) | 2.5 L/s (GUESS) | |
| bannerfish, angelfish | pectorals; tail strokes to start and turn (GUESS) | 2 L/s (GUESS) | |
| snapper, sweetlips, grouper | kick and glide; pectorals to hold (GUESS) | always | |
| trevally | tail always; turns gliding with the tail as rudder, or ratcheting (bluefin tuna up to 302 deg/s, R [27]) | | |

Bluegill, a generalist, spend under 10% of their time in steady tail swimming (V [14]). A pectoral swimmer's body wave between strokes should be
**zero to 0.2** of the envelope, not constant 0.1: the visible motion is in the fins.

### Sharks

**Blacktip reef shark itself**, about 1 m, u in L/s (V [28]):

    side-to-side tail A/L = 0.20 - 0.023 u     wavelength/L = 1.29 - 0.17 u     stride/L = 0.77 - 0.062 u     f = u / (0.77 - 0.062 u) Hz
    mean fish: 0.80 L/s, 1.13 Hz, A 0.18, wavelength 1.07

This contradicts the earlier notes (from *C. perezi*, a free shark with a fixed 0.53 Hz and amplitude carrying the speed). The perezi was swimming slowly, 0.36 L/s. At
0.36 L/s the blacktip equations give 0.48 Hz, so both agree on rate there. Use the blacktip equations, amplitude nearly constant.

- Head swings: least movement near s 0.2, steepest rise from 0.5 to 0.7 (V [28] figure). half_amp `.036, -.095, .177` scaled by 0.18/0.234 = **.028, -.073, .136**; waves along
  the body 1/1.16 = 0.86 at 0.8 L/s by the equation (1.07 measured mean gives 0.93). The present head value .055 (0.11 L side to side) is twice this.
- Nose up at low speed: 11 deg at 0.5 L/s to 0.6 at 2 L/s; 22 up when rising, 11 down when sinking (V, leopard shark [29]).
- Turns: bonnethead mean 150 deg/s, 37 deg at a time, tightest radius 0.37 L; body bend is the main thing, pectorals turn 15-35 deg in all, inner more
  (V [15]). That the tail's long upper lobe leads the lower is common knowledge I did not find measured in what I read (GUESS lag 0.03-0.05 of a beat).
- Escape, newborn blacktips: stage 1 about 90 deg, 1670-1840 deg/s, radius 3-11% L, pectorals spread one after the other, where bony fish press theirs flat (V [30]). An adult should be slower (GUESS 300-400 deg/s).

### Eagle ray

No *Aetobatus* kinematics found in any search; all of this is from relatives.
- Cownose: about 1 Hz whatever the speed, tip travel 0.6-0.9 of a half span (R, Heine, via [31]); 0.11 m at 1 Hz and 0.6 m/s for a 0.5 m span (R [32]); 1.47 L per beat, 0.64-1.25 Hz (R [33]). Manta 1.5 L per beat, 0.15-0.45 Hz (R [33]).
  The two amplitudes disagree by half: 0.11-0.225 disc widths each way. species.json's 0.15 sits between. Keep it.
- *Java cownose*: speed follows fin speed, amplitude and rate together; the tip draws a figure of eight (V abstract [34]).
- Glides with wings **up**, about 35 deg from level, tail as the stabiliser (V [35]). So Pamp = 0 should not be a flat disc: hold +0.25-0.35 half span at the tip, with the beat added on top.
- Turns: manta top fifth 43 deg/s, radius 2 m (R [36]). Bank into it, inner wing down (angle GUESS 25-40).

## 3. Fins

**Pectorals, straight swimming.** Down and forward, flip, up and back, then a pause flat against the body (V [37]); bluegill show no pause
at their lowest speed (V [38]). Furthest out and furthest down come together (V [38]). Bluegill 1.2 to 2.1 Hz over 0.3 to 1.0 L/s, tip out by 0.30-0.76 of a ray (V [38]).
Surfperch: amplitude levels off at 0.35-0.40 L and then only rate rises (R [39]), to about 2.6 Hz at 2.2 L/s (V [21]).
Wrasse: stroke plane 20 deg from vertical, thin figure of eight, leading edge down on the way down (R [25]). High narrow fins (wrasse, parrotfish, surgeonfish) flap up and
down; broad ones (damsels, angels) row more fore and aft (R [40]).

Rates for our sizes, cruising: `f_pect = f1 (0.07 / L)^0.5 (0.6 + 0.4 v/L)`, f1 = 4 Hz. GUESS; it gives a 24 cm parrotfish 2.2-3.9 Hz over 1-3 L/s, where 2.4-4 Hz over 40-80 cm/s was measured (V [24]).

A stroke the shader can do, per side, k = 2 pi (Pect +- lead/2), R = reach (all angles GUESS, set to look like the above):

    out  = 70 deg * Pamp * (0.65 + 0.35 cos k)                angle away from the flank
    up   = 40 deg * Pamp * sin k                              up and down along the stroke plane, tilted 20 deg (flapper) or 60 (rower) forward from vertical
    feather = 30 deg * Pamp * cos k                           about the leading ray; tip lags the root by 0.08 beat for the ripple
    rest direction = straight back along the flank; Pamp 0 = folded flat

The present shader only sweeps fore and aft, both fins together, with a small ripple up and down. It never truly folds or flaps.

**Holding still.** Path covered by the fin tips per second: pectoral 1.6 L (up to 2.5), dorsal 0.6, anal 0.5, pelvic 0.25, tail 0.5 (1.0 in slender fish).
Left-right phase falls in two groups, 0-45 deg or, more often, 140-180. Body roll under about 4 deg, pitch under 2 (V [3]; *Chromis viridis* is one of the species). With a tip path of 0.4-0.5 L a beat that is
3-4 Hz (arithmetic on a GUESS amplitude). The tail fin's slow scull: Amp 0.25-0.3 at 1-1.5 Hz, no more; soft dorsal and anal ripple at 2 Hz.

**Turning on the fins** (slow turn, 0.5 L/s): outer fin strikes first and fast, the inner one waits until it returns; 26 +- 4 deg in one stroke (V [41]). In fast bluegill turns the *inner* fin beats
harder and faster, and slow turns use them equally (V [14]). They do not agree, so: outer first, equal size. Reef fish turning faster change from fins to body and tail, with the radius unchanged;
damsels and butterflyfish turn faster than surgeonfish and wrasse (R [42]).

**Braking.** From 72 cm/s, up to 5 m/s^2, all in the last 0.10-0.12 s: both pectorals swing forward to 70 deg, fastest in the last 0.05 s, body in an S, tail and median fins turned
to opposite sides (V [17]). Tail lobes splay to opposite sides; stopped in 0.06 s (V [20]). This is the cue missing when ours arrive at a spot.

**Median and tail fins.** Dorsal and anal are largest at 0.5-1 L/s and in manoeuvres, reduced at 1.5-2.5; still below about 1.5 L/s when swimming steadily, then beating in time with the body
(V [43]). In an escape spines and soft fin rise at once and are full by the end of stage 1 (V [16]).

    fins = 0.5 + 0.5 turning_or_braking - 0.5 smoothstep(1.2, 2.5, v/L), 1 in an escape, 0.25 in a fast glide

The shader needs a mask it can use: G already marks membrane for all fins. Median-fin vertices are those with G > 0, R = 0, near the midline plane. Fold = pull them toward the body by
up to 30% of their height (30% is the tail's measured closing, V [20]); ripple = `0.03 L * G * sin(2 pi (ripple phase - 1.5 s))` sideways, one beat for the
tail, 2 Hz when hovering (size GUESS). Body height at each s is not in the mesh, so folding needs a root height baked in a spare UV or colour channel.

## 4. Escape starts

| Animal | Numbers |
|---|---|
| ***Chromis viridis*** | both stages 42 ms, 33 mm covered in it; first fish react in 7.5-12.5 ms, others 68-308 ms (V [44]) |
| bluegill | stage 1 35 ms, stage 2 18-29 ms, peak 3150-3600 deg/s, 104 deg, 1.4 m/s (V [16], [45]) |
| *Polypterus* | stage 1 61 ms, K up to 6.4/L, 130 deg, 21-206 (V [46]) |
| catfish | stage 1 77 deg (V [47]) |
| dogfish | 434-1023 deg/s peak (R) |

Peak turning rate falls and duration rises with length (R, Domenici & Blake 1997; the regressions are behind a paywall). For our cast: stage 1 = `0.025 + 0.09 L` s (GUESS through chromis, bluegill and blacktip pups):
0.03 s small fish, 0.05 snapper, 0.065 grouper, 0.16 shark. At 60 Hz a chromis stage 1 is two ticks: start the pulse on the tick, do not wait for the next brain slot.
"Shape" of an S-start (tail and head to opposite sides, forward, for strikes by grouper): use K = (+3, 0, -4) for 0.05-0.1 s then the escape's stage 2 (GUESS; no source read).

## 5. Lean and tilt

- Bony fish at rest: roll under 4 deg, pitch under 2 (V [3]). Posture is hardest to hold at low speed (R [48]).
- Bank angles in reef-fish turns: nothing measured found. Keep 10 deg for bony fish, 15-25 sharks, 25-40 rays (GUESS).

## 6. Corrections to `Aquarium build/animals.md`

1. "Bend = clip(0.5 wL/v)": one scalar cannot make the S or the travelling bend. Replaced by section 1.
2. Jack wavelength 0.74 -> 1.05 (filmed crevalle jack).
3. Reef shark: use the blacktip's own equations; amplitude does not carry the speed.
4. Glide decay is 1/(1 + h v0 t), not exp(-t/0.8).
5. "One curve for all bony fish is right": right for modes, but species medians differ enough to use where we have them.
6. Accelerating +34% amplitude, and full amplitude whenever the tail is in use, were missing.
7. "Both fins together when cruising, alternate when hovering" (was GUESS): now measured, with the change near 3 L/s in young damselfish.

## 7. How to tell it is right (CPU only)

1. Plot the midlines of one 156 deg pulse beside [11] Fig. 5a and c: tail to the far side at 0.15 T, C at 0.41-0.51 T, hook at 0.82 T.
2. Over 40 s, side-to-side tail travel while the tail gait is on: 0.15-0.25 L for 90% of beats; none at 0.02-0.08 except hovering scull.
3. Share of time K3 has the opposite sign to K1 in the first quarter of a turn: nearly all turns.
4. Yaw integrated over a pulse within 5% of the turn asked.
5. Tail-first travel over 0.35 L/s: none, outside shoves by neighbours.
6. Head slope into the turn at t = 0.15-0.4 T, not after it.

## 8. Not found or not settled

- Full texts not reached (publisher wall, not worked round): Howe & Astley 2020; Walker & Westneat 1997 and 2002; Drucker & Jensen 1996; Rosenberger 2001; Domenici & Blake 1997; Domenici 2001; Hale 2006.
- The three-node table was fitted to, and checked against, the same single turn; no second turn was tried.
- The measured pulse is one 156 deg turn of an adult zebrafish. Scaling it to small turns and to deep-bodied or 1.5 m animals is a guess; deep bodies probably bend less.
- No kinematics for surgeonfish, anthias, bannerfish, clownfish, fusilier or eagle ray.
- GPU cost of the four-step loop; engine bounds for bent fish.
- animals.py was being changed by another builder while this was written; re-read it before building.

## Sources

1. Di Santo et al. 2021 PNAS https://sites.harvard.edu/glauder/files/2022/02/DiSanto.Goerig.etal_.megakinematics.ALL_.2021.pdf ; data https://doi.org/10.5281/zenodo.4623882
2. Akanyeti et al. 2017 PNAS (accelerating fish) : 2022/02/Akanyeti.etal_.ALL_.2017.pdf
3. Di Santo et al. 2025 PNAS (hovering) https://kops.uni-konstanz.de/server/api/core/bitstreams/43a97103-1de1-4d3b-8f27-6e119d968b96/content ; data https://doi.org/10.5061/dryad.9cnp5hqw7
4. Flammang & Lauder 2016 (backing) : 2022/03/Flammang.Lauder.2016.pdf
5. Howe & Astley 2020 https://doi.org/10.1002/jez.2398
6. Howe, Duff & Astley 2021 https://blogs.uakron.edu/astleylab/wp-content/uploads/sites/1471/2021/04/Howe_2021_Bioinspir._Biomim._.pdf
7. Verma, Novati & Koumoutsakos 2018 https://arxiv.org/pdf/1802.02674 ; earlier https://arxiv.org/pdf/1610.04248 eq 2.5
8. Jayne & Lauder 1993 : 2022/03/JayneLauder1993.pdf
9. Voesenek thesis https://edepot.wur.nl/472244
10. Thandiackal & Lauder 2020 https://par.nsf.gov/servlets/purl/10188778
11. Yaw control in carangid C-type maneuvers, Biomimetics 2026 11:156 https://doi.org/10.3390/biomimetics11020156 (PMC12938309)
12. Akanyeti et al. 2022 (segment models) : 2022/10/Akanyeti.et_.al_.segment-models.2022.pdf
13. Danos & Lauder 2007 JEB, routine turning in zebrafish : 2022/03/Danos.Lauder.2007.pdf
14. Clark & Tytell 2026 PeerJ, https://pmc.ncbi.nlm.nih.gov/articles/PMC13134547/
15. Bonnethead turning, https://pmc.ncbi.nlm.nih.gov/articles/PMC7671128/ (Table 2 also collects other species: reef fish 730 deg/s, radius 6-9% L, from Gerstner)
16. Chadwell et al. 2012a, b (bluegill fast starts, fins) : 2022/02/Chadwell.etal_.2012a.pdf (and 2012b)
17. Higham, Malas, Jayne & Lauder 2005 (braking) : 2022/03/HighamMallasJayneLauder2005.pdf
18. Xiong & Lauder 2014 : 2022/02/Xiong.Lauder.2014.pdf
19. Liu et al. 2017 (crevalle jack) : 2022/03/Liu.etal_.jack_.CFD_.2017.pdf
20. Flammang & Lauder 2009 (tail shape) : 2022/03/Flammang.Lauder.2009.pdf
21. Cannas et al. 2006 https://www.mbl.ku.dk/jfsteffensen/FHL/Publications/JFishBiol%202006%20Cannas.pdf
22. McHenry & Lauder 2005 (coasting) : 2022/03/McHenryLauder2005.pdf
23. Hale et al. 2006 https://doi.org/10.1242/jeb.02449 (abstract)
24. Korsmeyer et al. 2002 https://www.vliz.be/imisdocs/publications/ocrd/33891.pdf
25. Walker & Westneat 1997 JEB 200:1549 (abstract)
26. Farjo, George & Westneat, SICB abstract https://sicb.org/abstracts/tail-wagging-or-fin-flapping-alternative-locomotor-strategies-drive-body-and-fin-shape-evolution-in-the-surgeonfishes/
27. Bluefin tuna turning https://doi.org/10.1242/jeb.244144 (abstract)
28. Webb & Keyes 1982 https://spo.nmfs.noaa.gov/sites/default/files/pdf-content/1982/804/webb.pdf
29. Wilga & Lauder 2000, 2004 : 2022/02/Wilgalauder2000.pdf : 2022/02/Wilga.Lauder.2004.pdf
30. Newborn blacktip escapes https://pmc.ncbi.nlm.nih.gov/articles/PMC9845744/
31. Heine 1992 thesis, seen only in a search summary
32. https://pmc.ncbi.nlm.nih.gov/articles/PMC2739381/ , seen only in a search summary
33. Tensegrity wing paper https://doi.org/10.1088/1748-3190/ac0fcd (abstract; from Rosenberger and others)
34. https://doi.org/10.1242/jeb.250494 (abstract)
35. Myliobatid gliding https://pmc.ncbi.nlm.nih.gov/articles/PMC12934353/
36. Fish et al. 2018, via [15] and abstracts
37. Drucker & Lauder 1999 : 2022/03/DruckerLauder99.pdf
38. Gibb, Jayne & Lauder 1994 : 2022/03/Gibb.et_.alPect.fin1994.pdf
39. Drucker & Jensen 1996 (abstract)
40. Walker & Westneat 2002 (abstract)
41. Drucker & Lauder 2001 : 2022/03/DruckerLauder2001a.pdf
42. Gerstner 1999 https://doi.org/10.1139/z99-086 (abstract)
43. Standen & Lauder 2005 : 2022/03/StandenLauder2005.pdf
44. *Chromis viridis* schooling escapes https://pmc.ncbi.nlm.nih.gov/articles/PMC8292327/
45. Tytell & Lauder 2008 : 2022/02/Tytell.Lauder.2008.pdf
46. Tytell & Lauder 2002 : 2022/02/Tytell.Lauder2002.pdf
47. https://pmc.ncbi.nlm.nih.gov/articles/PMC4295168/
48. Webb 2002 (abstract)

Also read for how others animate fish: Satoi et al. 2016 https://www.entcomp.iit.tsukuba.ac.jp/en/project/unified-motion-planner/file/UnifiedMotionPlanner_Paper.pdf (V: slow pectoral
swimmers beat the fins and hold a bow-like bend to turn, fast ones wave the body with fins still, C-start from rest); the ABZU-style vertex shader
(V, https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html), which adds to the wave a small whole-body sway, a pivot and a roll along the spine. The roll (0.3 x the wave,
rear only) is a cheap extra worth trying.
A path beginning 2022/ is under https://sites.harvard.edu/glauder/files/ .
