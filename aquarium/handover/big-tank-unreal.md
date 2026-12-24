# The big tank in Unreal: where it stands (24 Dec 2026, 00:10)

One manta, life size, in its own level. Import, materials, level and a first still have all run; the still is sound and its light needs one correction, which is
written but not run (see "Since the reload"). Nothing of this is committed by the helper (the coordinator commits). No job is running or queued.

## Files (repo)
- `aquarium/tools/bigtank_export.py`: writes `<workspace>/assets/big-tank/` (3 .glb, 4 manta/grain .png, sky .hdr, `bigtank.json`). Steps `manta` (60 s of work, mostly the 4096 maps) `set` `spec`; run through `bigtank_cpu.sh`. Run `manta spec` again after any change to `bigtank_manta.py` or its skin, `spec` alone for the pose.
- `aquarium/tools/bigtank_move_check.py`: `move` runs the .hlsl itself (as C++) beside `M.stroke()`; `compile` gives all six shaders to dxc.
- `aquarium/tools/bigtank_still.py`: the driver, steps `bring,materials,level,still`. Copies only the big tank's files into the project; never starts or stops the session; refuses one not on adapter 1; ends with `leave()`.
- `aquarium/unreal/Python/aq_bigtank.py`; `aquarium/unreal/Shaders/bigtank*.hlsl` (shared water, manta_move, manta_skin, ground, water, surface, lamp).
- Scratch, helpful only: `/tmp/claude-1000/s/509632751876/scratchpad/unreal/` `dry.py` (runs aq_bigtank against a stand-in `unreal`; needs `U=<that folder>`), `readback.py` (checks the .glb files), `run.sh`, `bring.log`.

## Checked without Unreal
- Stroke, 60 poses x 14,774 points, 3 m manta: worst 0.34 mm from the Python; normals 99 % within 0.22 degrees (worst 1.4).
- dxc (ps_6_6, stand-ins for the engine's parts): all six compile. Dry run: every wire matches; `level()` refuses if another level is open.
- Meshes read back: normals and winding sound; sand at the glass within 0.13 m of the floor (-1.665).

## Run in Unreal
- `bring`, 22:51 to 22:54, lock held 162 s: manta 276,932 Nanite triangles, 2 UV sets, X -83.6..30.2, Y -50..50 cm (nose +X, 1 m wide).
- In `Content/Aquarium/BigTank/`: SM_BigTankManta, Sand, Rock; T_BigTankMantaColour, Normal, Surf, Grain, Sand, SandNormal, Rock, RockNormal, Sky. No M_, no L_, no level, no Seq.
- Session left on `/Engine/Maps/Entry`, as found. The `materials` job was still waiting for the lock at 23:00 and was cancelled there.

## Since the reload (23 Dec, from 23:08)
- The reef's lead (23:09): queue on the lock as usual; never build the reef's materials, never change or save the reef's level; `aq_materials.py`, `aq_level.py`,
  `unreal_run.py` have its uncommitted changes: do not edit them. Checked: `materials()` builds only the six `M_BigTank*` / `L_BigTankLamp` through `aq_lib.Graph`
  and calls nothing in `aq_materials`; `level()` saves only the big tank's own level.
- `leave()` now puts `aq_lib.MAT`, `aq_level.MAT` and `aq_import.TEX` back (this module points them at the big tank's folder while it runs).
- 23:12: `bigtank_export manta spec` run again for the new head fins (206 s on the shared slot). The meshes and maps in Unreal are the OLD ones until `bring` runs again.

- 23:38:58 to 23:40:57: `--steps materials`, lock held 118 s (after waiting 31 min behind the reef). All six built. The log's one "Failed to compile
  M_BigTankWater ... Volume materials must use an Additive blend mode" is from the moment of creation (domain set before blend mode); the order is now swapped
  in `water()`. So `/Game/Aquarium/BigTank/` now also has M_BigTankManta, Sand, Rock, Water, Surface and L_BigTankLamp. Still no level and no Seq.
- 23:41 (coordinator, from the reef's lead: the owner is waiting on the reef): stay off the lock 12 minutes after each of my holds; one still a hold.
  My queued `bring` was cancelled before it took the lock.

- 23:44 (coordinator): do not take the lock until it says "lock is yours", or until 00:11 if nothing comes (30 min after my last hold). No renders or heavy
  processor work meanwhile: the live reef is short of frames.
- Prepared offline meanwhile: `bigtank.json` has `poses` (`sweep` as before; `belly` = the processor's own belly still, with the camera `belly`; `raised` = head
  on through the south TV, wings at the top of an ordinary stroke, phase 0.15). `level(screen, pose)`, `bigtank_still --pose`. Dry run clean for all three.

- **00:02:24 to 00:02:49 (24 Dec): the first still, one hold of 25 s** (`level` 5 s, the picture 16 s). `<workspace>/renders/unreal/bigtank_manta1/0000.png`;
  beside the film's: scratch `unreal/cmp1.png`. Sound: right way round, life size through the south TV, belly, gills, spots, pelvic fins and tail as in the film;
  the belly is 1.25 times the film's brightness; no gloss or Nanite faults (but this pose glides: the wings barely move). Faults: the water reads 2 to 2.5 times
  the film's, the sand 3 times, and the rock wall at the back stands out; the head fins are the OLD long ones (no `bring` since the re-export).
- Prepared for that, NOT yet run: `LAMPS` 2.3 to 2.0, new `BEAMS` 0.3 (the lamps' scattering in the water was 1.0 and by my sums added as much as the water's
  own light), sand and rock tints about halved in `bigtank_export.spec` (`bigtank.json` rewritten). The tints are baked into the two materials: rebuild them.
- `leave()` now always ends on the reef's level (loaded, never saved): its lead's condition for the shared session.
- Every hold needs the coordinator's word first (the reef's lead schedules the session; the owner is waiting on the reef). Nothing of mine is queued.

## Next, each its own lock hold (one still a hold)
    P="flock /tmp/aquarium-unreal.lock nice -n 10 $HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.bigtank_still"
    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export manta spec   # FIRST, no lock: bigtank_manta.py and its skin changed again at 00:02-00:04,
                                                                                  # after my export of 23:08 (206 s on the shared slot)
    $P --steps bring                                                              # the new head fins and skin (first time 162 s for everything; now 1 mesh, 4 maps)
    $P --steps materials --only sand,rock                                         # the darker tints
    $P --steps level,still --name bigtank_manta2                                  # judge the light again beside the film's p8.png (scratch `unreal/cmp1.png` is how)
    $P --steps level,still --screen belly --pose belly --name bigtank_belly      # beside the processor's h_reef.png
    $P --steps level,still --pose raised --name bigtank_raised                    # the stroke in the engine, and Nanite with the wings moved far
Unknown still: whether Nanite copes with the 115 cm movement limit when the wings really move (`raised`), Lumen on the rock, the beams' look in motion.

## What the manta's material reads from the record (instance floats, now/before pairs)
0-1 phase (turns, 0 = top of stroke); 2-3 amp, where 1 = 1.3 times the full stroke (`Full`); 4-5 bend, how much more the left wing beats than the right (1 = 0.3 of a stroke); 8-9 held, 0 beating to 1 gliding (the record's `pamp`); 12-13 and 14-15 the towed tail's curve to the animal's right and upwards, 1 = 3 rad a body length (the record's `k`). 6-7 and 16-17 unused.
Scale = span in metres. The origin is the point the behaviour turns it about, not the middle.
**The tail (24 Dec):** one arc from its root. The world fits it to the way the root came (`Manta._towed`), the films draw it with `bigtank_manta.tail()` and the shader repeats that; `bigtank_move_check` has them 0.4 mm apart at worst. The movement limit is now the tail's, 173 cm on the 3 m manta (it was the wing's 115). The Unreal copy is the old shader until `materials --only manta` runs again, after `bigtank_export manta spec`.

## Agreed with the reef's lead (through the coordinator)
- Reef layout needs the session 20 to 25 min from about 23:15. Short holds, release between commands, never leave Content half written, unload at the end, textures 4096 at most.
- Publishing mirrors all of Content, so these assets would be copied to the live slot (not loaded there).
