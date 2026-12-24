# Penguins, Run 2, stage "shapes": the bird and its window as shapes and skins

24 Dec 2026, begun 15:15 by one builder. **In work: the rounds below are done as far as they are written down; the rest is not finished until it says so.**

## What there is
- `aquarium/tools/penguins_bird.py`: the Humboldt penguin as a mesh in three levels, in the parts the motion model hinges. `Bird.posed()` is the reference for the shader.
- `aquarium/tools/penguins_bird_skin.py`: its maps: three grown birds (a, b, c: band, spots and brown differ) and one of the first year; the wings, feet, tail and eyes on one atlas.
- `aquarium/tools/penguins_window.py`: the wall for each TV, the worn rim, the pool's floor, six rocks, the drain, the inlet, the leaf, and their maps. Every place and size comes from
  `aquarium/scene/penguins.json` nothing is repeated in it.
- `aquarium/tools/penguins_look.py`: pictures of all of it on the processor: each photograph with ours under it, and each TV's window at life size through the real pane.

## Commands (from the repo root; SCENE_FILM_SS=1 for a quick look, without it for a picture to keep)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look study OUT.jpg --only side,roll,head,dry      # also front, belly, back, hull, top, dive
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look grey OUT.jpg --only side                      # the shape alone
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look window OUT.jpg --width 960 --birds few|far|none
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_look contact OUT.jpg                               # the keeper's sheet
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_bird export
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_window export
The maps are kept in ~/.cache until their tool changes (two to three minutes each to draw).

## For the shader: how the bird is moved
Its axes are swim.py's: x right, y up, z to the tail, metres, origin the motion model's pivot. Mesh channels: uv0 the map; uv1, uv2 the point's place on its part; the colour: red the part
(0 body, .25 left wing, .5 right wing, .75 left foot, 1 right foot), green `hold`, blue the map (0 body, .5 limbs, 1 the flipper band: limbs' map times the bird's tint), alpha a soft shade where a limb joins.
The numbers sent are penguins_body.to_record's.
- **Body**: uv1 = (s, x), uv2 = (y, 0). The point is P(s) + N(s) x + B(s) y on penguins_body.middle's line; past either end (s < 0, s > 1) the line goes straight on.
- **Wing**: uv1 = (e, c), uv2 = (h, hold). e runs 0 to 1 along the span. With f(e) = f0 + (f1 - f0) e the flap, S the sweep, sign -1 left and 1 right, REACH = 0.262 m:
  m = (f0 + f(e)) / 2, d = (f(e) - f0) / 2, k = e sin(d) / d (e where d is nearly 0);
  line = HINGE + REACH (sign cos S cos m k, cos S sin m k, sin S e); twist t(e) = t0 + (t7 - t0) min(e / .7, 1.15);
  point = line + chord(f, S, t) c + face(f, S, t) h, the axes being penguins_body.blade's. HINGE = (sign .068, .010, -.0975).
  Checked against `Bird.posed` with 20 random records: at most 0.7 mm apart. Then the point is mixed with the place the resting body gives it, by `hold`.
- **Foot**: uv1 = (l, a), uv2 = (h, a folded). HIP = (sign .030, -.038, .237). Beyond l = .026 m the point across is a web + folded (1 - web). point = HIP + l d + h u + across x, with d = (0, -sin t, cos t),
  u = (0, cos t, sin t), t the leg's swing. Mixed with the body by `hold`: no gap where the leg leaves the thigh.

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
