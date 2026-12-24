# The fishing boat: where it stands (24 Dec 2026)

**The owner, 24 Dec 09:24, on `boat_clip2.mp4`: "Propellers cause more turbulence and churn underwater than this depicts. Otherwise, boat is fine".** So it goes into Unreal, with a new wash; hull, sea, ride, place and timing stay.
`churn.md`: what real footage shows, and the new wash. `unreal/PLAN.md`: the code, what is proven, the order of the round. **Nothing is in the working tree or the live reef**; the lead's go comes before anything is copied there.
Offline: `wash.py` (the shader's arithmetic, line for line), `wtest.py` (the wash alone, two minutes), then `sim.py`, `draw.py`, `film.py`. `G` = `/tmp/claude-1000/s/275215689325/scratchpad/boatgo` (a reboot clears it, see below): `tree2` the patched copy, `w` the offline pictures.

`S` = `/tmp/claude-1000/s/275215689325/scratchpad/boat2` (a reboot clears it; the scripts here are the copy that counts, the rest can be made again; the approved clip is in `S/../boat/`).

## Evening of 24 Dec, from 18:20 (the lead's word: carry on; the driver is healthy)
Patches refitted to the tree of 18:20 (World.warm, saved.py). Without an engine, done 18:45:
- **Fault 2 (dark blocky patch over the stern)**: its double was looked for in steps of 10 to 15 cm, but keel and rudder are 6 to 9 cm thick, so it was hit or miss. They are plates met exactly now, the body by its depth, all edges as soft as the unseen ripples make them (`SMHullSeen`).
- **Fault 3 (dark gap, dotted line)**: the line was a slit one pixel wide between sternpost and rudder, with bright water behind: closed in `mesh.py`, new `boat.glb`. The gap was a trough between two lumps of wash: they form later now.
- **Fault 4 (puffs)**: `churn.md`, version R.
All shaders compile. **Not seen in the engine yet.** Jobs that take over 15 minutes when the PC is full: the C++ build (`build5.sh`; 1 to 25 min).

## PARKED 24 Dec, 19:25: the PC restarts. Exactly where it stands
- **Done**: the new plug-in is built in `AquariumBoat` (18:56, "Result: Succeeded"); the new `boat.glb` is in `AquariumBoat/work/`; patches, plug-in and shaders here are the newest.
- **Cut off**: the editor session on the P4000 was at its first step (`import`) when it was ended. Nothing of the new materials is built. Look at `AquariumBoat/Content` with care: if the import was half done, run it again, it is meant to be run again.
- **Not proven**: the software-renderer check (`boat_check.py`) ran out of its 420 s while the engine was still starting (processor at 100%), so the new passes have run nowhere yet. Do it first when the PC is quiet.
- **World tests**: of `scripts/world5.sh` only the timing ran: a boat's coming and leaving cost no slow first tick (worst 27 and 29 ms, middle 14.5, on a full PC), so nothing of the boat needs to go into `World.warm()`. The new test (a world read back in the middle of a visit goes on the same), `test_saved.py` and `read_back` have **not** been run.
- `keep/` on C: holds the **old** trees (14:00); do not use its `trees.tgz` or `w.tgz` for the new state, except `scene`, `scene0`, the recorded visits and the paint.

**Next commands** (`G` = the scratch folder, `R` = the repo, `K` = `/mnt/c/Users/Greg/sm-aquarium/unreal/AquariumBoat/keep`):
```
mkdir -p $G; cd $G; tar xzf $K/trees.tgz scene scene0; mkdir -p w; tar xzf $K/w.tgz; cp $K/*.pkl $K/newfiles.txt .; cp $R/aquarium/handover/wip/boat/{wash,wtest}.py w/; cp $R/aquarium/handover/wip/boat/scripts/* .
rsync -a $R/aquarium/handover/wip/boat/unreal/ unreal/; python3 unreal/apply.py --to $G/tree2; for l in .env config conftest.py deployments pytest.ini smconfig stream_service utils; do ln -s $R/$l tree2/; done; python3 unreal/mkrun.py $G
BUILDER_SLOTS=8 $R/aquarium/tools/builder_cpu.sh bash -c "cd $G/run && PYTHONPATH=$G/run python $G/unreal/boat_check.py $G/run 5"      # "finite True True", then
bash $G/eng6.sh            # takes the locks itself: import, materials, level, then the moving clip clip5 as the live reef draws (2560x1440, res 0.5), all on the P4000
BUILDER_SLOTS=8 $R/aquarium/tools/builder_cpu.sh bash $G/world5.sh
```
Then look at the clip; then the reef without a boat, old beside new, and the bench (commands further down).

## Now (24 Dec, 17:45): stopped on the lead's word, no engine on either card until the lead says so
The engine has drawn the boat, in a project of its own (`AquariumBoat`, P4000). Nothing of it is in the working tree, the shared project or the live service. The owner has not seen it. `stills/` has what there is, 11 stills of one run in small.

**What the stills show**
- `1`: at rest over the real reef: planks, keel, weed, zinc, propeller and rudder in their places, fish in front, its shade in the water.
- `2`, `3`, `4`: a white jet torn into lobes comes off the blades, propeller and rudder seen through it, single puffs falling out of it, the surface broken above.
- `5`: ten seconds in, the trail is gone (fault 5). `6`: the stern close up. `7`: the reef without a boat, old, new and their difference (says little, see below).

**Still wrong**
1. **The hull is pale and flat**: hardly any of its paint is seen and it melts into the water. `Bright` in `M_Boat` is now 0.4 (was 1.0) in the patch; the material is not built with it and nobody has seen it.
2. **A dark patch with straight upright edges and coarse blocks in the surface over the stern** (`3`, `4`, `6`): the double of hull and rudder in `surface.hlsl`. Not looked into.
3. **A dark upright gap in the wash just behind the sternpost, with a dotted light line in it** (`4`, `6`). Cause not known; the depth of the wash's sheet (0.25 m nearer than the shaft) against rudder and stock is the first thing to check.
4. **The wash is softer than the offline one**: at 7 s it reads as round puffs, not as churned water. Half resolution (res=0.5) has a part in it, how much is not known: judge it in the clip at 0.6 and beside `boat_wash3.mp4`.
5. **The trail vanished whenever the picture stood still for over half a second**, and every still makes it stand still 2 to 4 s. Mended in SMWake.cpp and SMSea.cpp, built 16:59, not run since. So nobody has seen the trail after the first 5 s in the engine.
6. Fish have blocky edges in the fast stills (res=0.5 again?).

**Not shown yet**: that the reef without a boat looks the same as before; what it costs; the wash in motion.
- Old beside new without a boat: 13.6 of 255 between the sets, 11.9 and 13.9 inside each, the means 7.5 apart with the new one 3 to 5 levels brighter. The sunbeams moved between the stills, so this proves nothing either way. **And both sets ran on the new plug-in**; only the materials and the level were old. The commands below hold the sea still and build the old plug-in too.
- About 50 frames a second and 18 ms on the P4000 in that one run: a reading, not a cost.
- **The world's step** (`steptime.py`, five rounds in random order, processor time a tick, on a PC so full that all figures are about four times those of a quiet one): unpatched 14.8 ms, a second unpatched copy 14.5, with the patch and no boat 15.0, a boat lying there 15.9, a boat leaving 16.2.
  Without a boat no difference can be seen; with one it is 1.1 to 1.4 ms, 8 to 10%.
- Tests on the tree of 17:01: the five of the boat pass; small_animals, settled, night, exhibits were not run there (the PC was too full), they pass on the tree of 14:00, with service and world.
- Fish near the wood: mended and tested (nearest to the keel line 0.30 m; it was 0.02).

## After a restart of the PC
`G` = `/tmp/claude-1000/s/275215689325/scratchpad/boatgo` (any empty folder will do; the paths in the small .sh files are this one). What cannot be made again quickly is in `K` = `/mnt/c/Users/Greg/sm-aquarium/unreal/AquariumBoat/keep`:
`trees.tgz` (base2, tree2, scene, scene0), `w.tgz` (offline model), `paint.tgz`, `visit.pkl` and `none.pkl` (recorded visit, recorded reef without a boat), `old/` and `new/` (the assets my round changed, before and after; list `newfiles.txt`), the scripts.
```
mkdir -p $G; cd $G; for t in trees w paint; do tar xzf $K/$t.tgz; done; cp $K/*.pkl $K/*.sh $K/*.py $K/newfiles.txt .
rsync -a /home/gjbm2/dev/screen-machine/aquarium/handover/wip/boat/unreal/ unreal/; python3 unreal/mkrun.py $G
```
`base3` (the control for the step timing) is a second copy of `base2`.

## Commands still to run, in this order
First `aquarium/handover/tools/driver_stall.py` must call the driver healthy. `U` = `$G/unreal`, `O` = `AquariumBoat/out`. Both scripts take the shared session's locks and wait for a quiet house.
```
# 1. the hull's darker material (about 5 min), then keep it as the new set
$U/session.sh $G/run "materials boat" ; $U/swap.sh save new
# 2. the moving clip: no stills in it, they make the picture stand still
$U/engine.sh $G/run $G/visit.pkl clip win=devtest-l from=3 secs=29 w=1920 h=1080 res=0.6
ffmpeg -framerate 60 -i $O/clip.h265 -c:v libx264 -crf 16 -threads 2 -pix_fmt yuv420p /mnt/c/Users/Greg/sm-aquarium/renders/clips/boat_engine1.mp4     # through builder_cpu.sh; the seconds before it plays: "skip" in clip.times
# 3. stills of the same visit
$U/engine.sh $G/run $G/visit.pkl visit2 win=devtest-l from=3 secs=27 shots=1,3.7,4.5,5.5,7,8.5,10,12,15,19,24 w=2560 h=1440 res=0.5
# 4. the reef without a boat, new then old, the world and the sea held still
$U/engine.sh $G/run $G/none.pkl new hold=600 sea=60 shots=1,4,7,10,13 secs=14 w=2560 h=1440 res=0.5
python3 $U/mkrun.py $G base2 runold; $U/swap.sh old
cd $G/runold; PYTHONPATH=$G/runold BUILDER_SLOTS=8 aquarium/tools/builder_cpu.sh python -m aquarium.tools.unreal_build --project AquariumBoat --jobs 2      # 1 to 25 min; takes my files out of the project
$U/engine.sh $G/runold $G/none.pkl old hold=600 sea=60 shots=1,4,7,10,13 secs=14 w=2560 h=1440 res=0.5
python $U/same.py $O old new          # "between" must be no more than "itself"; look at the picture too
# 5. back to the boat: the same build line from $G/run, and
$U/swap.sh new
# 6. the cost: sm.Wake 0 and 1, five turns each; TICK = a tick of visit.pkl with the boat under way in the window (600: still 4 of `stills/`)
$U/engine.sh $G/run $G/visit.pkl bench win=devtest-l hold=600 bench=1 secs=1
$U/engine.sh $G/run $G/none.pkl bench0 win=devtest-l hold=600 bench=1 secs=1          # the same without a boat
```
`sm.Wake 0` switches off the waves and the wash only; what the changed `sun_light`, `water_volume` and `surface` cost shows in 4's two engines (`stats`), not here. `swap.sh old`, `sea=` and `runold` have not been run with an engine yet.

## What was wrong with the ghostly boat, and what is done
1. **The offline haze was wrong.** At 8.2 m the engine (`sea_e_070`, right window) shows a shaded coral at (10, 125, 171) beside water at (46, 159, 199); the offline picture could get no darker than (39, 141, 190). It gave the sunbeams a constant floor
   that `sun_light.hlsl` does not have. Fitted again (`fit2.py`): 3.6 of 255 off on average (it was 7.5), the shaded coral within 3. The extra green belongs to the water (`TINT`), not to the film curve.
2. **The hull is a mesh** (`mesh.py`; our own work, no licence): clinker planks, keel, stem, sternpost, heel, turning three-bladed propeller, rudder with its irons, zinc, bilge strips, weed ribbons; 73,000 triangles and 1,800.
   Its waterline and bottom are `hull.py`'s, so the approved water fits it. `paint.py` paints 4096 x 2048 textures by place (`boat_colour`, `boat_orm`, `boat_normal`): blue antifouling worn to primer and wood, slime, silt, barnacles, a green belt, a pale boot-top.
3. **Its light** (`trace.py`): what each point sees of sand, water and ceiling, baked; the sun by a shadow ray, gathered by the waves above; the approved bright line at the water's edge.
4. **Its shade** (`draw.py`: `shade_table`, `plume`, `under`): the water below stands in it (4 to 9 of 255 darker) and so does the sand. The gap in the beams was there already.

5. **It lies nearer: 6.1 m behind the glass, not 7.8** (24 Dec, 02:00). At 7.8 m the engine's own haze makes the hull (19, 130, 172) against water at (39, 147, 196): it melted into the ceiling in half the frames.
   A hull painted dead black at 6 m is still (9, 124, 162), so the paleness left is water, not paint. The paint is darker now, with pale worn patches, because pale on dark is what survives. Its detail is worth about 5 of 255 there.
   Nearer than 6 m the waterline leaves the top of the picture. Keel over rock: 0.29 m or more in the right window.

## Run it again
`cd S/w; ../go.sh sim.py s4 t0=8 t1=36 engine=20 fps=30 x=6.1 y=5.75` (3 min) or `S/w/s4`; `../go.sh mesh.py; ../go.sh paint.py 1` (2 min); `../go.sh trace.py` (bakes the light; dry pictures `S/d1..d3.png`);
`run.sh` (= `S/run5.sh`) films s4 into `S/w/c2`, frames 0110 to 0709, two processes, one while a Lab screen is live (`guard.sh`); frames that exist are skipped, so just start it again (delete the last one after a stop). 6 s of processor a frame (15 before the wash, the surface lookup and the film curve were moved into compiled loops; the same picture to 1 of 255).
Left window: `sim.py l4 t0=16 t1=28 step=0.5 engine=20 x=6.1 y=-7.0`, then `film.py l4 lt4 win=l a=4 b=20 step=7`. `draw.py` reads `../reefnew/reef_sdf.npz`; `fit2.py`, `haze.py`, `pillar.py` read `../reefold/` (`sm-aquarium/scene_before_24dec`) and the stills in `S/ref`.
Clip: `cd c2; ffmpeg -framerate 30 -start_number 110 -i %04d.png -c:v libx264 -threads 2 -crf 14 -pix_fmt yuv420p ../../boat_clip2.mp4`.

## Numbers (surface y 2.0, right window)
| metres behind the glass | waterline, % of picture height | top of the double | hull, % of width | green, blue contrast left |
|---|---|---|---|---|
| 5 | 95 | 111 | 83 | 42, 47 |
| 6 | 89 | 103 | 74 | 35, 40 |
| 7 | 84 | 97 | 66 | 30, 35 |
| 8 | 80 | 92 | 61 | 25, 30 |
| 9 | 77 | 87 | 56 | 21, 26 |

The clip has the boat 6.1 m behind the glass. Rock at 7 to 9 m stays under y 0.6 in both windows and the keel is at y 1.4; rock at 3 to 4 m reaches y 1.4: the boat keeps off it.

## Unreal
`unreal/`: the plan and the code.
