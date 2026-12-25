# Penguins, Run 2, stage "shapes": the bird and its window as shapes and skins

24 Dec 2026, begun 15:15, finished about 21:20 by a second builder. **Done.** What a viewer could still see wrong is at the end.

## What there is
- `aquarium/tools/penguins_bird.py`: the Humboldt penguin as a mesh in three levels, in the parts the motion model hinges. `Bird.posed()` is the reference for the shader.
- `aquarium/tools/penguins_bird_skin.py`: its maps: three grown birds (a, b, c: band, spots and brown differ) and one of the first year; the wings, feet, tail and eyes on one atlas.
- `aquarium/tools/penguins_window.py`: the wall for each TV, the worn rim, the pool's floor, six rocks, the drain, the inlet, the leaf, and their maps. Every place and size comes from
  `aquarium/scene/penguins.json` nothing is repeated in it.
- `aquarium/tools/penguins_joints.py`: how the wings and legs grow out of the body as one skin.
- `aquarium/tools/penguins_spec.py`: checks every file and writes `<workspace>/assets/penguins/penguins.json` for Unreal's import.
- `aquarium/tools/penguins_look.py`: pictures of all of it on the processor: each photograph with ours under it, and each TV's window at life size through the real pane.

## Commands (from the repo root; SCENE_FILM_SS=1 for a quick look, without it for a picture to keep)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look study OUT.jpg --only side,roll,head,dry      # also front, belly, back, hull, top, dive
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look grey OUT.jpg --only side                      # the shape alone
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look window OUT.jpg --width 960 --birds few|far|none
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look joints OUT.jpg                                # the skin where it bends the most
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look contact OUT.jpg                               # the keeper's sheet
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_bird export
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_window export
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_spec                                               # after either export
The maps are kept in ~/.cache until their tool changes (two to three minutes each to draw).

## For the shader: how the bird is moved
**One soft skin** (the owner's condition, 24 Dec, 17:42). `aquarium/tools/penguins_joints.py` opens the body's mesh round each shoulder and hip, sews the hole's edge to the
rest, and leads the skin on over a shoulder or a thigh into the limb's own rings: the same points, no seam. How far a point goes with the limb rises smoothly from the
flank to a quarter of the way out along the wing (for the leg: from 3 cm before the hip to 2.6 cm past it), and the flesh round the joint goes a little way with it too.

Its axes are swim.py's: x right, y up, z to the tail, metres, origin the motion model's pivot. **Every point's place on the body is its own position in the mesh**, and a point with a limb's part has its
place on that limb in uv1 and uv2 as well. Mesh channels: uv0 the map; uv1, uv2 the place; the colour: red the part (0 body, .25 left wing, .5 right wing, .75 left foot, 1 right foot),
green `hold` (1 all body, 0 all limb), blue the map (0 the body's, .5 the limbs', 1 the flipper band: limbs' map times the bird's tint), alpha a soft shade in the fold of a joint.
A wing's or foot's part with blue 0 is the shoulder, the thigh or the flesh near by: it is coloured from the body's map. The numbers sent are penguins_body.to_record's.
1. **On the body**, every point: s = z / 0.65 + PIVOT; the point is P(s) + N(s) x + B(s) y on penguins_body.middle's line; past either end (s < 0, s > 1) the line goes straight on.
2. **On a wing**: uv1 = (e, c), uv2 = (h, hold): `penguins_bird.on_wing` is the reference, closed form. e runs 0 to 1 along the span and below 0 inside the shoulder. With u = clamp(e, 0, 1),
   f = f0 + (f1 - f0) u the flap, S the sweep, sign -1 left and 1 right, REACH = 0.262 m: m = (f0 + f) / 2, d = (f - f0) / 2, k = e sin(d) / d (e where d is nearly 0);
   line = HINGE + REACH (sign cos S cos m k, cos S sin m k, sin S e); twist t = t0 + (t7 - t0) min(u / .7, 1.15); point = line + chord(f, S, t) c + face(f, S, t) h,
   the axes being penguins_body.blade's. HINGE = (sign .068, .010, -.0975).
3. **On a foot**: uv1 = (l, a), uv2 = (h, a folded). HIP = (sign .030, -.038, .237). Beyond l = .026 m the point across is a web + folded (1 - web). point = HIP + l d + h u + across x, with
   d = (0, -sin t, cos t), u = (0, cos t, sin t), t the leg's swing.
4. The point is (2 or 3) (1 - hold) + (1) hold. `Bird.posed` does all of it and is the reference; at the pose of the file it gives the mesh back exactly.
The normal: bend the point and two neighbours a millimetre along its tangents, or the light shows the resting bird's shoulder.

## The rounds
Sheets are in `<workspace>/assets/penguins/shapes/` (roundN-*.jpg).

**Round 1 (bird).** Worst: (1) the bare skin covered the whole cheek, freckled like a rash, and the black of the face stopped short of the eye; (2) the breast showed fish scales and its spots were torn blots;
(3) neck too thin, wing a plain oar, feet like claws; and every black washed out. Changed: the face traced again from the close-up; feathers on the white laid tight and even; spots round; neck fuller; the outline smoothed
(a curve through measured points left creases that shone); the wing sabre shaped and wider; webs out to the claws' roots; the study's water clear, as the photographs' was.

**Round 1 (window).** Worst: (1) the wall black where London's is dark red rock that the room lights; (2) the rim too dark, its ochre arc lost; (3) the rocks smooth grey slabs. Also a wedge missing in the wall (my
division by nothing). Changed: colours measured on the owner's picture (wall .03 .010 .007 linear, arc .17 .05 .007, rim .17 to .41 red with .36 to .70 green): the rim takes twice the light of the glass seen straight on, the
room lights the wall; the rocks made anew as leaning masses broken in blocks along joints, and paler.

**Round 2 (bird).** Worst: (1) the bare skin a clean pale mask with a white line round it, where the photograph has a black lore and a crooked pink strip between bill and eye; (2) the eye a pale target; (3) the back without a
feather's stroke, the tail a comb one could see through. Also the flank's grey hems too loud, legs white where they are black, the wing's root a stump. Changed: all of these in the maps and the wing's first tenth.

**Round 2 (window).** With the colours measured, it reads as London's window: rust arc, pale worn rim, dark red wall, the birds' doubles above. Worst: (1) the rim evenly bright and speckled all over like terrazzo;
(2) the wall's relief flat, with chalky runs down it; (3) below the arc the ring's outer edge pinkish and clean, where London's is lost in the rock. Changed: half the light, more of it on the lower rim; pits in patches;
the wall raked by a ceiling lamp and its slabs set deeper; the outer edge grimed. The rocks, seen alone in grey, were first pagodas and buns: made again as several broken blocks grown into one another, cut by flat faces
on a tilted bedding, which reads as rock.

**Round 3 (bird).** Beside the photographs it is plainly a Humboldt: face, collar, band, flank stripe, spots, flipper band. Worst: (1) its blacks were dark grey (the wet film and the sky's light lift them: the paint itself must be
.012, not .022); (2) the bill's pale saddle a blur; (3) spots still torn at their edges. Changed: all three, and the pale line on the back's feathers made to stand out against the darker coat.

**Round 4 (bird; the second builder, evening): the joints.** Looked at in the sharpest turn, both ends of the stroke, the kick and the wings laid back (round4-joints-before.jpg). Worst: (1) the wing was a blade stuck on by a
narrow stump, its root a hard corner; (2) the leg a tube coming out of the belly, with an open cuff at the ankle that the toes stood in; (3) the tail's fan hung loose under the rump with a gap above it. Changed: the model, not its
numbers: one skin (above), an instep that spreads from the shin into the toes, the rump's end raised so that the tail goes on in the back's line, the crown rounder and the nape lower (round4-joints-after.jpg).

**Round 5 (bird).** Beside the photographs: (1) the head a tenth too small for the body; (2) black between the eye and the bare skin, where the skin touches the eye's ring; (3) spots still torn blots where the film's are round dots.
Changed: all three (round5-bird.jpg).

**Round 3 (window).** Beside the owner's picture, the same rust arc, worn pale rim and dark red rock (round3-window.jpg). Worst: (1) water showed in slivers at the wall's outer edges (the wall lies up to 7 cm behind the TV's face, so
the eye sees past its end); (2) the wall's cracks read as drawn lines; (3) the wall smoother and browner than London's. Changed: the wall 9 cm wider all round, half the cracks, more grain, redder.

**Round 4 (window).** The slivers are gone, both windows whole at the edges; the near bird's far wing shows under its belly as in the film's 0:56.9 (round4-window.jpg). Nothing more changed. The keeper's sheet: `<workspace>/review/penguins-shapes/shapes.jpg` (2540 x 3094).

## The files (`<workspace>/assets/penguins/`; metres, x by y by z)
| Mesh | Size | Triangles (level 0, 1, 2) |
|---|---|---|
| `SM_Penguins_Humboldt` (`_L1`, `_L2`) | 0.458 x 0.177 x 0.697, wings half out, feet back | 28,944, 7,224, 2,206 |
| `SM_Penguins_Wall_Left`, `_Wall_Right` | 1.84 x 1.24 x 0.06 | 42,480 each |
| `SM_Penguins_Rim` | 1.17 x 1.17 x 0.22 | 25,600 |
| `SM_Penguins_Floor` | 22.4 x 2.54 x 14.3 | 29,960 |
| `SM_Penguins_Rock_StackA` (`_L1`) | 1.41 x 3.17 x 1.38 | 20,473, 3,211 |
| `SM_Penguins_Rock_StackB` (`_L1`) | 2.43 x 3.74 x 1.77 | 19,941, 3,151 |
| `SM_Penguins_Rock_BoulderA` (`_L1`) | 1.18 x 0.47 x 1.02 | 18,279, 2,904 |
| `SM_Penguins_Rock_BoulderB` (`_L1`) | 0.79 x 0.36 x 0.61 | 20,560, 3,246 |
| `SM_Penguins_Rock_HumpA` (`_L1`) | 2.30 x 1.30 x 2.39 | 16,839, 2,672 |
| `SM_Penguins_Rock_HumpB` (`_L1`) | 2.23 x 0.83 x 1.83 | 17,120, 2,723 |
| `SM_Penguins_Grille`, `_Inlet`, `_Leaf` | 1.20 x 0.04 x 1.00; 0.22 x 0.40 x 0.22; 0.085 x 0.012 x 0.123 | 396; 480; 562 |

Maps, each `_C` colour, `_N` relief, `_M` red the roughness, green the relief as height over 2 mm (the bird; a constant for the set), blue where the coat of air sits (bird) or the glass's edge (wall): `T_Penguins_Body_{A,B,C,Young}_C` with one `_N` and `_M` (4096 x 2048), `T_Penguins_Limbs` (2048 square), `T_Penguins_WallLeft`, `WallRight`, `Rim`, `Stone`, `Floor`.
`penguins.json` beside them names all 25 meshes and 24 maps with the four looks of the bird, its levels and its two poses; `penguins_spec.py` found no fault (it notes 26 empty faces in the leaf: harmless).

## Still wrong, plainly
1. The bird is judged under the study's own light on the processor; its wet sheen and the film of air on its back (the film's silver, 0:44.2) are the engine's material's to show: the maps only say where.
2. The head is a little long and flat in the crown beside the photographs (a steeper forehead, a deeper notch under the chin); the bill's pale saddle is softer than the photographs', and the wing's outline a little too even an oar.
3. The feathers are relief and paint: at under 40 cm from the glass one sees no single feather's edge at the outline of the neck and rump.
4. The rocks read as stone but are plainer than the wall and the rim.

## First for the next stage that draws them
Import with `penguins.json`; write the bend of "For the shader" (check it on the file's own pose first: it must give the mesh back); the normal by two bent neighbours, never the resting one.
