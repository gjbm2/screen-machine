# Terrarium, stage "motion" (Run 2, 24 Dec 2026)

The one thing that matters here: a heavy river turtle climbs out of the water onto a log. It noses up, hooks its front claws over the lip, hangs, heaves,
rests, heaves, tips over the edge as one stiff piece, and lies still with its hind legs trailing.

## What was built

- `aquarium/tools/terrarium_motion.py`: the turtles, on `aquarium/service/world/swim.py`. Nothing in it sets a position or a speed.
  - One stiff shell in all six freedoms; a neck and head; four legs. Each leg rows, reaches or holds.
  - In water a spread foot drags on the water. On wood or sand a foot takes a hold and the leg is a spring from that hold, limited in strength, slower under load
    (Hill's curve), and a hold bears only what claws and friction bear.
  - Whatever is out of the water has its full weight. The shell's underside rests, scrapes and tips on what it meets. Turtles push on each other the same way.
  - Pulling runs up a debt; at its limit the turtle holds still and gets its breath back. The heaves and rests come out of that. No timetable.
  - Urges choose among the reflexes: bask, roam, breathe, lie. A basker first swims to the open water off the log's end, then goes for the warm place.
- `aquarium/tools/terrarium_motion_film.py`: draws a run into the grey layout through both TVs: water bent at the glass, mirror, ripples and rings.
- `aquarium/tools/terrarium_sketch.py`: redone for the owner's correction. The glass is the whole picture; the eye is 1.5 m in front of each TV. The eye's numbers are at its top.

## How to run it

From the repo root. `P="env PYTHONPATH=. $HOME/.venvs/sm-aquarium/bin/python"`, `G=aquarium/tools/builder_cpu.sh`.

    $G $P -m aquarium.tools.terrarium_motion trace RUN.npz 60 clip 12          # the clip's run: cast "clip", seed 12. Casts: climb, beach, clip
    $G $P -m aquarium.tools.terrarium_motion tell RUN.npz 30                   # in words
    $G $P -m aquarium.tools.terrarium_motion chatter RUN.npz                   # do the reflexes chatter
    SCENE_FILM_SS=1 $G $P -m aquarium.tools.terrarium_motion_film clip RUN.npz OUT.mp4 5 20 1280 2 0 .18,.28,.66,.76     # cheap, close on the climb
    SCENE_FILM_SS=1 $G $P -m aquarium.tools.terrarium_motion_film clip RUN.npz OUT.mp4 5 20 640 2 both                   # cheap, both TVs
    $G $P -m aquarium.tools.terrarium_motion_film sheet RUN.npz OUT.jpg t1,..,t12 0 .18,.28,.66,.76                      # under the film's twelve frames

After an edit of `terrarium_motion.py` the first run compiles for about 50 s; then a minute of four turtles takes a few seconds. An edit of
`terrarium_sketch.py` redraws the still layout (about half a minute at 640). A crop draws only the crop.

## The rounds (six, the most allowed)

Sheets: `<workspace>/assets/terrarium/motion/r1.jpg` to `r6.jpg` (the film above, ours below) and `r2-strip.jpg` to `r6-strip.jpg` (ours, 0.75 s apart).

| Round | The worst differences from the film | What was changed |
|---|---|---|
| 1 | A goose's tube of a neck. The steep log hides belly and near legs, and has no level top to tip onto. A blank shell on stick legs | Log laid nearly level. A new shape: domed shell with seams and rim, plastron, thick bent neck, level head, clawed feet |
| 2 | Neck too long and pointing at the ceiling while it hangs. Upper legs bulge through the shell. It goes round the log's far side | Neck shorter, head levelled by the world, hips inside the shell |
| 3 | Still behind the log. After a fall it noses along the log's side. The beach turtle props on a rock | A place to line up off the log's end; the crosswise butt; it rears when its nose is stopped |
| 4 | Neck a little long. Some runs drift to the near side. Many climbs end in a fall | Steers by how far to its side the warm place lies. A leg feels its claws nearing their limit and eases before they tear. Root prongs for the hind feet. The front claws keep holding down once most of it is out. Climbs that succeed went from 1 in 10 to 12 in 13 in that set of runs |
| 5 | The tip takes 1.2 s; the film's takes about 4 s. Jagged seams. A plant hides the basking turtle | Legs lower the body more slowly than they raise it; finer shell; plant moved |
| 6 | The tip is still quick in many runs (0.7 to 2.6 s). It stands rather high just after tipping | None: the last round |

After the rounds, two faults on the right TV were put right (no change to the climb):
- The swimmer went to sleep on the floor for good: its rest and its choice of a new goal shared one timer.
- The beach turtle ended reared up at 45 to 60 degrees against rock. The beach had a cut bank and too little flat sand, and nothing but the exact spot satisfied the turtle.
  The beach is now a plain slope with clear sand, the turtle there is 32 cm, and any dry level sand in the warmth will do. In ten runs of ten it walked out and lay down.

## Measured

- Climbs, cast "clip", seeds 5 to 20, one minute each: eleven of sixteen get up and stay (after 14 to 48 s). Seeds 6, 7, 8, 15 and 20 do not; they drop back and
  try again. In round 5, on the cast "climb", it was 12 of 13.
- (This and the next, from rounds 5 and 6; not measured again after the two repairs on the right TV.) Held feet move 1 mm a frame at most. Speeds are under 0.15 m/s for 99 % of the time.
- Chatter: the neck and the asked-for turn change direction in under 10 % of steps; the body's turning in 10 to 30 %, more only when it is all but still.

## The card, and what is still wrong

Card: `<workspace>/review/terrarium-2-clip/`. `clip.mp4` is the climb, close (the part .18,.28 to .66,.76 of the left TV, 960 x 540). `both.mp4` is both TVs side by side, the
same 20 seconds. Both are cast "clip", seed 12, from 4 s, drawn at single size (double size was 1.1 to 1.4 s a frame). The runs of `compare.jpg` are seeds 12 (its first seven frames,
2 s apart as in the film) and 16 (its last five, the same moments of the climb but closer in time than the film's), kept beside the rounds' sheets.

Looked at: the same run at 2 frames a second (a cheap film, up to the tip), and `clip.mp4` itself at 8 a second through the last heave, the tip and the lying still; `both.mp4` at one frame in
2 s, and its right TV at 6 a second for 4 s. Nobody has watched either at full speed. The order and the postures are the film's: it hangs on its front claws, brings an arm over,
heaves, stops, tips as one piece, trails its hind legs, lies still. Nothing jumps.

What a viewer would still see:
1. The tip over the edge takes about 1.5 s. The film's big turtle takes about 4 s, with its shell held on the edge.
2. Just after tipping it stands on its legs, a thumb or two clear of the log, before it settles. The film's turtles stay lower.
3. The neck is still a little long and smooth, and the head stays level like a gimbal. The film's heads bob and turn.
4. On the right TV the swimmer runs aground on the sand after about 8 s and rests there, half out, for the rest of the clip. It does go on later, and in other runs it keeps
   swimming, but a real one would turn away in the shallows. The beach walker crawls low and slowly and then lies still. Its walk has not been set beside film.
5. Only the climb has been judged against film. The rowing swim looks right (alternate limbs, feet spread on the pull) but was compared with nothing.

## Notes for whoever takes this into Unreal

- The log's butt and two prongs are part of the motion, not decoration. Change their shape and count the climbs again.
- `swim.py` takes a body as weightless in water. This file adds, through `push` and by rewriting each piece's water numbers: weight out of the water, contact with solids,
  legs that hold. Nothing was changed in or copied from `swim.py`.

## First things for the next stage

1. The swimmer: feel the floor coming up and turn back to deep water (`Mind.somewhere` picks a good place, but the straight way to it crosses the shallows).
2. Going back in: a slide off the log in under a second, with rings. A turtle that lies down here never gets up again; it needs an urge that wears off (warm enough).
3. A climber that has failed goes straight back and tries again. Let it tire, swim off and come back later.
4. The world module and `aquarium/scene/terrarium.json`, taking the eye's numbers from the sketch tool. Then the shape and skin.
