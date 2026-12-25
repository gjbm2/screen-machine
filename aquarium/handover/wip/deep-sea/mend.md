# Deep sea, run 5, stage "mend"

25 Dec 2026, from 06:00. One builder, offline (no Unreal, no GPU). Nothing of this stage existed before.

The keeper's list from run 4, in its order, and what was done:

| # | What a viewer would still see | Done |
|---|---|---|
| 1 | Comb jellies, small siphonophores, the rope and the lanternfish were stand-ins drawn by the film tool | Real meshes: `SM_DeepSea_Comb`, `_Nanomia`, `_Rope` (`aquarium/tools/deep_sea_meshes.py`), `_Lanternfish` (`aquarium/tools/deep_sea_lanternfish.py`, on the platform's `scene_fish`). The film tool now draws these meshes, placed by the very sums their shaders do |
| 2 | No dark knob where the rod meets the lure | `deep_sea_angler.ROD_R`: the rod swells into a dark teardrop as wide as the pearl just below it (film 0:17.2) |
| 3 | The yellow float on the right window was the most eye-catching thing after the anglerfish | Gone, as a model change, not dimmed: a low black pressure housing lies on the tray in its place, strapped down, its cable running back to the hull; the yellow T-handle of core 2 is black (`deep_sea_gear.tray`, the scene file's `set`) |
| 4 | A glow in each window's inner top corner, bluer and brighter than the film's water | The far mast lamp 19 -> 5. Measured on the water alone at 192 px (scratch `glow.py`): inner top corner (29, 48, 72) left and (24, 40, 60) right before; (21, 32, 46) and (18, 27, 39) after, against the film's (21, 30, 47); the middle (21, 27, 33) unchanged |
| 5 | The lamps never went down | `aquarium/service/world/deep_sea_lamps.py`: the scene's own light (its record's `light:`, in place of a day), a clock of the lamps on the wall's seconds: in each half hour, seven times in ten, one spell of 45 to 90 s at 4 %, 2 s down and 2 s up (`lamps_down` in the scene file). The service sends it as `mpc:DeepSea.Lamps`; the lamps' light function and every material read it. Nothing in the world is told |
| - | The anglerfish's material (emissive pearl lure, velvet skin with the skull's warm glow) | the engine stage's, as the keeper said; a plain lit first version is in `aq_deep_sea.py` (stage `together`) |

## What was built

- `aquarium/tools/deep_sea_meshes.py` (new): the comb jelly (a lobed egg, eight comb rows lying on it, the gut's pale dots) and the two siphonophores' meshes, and the one sum that places each of their points (`comb_place`, `strand_place`) from the record or the shape message: the film, the shaders and the check use it.
- `aquarium/tools/deep_sea_lanternfish.py` (new): Myctophum on `scene_fish` (outline, black back, steel flank, silver belly, rows of pale photophores, clear fins). The platform's own check: body from `swim.Spine` 0.021 mm, fins 0.001 mm, posed 0.002 mm.
- `aquarium/tools/deep_sea_angler.py`: `ROD_R`, the rod's radius along it, with the knob.
- `aquarium/tools/deep_sea_gear.py`, `aquarium/scene/deep-sea.json` (`set`, `light`, `lamps_down`, the lanternfish's side fin): the float out, the housing in; the mast lamp; the lamps' clock.
- `aquarium/service/world/deep_sea_lamps.py` (new), its test in `test_deep_sea.py`.
- `aquarium/service/world/deep_sea.py`: each string's instance `variant` is which of its kind it is, so that its shader finds its row of points.
- `aquarium/tools/deep_sea_film.py`: draws the real meshes; `DEEP_SEA_LAMPS=0.04` draws the lamps down.
- `aquarium/scene/deep-sea.json` (`light`: `absorb`, new `scatter_tint`), `aquarium/tools/deep_sea_sketch.py` (reads it), `aq_deep_sea.py` (the fog's albedo):
  the water's in-scatter is bluer than its loss (round 1).
- `aquarium/service/world/deep_sea_angler.py` (`_act`) and `aquarium/tools/deep_sea_motion.py` (`Reflex.act`): the righting comes first past a quarter turn of
  roll (round 2); `test_the_anglerfish_keep_their_backs_up`.

## How to run it

    G=aquarium/tools/builder_cpu.sh; M="python -W ignore -m aquarium.tools.deep_sea_film"
    $G env SCENE_FILM_SS=1 $M sheets 2 210 NAME              # NAME_both.jpg, NAME_beat.jpg in <workspace>/assets/deep-sea/world/
    $G env SCENE_FILM_SS=1 $M strand 2 210 NAME              # NAME_others.jpg: the comb jellies, strings and lanternfish closer
    $G env SCENE_FILM_SS=1 DEEP_SEA_LAMPS=0.04 $M clip 2 215 1 NAME 640 2      # the lamps down
    $G python -W ignore -m aquarium.tools.deep_sea_export    # every mesh and map, and the spec

## Rounds of looking

Sheets in `<workspace>/assets/deep-sea/world/` (not in the repo): `mN_both.jpg` (the film's eight moments over twelve of ours through both TVs), `mN_beat.jpg`,
`mN_others.jpg` (the comb jellies, strings and lanternfish closer), and the lamps-down clip `mNdark.mp4`. Each was looked at whole and in crops.

**Round 1** (`m1`, world 2 from 210 s, the stretch of run 4's `world.mp4`, so that r6 is the before). The real meshes are in: strings with stems, leaves and
hanging beaded threads and clear bells at the head; lanternfish small silver fish side on; comb jellies faint glass lenses with blue rows. The float is gone;
a dark housing lies on the tray, as quiet as the core bottles (crop of the right window's bottom). The corner glow is gone. The three worst differences:
1. **The water.** The film's is an even navy blue; ours is greyer and darker, with blue only far off. The corner glow had been the only blue. -> A model
   change, not a brighter number: the water scatters blue more than red (small grains), so the light it sends toward the eye is bluer even close in
   (`scatter_tint` in the scene file, `deep_sea_sketch.lamplight`).
2. **No anglerfish in this stretch.** The world chose it (nothing is staged), so the knob is judged in round 2 on a stretch where one comes near (`auto`).
3. Comb jellies close to the glass are drawn with a hard bright outline; acceptable for now, the engine draws them with its own shell light.

**Round 2** (`m2`, `sheets 1,2 auto`: world 1 from 180 s, where an anglerfish hangs 0.7 m out in the right window; with round 1's water). The water is now the
film's: the middle of a window (18, 26, 38) against the film's (18, 25, 38); the right window's inner top corner (17, 29, 47) against (22, 31, 46); the left
one's still a little bluer, (21, 34, 56), from the mast lamp between and above the windows (left as it is: it is a lamp's glow in water, and faint). The knob
reads (crop of the beat sheet at 8 times): a dark swelling under the white pearl, as at the film's 0:17.2. The three worst differences:
1. **The anglerfish hung half belly up**, its back to the lower right, so that its rod and lure trailed below and behind its jaw (angler 2 at 194 s: rolled
   131 degrees, nose 25 degrees down). Measured over 5 minutes of worlds 1 and 2: each fish is rolled past 100 degrees (and not head down) 3 to 6 % of the
   time. The cause is in the model: rowing a turn about the vertical, the side fins roll it about its own length, and the righting (at most half as strong as
   the turn, and read as the sine of the roll, so weakest when it is furthest over) could not bring it back. -> **Model change**: the righting reads the roll
   as an angle and, past a quarter turn (as much as the fish is not head down: head down a roll about its length is its way of turning), comes first, as a
   fish's own does: the side fins stop rowing the turn and push it back over with all they have (`deep_sea_angler._act`, the same in
   `deep_sea_motion.Reflex.act`). A test for it in `test_deep_sea.py` (`test_the_anglerfish_keep_their_backs_up`, under 1.5 %).
2. The comb jelly close under the left window's key lamp is drawn as a bright white lens outline, the brightest thing in that window. Near a lamp a comb jelly
   does flare (MBARI's films); the films' shell light is a stand-in, and the engine's comb material is its own (`deep_sea_comb_light.hlsl`). Left.
3. The rope (12 m) lies along the bottom of the left window as a pale beaded garland: true to Apolemia, but it is the largest thing in the view in this
   stretch. Left: the world chose it (nothing is staged).

After the change, measured the same way: belly up 0.0 % for every fish in worlds 1, 2 and 3 (5 minutes each; before 3 to 6 %), and in the test's ten
minutes. Chatter unchanged (the fins' worst 0.048, turning 0.079); cost 3.5 ms a tick in the middle (scene.ms 6.0). The anglerfish's paths changed with
it: in the test's world one now noses against the outside of the pane, 1.6 cm into its outer face (the test allows a soft body 2 cm; the picture is the
inner face, 0.1 m nearer), where before none came nearer than 0.45 m.

**Round 3** (`m3`, `sheets 1,2 auto`: world 1 from 160 s, anglerfish 2 at 0.4 m in the right window). It hangs head down with its back to the eye, the
skull's two bulges with the rod in their groove and the pearl over the brow, the rear snaking: the film's frames 4 to 7. The knob, in a crop at three
times beside the film's 0:17: a dark teardrop under the pearl in both. The three worst differences, all of the material, which is the engine stage's:
1. Our side fans read as pale grey sails on both sides (the film tool lights a fan from both sides); the film's are dark and hardly seen from the front.
2. The rod shows as a pale line down the groove; the film's groove under the pearl is dark.
3. Our pearl is a little oval and duller than the film's, which is the brightest round point in the picture (the keeper: a soft glow that falls off).
Not a model fault among them, so the rounds stop here (three of at most six).

## What is still wrong

- The anglerfish's material, as above (side fans pale, rod pale, pearl dull) and the velvet skin with the skull's warm glow: the engine stage's.
- With the lamps down nothing glows of itself: the lanternfish's photophores and the lure stay dark in the film tool. The engine's lure has a glow
  (`deep_sea_angler_skin.hlsl`); the lanternfish's photophores are a material job.
- The comb jelly close under a key lamp is a hard white outline, the brightest thing in the left window (the films' shell light; the engine's is its own).
- The left window's inner top corner is still a little bluer than the film's water (21, 34, 56 against 22, 31, 46): the mast lamp's glow.
- The rope, 12 m, can lie along the bottom of the left window as the largest thing in view: true to the animal, chosen by the world.

## Next

The engine (`together.md`, and "Next: in the engine" in the view's note). The first still should be judged for the water and the corner glow before
anything else.
