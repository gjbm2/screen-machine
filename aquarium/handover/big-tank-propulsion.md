# The big tank: how the animals move themselves through the water

Research note, 24 Dec 2026. It answers the owner's ruling of that day: the animals must not be carried along a path with a tail beat drawn on top. They move only by what their bodies and fins do to the water, by gliding on fins and body, and by the tank's current.

Reading marks used throughout:

- **[R]** I read the paper's own text.
- **[X]** I saw only an abstract, a search extract or a secondary source. Treat the figure as unchecked.
- **[own]** my own arithmetic or estimate from the figures given.

Lengths are total body length (BL or L) unless said. All amplitudes are peak to peak.

## 1. The short list

### What the literature says to build

1. **Command the shape, not the motion.** The backbone's bend (sharks, jacks), the wings' flap and twist (manta) and the flippers' stroke (turtle) are set in the animal's own frame. The animal's position and heading are never set. They come out of the forces. This is the standard "self-propelled swimmer with prescribed deformation" (Carling 1998, Kern & Koumoutsakos 2006), and it is what fish robots are modelled with.
2. **For a bending body: Lighthill's large-amplitude slender-body force plus section drag.** The water beside each section has mass that the section must push sideways. The reaction to that push drives the fish, and the push leaves the body at the tail's trailing edge. Section drag (sideways and skin friction) is added to it. The real-time fish-robot models I found are this pair (Porez and Boyer [X], Chen 2025 [R]); Eloy & Michelin 2024 [R] set out the theory and its limits.
3. **For wings and flippers: strips with lift and drag taken from the angle of the passing water, plus each strip's own water mass.** Lift and drag curves that hold from 0 to 90 degrees are in section 3.3.
4. **Keep the water's mass in the mass matrix, never as a force.** Step the total momentum of body plus attached water; solve a 6 by 6 system for the body's velocity each step (section 3.5). This removes the one known instability and gives recoil for nothing.
5. **Behaviour asks; a motor layer answers.** Behaviour asks for speed, heading and depth. The motor layer sets beat rate (speed), a steady bend added to the wave (turn), fin angles and body tilt (depth), and when to stop beating (glide). This is Tu & Terzopoulos's split of 1994, and it still stands.
6. **Tune three or four numbers per species until the measured gait comes out**: body lengths travelled per beat, Strouhal number, head swing. Today's species numbers in the code already match the measurements (section 5). The new model must return them as results.

### What to avoid

- **A root moved along a path with the wave drawn on it** (today's motion, and the usual games practice: Abzu's fish are shader waves on meshes moved by a steering model). Section 2.6 says where it looks wrong.
- **Sideways drag alone as the water** (Tu & Terzopoulos 1994, and later graphics work). Tan and others (2011) showed it gives different gaits from real water. It has no reaction force, so the stride comes out short and the tail must race.
- **The water's mass applied as a force from last step's acceleration.** It goes unstable when the water's mass is near the body's, and for a fish moving sideways it always is.
- **Drawing a head swing on top.** The head swing is the recoil. If the drawn wave already contains it and the body frame also recoils, it is counted twice. Command curvature, which contains no rigid motion.
- **Full fluid simulation or learned swimming policies.** Tan 2011 took 1.3 to 12.8 s per frame; the learned swimmers [X] are trained inside such solvers. Neither is needed.

### What the eye uses to tell swimming from sliding

1. **Speed is tied to the beat.** A shark covers a fixed 0.5 to 0.8 of its length per tail beat, a jack about 0.8, a manta about 1 to 2 body lengths per wing stroke. Faster means a faster beat. A sliding animal breaks this at every speed change.
2. **The wave slips backwards through the water only a little.** The wave runs down the body at 1.2 to 1.5 times the swimming speed, so each crest stays nearly still in the water while the body threads past it. Drawn waves on a moved root slide.
3. **The nose swings.** The least sideways motion is about a fifth of the way back from the nose, not at the nose. The nose swings against the mid body; in sharks by about half the tail's swing at slow speed.
4. **Turns are made by the body and cost speed.** The head goes first, the body bends into a C, the inside pectoral fin drops, and the shark slows by about a third. A manta banks and is carried round by its wings' lift. Nothing pivots about its middle.
5. **Stopping the beat is not stopping.** A big animal glides for seconds and loses little speed. A requiem shark sinks while it glides; a sand tiger hangs level; a manta holds its wings raised.
6. **Wing and flipper swimmers pulse.** A turtle gains speed on each downstroke and coasts for the other two thirds of the cycle. A manta's speed and height rise and fall once per stroke, with a pause at the top.

## 2. Prior art

### 2.1 Reaction theory (Lighthill)

Lighthill 1960 (small amplitude) and 1971 (large amplitude) treat the fish as a slender body. Each cross-section drags a mass of water sideways with it ("added mass"). The fish makes thrust by throwing that sideways momentum off the tail's trailing edge. The mean thrust depends only on what the tail's trailing edge is doing. I did not read Lighthill's papers; I read the theory as set out, with the formulas, in Eloy & Michelin 2024 [R], who state it matches Candelier, Boyer & Leroyer 2011.

Stated limits [R, Eloy & Michelin]: it is flow without viscosity, so drag must be added beside it; it breaks the smooth-flow condition at the trailing edge, so the force near the tail tip is too large unless corrected (Yu & Eloy 2018, not read); and "a swimming fish cannot fully prescribe its kinematics because of recoil": the body must be free to shift and turn so that Newton's law holds.

### 2.2 Drag theory (Taylor)

Taylor 1952 (not read) takes the force on each section as the drag of a cylinder in the local cross-flow. It suits thin, slow, long swimmers. For fish-shaped bodies at swimming speeds the reaction force dominates, and drag theory alone under-predicts the stride [X, standard teaching]. It survives as the "resistive" half of the pair in 2.3.

### 2.3 Fish-robot models (the working practice)

- **Boyer, Porez and others** (2008 to 2014). Porez, Boyer & Ijspeert 2014 [X: three copies refused automated reading]: Lighthill's large-amplitude force plus drag, in a Newton-Euler recursion over the robot's links; runs in real time; forward speed within 16% of the AmphiBot III robot after one calibration of a few drag numbers.
- **Chen, Jin & Wang 2025** [R, skimmed]: the same pair for a robot-fish simulator. Added mass per length of body = (1/4) pi rho h^2, h the section's depth. Rigid head with its own added-mass matrix. Drag force proportional to section velocity with fitted coefficients.
- **Kelasidi, Pettersen & Gravdahl 2014** [X: copies refused]: swimming snake robot in a current. Drag (linear and quadratic), added mass and fluid moments per link, all on the velocity relative to the moving water. Added mass along the link's length is taken as zero.
- **McIsaac & Ostrowski 2003** (eel robot): not fetched.

### 2.4 Prescribed shape, free body

Carling, Williams & Bowtell 1998 and Kern & Koumoutsakos 2006 [X: journal and lab copies refused] prescribe a backward-travelling wave of curvature and let the body move under the computed water forces, so speed, sideways slip and yaw all come out. Their water is full simulation; the idea of a prescribed shape with a free body is what carries over. A much-quoted reference midline from this line of work [X, secondary source]: sideways displacement = 0.125 L (0.03125 + s/L) / 1.03125 x sin(2 pi (s/L - t/T)).

### 2.5 Graphics

- **Tu & Terzopoulos 1994** [R]. Spring-and-mass fish with muscle springs. Water force on each surface triangle = -A (n.v) n when the triangle moves into the water, otherwise zero (A area, n outward normal, v velocity relative to the water). So: normal only, linear in speed, no water mass, no skin friction. Pectoral fins give a force of the same form. Motor controllers turn "swim at this speed" and "turn by this angle" into muscle amplitude and frequency; speed rose roughly in step with both. Their layering (intention, behaviour, motor controller, muscles, physics) is the right one. Their water is not.
- **Tan, Gu, Turk & Liu 2011** [R]. Jointed bodies coupled both ways to a full water simulation; gaits found by optimisation. 1.3 to 12.8 s per frame (manta 10.9 s); optimisation took hours to two days. Their test of a "simple water" (force from the square of each surface patch's normal speed, as Wu & Popovic 2003) gave "considerably different" gaits, including a fish folding sharply at its middle.
- **Learned swimmers** [X]: Verma, Novati & Koumoutsakos 2018 (schooling learned inside 3D flow simulation); a three-link fish learning in ideal flow (arXiv 2009.14280); a robot fish with physics-informed learning (Sci. Rep. 2023). All need a water model underneath; none is real-time character work.

### 2.6 Games and film, and where it shows

Abzu [R: interview with its studio]: "Most fish in the game were animated using mathematical motion in their materials alongside morph target posing, which freed them from needing expensive skeletal rigs." The fish are instanced meshes moved by a steering model, with side-to-side shift, yaw about a pivot, a travelling wave and a roll added in the shader as cosines, masked to the rear of the body. The Godot engine's tutorial on thousands of fish describes the same recipe [X]. It is today's big tank motion.

Where it looks wrong: the wave is not tied to the distance covered; the nose is locked to the path; a turn rotates the whole animal about its middle; speed changes come with no change in the beat; a stopped beat stops the animal or leaves it sliding at full speed; nothing sinks. It passes for small fish in a crowd. It fails for a 2 m animal filling a 1.5 m window.

### 2.7 Which model the literature would pick

For a real-time, physically driven shark, ray and turtle: the reaction-plus-drag pair on a free body for anything that bends, and lift-and-drag strips on a free body for anything that flaps. **I found no better practice than the plan.** The plan needs the corrections in section 8.

## 3. The forces

### 3.1 A bending body (sharks, jacks, the manta's tail, any long fin)

Cut the backbone into 20 to 30 sections. For the section at distance s from the nose (s runs nose to tail):

- t = unit vector along the backbone, pointing towards the tail. n = unit vector across it. In 3D use two: sideways (n_y) and vertical (n_z).
- w = the section's velocity minus the water's velocity at that place (so a current is included).
- u = w . t (along the body). v = w . n (across it).
- m = mass of water carried per metre of body in that direction. Sideways: m_y = rho pi b^2, with b half the section's depth including any fin standing on it. Vertical: m_z = rho pi a^2, a half the width (pectorals included). [R: Eloy & Michelin; Chen gives the same as (1/4) pi rho h^2 with h the full depth.]

**Reaction force per metre** (Lighthill, large amplitude) [R]:

    f = - d/dt( m v n ) + d/ds( m u v n ) - (1/2) d/ds( m v^2 t )

Summed over the body, the middle terms cancel between neighbours and leave only the tail end:

    F = [ m u v n - (1/2) m v^2 t ] at the tail's trailing edge  -  d/dt ( sum over sections of m v n ds )

Check [own]: for a wave of half-swing A (half the peak-to-peak figure) and wave speed c on a fish moving at U, the mean thrust is (1/4) m A^2 k^2 (c^2 - U^2) with k = 2 pi / wavelength and m taken at the tail. Thrust needs the wave to run faster than the fish. It is Lighthill's small-amplitude result, mean thrust = (1/2) m < (dy/dt)^2 - U^2 (dy/dx)^2 > at the tail [R].

**Section drag per metre**, added to it (the "resistive" half):

    across:  f_n = - (1/2) rho C_n (2b) |v| v n        C_n about 1 for a rounded section, up to 2 for a flat fin   [X, standard values]
    along:   f_t = - (1/2) rho C_f P |u| u t           P = the section's girth; C_f about 0.004 to 0.01              [own, see 3.4]

**The tail tip.** Multiply the tail-edge term by a factor K between 0.6 and 1 and tune it (the theory over-predicts there; Yu & Eloy 2018, not read). A tall, narrow tail (the jack's; the blacktip's upper lobe) is better taken as a wing strip (3.3) than as the last slender section [X: Lighthill 1970 treats the lunate tail this way; not read].

**Section depth matters.** Lighthill's thrust uses the depth at the tail's trailing edge; recoil is set by the depth forward. A deep front (first dorsal, pectorals seen from the side) and a narrow tail stalk are how real fish keep the head from swinging wildly [X, Lighthill 1970]. Use the real side outline with fins.

### 3.2 Weight, buoyancy and static trim

- Weight in water W = m g beta. beta = 0 to 6% for requiem sharks (58 animals, nine species) [R: Iosilevskii & Papastamatiou 2016]. Bone & Roberts 1969 [X]: from about 7% down to under 1% across sharks; pelagic sharks 1.6 to 4.3%.
- The sand tiger is the exception: it gulps air into its stomach and is "normally neutrally buoyant, able to hang almost motionless in the water column" [R: Elasmobranch Husbandry Manual 2004]. beta = 0, trimmed level.
- A requiem shark must make W as lift. Sources disagree on where. Wilga & Lauder [R]: in steady level swimming the leopard shark's pectorals give almost no lift (held at about -5 degrees to the flow); the lift comes from the body, held nose-up (11 degrees at 0.5 L/s, falling to 0.6 degrees at 2 L/s), and from the tail, whose jet points about 30 degrees below the horizontal. The pectorals are for rising, sinking and turning. Iosilevskii & Papastamatiou [R] model requiem sharks with the pectorals as the main lifting surface. In the model both come out of the same sections and strips: do not choose, just let the body's vertical added mass and cross-flow drag and the pectoral strips all act.
- Minimum speed [R: Iosilevskii]: v_min = sqrt( 2 W cos(g) / (rho S C_Lmax) ), g the path's slope, S the lifting area. Below it the shark sinks or tilts up. Glide slope with no thrust: atan( C_D / C_L ) at the lift held. Their measured lift and drag curve is a wind-tunnel figure I could not read as numbers.
- Check that the balance closes [own]: a 1.4 m blacktip of about 20 kg with beta 4% weighs 8 N in water. At 0.85 m/s the dynamic pressure is 370 Pa. Pectorals of about 0.06 m2 would need a lift coefficient of 0.35: easy. At half that speed they would need 1.4: not possible, so a blacktip that slows below about 0.5 m/s must tilt up or sink. That is the "sharks must keep swimming" look, and it should come out of the model.

### 3.3 A wing or flipper strip (manta wing, turtle flipper, pectoral fin, tall tail fin)

Cut the wing into 8 to 12 strips across the span. For a strip of chord c and width db:

- q = the water's velocity relative to the strip, taken at the point three quarters of the chord back from the leading edge (this point makes the strip's own pitching count correctly) [X, standard thin-wing practice].
- alpha = the angle between q and the strip's surface.
- Lift acts across q, drag along q:

      dF = (1/2) rho |q|^2 c db ( C_L(alpha) x lift direction + C_D(alpha) x drag direction )

- Curves that hold from 0 to 90 degrees, from plates measured at Reynolds numbers of 10^4 to 10^5 (alpha in degrees) [R: Su, Fan, Onoue, Vejdani & Breuer 2025]:

      C_L = -0.44 exp(-0.47 alpha) + 1.19 sin(1.74 alpha + 20)
      C_D = 1.04 + sin(1.72 alpha - 70)

  Slope 2 pi per radian below about 8 degrees; peak lift near 40 degrees; C_D about 2 at 90 degrees. Centre of pressure, as a fraction of the chord from the leading edge: 0.247 + 0.016 alpha^0.6 + 0.026 alpha exp(-0.11 alpha). Mirror for negative alpha.
- The strip also carries water: mass rho pi (c/2)^2 db, acting on motion normal to the strip. Put it in the same bookkeeping as the body sections (3.5).

Two corrections, each one number to tune:

- **Finite span.** Multiply C_L by AR / (AR + 2). The manta's aspect ratio is 3.5 [R: Fish 2016], so about 0.64. [X, lifting-line rule]
- **Unsteady lag.** A flapping wing makes less lift than these steady curves say. The measure is k = pi f c / U. For a manta at 0.24 Hz, mean chord about 1.2 m and 0.5 m/s, k is about 1.8, where the classical lag factor is about 0.5 to 0.6 [X, Theodorsen's function, from memory]. Start with 0.6 on the lift and tune it until the manta's measured beat-against-speed line comes out (section 5.3).

### 3.4 Drag numbers to start from

- Skin friction on a turbulent plate at Reynolds 2 x 10^6 is about 0.004 on the wetted area [X]. A swimming body is thought to pay several times the rigid figure [X]. Start C_f at 0.008 and tune it against the stride.
- Iosilevskii & Papastamatiou [X: search extract of their paper]: zero-lift drag coefficient about 0.17 on the body's largest cross-section, for a 3 m shark at 0.7 m/s.
- Glide decay [own]: dU/dt = -k U^2 with k = (1/2) rho S C_d / (m (1 + 0.05)). For a 2.3 m sand tiger of about 100 kg with 2 m2 of skin and C_d 0.008, k is about 0.08 per metre: it loses half its speed over about 9 m of glide. A glide of a few seconds costs little speed. The film agrees (section 7).
- Turtle: the robot turtle's speed swings between about 0.5 and 0.71 m/s each cycle [R for the 0.71 peak and 0.60 mean; the 0.5 is my inference], which gives k of about 0.2 per metre for a 0.61 m shell, so about 0.12 per metre for a 1 m animal [own].

### 3.5 Stepping it: momentum form

The trap: the reaction force contains the body's own acceleration. The water mass beside a fish moving sideways is about equal to the fish's mass. Feeding last step's acceleration back as a force is then unstable at any step size.

The cure (Kirchhoff's equations for a body in ideal fluid; this is how the robot models are built [X: Kanso and others 2005, from memory; Boyer and Porez]):

1. Each step, from the commanded shape, build the 6 by 6 water-mass matrix M_A of the whole animal: for each section or strip, add its mass m along its own normal, with its lever arm from the body's reference point.
2. Split each section's velocity into the part due to the body's motion (unknown: linear velocity V and spin W) and the part due to the changing shape (known). The water's momentum is then M_A (V, W) + P_shape, where P_shape is the momentum the shape change alone gives the water.
3. Keep the total momentum of body plus attached water, linear and angular, in world axes about a fixed point: Pi = (M_B + M_A)(V, W) + P_shape.
4. Step it with the outside forces only: Pi_new = Pi + dt x ( tail-edge term + section drag + strip lift and drag + weight and buoyancy ). Treat the drags half-implicitly: force = -k |v_old| v_new.
5. Solve (M_B + M_A)(V, W) = Pi_new - P_shape for the body's velocity. Move the body.

What this buys:

- No instability from the water's mass, at 1/60 s or any step.
- **Recoil comes out by itself**: when the shape throws water momentum to the left, the body's velocity shifts right at once.
- No second time-derivative of the shape is needed.
- The per-section formula of 3.1 is still the truth being stepped; step 4 uses only its tail-edge term because the rest is the change of the water's momentum, which step 3 already holds.

Step size: 1/60 s gives 14 steps per beat at a jack's 4 Hz and over 100 at a sand tiger's 0.37 Hz. Use two to four sub-steps for the jacks if the tail-edge term chatters.

A current: use w = section velocity minus local water velocity everywhere, as written. For a slow, steady gyre this is enough. It leaves out the push of a sharply changing flow, which only matters right at an inlet jet [own].

### 3.6 The commanded shape

- **Command curvature along the backbone**, kappa(s, t) = envelope(s) x sin( 2 pi ( s / wavelength - f t ) ) + turn(s, t). Build the backbone from it by integrating from a reference point. Curvature holds no rigid shift or turn, so nothing is counted twice.
- Then **remove the shape's own net momentum**: place the built backbone so that the shape change alone gives the body no net linear or angular momentum (subtract the mass-weighted mean position and mean rotation each step). Kern & Koumoutsakos do this [X].
- The **measured sideways envelope is the test, not the input**. Across 44 fish species [R: Di Santo and others 2021]: swing = 0.05 - 0.13 x + 0.28 x^2 body lengths (x = 0 at the nose, 1 at the tail); least at x about 0.2 to 0.25; nose median 0.03, tail median 0.18. Sharks swing the nose more (section 5).
- **Turning**: add a steady bend towards the turn, strongest in the front half, leading the body's turn. The same forces then turn the animal and slow it. Sharks also drop and angle the inside pectoral (section 5.1).
- **Starting and stopping**: ramp the wave's amplitude over about one beat. A glide is amplitude zero with the body held straight (sand tiger: "tail held straight behind, pectorals out and down about 15 degrees" [R: Tate 2013]).

## 4. The motor layer

Behaviour gives a wanted speed, heading and depth. The motor layer has only the animal's own means:

| Wanted | Sharks, jacks | Manta | Turtle |
|---|---|---|---|
| Speed | Beat rate from the species line; amplitude nearly fixed. Correct the rate by the speed error. | Stroke rate from the species line; pause at the top of the stroke when slow. | Stroke rate; long coast between strokes when slow. |
| Turn | Steady bend, head first; inside pectoral down. | Bank: outer wing beats harder. The wings' lift then carries it round. | One front flipper strokes harder; rear flippers steer. [X] |
| Depth | Pectoral angle and body tilt. A requiem shark sinks when it slows. | Body pitch; lift from the wings. | Body pitch from the flippers' stroke plane; lungs set trim. [X] |
| Rest | Glide: wave off, body straight. | Wings held raised. | Flippers trailed or held out. |

Glass and other animals are avoided by asking early, through this layer. Never by moving the root. A big animal cannot turn inside its own length, so behaviour must look further ahead than it does now: at least the distance covered in the time a routine turn takes (section 5.1).

## 5. The animals in numbers

### 5.1 Sharks

| | Sand tiger (Carcharias taurus) | Blacktip reef shark (C. melanopterus) |
|---|---|---|
| Tail beat at cruise | 0.37 Hz in aquaria (one full beat 2.72 +/- 0.10 s) [R: Tate 2013]. Wild at wrecks 0.34 Hz by night, 0.39 by day [R: student study, low weight]. | 1.13 Hz at 0.80 L/s, animals of 0.97 m in a pool [R: Webb & Keyes 1982]. |
| Body lengths per beat | About 0.79 at night (1.27 beats per body length) [R, same student study]. By day they mill: 2.94 beats per length. | 0.72 [R]. Other sharks 0.51 to 0.74 [R]. |
| Cruise speed | About 0.29 L/s [own: 0.37 Hz x 0.79]. | 0.80 L/s mean in the pool; up to 4 L/s [R]. |
| Tail swing | Not measured; use 0.18 to 0.20 L (bull shark 0.16, nurse 0.21) [R: Webb & Keyes]. | 0.18 L, falling with speed: about 0.20 - 0.019 x (speed in L/s) [R]. |
| Wavelength | Not measured; use 1.0 L. | 1.07 L; = 1.29 - 0.17 x (speed in L/s) [R]. |
| Wave speed / swim speed | | 1.21 L/s against 0.80: the fish goes 0.66 as fast as its wave [own]. |
| Strouhal number | About 0.24 [own]. | 0.25 [own from R figures]. |
| Weight in water | None: stomach air. Hovers. [R: Husbandry Manual] | 0 to 6% of weight in air (requiem sharks) [R: Iosilevskii]. |
| Gliding | 0.6% of the time in aquaria; swims 98.9% of it; circles one way 99.7% of the time [R: Tate]. | Swim-and-glide is the requiem habit: beat, glide down, beat [R: Husbandry Manual, citing Weihs 1973 and Klay 1977]. |

Shared shark facts:

- **Beat rate rises in a straight line with speed**, more steeply than in bony fish. Amplitude falls a little as speed rises [R: Webb & Keyes]. At slow cruise (0.2 to 0.5 L/s) the wild Caribbean reef shark instead raises amplitude with speed and keeps the rate near 0.53 Hz: tail swing = 0.80 x speed - 0.09 body lengths, speed in L/s [R: Kajiura and others].
- **The nose swings.** The sideways swing is least about 0.2 L back from the nose and grows forward of that [R: Webb & Keyes]. Caribbean reef shark: nose swing = 0.46 x speed - 0.06 body lengths, so about 0.10 L at 0.35 L/s against 0.19 L at the tail [R]. Its head swings slightly faster than its tail beats (0.62 against 0.53 Hz) [R]: part of the head's swing is the animal's own searching, not recoil. Model: recoil gives the base; an optional small commanded neck bend at a slightly different rate gives the rest.
- **The centre of mass barely surges.** Within a beat a fish's centre moves fore-and-aft and sideways by only 0.2 to 0.75% of its length [R: Xiong & Lauder 2014, 20 cm fish]. A shark's speed does not visibly pulse with the beat. The eye reads the nose and the stride, not a pulse.
- **Body tilt.** Leopard shark: nose up 11 degrees at 0.5 L/s, 0.6 degrees at 2 L/s [R: Wilga & Lauder]. Tail jet about 30 degrees below level [R].
- **Routine turns** [R: Hoffmann & Porter 2019, bonnethead sharks; the same lab on spiny dogfish]: the inside pectoral is brought forward, twisted and dropped (drop 2 to 18 degrees, mean 10); the more it drops, the faster the turn. The body bends so that nose-to-tail-stalk distance shortens by 19 to 53% (mean 37%). Speed at the peak of the turn 0.60 to 1.02 L/s (mean 0.76), having fallen by 0.12 to 0.38 L/s (mean 0.23) from the entry speed. Routine dogfish turns average 27 degrees a second. Flat-out turns, for scale: sandbar shark 250 degrees a second at a radius of 0.19 L; scalloped hammerhead 470 at 0.18 L; leopard shark 187 [R: their table of earlier studies].
- **Frequency against size** [R: Sato and others 2007, cruising divers]: stroke rate = 3.56 x mass^-0.29 Hz at a cruising 1 to 2 m/s. It gives 0.94 Hz at 100 kg: an upper mark for a sand tiger pushed to speed, not its tank cruise.

### 5.2 Jacks (bigeye trevally stands in the nearest measured carangid)

| | Figure |
|---|---|
| Tail swing | 0.23 L in jack mackerel, the same at all speeds (all species pooled 0.21) [R: Hunter & Zweifel 1971]. 44-species median 0.18 [R: Di Santo]. |
| Speed against beat | Speed depends on beat rate and length only; 0.83 body lengths gained per extra beat [R: Hunter & Zweifel]. The paper's offsets are in the code already (aquarium/tools/bigtank_jack.py, hertz()); one printed number was unclear in my copy, so check it against the paper before changing it. |
| Wavelength | Carangid-type swimmers about 0.9 to 1.1 L; crevalle jack varies by about 0.2 L [R: Di Santo]. |
| Strouhal number | Median 0.29 across species (middle half 0.24 to 0.35) [R: Di Santo]. |
| Weight in water | None: swim bladder. [X] |

### 5.3 Manta

| | Figure |
|---|---|
| Stroke rate | f = 0.189 + 0.223 x speed (Hz; speed in body lengths a second) over 0.2 to 2.25 BL/s; nine mantas in aquaria, 152 sequences [R: Fish and others 2016]. Body length here is the disc's length: 1.85 m for a 3.5 m span. |
| Cruise speed | Sample animals averaged 0.29, 0.36 and 0.76 BL/s; feeding 0.25 to 0.47 m/s [R]. |
| Body lengths per stroke | 1.0 at 0.25 BL/s, 2.1 at 0.76, 3.3 at 2.25 [own from the line]. |
| Wing-tip swing | 0.82 +/- 0.23 BL, the same at all speeds; higher above the body than below it [R]. |
| Strouhal number | 0.96 at 0.2 BL/s falling to 0.25 at 2.25; inside 0.2 to 0.4 only above 0.72 BL/s [R]. Slow mantas are far from the efficient band: they are holding themselves up. |
| The stroke | A wave runs along the span from root to tip, less than one wavelength on the wing; twist about 30 degrees at three-quarter span. The wing pauses at the top of the stroke, most when slow, and the speed rises and falls with it [R]. |
| Weight in water | Heavier than water; amount not found. Lift from the wings holds it up and turns it [R: Fish and others 2018]. |
| Turning | Banks. Lift's inward part turns it. Powered and gliding turns both seen. Radius: I read a mean of 0.38 body lengths in the paper [R: Fish 2018]; the earlier note (research_notes/Aquarium views/open-water.md) records, from the same paper, median 1.75 m, mean 5.8 m, mean 18 degrees a second, bank 3 to 80 degrees, outer wing about 1.7 times the inner. The two radius figures do not obviously agree: check the paper's table before using either. |

### 5.4 Green turtle (what big-tank-turtle.md lacks)

| | Figure |
|---|---|
| Stroke cycle | 4.2 +/- 0.32 s (0.24 Hz) in wild green turtles [R: van der Geest and others 2022]. |
| Five stages | Downstroke (fastest; 19.7 +/- 1.4% of the cycle; flipper twisted -72 degrees), sweep back towards the shell's midline, first recovery, upstroke (slow, straight, twisted +28 degrees), second recovery. One worked cycle: 0.9, 0.8, 0.9, 1.1, 0.6 s of 4.3 s. The tip draws a closed loop seen from the side [R]. |
| Where the thrust is | Only in the downstroke and sweep: about 1.4 s of 4.3 s, a third of the cycle. The upstroke gives lift, not thrust [R: van der Geest and others 2023, robot turtle of 0.61 m shell]. |
| Speed pulse | Robot at 0.23 Hz: mean 0.60 m/s, peak 0.71 m/s each stroke [R]. |
| Speeds | 0.2 to 1 m/s seen in the wild [X]. Economical cruising speed 0.19 to 0.32 m/s; the product of drag coefficient and frontal area is 8.6 times a penguin's [X]. |
| Strouhal number | 0.24 (robot) [R]. |
| Weight in water | Near none; trimmed by lung air [X]. |

## 6. The tank's current

- **I found no measured water speeds for a big display tank.** Georgia Aquarium's Ocean Voyager turns its water over about once an hour [X]; Okinawa's Kuroshio Sea is 35 x 27 x 10 m [X]; neither comes with a flow speed. The Husbandry Manual [R] asks only for "a gentle current" for sharks.
- A fish-farm rule of thumb [X]: a round tank's water circles at 15 to 20% of the inlet jets' speed.
- So the current's speed is a free number. A slow gyre of 0.05 to 0.15 m/s around the tank is my suggestion [own, unsourced]. For a sand tiger cruising at 0.65 m/s that is a tenth to a quarter of its speed: enough to see it crab slightly across the flow and cover ground faster one way than the other.
- How animals behave in it: sand tigers in aquaria circle one way 99.7% of the time [R: Tate]. Whether that is with or against the flow I could not find. Fish in general head into a current and hold station by swimming at its speed [X]. In the model none of this needs writing: forces use velocity relative to the water, so an animal beating at its usual rate goes slower over the ground upstream, and one that glides is carried.

## 7. Real film

Fifteen clips were fetched (public video, 720p or less) into `~/.cache/sm-bigtank/reference/`, named by their YouTube id. They are reference only and never go into git. Nine are worth keeping and were copied, with thirteen strips of frames in time, to `C:\Users\Greg\Pictures\Big tank\reference\`. The number on each strip frame is the clip time in hundredths of a second.

**How it was measured, and how far to trust it.** I tried to follow each animal's outline by program (centre line, tail and nose swing, speed against the background). It did not separate the animals from their backgrounds reliably, so none of its numbers are used. Everything below was read by eye from the strips. Timings are good to about one strip frame. Only the manta clip has a fixed camera, so only it gives a speed. **No tail or nose swing in body lengths could be measured from any clip**; use section 5 for those.

| Clip (name in the Pictures folder; id) | What it shows | Read from it |
|---|---|---|
| manta - big tank, fixed camera (u7deClndzQw), 136 to 162 s | Two mantas pass side on, close to the glass, in Okinawa's Kuroshio Sea tank. Fixed camera. | Speed 0.24 to 0.25 body lengths a second (46 to 54 pixels a second against a disc 190 to 220 pixels long). The rear animal strokes every 4.0 to 4.5 s (wing low at 146.0, 150.5, 154.5 s): 0.23 to 0.25 Hz, where Fish's line gives 0.24 Hz at that speed. So about one body length per stroke. Before that run it held its wings at the top for 3 s, then came down in half a second to a second. Downstroke about 1 to 1.5 s; upstroke 1.5 to 2 s. Tip swing about 0.6 body lengths, two thirds of it above the body. **The lead animal glided for the whole 12 s it was in view, wings held raised, and kept pace with the one that was stroking.** |
| the same clip, 108 to 120 s | A smaller ray (not a manta) climbs the glass belly-first, then loops away at the top. | The climb up the glass is real behaviour and is made with steady, quick strokes. The strokes are too quick to count at two frames a second. |
| sand tiger - wild, side on (Q3uGUGGhi0Y), 4 to 28 s | A wild sand tiger passes a rock, then is followed. Small, soft picture. | Past the rock it covers about 0.4 body lengths a second (rough: 125 pixels in 3 s for a shark 100 pixels long; the camera drifts). Seen from behind (8 to 12 s) the tail goes from long to short to long in about 1.75 to 2.4 s: one beat in roughly 2 s. Low confidence; the measured figure is 2.6 to 2.9 s. The body in front of the tail stalk stays almost straight. |
| sand tiger - aquarium, several views (WhXj-t6Z3yo), 50 to 57 s | From above, over sand, with its shadow. | For 7 s the body and tail hardly move while it travels slowly over the sand. This is the sand tiger's hanging, creeping gait: the tail does not beat steadily. |
| sand tiger - turning overhead (5aUvaohwAhw), 0 to 14 s | Passes over a tunnel and turns away. | The head turns first and the trunk follows it round; both pectorals stay spread and flat. Swimming away (9.3 to 13.6 s) the body bends one way and then the other in about 3 s: about 0.33 Hz, close to the measured 0.37 Hz. |
| sand tiger - passing overhead (PQVBO9ziYr4) | Close pass from directly below. | Outline only: how wide the head and pectorals are against the body. No timing. |
| reef shark - wild, side on (3B9m14gfcO0), 40.6 to 46.6 s | A Caribbean reef shark followed along a reef slope. | The tail fin opens to the camera at about 43.6, 44.9 and 46.2 s: a beat about every 1.3 s (0.77 Hz). Low confidence. It is faster than the 0.53 Hz measured for slow cruising in this species, and this animal is moving briskly. The nose visibly swings; the trunk is stiff. |
| turtle - wild, close (rzox2prJmPY), 0 to 21 s | A green turtle followed along a reef, seen from above and beside. | The near front flipper is raised forward at 5.0, 8.3, 11.3, 15.3 and 18.5 s: a cycle every 3.0 to 4.0 s, mean 3.4 s (0.30 Hz), against 4.2 s measured in the wild. In each cycle the flipper is up and forward for 1 to 1.5 s and trails down and back for 2 to 3 s. Twice it trails for 3 s with no stroke (0 to 3 s, 11.75 to 14.75 s) and the turtle keeps going. |
| turtle - aquarium, from above (R5YVVJoS8TY), 17 to 31 s | A green turtle working along a pool wall. | Slow manoeuvring, not cruising: the front flippers spread wide at 27.0 and 29.7 s (2.7 s apart) and it turns on the spot with the rear flippers out. |
| trevally - wild school (YY0_SILeLfc), 60 to 64 s | A school milling over a reef. | One fish turns through about a right angle in under a second with its whole body bent. The fish holding place in the school barely beat. No beat rate could be read. |

What the film adds to the papers:

- **Glides are long and cheap.** A manta coasting for 12 s beside one that strokes, and a turtle trailing its flippers for 3 s, both without visibly slowing. The glide numbers in 3.4 are the right size.
- **The manta's line holds in a tank**: 0.24 Hz at 0.24 body lengths a second, with the pause at the top.
- **A sand tiger mostly hangs.** Its tail beat is slow, sometimes absent for seconds, and its trunk stays straight. The eye expects that from this species, so its wave should be confined to the rear third at tank speeds.
- **Turns lead with the head.**

Clips fetched and not used: tKWMD0z032k and x7RoccAPaEg (sand tigers, nothing the others lack), UeQlT3Ycn5U and _LwAHRHxzqI (blacktip reef sharks too small in the picture, or absent), hPcMLXkyu64 and xaCyGTCnut0 (trevally too crowded to follow one fish). One download failed (qdh-91ITIis, refused). **There is no usable film of a blacktip reef shark here**; the reef shark clip is a Caribbean reef shark.

## 8. What I would change in the plan

The plan: shape set in the body frame; each element's force from its velocity relative to local water (water-mass reaction plus quasi-steady lift and drag); summed force and moment drive a free rigid body; behaviour asks for heading, speed and depth; a motor layer answers. **Confirmed.** Changes:

1. **Step momentum, not acceleration** (3.5). The water's mass goes in the mass matrix.
2. **Command curvature and remove the shape's own net momentum** (3.6). Do not command sideways displacement, and do not add a head swing.
3. **Include the tail-edge term.** "Added-mass reaction per element" alone, summed over a closed body with no shedding, gives zero mean thrust. The thrust is the momentum that leaves at the trailing edge. Give that term its own tuning factor.
4. **Wing strips need two factors**, finite span and unsteady lag (3.3), or the manta will be far too strong.
5. **Give each species its weight in water and trim** (3.2). It is what makes the blacktip keep moving, the sand tiger hang and the manta bank to turn.
6. **Make the gait the acceptance test.** For each species, run the free body at the measured beat rate and amplitude and check body lengths per beat, Strouhal number, nose swing and (manta, turtle) the speed pulse against section 5. Tune C_f, C_n, the tail factor and the lag factor, in that order.
7. **Look further ahead.** With no root to move, the glass is avoided only by turning early. Size the look-ahead from the routine turn rates in 5.1 and 5.3.
8. **Schools may use the reduced form.** For hundreds of small fish, take the tuned result of the full model: speed relaxes towards (body lengths per beat) x beat rate x length, and the drawn wave's phase advances with the beat that causes the speed. The beat is still the cause; nothing is carried. This is my judgement, for cost; the six large animals get the full model.

## 9. What I could not find or read

- Lighthill 1960, 1970, 1971; Taylor 1952; Yu & Eloy 2018 (tail-edge correction); Candelier and others 2011; Kanso and others 2005: not read. Their content here is as reported by papers I did read, or from memory where marked.
- Porez, Boyer & Ijspeert 2014; Kelasidi and others 2014; Carling 1998; Kern & Koumoutsakos 2006; Gazzola and others 2014 (Nature Physics); Smith and others 2015 (grey nurse hovering); Kajiura, Forni & Summers 2003 (shark turning); Gleiss and others 2017: copies refused automated reading or were not open. Abstracts or extracts only.
- McIsaac & Ostrowski 2003; the GDC 2017 talk on Abzu's art: not fetched.
- Sand tiger: tail swing, wavelength and cruise speed in body lengths measured in one study. The cruise speed above is beat rate times a stride from a student study.
- Blacktip reef shark: nothing newer than Webb & Keyes 1982, whose animals were under 1 m in a shallow pool.
- Manta: weight in water; mass and wing area for a given span.
- Green turtle: drag coefficient and frontal area as numbers; glide deceleration; speed in body lengths against stroke rate.
- Bigeye trevally itself: no kinematics; jack mackerel and crevalle jack stand in.
- Lift and drag coefficients of a whole shark as numbers (Iosilevskii's are in a figure).
- Any measured current speed in a large display tank, and which way sharks circle relative to it.
- From film: tail and nose swing in body lengths for any animal, the speed pulse per stroke of the turtle and manta, and a trustworthy shark speed. Following the outlines by program failed; only the manta clip has a fixed camera.

## 10. Sources

Read in the paper itself [R]:

- Eloy & Michelin 2024/25, "Flow associated with Lighthill's elongated-body theory", arXiv 2409.20162.
- Tu & Terzopoulos 1994, "Artificial fishes: physics, locomotion, perception, behavior", SIGGRAPH 94.
- Tan, Gu, Turk & Liu 2011, "Articulated swimming creatures", ACM Trans. Graph. 30(4).
- Chen, Jin & Wang 2025, robot-fish simulator, arXiv 2509.16145 (skimmed).
- Su, Fan, Onoue, Vejdani & Breuer 2025, quasi-steady plate forces, arXiv 2302.09602.
- Webb & Keyes 1982, "Swimming kinematics of sharks", Fishery Bulletin 80(4):803.
- Kajiura and others, Caribbean reef shark swimming from drone film, J. Fish Biol. (public copy par.nsf.gov/servlets/purl/10328655).
- Tate, Anderson and others 2013, sand tiger swimming in aquaria and spinal deformity.
- Sand tigers at North Carolina wrecks, student study, cdr.lib.unc.edu record 9z903d650.
- Elasmobranch Husbandry Manual 2004 (Smith and others, eds), chapters on swimming and buoyancy.
- Wilga & Lauder 2000 (J. Exp. Biol. 203:2261), 2002 (J. Exp. Biol. 205:2365) and their 2012 review chapter: abstracts and introductions in the papers.
- Iosilevskii & Papastamatiou 2016, R. Soc. Open Sci. 3:160406, doi 10.1098/rsos.160406.
- Xiong & Lauder 2014, centre of mass motion in swimming fish, Zoology 117:269 (abstract in the paper).
- Di Santo and others 2021, PNAS 118:e2113206118, doi 10.1073/pnas.2113206118.
- Hunter & Zweifel 1971, Fishery Bulletin 69(2):253.
- Fish, Schreiber, Moored and others 2016, Aerospace 3(3):20, doi 10.3390/aerospace3030020.
- Fish and others 2018, J. Exp. Biol. 221:jeb166041.
- van der Geest and others 2022, Sci. Rep. 12, doi 10.1038/s41598-022-21459-y.
- van der Geest and others 2023, Sci. Rep. 13, doi 10.1038/s41598-023-37904-5.
- Hoffmann & Porter 2019, bonnethead yaw turns, Integr. Org. Biol. (PMC7671128); Hoffmann, Buser & Porter 2019, spiny dogfish yaw turns (PMC6361209).
- Sato and others 2007, Proc. R. Soc. B 274:471 (PMC1766382).
- Gazzola, Argentina & Mahadevan 2015, PNAS, "Gait and speed selection in slender inertial swimmers".
- Giant Squid interview on Abzu, 80.lv.

Abstract or extract only [X]: Porez, Boyer & Ijspeert 2014 (Int. J. Robot. Res. 33:1322, doi 10.1177/0278364914525811); Kelasidi, Pettersen & Gravdahl 2014 (ROBIO, doi 10.1109/ROBIO.2014.7090422); Carling, Williams & Bowtell 1998 (J. Exp. Biol. 201:3143); Kern & Koumoutsakos 2006 (J. Exp. Biol. 209:4841); Gazzola, Argentina & Mahadevan 2014 (Nat. Phys., doi 10.1038/nphys3078); Verma, Novati & Koumoutsakos 2018 (PNAS); Smith, Scarpaci, Louden & Otway 2015 (Endang. Species Res. 27:69); Bone & Roberts 1969; Porter, Ruddy & Kajiura 2020 (Drones 4:78); the Godot shader tutorial; the turtle cruising-speed study.
