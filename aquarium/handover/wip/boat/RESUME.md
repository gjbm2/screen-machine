# The fishing boat: where it stands (24 Dec 2026)

**The owner, 24 Dec 09:24, on `boat_clip2.mp4`: "Propellers cause more turbulence and churn underwater than this depicts. Otherwise, boat is fine".** So it goes into Unreal, with a new wash; hull, sea, ride, place and timing stay.
`churn.md`: what real footage shows, and the new wash. `unreal/PLAN.md`: the code, what is proven, the order of the round. **Nothing is in the working tree or the live reef**; the lead's go comes before anything is copied there.
Offline: `wash.py` (the shader's arithmetic, line for line), `wtest.py` (the wash alone, two minutes), then `sim.py`, `draw.py`, `film.py`. `G` = `/tmp/claude-1000/s/275215689325/scratchpad/boatgo` (a reboot clears it, see below): `tree2` the patched copy, `w` the offline pictures.

`S` = `/tmp/claude-1000/s/275215689325/scratchpad/boat2` (a reboot clears it; the scripts here are the copy that counts, the rest can be made again; the approved clip is in `S/../boat/`).

## The pale wedge on the right reef (25 Dec, after the straight edge): found, mended, tried (commit 89325ca0d)
**Cause, proven** with the reef's distance field (visit far left, leaving left): the wash's flat sheet goes through the right reef. The rock of the wedge stands 0.07 to 0.10 m behind it, the rim 0.20, the rock left of the sponge 0.29, the sponge 0.01, and the brain coral 0.12 m in front.
**Mended** in the material M_Wash only (`wash.hlsl`, `wash()` in `aq_materials.py`): the cover goes from nothing to full over the 1.2 m between the sheet and what stands behind it. Not before the sea's surface or the boat: the cloud reaches those. In open water nothing changes.
`unreal_server.py materials wash` builds it by itself (`py` does not copy the shaders into the project: a first build held the old text).
**Tried**: the same six visits, both windows, the same crops before and after. The trail crosses reef in two places only: the right reef (far left, leaving left) and the left reef (far right, leaving right); elsewhere it passes over low coral tops.
No outline left on rock, coral or sponge in any picture looked at. Open water in the right window, 20 pictures a second apart: mean level 138 to 179 before, 137 to 181 after (at most 4 levels apart at the same second). `edges.py`, upright: 4.8 to 10.1 (it was 4.7 to 10.7).
Pictures: `stills/20_reef_crossing`; clip `sm-aquarium/renders/clips/boat_reef_crossing_both_windows.mp4` (nobody has watched it playing).
**Cost** on the P4000, 2560x1440 at 0.5, five turns each: left window 18.8 without, 20.3 with (1.5 ms); right window 19.2 without, 21.0 with (1.8 ms). It was 1.8.
**To publish**: the five paths of `unreal/publish_paths_mend.txt` (the four of the mend and `Content/Aquarium/Mat/M_Wash.uasset`), then as below: `boat.json` into the new slot, some minutes unwatched, the restart.
**Not checked**: the RTX 4060, a start out of a slot from off.

## The straight edge of the wash (Lab, 25 Dec 03:20): found, mended, tried (commit 8ff460691)
**Cause, proven.** The picture that the wash is drawn into began exactly 9 m behind the place where the engine started, and what was past it was dropped. The jet is there after 4 s (offline model: 3% of the bubbles past it at 4 s, 26% at 6 s).
A second fault put that end into the window: while it lay, the boat drifted 3 cm/s one way. The same visit made again with the old code (`engine_record.py ... stop=-8.1 side=-1 lie=195`): it lies down at x -8.0, its engine starts at -13.7, out of sight,
and the edge stands at x -4.9 (predicted: -13.74 + 9 = -4.7). `stills/19_edge_mended/fault_made_again_left_window.jpg` is the Lab's picture. The cloud's level lower edge was the picture's lower end. The faint line at a quarter of the height was the water's surface: all bubbles turned round at one depth, 3 cm.
**Mended**, in the plug-in and `boat.py` only; no material changed.
- `SMWake.cpp`: the picture (28.7 m) stands with its middle before the windows' middle, wherever the boat starts: it reaches 14.3 m to each side, and at the wash's distance a window sees 12.2 m at the most (13.6 m where the boat leaves furthest off). `SM_WASH_FROM` in `SMWakeSample.ush` still says
"from where the engine started": it is from the trail's origin now, 5.3 m to the side of the middle. (Not corrected there: a change to that file makes the water materials compile again.) The wave map follows the boat only 4 m out, then as far as it must: before, it left the other window's light and slick behind.
- `SMWake.usf` (and `wash.py`): bubbles thin out over the last 1.6 m at both ends and over the lowest 0.4 to 0.9 m; each turns round under the surface at a depth of its own, 3 to 21 cm.
- `boat.py`: it lies to and fro by 30 cm where it stopped (after 400 s 18 cm from there).
**Tried** on the P4000, both windows at once in one engine (1920x1080 each, 30 pictures a second), each time after a lie of 400 s. `unreal/edges.py`: every 0.25 s for 10 s from the engine's start, then every second to 24 s, the strongest straight step in levels of 255:
| stop, way | left window: upright | right window: upright |
|---|---|---|
| the old code, far left, leaving left | **44.7** (x 573 of 960) | not run |
| far left (-8.1), leaving left | 8.9 | 7.8 |
| far left, leaving right | 8.3 | 5.2 |
| middle (4.3), leaving left | 5.5 | 8.4 |
| middle (-3.8), leaving right | 9.0 | 5.6 |
| far right (8.6), leaving left | 6.7 | 6.7 |
| far right, leaving right | 8.3 | 10.7 (looked at: a soft gap in the cloud) |

Without a boat 1.3 to 2.4. Level steps cannot be read as plainly: the hull's keel (up to 30) and the jet's own upper rim (45) are level too; the highest of them were looked at one by one, and none is an end of the picture.
Pictures: `stills/19_edge_mended` (the six visits; the first 10 s of the worst case every 0.25 s); clip `sm-aquarium/renders/clips/boat_edge_mended_both_windows.mp4` (left and right window beside each other; nobody has watched it playing).
Cost: 1.8 ms on the P4000 (18.8 without, 20.6 with, five turns each; it was 1.6).
**To publish again**: `unreal/publish_paths_mend.txt` (Binaries and the plug-in's Binaries, Shaders, Source; built in `unreal/Aquarium` 04:31 by job 25-042606-reef), then `echo '{}' > <new slot>/scene/boat.json`, then the restart, which `boat.py` needs too.
A changed `boat.py` makes new kept worlds: give the service some minutes unwatched first. That exact set over what is live (Live_a) ran in `AquariumBoatPub`: upright 9.4 and 7.2. Tests: boat 7 (one new: it lies where it stopped), saved 4, settled 2.
**Not checked**: the RTX 4060, a start out of a slot from off, the reef without a boat laid beside the old one again (without a boat this code draws nothing).
**The slow stretches of that run are not the boat's**: `unreal/schooltime.py`, a school at the boat and away from it in turns, a minute each, processor time a step, ms
| school | no boat | boat, school 9 m away | boat, school about it | of that boat.py |
|---|---|---|---|---|
| big school, 1,000 fish (up to 882 within 3 m) | 5.3 | 5.8 | 6.2 | 0.7 (99%: 1.3) |
| near school, 41 | 4.6 | 4.9 | 5.2 | 0.5 (2.0) |
| fusiliers, 630 | 4.9 | 6.0 | 5.8 | 0.6 (1.3) |

The Lab's step rose from 6 to 10 ms. What did that is not known.

## In the shared tree and the build project (25 Dec, 03:20). The lead published it at 03:20 and took `boat.json` out again; see above
Owner's yes to the new wash: card reef-boat-2, 25 Dec 00:01. Commits 0c6e89783 (plug-in, materials, tools) and 6f8645482 (the world's part). Built, imported and placed in `unreal/Aquarium` through the queue.
**To publish**: `publish --only $(cat aquarium/handover/wip/boat/unreal/publish_paths.txt) --no-restart`, then `echo '{}' > <the new slot>/scene/boat.json`, then the restart. Without that file no boat comes; `publish --only` takes no path in `scene/`, but carries
the live slot's whole `scene/` on afterwards. A publish of the whole project does not: it copies only the files the scene's record names. A new file in `scene/` makes a new kept world: give the service some minutes unwatched before the first start. To call a boat: event `boat`.
**The exact set was tried**: `unreal/AquariumBoatPub` = the live slot (Live_b of 01:54) and only those files, made by publish.py's own function, run in an engine on the P4000 with a visit of the boat: 25 species ready, nothing missing, 48 frames a second, card 19.3 ms;
`renders/clips/boat_publish_set.mp4`, `stills/17`.
**Old beside new, no boat** (build session, the same still taken twice before and twice after; of 255)
| | two old takes | old to new | |
|---|---|---|---|
| reef, with fish, its sea held | 0.14 | 0.48 | water, surface, beams 0.0, sand 0.04; corals 1 to 3 lighter or darker each, and a table coral's edge |
| open ocean | 0.10 | 0.09 | |
| big tank | 0.07 | 0.08 to 0.13 | |
| cichlid | 0.03 | 0.03 | |
| jellies | 0.00 | 0.00 | |

The corals: their material uses Unreal's random number of an instance (`PerInstanceRandom`), dealt anew whenever the level is placed. That is read from the code, not proved by placing it twice. Pictures: `stills/15`, `stills/16`.
**Tests** in the tree: boat 6, saved 4, settled 2, exhibits 7, night 7; on fresh copies also small animals 10, world 41, open ocean's school 13. A world made by the new code ran 60 s in the old code, so a service not yet restarted is not hurt.
**Not checked**: the RTX 4060, two windows at once, a start from off out of a slot, the other scenes in a running engine out of this set (only stills in the build session), the other scenes' materials built again (none of them reads a file changed here but `aq_sea.py`, whose default is as it was).
`AquariumBoatPub` (2.5 GB) and `AquariumBoat` can go when it is live.

## Now (24 Dec, 22:35): the jet no longer swings; both windows filmed; waiting for the lead
The lead saw in `boat_engine1.mp4` that the jet swung up and down like a loose hose. Why and what was done: `churn.md`, "version T".
**The clips** (29 s, 2560x1440, P4000, project `AquariumBoat`; the screw starts at 3.0 s): `sm-aquarium/renders/clips/boat_engine2.mp4` (left window, `devtest-l`), `boat_engine2_right.mp4` (right, `devtest-r`: the boat lies there and also leaves to the left, since rock closes the other way).
Stills: `stills/12` (every 0.25 s for 6 s; beside the real film: `sm-aquarium/renders/clips/boat_engine2_beside_real_film.jpg`, not in the repo because the film is a stock site's), `stills/13` (the old clip and the new at the same moments, every 0.15 s), `stills/14` (right window, 3.5 to 24 s).
**The angle of the white over its first 2 m, each 0.1 s for 5 s** (`unreal/jetangle.py`, on the clips themselves)
| | from, to | standard deviation | within 10 degrees of the mean |
|---|---|---|---|
| the old clip | -41, +46 | 23 | 35% |
| new, left | -14, +31 | 11 | 58% |
| new, right | -17, +23 | 9.5 | 66% |

In the offline model, where the water itself can be measured, 96 to 100% is within 10 degrees of the shaft. **On the picture the lead's limit of roughly 10 degrees is therefore not met by the number.** Looked at one by one, the worst ten moments are the jet's white running into the bright surface (+16 to +31) or a lobe sagging a metre behind the blades (-13); at the blades it is straight each time.
The real film (Storyblocks 059) is an outboard already driving; none of a boat pulling away seen from below was found.
**Cost**, measured again as before (five alternating turns, P4000): 19.4 ms without, 21.0 with, so **1.6 ms** (it was 1.5; 19,000 parcels a second for 14,000).
**Fits today's tree**: a fresh `apply.py --to` at 22:22, and there the world's tests: boat 6, saved 4, read_back 1, settled and night 9, all passed; coming and leaving worst 12 ms a tick, middle 5.
Left, small: the late cloud is a little speckled from 12 s; two bright knobs at the blades in the first half second; in the right window the wash is softer.
The rest of this file from here on is the round before (20:30); it still holds, with `visit2.pkl` (left) and `visitr.pkl` (right) for `visit.pkl`, and the old trees' `w_T.tgz` as the newest offline code.

## Before (24 Dec, 20:30): the engine's own clip is good, the reef without a boat is unchanged, the cost is measured. Waiting for the lead
**The clip**: `sm-aquarium/renders/clips/boat_engine1.mp4` (29 s, 2560x1440, 49 frames a second, P4000, project `AquariumBoat`): the boat lies there, starts its screw at about 3.5 s, leaves to the left, its wash hangs and clears. Stills of it: `stills/9` (0.5 to 6.5 s), `stills/10` (10 to 26 s).
**Nothing is in the working tree, the shared project or the live service.** No engine of this round runs.

**What the clip shows** (looked at in stills, in a run of six frames 0.1 s apart from the take before; nobody has watched it playing)
- A dense white-green torn jet from the blades back and down, lobes that turn, bubbles thrown out of it; at 10 to 14 s the cloud fills the right half from the surface to the fan coral; at 26 s the water is nearly clear.
- The five faults of the afternoon are gone: trail lost, dark blocky patch over the stern, dark gap and dotted line behind the sternpost, round puffs, hull too pale (darker now; its paint can still hardly be made out through 6 m of water, as in the approved clip).
- A sixth, seen and mended this evening: white ovals drifting in the surface behind the boat. Its waves were steepened 1.9 times like the sea's and their smooth swells tipped whole into the sky's window. `surface.hlsl` takes them as they are now.
- Left, small: two or three short dark smudges in the surface's double of the wash at 10 to 12 s; the start of the jet at the blades is a little round at 5 s; the late cloud (after 14 s) is soft.
- This clip is the **left** window (`devtest-l`); it was called the right one here by mistake.

**The reef without a boat** (`stills/11`: old, new, difference times four). World and sea held still, five moments, the old plug-in and assets against the new: the same moment differs by 0.72 to 0.76 of 255 (99% of the picture under 7), mean brightness by 0.04 or less; two moments of one set differ by 4.3. By eye no difference.

**The cost** (P4000, one window of 2560x1440 at res 0.5, graphics time a frame, medians of 6 s turns)
- Boat under way with its wash full, `sm.Wake` 0 and 1 in five alternating turns: 18.6 to 18.9 ms without, 20.2 to 20.4 with: **1.5 ms**. That is the waves and the wash; hull and sheets are in both.
- No boat, old and new set in turns: old 18.3, 18.1, 17.8, new 18.5, 18.2 (the third new round was ended because a screen went live): 0.1 to 0.2 ms more in the two pairs, less than two runs of the same set differ (0.6). `sm.Wake` 0 or 1 makes no difference then. The old set ran on the new plug-in here, so this is the price of the materials and the level.
- Not measured: hull and sheets by themselves, two windows, the RTX 4060. The PC was in use by other jobs.

**The world** (patched tree of 18:20): the boat's 6 tests pass (one new: a fresh world written, read back and warmed gives the same visit to the last bit), `test_saved` 4, `test_small_animals -k read_back` 1, `test_settled` and `test_night` 9. The boat pickles; `World.warm()` needs nothing for it: no slow first tick (coming and leaving: worst 12 ms, middle 6; without a boat middle 5).
**The patches** fit the tree of 24 Dec 20:30.

**Next, on the lead's go**: `unreal/PLAN.md`, order of the round. `boat.json` beside `reef.json` comes last: without it no boat ever comes.

## The tools of the round
`G` = `/tmp/claude-1000/s/275215689325/scratchpad/boatgo` (any empty folder; the paths in the small .sh files are this one), `U` = `$G/unreal`, `O` = `AquariumBoat/out`, `K` = `/mnt/c/Users/Greg/sm-aquarium/unreal/AquariumBoat/keep`. After a restart of the PC:
```
mkdir -p $G; cd $G; for t in trees w paint; do tar xzf $K/$t.tgz; done; cp $K/*.pkl $K/*.sh $K/*.py $K/newfiles.txt .
rsync -a /home/gjbm2/dev/screen-machine/aquarium/handover/wip/boat/unreal/ unreal/; python3 unreal/mkrun.py $G
```
```
$U/session.sh $G/run "materials water" ; $U/swap.sh save new                                       # materials (2 min for one group), kept as the new set
$U/engine.sh $G/run $G/visit.pkl NAME win=devtest-l from=3 secs=29 w=2560 h=1440 res=0.5             # a clip (no stills in it: they make the picture stand still); then
BUILDER_SLOTS=8 aquarium/tools/builder_cpu.sh bash $U/clip.sh NAME                                  # -> $G/mv/NAME/NAME.mp4 at its true rate, and stills
$U/engine.sh $G/run $G/none.pkl new win=devtest-l hold=600 sea=60 shots=1,4,7,10,13 secs=14 w=2560 h=1440 res=0.5      # held still; the same with runold and "old"; then same.py $O old new
python3 $U/mkrun.py $G base2 runold; $U/swap.sh old; BUILDER_SLOTS=8 aquarium/tools/builder_cpu.sh bash $U/bld.sh runold          # the old plug-in and assets; back: bld.sh run, swap.sh new
$U/engine.sh $G/run $G/visit.pkl bench win=devtest-l hold=600 bench=1 secs=1 w=2560 h=1440 res=0.5    # sm.Wake 0 and 1, five turns each
```
`builder_cpu.sh` goes to the repo's folder and sets PYTHONPATH itself: a tool of the run tree must be started from a script (`bld.sh`), or the repo's own runs. Slot 7 is not ours.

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
