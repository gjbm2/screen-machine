# Schools

24 Dec 2026, PC22. Model and sources: `research_notes/Aquarium animal motion/{model,schools-and-predators}.md`; for thousands of fish `research_notes/Aquarium views/kelp-and-school.md` part 2.
Replaces the note of the same name. **Nobody has yet watched the big schools drawn by Unreal.**

## Which file does what (`service/world/`)

| File | Job |
|---|---|
| `school.py`, `company.py` | The rule for groups up to about 120: who is near whom, turning, spacing, and fear (calm, alert, escape, rest). Residents and visitors |
| `shoal.py`, `shoal_core.py` | Big schools, 120 to 1,000 here, compiled. One plain rule, neighbours from a grid; made for the sardine view too |
| `streams.py` | Routes through the tank (`KINDS`), what a visit may stop for (`MOODS`), and `Pass`, a visit of a small group |
| `programme.py` | When they come and how many. Routes are worked out beforehand, a small piece at a time |

Nothing is staged: holes, splits and closing up come out of the rules, and no animal is sent to meet another.

## How often
The fusiliers' own clock, 4 to 10 minutes and a quiet minute after any visit. How many come is drawn log-uniform between 40 and 1,000 (`SIZES`): as many schools of 50 to 100 as of 500 to 1,000. More than 120
come as a river, a third of those over 200 as a school that hangs far off and goes round. By day, an hour: 8 visits of fusiliers, 5 of them more than 120 fish, 3 of 300 or more, 1.3 of 600 or more
(480 hours of the programme's clocks). A river goes through both windows and is on for 80 to 135 s; each window shows 100 or more of it for 20 to 45 s. A far school hangs for 2 to 4 minutes, mostly in one window.
`big_school` has no clock; it is there to be asked for.

## See one
`POST /api/v1/event {"name": "big_school"}` on the aquarium service: 1,000. Without the renderer, on the processor (`taskset -c 14-19 nice -n 19`):

    python -m aquarium.tools.school_film out.png --events big_school@0 --start 10 --secs 60 --every 5 --screens devtest-l devtest-r --x -11 11 --z -11 0 [--mp4]
    python -m aquarium.tools.school_numbers river 1000

## A school in a new scene
1. **Species** (`species.json`): `controller: visitor`, `count` and `capacity` as many as may ever come, `cruise`, `turn`, `length`.
2. **Small group**: its `school` dials: `ell` how far it looks (body lengths), `noise` and `align` (low align: a loose cloud; high: a school), `sep`, `react` (metres at which it flees), `menace`, `limit` rad/s.
3. **Way through**: an entry in `KINDS`: `depth` behind the glass, `height`, `clear` (metres off rock), `tube` and `length` of the group, `look` (metres ahead, and so how wide it turns), `pause`, `haze` (how often it comes out of the blue).
   `big=True`: a big school. Girth and length then follow from the number of fish; `tube` is only the core that keeps clear of rock.
4. **When**: `GAPS_MIN`, `FIRST_MIN`, `SIZES` in `programme.py`; by night `visits` in `day.yaml`.
5. A scene that is not a reef can use `Shoal` alone. It needs of the world: `animals`, `terrain` (`arrays`, `distance`, `to_height`), `windows.sees`, `school.menace`, `rng`, `t`, `tick`; and `flown` set for its rows, so that `Animals.move()` leaves them alone.

Dials of a big school, top of `shoal.py`: `APART`, `CLOSE` (spacing at ease and in fear), `FLEE_M`, `FLAT`, `LONG` (the river's shape). In `shoal_core.py`: `LATE_S`, `AGAIN_S`, `FAINT` (how a start travels), the wander in `think`.

## Measured
On the new reef, both windows, 24 Dec, the PC busy (load 11 to 20); fuller lists in the tests.
- **A step with the 1,000 in**: p50 6.1, p99 9.4 ms (best of 6 runs of the same 5 s); the residents alone 3.6 and 6.0. The school itself takes 1.8. One run by itself on the shared cores: p99 22 ms, without a school 19.
- **Rivers of 130, 300, 1,000**: to the nearest 1.29, 1.24, 1.18 lengths (anchovy at sea 1.2 +- 0.3), the closest hundredth 0.83 to 0.72; order 0.87 to 0.90; none through rock (nearest 0.15 m), none in or out in sight.
- **In sight at once** of 1,000: 430 to 590 in the left window, 680 to 720 in the right.
- **A shark through the 1,000**: nobody nearer than 0.91 m, the start runs through 880 of them, the halves close behind it in about 5 s (film from above).
- **Ways found**, of 100 drawn: river and far school 100, fusiliers 62 to 81, trevally 75, shark 75 (4 before), rays 68.

## Learnt
- Points to swim by must be drawn in open water, and in order: drawn blind, most lay in the bommies or behind the animal, and 96 of 100 shark's ways were refused. Smooth a route by the metre, not by the point.
- Whatever sets a fish off must restart its rest clock (`shoal_core.think`): without that every fish that had shied once was deaf for good.
- numba's cache folder is named after the files whose pieces others inline (`compiled.SOURCES`); a change to `company`, `shoal_core`, `way` or `window` recompiles only that file.

## Open
- The picture: the 1,000 in Unreal, the check table of `kelp-and-school.md` section 7, the 4060's frame time with them, what hidden instances cost.
- The reef's visitors still cross by places drawn in front of the windows (`streams.in_sight`, `open_water`), as they did before the big schools. The owner's ruling of 24 Dec is that no animal knows where the TVs are; the
  big tank's answer is more life. Not changed here.
- Encounters: visits still keep out of each other's way (`QUIET_S`), so a shark meets a school only at the edges of a visit. With clocks that do not wait for each other they would meet by themselves; the school's answer to a
  shark is built and tested (`test_a_big_school_opens_for_a_shark`), only the clocks are to be changed. The hunt as written (commit a878fac3b, `new/hunt.py`) told the prey to stop and wait: against the owner's ruling of 23 Dec, so it is left out.
