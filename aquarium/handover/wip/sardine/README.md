# The big tank's sardines (24 Dec)

The smaller school: Pacific sardine (Sardinops sagax), 11 to 15 cm, 200 of them. Real tanks that keep sardines with their big animals: Yokohama
Hakkeijima Sea Paradise (tens of thousands, with scalloped hammerheads, sandbar sharks and stingrays), the Enoshima Aquarium (about 8,000, with
houndsharks and stingrays), Monterey Bay's Open Sea (a large school, with hammerheads and green turtles). None found that keeps them with mantas.
Kobe put 20,000 in its shark tank in 2013 and they were eaten in two days.

## State, 24 Dec 12:40: NOT for the scene yet
The fish is made; the row stays out of `aquarium/scene/big-tank.json`:
- 200 do not fit the time a step has. All the schools together may cost 1.5 ms (half the steps) and 4 ms (99 in 100). Measured with `cost.py`, 48
  trevally and 120 fusiliers beside them:

  | sardines | p50 ms | p99 ms |
  |---|---|---|
  | 0 | 0.79 | 3.06 |
  | 70 | 1.34 | 3.31 |
  | 100 | 1.56 | 4.41 |
  | 150 | 1.60 | 4.35 |
  | 200 | 1.63 | 4.70 |

  So 70 fit and 100 do not. The trevally's own p50 is 0.10 ms in every row of the table; a run where it is 0.2 was taken on a slowed processor and
  must be thrown away. A room 22.5 m deep cost no more than one of 15 m (two runs side by side).
- The school helper found their skins touching in 22 % of looks with 200 in.
- In the build project as of job 24-114626: white flecks along the back and a dark patch before the tail. The cause of the flecks: beyond the narrow
  back the back's map held the white, mirrored flank, and the sampler took it in at the outline. Mended in the files here (`maps` in
  `bigtank_fusilier_skin.py`), with a darker back and a paler tail root; exported and checked, NOT yet built or seen in the engine.

## To put it in the tank, when it fits
1. Build it (the fusilier's README, "State"), look at it, and let the lead publish `Content/Aquarium/BigTank/`.
2. Add `row.json` to `species`, after the fusilier's row (the `berth` and `fear` name the fusilier and the trevally).
3. `bigtank_still --steps live` checks the row's `wpo_cm` (8).
- Keep it out of `propel`: a school there swims on the trevally's body.

## Files
- `aquarium/tools/bigtank_sardine.py`: the body, traced from a plate (its head says which).
- `aquarium/tools/bigtank_sardine_skin.py`: colours, mirror, scales, eye, fins.
- `aquarium/tools/bigtank_export_sardine.py`, `bigtank_sardine_check.py`: the fusilier's export and checks, run on this body.
- The material is the fusilier's build (`aq_bigtank.fusilier`, `bigtank_fusilier_skin.hlsl`) with the numbers in the export's `LOOK`.
- `cost.py` here: what a step costs the schools; the same seconds are replayed and each step keeps its lowest time.
- The whole tank with it in: `bigtank_cpu.sh python aquarium/handover/wip/fusilier/tank.py aquarium/handover/wip/fusilier/row.json aquarium/handover/wip/sardine/row.json 3 200 1`

## Stills
    bigtank_still --steps bring --only sardine
    bigtank_still --steps materials --only sardine
    bigtank_still --steps level,still --pose sardine_head --name bigtank_sardine_head --size 3840x2160 --percent 100      (sardine_metre, _a .. _d, _turn, _g00 .. _g59)
