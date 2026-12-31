# Planted tank, Run 2, stage "world" (24 Dec, begun 15:05)

**State, 25 Dec 01:50: finished, with faults said below.** Eight rounds of looking (the last two by the second builder after the 01:15 cut-off), the hour's count before and after, the tests all pass (16, 25 Dec 01:48), and the plain film is `<workspace>/review/planted-world/world.mp4`. The worst still wrong: the discus pile up one before another less often than in the film, and one tetra in ten minutes wedges its tail 18 mm into the crook of a bent root (see "What is still wrong").

## What is here

| File | What |
|---|---|
| `aquarium/scene/planted.json` | Every number: the eye, the two tanks (shell, bed, every limb and ball of the set, how the grey picture shows the water), the water, the three kinds, their bodies, urges, clocks, distances, rank; each with its source beside it in a `_src` |
| `aquarium/service/world/planted.py` | The world on the platform's shared parts: `World`, `Cast`, `EVENTS`, four habits of this scene's own, the discus's bars, `hidden()` for the counter |
| `aquarium/service/world/planted_tetra.py` | The tetras: a six-piece body on `swim.py`, laminar friction, the kick, the choice of a way, the touch; compiled |
| `aquarium/service/tests/test_planted.py` | The shared checks of `test_scenes.py` and this scene's own |
| `aquarium/tools/planted_encounters.py` | What each TV sees in an hour, in pieces of 15 minutes, and the table |
| `aquarium/tools/planted_film.py` | The world recorded and drawn with the motion stage's grey fish; its sheets beside the film |
| `aquarium/tools/planted_sketch.py` | Now reads the layout and the eye from the scene file. Checked before and after at one size: every share the same to the last digit |

**Why two kinds of body.** The discus stand on `fins.py` and `life.py`, as the platform asks. The tetras do not: 120 of them on `fins.py` cost 9.8 ms a tick on this machine (measured, 24 Dec), and
the whole step may take 4. A tetra also moves otherwise: it kicks and glides, it does not row. So there are two `Pieces` and two `Swim`: seven discus with fins, and 120 light bodies.

**How the set reaches the animals.** `planted.solids()` turns the file's limbs into capsules and its balls into ellipsoids, `planted.heights()` its bed into a grid of 5 cm; the shared
`solids.py` does every touch from them. The leaves lie on the bed and stop nobody.

## How to run it

From the repo root; everything that computes goes through the gate.

    CPU="aquarium/tools/builder_cpu.sh python -m"
    $CPU aquarium.tools.planted_film tape TAPE.npz 90 --seed=3                 # the world's poses for 90 s, what happened, and the film's figures
    $CPU aquarium.tools.planted_film sheet SHEET.jpg TAPE.npz                  # twelve frames spaced as the film's sheet (SCENE_FILM_SS=1 in front: a third of the cost)
    $CPU aquarium.tools.planted_film compare OUT.jpg SHEET.jpg                 # the film's twelve above ours
    $CPU aquarium.tools.planted_film rows OUT.jpg TAPE.npz 5 4 20 --tv=left --width=480 --across=5
    $CPU aquarium.tools.planted_film clip OUT.mp4 TAPE.npz --long=20           # the most eventful 20 s
    $CPU aquarium.tools.planted_encounters piece A.json 15 --seed=1            # then: table A.json B.json C.json D.json
    $CPU pytest -q -s -p no:cacheprovider aquarium/service/tests/test_planted.py

## What the record carries beyond the platform's (for the animals' material)

A discus has five numbers in `x`, each -1..1 on the wire. `x[0]`: half of (left side fin up less right side fin up). `x[1]`: the brake, side fins spread face on. `x[2]`: its bars, 0 faint, 1 dark.
`x[3]`: back, belly and anal fins, 0 laid back, 1 raised as it shows itself. `x[4]`: the press of the soft back and belly fins, + lifts the nose: which way their ripple runs, and how strongly.
Its `phase`, `pect` and `pamp` are the side fins' rowing. A tetra sends nothing extra: `phase`, `amp` and `bend` are its kick (`amp` 0 while it sits), `pect` and `pamp` the flutter of its side fins.

## Rounds of looking

Sheets: `<workspace>/assets/planted/world/roundN_*.jpg`, the film's twelve frames above ours, at the same spacing in time. The film's own figures are in brackets.

**Round 1** (seed 1, 60 s). Went over a length in 5 s: 0.23 of the fish (0.20). Turned over 30 degrees: 0.50 (0.40). Did not move: 0.14 (0.20). Nearest neighbour 1.47 lengths (under 1). Worst:
(1) the tetras lay at every angle, some up at the surface, and shot off at over a metre a second; (2) the discus hung a length and a half apart, each on its own, never one before another; (3) their
noses rocked up and down as they went. Changed: a tetra's bend for a turn is set once, as the kick starts, and no longer steered by its own wagging head; a slower, shorter kick; a discus may take a
place close before or behind another (`berth`), which `life.py` does not allow; stronger soft fins.

**Round 2** (seed 2, 90 s). 0.21 / 0.47 / 0.21 for the same three; nearest neighbour 1.27; one crossed the tank and five followed it. Looked at: they stack one before another and close from a disc to a
line on the spot, as in the film; the tetras lie flat along the tank, scattered as in the film. Worst: (1) the nose still tilts and rocks under way (95 in 100 under 61 degrees a second; steep discs in
several frames): `life.py` points a hovering fish along its way, up or down; (2) far too many quarrels: 16 givings way and 4 shows in 90 s, so too many turning at once (3.3 of 7, the film 1 to 2 of 5);
(3) the group is looser than the film's and shows fewer full discs (0.42, the film 0.60). Changed: under way the nose takes only a fifth of its way's slope (`nose_goes`); the show's need fills in 25 min
instead of 5; a junior puts up with a senior for 7 s instead of 4; they draw together from 1.2 lengths; they look about every 11 s, and more strongly to where the water is open.

**Round 3** (seed 3, 90 s). 0.18 / 0.39 / 0.18; nearest neighbour 1.21; the nose is within 3 degrees of its wish and the discs in the frames stand level. Looked at: this is the first round that lives as
the film does. Three fish in a pile, one before another, close to the film's 0:06 frame; from 45 to 80 s first one, then four more go over from the roots to the open water, and the group is strung out
across the tank and closes up again. Nothing slides or snaps. Worst: (1) hardly anything but closing up is ever done (`join` began 34 times in 90 s; one peck in four minutes), because each wants to be
within 1.2 lengths and starts again at once; (2) two fish end at the far right behind one another, partly out of the picture's best part; (3) the cardinals are only pale dashes in this grey: too little
is seen of them to judge from the sheet (their figures are right: 0.8 of a length in 1.4 s, 3.5 lengths apart). Changed: they close up from 1.5 lengths, and not again for some seconds; a hanging fish
prefers the group's middle more strongly instead; picking and crossing break off a fish that merely hangs.

**Round 4** (seed 4, 90 s; the roots now finer and more of them, 64 limbs, from the shapes stage). Went 0.11, turned 0.33, did not move 0.37; discs 0.58, lines 0.10; nearest neighbour 1.28. Looked at:
the stacks and the slow turn from a disc to a line are very like the film's. Worst: (1) the group stays in one place too long (the keeper's first point); (2) a creeping fish's nose hunts up and down by
ten degrees every 1.5 to 2 s (the keeper's second point); (3) looser than the film. Why (2): `fins.py`'s reflex for the nose feels its turning 0.1 s late and the fins answer 0.05 s later, which is poorly
damped for a fish this deep and stiff. Changed: it allows for its nose's own turning and for what its two oars do to it (`nose_leads`, `nose_braces`), and rights itself more firmly (`upright`). Tried at
50 s each: the swing about its wish in 2 s, middle / one in ten / most: 9.0 / 16.3 / 30.2 degrees before, 4.4 / 7.4 / 11.7 with both. More of either is worse. No fin chatters (0.03).

**Round 5** (seed 5, 90 s). The whole group drifts across the tank together, from the roots to the open water, so the keeper's first point is met. But it is restless: turned 0.55, did not move 0.04, discs 0.42,
45 closings up in 90 s, because each wished to be within 1.2 lengths. Changed: a place is *chosen* close to another (`beside`), instead of the wish being tightened.

**Round 6** (seed 5, 90 s). Looked at, 20 stills 4 s apart: piles of two and three, a pale one alone at the right that comes back, the group going over from the left to the middle; noses level (off their wish by
2.4 degrees). Worst: (1) still too many turning (0.51) and too few discs (0.35, the film 0.60); (2) nearest neighbour 1.23; (3) too much closing up. Causes found: only 400 places were dealt over the whole
tank, about ten within reach of another fish, so there was often none beside it; and a fish that already had the open water before it was made to turn away from it. Changed: 1,600 open places instead of 400 (`keeps.open_places`); a looking fish that already has the open water before it goes on looking at it (`look.content`, `look.better`); the soft fins hold against their oars' tipping (`nose_braces` 0.08).

**Round 7** (seed 6, 90 s; `round7_left.jpg`, 20 stills 4 s apart). Looked at by the next builder (25 Dec): from 37 to 61 s four or five fish lie over one another in one pile, discs and lines together, the nearest yet to the film's 0:05-0:08. Worst: (1) the pile sits low, a hand above the bed, and hardly moves for a minute (the keeper's first point again); (2) with a look only every 14 s the test's count failed: 0.79 looks a fish a minute (it wants over 1); (3) the tetras still read as lone pale dashes. Changed, after three sets of clocks were tried on seeds 1-3 for 4 minutes each: a look every 9 s, `content` 0.9 and `better` 0 (a fish with open water before it mostly goes on looking at it), a pick every 45 s, and no new closing-up for 20 to 45 s after one.

**Round 8, the last** (seed 8, 90 s; `final_compare.jpg`, the film's twelve frames above ours; `final_left.jpg`, 20 stills). Figures: turned over 30 degrees 0.38 (0.40), went a length 0.14 (0.20), did not move 0.23 (0.20); discs 0.42 (0.60), lines 0.14 (0.20); nearest neighbour 1.25 lengths; nose within 3.2 degrees of its wish; speed median 1.7 cm/s. Looked at: the group goes from left to right and back across the 80 s; pairs overlap at 45, 57 and 81 s; noses level; nothing on or in a root. Worst, still: (1) in the whole-tank frames ours are scattered one by one, where the film's 1:12-1:17 has two piles of two or three ("one before another" is 6 % of the time); (2) in the six close frames one fish stands at the far left by the glass, large and cut by the picture's edge, for all three seconds; (3) the tetras are single pale dashes, where the film's small fish are many, low and close together (the keeper's point 3 of 22:00). The stage's rounds are used up; these go to the next stage.

## What each TV sees in an hour, before and after

Before: 24 Dec 20:26, the round 4 scene, one piece of 15 minutes (seed 1). After: the scene as it is now, four pieces of 15 minutes (seeds 1-4), 25 Dec 00:45. Made by `planted_encounters piece` and `table`.

| Left TV (discus) | before: share | before: longest without, s | after: share | after: longest without, s |
|---|---|---|---|---|
| three discus or more in the picture | 100% | 0 | 100% | 0 |
| ... hanging within a length of each other | 9% | 196 | 9% | 166 |
| a discus seen as a disc | 98% | 5 | 97% | 7 |
| a disc and a line at once | 74% | 14 | 64% | 41 |
| one that turned where it hangs (5 s) | 92% | 6 | 90% | 9 |
| one that went over a length (5 s) | 64% | 21 | 53% | 38 |
| one before another | 8% | 78 | 6% | 153 |
| ten tetras or more | 100% | 0 | 100% | 0 |
| one crossing or following | 62% | 78 | 32% | 457 |
| one picking | 2% | 152 | 3% | 160 |
| one showing itself | 2% | 366 | 4% | 550 |
| one giving way | 10% | 308 | 5% | 364 |
| one close to the glass | 97% | | 97% | |
| two together | 38% | | 36% | |
| longest with no animal, s | | 0 | | 0 |
| fish in the picture, middle and most | 41, 46 | | 41, 47 | |

The right TV (80 neons in the green tank) is the same before and after: thirty or more always in the picture, five in a hop always, 72-73 of the 80 in the picture.

| An hour of the seven discus | before | after |
|---|---|---|
| crosses | 112 | 49 |
| follows | 360 | 155 |
| joins (closing up) | 524 | 335 |
| pecks | 192 | 353 |
| shows | 8 | 16 |
| gives way | 36 | 24 |
| the group changed halves of the tank | 4 | 11 |
| time hanging / following / joining / looking / picking | 0.30 / 0.22 / 0.19 / 0.13 / 0.06 | 0.43 / 0.10 / 0.14 / 0.15 / 0.12 |
| discs / lines / nearest neighbour, lengths | 0.39 / 0.20 / 1.25 | 0.43 / 0.16 / 1.26 |
| turned over 30 degrees / went a length / did not move, in 5 s (film 0.4 / 0.2 / 0.2) | 0.42 / 0.16 / 0.23 | 0.38 / 0.12 / 0.26 |

What the numbers did: less restless (half the following and crossing, a third fewer closings-up), twice the picking at the wood and the litter, and the whole group goes over to the other half of the tank eleven times an hour instead of four (the keeper's first point). What they did not do: the piles ("one before another" 6 %, "hanging within a length" 9 %) are still rarer than in the film, and in one stretch of the hour nobody crosses or follows for 7.6 minutes.

## The tests (25 Dec, 01:48, on the scene as it is now: 16 passed in 3.5 minutes)

    aquarium/tools/builder_cpu.sh python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_planted.py

- Ten minutes of both tanks (seed 3), the worst of each: a discus's middle in the set 0 mm, over a wall 0; two discus middles never nearer than 0.42 lengths; lean at most 11 degrees; a tetra's middle in the set 1.2 mm, over a wall 5 mm (nose or tail tip); a tetra's middle never in a discus; the deepest touch: a discus 1.1 mm, a tetra on a discus 4.7, tetra on tetra 4.7, **a tetra on the set 17.8 mm** (below).
- Every event is taken up: cross in 4.3 s, pick in 51 s, show in 9 s, shadow at once.
- No reflex shakes: a discus's fins turn back on themselves in 0.037 of steps (the worst fish 0.043), a tetra's kick 0.000.
- A step of the whole cast (127 fish): middle 2.52 ms, 95 in 100 under 3.47, worst 6.6, on the busy machine; with its message 3.15 ms in the middle (test_scenes' cost).
- Dusk: every discus at rest within 16 cm of wood; the tetras 4 cm lower.

## What is still wrong

1. **A tetra in the crook of a bent root.** At 156.8 s of seed 3 a neon going 17 cm/s wedged itself under the knee between two pieces of one limb in the green tank (scene solids 279 and 280, radius 2.0 and 1.6 cm, at x 0.16, y 0.63 of that tank). Its tail went 7 then 18 mm in within 0.1 s. Why, as far as found: each of its three springs (snout, middle, tail; `planted_tetra._contact`) feels only the one nearest solid, so in a crook it is pushed out of one piece into the other while its kick drives it on. Not changed: it needs a contact that feels both pieces of a knee (or the limb's knees rounded in the file), and each try waited 40 minutes for the queue tonight. The test only measures body middles, so it passes; the next stage should make it measure the snout and the tail as well, then mend this.
2. **Fewer piles than the film.** "One before another" 6 % of the time, discs 0.43 (the film 0.60). Round 7's scene piled better but stayed in one place and looked round too seldom for the test.
3. **The close frames:** a fish can stand at the left glass, large and cut by the picture's edge, for seconds. Real, but it is the frame that is unlucky, not the fish.
4. **The tetras in grey** are pale dashes; whether they read as a shoal can only be judged with their skins (the keeper's 22:00 point 3, in `shapes.md`).
5. Long quiet stretches: in one 15-minute piece nobody crossed or followed for 7.6 minutes.

## What the next stage does first

1. The keeper's 22:00 points on the shapes (`shapes.md`, last section), the first first.
2. The tetra in the crook (above).
3. If the piles are still too rare beside the film with skins on: the `beside` choice of a place, or `berth`, before anything else; not the clocks.

## The plain film

`<workspace>/review/planted-world/world.mp4`: 20 s (27 to 47 s of the round 8 tape, seed 8, chosen by `clip` as the most eventful), both TVs side by side at 960 x 540 each, 30 a second, H.264, 2.4 MB. Made with

    $CPU aquarium.tools.planted_film tape TAPE.npz 90 --seed=8
    $CPU aquarium.tools.planted_film clip world.mp4 TAPE.npz --long=20       # 600 frames in about 4 minutes of the gate

Looked at (`<workspace>/assets/planted/world/film_every2s.jpg`, a frame every 2 s of both TVs; `film_left_tenths.jpg`, the left TV every 0.1 s from 8 s): the discus hang and turn where they are, discs closing to lines and opening again, as in the film; from frame to frame every change is small and even, and nothing slides, snaps, shivers or stalls. What a viewer would still see against the film: (1) in these 20 s the discus hardly change place (the hour's count has the group going over eleven times an hour, but not here); (2) in the green tank the neons are single dashes spread evenly through all the open water, where a real shoal bunches and thins; (3) no pile of discus one before another in the whole clip. No card: the keeper decides.
