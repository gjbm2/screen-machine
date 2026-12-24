# The fishing boat: where it stands (24 Dec 2026)

**The owner, 24 Dec 09:24, on `boat_clip2.mp4`: "Propellers cause more turbulence and churn underwater than this depicts. Otherwise, boat is fine".** So it goes into Unreal, with a new wash; hull, sea, ride, place and timing stay.
`churn.md`: what real footage shows, and the new wash. `unreal/PLAN.md`: the code, what is proven, the order of the round. **Nothing is in the working tree or the live reef**; the lead's go comes before anything is copied there.
Offline: `wash.py` (the shader's arithmetic, line for line), `wtest.py` (the wash alone, two minutes), then `sim.py`, `draw.py`, `film.py`. `G` = `/tmp/claude-1000/s/275215689325/scratchpad/boatgo` (a reboot clears it): `tree` the patched copy, `w` the offline pictures, `dev_before` AquariumDev's plug-in as it was before my build.

`S` = `/tmp/claude-1000/s/275215689325/scratchpad/boat2` (a reboot clears it; the scripts here are the copy that counts, the rest can be made again; the approved clip is in `S/../boat/`).

## Now (24 Dec, 15:00)
- **The new wash is done offline and in the plug-in**: judged by eye beside the inboard film, in motion (`churn.md`); clip `renders\clips\boat_wash3.mp4`. The owner has not seen it.
- **Built to AquariumDev and run on the software renderer** (`boat_check.py`): all values finite, the engine's own wash looks like the offline one. No graphics card has drawn anything of the boat; no cost is measured.
- **World part, in a copy of the afternoon's tree**: without `boat.json` the messages are the same to the last bit; a visit runs. In that one a school of several hundred crossed under the boat and a fish came to 2 cm from the keel line: look at that in the picture.
- **Tests, all pass.** On the afternoon's tree: small_animals 8, settled 2, night 7, exhibits 4, service 31, world 40. On the morning's tree only: hub 35, protocol 4, views 11, link 5, anemones 9, features 5 and 3, way 4, breeze 6, swim 15, watchman 13, butterfly 7.
  The copy needs the repo's `conftest.py`, `exhibits` and `stream_service` linked in, else tests fail for that reason alone.
- **Next, only after the lead's go**: the session through `unreal_jobs.py` (PLAN.md, order of the round), P4000 only; no engine on the RTX 4060. The lead's own queue slot for the boat: `BUILDER_SLOTS=8 aquarium/tools/builder_cpu.sh ...`.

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
