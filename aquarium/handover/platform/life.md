# Life: how an animal decides, where it goes, and how it keeps off things and others

**Ready** Thu Dec 24 11:41:01 GMT 2026. Added since the first page: `life.give(bodies)`, `keeps.slope`, `folded`.

Module: `aquarium/service/world/life.py`, its compiled part `life_core.py`. Interface below; it changes only by adding.

Three layers, kept apart:

| Layer | How often | Gives |
|---|---|---|
| **urges** (Python): each animal's own clocks and needs choose a habit; the habit writes *wants* | each animal at most 10 times a second, staggered | a place, a heading, a nose angle, a pace, what it means to touch |
| **the look round** (compiled): for animals that can stop | 10 to 20 times a second | one wanted velocity, clear of glass, bed, surface, set and each other |
| **the bodies** (`fins.py`, `swim.py`: not here) | your substeps | where the animal really goes |

Nothing here moves a body, sets a speed or a position, or knows where a TV is.

## In a world

```python
from aquarium.service.world import life as LF

life = LF.Life(rows, lengths, solids, seed=seed, tank=tank, night=0.0,         # rows: the scene file's species, in order; lengths: every animal's (n,)
               places={"gravel": LF.on_bed(solids, 0, rects)},                 # named sets of places; "open" and "surface" are always there
               habits={"graze": MyGraze()})                                    # your own habits, or your own in place of a common one
life.begin(X, yaw)                                                             # where each starts (life.deal() gives (X, yaw): a free place each)

# every tick of the world (dt = 1/60):
life.step(dt, X, fwd, vel, flow)       # X (n,3) metres, fwd (n,3) unit nose, vel (n,3) m/s in the world, flow (n,3) the water there, or None
life.give(bodies)                      # all it wants, written into fins.Bodies of the same animals in the same order. By hand, or for a body of your own:
#   want  (n,3) m/s through the water, world axes          head (n,) the heading it means to hold, radians: 0 looks away from the viewer (-z), + to the right
#   tip   (n,) nose angle, radians, + up                   alarm (n,) 0 calm .. 1 frightened (fins: urgent)
#   stay  (n,) bool: it keeps that heading whatever way it moves (it hangs, bites, backs, sinks)
#   still, folded (n,) bool: it lies on something, fins folded          show (n,) 0..1 fins spread (fins: spread)
```

`life.step` runs whichever urges and looks round are due on this tick; call it every tick and take the arrays after it.
Yaw and nose: `fwd = (sin(yaw) cos(tip), sin(tip), -cos(yaw) cos(tip))`.

## A kind's row (the scene file)

Only `count` and `urges` must be there. Lengths are the animal's own body lengths unless a name ends in `_m`.

```json
{"name": "ryukin", "count": 5, "rank": [5, 4, 3, 2, 1],
 "keeps": {"pace_bl": 1.0, "hurry_bl": 2.5, "apart": 0.5, "clear": 0.12, "slack": 0.25, "look_s": 1.0, "band": [0.0, 0.5]},
 "fears": {"pike": 0.4},
 "temper": {"spread": 0.25, "rank": 0.4},
 "ground": {"radius_m": 0.25, "at": "stones"},
 "urges": {
   "hang":   {"do": "hang", "weight": 5, "for_s": [1.5, 5], "hop": [0.5, 2]},
   "browse": {"do": "peck", "need": {"rise_s": 25, "at": [0.6, 1.0]}, "first": 1, "at": "gravel", "hop": [0.6, 3], "bout": [4, 9]},
   "look":   {"do": "look_about", "mean_s": 14, "turn": 1.2},
   "see_off":{"do": "see_off", "need": {"rise_s": 40, "at": 1.0}, "first": 4, "within": 1.8, "patience_s": 0.6},
   "sleep":  {"do": "rest", "asleep": true, "first": 5, "at": "gravel"}},
 "night": {"at": [0.45, 0.9], "browse": 0.1, "see_off": 0.0},
 "events": {"feed": {"browse": 1.0}, "shark": {"startle": 0.8}}}
```

| Field | Means | Without it |
|---|---|---|
| `rank` | who gives way to whom, over all kinds: a number for the kind, or one each. Of equals the longer one is above | 0 |
| `keeps.pace_bl`, `hurry_bl` | its easy speed to a place, its fastest: lengths a second | 1.0, 3.0 |
| `keeps.apart` | room it likes to others, skin to skin, lengths. It gives way to its betters; a junior it hardly minds | 0.4 |
| `keeps.clear` | room it likes to glass, bed, surface and set, skin to thing, lengths | 0.15 |
| `keeps.slack` | how loosely it keeps a place, lengths | 0.25 |
| `keeps.look_s` | how many seconds ahead it looks along its way | 1.0 |
| `keeps.girth` | half its thickness, lengths (`[half its width, half its height]` for a flat deep fish) | from the row's `body.outline`, else 0.15 |
| `keeps.slope` | how steep a way it takes nose first, rise over run. A steeper one it rows, as it lies, or takes in a loose curve if there is much height to lose; it likes places that need neither | 0.7 |
| `keeps.close_bl` | the pace at which it draws up over the last two lengths or so, lengths a second: on its side fins, so that it does not circle the place | .75 of the pace its body can keep |
| `keeps.pivot` | where along it, from the snout, the point is that its body calls its place | the row's `body.pivot`, else 0.3 |
| `keeps.band` | the heights it lives at, shares of the water's depth in its tank | [0, 1] |
| `keeps.moves` | `"hover"` (the look round is for it) or `"cruise"` (it cannot stop: its habits write `turn`, `climb`, `speed`; put them through `Ahead`) | hover |
| `fears` | `{kind: metres}`: nearer than this, skin to skin, it is alarmed and flees | nobody |
| `temper.spread` | how much animals of the kind differ: each has its own rate for each urge (log-normal) | 0.25 |
| `temper.rank` | the top of the kind is this much livelier than the bottom (log) | 0 |
| `ground` | it has ground of its own round a place, dealt well apart from the others' | all the tank |
| `night.at` | between which darknesses each one's own bedtime lies | [0.4, 0.8] |
| `night.<urge>` | that urge's rate in the dark (above 1 for an animal of the night) | 1 |
| `events.<name>` | what an event stirs in this kind: urges nearer their time, or a fright | nothing |

**An urge** has a time, and a habit that it calls (`do`; without it, its own name).

| Its time | |
|---|---|
| `gap_s: [lo, hi]` or `mean_s: x` | a clock, set again when the habit ends. It runs only while the animal is at ease (doing something without a clock), unless `always` |
| `need: {rise_s, at}` | a need: 0 to 1 in `rise_s`, all the time. Ripe at `at` (a range: drawn anew each time). Spent when the habit ends |
| `asleep: true` | while the animal is asleep |
| none of them | an idle thing to do. When nothing is ripe one of these is drawn by `weight` |

`first` (0): which comes first among ripe ones. An urge more urgent (`first` higher) than what the animal is doing breaks it off; of equals one is drawn by `weight` (1).
`again_s` ([2, 5]): how soon it looks again after it looked and the thing was not possible. All other names are the habit's own numbers.

## The common habits

| Habit | Its numbers (default) |
|---|---|
| `hang`: goes to a place, stays there | `at` ("open"), `hop` [0.5, 3], `for_s` [2, 6], `stays` (0.3: the chance it stays where it is), `tilt` ([0, 0] rad, nose) |
| `roam`: some places in turn | `at`, `hop` [2, 8], `stops` [1, 3], `pause_s` [0, 1], `pace` 1 (of its own) |
| `peck`: a bout at a surface | `at`, `hop`, `bout` [3, 8], `on_s` [.2, .5], `off_s` [.3, .9], `next` [.1, .5], `back` 0.15 (0: it does not back off), `steep` 0.9 rad: how far its nose can point down; `square` 0.75: how squarely it comes at the surface (cosine: a ball of a fish needs .87, or its belly is there first); `reach` 0.04: how near its mouth must be, beyond the thickness of its lips. `swing` 0 rad: how far its body swings round its mouth while that holds on. For one that works just over the grains: `into` below 0 (its mouth that far off them) and a wider `reach`. A `peck` is noted only when the mouth is there |
| `look_about`: turns where it hangs | `turn` 1.2 rad, `for_s` [1, 3] |
| `see_off`: at a junior that is too near for too long | `within` 1.5, `patience_s` 0.5, `manner` "dash" or "show", `for_s`, `show_s`; `whom` [kinds] (its own) |
| `yields`: leaves a senior that stays too near | `after_s` 2.5, `hop` [0.8, 1.6] |
| `breathe`: up to the surface and down again | `for_s` [1, 3], `under_m` 0.02 |
| `rest`: lies up somewhere until its time is over | `at`, `hop`, `for_s` (none: while it sleeps), `on` false (true: lies on it) |
| `cruise`: for one that cannot stop | `tau_s` 12, `sway` 0.2 rad/s, `pace` 1 |
| `flee` | always there; you give no urge for it. `for_s` [.6, 1.5], `hop` [1.5, 3.5], `away` 2.5, `across` 2 (how much it leaves along the line of the attack, and how much aside from it): a kind's own numbers under `urges.flee` |

`hop`: how far off the place may be, least and most, lengths. All that choose take `near`, `ahead`, `level`, `group` (how much it likes a place near it, ahead of its nose, at its own height, by its own kind: 0 to 3 or so)
and `patience_s` (3: blocked this long, it thinks of something else), `most_s` (12: the longest it tries to get there).

## A habit of your own

```python
class Out(LF.Habit):
    """A clownfish's dash out of its anemone for a speck."""
    def begin(self, life, i, u):                    # u: the urge's numbers. Look first: False = not now
        k = life.choose(i, life.places["specks"], u)
        if k < 0:
            return False
        life.go_to(i, life.places["specks"].at[k], pace=1.6)
        return True
    def go(self, life, i, u, dt):                   # True while it is still at it
        return not (life.there(i) or life.gave_up(i, u))
    def stop(self, life, i, u):                     # optional: it ended or was broken off
        life.note("out", i)
```

What a habit may write (nothing else): `life.spot[i]` (3) where its middle would be, `life.go[i]` m/s, `life.face[i]` (nan: as it swims), `life.pitch[i]`, `life.avoid[i]` (1 keeps clear of the set .. 0 means to touch it),
`life.after[i]` (the animal it goes at, else -1), `life.show[i]` (0..1: fins spread), `life.work[i]` (0..1: its mouth is busy); or, for a cruiser, `life.turn[i]` rad/s, `life.climb[i]` rad, `life.speed[i]` m/s.
Its own notes for the time it lasts: `life.mem[i]` (a dict, emptied at each beginning).

What it may ask: `life.X, fwd, vel, L, tank, rank`; `there(i)`, `gave_up(i, u)`, `asleep[i]`, `alarm[i]`; `gap[i]`, `near[i]` (nearest skin, whose), `crowd_s[i]`, `senior[i]` (a better too near, how long), `close_s[i]`, `junior[i]`;
`blocked[i]` seconds; `choose(i, places, u)`; `room(i, points)`, `way(i, point)`.
What it may do to others' feelings: `life.startle(j, cause_xyz, how=1.0, after_s=0.12)`. Never their wants.

## Asking, counting

- `life.event(name) -> bool`: `"<kind>_<urge>"` makes that urge ripe in one animal of the kind; a name of the rows' `events` stirs all of them, each in its own time. It is taken up when the animal can.
  Only an animal that could ever take it up is asked: if the urge's habit names a set of places (`at`, e.g. the goldfish's `"ways"`), its own tank must have some of them
  (`life.can(i, urge)`). False when no such animal is free. An event's stir of an idle urge skips the same animals (25 Dec, run 5: before, an ask could go to a fish in a tank
  without the place and wait for ever).
- `life.startle(i, point, how)`: anything that frightens and is not an animal here.
- `life.note(what, i, loud=False)`; `life.counts[(kind, what)]`; `life.history` (loud ones, time, kind, what, i); `life.spent()` share of time in each habit by kind; `life.on` what each is doing.
- **`life.news()`**: what happened since you last asked, `[(t, what, i)]`. For what follows from a deed: a bubble trail from a bird that has just gone under, a puff of sand at a peck.
- `life.set_night(level)`; `life.report()`.
- A Life can be pickled (aquarium/tools/kept.py keeps worlds that way): brought back, `hang` and `stay` are views of `flags` again (`Life.__setstate__`, 25 Dec, run 5).
  A scene's own `__setstate__` that did this by hand (home_reef.py, terrarium.py) is no longer needed and does no harm. If a scene keeps a view of one of its own arrays,
  it still needs its own (kept.py says so: "goes on differently after n ticks").

## With animals that cannot stop

- A cruiser with habits here: `"moves": "cruise"`. Its senses (`gap`, `near`, `alarm`, `junior`, `senior`) come from the look round; what it wants, `turn` and `climb`, goes through its `Ahead.steer` first.
- An animal steered by its own code (a shark): give it a row all the same, `"moves": "cruise", "urges": {}`, and its place, nose and velocity in `X`, `fwd`, `vel`. The others then see its track, fear it and give way to its `rank`.
  One that cannot stop should have the higher rank: whoever can stop gives way.
- `life.seen()`: its animals as `Ahead` reads everybody (`pos, yaw, pitch, bank, w, speed, rank, half, lag, steering`): `Ahead(sharks + life.seen(), sand, air)`.

## What it needs of the others

- `solids.py`: the distance to the nearest thing and the way out of it, at a point of a tank, compiled, from one tuple of arrays. The bed's height at (x, z). The tank's box.
- `fins.py`: takes `want`, `face`, `tip`, `urgent`, `stay`.

## Learned on the way (24 Dec)

- **Read the film's figures first, then set the habit.** The goldfish's notes say nose 20 to 35 degrees down and the mouth 1 to 3 cm off the grains; mbuna stand on the stone at 45 to 90 degrees and swing round their mouth. Both are `peck`, with other numbers.
  `aquarium/handover/wip/platform/life/film_figures.py` measures those figures on ours; `casts.py` there has both casts to copy from.
- A round fish's belly is at the bed before its mouth: hold it off (`into` below 0) or tip it further than its shape needs.
- A need, not a mean time, for quarrels: a clock runs only while the animal is idle, a need always, and it cannot act twice in a row.
- Bodies lean and creep only as hard as they are asked to. `peck` therefore tries harder while its mouth is short of the spot; a habit of your own that must touch something should start from it.
- `real.py`, `film.py`, `close.py`, `quarrels.py`, `study.py` in the same folder: a cast on real bodies, measured, filmed, one animal close by, every seeing-off, the table over seeds and nights. None of them is needed by a world.

## How it is proved, and what is not (24 Dec, 16:05)

On `fins.py`'s real bodies, 4 seeds of 3 minutes at each night level; bracketed: the spread between seeds. Milliseconds were read on a full, shared machine: they compare, they are not a cost.

| | Goldfish (5), day | Cichlids (16), day | Night 1, both |
|---|---|---|---|
| Time in each habit | browse .78 (.06), hang .08, roam .07, look .03 | graze .60, hang .15 to .33, cross .02 to .19 by kind | asleep 1.0 |
| Pecks, each, in 10 min | 83 (6) | 101 to 109 | 0 |
| Sees off, each, in 10 min | 1.8 (.9) | zebra 3.6, lab 3.0, demasoni 1.0; the notes say 2.1 to 3.3 for zebras | 0 |
| Alarmed, share of time | .004 | .006 | 0 |
| Touches, each, a minute | bed 19 (belly and fins on the gravel as it browses), glass 1.7, each other .30 | stone 29 (the bites), glass, back and end 1.0, each other .26 | nearly none |
| Longest stretch with nothing new | 2.8 s | 0.25 s | 126 s, 17 s |
| ms a tick, life beside bodies | .34 beside .82 | .65 beside 1.7 | .15, .30 |

At night 0.5 the goldfish do much the same as by day; the cichlids quarrel a little less and one in five zebras is asleep.

**It keeps its place** (`circles.py`; asked by fins.md): of 94 long hangs, 15 to 25 s after coming to rest, 3 strayed more than .2 lengths, all of them cichlids. Before 15:10, 8 of 30 goldfish did: they slid off slowly, swam round to go back, and slid off again. Now `hang` takes the place where it has come to lie.
**It makes way** (`shark.py`, simple bodies): a shark of .4 m at .3 m/s straight through five hanging fish, 10 seeds: 2 of 50 brushed, by 3 mm at most (10 of 50 before 15:30, by up to 28 mm).

**Beside the living-room reef's own minds** (`home.py`: its clownfish and tangs on its own bodies, 5 minutes, 4 seeds, by day; least to most over the seeds, an hour, each animal):

| | Its own minds | Life | |
|---|---|---|---|
| clownfish out for a speck | 200 to 240 | 204 to 260 | alike |
| clownfish sees off its mate | 36 to 96 | 76 to 96 | alike, steadier |
| clownfish at a tang; tang sent off | 48 to 136; 36 to 96 | 44 to 52; 44 to 56 | the low end |
| clownfish moves aside for its better (dodges, gives way) | 304 to 384 | 380 to 432 | a little too many |
| within 13 cm of a crown, share | .79 to .88 | .78 to .83 | alike |
| tang grazes; laps | 112 to 164; 96 to 108 | 164 to 184; 92 to 108 | grazes a little more; two tangs, so 12 is one event |
| tang hangs; at a cleaner | 8 to 20; 4 to 16 | 24 to 52; 16 to 32 | **too many** |
| tang pecks | 404 to 596 | 212 to 360 | the reef counts by a clock, life only when the mouth is there |
| speeds, L/s | 1.2 to 1.4; .90 to .93 | 1.3 to 1.5; .82 to 1.0 | alike |

So most counts are within the reef's own spread or just past it, not all: whoever moves the reef over takes `home.py`'s numbers and brings down the tang's `hang` and `clean`.

**Looked at** (grey films, `<workspace>/platform/life/goldfish.mp4`, `cichlid.mp4`, close-ups beside them; made before the last two mends above): goldfish browsing, turning and roaming read as animals; so does a lab at the stone, and a zebra that turns in a C at a lab, which curls away and leaves.
What gives the machine away: all five goldfish keep to the gravel for ten seconds on end and the upper water is empty; the cichlids stay nearer to the stone than the notes ask (.94 of the time within 10 cm; notes .6 to .7).

**Tried on simple bodies only:** `breathe`, `cruise`, `rest` lying on a thing, a shark among hoverers, `seen()` with a stand-in, not with the real `Ahead`.
