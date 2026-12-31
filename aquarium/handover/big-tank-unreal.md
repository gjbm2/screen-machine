# The big tank in Unreal: where it stands (24 Dec 2026, 01:52)

One manta, life size, in its own level: import, materials, level and a first still have run, and the still is sound. Since then the manta's shape, skin,
tail and material inputs have changed, and the sharks and the turtle are ready: all of that is "Round two" below, prepared and dry-run, none of it run in
Unreal. No job is running or queued.

## Files (repo)
- `aquarium/tools/bigtank_export.py`: writes `<workspace>/assets/big-tank/` (3 .glb, 4 manta/grain .png, sky .hdr, `bigtank.json`). Steps `manta` (60 s of work, mostly the 4096 maps) `set` `spec`; run through `bigtank_cpu.sh`. Run `manta spec` again after any change to `bigtank_manta.py` or its skin, `spec` alone for the pose.
- `aquarium/tools/bigtank_move_check.py`: `move` runs the .hlsl itself (as C++) beside `M.stroke()`; `compile` gives all six shaders to dxc.
- `aquarium/tools/bigtank_still.py`: the driver, steps `bring,materials,level,still`, and `live`. Copies only the big tank's files into the project; never starts or stops the session; refuses one not on adapter 1; ends with `leave()`.
- `aquarium/unreal/Python/aq_bigtank.py`; `aquarium/unreal/Shaders/bigtank*.hlsl` (shared water, manta_move, manta_skin, ground, water, surface, lamp).
- Scratch, helpful only: `/tmp/claude-1000/s/509632751876/scratchpad/unreal/` `dry2.py` (runs aq_bigtank against a stand-in `unreal`, the importer stubbed; the older `dry.py` is the manta alone), `readback.py` (checks the .glb files), `run.sh`, `bring.log`.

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

## Round two: the manta again, the sharks, the turtle (prepared 24 Dec 01:00; nothing of it has run in Unreal)

Everything below is written and dry-run (scratch `unreal/dry2.py`: a stand-in engine, every wire's name checked against the shaders' own input lists, the
instance floats each one reads printed). What it cannot show: the import, the compile in the engine, the look.

**What changed in `aq_bigtank.py`:**
- `bring(only)`: `manta` (the set and the shared maps with it), `sandtiger`, `blacktip`, `turtle`; nothing named = all. Only what has changed is imported
  (`<workspace>/unreal/imported.json`). After each: whole-precision coordinates, and a log line of what the mesh kept (triangles, Nanite, coordinate sets,
  vertex colours). The turtle must say 3 coordinate sets; fewer, or no vertex colours on any of them, logs `FAILED big tank: ...`.
- `materials(only)`: also `sandtiger`, `blacktip` (`shark()`, wired as `big-tank-sharks.md` has it), `turtle` (`turtle()`, as `big-tank-turtle.md` section 6;
  `HasK` 1 in `M_BigTankTurtle` since the plug-in sends `k`), and `show`
  (`M_BigTankShow`: what a mesh kept through the import, as colours; built only when named).
- `level(screen, pose, show)`: the pose names the animal: `sweep belly raised curled` (manta), `sandtiger_side sandtiger_turn blacktip_side blacktip_turn`,
  `turtle_beat turtle_turn turtle_along`; `+` joins several in one picture. A wrong name changes nothing. `show`: the animals wear `M_BigTankShow`.
- `bigtank_export.spec`: new pose `curled` (the whole manta 5.5 m back, banked back to the room, tail k 0.5 right 0.3 up); `raised` is now in the middle of
  the south TV's picture (the eye stands between the two TVs, not in front of this one: the first `raised` was half out of the picture, never rendered).
- `bigtank_still`: `--only` goes to `bring` too; `--pose` takes all of the above; `--show`.

**Run so far (24 Dec, 01:00 to 01:06; the session was free, each step its own hold, every one ended on the reef's level):**

| hold | held | result |
|---|---|---|
| `bring --only manta` | 29 s | mesh and five maps in: 276,916 Nanite triangles, 2 coordinate sets, vertex colours |
| `materials --only manta,sand,rock` | 52 s | built, nothing failed to compile |
| still `belly` (`bigtank_belly`) | 19 s | sound: the film's shape exactly (short rolled head fins, gills, spots, pelvic fins). Against the film's `skin/belly_reef_r3.png` (scratch `unreal/cmp_belly.png`): belly 1.2 times as bright, wing 1.8, water 1.5, sand 1.65 (round one: 1.25, -, 2 to 2.5, 3); a little more teal; the fine scratches softer |
| still `raised` (`bigtank_raised`) | 12 s | sound: head on, in the middle, wings high in a smooth curve, no tears, nothing cut off: Nanite copes with the wings moved far |
| still `curled` (`bigtank_curled`) | 14 s | sound: the tail in one smooth arc from its root, not cut short (limit 173 cm). The far wing tip leaves the top of the picture |
| `bring --only sandtiger,blacktip` | 59 s | both in: 336,674 and 331,814 Nanite triangles, 2 coordinate sets, vertex colours; 100 cm long, origin 38 cm from the snout |
| `materials --only sandtiger,blacktip` | 26 s | built, nothing failed to compile |
| still `sandtiger_turn` (`bigtank_sandtiger_turn`) | 16 s | **two faults, stopped here.** Sound: shape, the bend of the turn, every fin on both sides, gills, spots. Wrong: (1) a pale dashed line along the upper flank from the tail stalk to the eye, where the flank's band of the sheet meets the back's (scratch `unreal/sandtiger_zoom.png`; the sheet's gutters hold stretched streaks, pale above the flank band, and the samples at the seam fall into them); (2) the eye is a pale faceted blob, not dark |

Seen on the manta too, small, not stopped for: a pale dotted fringe (2 to 3 pixels) along the wings' rims where the dark back meets the pale belly, and as a
fine sawtooth on a wing seen edge on (scratch `unreal/curled_zoom.png`, `raised_zoom.png`). My guess, not tested: the rim is thinner than the step Nanite
keeps positions to, so the two sheets cross.

**The turtle (24 Dec, 01:08 to 01:12), all sound:**

| hold | held | result |
|---|---|---|
| `bring --only turtle` | 25 s | 199,012 Nanite triangles, **3 coordinate sets, vertex colours kept**; 1.39 m long, 1.51 m across |
| `materials --only show` | 8 s | built |
| still `turtle_beat --show` (`bigtank_turtle_kept`) | 14 s | the import kept what the stroke reads: red differs by part (shell none, flippers a little, head more), blue switches between upper and under faces |
| `materials --only turtle` | 21 s | built, nothing failed to compile. `HasK` is 1 in the material (the plug-in sends `k` now); there is no separate instance any more |
| still `turtle_beat` | 27 s | sound: flippers down in the beat, dark ringed eye, scutes with a wet gloss, scaled flippers, no seams |
| still `turtle_turn` | 17 s | sound: head on, one front flipper curled in, the other out |
| still `turtle_along` | 14 s | sound: belly to the room, the near flipper folded back along the shell, the head looking to the room (`k` works) |

**The manta's rim, one try (01:12), no cure:** Nanite's position step on `SM_BigTankManta` set to 2^-7 cm, `raised` taken again (`bigtank_raised_fine`,
22 s): the sawtooth on the wing's edge is the same (scratch `unreal/fine_cmp.png`). So it is not the position step. The mesh is back on Nanite's own
step (4 s hold) and the trial is out of the code. Next guess, not run: Nanite thins the rim to about a pixel of error at the render's own size (60 % of
the picture), and the teeth are those triangles; the same still at `--percent 100` would say.

**Not yet run:** the sharks again after their sheet's gutters and eye are mended (re-import, `turn` and `side` of both kinds). Pictures: `<workspace>/renders/unreal/<name>/0000.png`;
the three good manta stills are also in `C:\Users\Greg\Pictures\Big tank\` as `Unreal - ...png`.

**The holds, in order. One command a hold, one still a hold; the reef's lead schedules the session: none without the coordinator's word.**

    P="flock /tmp/aquarium-unreal.lock nice -n 10 $HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.bigtank_still"

| # | command | about | it should show |
|---|---|---|---|
| 1 | `$P --steps bring --only manta` | 100 s | log: `manta has ... 2 coordinate sets, vertex colours True`. One mesh (new head fins, skin), three 4096 maps, grain, sky |
| 2 | `$P --steps materials --only manta,sand,rock` | 60 s | no `FAILED`, no compile error in the session's log. The manta's new inputs (bend, held, tail), the darker sand and rock |
| 3 | `$P --steps level,still --name bigtank_manta2` | 25 s | the light: beside the film's `p8.png` as scratch `unreal/cmp1.png` was made. Water and sand no longer 2 to 3 times the film's; the short head fins |
| 4 | `$P --steps level,still --screen belly --pose belly --name bigtank_belly` | 25 s | the underside against the processor's `h_reef.png` |
| 5 | `$P --steps level,still --pose raised --name bigtank_raised` | 25 s | head on, wings at the top of a stroke, in the middle of the picture: the stroke in the engine, and Nanite with the wings moved far |
| 6 | `$P --steps level,still --pose curled --name bigtank_curled` | 25 s | the tail in one smooth curl towards the glass and down, not straight and not cut short (the movement limit is 173 cm) |
| 7 | `$P --steps bring --only sandtiger,blacktip` | 100 s | two log lines, each 2 coordinate sets, vertex colours True |
| 8 | `$P --steps materials --only sandtiger,blacktip` | 50 s | no `FAILED` |
| 9 | `$P --steps level,still --pose sandtiger_side --name bigtank_sandtiger_side` | 25 s | the flank at 0.7 m, larger than the picture: skin, gills, eye. A black or missing fin or tooth: `two_sided=True` in `shark()` first |
| 10 | `$P --steps level,still --pose sandtiger_turn --name bigtank_sandtiger_turn` | 25 s | the whole body bent in a turn, 1.6 m back |
| 11 | `$P --steps level,still --pose blacktip_side --name bigtank_blacktip_side` | 25 s | as 9 |
| 12 | `$P --steps level,still --pose blacktip_turn --name bigtank_blacktip_turn` | 25 s | as 10 |
| 13 | `$P --steps bring --only turtle` | 80 s | log: `turtle has ... 3 coordinate sets, vertex colours True`. Anything else: stop, the flippers cannot move (`big-tank-turtle.md` section 8 has the way round) |
| 14 | `$P --steps materials --only turtle,show` | 30 s | no `FAILED` |
| 15 | `$P --steps level,still --pose turtle_beat --show --name bigtank_turtle_kept` | 25 s | colours, not the animal: red by part (shell none, flippers a little, head more, eyes full), blue on or off by face. One flat red or one flat blue over all of it: the importer dropped the colour's alpha or the third set |
| 16 | `$P --steps level,still --pose turtle_beat --name bigtank_turtle_beat` | 25 s | the turtle mid beat, 2.4 m back |
| 17 | `$P --steps level,still --pose turtle_turn --name bigtank_turtle_turn` | 25 s | turning, its head looking into the turn (this is `k`) |
| 18 | `$P --steps level,still --pose turtle_along --name bigtank_turtle_along` | 25 s | along the glass at 0.8 m with the near flipper folded |

About 13 minutes of lock in all: the manta 4.5, the sharks 4, the turtle 4. The times for `bring` and `materials` are from the first round (162 s for
3 meshes and 9 maps; 118 s for 6 materials); the stills' from the first still (25 s). Every run ends with `leave()`: the reef's level open, loaded, not saved.
Pictures land in `<workspace>/renders/unreal/<name>/0000.png`.

Before hold 1, no lock: nothing. `bigtank_export manta spec` ran at 00:48 and `spec` again at 00:58 for the two poses (`bigtank.json`: movement limit 173 cm, four poses). Run `spec` again (seconds) after
any change to a pose; `manta spec` (about 5 minutes on the shared slot) after a change to `bigtank_manta.py` or its skin.

**The import record:** the first run of the dry run (00:50) went through the real importer's code and marked five changed files as brought in
`<workspace>/unreal/imported.json` (the manta's three maps, the grain, the sky). I took those five entries out at once (nothing else in the file was
touched), so hold 1 imports them. `dry2.py` now stubs the importer and points its record at scratch.

Unknown still: whether Nanite copes with a 173 cm movement limit (`raised`, `curled`); whether the importer keeps the turtle's third coordinate set and
its colour's alpha (holds 13 and 15 say); the sharks' face winding in the engine; which way the relief stands on sharks and turtle; Lumen on the rock;
the beams' look in motion. The live plug-in must send floats 12 to 17 (`k`) before the manta's tail bends and before the turtle's `HasK` may be 1.

## Ready to run live (24 Dec, 01:21 to 01:26; all holds ended on the reef's level)

What the plug-in needs (`SMSubsystem.cpp`, `MakeSpecies`; read, not changed): a species' mesh at its row's `mesh` path, `<mesh>_v1` to `_v7` if they
exist, each drawn with the mesh's OWN material slots; a warning when a slot's material may move a point less far than the row's `wpo_cm`.

- **`aq_bigtank.live(need)`** / `bigtank_still --steps live` (one hold, 14 to 31 s): sets slot 0 of every animal's mesh asset to its material and saves
  it, logs each material's limit against the row's `wpo_cm` (read from `aquarium/scene/big-tank.json`), then saves the level with no animals.
  Run 01:25: manta 173 of 173, oceanic 173 of 173, sand tiger 79 of 79, blacktip 49 of 49, turtle 89 of 89 cm. The plug-in compares them as they are
  (no scaling) and warns only below, so none warns. Each mesh has one slot.
- **The saved level is the live one**: sand, rock, surface, water, fog, `tank lamps`, `tank ambient`, the post volume and the south TV's camera; 9 actors,
  no animal. `level(screen, "none")` builds it. The camera stays: the reef's live level has one too, the plug-in makes its own views and only clears
  pawns, and `still()` needs it. Every `bigtank_still` run with a `level` step now ends by saving this empty level again, so stills still work and
  what is on disk between holds is always the live level.
- **What the plug-in does to this level at run time** (`SMParams.cpp`): it takes the first DirectionalLight (`tank lamps`), SkyLight (`tank ambient`),
  fog and post volume. If the service sends `sun.intensity/color/dir/shafts`, `sky.intensity/color`, `fog.sigma/g/albedo` or `exposure.bias` with the
  reef's values, they replace this level's own (lamps pi x 2.0 x gain, ambient 0.55, beams 0.3): the big tank's scene should send none, or its own.
  It moves the fog's start to the nearest glass, which is right here too. The big tank's materials read no parameter collection, so `mpc.*`, surge and
  drift do nothing to it (the plug-in still loads `/Game/Aquarium/MPC_Aquarium`, which exists).
- **The oceanic manta is variant 1**: `bigtank_export oceanic` (133 s) writes `SM_BigTankManta_v1.glb` and `bigtank_manta_oceanic_{colour,normal,surf}.png`;
  `spec` lists them under `looks`; `bring --only manta` imports them (64 s hold: 276,916 Nanite triangles, 2 sets, colours); `materials --only manta`
  makes `MI_BigTankMantaOceanic` (the same shader, its own three maps; 28 s). Pose `oceanic_<manta pose>`. Still `oceanic_belly`: sound (dark rear
  margin, black mouth and head fins, its own spots). Same span and stroke as the reef kind.
- **Units, at instance scale 1.0**: manta 1 m of SPAN (both kinds; the scene's `length` is body length, so scale = length x 1.89: 3.005 and 2.40);
  sharks 1 m of length, snout to tail tip (2.3, 1.4); turtle 1 m of shell (1.39 m long, 1.51 m across the flippers).
- Not done, not asked: nothing has been run with `-game` or through the service; the sharks were re-imported at 01:27 (next section).

## The sharks again, and the manta's rim (24 Dec, 01:27 to 01:51; all holds ended on the reef's level)

- **Sharks re-imported after the mended export** (commit ccf279f29): `bring --only sandtiger,blacktip` (173 s hold: the sand tiger's maps are 4096 now;
  bring one kind a hold next time), `materials --only sandtiger,blacktip` (68 s; both built, nothing failed over `ddx`). Four stills, each looked at:
  `sandtiger_turn` (as `bigtank_sandtiger_turn2`, the faulty one kept beside it), `sandtiger_side`, `blacktip_side`, `blacktip_turn`. All sound: no
  dashes where the sheet's bands join (the faint smooth line along the flank is the painted lateral line), the sand tiger's eye pale with a pinprick
  pupil, the blacktip's ringed with an upright slit, teeth showing. `aq_bigtank.py` needed no change.
- **The manta's skin reads its sheet with the sharks' rule** (`bigtank_manta_skin.hlsl`: `SampleGrad`, the screen's own steps unless over four times
  what unbroken skin makes; new input `Span`, the instance's scale through a vertex interpolator; new number `BT_SHEET`, 1.0, from `bigtank_export
  spec`). Built, and `raised` and `curled` taken again: **no visible change**. Pale specks counted round the animal: curled 741 before, 730 after;
  raised 2,394 and 2,214. The rule is kept (it is right in principle and costs nothing); it was not the rim's fault.
- **What the rim's fault is:** regular pale teeth, 6 to 7 points apart and 2 to 3 deep, cut into the dark back along the wing's edge: the pale belly
  showing past the back's edge. **At `--percent 100` they are gone** (`bigtank_raised_100`), so they come from drawing at 60 % of the picture's size
  and scaling up, not from the maps, the sampler or Nanite's position step. Whether live shows them depends on the size the service draws at.
- **The turtle's shader is unchanged**: `turtle_beat` and `turtle_along` at full size show no one-point line at the shell's rim, the neck or the
  flippers' roots. It still reads its sheet with plain `Sample`.
- `live` run again after the sharks' re-import (01:50, 43 s): every mesh still wears its material, the level saved empty at 01:50:47.
- The build session was slow from about 01:34 (load average 15; one still's hold took 176 s where 40 to 70 is usual).

## What the manta's material reads from the record (instance floats, now/before pairs)
0-1 phase (turns, 0 = top of stroke); 2-3 amp, where 1 = 1.3 times the full stroke (`Full`); 4-5 bend, how much more the left wing beats than the right (1 = 0.3 of a stroke); 8-9 held, 0 beating to 1 gliding (the record's `pamp`); 12-13 and 14-15 the towed tail's curve to the animal's right and upwards, 1 = 3 rad a body length (the record's `k`). 6-7 and 16-17 unused.
Scale = span in metres. The origin is the point the behaviour turns it about, not the middle.
**The tail (24 Dec):** one arc from its root. The world fits it to the way the root came (`Manta._towed`), the films draw it with `bigtank_manta.tail()` and the shader repeats that; `bigtank_move_check` has them 0.4 mm apart at worst. The movement limit is now the tail's, 173 cm on the 3 m manta (it was the wing's 115). The Unreal copy is the old shader until `materials --only manta` runs again, after `bigtank_export manta spec`.

## Agreed with the reef's lead (through the coordinator)
- Reef layout needs the session 20 to 25 min from about 23:15. Short holds, release between commands, never leave Content half written, unload at the end, textures 4096 at most.
- Publishing mirrors all of Content, so these assets would be copied to the live slot (not loaded there).
