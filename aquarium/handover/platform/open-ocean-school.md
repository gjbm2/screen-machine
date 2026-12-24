# The school of the open ocean: thousands of fish that act on their neighbours

**Ready** 24 Dec, 12:02. Numbers may still be tuned; names and shapes stay.

Begun 24 Dec 2026, 11:20. Interface settled; it changes only by adding. Module: `aquarium/service/world/open_ocean_school.py` (compiled, plain arrays, one row a fish).
Built from the reef's `shoal_core.py`: its grid, its thinking in turns. It has no route, no centre, no shape. Stage note: `aquarium/handover/wip/open-ocean/school.md`.

## A scene using it

```python
from aquarium.service.world.open_ocean_school import School

self.school = School(self.scene["school"], self.rng, surface=self.scene["water"]["surface"])
self.school.settle(120)                                   # lives two minutes before anybody looks
...
def live(self):                                           # once a tick
    self.sharks_step(self.dt)
    self.school.step(self.dt, self.hunters())             # (m, 10), below; None or an empty array: nobody about
def write(self, records):
    self.school.write(records["sardine"])                 # protocol.REC rows, the fish in the order they were made
```

## The world's side

Metres, seconds, radians; x right, y up, the sea at z < 0 (the house's wall is z = 0). Everything is float32.

| What | Shape | Is |
|---|---|---|
| `p`, `h` | n x 3 | place of the middle; the nose's direction (unit). A fish always moves along `h` |
| `v` | n | speed through the water, m/s |
| `roll` | n | bank, radians, + = its right side down (`protocol.unreal_quat`'s sign). 0.1 at rest, up to about 0.9 in a flash |
| `L` | n | its length, m: the roster's `scale` |
| `phase`, `amp`, `bend` | n | the tail's beat in turns, 0..1, -1..1: as `open-ocean-draw.md` reads them |
| `lit` | n | seconds since it last rolled in a passing wave (large: long ago) |
| `yaw()`, `pitch()` | n | worked out from `h` when asked |

**Hunters** (`step`'s second argument): one row an animal, float: middle x y z, nose x y z (unit), half its length, half its girth, speed (m/s), menace 0..1 (1 a shark; 0.3 something large and harmless).
Any body can stand here: a shark, a dolphin, a diver. The fish see a body, not its name.

**Water:** `step(dt, hunters, water)`: `water` = (3,) one velocity for the whole school, from `flow.Flow.velocity` at its middle, or None.

## The numbers: the scene file's `school` block (all may be left out; `open_ocean_school.ROW` has the defaults and says what each does)

`count`, `length` [least, most], `pace` (lengths a second), `apart` (the room it wants, lengths), `near` (the same in fear), `align`, `wander`, `gather`, `follow`, `notion`, `turn` (rad/s at ease), `bolt` (in flight),
`flee` (m from a hunter's skin), `shy` (starts a second with no cause), `depth` [m under the surface it likes: least, most], `water` [x0, x1, z0, z1]: the water it knows.

**What keeps it here.** Each fish knows a stretch of sea and the depth it likes. Inside, nothing pulls at it. Past the edge it likes going back a little better than going on, each fish by its own measure,
and turns by itself; it can go past. No fish knows where the middle is, where the school is, or where a window is.

**What it costs** (24 Dec, on a full, shared machine: a comparison, not a cost): 3,000 fish 1.8 ms a step, 5,000 2.3, 10,000 5.0, 20,000 11.5, one core, median; three sharks add about 1. Start with `"count": 6000` to 10000 and leave `threads` at 1 until a quiet machine has been timed.

## Also there

`settle(seconds)`; `startle(i, strength=0.5)`: one fish shies for its own reasons (the world's to call if it wants; the school does it by itself too, now and then, each fish by its own chance);
`report()` -> order, turning, spacing, how many are lit, the farthest out, milliseconds. `threads=1` in `School(...)`: the thinking shared among so many threads.
`touched`: fish times ticks that a hunter's skin has met (pushed aside by it; counted, rare).

## Sharks for it

    from aquarium.tools.open_ocean_sharks import Sharks
    self.sharks = Sharks(3, rng, surface=2.2, water=self.school.row["water"], seed=seed)
    self.sharks.step(self.dt, self.school)                # before the school's step, 60 a second
    self.school.step(self.dt, self.sharks.hunters())
    self.sharks.all[k].pos, .A (axes as columns right, up, tail), .record()        # as every shark of the big tank: write_bodies takes them

The big tank's swimming bodies (`bigtank_shark_swim.py`) under urges for open water. The kind is `whaler`, a bronze whaler 2.3 m long with the blacktip's outline: until it has a skin of its own, draw it with
`SM_BigTankBlacktip`, scale 2.3 / 1.4.

## Seeing it without Unreal

`aquarium/tools/open_ocean_film.py`: `tape`, `film`, `sheet` (twelve frames), `plan` (the whole school from above, coloured by heading).
`--water open-ocean` puts the water builder's own water behind the fish and its light on them (0.75 s a picture at 1920 x 1080, one core of a shared machine); `--eye 1.1 0.30` is the eye that `open-water.md` recommends for it: from the
room's eye the surface is a thin dark strip, from that one it fills the top third.
