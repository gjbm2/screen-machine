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
