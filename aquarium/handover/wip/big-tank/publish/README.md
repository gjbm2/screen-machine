# The big tank's publish, 24 Dec: what goes live together

Prepared by the big tank's session; the reef's lead copies it as part of the publish, with one restart of the aquarium service.
**Not ready until the big tank's session says so**: its last Unreal jobs must have ended first.

| What | From here | To |
|---|---|---|
| The level and its assets | the build project | `Content/Aquarium/BigTank/` and `Content/Aquarium/BigTank.umap` in the slot |
| The cast and the tank's size | `big-tank.json` | `aquarium/scene/big-tank.json` |
| Where the eye is | `big-tank.yaml` | `aquarium/exhibits/big-tank.yaml` |
| The same viewpoint in the preset, and the owner's slider for the tank's depth (needs b491ace37 in the running service: after the restart) | `preset-line.txt` | `stream_service/plugins/sources/aquarium.presets.yaml` |

The three files belong to the new slot: the mesh limits (`wpo_cm`) are the new meshes', and the fusiliers have no mesh in the old one.
The world code needs neither: it ran a minute on the old scene file and on this one.

## Look at this afterwards, on both Lab screens

1. Every kind is there: manta, sand tiger, blacktip, turtle, trevally, and the small blue and yellow fusiliers.
2. Nothing is clipped as it swims: tail tips, wing tips, the turtle's front flippers.
3. The rays and the light on the sand move; the water's surface shows at the top of the picture.
4. Far animals fade into the blue. No hard line where the back wall is.
5. The mode panel has "Depth of the tank": moving it makes no animal jump.
6. The service's log has no missing asset and no error at the start.

The stills to compare with are beside this file (`still-*.jpg`).

The trevally swim on their own bodies from this publish on (`propel` "shark,trevally"): the same 45 s run four times, each step's least time: 5.1 ms at the middle,
10.3 at p99, 16.0 at most (on paths 4.3, 11.6, 20.9). The mantas, the turtle and the fusiliers still swim the older way.

**That publish went live at 20:26. This folder now collects the next one: its 15 rocks are the new set (`SM_BigTankCrag2_*`).**

## The next publish (25 Dec, 00:45): ledges, the grouper, the towed manta tail, the turtle on its own body

Ready once the reef's lead has the build project's level (Unreal job 25-003658-big-tank, done 00:41, ended with `--steps live`).

- `big-tank.json`: the rock boxes are the 20 ledges along both side walls (`SM_BigTankLedge_*`; the middle crags are gone from the level, so the live file's boxes no longer match it).
- A new kind, the grouper (id 4). The trevallies move from 4 to 5 and the fusiliers from 5 to 6: the level's fish must come from this same build.
- The manta: `wpo_cm` 209 and `extra` 24 (its tail is towed by the water as six arcs; the new material reads them, the old one ignores them).
- `propel` "shark,trevally,turtle": the turtle swims by its flippers.
- `big-tank.yaml` and `preset-line.txt` are unchanged.

Look afterwards (beside 1-6 above): the grouper hovers near the ledges with its fins open; a manta's tail trails behind it in a curve and never flicks on its own.


Tested on the scene file of 20:26 (24 Dec, evening): `BIGTANK_SCENE=.../publish/big-tank.json pytest aquarium/service/tests/test_bigtank.py`, 10 of 10; the old scene too.
Eight other seeds: nothing past the glass, but one shark's side by 3.7 cm for a moment, 12 m off to the side where no TV looks.

## 28 Dec: less effort, higher top speed (owner, 27-28 Dec)

`big-tank.json` here = the live scene plus: mantas a fifth faster (speed 0.936, 0.84), fusiliers `stride` 1.33, and the schools' berth from turtles
1.3 m (both) and the fusiliers' from mantas 1.5 m. The world code for it is committed (sharks beat and coast, turtle, trevally and grouper drag
cut, mantas' strokes weaker); it also runs on the old scene file. No Unreal change.
