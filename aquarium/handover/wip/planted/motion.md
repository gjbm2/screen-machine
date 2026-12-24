# Planted tank, Run 2, stage "motion": the grey clip

**The next stage reads `keeper.md` beside this file first.**

24 Dec 2026. Begun 05:20 by one builder, cut off twice; carried on from 09:38 by another, after the owner's correction (the TV is the tank's front glass, seen by
somebody standing in front of it). Nothing committed, no Unreal, no GPU.

## What exists

`aquarium/tools/planted_sketch.py`: the two grey tanks, 1.65 x 0.928 x 0.60 m, front glass = the TV's picture, one standing eye a TV (`EYE` at the top of the file: this
view's only copy of its eye numbers until `aquarium/scene/planted.json` exists). Everything else of the old, smaller tank (lamp, rim, stand, lit wall) is gone.

`aquarium/tools/planted_motion.py`, one file:
- **Discus on the shared physics** (`aquarium/service/world/swim.py`, imported, not copied). The adapter `Discus` cuts a discus into 22 pieces: a stiff plate (9 stations),
  a tail fin on a hinge, two pectoral oars (2 strips each), and the rippling rear edges of the top and bottom fins (4 strips each). `Reflex` rows the oars and runs the
  ripples to get a heading, a speed along the nose, a rate of rising, a tip of the nose and a lean. `Mind` is the urges, each on its own clock.
- **Tetras** as `swim.Spine` + `swim.Motor`: a kick of one to two and a half tail beats, then a glide. `Hops` is their urges.
- One `Pieces` and one `Swim` hold all 7 discus and 120 tetras of both tanks (1,474 pieces).
- The picture: the sketch tool's tanks, wood hiding the fish behind it, each fish drawn where the bent sight line shows it, and again in the end walls and the surface, which
  are mirrors at these angles. `Painter(part=...)` is a closer look at part of the left TV from the same eye.

## How to run it

```
C=aquarium/tools/builder_cpu.sh;  M="python -m aquarium.tools.planted_motion"
$C python -m aquarium.tools.planted_sketch --width 480 --out OUT.jpg     # the two empty tanks and their measured shares
$C $M trace                          # one discus asked for a turn, a move, a stop, a tip of the nose
$C $M tape T.npz 80 1                # both tanks for 80 s, seed 1 (add 0,0 for the discus alone: 30 s of processor)
$C $M busy T.npz                     # how busy the discus are, beside the film's counts
$C $M chatter 20 10                  # whether any reflex chatters
$C $M best A.npz B.npz ...           # which tape holds the best twenty seconds to film (a rule in clip_from; the world knows nothing of it)
SCENE_FILM_SS=1 $C $M sheet S.jpg T.npz auto      # twelve frames as the film's; then: compare OUT.jpg S.jpg
SCENE_FILM_SS=1 $C $M strip S.jpg T.npz auto      # 28 frames, five a second, across the turn
$C $M close OUT.mp4 T.npz auto auto 1280          # twenty seconds, close on the group, from the same eye
$C $M film OUT.mp4 T.npz auto auto 960            # twenty seconds, both TVs side by side
```

## Rounds of looking (pictures in `<workspace>/assets/planted/motion/`)

Rounds 1 to 5 were the first builder's, in the old, smaller tank; its lists were lost when it was cut off, so what is said of them here is read off its sheets.

| Round | Sheets | What a viewer would see wrong beside the film | What changed after it |
|---|---|---|---|
| 1 | `r1_*` | Plain grey plates with no marks: a turn was hard to see, and fish slid through one another | bars, rims and eyes on the shape; fish and tetras press on each other |
| 2 | `r2_*` | Nearly every fish edge-on to the viewer, all much alike; the group strung out | most looks round are along the tank |
| 3 | `r3_*` | Three and four fish on top of one another in one spot | the junior of two that are too close moves off |
| 4 | `r4_*` | Turns right in kind (disc to line in about 4 s, on the spot), the stack still crowded | spacing |
| 5 | `r5_*` | Everybody bolt upright and level; five of six fish still at once; the tail a separate paddle | (cut off here; then the owner's correction) |
| 6 | `r6_*` | On the new tank. Five of seven edge-on, side by side like cards; the group apart; seldom a change of place; the snout round, not beaked; the edges ragged seen end-on | each fish its own tip of the nose and lean; more turned along the tank; closer, longer moves; a beaked snout, blunt back end, dark eye, half the ripple |
| 6, after the changes | `r6b_*`, `final_*` | First too many turning at once (3.5 of 7), the nose lifting 10 degrees as a fish set off, and the oars' reflexes chattering (they reversed in 15 % of steps) | fewer and shorter turns (of a few places to go, the one it need turn least for); it eases into and out of a move; it feels its own speeds 0.1 s late (`swim.LAG`); the damping chosen by a sweep of 36 settings. Then only the drawing: the clear side fins were stiff white paddles |

All six rounds are used. The last sheet is `final_compare.jpg`.

## What it does now, beside the film (six seeds, 80 s each, after the first 20 s)

| | Ours | The film's one wide shot |
|---|---|---|
| Turned over 30 degrees in 5 s | 27 to 45 % of the fish by seed, 39 % over all | 2 of 5 |
| Turning on the spot | 60 to 75 degrees in 4 s, going a third of a length or less | 60 to 70 degrees in 4 s |
| Did not move at all in 5 s | 29 to 55 %, 36 % over all | 1 of 5 |
| Went over a body length in 5 s | **2 to 11 %** | 1 of 5 |
| Seen as a disc; as a line | 39 to 55 %; 10 to 18 % | 3 of 5; 1 of 5 |
| Nearest neighbour (median) | 0.86 to 1 body length | under one |
| Through one another | five seeds: never more than an eighth of the way to the other's middle; seed 6 once, 0.41 for 0.2 % of the time | |
| Tetras in 1.4 s | median 0.9 length, one in ten 2.5 | most under one, a few a whole length in a frame |

Chatter (share of steps in which a control's change reverses): discus oars 4.6 %, stroke tilt 6 %, ripple 3.5 %, tail 4 %, the body's own turning 13 % (its fins' beat). Tetras: controls 0 to 6 %, but the worst
single tetra 24 % in lean and arch and 34 % in its turning: a fish at rest, where `Motor` hunts about nothing. Not visible at this size.

## What is still wrong

1. **Too few change place.** One in twenty goes a body length in 5 s, against one in five in the film (one shot, five fish: a thin count). The clock is `CLOCKS["move"]`; the group also never crosses the tank together, as the film's do every few minutes.
2. **The nose still dips and lifts about 4 degrees when a fish sets off or stops** (it was 10), and it leans 4 to 6 degrees. Real ones hardly do. The oars push from under the middle; the answer comes a fifth of a second late.
3. **The upper and lower fins' ripple is a little coarse seen end-on.** In the film an edge-on discus is a smooth lens. It is the shape's rim more than the motion.
4. Tetras hop one at a time as they should, but from this film the rhythm cannot be checked (the frames are too coarse), and "draws together when a big fish comes" is still a guess.
5. Asked to tip its nose 20 degrees down it gives about 10: the ripples are too weak for more. So ours hang flatter than the film's 10 to 20 degrees (median 3.5, 5th percentile 10).
6. The rank scene (a senior broadside, a junior giving way) happens in some tapes (0 to 10 % of the time) and has never been laid beside film: none of ours shows one.

## What the next stage does first

- Animals: the discus's mesh to `_TOP`, `_BOT`, `_FTOP`, `_FBOT`, `_HALF` in `planted_motion.py` (they are the physics' outline: keep them the same), and the fins bent by the same numbers (`sweep`, `feather`, `tilt`, `rip`, `tail`).
- World: move `Discus`, `Reflex`, `Mind`, `Hops`, `Tank` into `aquarium/service/world/planted.py` with the habits' numbers in `aquarium/scene/planted.json`, the eye's too (then `EYE` in the sketch tool reads it). Run `chatter` there again.
- A discus needs of the wire: its attitude, the two oars' phase and effort, the ripple's phase, the tail's angle, and how dark its bars are: about 8 small numbers, more than the two this view's note asked for on 24 Dec, 04:30.
- 80 s of both tanks (7 discus, 120 tetras, 1/120 s steps) took 125 to 160 s in a builder's slot on a busy machine: slower than life. The world stage has to make it several times cheaper; where the time goes was not measured.

## Files of the end

- The card: `<workspace>/review/planted-2-clip/` (`clip.mp4`: 45 to 65 s of seed 4's tape, close on the group in the left TV, from the standing eye; `compare.jpg` for the keeper). At life size a discus is only a tenth of the TV's width, so the card's clip is the closer view.
- `<workspace>/assets/planted/motion/`: `final_both_tvs.mp4` (the same twenty seconds, both TVs whole, 960 x 540 each, drawn at single size to save the processor), `final_tape.npz` (its tape: `film`, `close`, `sheet` and `strip` read it), `final_compare.jpg`, `final_strip.jpg`, `final_clip_frames.jpg`.
