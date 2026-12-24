# cichlid, Run 2, stage "world" (24 Dec, begun 13:49)

In work. Two tanks, 28 mbuna in each, living by their own habits on the shared parts (`docs/AQUARIUM_PLATFORM.md`): `fins.py` bodies on one `swim.Pieces` and one `swim.Swim`, `life.py` urges, `solids.py` stones and
touches, `flow.py` water, `base.py` world. The movement stage's own code (`aquarium/tools/cichlid_motion.py`) is not run by the world: its figures are carried over as numbers and it stays as the measure (the owner's
platform rule, 24 Dec: a view stands on the shared parts from the world stage on).

| File | What |
|---|---|
| `aquarium/scene/cichlid.json` | every number, with its source beside it. `set` names the shapes stage's settled stones (`cichlid_stones.json`, beside it); without that line the first layout (`heaps`) is laid |
| `aquarium/service/world/cichlid.py` | `World`, `Cast`, `EVENTS`, `SEEN`; `solids()` the stones, `clefts()`, the shade |
| `aquarium/service/tests/test_cichlid.py` | the shared checks and this scene's own |
| `aquarium/tools/cichlid_encounters.py` | what each TV sees in an hour, in pieces |
| `aquarium/tools/cichlid_film.py` | records the world as a take that `cichlid_draw.py` draws |

## How to run it

    export PYTHONPATH=. PATH=$HOME/.venvs/sm-aquarium/bin:$PATH          # from the repo root
    CPU=aquarium/tools/builder_cpu.sh;  A=<workspace>/assets/cichlid/world
    AQ_MINUTES=10 $CPU python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_cichlid.py      # AQ_MINUTES=1 for a quick look
    $CPU python -m aquarium.tools.cichlid_encounters piece P1.json 15 --seed=1     # four pieces are an hour;  then: ... table P1.json P2.json ...
    $CPU python -m aquarium.tools.cichlid_film take $A/take_x.npz 40 --seed=1 --after=10
    SCENE_FILM_SS=1 $CPU python -m aquarium.tools.cichlid_draw round $A/take_x.npz x                          # the four sheets beside the film

## What each record says beyond the platform's

`x[0]` half of (left side fin up less right side fin up); `x[1]` the brake (side fins spread face on); `x[2]` the shade, 0 a pale junior to 1 a senior with dark bars, moving over about a minute;
`x[3]` the back, belly and anal fins raised, 0 to 1 (up while it shows itself to a rival, about half up in a dash).

## Rounds of looking

**Round 1** (`a_*.jpg`; first layout's stones). Worst: (1) every fish in the band of water above the heap, nobody in front of the stones; (2) still 53% of the time; (3) grazers nearly flat to the stone.
The cause of 1 was a fault, not a habit: `tanks.py`'s `Tank.room` gives the sand as heights above the tank's floor and `solids.py` takes a bed's heights as the world's, so an invisible bed lay 0.46 m too high and
shut the lower half of the tank. Worked round in `World.build()`. Everything counted before this was thrown away. Here too the settled stones came in.

**Round 2** (`b_*.jpg`). Fish at all heights, on the faces, at the foot, in the gaps: this is the look. Grazing now stands as the film's does: mouth 3 mm from the stone (middle), body at 54 degrees to the face (middle half
of them 44 to 64; the film 45 to 90). Under way they are tipped by more than 20 degrees 38% of the time (the keeper's second remark). Worst: (1) the clear water above the stones nearly empty, where the film has a loose
cloud of yellow and orange ones; (2) a tail tip up to 15 mm inside a stone for a few frames as a fish bends hard beside it (a real fin would fold); (3) an asked quarrel could wait 40 s for somebody to quarrel with.
Changed: the yellow, blue and orange ones' `loiter` weightier and less tied to their own level; an asked quarrel goes to the one with a junior nearest it.

The stillness: the movement stage read the film as still about 70% of the time, the keeper found the last clip far too quiet. These are at 49 to 53% and were left there.

**Round 3** (`c_*.jpg`; the shapes stage had let its heaps settle again: 47 and 49 stones). Three to five fish now hang in the clear water. A large one drives a smaller off its stone at 22.5 s (`c_compare_dart`). Worst: (1) the
film's upper crowd still thicker; (2) too many at the bed's foot, because every pebble offered as many places as a boulder; (3) a step cost 4.4 to 4.7 ms in the queue. Changed: places by the size of the stone (`places` in the scene).
A step fell to about 3.4 ms.

**Round 4** (`d_*.jpg`, and the first count): 85% within 10 cm of something where the notes expect 60 to 70% by rock. The yellow, blue and orange ones were grazing half their time.
Changed: their hunger's clock (`rise_s`) 16 or 24 to 36 or 48.

**Round 5** (`e_*.jpg`). About six fish a tank in open water. The turn on the spot (`e_compare_turn`) and the grazing (`e_compare_graze`) match the film's frame by frame. The numbers were frozen here.
