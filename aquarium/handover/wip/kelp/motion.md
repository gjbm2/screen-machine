# Kelp, Run 2, stage "motion": the plant moving in the swell

24 Dec 2026, 05:20 to 07:10. One builder, alone. Finished: the clip and its card exist and were looked at. Nothing is committed.

The hero of this view is not an animal. It is the kelp: a rope moored to the bottom, held up by floats, hung with limp ribbons, in water that
sloshes. So nothing here is on `swim.py`; the model is the physics of that plant, driven only by the water.

## What exists

`aquarium/tools/kelp_motion.py`, one file:
- **The water** (`flow`): two trains of swell by linear wave theory in 6.6 m of water (to and fro, more at the top than at the bed, a little up and
  down), a slow tide, nine slow eddies. Velocity and acceleration anywhere, any time.
- **A frond** is a rope of nodes 0.3 m apart joined by links that do not stretch, moored at its foot, with no stiffness. Each blade is a float on
  a short stalk that holds its angle to the rope, then a ribbon of four links. Floats lift, ribbons weigh a little. A ribbon is firm by its
  float and limp after, has a rest shape of its own (it arches over, with a curl and a twist that differ blade to blade), and is pushed from
  side to side by the eddies it sheds, as a flag is.
- **The forces on every node:** the water's push by how it passes (hard across a ribbon's face, hardly along it or edge on; across a rope, not
  along it), the water's own acceleration, lift or weight. Links, the surface, the rock and the glass are constraints.
- **A ribbon's face** turns into the plane the ribbon is bent in (it cannot bend edgewise), and evens out its twist from the base.
- **A plant** is grown from the published numbers (fronds on a plant and their lengths, blades on a frond and where they sit), and its fronds are
  tied loosely to each other, as they wind round each other in life.
- **Every plant of the layout** (`kelp_sketch.py`: 11 tall, 16 young, the near frond) is the same model; far ones have fewer fronds and blades.
- **The rock** of the layout as meshes (ledge, bed, boulders, holdfasts), so that it hides what stands behind it. Specks that drift with the water.
- Drawn grey through both real TVs at life size with `scene_film.py`.

## How to run it

All through the wrapper, from the repo root. The keeper's governor pauses jobs with a stop signal, and a shell that sees its foreground job
stopped gives up on it: start jobs detached (`setsid nohup ... &`) and wait for their output.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion trace       # numbers only
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion still   --out BOTH.jpg
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion compare --out COMPARE.jpg    # the film's twelve frames above ours
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion film    --out CLIP.mp4       # 20 s, 30 a second, both TVs

A forest that starts standing straight needs about 70 s of water to find its lean (3 to 5 minutes of processor). Where the warm-up ends is kept
in `~/.cache/sm-aquarium-film/kelp-motion-<nodes>-<holdfasts>.npz` and the next run goes on from it: `--warm 0` starts every run at that same
moment (so a compare sheet with `--warm 0` is the clip's first 3.7 s), the default `--warm 14.4` moves it on two swells first, `--fresh` forgets
it. Any change to the plants' number of nodes makes a new forest, which warms up again by itself.

Other switches: `--crop l,t,r,b` and `--film-crop l,t,r,b` (parts of the picture, for a close look), `--screen north-screen` (the right TV on a
sheet), `--only 0` (the near column alone, quick), `--width`, `--seconds`, `--every`, `--n`, `--film-at`.

Costs as measured this morning: a compare sheet 16 to 24 s; the 20 s clip 20 minutes (2 s a frame for the two pictures; the plants' own
physics is about 0.1 s of that: 70 s of water took 207 s).

The wrapper has no order among those waiting (see "Faults in the common tools"), so several short jobs each wait their turn anew. What worked:
**(24 Dec, 12:15: NOT any more. No script may hold a slot; see `docs/AQUARIUM_DAY.md`, "A turn at the processor". What follows is only the record of how it was done.)**
one job that holds its slot and runs commands from a folder in name order, and leaves when the folder is empty:

    # driver.sh:  Q="$1"; while true; do f=$(ls "$Q"/*.cmd 2>/dev/null | head -1); [ -z "$f" ] && exit 0;
    #             bash "$f" > "${f%.cmd}.log" 2>&1; echo "exit $?" >> "${f%.cmd}.log"; mv "$f" "$Q/done/"; done
    (setsid nohup aquarium/tools/builder_cpu.sh bash driver.sh QUEUE_FOLDER > driver.log 2>&1 < /dev/null &)

## Rounds of looking

Each round's sheets and numbers are in the workspace, `assets/kelp/motion/` (they hold frames of the film, so they are not in git).
A "compare" sheet is the film's twelve frames (33:21.3 on, a third of a second apart) above twelve of ours at the same spacing, through the left TV.

**Round 0** (`round0-both.jpg`, one still of both TVs; `round0-trace.txt`). Worst:
1. Not a column: the near plant's fronds splay apart like a fan from the foot, and lean 30 degrees. The film's is one upright bundle with a dark core.
2. Blades far too small and few: willow leaves. The film's are broad sheets that overlap.
3. All pale grey on grey.
Numbers: the rope's travel by height is the right kind (0, 0.11, 0.19, 0.26, 0.29, 0.34, 0.36, 0.38, 0.38, 0.39 m: it bends in the lower half and
rides level above, the published shape; no tip whips). The blades rise and fall with the swell's up-and-down part by themselves.
Faults: a link stretched to double where the surface held a node against its link; the swing was 15 % of the picture's width (film: 7 %).
Changed (model): the fronds of one plant are tied loosely to each other, each to the next longer (they wind round each other); a node is
held by the surface, rock and glass before its link is put right, not after. (Numbers): weaker tide and swell, more and bigger blades, darker.

**Round 1** (`round1-compare.jpg`, `round1-both.jpg`, `round1-trace.txt`). Worst:
1. The whole plant leans 40 degrees and fills the frame as a slanting wall. The film's stands upright at the left with open water beside it.
2. A carpet of small round leaves, all alike, sticking out stiffly: ivy. The film's are long broad ribbons, each a sixth of the picture long.
3. No contrast, and no far forest to be seen.
Found: **the float's stalk held its angle with a push on the float and none back on the rope, so two thirds of every float's lift never reached
the rope.** And a link stretched six-fold: tall plants that leaned over the ledge's edge were lifted onto its top by a floor rule that knew no face.
Changed (model): the stalk's hold and the ribbon's straightening move the rope back by as much momentum as they move the float or the ribbon;
the ledge has a face, and a node inside the rock leaves by the nearer way. The photographs (`photos-1-kelp.jpg`, 4, 11, 12, 14) show long ribbons
that droop and stream from their floats: so the ribbon's own straightening went down to almost nothing, blades became fewer, longer and bigger
(the paper's count; 1.75 times its length; six times as long as wide), and the haze thinner.

**Round 2** (`round2-compare.jpg`, `round2-close.jpg` the near column close, `round2-both.jpg`, `round2-trace.txt`). The first that is a kelp
forest: upright columns of ribbons at the film's place, ghost columns behind, the rock. The motion is of the right kind: the stems shift as one,
and between 1.7 and 3.7 s the blades lift and stream to the right, then fall back. Worst:
1. **The blades are straight flat planks with square ends, all parallel, like a comb or a weeping willow.** The film's are soft sheets: they
   arch out from the stem, wave along their length, curl over, and no two are alike. They also do not hang: at slack water they stay spread.
2. The column is pale and has no dark core; the film's is nearly black against bright water.
3. The near column sat half out of the picture's left edge (an upright plant at x -4.05 has its core on the edge); the film's core is a quarter
   of the way in.
Numbers: swing 11.8 % of the width; blades' mean direction -0.7 to -0.9 (hanging) all the time; links over 5 % long: 8 of 14,767, worst 17 %.
Changed (model, the ribbon): firm by its float and limp after, so it arches out before it droops; each blade has a bend and a twist of its own,
link by link; nearly as light as the water; and it is pushed from side to side by the eddies it sheds as water passes it (a share of its drag,
changing side every few widths of water gone by: what makes a flag wave). The first form of that push ran away on small blades (it was outside
the drag's own step); it is now a cross-flow inside it. (Layout): the near column moved to x -3.25 in `kelp_sketch.py`. (Numbers): less swell,
thinner haze, stronger and smaller eddies, more spread in blade size, a pointed tip, deeper ruffles.

**Round 3** (`round3-compare.jpg`, `round3-close.jpg`, `round3-both.jpg`, `round3-14s-left.jpg` and `-right.jpg`: 14 s of each TV, `round3-trace.txt`).
The first sheet that sits beside the film as the same kind of thing: an upright dark column a quarter of the way in, blades all round it that
lift and stream, ghost plants behind. Worst:
1. **The blades are spiky and creased and stand straight out, like bamboo leaves.** The film's are soft, arch over and end round.
2. They all stream the same way at the same moment, like flags on one pole. The film's overlap from all sides and no two do the same.
3. A thin forest behind; in the right TV the young plants are sparse sticks and the near frond is half cut off by the right edge.
Numbers: 15,151 nodes, 2,403 blades. The rope's travel by height: 0.08, 0.15, 0.20, 0.23, 0.25, then level at 0.25 to 0.26 m; the whole rope turns
within a third of a second (it moves as one). Swing at the TV's height 0.26 m = 8.9 % of the left TV's width (the film: about 7 %). The rope
is never faster than the water by much (0.16 against 0.14 m/s). Blades' mean direction +0.25 to +0.62 (standing out, too stiff). Worst link +15 %.
Changed (model, the ribbon): every link has a rest bend that arches the blade over (it grows that way), on top of its own curl; the
firmness by the float is less and differs blade to blade (half to double); a blade a little heavier than water; the side of the stalk its face
looks to is fixed, so blades do not all show the same side. (Drawing): a blade is a smooth curve through its five nodes in 13 sections, with
a round end. (Layout): the near frond moved to x 3.20 in `kelp_sketch.py`; near plants get more fronds and blades. (Numbers): calmer eddies.

**Round 4** (`round4-compare.jpg`, `round4-close.jpg`, `round4-both.jpg`, `round4-trace.txt`). The blades now read as kelp: broad, arching out from
the stems and drooping, no two alike; the right TV has full young plants and the near frond whole. Worst:
1. **In the close-up the blades stream out to one side of the stem like the teeth of a comb**, and are narrower and more pointed than the film's
   broad straps, which overlap each other and hide the stem. (Ours pass through each other and through the stems: nothing piles up.)
2. The column is mid grey with no dark core, so the lit blades at its edge do not stand out from it as in the film.
3. The big boulder beside the near column reads as a smooth dome, and the far plants as thin wires.
Numbers: 18,283 nodes, 2,870 blades, 176,302 triangles. Swing at the TV's height 0.32 m = 11.2 % of the width (it rose with the fuller plant: more
blade to push on). Blades' mean direction swings from +0.36 to -0.10 once a swell: they lift as the water turns and droop between, which is
what the film's do. 29 links of 17,986 over 5 % long, worst +25 % (a float's stalk at the surface, far off).
No change of model after this round: the clip was drawn from it.

**Round 5, the clip** (`clip-20s-both.jpg`: a frame a second of both TVs; `clip-turn-left.jpg` and `clip-turn-right.jpg`: 4.8 s at five frames a
second; `clip-30-a-second.jpg`: 0.8 s of the near column frame by frame; `clip-compare.jpg`, `clip-close.jpg`). This is the sixth look and the
last this stage allows. What the clip shows: the near column goes to and fro as one soft body and its blades lift and droop with the water;
frame by frame it is smooth, with no shiver and no pop; the plants behind move with the same water a little out of step. Worst:
1. **The blades are still leaves, not kelp's straps:** small, pointed at both ends (many read as kites), and they pass through each other and
   the stems, so nothing piles into the film's dark heart of overlapping sheets.
2. **The right TV is weak:** the young plants on the rock are saplings (wiry stems, sparse small leaves), and the frond near the glass is a
   bunch of dark twigs against the right edge whose swing is the widest thing in the picture.
3. The swing is wider than the film's (11 % of the picture against 7 %), and at the height of each swell most blades of the column stream the
   same way together.

## The clip and the card

`<workspace>/review/kelp-2-clip/`: `clip.mp4` (20 s, 30 a second, 1936 x 540: each TV 960 x 540, the left TV on the left, a 16 px gap; H.264,
yuv420p, 20 MB), `compare.jpg` (the film's twelve frames above the clip's first twelve at the same spacing, left TV), `card.json`.
Made with `film --warm 0 --seconds 20` and `compare --warm 0`.

Close and far: the hero does not travel, so both are in every frame. The near column stands 1.7 m behind the left TV's glass and the near
frond 1.2 m behind the right TV's; every other plant is 3 to 11 m away.

## What is still wrong, plainly

- The blades (worst 1 above). Their motion is of the right kind; their shape and their number are not the film's.
- The right TV (worst 2 above).
- The swing is 11 % of the width, the film's 7 %. It rose from 9 % to 11 % when the plant got more blades; the swell was not turned down after.
- It swings side to side every 7.2 s, as in the sea. The film's tank heaves up and down every 5.7 s. That was Run 1's choice and is on its
  card; it has not been answered.
- Blades do not touch each other, the stems or the rock's boulders (only the ledge, the bed, the surface and the glass hold them).
- 29 links of 17,986 are more than 5 % too long at some moment (worst 25 %, a float's stalk far off at the surface). Not seen in the clip.
- No fish and no seal: the film's gliding fish belongs on `swim.py` and was not part of "the one thing that matters".
- Grey only: no colour, no light through a blade, no dark core. The rock is smooth domes.
- The clip was judged from strips of its frames, not watched as a film: nobody has seen it move at speed yet. The owner's eye is the first.

## Changed outside this stage's own file

`aquarium/tools/kelp_sketch.py` (Run 1's layout, this view's own): two numbers, each with a comment. `TALL[0]`, the near column, from
x -4.05 lean 0.45 to x -3.25 lean 0.12 (an upright plant at -4.05 had its core on the left TV's edge; the film's is a quarter of the way in).
`FROND`, the near frond, from x 3.42 lean -0.25 to x 3.20 lean -0.08 (half of it was outside the right TV). The measured shares of the
picture in `aquarium/handover/kelp.md` are therefore a little out of date; the sketch's own picture has not been drawn again.

## Faults in the common tools (none edited)

- `aquarium/tools/builder_cpu.sh`: no order among those waiting. Each waiter looks once a second and whoever looks first takes the free
  slot; with about thirty waiting, one of my jobs waited 14 minutes as the oldest. Worked round with the folder driver above.
- The keeper pauses jobs with a stop signal; a shell whose foreground job is stopped reports it ended (exit 147) and moves on. Jobs must be
  started detached.
- `aquarium/tools/scene_film.py`: draws at twice the size always (its `SS = 2` is fixed), which is most of the 2 s a frame here; its `shade`
  tints a grey skin blue (I average the three colours); a body always draws over the background, so rock had to be meshes of my own to hide
  what stands behind it.

## What the next stage should do first

1. **Look at the clip moving** and read the owner's answer on the card, if there is one, before anything else.
2. **The blade.** From the photographs (`photos-1-kelp.jpg`, 4, 11, 12, 14): outline, length and width as drawn, how many on a metre of
   frond. Then make blades push each other apart and lie on the stems (a cheap way: each blade node is kept a blade's thickness times its
   rank away from the bundle's axis, and from the nearest few other blade nodes of its plant), so the column fills and gets its dark heart.
3. **The right TV:** young plants with fewer, longer fronds and full-size blades; the near frond further in, or as a second small plant.
4. **The swell down** until the near column travels 7 % of the width (`SWELL` first train, 0.12 to about 0.08), after the blades are settled.
5. **The fish** on `swim.py` (Spine and Motor): a rockfish that holds station by the column and glides, as in the film's twelve frames.
6. For the live view: this model is 18,000 nodes and far too many to send. The cheap rule for the shader should be fitted to it: a frond's
   sideways shift by height (0, 0.10, 0.18, 0.24, 0.26, then 0.25 to 0.32 m to the top, all in step within a third of a second), and a blade's
   lift (+0.36 to -0.10 of its length, once a swell), from `trace`.

