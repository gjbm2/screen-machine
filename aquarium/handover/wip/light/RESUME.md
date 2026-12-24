# Light and shadows: where the night builder stopped (23 Dec 2026, 23:01)

All from the repo root, with the lead's go for the lock. Never kill a render half way. No shadow test and no `turn.py` has run yet: these copies are compiled, not run.
Pictures land in `<workspace>/renders/unreal/`.

## 1. Done live (24 Dec, the lead)
Both Lab windows photographed on the running reef at daylight 0.95, 0.7, 0.45, 0.35, 0.28, night, and wind at 100%. The beams (`shafts`) at a low sun washed the right window out: now about 1.0 all day
(were up to 2.8), and the water at 16.5 is less red. Midnight is unchanged. Tests: `aquarium/service/tests/test_daylight.py`, `test_breeze.py` (27 pass).

## 2. The animals cast shadows: seen (24 Dec, the lead)
`shadow.py` on the open sand, each picture against a twin without the animals (`pair.sh`, `diff.py`). Sun still and turning alike: the ray's shadow with its whole tail, the shark's, clear streaks from
20 cm fish, small faint marks from 6 cm chromis. Neither suspected fault is there: `r.Shadow.RadiusThreshold`, `UseRadiusThreshold` and `MarkCoarsePagesDirectional` change nothing that shows, so none is set.
A sun that turns for a second and stops (`--turn 60:120`) leaves no step in the brightness. What does go up and down by a third in the shade, about once a second, is a beam drifting past; it does so with a still sun.
Not drawn: moonlight and the cost of a school's shadows (`runs3.txt`); the live reef holds 60 with 1,445 fish, shadows on.

## 3. What a turning sun costs
`turn.py 1280x720 40` under the lock: the same clip with the sun still and turning. On auto the sun turns during 1.5% of the day, 6% of the worst hour (`steps.py`, computed).
Don't use `aquarium.tools.bench` on PC22: it starts a second Unreal, and on the 4060.

## Also open
The soak on the live service (command in `night-and-soak.md`; not started). "Breeze" beside daylight: the sea builder makes it, 0 to 1, "auto" worked out in the service.
