# Planted tank, Run 5, stage "together" (25 Dec)

**State, 25 Dec 10:30: finished, with what is still wrong said below.** The view made ready for Unreal, offline, without Unreal. Work folder: `/tmp/claude-1000/s/881950641706/scratchpad/planted-5/`.

## What is built

| file | what |
|---|---|
| `aquarium/unreal/Python/aq_planted.py` | the engine script on `aq_scene.Scene("Planted", tank=True)`: bring, materials, level, still, live, leave. The set: one graph (`planted_set.hlsl`) with the kind as a number, two parents (solid: wood, sand, stone; thin, two sided, light through: leaves, plants) and five instances; each set mesh one instance squashed 1 / K deep about its tank's glass (the cichlid's way: no vertex movement for a static Nanite set). The falling leaf: its own material, the tank's squash only (`g.moved(None, 0)`). The fish: `aq_scene_fish.fish` twice, `DiscusFish` (clear fins; own move `planted_discus_move.hlsl`: the long fins laid back or raised and pressed, x[3], x[4]; own skin `planted_discus_skin.hlsl`: the bars, x[2]) and `TetraFish` (own skin `planted_tetra_skin.hlsl`). Light and tone: the shell's lamps and fill and the shared post through `aq_scene`'s level (`aq_level.post`); no Film* value, no grade of its own |
| `aquarium/tools/planted_engine.py` | `record`: `tank_shell.json` from the scene file's own shells (one enclosure for each TV, made to its pane, by `tank_shell_export.write("planted", "Planted", ...)`) and `planted.json` (the import rows, `scene_glb.write_spec`); `moments`: the world's animals at given seconds, as poses a, b; the poses `hand`: the shapes stage's seven discus |
| `aquarium/tools/planted_export.py` | the meshes and maps into `<workspace>/assets/planted/`: now also the green tank's eight set meshes, the left tank's Anubias and `SM_Planted_FallingLeaf`, and each fish kind's `Room` (what its silver mirrors: its own tank's) |
| `aquarium/tools/planted_move_check.py` | the shaders' movement beside the Python's, vertex by vertex (below) |
| `aquarium/tools/planted_together.py` | the world filmed with its real shapes and skins on the processor: a tape of the world's own bodies and record numbers, then films or strips of stills, the set drawn once and the animals each frame through the real shaders |
| `aquarium/handover/wip/planted/planted.yaml` | the first-version record for the scene switch, with the exact list of what publishing needs |

## How to run it

```bash
cd /home/gjbm2/dev/screen-machine; export PYTHONPATH=.
J=aquarium/tools/builder_cpu.sh
$J python -m aquarium.tools.planted_export                                   # meshes, maps, shapes.json
$J python -m aquarium.tools.planted_engine record                            # tank_shell.json, planted.json
$J python -m aquarium.tools.planted_engine moments --at 40,55 --seed 5       # the poses a, b
$J python -m aquarium.tools.planted_move_check                               # body, own, leaf
$J python -m aquarium.tools.unreal_dry aq_planted "bring()" "aq_tank_shell.collection()" "materials()" "level('south-screen','hand')" --compile
$J python -m aquarium.tools.unreal_dry aq_planted "aq_tank_shell.collection()" "materials()" "level('north-screen','a')" "still(TMP)" "live()" "leave()"
$J python -m aquarium.tools.planted_together tape TAPE.npz 10 --seed=5 --after=40
SCENE_FILM_SS=1 $J python -m aquarium.tools.planted_together film OUT.mp4 TAPE.npz --tv=left --px=640 --from=0 --to=4 [--window=-0.45,0.45,0.2,0.70625]
$J python -m aquarium.tools.planted_together stills OUT.jpg TAPE.npz 0,2.5,5,7.5 --tv=right --px=640
```

## Results

**The movement, shader beside Python** (`planted_move_check`, 09:28; every vertex of every look over 72 poses of a stroke):
| what | worst |
|---|---|
| each discus look (green, brown, blue, barred) and each tetra (cardinal, neon): the body from swim.Spine | 0.020 mm (discus), 0.008 mm (tetras) |
| their rowing fins' plates from fins.py | 0.003 mm, 0.001 mm |
| from scene_fish.posed() | 0.001 mm |
| the discus' own piece (`planted_discus_move.hlsl`: the long fins laid back or raised, pressed both ways; moves them up to 14.7 mm) beside its numpy twin | 0.0000 mm; every other point unmoved |
| the falling leaf: where the record puts each point beside where the world has it (64 turns) | 0.008 mm |
| the tetras' drawn stroke and body beside the numbers their world body swims by | the same |
Everything that moves in a vertex shader reports its previous position through `aq_scene`'s graph (`g.moved`: the fins' own movement and the tank's squash;
the falling leaf the squash). One fault the check reports and I left: the discus' side fin as drawn is at 0.27 of its length, 0.195 long, area 0.0229; the scene's row
says 0.30, 0.24, 0.0275. The one that pushes is fins.py's, hung 2.3 mm further out; the row decides the physics, the drawing what is seen.

**Through dxc and the dry run** (`unreal_dry`, 09:31 and 09:41): south, `bring()`, `aq_tank_shell.collection()`, `materials()`, `level('south-screen','hand')` with
`--compile`: clean, 23 Custom nodes, 13 different, all compile (the set's pixel piece, the falling leaf's squash, the discus' fins move and skin with their own
pieces, the tetras' with theirs). North, `level('north-screen','a')`, `still`, `live`, `leave`: clean but for 23 rows about variant meshes that do not exist
(the tetras' _v2 to _v7, the leaf's _v1 to _v7, the discus' _v4 to _v7): the dry run's stand-in says every asset exists, so `live()` checks them; in the engine
only real ones are asked. Fixed on the way: the fish materials' reach now comes from each kind's `wpo_cm` in the scene file (the tetras' was 1 cm short of the
17.9 cm their own movement and the tank's squash need, the discus' 0.9).

**Round 1, the real shapes and skins through both TVs** (`t1-left.jpg`, `t1-left-close.jpg`, `t1-right.jpg` in `<workspace>/assets/planted/together/`; ten seconds from 40 s of seed 5,
a frame every 2.5 s, and close every 0.4 s; 640 px, single size). The discus hang among the roots at the film's sizes, one in a pile behind another at the bottom
left, the cardinals a loose shoal low on the right; the green tank's neons a cloud by the right stems; nothing stands in the wood or the stones; the fins sit
where the shape is cut and nothing is stretched. Worst: (1) the discus' clear fin edges fray to dots at single size (the processor's sampling of the clear map;
the engine's own question); (2) in the green tank the tall stems that lie along the surface show with their image in it, a green cross top right; (3) the
green tank's set is still sparser and more regular than the film's (mend.md). Nothing to change in the motion.

**Round 2, moving** (`t2-left.mp4`, `t2-left-close.mp4`, `t2-right.mp4`, four seconds each, 15 frames a second, 2.0 to 3.3 s of processor a frame; looked at as frames every
0.13 s). Every change from frame to frame is small and even: discus turn where they hang, discs close to lines; the neon cloud drifts and changes shape round
the fern. No fin hinges away from its body, nothing tears, nothing jumps. A cardinal lies against a root for the four seconds (a tetra resting on the wood).
Worst: the same three as round 1; nothing in the movement.

**Tests** (10:15): test_scenes for planted 8 passed, cost included (a tick of 130 animals with its message 3.61 ms middle, 4.91 at 95 in 100; scene.ms 6.0
untouched). Then, from 11:15, with the machine's load at 11 to 12, both cost tests fail at 13 to 14.5 ms, and so does an unchanged scene beside it (mend.md,
"After the rounds"): to be run again. test_planted: 14 of 16 (the two cost tests), everything else passes, nothing goes through anything.
The films and stills here are of the world before the last two changes (run 4's berth back, every station of a tetra feeling the set); neither changes a shape.

