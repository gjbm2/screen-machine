# Day into night, and the long-run checker

23 Dec 2026, evening, PC22. One value, the hour on the reef, carries the whole tank from morning through noon, golden afternoon and dusk to a moonlit night and back.
**Live**: the sun's and the moon's paths, the clouded turn, the sleepers. **In the tree, live with the next published plug-in**: `sun.shafts`, `sky.color`, `water.color` and the numbers in `day.yaml` that use
them (an older plug-in gets a plainer night by itself). Measured, computed or seen is said each time.

## For another scene: what you can take, and what is this reef's own

| Take it | Where | What it needs |
|---|---|---|
| hour to light, the slider, the clock on the wall, the clouded turn | `service/daylight.py` (`Day`) | your own `day.yaml`; nothing in it knows the reef but `DEPTH_M` (surface to sand) and `LOWEST` (the lowest sun under water) |
| the light's controls in the engine | plug-in `SMParams.*`: `get`, `set` with a ramp, `sun.*`, `sky.*`, `water.color`, `exposure.bias`, `mpc.*` | one directional light, one sky light, a post volume, the collection `MPC_Aquarium` |
| a still at any hour, lit as the service lights it | `tools/day_stills.py` | the running build session, a level at `/Game/Aquarium/Reef` |
| the long-run checker | `tools/soak.py` | a running service; it knows frames, memory and pictures, not fish |
| turning in one by one, beds with a checked way, no pops | `service/world/night.py` | an animal simulation with a rock distance field (`terrain.py`) |

The reef's own: every number in `day.yaml`, who sleeps and how, `visits`, and the look of the water (`LOOK` in `aq_materials.py`), which the night's numbers are tuned on.

## `aquarium/scene/day.yaml`

- **`keys`**: the look at 13 hours; between them everything is interpolated. All are **ratios of what the level was built with**, so noon is the level itself, but for where the sun stands.

| Key | What it does |
|---|---|
| `sun`, `color` | level and colour of the one light: the sun, or the moon |
| `across`, `ahead` | where it stands **under water**, degrees from overhead. `across` is the lean of the shafts on the screen, - from the left, + from the right; `ahead` is + beyond the reef, - behind us. Together at most 48 (Snell's window) |
| `sky`, `sky_color` | the light from all round: what the reef's shadows get |
| `water` | the water's own colour and light, times the two above. Night: shadows keep light, the water behind stays dark |
| `exposure` | stops |
| `caustics`, `rays` | contrast of the pattern on the reef and of the beams in the water, 0 to 1 |
| `shafts` | how bright the water shows the beams |
| `night` | 0 to 1, what the animals go by |

- **`slider`**: the scene's daylight as an hour. 1.0 = 8:00, 0.7 = 12:00, 0.45 = 16:30, 0.2 = 18:36, 0.1 = 20:36, 0 = midnight. The reef's sun rises at 6 and sets at 18.
- **`clock`**: how "auto" follows the wall clock: sunset at 19:21 in midwinter, 21:00 in midsummer (London), full night about 2.5 h later.
- **`built`**: the level's own light, for an engine that cannot say it (no `get`). If you change the sun, sky or exposure in `aq_level.py`, change it here too.
- **`animals`**, **`visits`**: who goes in at what darkness and where (`ledge` out of sight, `coral` may show, `home`), what the night animals do instead, and how often visitors come.

**The sun's path** (lean of the beams, computed): 1.0 -42, 0.85 -19, 0.7 +4, 0.55 +21, 0.45 +33, 0.3 +45. Measured in photographs of the live picture: 1.0 -41, 0.7 -8, 0.45 +54, 0.3 +46, 0.1 -25, 0 +12; the beams were
faint, and at 0.45 too faint to trust the number.
**The moon** goes its own way, high and beyond the reef so that the surface glitters: 0.1 -20, 0 +10. Between them, at 18:36 to 19:36 and round 5:30, the light swings over while there is next to none.

**A jump** runs through the hours, 4 reef hours per 2 s round. When the turn would carry the pattern more than `MOST_SLIDE` over the sand in a round, the sun dims for one round (`CLOUD`), turns in the next and comes back: 6 to 8 s.
On auto it moves in steps too small to see.

## Animals at night (`world/night.py`)

Each has its own darkness for turning in and a bed chosen at the start, with a checked way to it: hub over its home, one corner, bed. It swims there; nobody is hidden or teleported. One that gives up lies down where it is; if it
belongs under a ledge it goes on after a rest. A world that starts at night starts asleep. Snappers and sweetlips stay up.
Measured on PC22 with the committed movement (2233efacc): sleepers stay in their beds (0.00 body lengths in 70 s); no animal touches rock in a fast day (seeds 11 to 14); through the live windows about 50 of 544 sleepers show, 90 s after a jump to
night: anthias, chromis, clownfish and a dascyllus in the coral on purpose, and on seed 2 one parrotfish and one bannerfish that had given up on the way (none on seed 1). Those set out again after 20 to 60 s; not watched to the end.
On the sandy reef of 23 Dec, 22:37: all 544 reach their beds, 118 small ones in the coral show (seed 1), none touches rock in a fast day (seeds 11, 12).
**After every rebuild of the reef** run `beds_check.py` and `touch_check.py` on it (they take its folder as a second argument).

## Looking at an hour

```
flock /tmp/aquarium-unreal.lock taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.day_stills 0.1 --name X --screen devtest-l
```
One picture takes 2 to 4 minutes on the P4000; take the lock for one picture at a time. `--day FILE` tries another `day.yaml`. **Never kill it in the middle**: the session stays in play mode and every import and
material build after it fails without saying why ("The Editor is currently in a play mode"). The light is put into the play world only; the level is not touched.

## The soak

```
SM_DEPLOYMENT=finsbury taskset -c 14-19 nice -n 19 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.soak --minutes 60 --name first --screens devtest-l
```
It joins the running service as one more viewer (which starts Unreal if it is off, and keeps it on), asks for one key frame a minute, changes no light and no setting, and writes a line of numbers and a picture a minute and `verdict.txt` to
`<workspace>/renders/soak/<name>/`. Exit code 0 pass, 1 fail, 3 too short. Always name `--screens`: the default is the first live screen, which may be a TV. Best with a fresh engine and a fixed hour (not auto), and with no
builders at work: the world's tick must stay within 14 ms at the 99th percentile. **It has never watched the real Unreal**; its longest run is 7 minutes against the stand-in. Look first at its limits for tick, lateness and memory growth.

## Open

1. **The new numbers of `day.yaml`** were judged in stills through the left window: midnight and the golden afternoon are approved as in `renders/unreal/night_c_000_devtest-l` and `night_c_045_devtest-l`.
   The low sun (0.3) was too brown and hazy in `night_d_030`; it now has bluer water and weaker beams. Look again on the new layout, and at 0.1 and 0.2, which nobody has seen with them.
2. **What the moving sun costs.** On auto the sun moves during 1.5% of the day (computed), in steps of 2 s; at the worst, round dusk, 6% of the hour. The cost of one such frame is not measured yet.
3. **One reef, one hour, but every viewer sends its own `daylight`**: the last to speak wins. Two screens with different sliders fight. For the owner: one hour for the whole reef, or the first screen's?
4. **Auto or noon?** The Aquarium mode opens at noon. `time: auto` in `aquarium.presets.yaml` makes it follow the evening. The owner's choice.
5. Nobody has watched a dusk on auto, or looked for bands in the dark blue on a TV.

## Decided, tried, dropped

- **Beds with a checked way, instead of hiding animals**: hiding needs an "out of sight" test at the right moment and risks a pop.
- **The sun never stands under 42 degrees**: under water the whole sky comes in through a window 48 degrees either way from straight up.
- **Noon to midnight goes by the evening**, not by the morning, although both are 12 hours.
- **A moon in the sun's own white makes beige sand.** Sand is warm, so silver sand needs a light with far more blue than red.
- **More sky light alone brightens the water with the shadows**: hence `water`.
- **The ceiling for visitors' routes was raised by 0.2 m** (`streams.py`). Check again whenever the reef is rebuilt: the log says "no clear way through the tank for trevally".

`wip/night-and-soak/` (run with `SM_DEPLOYMENT=<id> OMP_NUM_THREADS=1`; no engine needed): `drift_check.py` sleepers leaving their beds, `touch_check.py [seed]` who touches rock in a fast day, `beds_check.py [seed]` which sleepers show and why,
`day_check.py <seed> day|slider|dusk` a day in numbers.
