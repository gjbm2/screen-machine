# Planted tank, Run 2, stage "world" (24 Dec, begun 15:05)

In work. One builder; nothing committed, no Unreal, no GPU.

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
