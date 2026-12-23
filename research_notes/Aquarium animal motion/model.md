# The movement model: what to build

23 Dec 2026. One model, chosen from the four notes beside this one and `../Aquarium build/animals.md`; where they disagree, this file decides
(section 13). Tags: **[..]** = published source (section 15). **M** = measured here in numpy, on the real reef where rock is named.
**GUESS** = no source; all of them are gathered in section 14. L = body length, s = 0 snout to 1 tail, U = speed of the water at the fish.
Angles in radians unless marked. `v/L` is body lengths a second.

## 1. The model in ten lines

1. **One rule above all: the body goes where the nose points, plus the water.** Nothing pulls, pushes or slides a fish. Every wish (home, food, neighbour,
   shark, rock) becomes a turn, a speed or a pitch. Tail-first travel then ends by construction.
2. **Reef fish move in kicks** [calovi][harpaz][satoi]: once per kick (0.25-1.5 s) the fish looks, picks a heading and a speed, turns at the start, then coasts.
3. **It aims off for the water**: course through the water = course wanted over the ground minus the water. Facing the stream follows from that.
4. **Turns come out of the bend.** A turn is a curvature pulse that runs from head to tail [howe][yawc]; yaw is its integral. Never the other way round.
5. **The tail beats fully or not at all** [disanto][akanyeti]. A kick is one whole beat. Speed is set by how often and how fast, not by how small.
6. **Fins do the slow work**, and all of them move all the time in a fish that hovers [hover].
7. **Steady swimmers** (fusilier, trevally, shark, ray) do not kick; they steer continuously and their body lies along the path swum.
8. **One school rule** with a length and two dials: cloud, school, mill [filella][calovi14]. Speed keeps ranks [katz].
9. **Danger is four states**: calm, alert, escape, rest [starescape]. Fish flee the hunter's body, turned towards its tail [bartash]; neighbours copy [rosenthal].
   Split, hole, fountain and re-forming come out of that; none is scripted. Clouds dive into the coral instead [hobson].
10. Anthias, chromis and dascyllus **stop holding station** and live in short swims round their own spot. Snapper, sweetlips and grouper go on holding.

## 2. State and interface

New state per fish, on `Animals` (all numpy columns):

| | |
|---|---|
| kick | `age, T` (time in it, its length), `tb` (beat length), `v0k, peak` (speed at its start and top), `want` (speed through the water), `tail` (this kick uses the tail) |
| pulses, 2 slots | `p_turn, p_T, p_age, p_K` (signed), `slot`, `later` (the rest of a turn too big for one pulse) |
| steady | `front` (rate, first lag), `rate` (second lag), `ring` (90 x n of `rate`) |
| out | `K` (n x 3), `amp` in envelopes (1 = steady beat, 1.34 = accelerating), `phase, pect, pamp, lead, fins` |

**The interface between the two builders.** Single-fish owns `Animals`. The schools builder only writes these, never `pos`, `yaw`, `v`:

| written by the schools builder | default | read by |
|---|---|---|
| `social_turn` rad/s, `social_pace` factor, `social_pitch` rad | 0, 1, 0 | kick: `turn += clip(social_turn * T, -.6, .6)`, `speed *= social_pace`; steady: added to the rate, the pace and the pitch |
| `state` (CALM 0, ALERT 1, ESCAPE 2, REST 3), `alarm` 0..1 | 0, 0 | kick: `alarm` shrinks the roaming radius by 0.30 |
| `a.escape(k, heading, pitch, top)` | - | one C-start (section 6.3); returns at once; anyone may call it |
| `rate_goal, pitch_goal, pace, steered` | as now | steady controller |
| `w.near, w.near_d` | 12 nearest, was 8 | kicks, brain |

Single-fish offers besides: `a.turn_by(k, angle)` (pulses), `a.flick(k, side)` (bite), modes of motion **ROAM** (kicks about `aim` within `roam` metres), **GO**
(kicks towards `aim`), **HOLD** (on the spot), **STEER**. `go, steered, aim, pace, face, tilt, keep, asleep, dive, reach` keep their meaning, so `night.py` needs no change. Until
the schools builder's file exists the defaults make every fish behave as a calm single one; until the single-fish builder is done `escape` may be a stub that sets `pace`.

## 3. Intention (`brain.py`, mostly as it is)

Order [tu94]: do not collide > escape > finish the present act (bite, clean, chase, court) > potter. One interrupted act is remembered, once (`then` does this now).
What changes: hoverers get `ROAM` for 4-12 s between intentions where they had `HOLD` + `PICK` (append ROAM to the mode list, and to every `(HOLD, MOVE)` test in `brain.py`). `_pick` keeps
only the chase: strikes belong to the kick. `_spot` stays: each fish keeps its own place, which is what gives the cloud its shape and keeps it off the coral.
The number of Python-level decisions falls to about a fifth.

## 4. Steering

### 4.1 The kick (all but the steady four; HOLD excepted)

Run every **second** tick, for the fish whose `age >= T`, in one batch. g = independent N(0,1); H = its place; R = `roam` (1 - 0.30 alarm); w = water that will carry it at t + Tk/2.

    a   = (H - x)/R, level part;  |a| = how far out                       Tk = min(0.5 (L/0.06)^0.5, 1.5) s          [calovi] at 3 cm; the root is GUESS
    T   = clip(Tk exp(0.35 g - 0.06), 0.25, 1.5);   in the end at least 1.2 L/speed: slow fish kick more seldom (M)

    ROAM, calm water   d = 0.8 nose + 1.2 a min(1, 1.5/|a|);   q = cruise d/|d| - w                                  form [satoi], gains M
                       dev = angle(q) - yaw;   turn = clip(0.5 dev, -.6, .6) + 0.35 g                                [calovi]
                       with chance 1 - exp(-sharp T): turn = sign(dev) U(45, 120) deg, either way if |dev| < 0.3     [satt] rate per species
                       speed = |q|
    ROAM, in a stream  (planktivores; chance smoothstep(0.012, 0.03, U))
                       q = 0.5 cruise a min(|a|, 1.5) + 0.8 U tan(SD(U)) (g1, g2) - w;   turn = angle(q) - yaw;   speed = |q|
                       SD(U)^2 = 2107 - 644 ln U (anthias, chromis), 1358 - 419 ln U (dascyllus); deg, U in cm/s, 3-21   [genin24]
    strike             (planktivores by day, calm or not, |a| < 1.6) with chance 1 - exp(-pick T):
                       heading = upstream +- U(65, 77) deg, mostly to the side of home;  pitch = 22 deg g;  T = 0.54 exp(0.2 g) s, at least 0.3
                       speed = s0 + s1 U:  chromis 0.10 + 0.7 U,  anthias 0.083 + 0.9 U,  dascyllus 0.07 + 1.0 U  m/s     my lines through [genin23]
    GO                 q = pace unit(aim - x) - w;  turn = angle(q) - yaw + 0.1 g;  speed = min(|q|, 0.35 L + 2.4 distance)
    pitch              clip(atan2(1.5 dy, max(0.25, distance + 0.25)) + 5 deg g, +-20 deg);  DIVE up to 63 deg as now
    speed              clip(speed, 0.6 L, 6 L)

**Look before you leap** [calovi]: 6 headings (the one chosen, 2 near it with 0.7 g, 3 from the full circle), each sampled at half and full reach `speed T + L` in one
`terrain.sample` call. Take the first with more than 0.35 L of room and clear of glass and surface. None: turn along the rock's normal at 0.8 L/s. M: 1-12% of kicks are redrawn and the push-out then acts
under 1% of the time, which matters because the push-out is itself a sideways shove.

**Turning round when the swell turns** [marc]: 0-0.3 s before the reversal, chance per species (table 9.1): start a new kick at once with q as above. For looks; it does not change tail-first travel.

### 4.2 Holding (snapper, sweetlips, grouper, a posing client, a biter, a sleeper)

    want  = 0.8 (H - x), at most 0.3 L/s (biting: `reach`);   through = want - w
    every U(0.8, 2.5) s: if more than 0.5 L off, or facing more than 20 deg wrong, turn_by(clip(angle(through) - yaw, +-1.3) + 0.12 g); `keep`: face as told
    forward   v -> max(through . nose, 0), lag 0.25 s
    fins      the rest of `through`, at most 0.15 L/s sideways or up and down; backwards at most 0.08 L/s, never for planktivores

The wide facing of a group: each fish keeps its own offset N(0, SD(U)), redrawn when it shuffles; M without it: 8 deg of spread, a parade.

### 4.3 Steady swimmers

    rate* = school or route (section 7) + rock term as now;  each second-stage lag is tau/2, tau = 0.35 (L/0.2)^0.5 s
    front += (rate* - front) e;   rate += (front - rate) e;   e = 1 - exp(-dt / (tau/2));   yaw += rate dt      the head turns first

**Noise goes into the rate, not the heading:** `front += In (v0/ell)^0.5 dt^0.5 / (tau/2) N(0,1)` (over the lag of its own stage: then the heading spreads as the paper's). Written on the heading, as papers print it, it shook every fusilier by 2.4 deg a tick (M: 0.22 rad worst, 0.086 after).

### 4.4 The water

`u = height w sin(k.x - angle)` along `dir`, times `ride` and `shelter`, plus the current; this is the rate of `sway`, so `base`/`pos` stay as they are. `need` keeps the water from carrying a fish back:

    need = max(0, -w(t + 0.15 s) . nose);   v = max(v, need) with a 0.05 s lag                                    all kickers; no allowance (M)

`ride`: 0.2 anthias, chromis, dascyllus, clownfish, cleaner; 0.08 the rest (GUESS, a sheltered reef). `water.py`: raise the tide from 0.075 to **0.12 m/s**. Reefs where *C. viridis* lives average 14 cm/s [ishi]; at
0.075 the fish feel 2-4 cm/s, too little to face it clearly (M: 68% within 60 deg at 3.4 cm/s, 37 at 7, 28 at 11). The specks drift with it.

**Delete** `slip`, `shove`, `push`, `_way_out`'s soft lean, and the pull in `move`. Keep the hard push-out, `_stay_out` and the glass and surface limits: they are the guarantee, now seldom used.

## 5. Gait: speed, tail, pectorals

**Tail kick** (gait `tail`; or gait `fins` when `peak > fold L`, on a strike, or on a turn over 45 deg in fish under 10 cm):

    one beat covers 0.7 L [beat]:  tb = min(0.7 L/peak, 0.8 T);   v rises from v0k to peak over tb on a smoothstep   (sigmoid, ~0.2 s: [harpaz])
    then glides:  v <- v/(1 + 0.5 (v/L) dt)                                                                        1/v law [mchenry], 0.5 from skin area and mass
    peak from the distance wanted:  D(X) = .35 (1 + 1/(1 + .5 (X - .7))) + 2 ln(1 + .5 (X - .7)),  X = peak T/L;  solve D = speed T/L from a table

M: 3 cm fish at 2.35 L/s goes 1.2 L a kick, peak 2.7 L/s; 5.8 cm at 2.8: 1.4 L, one beat in 0.2 s, 4.9 Hz.
A fish with `v0k > peak` just glides. Steady swimmers: beat until 12% over the pace, glide until 12% under, as `_thrust` does, with this glide and whole beats.

**Fins** (gait `fins` otherwise): `v -> speed`, lag `0.3 (L/0.07)^0.5` s (GUESS).

**Tail strength, in envelopes** (envelope = the species' measured steady beat, table 9.2):

| when | strength | rate |
|---|---|---|
| kick, or any speeding up | 1.34 [akanyeti] | 1/tb |
| steady beating | 1.0 [disanto] | v/(0.7 L) [beat] |
| gliding | 0; ramps last a quarter beat, so it stops near the midline | - |
| on the fins, v/L over 1.2 | 0.1 | v/(0.7 L) |
| slow or hovering (blend from v/L 1.2 down to 0.4) | up to 0.5 | 2.8 Hz: tail tip path 0.5 L/s, as filmed [hover] |
| clownfish, always | 1.0 | 2.3 Hz (GUESS) |
| shark | 1.0 | u/(0.77 - 0.062 u), u = v/L [webb] |

Nothing lies between 0.2 and 0.35 but ramps. **A still body with working fins is right for wrasse, parrotfish and tang on a straight run** [korsmeyer]; they bend when they turn, bite, start and stop.

**Pectorals:** `f = 3.2 (0.07/L)^0.5 (0.45 + 0.55 v/L)` Hz, at most 8; hovering `3.2 (0.07/L)^0.5`. My fit; gives parrotfish 2.4 and 3.9 Hz where 2.4-4 was filmed [korsmeyer], bluegill 1.2 and 1.9 for 1.2-2.1
[gibb]; it is too high for a surfperch (4.1 against 2.6). `pamp` 0.9 rowing, 0.5 hovering, 0 when the tail kicks hard or in a fast glide.
`lead` (left fin ahead of right): half a beat (+-20 deg scatter) hovering and, in damsels, below 3 L/s; else 0 [hover][hale]. In a turn on the spot the outer fin goes first [drucker].
**Braking** (speed wanted under half the speed now): both pectorals held forward 0.12 s, S-bend K = (0, 1.5, -1.5) added [higham]; drag 4 x the glide's (GUESS).

## 6. Body

### 6.1 A turn is a pulse

Table for a pulse of peak 1, spline (PCHIP) to 65 rows; nodes at s = 0.30, 0.55, 0.80. From a filmed 156 deg turn [yawc]:

| t/T | 0 | .15 | .28 | .41 | .51 | .64 | .82 | 1 |
|---|---|---|---|---|---|---|---|---|
| K1 | 0 | .364 | .721 | .771 | .465 | .123 | .006 | 0 |
| K2 | 0 | .196 | .782 | 1 | .875 | .501 | .228 | 0 |
| K3 | 0 | -.581 | -.052 | .484 | .889 | .862 | .527 | 0 |

    bend  = 1.223 turn + 31.1 deg   from 60 deg up [yawc];   1.74 turn below                      GUESS that it joins straight to zero
    peak  = min(6.27 bend/202, 6.5 min(1, joints/30))   per L                                     the top follows the number of joints in the spine [brainerd]
    T     = max(0.25 (L/0.07)^0.6,  2.3 |turn| / (730 deg/s (0.07/L)^0.5, at most 730))           730 deg/s: turning reef fish [gerstner]
    yaw  += turn (Y(u + dt/T) - Y(u))     Y = running integral of max(K1 + K2, 0), scaled to end at 1: the turn asked for is the turn made, exactly
    K     = sum over both slots of peak sign(turn) table(u)

Turns over 75 deg: 55% now, the rest when the first pulse is 0.62 through. Under 2 deg: ignore. K > 0 turns right (+Y), the sign `bend` has today.

### 6.2 Long curves

Steady swimmers add `K_j = clip(r_j L / max(v, 0.9 L), +-2.7)`, r = `front`, `rate` 0.17 L/v ago, `rate` 0.42 L/v ago, from the ring buffer (not chained lags, which blunt it: `shipped-work.md`). Rate that came from a pulse is not in it.

### 6.3 C-start

    pulse with T = T1/0.41, T1 = 0.025 + 0.09 L s (through chromis, bluegill, blacktip pups);  at 0.5 T an opposite one, 0.6 as large [chadwell]
    speed: straight up from now to `top` at T1, then the glide law;  top = 0.9 m/s under 10 cm (chromis: 18-33 mm in 42 ms [chromis]), 1.4 above (bluegill [chadwell])
    then tail kicks back to back at `dash`; fins folded; no look-ahead for the first 0.1 s, the hard push-out decides

M: 5.8 cm chromis: 24 mm in 42 ms, 64 mm in 100 ms, yaw peak 3100 deg/s (filmed 3480-5530), **0.9 rad in one tick**. That is real; the tests' limit must allow it in ESCAPE.

### 6.4 Lean

Bony fish: roll 4 deg slow and random at rest [hover], up to `roll` in turns as now; pitch noise 2 deg. Shark and ray as now. Nose lags: `0.08 + 0.3 L` s.

### 6.5 Shader (`fish_move.hlsl`)

    float Bent(float s, float3 K) { float3 u = clamp((s - float3(.30, .55, .80)) * 4, -1, 1);
        return dot(K, .25 * (.5 * u + .5 + sin(PI * u) / (2 * PI))); }
    float a0 = clamp(dot(K, float3(.0183, -.0552, -.0107)), -.22, .22) - Bent(.38, K);
    float2 c = float2(0, dot(K, float3(-.0071, -.0046, -.0005)));   float ds = (s - .38) / 4;
    for (int i = 0; i < 4; ++i) { float a = Bent(.38 + ds * (i + .5), K) + a0; c += ds * float2(cos(a), sin(a)); }
    float A = Bent(s, K) + a0, th = 6.2831853 * (Phase - s * Wave.w), e = Wave.x + Wave.y * s + Wave.z * s * s, amp = 1.34 * Amp;
    c += float2(-sin(A), cos(A)) * amp * e * sin(th);
    A += atan(amp * ((Wave.y + 2 * Wave.z * s) * sin(th) - e * 6.2831853 * Wave.w * cos(th)));
    // slice at x = 12 - 100 c.x, y = 100 c.y, turned by Turn = -A: the snout is no longer pinned

The bends are integrated, so the spine keeps its length (M: 0.9997-1.0000) and four steps are within 0.005 L of the exact curve. In a 20 deg turn the head swings 13 deg in ahead of the body and the tail goes the other way for the whole first quarter (M).

Pectorals, per side, `k = 2 pi (Pect +- Lead/2)`: `out = 70 deg pamp (.65 + .35 cos k)` from the flank, `up = 40 deg pamp sin k` along a stroke plane leaning forward from upright by 20 deg (flappers: wrasses, parrotfish, surgeonfish [walker]) or 60 (rowers; GUESS),
`feather = 30 deg pamp cos k`. Offset = R(out, up, feather) r0 - r0 with r0 = 11 r (-1, 0, 0) cm: strength 0 is folded flat. Tip lags the root by 0.08 beat. `Fins` scales the tail fin's height, 0.7 at 0 to 1 at 255 [flammang].
Ray: **its wings do not beat today** (M: the shader reads `Pect` and `Pamp`; the world sends the beat in `phase` and `amp`, and `pamp` 0). Send phase and strength in `pect` and `pamp` for WINGS, and correct the line in the contract. About 1 Hz whatever the speed, flap and glide (relatives, `body-and-fins.md`; now 0.55-0.9). In the new shader hold the wings at +0.25 of the half span under the beat, so that a glide is a shallow V [ray].

## 7. The school (new `school.py`)

d, th = distance and bearing of a neighbour, ph = its heading less mine, f = 1 + cos th, D1 = the nearest one. A quarter of the animals each tick (15 Hz), those in ESCAPE every second tick, never more than a third at once.

    turn = (v/ell) [ sum7+4 f min(d/ell, 4) sin th / sum f  +  I sum7 f sin ph / sum f ]                       [filella] form, [calovi14] weight
           + 2.5 clip(r/R - 0.7, 0, 1.5) (v0/ell) sin(bearing of the middle or of the route)                  GUESS, tested M
           - 2 press (v0/L) |sin th1|^0.5 sign(sin th1)                                                        one nearest only [hope]
           + g (v0/ell) sin(tangent round the middle - yaw)                                                    mills only
    pace = own (1 + 0.5 clip(ahead, -.8, 1.2) - 0.5 press cos th1 + 0.8 alarm),  ahead = mean f clip(d cos th/(4 ell), +-1)     [katz]
    pitch = 0.35 clip(0.05 dy/ell - 0.8 press sign(dy1) + own depth), at most 0.5
    press = clip(1 - D1/(sep L), 0, 1);   own = N(1, 0.1), fixed;   ell and sep x (1 - 0.30 alarm)

The "+4" are 4 random fish of the same group, attraction only: without them the school falls apart (M).

- **Clouds** (anthias, chromis, dascyllus): only `press` and, when alert, attraction with ell x 0.7 go into `social_turn`; each fish's own place already holds the cloud together. A kick's 0.35 rad noise and Filella's 0.8 dial agree
  (about 0.5 rad per 0.5 s kick against [calovi]'s 0.35 alone, 0.45 in company).
- **Visitors** (`streams.py`): keep Route, its planning, its going and coming. Replace lanes, sway and `_company` by the rule: the route is the "home", R = its tube, the point aimed at `look` ahead; 18% of the fish are leaders who always steer for it (0.8 of the
  present gain) [couzin05]; the rest follow company. Fish swimming the other way in a wheel are company again.
- **Mill**: trevally and, for `hunt`, fusiliers. In 0.3, I 1.5, **g 0.6** (0.3 milled in only one of three trevally runs, M). Direction by lot [tunstrom].

## 8. Fear and hunters

**States.** CALM; ALERT: alarm rises with a hunter seen within 3 x `react` (`0.8 exp(-d/react)`), falls with 4 s; ESCAPE until 1.6 `react` away and 0.5 s gone; REST 2.5 s [starescape], cannot be set off.
**Own trigger:** d < react (1 + 0.3 cos(angle between its course and the way to me)); x 0.5 for a passing trevally, x 1 for a charge (form [hein], numbers GUESS). d is from the body, as `_look_out` has it.
**Copying** [rosenthal]: link = 1/(1 + exp(-0.302 + 1.421 ln(4.5 d/L) + 0.126 rank)); an escaping neighbour, 0.084-0.584 s after its start, adds link/sum of links x spread; my threshold U(0,1), memory 1 s. `spread` 1 calm, 3 with a hunter within 3 react.
**Flight of a school:**

    first tick: escape(k, aim) as a C-start;   aim = straight away from the nearest point of its body, turned towards its tail by 45 deg (a charge) or 60 (a slow shark)
    then      rate* = 0.35 (section 7) + 10 sin(clip(aim - yaw, +-1.5)), limit x 3, lag 0.06 s;    speed = top clip(1.4 - d/(1.6 react), 0.5, 1)
    top       = clip(hunter's speed/1.85, cruise, dash)                                                               1.85: marlin and sardines [bartash]

30 deg is the published best for a hunter at twice the prey's speed; 45 and 60 are what give the filmed swimming angle in our school (M). Do not aim away from where the hunter will be: tried, and it passed closer (0.2-0.45 m instead of 0.6-0.9).
**Flight of a cloud** [hobson][hein]: C-start away from the threat's side; after 0.25 s GO with `dive` to the shelter point `_flee` finds now. Hidden for `lognormal(ln 24 s - 0.12 min(company, 4), 0.8)`, 4-60 s: a flushed damselfish took 24 s
to come back, 11% less per companion [blumstein]. First out come to the edge and stop; whole cloud lower by a third for a minute (GUESS).
**Residents**: C-start, then GO to cover 0.4-0.8 m off as now. Clownfish into the anemone. Grouper, sweetlips: slide off, no C-start, unless charged.
**Waves**: while a hunter circles near a school, every 3-4 s [mollies] the fish nearest it zigzags: turn_by(+25 deg), turn_by(-25), roll 50 deg and back in 0.4 s (GUESS for size). Whoever sees one of its **12** nearest do it 0.084-0.584 s ago copies it [shimmer].

**The hunters.** Reef shark: cruises through or past, never strikes. Trevally: patrol or mill with prey hardly minding (react x 0.3), then at most two charges, 15 s or more apart: 3-5 fish in a line, 4-5 L apart, 2.4 m/s for 1-2 s, straight through the middle or at the most isolated fish, glide out, turn after
4-8 s. Never a catch. Grouper: ignored beyond 0.4 m. Ray: alarm at most 0.3.
**New event `hunt`** (`EVENTS`, `Programme`, `day.yaml` visits 1.5, docs): fusiliers on stage, slowed to a mill round an open-water point; trevally come in, circle, charge, leave; the school closes, goes on. Gap 20-45 min (GUESS). If no fusiliers are there the charge goes over an anthias or chromis cloud, which dives.

## 9. Species

### 9.1 Moving alone (new keys in `species.json`; `cruise` replaced)

| | L m | gait | cruise L/s | sharp /s | roam m | pick /s | ride | turns with the swell | fold L/s | kick s | pulse s | holds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| anthias | .068 | tail | 2.1 [genin23] | 0.6 | .30 | .5 | .2 | .5 G | always tail | .53 | .25 | no |
| chromis | .058 | fins | 2.8 [genin23][satt] | 1.3 | .25 | .5 | .2 | .5 G | 3 G | .49 | .22 | no |
| dascyllus | .060 | fins | 2.3 [genin23] | 1.0 G | .20 | .5 | .2 | .5 G | 3 G | .50 | .23 | no |
| clownfish | .070 | waggle | 1.7 [satt] | .55 | .15 | 0 | .2 | .95 [marc] | - | .54 | .25 | never |
| cleaner wrasse | .080 | fins | 2.8 [satt] | 1.2 | .30 | 0 | .2 | .3 G | 5.5 [walker] | .58 | .27 | no |
| wrasse | .14 | fins | 2.6 [satt] | .8 | GO | 0 | .08 | .3 G | 5.5 [walker] | .76 | .38 | no |
| surgeonfish | .185 | fins | 1.5 [satt][fulton] | .45 | GO | 0 | .08 | .2 [marc] | 2.5 G | .88 | .45 | <5% |
| bannerfish | .165 | fins | 1.5 [satt] | .55 | GO | 0 | .08 | .3 G | 2 G | .83 | .42 | 5% |
| angelfish | .28 | fins | 0.7 [satt] | .21 | GO | 0 | .08 | .3 G | 2 G | 1.08 | .57 | 10% |
| parrotfish | .30 | fins | 1.5 [satt] | .36 | GO | 0 | .08 | .3 G | 3.2 [korsmeyer] | 1.12 | .60 | <5% |
| snapper | .23 | tail | 1.5 [satt] | .39 | HOLD | 0 | .08 | .85 [marc] | always tail | .98 | .51 | 55% [snap] |
| sweetlips | .42 | tail | 1.35 [satt] | .32 | HOLD | 0 | .08 | .85 G | always tail | 1.3 | .73 | 75% G |
| grouper | .45 | tail | 1.1 [satt] | .41 | HOLD | 0 | .08 | .85 G | always tail | 1.4 | .76 | 80% [satt] |
| fusilier | .23 | steady | 2.3 [satt] | - | - | 0 | .08 | - | always tail | - | .51 | 0 |
| trevally | .50 | steady | 1.2 [satt] | - | - | 0 | .08 | - | always tail | - | .81 | 0 |
| reef shark | 1.45 | steady | 0.45 [kajiura] | - | - | 0 | .05 | - | - | - | none | 0 |
| eagle ray | 1.15 | wings | 0.6 | - | - | 0 | .05 | - | - | - | none | 0 |

G = GUESS. `sharp` [satt] unless marked. GO = the residents' present `_bout` legs, shorter: length `2.14 SL^1.16` cm, median, spread 0.45 (surgeonfish .5 m, wrasse .37, bannerfish .4, angelfish .54, parrotfish .9 [satt]); inside a leg the ordinary kick noise, and `p_rest` cut to match the last column. `dash` stays.
Kick and pulse times are the formulas' results, not settings.

### 9.2 Body

| | half beat a, b, c | waves a body | joints | source |
|---|---|---|---|---|
| anthias, chromis, dascyllus, clownfish, wrasses, parrotfish, surgeonfish, bannerfish, angelfish | .023, -.071, .139 | 1/.93 | 23; damsels 25; wrasses, parrotfish 24; surgeonfish 21 | all 44 species [disanto] |
| snapper | .037, -.115, .169 | 1/.93 | 23 | *Lutjanus griseus* [disanto] |
| sweetlips | .023, -.093, .163 | 1/.93 | 23 | *Haemulon* [disanto] |
| grouper | .030, -.055, .116 | 1/.93 | 23 | *Micropterus*, scaled to its own .18 tail sweep |
| fusilier | .021, -.100, .167 | 1/.93 | 23 | *Decapterus* (likeness GUESS) |
| trevally | .027, -.115, .189 | 1/1.05 | 23 | *Caranx hippos* [disanto][liu] |
| shark | .028, -.073, .136 | 1/1.21 at .45 L/s | K at most 2.7 | blacktip itself [webb]; radius .37 L [bonnet] |
| ray | tip .15, power 1.5, .4 | - | - | as now, from the cownose |

Joints = vertebrae less one: general ichthyology, not looked up species by species. The deep-bodied curve from `body-and-fins.md` (*Chaetodipterus*) is not used: one fish, and its fit gives a sweep of .134 where the same table says .178.
`wpo_cm` = 100 x longest individual x (0.107 Kmax + 0.02 + 1.34 (a + b + c)); shark 87. In cm: anthias 8, chromis 5, dascyllus 5, clownfish 6, cleaner 7, wrasse 12, surgeonfish 13, bannerfish 13, angelfish 22, parrotfish 25, snapper 19, fusilier 19, sweetlips 34, grouper 38, trevally 41.
The fish material's own cap (60 cm, `aq_materials.py`) must become 95, or the shark's tail is cut short.

### 9.3 School and fear

| | ell (L) | In | I | sep (L) | limit rad/s | react m, shark | danger |
|---|---|---|---|---|---|---|---|
| fusilier | 2 | .3 | 9 | 1.0 | 5 | 2.0 | fountain, waves |
| fusilier, mill | 2 | .3 | 1.5, g .6 | 1.0 | 5 | 2.0 | |
| trevally | 1.8 | .4 | 5 | 1.0 | 3 | - | hunter |
| trevally, mill | 1.8 | .3 | 1.5, g .6 | 1.0 | 3 | - | |
| surgeonfish, visiting | 2.5 | .5 | 3 | 1.2 | 5 | 1.5 | turns off, then cover |
| snapper | - | - | press only | 1.1 | 3 | 1.5 | closes up, slides off as one |
| bannerfish | - | - | the present leader | 1.0 | 4 | 1.2 | cover |
| anthias, chromis | 3 when alert | kick | - | 1.4 | - | 1.2 | dive |
| dascyllus | 2.5 when alert | kick | - | 1.4 | - | 0.8 | dive |
| the rest | - | - | - | 1.0 | - | 1.0-1.5; clownfish .5 | cover |

Dials for school and mill [filella]; surgeonfish and every `react` GUESS, held near 2 m for the shark by 1.3 predator lengths [handegard] and 0.66 m for a damselfish from a slow pole [blumstein].

## 10. Acts

- **Bite** (surgeonfish, parrotfish) [pere][leuco]: head down 60-80 deg (tang), 30-45 (parrotfish); 0.07 s before contact stop, pectorals forward; 0.08 s after, `flick`: K = +-(2, 2, 2) either side, yaw +-10 deg, gone in 0.17 s; back off 0.1-0.2 L over 0.2 s on the
  fins (the one allowed backward swim, at most 0.35 L/s [backing], pectorals and tail fin working); next bite after 0.4-0.8 s; `1 + Poisson(5.3)` bites a foray [parrot].
- **Cleaning**: pose `lognormal(ln 6 s, 0.7)` (was 14-36 s) [cryan]; surgeonfish head down 45-60 deg, others tail down.
- **Chase**: rush 4 L/s for 0.5-1.5 s, the other a fifth faster, both curve home (GUESS).
- **Signal jump** (dascyllus, now and then chromis) [dasc]: up 0.3 m at 2 L/s, down at 5, 3-6 times (sizes GUESS). Last of all.

## 11. Who changes what

| File | Single-fish builder | Schools builder |
|---|---|---|
| `world/animals.py` | rewrite `move`, `_thrust`; keep `_settle`, `_stay_out`, `place` | - |
| `world/body.py` new | pulse table, `turn_K`, ring, `turn_by`, `escape`, `flick` | - |
| `world/kicks.py` new | section 4.1, vectorised | - |
| `world/brain.py` | ROAM, `_hover`, `_pick`, bites, `_be_cleaned`, legs | `_flee`, `alarm_in`, HIDE times |
| `world/water.py` | tide 0.12 | - |
| `world/school.py` new | - | sections 7 and 8 |
| `world/sim.py` | call order: water, programme, school, brain, kicks, move; `message` | `_crowd` and `_look_out` move to `school.py`: 12 neighbours, no push |
| `world/streams.py`, `programme.py`, `__init__.py`, `day.yaml` | - | section 7 visitors, `hunt` |
| `scene/species.json` | tables 9.1, 9.2 | table 9.3 |
| `protocol.py`, `SMProtocol.h`, `SMSchool.*`, `fish_move.hlsl`, `aq_materials.py`, `aq_fish.py`, `unreal_run.py`, `world_view.py`, `docs/AQUARIUM.md` | section 12 | `hunt` in the docs |

`night.py`: untouched. Asleep = HOLD, K 0, no kicks, `pamp` 0.1, tail 0.1. `terrain.sample` was being sped up by somebody else while this was written; its interface is the same.

## 12. On the wire

The record stays 32 bytes. It earns three curvatures because one number cannot show the tail going the other way, nor more than a 40 deg bend; and today's `bend` is already full at a 20 deg turn (M). `speed` is read by nothing in the engine.

| bytes | now | becomes |
|---|---|---|
| amp u8 | 0..1 | strength/1.34 x 255 |
| bend i8 | 1 = 0.35 L at the tail | **k1** i8, +-127 = +-7/L |
| speed u16 | mm/s | **fins** u8 (0 folded, 128 cruising, 255 spread), **lead** i8 (+-127 = half a beat) |
| spare u16 | 0 | **k2**, **k3** i8, as k1 |

Version byte 2 on both sides. Custom floats 12 -> 20: phase, amp, k1, k2, k3, pect, pamp, lead, fins now and before, then seed, variant: indices 18 and 19, not 10 and 11. The loops in `SMSchool.cpp` stop at `Seed`, so new pairs go before it. In
`aq_materials.py`: the pair list, `g.own(10)` -> `g.own(18)`, `K` as a float3 of three `was` nodes. `aq_fish.py`: 12 floats -> 20, 5 values -> 9, `FLOATS` 13 -> 17 with `hidden` last. `unreal_run.record_fish`: the same 17. `Mix` clamps to -1..1, so k travels as k/7 and the shader multiplies by 7.

**Until the plug-in is rebuilt (stage 1)** the old record carries the best it can: `bend = clip(0.357 (K1 + K2 + K3), -1, 1)`, `amp = min(strength, 1)`. The old shader then shows about 40 deg of bend at most.
Do not raise what `bend` = 1 means: the old shader stretches the fish.
**Version 2 must land in one go** with the publish: a world process that restarts by itself picks up new Python while the running engine still speaks version 1, and the reef would go blank. Hold `VERSION = 2` and the new `REC` back until the plug-in is built and `publish` is the next command.

## 13. Decided where the notes disagree

- Bend: pulses (body note), not a lagged echo of the turn still to come (individual note). It has the counter-swing and needs no separate yaw rule.
- Long curves: ring buffer (shipped work), not chained lags (body note).
- Hover scull: 0.5 at 2.8 Hz. The body note's 0.25-0.3 at 1-1.5 Hz gives a quarter of the tail path its own source measured.
- Shark: rate carries the speed, from the blacktip itself [webb], not amplitude from *C. perezi*. At 0.36 L/s they agree on the rate (0.48 and 0.53 Hz).
- Glide: 1/v law, not exp(-t/0.8).
- Alignment: explicit term, though [katz] finds none; it is the usable dial.
- Clouds are held by each fish's own place, not by attraction. In slack water they are a swarm (P under 0.35 [tunstrom]); in a stream they face it and P is high. Both are right; the school note's limit holds only for slack water.
- Field speeds of 2-4 L/s and "facing a 5 cm/s stream" cannot both be true all the time: a fish facing 5 cm/s and swimming 16 would leave. So: the stream's speed between strikes, 13-15 cm/s in a strike, field speed in slack water.
- Alarm shrinks spacing by 0.30, not 0.45: M 0.70 L with 0.30, 0.58 with 0.45; filmed 0.68 [sosna].

## 14. Order of work, checks, cost, guesses

**Order.** Each step goes live by itself; the first two answer the owner's two complaints and need no engine change.

1. *Single-fish:* `body.py`, `kicks.py`, the new `move` and gaits, ROAM; old wire. **Tail-first travel and stiff bodies end here.** HOLD and GO first, then ROAM. The ray's wings are one line and come first of all.
2. *Single-fish:* wire version 2, plug-in, shader, `species.json` body table, bench, one publish.
3. *Schools, beside 1:* `school.py` with states and the interface of section 2 against the stub; visitors on the new rule; then C-starts and dives when `escape` is there.
4. *Schools:* `hunt`, waves, mills. *Single-fish:* bites, cleaning times, fins, braking; signal jumps last.

**Checks.** 40 s of the real World by day on the built reef, seeds 1-3; the two scripts in `scratchpad/t` serve for the first four. "Along the nose" is over the ground, as the owner sees it.

| what | pass | range from |
|---|---|---|
| backwards over 0.25 L/s, every species | under 0.1% of the time (was 28-33%), never longer than 0.1 s | the owner |
| ray | wings beat about once a second while it flaps | contract |
| backwards over 0.10 L/s | under 3%; bites apart | M 0-1.5% |
| mean speed through the water | chromis, anthias, dascyllus 1.0-3.0 L/s; others in table 9.1 +-25% while moving | [genin23][satt] |
| under 0.3 L/s | planktivores, wrasse, clownfish under 5%; surgeonfish, parrotfish under 10% | [satt]: 0-10% |
| sharp turns a second while roaming, slack water | table 9.1 +-35% | [satt] |
| bend: largest K over 1 | 15-40% of the time in all that roam; 90th percentile 1.8-2.5 | M |
| head first: sign of K1 = sign of the yaw of the next 0.2 s | over 95% | [thandiackal] |
| yaw over a pulse against the turn asked | within 1% | construction |
| tail sweep in a kick or steady beat, side to side | 0.15-0.25 L in 90% of beats | [disanto][akanyeti] |
| beat rate x sweep / speed, steady swimmers | 0.24-0.35 | [disanto] |
| heading about upstream at 6-11 cm/s, anthias | 68% within 25-40 deg | [genin24] 24-29 without strikes |
| fusiliers calm | P 0.80-0.95, nearest 0.7-1.3 L, holds together | [sosna], M |
| alarm | nearest 0.6-0.75 L in 3 s | [sosna] 0.68 |
| charge through the fusiliers | P under 0.4; nearest fish over 0.4 m from it; swimming at 110-160 deg to its course; whole in 5 s, in order in 15 (one run in nine took over 20) | [bartash][handegard] |
| shark through them | the same, hole 1.2 m or more; whole in 15 s | [handegard] 1.3 lengths |
| mill | turning about its middle over 0.8 for 90% of 40 s | M, [tunstrom] |
| wave | all 90 reached, 1.5-4 m/s; one false alarm at spread 1: mostly under 10 fish | M, [rosenthal] |
| C-start, chromis | 18-33 mm in 42 ms | [chromis] |
| rock, glass, surface, NaN, same seed | as the tests have it | |
| tick | under 4 ms mean, 9 ms p99, quiet machine; and at most 0.75 of the old code's, run turn about in one process | |

Tests to change with it: yaw a tick 0.15 -> 0.30 (M: 0.22 the worst), and 1.1 in ESCAPE; `quiet` (share of small fish under 1.2 L/s) goes, small fish swim; fusilier `spacing` 1.1 -> 0.85, trevally 0.95 -> 0.9; `f_high` at least 12 Hz under 7 cm; the cast's `wpo_cm` formula; the protocol test.

**Cost** (M, thread time, load 10, so compare, do not quote): today's tick 5.5 ms mean, 10.5 p99; kicks, pulses, gait, water and one rock sample for 620 fish 2.8 mean, 6.7 p99. That replaces `move` and most of `decide`, but it is not yet enough with the school on top. So:
kicks on even ticks only and school decisions on odd ones; one KD-tree, built every second tick, for everybody; rock sampled on the present rota (every sixth tick when well clear); one `heading` a tick, passed round; no `np.stack` or `np.clip` in inner steps where `np.minimum`/`maximum` will do.

**The guesses, all of them:** kick time by root of length; bend of turns under 60 deg; the lag of fin swimming; clownfish waggle; brake drag; strokes of rowers; `ride`; `fold` and swell-turning where marked G; dascyllus' sharp turns; home and guide gains (tested, not measured in fish); every `react` and the head-on factor; zigzag size;
hunt timing; cloud staying low after a fright; chase and jump sizes; fusilier, surgeonfish-school and sweetlips likenesses. Tune these by eye; leave the rest alone.

## 15. What the attack found

Code in `/tmp/claude-1000/s/596977375432/scratchpad/motion/model/` (`body, fish, school2, final, facing, wave, cost.py`; scratch, may vanish; `fish.py` is sections 4-6 in 130 lines and can be lifted). Real reef and real homes for the single fish; open water for the school.

**Seven animals alone** (20 s, 2 seeds, slack water / a strong stream of 4-9 cm/s at the fish):

| | backwards >.10 | >.25 L/s | mean L/s | sharp /s (wanted) | kicks /s | K over 1 | K p90 |
|---|---|---|---|---|---|---|---|
| chromis | 0 / 1.4% | 0 / .006% | 2.5 / 1.5 | 1.1 / .56 (1.3) | 1.8 / 1.1 | 31 / 18% | 2.4 / 1.9 |
| anthias | 0 / 1.5% | 0 / .005% | 1.8 / 1.6 | .73 / .54 (.6) | 1.4 / 1.1 | 23 / 19% | 2.1 / 1.9 |
| dascyllus | 0 / .1% | 0 / 0 | 2.0 / 1.1 | .88 / .48 (1.0) | 1.5 / .9 | 26 / 16% | 2.2 / 1.8 |
| surgeonfish | 0 / 0 | 0 / 0 | 1.5 / 1.6 | .44 / .44 (.45) | 1.0 / 1.0 | 30 / 29% | 2.3 / 2.3 |
| wrasse | 0 / 0 | 0 / 0 | 2.6 / 2.7 | .65 / .66 (.8) | 1.3 / 1.3 | 35 / 35% | 2.4 / 2.4 |
| parrotfish | 0 / 0 | 0 / 0 | 1.5 / 1.6 | .38 / .39 (.36) | .9 / .9 | 33 / 34% | 2.3 / 2.4 |
| snapper, holding | 0 / 0 | 0 / 0 | .05 / .38 | - | - | 0 / 1% | 0 |

Surgeonfish run 61 cm between sharp turns (field 32-67), chromis 13 (14), wrasse 55 (37), parrotfish 128 (89: a little too straight). Shark by the equations at 0.45 L/s: 0.61 Hz, sweep 0.19 L, 0.82 waves, beat x sweep / speed 0.26.

**Fusilier school** (3 seeds): P 0.88, nearest 0.84 L, 1.2 m across the radius that holds 90%, height s.d. 0.25 m. **Trevally school** P 0.97 (drilled: raise In to 0.5 if it shows). **Mill:** turning 0.94, all of the time, trevally and fusiliers, all 6 runs.
**Strike**, a charge at 2.4 m/s through the middle, 3 seeds each:

| from | P | nearest fish | swimming angle | whole again | in order again |
|---|---|---|---|---|---|
| the side | .92 -> .25 | .90 m | 126 deg | 2.1 s | 2.1 s (0.1-6) |
| head on | .92 -> .06 | .61 m | 127 | 1.5 s | 3.1 s |
| behind | .92 -> .06 | .93 m | 117 | 1.9 s | 4-12 s, one over 20 |
| shark .65 m/s, side | .92 -> .15 | 1.86 m | 133 | 4.2 s | 0.6 s |

One false alarm: 1-11 fish of 90 bolt at spread 1, 24-60 at spread 3. The copied zigzag reached all 90 in 5 of 5 runs at 1.8-3.2 m/s.

**Corrected because of it:** heading noise moved into the rate; mill guide 0.3 -> 0.6; alarm 0.45 -> 0.30; C-start speed from the first tick (the first draft covered 6 mm in 42 ms, filmed 18-33); pectoral rate refitted; back allowance for planktivores 0.15 -> 0 (7% -> 1.5%);
slow fish kick more seldom; facing the stream blended in from 1.2 cm/s, not 2; hide time from a measurement; curvature limit from vertebrae; 730 deg/s limit on a pulse; the tide.

**Not tested:** the second lag stage inside the steering loop (the school runs had one stage of tau, noise over tau; if a school weaves, go back to one and take K1 from the wanted rate); GO legs, bites, braking and residents' flight; the school among rock and glass and on a Route; `hunt`; the shader on the GPU; the whole tick with everything in it. Facing in weak streams (under 5 cm/s) stays looser than the field data. The body pulse rests on one filmed turn of a zebrafish.

## 16. Sources

Links and page notes are in the four notes beside this file, under the same names: [satt] Satterfield 2023; [genin23], [genin24] Ella & Genin; [ishi]; [calovi] Calovi 2018; [harpaz]; [marc] Marcoux; [hover] Di Santo 2025; [fulton]; [kajiura] ([kaj] there); [satoi]; [tu94]; [snap]; [leuco], [pere], [parrot], [cryan], [dasc]
(`individual-behaviour.md`). [disanto], [akanyeti], [howe], [yawc] (its 11), [thandiackal], [mchenry], [webb], [korsmeyer], [gibb], [hale], [walker], [drucker], [higham], [flammang], [backing] (its 4), [liu], [chadwell], [bonnet] (its 15, which also holds [gerstner]'s 730 deg/s), [ray] (`body-and-fins.md`). [filella], [calovi14], [katz], [hope],
[starescape], [bartash], [rosenthal], [sosna], [tunstrom], [handegard], [hein], [hobson], [shimmer], [mollies], [chromis] (`schools-and-predators.md`). [beat], [couzin05] (`../Aquarium build/animals.md`).

New here:
- [blumstein] Ashabranner et al. 2026, Diversity 18:267, https://doi.org/10.3390/d18050267 (read: Tables on ln flight distance, intercept 4.19 = 66 cm, and ln time to return, 3.17 = 24 s, -0.12 per companion; dusky damselfish of 11.5 cm, a pole at 0.5 m/s, 240 trials; company was 1.6 +- 1.2, so 4 is already a stretch).
- [brainerd] Brainerd & Patek 1998, Copeia 1998:971 (abstract only: the curvature a C-start reaches goes with the number of joints in the spine, 17-25 of them). The 30 for the zebrafish is from general knowledge.
