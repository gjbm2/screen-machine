# The big tank in Unreal: where it stands (23 Dec 2026, 23:01)

One manta, life size, in its own level. Files are finished; the import has run; materials, level and still have NOT. Nothing is committed. No job is running.

## Files (repo, all new, uncommitted)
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

## Next, each its own lock hold (if no session is up: let go, try later)
    P="flock /tmp/aquarium-unreal.lock nice -n 10 $HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.bigtank_still"
    $P --steps materials                                       # DID NOT COMPILE = fix, `--only manta` etc.
    $P --steps level,still --name bigtank_manta1 --size 1920x1080
Still: `<workspace>/renders/unreal/bigtank_manta1/`. Compare with `/tmp/claude-1000/s/509632751876/scratchpad/p8.png` (processor still), fix the worst fault once.
Unknown until then: exposure (`LAMPS` 2.3, `AROUND` 0.55 in aq_bigtank.py are guesses), beams, fog, Nanite with a 115 cm movement limit, Lumen, skin gloss.

## What the manta's material reads from the record (instance floats, now/before pairs)
0-1 phase (turns, 0 = top of stroke); 2-3 amp, where 1 = 1.3 times the full stroke (`Full`); 12-13 left and 14-15 right wing's share, 0..1; 16-17 held, 0 beating to 1 gliding. 4-11 unused. 12-17 are the plug-in's coming `k`: until it is built only stills set them. Encode: top = max(left, right); amp = top / 1.3, left / top, right / top.
Scale = span in metres. The origin is the point the behaviour turns it about, not the middle. The tail's trailing bend (`Manta.body`) is not in the shader.

## Agreed with the reef's lead (through the coordinator)
- Reef layout needs the session 20 to 25 min from about 23:15. Short holds, release between commands, never leave Content half written, unload at the end, textures 4096 at most.
- Publishing mirrors all of Content, so these assets would be copied to the live slot (not loaded there).
