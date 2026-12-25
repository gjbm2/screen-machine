# Goldfish: the world (stage 3 of Run 2)

Two tanks, one behind each TV, five fish in the left and four in the right, living by their own habits. What the film shows of one fish browsing is
`motion.md`; the shapes are `shapes.md`. The layout and every number that shapes what is seen are in **aquarium/scene/goldfish.json**, with each one's source in
a `_src` beside it.

## The files

| File | What it is |
|---|---|
| `aquarium/scene/goldfish.json` | the eye, both tanks (bed, stones, castle, pot, plants, air stone), where they browse, the fish, their urges, night, events |
| `aquarium/service/world/goldfish.py` | `World`, `Cast`, `EVENTS`; this scene's three habits (nose the glass, go through the arch, feed at the top); the mouth |
| `aquarium/service/world/goldfish_body.py` | the double tail for `fins.Bodies`: stalk, two fans, what they push (compiled); `now(b)` gives what is drawn |
| `aquarium/service/world/goldfish_set.py` | what stands in the tanks, from the scene file, for the world, the sketch and the meshes alike |
| `aquarium/service/tests/test_goldfish.py` | the platform's common checks and this scene's own |
| `aquarium/tools/goldfish_encounters.py` | an hour without drawing: what each TV would have shown |
| `aquarium/tools/goldfish_film.py` | takes, films and strips of the world, with the real shapes moved by the engine's own shader text |

What went from the motion model when the shared parts were ready: its rowing side fins (`fins.py`'s now), its urges and look round (`life.py`), its touch
(`solids.py`), its water (`flow.py`), its bubbles (`bubbles.py`). What stayed this scene's own, because no shared part has it: the double tail. It goes into
`fins.Bodies` by that module's own door (`own={"ryukin": GB.Fan}`).

## How to run

    CPU="aquarium/tools/builder_cpu.sh python -m"
    $CPU pytest -q -s -p no:cacheprovider aquarium/service/tests/test_goldfish.py
    $CPU aquarium.tools.goldfish_encounters piece /tmp/a1.json 15 --seed=1       # four seeds are an hour; then: table a1.json a2.json ...
    $CPU aquarium.tools.goldfish_film take /tmp/w.npz 40 --seed=1 --after=20
    SCENE_FILM_SS=1 ... $CPU aquarium.tools.goldfish_film film /tmp/w.npz /tmp/w.mp4 0 10 640 15       # both TVs side by side
    $CPU aquarium.tools.goldfish_film strip /tmp/w.npz /tmp/w.jpg 0 2 12 480
    $CPU aquarium.tools.goldfish_film near /tmp/w.npz /tmp/n.jpg 0 12.0 .1 24    # one fish from beside, as the film's camera has it

## What the engine gets for each fish

The common record (place, turn, `phase`, `amp`, `bend`, `pect`, `pamp`, `k`, `variant`), and thirty numbers in `x` (`"extra": 30` in the scene file), each -1..1:

| | What | Full scale |
|---|---|---|
| `phase` | the tail's beat, turns 0..1: only the ripple that runs along the fans and soft edges | 1 = one beat |
| `x[0]` | half of (left side fin up less right side fin up) | the platform's |
| `x[1]` | the brake: both side fins spread face on | the platform's |
| `x[2]` | the mouth: 0 shut, 1 a round O pushed out | 1 |
| `x[3]` | the tail's swing to the fish's right | 1.5 rad |
| `x[4]` | how far the fans trail behind the stalk | 1.0 rad |
| `x[5]` | how far open the fans are, 0..1 | 1 |
| `x[6]` | how far the water leans its belly fins to the fish's right | 0.6 rad |
| `x[7..11]` | the left tail fan's cloth, half way out along rays 1 to 5 (1 = the upper edge): how far the ray stands off its place, square to the fan | .16 of a body length |
| `x[12..16]` | the same, at the ends of those rays | .36 |
| `x[17..21]`, `x[22..26]` | the right fan's, likewise | .16, .36 |
| `x[27..29]` | the top fin's edge: front, middle, rear, to the fish's right | .17 |

`aquarium/unreal/Shaders/goldfish_move.hlsl` reads them; it goes into `fins_move.hlsl` at its OWN place (`own_move="goldfish_move"`), with the constants `Tail` and
`Hang` from `<workspace>/assets/goldfish/goldfish.json`. `goldfish_film.py` and `goldfish_fish.py` run the same text, so a film here and the picture in the engine move alike.


## The tests (25 Dec, 01:28)

`test_goldfish.py`: 15 of 16 passed; a step of the nine fish takes 1.13 ms in the middle, 1.81 for 95 steps in 100, 4.03 at worst, on a shared machine; at
night they are all at rest. **Failed: `ryukin_arch`.** `life.Life.event` hands an urge to any free animal of the kind, and the stone tank has no arch: the ask
then waited for ever. Changed in `World.ask` (this scene's own file): the arch is asked only of a fish whose tank has a way through. (A gap in the shared
life.py, reported to the keeper; life.py is not touched.)

## What each TV would see in an hour (goldfish_encounters.py)

Before: the first try (5 minutes, seed 1, 24 Dec evening). After: an hour (four seeds of 15 minutes), the scene file as it is now, 23:34.

| What | Left before | Left after | longest without, s | Right before | Right after | longest without, s |
|---|---|---|---|---|---|---|
| an animal in the picture | 100% | 100% | | 100% | 100% | |
| one close to the glass | 83% | 83% | | 72% | 82% | |
| two together | 0% | 1% | | 0% | 1% | |
| one nose-down at the gravel | 64% | 95% | 18 | 59% | 91% | 20 |
| ... within 25 cm of the glass | 56% | 76% | 42 | 40% | 80% | 37 |
| one turning sharply | 3% | 4% | 80 | 3% | 3% | 107 |
| a face at the front glass | 33% | 19% | 68 | 26% | 18% | 77 |
| a face, anywhere | 56% | 42% | 34 | 42% | 33% | 34 |
| one waddling somewhere | 82% | 67% | 12 | 74% | 57% | 17 |
| one in the upper half | 100% | 62% | 125 | 90% | 60% | 116 |
| one at the surface | 31% | 14% | 215 | 26% | 12% | 340 |
| shoulders, or gives way | 4% | 7% | 196 | 1% | 6% | 246 |
| one going through the arch | 19% | 16% | 195 | (no arch) | | |
| all of them low down | 0% | 19% | 217 | 5% | 18% | 230 |
| longest with nothing going anywhere, s | 2 | 6 | | 2 | 10 | |

Over all the fish (the hour): browsing 44 % (film 65 for one new fish alone, the note 45), nose down while browsing 31 degrees in the middle (film 20 to 35),
in the upper half 18 % of the time; per fish in ten minutes: noses the glass 5.9 times, through the arch .8, gulps at the surface 1.0, sees another off 1.7,
gives way 1.4. Before, the upper water was always full and the gravel only two thirds of the time worked: the fish went about too much for goldfish. After,
the keeper's "upper water empty" is answered (one fish up there 60 % of the time) and the gravel is worked nearly all the time. A browse lasts 17 to 19 s in
the middle, longer than the film's 5 to 11 s on one patch: that count joins the short hops from patch to patch inside one browse, as the film's fish does.

## Rounds of looking (25 Dec)

Takes: `w4.npz` (60 s, seed 4, after 30 s), in the scratch folder `/tmp/claude-1000/s/881950641706/scratchpad/goldfish-3/`.

**Round 1** (the strip `w4_strip.jpg`, the cheap film `w4c.mp4` 10 s at 640 a TV, cut at 2 a second; `near` sheets `n4a.jpg` of fish 2 settling, `n4b.jpg` of fish 1
crossing). The tanks are the TV's own glass, both end walls about 11 % of the picture each, as the owner's rule has it. Nothing slides, snaps or goes through
anything. The calico fish crosses the whole picture in one go (85 cm in about 10 s, 4 s of it across the view): the keeper's "it never gets far" does not
hold in the world. What looked like two fish stalled in mid-water for ten seconds were nosing the glass (fish 0 the end pane, fish 7 the front, its face to
the viewer), which the film's fish does. The worst differences:
1. A fish going somewhere glides level, as if on a rail: the film's (5:13 to 5:14) rocks side to side with each beat of its fans and dips.
2. The gold fish works one stone's foot for the whole minute, hopping a few centimetres; the film's goes one to three lengths between patches.
3. Their fans read narrow at the TV's size (the shapes', not the world's).

**Round 2** (`n4c.jpg`: the calico fish leaving, a tenth of a second apart; `k1.mp4`: the painted fish in the real left tank, 20 to 23 s of `w4`, a piece of the picture
55 cm wide, five a second). Round 1's first point was the small film's: a tenth of a second apart the leaving fish rocks about ten degrees each way with its
beats. Round 1's second was not one: the gold fish covered 26 by 13 cm in its minute, three of its lengths, hopping from patch to patch. Seen close and painted,
three fish stand one above another on one patch for seconds (the crimson one hangs above the calico after seeing the white one off): measured, it is 11 cm
above it and 16 cm further back, so this is fish at different depths lined up from the eye, as in any real tank, not a fault. Nothing slides, snaps or goes
through. What is left is the shapes': from behind, the side and belly fins hang like four blunt legs (in this plain drawing they are opaque; the film's are
spread and clear), and the fans narrower than the film's.

**Round 3**: the film kept, `<workspace>/review/goldfish-world/world.mp4`: 20 s of `w4` (30 to 50 s), 960 x 540 a TV, both side by side, left TV on the left,
full quality (seven pieces of 3 s, each one job of about 7 minutes, joined without re-encoding: `goldfish_film film w4.npz wfN.mp4 T0 3 960 30`, then ffmpeg
concat). Looked at every 1.67 s across the 20 s (`world_sheet.jpg` in the scratch folder) and at 1.5 s of the first piece full size. The tanks live by
themselves: in the left the crimson fish goes in behind the castle's tower and out at its left end (the arch), the calico and a white one rise into the upper
water, two work the gravel among the stones; in the right a red-and-white one works the pot's mouth, another goes up to the surface at the end. Nothing slides,
snaps, shivers or stalls; nothing goes through glass, gravel, castle, pot or another fish; the joins of the pieces do not show. Worst differences still:
1. The fish far back and high are washed pale, almost cut-outs: the plain drawing's haze, not the water's look (the engine's).
2. The left third of the castle tank, behind the ribbon grass, is visited only by the fish that goes through the arch: the patches there are fewer. Small.
3. The shapes' points (fins smaller and stiffer-looking than the film's, a beak of a face): shapes.md.
The rounds stop here: I can name no difference in how they live that a viewer would notice at the TV's size.

## Where it stands, and what the next builder does first

Done: the scene file, the world on the platform's parts (fins, life, solids, flow, bubbles) with the double tail its own, its tests (all 16 pass after the
arch fix, 25 Dec 05:00), the hour's count, the kept film. The hour's count was made before the arch fix; the fix touches only an asked-for arch. Next: the fins and the face (shapes.md's list), then the engine's look.
