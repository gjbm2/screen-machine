# Single fish: how each fish swims

23 Dec 2026, 22:35, PC22. Model and sources: `research_notes/Aquarium animal motion/model.md`.
Files: `service/world/{animals,kicks,body,terrain,water,compiled}.py`, `scene/species.json`, `unreal/Shaders/fish_move.hlsl`, `fish()` in `unreal/Python/aq_materials.py`.

**State.** The kick-based motion is live in the Lab. One close clip of six species has been watched (below). Tails beat and colours are right, **but bodies turn stiffly**:
only the tail bends. The cure is written, not yet in the repo (Open, 1).

## Add a species

1. **Mesh.** `tools/assets_fish_cast.py` (outline and colours), then `python -m aquarium.tools.assets_fish <name>`. Nose -Z, back +Y, 1 m long; vertex colour red = pectoral fin, root to tip.
   A scan can replace it (`assets_sketchfab.py`). Then `unreal_server import`, and `level`: ask the lead first, both touch the whole reef.
2. **An entry in `scene/species.json`**, with the next `id` (they run without gaps). Changing any `count` re-deals the random numbers, so every animal in the tank moves.
3. **Behaviour** is chosen by `controller` in `brain.py`. A `visitor` also needs its route in `KINDS` (`streams.py`) and its timing in `GAPS_MIN` (`programme.py`); where a species sleeps is in `night.py`.
4. Tests: `test_world.py` and `test_night.py`. Look at it: `python -m aquarium.tools.fish_clip fish_<name> <species>` (a render: P4000, under the Unreal lock).

| Field | What it does |
|---|---|
| `mesh`, `capacity`, `count`, `shares` | Unreal asset; size of the pool; how many live; how they split into groups, each with its own home |
| `length`, `variants`, `variant_length` | metres (spread 8%, a ray's is its width); shares of the colour forms; their size against the first |
| `controller` | `hover` (picks plankton over a place), `resident` (swims between spots, grazes, rests), `cleaner`, `anemone` (lives in one), `pair` (a pair with a stretch of coral: `butterfly.py`), `perch` (sits on corals: `hawkfish.py`), `visitor` (only comes through when `programme.py` calls) |
| `gait` | what drives it: `tail`, `fins` (pectorals, tail only when fast), `waggle` (clownfish), `shark`, `wings` (rays) |
| `cruise`, `dash`, `fold` | body lengths a second: usual, fastest, and where the tail takes over from the fins |
| `turn`, `pitch`, `roll`, `joints`, `sharp` | fastest turn rad/s; steepest pitch and bank in degrees; vertebrae, which sets how tightly it bends; sharp turns a second |
| `home`, `height`, `range`, `under`, `roam`, `spacing` | which features it lives by; metres above them and around them; below instead of above; metres about its own place; body lengths apart |
| `rest`, `p_rest`, `p_graze`, `bout`, `together` | seconds of rest; chances at each decision to rest, to graze, and that a group-mate follows |
| `pick`, `strike`, `scatter`, `ride`, `swing` | plankton strikes, how it faces the stream, and how much of the swell carries it |
| `school`, `scare` | the schools' dials (`service/world/school.py`); metres at which others fear it |
| `wave`, `wpo_cm` | the tail-beat's shape for the shader; the most a vertex moves (the material's limit is 100) |

## The state record: 32 bytes an animal, 60 a second

`service/protocol.py` `REC`; full table in `docs/AQUARIUM.md` section 3. An animal of another kind may use the swimming fields for anything: its own material reads them.

| Field | Fish | Material floats (now, before) |
|---|---|---|
| `p`, `q`, `flags` | place, attitude, hidden or teleported | the instance's transform |
| `phase`, `amp` | tail beat (a ray's wings) | 0-1, 2-3 |
| `bend` | the three of `k` together; the fish's material does not read it | 4-5 |
| `k` | the spine's curvature at 0.30, 0.55 and 0.80 of the way from snout to tail | 12-17 |
| `pect`, `pamp` | pectoral fins' beat (a ray sends 0) | 6-7, 8-9 |
| (roster) seed, variant | | 10, 11 |

One byte is spare after `k`. The anemones (two species, one row each) use the same fields so:

| Field | Anemone |
|---|---|
| `p`, `q`, roster scale | foot on the rock; the rock's normal as up; width of the open crown, metres |
| `phase` | openness: 0 closed to 0.5 turns open, never wraps |
| `pect` | a slow clock for the tentacles' curling, a turn in about 40 s |
| `amp`, `bend`, `pamp` | a touch: strength; its direction from the middle, angle / pi; its distance, 1 = the rim |
| `k` | a second touch, where a clownfish lies: x, y, strength |

## The compiled loops

`service/world/compiled.py` (numba): one animal at a time in plain arithmetic; body step, kicks, turns and rock lookup. A loop is marked `@fast` if Python calls it and `@part` if another loop does.
**After any change to a file in its `SOURCES`, and before a restart: `python -m aquarium.service.world.compiled`** (1 to 2 minutes on a busy PC). Otherwise the world's first start waits for that.
With it warm a world is up in under 3 s. A new compiled file must be added to `SOURCES`: numba itself sees only the file a function is in, and would go on running old code. Work in a scratch copy;
the live world loads the working tree. numba adds about 210 MB to the environment.

**Cost of a step** (shark in, 577 active, processor time): 4.2 ms on the ticks with the schools' neighbour search and 1.6 on the others, on a core that is not crowded; on a crowded one the same work
takes two to three times as long. The 99th percentile seen live (27 ms, 21:30) was mostly waiting for a core: Windows stood at 100% with 70 threads queueing. The plug-in draws the world 150 ms behind
(`DrawBehind`), so a slow step should not show; that is read from the code, not tested. What is left to gain is in `school.py`.

**The surface** is where `reef.json` has it (`surface_y`, else 3.0): `Terrain.surface_y`. `python -m aquarium.tools.reef_ways <folder>` says whether the visitors' drawn routes get through a reef: at 2.0 m none do on
the reef of 23 Dec. `way.py` searches for a way when no drawn one is clear; the schools' code is to call it.

## Measured on the built reef (seed 1, 60 s, startle and shark)

- Rock: nobody touched. Over a fast whole day, seed 11: none either. (Every animal is looked at every tick, and one that touches is moved clear.) In the test's three minutes on the reef nothing moves 4 cm in a tick:
  the grouper did, 7 cm, until it braked for a wall.
- Tail first at over 0.25 body lengths a second, % of the time: wrasse 0.22, surgeonfish 0.21, parrotfish 0.24, bannerfish 0.27, angelfish 0.05, all others 0.01 or less. Mostly backing off a bite, or pushed off a wall.
- Clip `renders/clips/fish_before.mp4` in the workspace. Beats a second: anthias 5.6, chromis 3.0, wrasse 3.0, surgeonfish 1.6, parrotfish 1.4, snapper 1.3.

## Open

1. **Bodies that bend.** Three curvatures along the spine (model.md 6.5), through record, plug-in and shader, so that the head swings too. Written; the plug-in part has never been compiled. Goes in after the sea's build.
   Plug-in and material must go live together: the new material on the old plug-in gives stiff fish.
2. The snapper holds station all the time and looks like a still picture. Written, not yet in the repo: one on the spot wanders about it (`ROVE`).
3. The shark's vertex limit is raised in the source, but shows only after `unreal_server materials fish`.
4. Banking, pitching and fins have not been judged in clips; nor have the shark, ray, grouper, sweetlips, fusilier, trevally and clownfish close to.
5. At night about one parrotfish or wrasse sleeps in sight.

Measuring scripts: `wip/single-fish/` (`gait_check`, `touch_and_turn`, `tail_swing`, and `spine`, the bending midline in numpy). The owner's complaints this answers: fish swimming backwards, and bodies that do not bend.
