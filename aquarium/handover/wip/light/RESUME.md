# Light and shadows: where the night builder stopped (23 Dec 2026, 23:01)

All from the repo root, with the lead's go for the lock. Never kill a render half way. No shadow test and no `turn.py` has run yet: these copies are compiled, not run.
Pictures land in `<workspace>/renders/unreal/`.

## 1. Done live (24 Dec, the lead)
Both Lab windows photographed on the running reef at daylight 0.95, 0.7, 0.45, 0.35, 0.28, night, and wind at 100%. The beams (`shafts`) at a low sun washed the right window out: now about 1.0 all day
(were up to 2.8), and the water at 16.5 is less red. Midnight is unchanged. Tests: `aquarium/service/tests/test_daylight.py`, `test_breeze.py` (27 pass).

## 2. Do the animals cast shadows? (the owner's question; unproven)
```
flock /tmp/aquarium-unreal.lock bash aquarium/handover/wip/light/pair.sh aquarium/handover/wip/light/runs1.txt     # then runs2.txt, runs3.txt, one hold each
~/.venvs/sm-aquarium/bin/python aquarium/handover/wip/light/diff.py a70 a70n 59      # light lost, with against without the animals: /tmp/diff_a70_59.png
```
`shadow.py`: fixed poses over the open sand at x 5.2, z -3.6, in pools like the live ones; every run has a twin without animals (`--none`). The fish's heading (yaw) is a guess: check it in the first picture.
- runs1: sun at 70 and 45 degrees; frames 0 and 59 show whether the shadow moves with the animal.
- runs2: `t` against `tr` is fault 1, `b` against `bc` is fault 2. runs3: moonlight, and the cost of a school of 300 (shadows on, off, with each setting).

**Suspected fault 1** (from the engine's source, not seen): in every frame in which the sun turns, small things lose their shadow. A turned light makes the shadow map "uncached", and that path drops
all under `r.Shadow.RadiusThreshold` (0.04 in our quality; a 6 cm fish at 4 m is far below). On auto that is 2 s at each step. Try `r.Shadow.RadiusThreshold=0.003`, or `r.Shadow.Virtual.NonNanite.UseRadiusThreshold=0`.
The lead's other idea: turn the sun a little all the time, at a cost to be measured.
**Suspected fault 2** (likewise): the beams read coarse shadow levels, which are not redrawn for what moves, so the shark's shadow in a beam may be missing or stick. Try `r.Shadow.Virtual.MarkCoarsePagesDirectional=1` (2 is the default).
What works goes into `COMMON` in `aquarium/unreal/Python/aq_quality.py`. If small fish cost too much: shadows only on the big ones and near the sand, with the numbers to the lead.

## 3. What a turning sun costs
`turn.py 1280x720 40` under the lock: the same clip with the sun still and turning. On auto the sun turns during 1.5% of the day, 6% of the worst hour (`steps.py`, computed).
Don't use `aquarium.tools.bench` on PC22: it starts a second Unreal, and on the 4060.

## Also open
The soak on the live service (command in `night-and-soak.md`; not started). "Breeze" beside daylight: the sea builder makes it, 0 to 1, "auto" worked out in the service.
