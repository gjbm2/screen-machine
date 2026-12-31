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

`count`, `length` [least, most], `pace` (lengths a second), `apart` (the room it wants, lengths), `near` (the same in fear), `align`, `wander`, `gather`, `skin` (all its seven on one side: it leans that way), `turn_with` (s), `follow`, `notion`, `turn` (rad/s at ease), `bolt` (in flight),
`flee` (m from a hunter's skin), `shy` (starts a second with no cause), `depth` [m under the surface it likes: least, most], `water` [x0, x1, z0, z1]: the water it knows.

**What keeps it here.** Each fish knows a stretch of sea and the depth it likes. Inside, nothing pulls at it. Past the edge it likes going back a little better than going on, each fish by its own measure,
and turns by itself; it can go past. No fish knows where the middle is, where the school is, or where a window is.

**A wall, or a school at ease.** Since 24 Dec, evening, the defaults are a hunted ball (`apart` .92, `near` .64; the scene has 1.08 and .75: fewer fish, a ball as large): nobody sees through the thick of it. `apart` 1.4, `near` .8 is the looser school of the first film.
**It mills when its sea is not much larger than itself**: then its front meets its own back and follows it round, for a minute or two, until something breaks it. `water` 1.5 to 2 times the school's length each way; twice as large again and it goes to and fro instead.
What breaks a drum is a shark: with none about it turned for five minutes and more. `turn_with` (it lies as its neighbours will soon lie) keeps drums from forming when sharks are about: 0 in the scene.

**Who looks for himself.** A calm fish with fish all round it and no body near looks at its neighbours at every third turn of thinking (2.5 times a second); between, it wants to go as the fish before it goes, as far aside from it as it was.
It swims by its own body all the time, so it cannot slide, and it keeps its own room. One that is not calm looks at every turn, but searches for its seven only at every second; between, it minds the same seven where they are now.

**What it costs** (24 Dec, evening, one core of a full, shared machine, a step with its message and three sharks, `test_its_cost`): 15,000 fish 9.5 ms at first, 7.3 after the first round of savings; 14,000 with all of them 6.5, 12,000 5.6 to 7.0, 9,000 4.4 to 5.9 (the machine's load). The scene has 9,000, and Unreal draws the rest round them.
Of a step at 14,000, undisturbed: thinking 1.6, swimming .7, sharks .65, sorting .2, record .44 and the message round it .6. Thinking comes round every 10 ticks above 4,000 fish, every 4 below; `threads` stays 1.

## Also there

`School(..., lengths=)`: each fish's length, m, from the scene's Cast. `write(rec, shade)`: 0..1 a fish, sent as `pamp` (`open-ocean-draw.md`). `middle`: where the most of them are, for whoever asks; no fish does.

`settle(seconds)`; `startle(i, strength=0.5)`: one fish shies for its own reasons (the world's to call if it wants; the school does it by itself too, now and then, each fish by its own chance);
`report()` -> order, turning, spacing, how many are lit, the farthest out, milliseconds. `threads=1` in `School(...)`: the thinking shared among so many threads.
`touched`: fish times ticks that a hunter's skin has met (pushed aside by it; counted, rare).

## More fish than there are: a second one for each (for whoever draws them)

The owner wants more fish; the step has room for so many. So each fish of the world carries a **free place beside it**: `place`, n x 3, metres from its middle, along the world's axes. It keeps off the fish, off its seven neighbours and off the places
beside those, and it moves slowly (a few cm a second), so a second fish drawn there:
- **leads nowhere of its own:** its leader is always the same fish, slot for slot. No pairing to keep, no fish that changes leader;
- **has its leader's speed and nose**, because the offset lies along the world's axes and does not turn with the fish: it swims beside it, it is not swung round it, and cannot slide sideways more than those few cm a second.

It is **in the record already**: `k`, three signed bytes, along the same axes as `p`: centimetres = `k / 127 * 16`. The plug-in hands them to the skin, this frame's and the last's (SMSchool.cpp, `K1` and the two after it, each followed by its last value).
So it needs **no change to the plug-in and nothing more of the processor**: one instance, one mesh with two sardines in it, both at the origin; the second marked (a vertex colour or a UV), and in its world position offset add `k * 16` cm, unscaled, and for the velocity the last frame's `k`
(the marked one also: the beat `phase` + .37 + `seed`, the roll some 3 degrees off by `seed`, 0.93 to 1.03 of the length). `wpo_cm` is 21 in the scene file for that. The shade (`pamp`) is worked out for one fish a slot, and the skin's darkness was chosen with that; `"drawn": 2` in the scene's `school` block would count two.
Done in Unreal: `Shaders/open_ocean_fish_follow.hlsl`, the second fish there, a third by a rule of its own.
On the processor: `open_ocean_film.py film ... --times 2` draws them so.

## Sharks for it

    from aquarium.tools.open_ocean_sharks import Sharks
    self.sharks = Sharks(3, rng, surface=2.2, water=self.school.row["water"], seed=seed)
    self.sharks.step(self.dt, self.school)                # before the school's step, 60 a second. A third argument: the water's velocity at places, flow.Flow.at_time(t)
    self.school.step(self.dt, self.sharks.hunters())
    self.sharks.all[k].pos, .A (axes as columns right, up, tail), .record()        # as every shark of the big tank: write_bodies takes them

Hunger grows in each (two to five minutes, by its own measure, sooner with fish thick before it); hungry, it makes for where they are thick and, when they are close ahead, rushes straight through at 2 to 3 times its pace. That spends it.
How seldom, and how far off they keep: `Sharks(..., hungry=[s, s], content=[m, m])`, in the scene file's `sharks` block.
`.all[k].hunger` (over 1: hungry), `.rush` (0, or how many times its pace), `.rushes` (how many so far).

The big tank's swimming bodies (`bigtank_shark_swim.py`) under urges for open water. The kind is `whaler`, a bronze whaler 2.3 m long with the blacktip's outline: until it has a skin of its own, draw it with
`/Game/Aquarium/OpenOcean/SM_OpenOcean_Whaler`, scale 2.3: that mesh is 1 m long, so an instance's scale is its length.

## The whole scene

`aquarium/service/world/open_ocean.py` with `aquarium/scene/open-ocean.json`: school, sharks, water, the eye. `open_ocean_film.py tape T.npz --scene own` films it.

## Seeing it without Unreal

`aquarium/tools/open_ocean_film.py`: `tape`, `film`, `sheet` (twelve frames), `plan` (the whole school from above, coloured by heading).
`--water open-ocean` puts the water builder's own water behind the fish and its light on them (0.75 s a picture at 1920 x 1080, one core of a shared machine); `--eye 1.1 0.30` is the eye that `open-water.md` recommends for it: from the
room's eye the surface is a thin dark strip, from that one it fills the top third.
