# Big tank: the sharks (state at 23 Dec 2026, 23:00; not committed)

A sand tiger (2.3 m) and a blacktip reef shark (1.4 m) for the processor films. Scratch = `/tmp/claude-1000/s/509632751876/scratchpad/shark/` (a reboot clears it).

## Built, in `aquarium/tools/`
- `bigtank_shark.py`: `KINDS` (all measurements), `shape(kind)` (mesh), `swim(P, phase, amp, bend, wave)` (closed form for a vertex shader), `SharkSkin(kind)` (meets the contract of `bigtank_film.Skin`).
- `bigtank_shark_skin.py`: three maps (flanks, belly, back) with relief, worked out in 3D so they meet; `fin_colour`. About 20 s to make, then kept in `~/.cache/sm-bigtank`.
- `bigtank_shark_behave.py`: `Shark` (`step(dt, others)`, `body(P)`, `A`), `cast()` (three sharks to go with the mantas), `glass_pass()` (three sharks, no mantas).

## Works (seen in stills or measured)
- Both read as their species beside the photos: side, head, underside, front quarter. Best stills in scratch: `blacktip-2.png`, `sandtiger-2.png`, `p1.png` (through the south TV).
- Without mantas (16 s): the sand tiger passes parallel to the glass at eye height, its skin 0.17 m away at the nearest.
- With mantas (90 s): never through the glass (nearest 0.12 m), never into the floor, always the same way round.

## Unfinished or unchecked
- **The sand tiger touched a manta** (0.0 m skin to skin at 5.7 s of `cast()`). Its look-ahead went from 5 to 9 s to cure that; NOT yet checked. The blacktips came within 0.15 and 0.23 m.
- The sand tiger's lower teeth were put back to the angle of `sandtiger-2.png` (the later one hung like whiskers in profile); not rendered since. The jaw was also softened after that still.
- `blacktip-3.png` (softened jaw) has not been looked at. Nor has any film been watched: motion is judged only from the numbers.
- `c1.mp4` + `c2.mp4` (3 s each, `glass_pass()` 4.6 to 10.6 s, south TV) are complete but show the whisker teeth. `d1.mp4` + `d2.mp4` are the same with the teeth put back.
- Pale dots on lower outlines and gill edges: `bigtank_film.shade` flips a normal that faces away, so edges of the belly catch the lamps. Cause read from the code, not proved. Not changed: not the sharks' file.
- Not made: claspers, the blacktip's teeth (mouth shut). Both flanks share one map, so the spots are mirrored.

## Guesses
Body widths (read off front views), fin droop and bend, colours (by eye), distance from the glass, amount of bend in a turn, blacktip's speed and beat (.85 m/s, .86 Hz), giving-way distances. Sources of the outlines are named at the top of `bigtank_shark.py`; all photos in scratch `rows.json`.

## Putting them in a film
`bigtank_film.main` can't yet: it builds `Skin(m.kind)` and calls `m.step(dt)`. For sharks: `skin = SharkSkin(s.kind)`; each half-frame `s.step(dt, mantas + sharks)`; add `(skin, s.body(skin.mesh["points"]), s.A)` to `picture()`'s list. Scratch `clip.py OUT from to` does this for `glass_pass()`.

## Running when this was written (detached; each ends itself within 25 min)
- PID 528852 (python 530095): `sim.py all`, log scratch `sim2.out`; then `d2.mp4`, log `d2.log`, marker `d2.end`.
- PID 528850: waiting for a job slot; `d1.mp4`, log `d1.log`; then `sandtiger-4.png`, log `sandtiger.log`, marker `d1.end`.

## Next step
Read `sim2.out`, line "skin to skin with a manta": the first figure must be above 0. If the file is empty: `aquarium/tools/bigtank_cpu.sh python <scratch>/sim.py all`. Then look at `sandtiger-4.png` and `blacktip-3.png`, join `d1` and `d2`, and watch the clip.
