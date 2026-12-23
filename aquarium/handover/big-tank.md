# The big tank: the job's note

Owner, 23 Dec 2026: "an ocean tank in a large aquarium which has manta rays, sharks, turtles etc. large charismatic megafauna, in a maintained tank in a zoo/aquarium".
Session: "AQUARIUM_NEW_SCENE ocean megafauna tank". Research: `research_notes/Aquarium views/` (`open-water.md`, `kelp-and-school.md` part 2, `hall-tunnel-and-bait-ball.md`).

## The picture: the owner's reference, 23 Dec (it overrules the notes)

`<workspace>/assets/big-tank/references/owner-hall-window.png` (not in git: somebody's photo). A giant window seen from a dark hall: black lintel, dark floor with a blue sheen, the whole tank
in view from pale sand and low rock to the rippling surface; a whale shark, two mantas, a grouper and dozens of trevally at once, all nearly silhouettes; columns of bubbles; two people.

- Measured: the tank fills 3% to 81% of the height. No red at all. Water, linear: about (0, .10 to .15, .35 to .56), brightest in the middle.
- **`open-water.md` says the opposite (the TV at the glass, one to three animals, mostly empty blue): not used.**
- The picture's glass is `GLASS` = 13 m from the eye in `bigtank_hall.py`: 9 m of window across one TV. A 3 m manta 7 m in is a quarter of the picture's width, a 6.5 m whale shark about 40%,
  a 1 m turtle about a tenth. At 21 m, nearer the photo's own proportions, a turtle is lost. One number to change.
- Animals this size need about a third of the skin detail that a close pass does. That lowers this view's biggest risk.
- People are left out until the owner asks for them.

## Decided

- Scale 1.0, `eye_back` and `eye_drop` in the scene's own record; the jellyfish session builds the switch (`docs/AQUARIUM_NEW_SCENE.md`, section 3).
- One tank behind both TVs.
- Our own water in our own materials. No bones to begin with: the manta's wing and the turtle's flippers are closed forms that a vertex shader can repeat.
- Left wing, right wing and held angle travel in the record's new `k` (reef lead, 23 Dec): 3 x i8, read as -1..1, only for what changes slowly; the beat goes in `phase` and `amp`. After the bending bodies' build.
- The wing needs its own movement limit in its material: a tip moves about 0.66 m each way.

## Written (processor only; nothing in Unreal)

| File | What |
|---|---|
| `aquarium/tools/bigtank_manta.py` | the manta from curves, and its stroke (`stroke()`), from Fish 2016's measurements |
| `aquarium/tools/bigtank_hall.py` | the hall, tank, water, surface, sand, rock and bubbles, for films only |
| `aquarium/tools/bigtank_film.py` | `pass OUT.mp4 from to` (the first test) and `stroke OUT.mp4` (one beat from four sides) |

The wing's lag along the span (`LAG` = 0.25 of a beat) is by eye. The paper's model gives 0.355 for the wing's height, and an angle that produces that ripples like a sheet.

## Open

1. **Models:** Digital Life's manta `73e539c7ac5940e5aad4c58257df9725`, green turtle `c90a930f8b2a4cc8bc516742a0df01d9`, bronze whaler `0dcb30735efc4472a68bc4ae4f6b9ed8`, whale shark
   `8893d07e44964a8a934521e06cf51854` (CC BY-NC, downloadable). They need the Sketchfab token, which is not in PC22's `.env` (`docs/PC22_AQUARIUM.md`, section 1; the owner has the passphrase).
   `assets_sketchfab.py` refuses non-commercial licences, so these need a fetch of their own.
2. **Turtle's stroke:** measured in van der Geest 2022 (doi 10.1038/s41598-022-21459-y) and its robot (doi 10.1038/s41598-023-37904-5: 0.23 beats a second, three tenths of it stroke, the rest glide;
   read only as search extracts). Both pages refused automated reading. arXiv 2602.21389 gives no angles; its code, github.com/zpatty/drl-turtle, may.
3. Shark, whale shark, the trevally school, then the look in Unreal: one manta still first, when the reef's lead has room in the queue.
