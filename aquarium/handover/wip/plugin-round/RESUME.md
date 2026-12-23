# The plug-in round: Breeze and the bending bodies, together (23 Dec, 23:40; plug-in round builder)

Takes the place of the patches in `../breeze/` and `../swimming/bending.patch`: don't apply those as well. Nothing here is in the running code. **Run it only when the lead says so.**

## Files
| File | What |
|---|---|
| `unreal.patch` | plug-in (C++ and `SMSea.usf`), `fish_move.hlsl`, `surface.hlsl`, `aq_fish.py`, the fish in `aq_materials.py` |
| `world.patch` | the record's `k`, the snapper's wander, the swell from the breeze to the world (`runner.py`), Auto's rhythm, `day_stills --breeze`, tests, notes |
| `setting.patch` | "Breeze" and "Breeze changes by itself" on the Room page. The lead's, after the publish: it hot-loads into live sessions |
| `round.py` | the round in Unreal, one lock hold; read its head. `--check` before, `--from <step>`, `--undo` |
| `shadercheck.py`, `newreef.py`, `wind.py`, `real.py` | the offline checks (they expect a tree with the patches in a `tree/` folder and the new reef in `scene_new/` beside them) |

They were made on HEAD 3b444094a, with the working tree's `aquarium/unreal` and `unreal_run.py` of 23:13 and the anemones' `hook.py` in. The hooks have to be in the live tree first.

## If a patch no longer fits
`patch -p1 --dry-run -i <patch>` names the hunk. Both change few lines; put the hunk in by hand in a copy, and make the patch again there with `git diff`.

## Compile
In a copy of the tree with the patches in: `python -m aquarium.tools.unreal_build --project AquariumDev --jobs 2`. It writes only to AquariumDev; the shared session and project are not touched.
Its DLL stays there, and `round.py` copies it into the shared project (as `publish` does), so nothing compiles under the lock. Watch Windows' memory: the compiler takes 2.4 GB.

## Found on the way
- The big tank wrote `speed`, which the new record does not have; and its manta reads floats 12-17 as left wing, right wing, gliding, which would have become 0 and stopped its wings. `world.patch` sends 1, 1 and gliding.
- `SMSeaSample.ush` is left alone on purpose: every reef material includes it, and a change would compile them all again.
