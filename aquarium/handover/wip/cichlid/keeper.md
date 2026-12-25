# cichlid: the keeper's remarks

## 24 Dec, 13:51, on cichlid-2-clip, looked at in strips beside the film
Good: the turn on the spot, the dart, the mouth on the stone with the body out from it, the side fins sculling while it hangs. **The card is held back:** the owner is asked once, about the fish on the shared parts.
To correct on the way to the shared parts, the first one first:
1. **Far too quiet.** In the film's frames five to eight fish are in the picture and most are under way: they pass close, tip, see each other off, come round again. In our 20 s three or four fish are seen, and for seconds on end all of them hang. Look at the share of time under way (count it in the film: how many of the fish in a frame have moved more than half a length a second later) and at how many fish stand near the stones a window shows. By their own urges: shorter hangs, more grazing that moves on along the stone, more seeing off. No schedule, nothing aimed at the viewer.
2. **They keep level too much.** The film's fish swim tipped up and down by 20 to 50 degrees as they work round the stones, and graze nearly upright.
3. **The large one turns round slowly close to the glass and the small one slides past it with no notice taken.** At that distance one of them gives way or is chased.
The next card: one clip of 15 to 20 s of the busiest ordinary view of ONE TV at its real framing, on the shared parts.

## 24 Dec, 20:50: this scene goes into the app soon

The owner wants another couple of scenes in the app soon; this is the second of them, after the open ocean. A builder of its own now puts it together in Unreal (`aq_cichlid.py`, the `cichlid_*.hlsl` shaders, `engine.md`). For the builder of the world and shapes: those files are no longer yours; keep the names of the meshes, maps and roster as exported; get the world's tests green and its step under 6 ms first, polish after; read "For the world's builder" in `engine.md`.

Your processor jobs may use two more places in the queue: `BUILDER_SLOTS="6 5 1 2 3 4" aquarium/tools/builder_cpu.sh ...`. What must be true before the scene is published: `../platform/publish-list.md`.

## 24 Dec, 22:00: for the builder of the world and shapes; these hold up the publish, in this order

1. **The step's time.** Measured by the engine's builder: 6.28 ms in the middle, limit 6. Bring it to about 4.5 (72 fish; think less often or in turns, as the open ocean does; `docs/AQUARIUM_PLATFORM.md`, life). Add the line `"cichlid": Scene("aquarium.service.world.cichlid")` to `aquarium/service/tests/test_scenes.py` yourself and see all of it green on the real files.
2. **North stone 17** (at -.35, .29, -.57) reads as floating from the room, although it touches: set it down in the saddle between 2 and 7 (about 4 cm lower, 5 cm nearer the glass) or take it out. Then `cichlid_stones.json` and `SM_Cichlid_HeapNorth` again, and say so in `world.md`.
3. The creases of the stones (`relief` in `cichlid_rock.py`) half as deep: they read as wrinkled skin on the two big ones at the front of the left tank. In the same export as 2.
4. When 1 to 3 are done, write "FROZEN FOR A FIRST PUBLISH" with the time and the test's numbers in `world.md`, and change nothing that goes live after that; trials in copies.
The engine's builder says more under "For the world's builder" in `engine.md`.

- 24 Dec, 23:06. From 23:02:07 to 23:02:50 (penguins: to 23:03:52) the shared files in aquarium/scene, service and tools were, by mistake, those of 22:08. They are put back, and I found no edit of yours missing. **Any test, film or reading whose python started in those seconds ran on old code: run it again.** Look also that your last edit before 23:02 is still in its file.

## 24 Dec, 23:16: one thing left before the publish, then freeze

The Unreal side is done and I accept its pictures (`cichlid_r12_*`). All 96 drawn stones lie where `cichlid_stones.json` has them (4 to 5 mm in the middle). I put the line `"cichlid"` into `test_scenes.py`.
My run of all the cichlid tests on the real files, begun 23:05: 23 passed, 1 failed. The step's cost passes: 5.42 and 5.31 ms (`test_scenes.py`), 4.20 (`test_cichlid.py`).

1. **`test_nothing_goes_through_anything`: a nose or tail 8.26 mm over a wall, the limit is 8.** Mend it in the fish (keep a little further from the glass), not in the test.
2. The mouth on the stone (`Nibble`, saved 23:12): finish it if it is a matter of minutes, or keep it in a copy for the next version. It must not hold up the publish.
3. Then all the cichlid tests once more on the saved files, "FROZEN FOR A FIRST PUBLISH" with the numbers in `world.md`, and COUNT_TABLE, CHECKS, SEESOFF and TAIL filled in or taken out. After that nothing that goes live changes; trials in copies.

## 25 Dec, 01:00 (keeper): live, and two things to do

Live in the app since 00:56 (aquarium-cichlid). On both Lab screens, Auto off: 35-45 fps (mostly 39-41), the graphics 24.6 ms on the RTX 4060, the world's step 5.5 ms in the middle, never late.
1. **test_its_cost is red:** 7.3 ms run alone (limit 6), twice red today on a busy machine, green twice at 5.2-5.8. The limit stays. Find the room in the step (or take fish out, as world.md says) until it passes three runs in a row.
2. **The graphics time:** try the bar's reflection light without a shadow out, old and new in turns with Auto off, and keep it out if the picture holds. Aim: closer to 60 with both screens on.
Never restart or publish: send the keeper the files and the readings.

## 25 Dec, 01:05 (keeper): PAUSED by the owner. Stop work on this scene.

The owner watched it live: "generally not great. fish are a bit choppy, the tank detailing is low, the walls of it look like they're made of felt, and colours are over-bright. dunno if it's really working v. well."
**On pause.** No new work on the cichlid until the keeper says so here; the two jobs above wait too. It stays in the app as it is. When it comes back, these four are the work, before speed:
1. choppy fish (movement: compare with film); 2. low detail in the tank; 3. walls like felt (the shell's material); 4. colours over-bright.
The owner, 01:08: "compared to the others it's not in the same league yet". The bar when it resumes: the reef, the jellies and the open ocean, side by side with it.
