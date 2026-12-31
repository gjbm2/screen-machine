**Finished 24 Dec, 22:06. The figures and the state are in `aquarium/handover/big-tank-turtle.md`, section 9; below is how it stood at the restart.**

# Turtle propulsion helper, parked 24 Dec about 19:30 (PC restart)

Task: round four, the green turtle on its own flippers. Not switched on live. Nothing committed by me. No job of mine is running.
Files changed: aquarium/tools/bigtank_turtle_swim.py, bigtank_turtle.py (TWIST, FEET, TRIM for `own`), bigtank_turtle_life.py (glide column), aquarium/service/tests/test_swim.py, turtle_plain.py (numpy twin), aquarium/handover/big-tank-turtle.md section 9 (its table and breath/turn/start text are BEHIND this file), wip/big-tank/turtle-twist.patch (shader; not applied; must go in and be published before switching on), wip/big-tank/turtle-round4/.

## Figures (life12: 4 lives of 15 min, room 10.5/-15; before the plunge and the last sand edit)
straight 0.48 m/s, 8.4 beats/min, nose -2.3, 3.45 lengths a beat, gliding 56 % | wander 0.49, 12.2, -1.7, 2.42, 40 % | turning 0.50, 20.4, +1.2, 1.48, 7 % | glass 0.37, 9.7, -1.0, 2.27, 41 % | close to it 0.26, 6.7, +0.1, 2.34, 53 % | breath 0.53, 17.4, +3.9, 1.83, 26 % | all but rest 0.46, 12.4, -0.7, 2.24, 38 %.
Sideways > 0.10 m/s: 4.4 % of the time, most 0.43 m/s (once, cause not traced). In a window 67 %, longest gap 65 s, close passes 3.7 per 10 min. Large room 16/-19: 53 %, 89 s, 2.3.

## Faults and causes
- START: fixed. Cause: at no speed the down stroke of the outer front flippers pushes 24 N up for 10 N forward, ahead of the middle. Front edges go down before the stroke (FIRST), strokes grow gently (SWELL 2.0). Nose -7.9..+9.2, 0.31 m/s at 9 s.
- HARD TURN: fixed. Outer flipper quicker (HURRY 1.6), inner held out, less lean (UPRIGHT .7): asked 35 deg/s gives 31.9, radius 0.92 m. Source: 250 kg green turtle, up to 40 deg/s, 0.7 lengths (Licht, MIT/WHOI thesis 2008-13; from a search summary only, the PDF refused download).
- DIVE: remedy built, NOT YET RUN. Its wish was right (down); the weight it took on to sink turned its nose up at no speed. Weight removed. Real film (youtube REpcvnGY958 at 28 s, 53gHd3N8m-o at 5 s): fast UP stroke, head down, 40 deg nose down in 1-2 s, then down strokes. Driven from outside (tipover.out) two quick full beats gave -19 deg in 3.5 s, 1.3 m down in 5.5 s. Now in the reflex: PLUNGE 1.35/s, PLUNGE_FROM .5, PLUNGE_S 2.5. Real ones reach 40; mine about 20.
- SAND: test_bigtank with the turtle on, 9 passed, 1 failed (tbig5.out): 2.2 cm into the sand. Which animal: not traced; likely this turtle lifting off with FIRST on. FIRST now scaled by `room`; NOT YET RUN.

## Tests
test_swim.py: 18 passed (tests9.out) before the plunge; since then the plunge is in the twin test and a dive check in the breath test: not run.
Limits against the committed a4d110003: start 10.5 deg, turn > 30, head out > 1.0 s are the committed ones. Changed: cruise 0.36 -> 0.56 m/s and 1.3-1.7 -> 2.1-2.7 lengths a beat (the round's aim). The turn is now asked for from the cruise at 25 s, in its own test.

## Next, in this order (coordinator's word first: nothing that computes until they write)
Scripts name the old scratch folder in scratch_scene.py (SC): point it at this folder's scene/big-tank.json. P=aquarium/handover/wip/big-tank/parked/turtle ; R="aquarium/tools/bigtank_cpu.sh --sim env PYTHONPATH=.:$P"
1. $R python -u $P/plunge.py          (three dives, five settings: pick PLUNGE_S, PLUNGE)
2. $R python -m pytest -q -p no:cacheprovider aquarium/service/tests/test_swim.py
3. $R python -u $P/sandwho.py          (which animal, which part, in the sand)
4. $R python -m pytest -q -p no:cacheprovider -p scratch_scene aquarium/service/tests/test_bigtank.py
5. $R python -u -m aquarium.tools.bigtank_turtle_life --seeds 4 --minutes 15      and with --room=-16,16,-19
6. $R python -u -m aquarium.tools.bigtank_meet --scene aquarium/handover/wip/big-tank/publish/big-tank.json --propel shark,turtle --seeds 3,5,7
7. $R python -u $P/film4.py plan ; then film4.py draw OUT.mp4 T0 T1 SEED: 40 s with a breath and dive, beside the two clips above
8. bring big-tank-turtle.md section 9 up to date, then the final report.
At most two jobs in the line at once.
