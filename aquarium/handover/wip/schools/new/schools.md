# Schools and predators

23 Dec 2026, PC22. Model and sources: `research_notes/Aquarium animal motion/{model,schools-and-predators}.md`, and for thousands of fish `research_notes/Aquarium views/kelp-and-school.md` part 2.

**State.** Written, tested and watched in simple films from above and through the window. **Nobody has yet watched the big schools rendered by Unreal.**

## Which file does what (`service/world/`)

| File | Job |
|---|---|
| `school.py`, `company.py` | The rule for groups up to about 120: who is near whom, turning, spacing, and fear (calm, alert, escape, rest). Residents and visitors |
| `shoal.py`, `shoal_core.py` | Big schools, about 120 to 1,000 here, compiled. One plain rule and neighbours from a grid; made for the sardine view too |
| `streams.py` | Routes through the tank (`KINDS`), what a visit may stop for (`MOODS`), and `Pass`, a visit of a small group |
| `hunt.py` | Trevally working a fusilier school |
| `programme.py` | When things happen, how many come, and routes worked out beforehand |
| `brain.py` | Residents; `clouds()` lets plankton eaters rise and spread when calm, and draws them in when they are uneasy |

Holes, splits, the fountain and closing up come out of the rules. Only the hunters are told what to do.

## See one

`POST /api/v1/event {"name": ...}` on the aquarium service: `big_school` (1,000), `hunt`, `fusiliers`, `trevally`, `shark`, `eagle_ray`, `surgeonfish`, `startle`, `cleaning`.
A shark into the big school: `big_school`, and `shark` 12 s later. A hunt's first charge comes 30 to 40 s after the event.

    python -m aquarium.tools.school_film out.png --events big_school@0 shark@12 --start 21 --secs 20 --every 3
    python -m aquarium.tools.school_numbers river 1000

Both run on the processor (`taskset -c 14-19 nice -n 19`).

## A school in a new scene

1. **Species**: `controller: visitor`, `count` and `capacity` as many as may ever come, `cruise`, `turn`, `length`. In `species.json`.
2. **Small group**: its `school` dials: `ell` how far it looks (body lengths), `noise` and `align` (low align: a loose cloud; high: a school), `sep`, `react` (metres at which it flees), `menace` (how much others fear it), `limit` rad/s.
3. **Way through**: an entry in `KINDS`: `depth` behind the glass, `height`, `clear` (metres off rock), `tube` and `length` of the group, `pause` (what it stops for, how often, how long), `haze` (how often it comes out of the blue).
   With `big=True` it is a big school: girth and length then follow from the number of fish, and `tube` is only the core that is kept clear of rock. `river` passes through; `far school` stops and goes round (`drum`).
4. **When**: `GAPS_MIN`, `FIRST_MIN`, `SIZES` in `programme.py`, a name in `EVENTS` (`world/__init__.py`), and by night `visits` in `day.yaml`.
5. A scene that is not a reef can use `Shoal` alone. It needs of the world: `animals`, `terrain` (`arrays`, `distance`, `to_height`), `windows.sees`, `school.menace`, `rng`, `t`, `tick`. Set `animals.flown` for its rows, as `Shoal` does, and `Animals.move()` leaves them alone.

Dials of a big school, top of `shoal.py`: `APART` and `CLOSE` (spacing at ease and in fear), `FLEE_M`, `FLAT` and `LONG` (the river's shape). In `shoal_core.py`: `LATE_S`, `FAINT` (how a start travels), the wander in `think` (how untidy it is).

## Measured
@@
## Open
@@
