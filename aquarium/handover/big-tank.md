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

## Open

1. **Models:** Digital Life's manta `73e539c7ac5940e5aad4c58257df9725`, green turtle `c90a930f8b2a4cc8bc516742a0df01d9`, bronze whaler `0dcb30735efc4472a68bc4ae4f6b9ed8`, whale shark
   `8893d07e44964a8a934521e06cf51854` (CC BY-NC, downloadable). They need the Sketchfab token, which is not in PC22's `.env` (`docs/PC22_AQUARIUM.md`, section 1; the owner has the passphrase).
   `assets_sketchfab.py` refuses non-commercial licences, so these need a fetch of their own.
2. **Turtle's stroke:** measured in van der Geest 2022 (doi 10.1038/s41598-022-21459-y) and its robot (doi 10.1038/s41598-023-37904-5: 0.23 beats a second, three tenths of it stroke, the rest glide;
   read only as search extracts). Both pages refused automated reading. arXiv 2602.21389 gives no angles; its code, github.com/zpatty/drl-turtle, may.
3. Shark, whale shark, the trevally school, then the look in Unreal: one manta still first, when the reef's lead has room in the queue.
