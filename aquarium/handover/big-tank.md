# The big tank: the job's note

Owner, 23 Dec 2026: "an ocean tank in a large aquarium which has manta rays, sharks, turtles etc. large charismatic megafauna, in a maintained tank in a zoo/aquarium".
Session: "AQUARIUM_NEW_SCENE ocean megafauna tank". Research: `research_notes/Aquarium views/` (`open-water.md`, `kelp-and-school.md` part 2, `hall-tunnel-and-bait-ball.md`).

## The picture (owner, 23 Dec, evening)

"we have a (fake) glass window into a large tank -- as if there were a room full of water immediately behind the wall, so the sharks or mantas or whatver should be 1:1 sized when they're
close to the 'screen'." And of mantas: "they sometimes sweep quite close to vertical glass (and these ones should)"; "your manta model will need to have the underside of the animal rendered
properly. it's a weird creature close up -- you'll need to research referecne images."

- **The TV is the glass.** Life size, no hall, no frame. The tank's floor is the room's floor, 1.2 m below the picture. The eye is the room's own point, Room centre, 2.5 m back.
- The windows come from the room geometry, which was wrong and is now right: 1.65 x 0.93 m (both TVs are QE75LS03FW), bottom edge at 1.2 m.
- The owner's photo of a hall (`<workspace>/assets/big-tank/references/owner-hall-window.png`, not in git) is for mood only: "don't lean too literally" on it.
- Close passes are the point, so skin must hold at about 2,300 pixels a metre (3840 across the TV).

## Decided

- Scale 1.0, `eye_back` and `eye_drop` in the scene's own record; the jellyfish session builds the switch (`docs/AQUARIUM_NEW_SCENE.md`, section 3).
- One tank behind both TVs.
- Our own water in our own materials. No bones to begin with: the manta's wing and the turtle's flippers are closed forms that a vertex shader can repeat.
- Left wing, right wing and held angle travel in the record's new `k` (reef lead, 23 Dec): 3 x i8, read as -1..1, only for what changes slowly; the beat goes in `phase` and `amp`. After the bending bodies' build.
- The wing needs its own movement limit in its material: a tip moves about 0.66 m each way.

## Written (the world is live code; the pictures so far are processor only)

| File | What |
|---|---|
| `aquarium/tools/bigtank_manta.py`, `_manta_skin.py` | the manta: shape and stroke; colour and relief maps of belly and back, reef and oceanic kinds, drawn from the photographs named in the file |
| `aquarium/tools/bigtank_behave.py` | the mantas' behaviour: laps, the sweep along the glass, the climb up it and over backwards. Nothing passes through the glass (checked in simulation) |
| `aquarium/tools/bigtank_tank.py` | the tank, and the windows and eye from the room's record |
| `aquarium/tools/bigtank_film.py` | `tank OUT.mp4 south-screen from to`, `belly OUT.png reef`. A `.png` gives one still |
| `aquarium/service/world/bigtank.py`, `aquarium/scene/big-tank.json` | the scene's world and cast, to the scene switch's interface (`docs/AQUARIUM_NEW_SCENE.md`, section 3): `World`, `Cast`, `EVENTS`. A species row names its `controller` class and how often it goes to the glass (`act`); one animal is at the glass at a time. Tests: `aquarium/service/tests/test_bigtank.py` |
| `aquarium/tools/bigtank_cpu.sh` | runs a job on the builders' cores, one at a time (the reef's lead, 23 Dec: the PC was overloaded). A frame costs about 2 s of processor; a changed source recompiles once |

**What the wire record carries of a manta** (`Manta.record()`; the material must read the same): `phase` the stroke, in turns; `amp` its strength, 255 = 1.3 of a full
stroke; `bend` how much more the left wing beats than the right, 127 = 0.3; `pamp` 0 beating, 255 gliding with the wings held up; `pect` the tail's sideways curve
(0.5 straight; 0.25 and 0.75 = 0.9 rad a metre). The tail's upward curve waits for the record's `k`. `q` is the body's attitude without the stroke's nod, and `p`
includes its heave. The roster's scale is metres to one unit of the mesh (a manta's mesh is one body length long, 1.89 across).

The wing's lag along the span (`LAG` = 0.25 of a beat) is by eye. The paper's model gives 0.355 for the wing's height, and an angle that produces that ripples like a sheet.

## Handover, 23 Dec 23:15 (the session was stopped for a window reload)

**Done and pushed** (last commit before this one `b80e124b8`): the manta (shape, stroke, both undersides, short rolled head fins), its three things at the glass
(sweep, banked turn, climb), the tank and film tools, the scene's world and cast with tests (5 pass), the room's TV geometry. The green turtle is committed with this
note: built and filmed by a helper, looked at in stills, not yet in the cast or the world.

**On disk, not committed, unfinished** (two helpers were stopped mid-work; each was told to leave its own note beside this one):
- sharks: `aquarium/tools/bigtank_shark.py`, `_shark_skin.py`, `_shark_behave.py`; note `aquarium/handover/big-tank-sharks.md` if it got written. Its clips and
  simulation output were in the scratchpad's `shark/` (may be gone).
- Unreal: `aquarium/unreal/Python/aq_bigtank.py`, `aquarium/unreal/Shaders/bigtank*.hlsl`, `aquarium/tools/bigtank_export.py`, `bigtank_still.py`,
  `bigtank_move_check.py`; note `aquarium/handover/big-tank-unreal.md` (written; committed with these files). Only the import has run in Unreal:
  `/Game/Aquarium/BigTank/` has 3 meshes and 9 textures. The materials, the level and the still have not run, and no job is left running.

**Next steps, in order**
1. Read the two helper notes; look at the sharks' stills; compile-check and commit what is sound (own paths only).
2. Turtle into the film and the world. Film (`bigtank_film.py` `main()`): add
   `UB.Turtle((-4, .1, -5), 1.2, floor=floor, plan=[(0, "glass", (panes["south-screen"]["mid"][0], 1))])` to the cast and build its skin with `U.Skin()`
   (`from aquarium.tools import bigtank_turtle as U, bigtank_turtle_behave as UB`); other plan entries `(t, "breathe", None)`, `(t, "rest", (x, z, seconds))`.
   World: a `turtle` row in `scene/big-tank.json` with `"controller": "bigtank_turtle_behave:Turtle"`; `Turtle` needs `tell()`, `busy()`, `record()`, `heave`, `bl`
   and `speed` as `Manta` has them, and the world builds every animal with the manta's arguments today (`World.__init__`): make that per species.
3. `bigtank_film.shade` flips the normal after the relief has tilted it, which leaves bright dots at grazing edges (seen on the turtle): decide the flip first.
4. Unreal: the next two commands are in `big-tank-unreal.md` (`bigtank_still --steps materials`, then `--steps level,still`). One belly-on manta still (`bigtank_manta1`), under the lock, P4000 only, own level `/Game/Aquarium/BigTank/BigTank`. The reef's lead agreed (23 Dec),
   with conditions: nothing outside the lock, never start a build session yourself, never leave Content half-written, unload large textures at the end of a job.
5. Then: the manta's skin is too even close up; the trevally school; the scene switch (the jellies session has the big tank's module names).

**To resume:** tests `PYTHONPATH=. ~/.venvs/sm-aquarium/bin/python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_bigtank.py`; a film
`aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_film tank OUT.mp4 south-screen 4 12` (one job at a time; first frame recompiles for over a minute on a
busy PC). The owner's pictures are in `C:\Users\Greg\Pictures\Big tank\` (films of the mantas and the turtle, stills of the undersides and the banked turn).

## Open

1. **Models:** Digital Life's manta `73e539c7ac5940e5aad4c58257df9725`, green turtle `c90a930f8b2a4cc8bc516742a0df01d9`, bronze whaler `0dcb30735efc4472a68bc4ae4f6b9ed8`, whale shark
   `8893d07e44964a8a934521e06cf51854` (CC BY-NC, downloadable). They need the Sketchfab token, which is not in PC22's `.env` (`docs/PC22_AQUARIUM.md`, section 1; the owner has the passphrase).
   `assets_sketchfab.py` refuses non-commercial licences, so these need a fetch of their own.
2. **Turtle's stroke:** measured in van der Geest 2022 (doi 10.1038/s41598-022-21459-y) and its robot (doi 10.1038/s41598-023-37904-5: 0.23 beats a second, three tenths of it stroke, the rest glide;
   read only as search extracts). Both pages refused automated reading. arXiv 2602.21389 gives no angles; its code, github.com/zpatty/drl-turtle, may.
3. Shark, whale shark, the trevally school, then the look in Unreal: one manta still first, when the reef's lead has room in the queue.
