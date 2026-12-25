# cichlid, Run 2, stage "world" (24 Dec, begun 13:49)

**FROZEN FOR A FIRST PUBLISH, 25 Dec, 00:55.** The world (`cichlid.py`, sha1 `aee830d3`), `cichlid.json` (`d03f899a`) and `cichlid_stones.json` (`0c92d66c`). On exactly these files `test_cichlid.py` 16 of 16, the ten minutes included, and
`test_scenes.py -k cichlid` 8 of 8. A step with its message 5.81 and 5.20 ms in the middle (limit 6). **It is close:** the same fish read 7.56 ms at 22:35 and 6.78 ms at 00:15, on a busier machine, and failed then. If it fails again, run it again before changing anything;
if it must have room, take fish out. The meshes are those of 22:38, stone 17 in its saddle and the creases half as deep.

Finished 24 Dec, late evening, after six rounds. Two tanks, 32 mbuna in each, living by their own habits on the shared parts (`docs/AQUARIUM_PLATFORM.md`): `fins.py` bodies on one `swim.Pieces` and one `swim.Swim`, `life.py` urges, `solids.py` stones and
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

**Round 5** (`e_*.jpg`). About six fish a tank in open water. The turn on the spot (`e_compare_turn`) and the grazing (`e_compare_graze`) match the film's frame by frame.

**Round 6, the last** (`f_*.jpg`; the keeper's first remark: far too quiet). The film was counted again as he asked: frames one second apart laid on each other with the camera's drift taken out, at six places from 0:03 to 0:32.
By eye about two fish in three have moved more than half their length, and nearly all in open water; "still 70%" was read off the few large ones near the camera. By the same measure round 5 stood at 28%.
Changed: a habit of this scene's own, `Wander` (`patrol` and `mill`: on from place to place in curves, taking up the next before it has reached the last), short hangs, hunger slower again for the yellow, blue and orange ones, more fish.
Now 54 to 59% in the takes looked at. Beside the film (`f_compare_whole`) the crowd in the clear water and among the stones is near the film's; ours are smaller in the picture, because the tank is life size.
Grazing and the turn on the spot still match frame by frame (`f_compare_graze`, `f_compare_turn`). Worst left: a dash is softer than the film's (`f_compare_dart`): it glides about two lengths in half a second where the film's goes 1.3 in a fifth and stops dead.

- **How many.** 36 a tank cost 6.8 ms a step with its message, over the 6 allowed. Two cures: all six kinds are packed into records in one go (`write`), and 32 a tank.
- **Thinking less often was tried and does not pay:** cruising and hanging fish at four thoughts a second in place of eight, run turn about with the old, 4.29 ms against 3.79. Taken out.
- **The mouth on the stone.** Each stone is one ellipsoid to the fish; it is now laid on the skin they can reach (`cichlid_rock fit`: off it by 6 mm on average before, 3.7 now, on the 20 largest). And they press in more, land nearer and swing a little less
  (`graze`: into, reach, swing): the mouth was over 8 mm off in 26 looks of 100, now about 14. A habit that held the spot at every look made no difference and was taken out.
- **Off the glass.** The tip of a tail in full swing went 5 to 10 mm over a wall once or twice in ten minutes; a stiffer touch did not cure it, for the swing is the fish's own shape. They now steer by walls 2 cm inside the true ones (`off_walls_m`): 4.8 mm.
- **North stone 17** looked from the room as if it floated (`engine.md`). It has been laid again in the saddle (`cichlid_rock reseat`), and the count, the tests and the film below are on the stones as they are now.
- **A fault in `cichlid_draw.py`, mended:** the grey backdrop was kept by the sketch's code alone, so films since the heaps settled had an old heap showing behind the real one. The rounds' sheets above have it too; the fish in them are right.

## What each TV sees in an hour

COUNT_TABLE

## Checks

On the frozen files, 25 Dec, 00:35 to 00:50, ten minutes of both tanks: a body's skin at most 5.2 mm into anything, the thin tip of a tail 13.7 mm, no body's middle in anything, a nose or tail 4.8 mm over a wall; the nearest two bodies .122 of their joint lengths;
fastest 7.2 lengths a second. Controls turn back on themselves in .040 of the steps; a hanging nose shivers by .23 mm at the middle, 1.27 at the 95th (a TV pixel is .43). In the dark 97% at rest. A step without its message 4.71 ms at the middle.

## What is still wrong

- The dash, as above.
- The film has a few more fish under way (about 65 in 100 by eye) than ours.
- They see each other off oftener than the study's fish (2.1 to 3.3 in ten minutes each): SEESOFF. Kept: "always squabbling". One dial, `lively`, scales it.
- The thin tip of a tail goes up to 14 mm into a stone for a few frames as a fish bends hard beside it; a real fin would fold.
- No mouth fights: the study has one about every 15 minutes in such a tank.

## Next

The engine's builder: bring `SM_Cichlid_HeapNorth` and `HeapSouth` again (stone 17, shallower creases), and make `moments` and `tape` again: 64 fish now, not 72. When the light is settled, put `LIGHT`'s values into the scene file's `shell` rows.
