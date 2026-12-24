# Planted tank, Run 2, stage "motion": the grey clip

24 Dec 2026, from 05:20. One builder. Nothing committed, no Unreal, no GPU. IN WORK: this note is rewritten at the end of the stage.

## What exists

`aquarium/tools/planted_motion.py`, one file:
- **Discus on the shared physics** (`aquarium/service/world/swim.py`, imported, not copied). My adapter `Discus` cuts a discus into 22 pieces: a stiff plate (9 stations), a tail fin on a hinge, two pectoral oars (2 strips each), and the rippling rear edges of the top and bottom fins (4 strips each). `Reflex` rows the oars and runs the ripples to get a heading, a speed along the nose, a rate of rising and a tip of the nose. `Mind` is the urges, each on its own clock.
- **Tetras** as `swim.Spine` + `swim.Motor`: a kick of one to two and a half tail beats, then a glide. `Hops` is their urges.
- One `Pieces` and one `Swim` hold all 7 discus and 120 tetras of both tanks (1,474 pieces).
- The picture: the sketch tool's grey tanks, with wood hiding the fish behind it, and each fish drawn where the bent sight line shows it.

## Rounds of looking (pictures in `<workspace>/assets/planted/motion/`)

See the end of the stage.
