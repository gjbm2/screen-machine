# Running a scene: World and Cast, a tank for each TV, the checks, the counter, kept worlds

**Ready** 11:18, 24 Dec: `base.py`, `tanks.py`, `test_scenes.py`. `encounters.py` and `kept.py` too (14:43).
Names and shapes change only by additions. A complete small scene that runs through the runner's own process: `Twenty` in `test_scenes.py` (twenty fish on `swim.py` in two tanks, 60 lines).

| Module | What |
|---|---|
| `aquarium/service/world/base.py` | `Cast`, `World`, `events(view)`, `write_bodies(...)` |
| `aquarium/service/world/tanks.py` | `tanks(views, shells, size=1.0)` |
| `aquarium/service/tests/test_scenes.py` | the checks every world must pass: one line adds a scene |
| `aquarium/tools/encounters.py` | what each TV sees in an hour |
| `aquarium/tools/kept.py` | `world_at(...)`, `tape(...)`: for films and sheets |

## A whole scene, in few lines

`aquarium/scene/cichlid.json` holds the numbers; `aquarium/service/world/cichlid.py`:

    from aquarium.service.world import base, tank_shell as TS
    from aquarium.service.world.tanks import tanks

    VIEW = "cichlid"
    EVENTS = base.events(VIEW)                    # the file's `events`, for exhibits/cichlid.yaml

    class Cast(base.Cast):
        view = VIEW                               # reads aquarium/scene/cichlid.json

    class World(base.World):
        Cast = Cast

        def build(self):                          # the set, the bodies, the minds, where each begins
            self.tanks = tanks(self.views, [TS.read(t["shell"]) for t in self.scene["tanks"]])
            self.origin = np.array([t.origin for t in self.tanks])       # a tank's own frame -> the world: add it
            who = self.cast.slots("mbuna")        # a slice of all the slots
            self.L = self.cast.length[who]        # metres
            ...

        def live(self):                           # one tick, self.dt seconds: your own order, your own substeps
            ...
            self.note("chased", slot)             # counted, and kept in the history (quiet=True: only counted)
            self.touch("glass")                   # a real contact, counted

        def write(self, records):                 # your bodies into the ready arrays
            at = self.origin[self.tank_of] + self.swim.X          # world metres
            base.write_bodies(records["mbuna"], at, self.swim.R, phase, amp, bend, pect, pamp, k)

        def ask(self, species, what):             # an event: species "mbuna", what "chase"; True if somebody does it
            ...

`exhibits/cichlid.yaml`: `world: aquarium.service.world.cichlid:World`, `cast: aquarium.service.world.cichlid:Cast`, `events: aquarium.service.world.cichlid:EVENTS`.

## The scene file: `aquarium/scene/<view>.json`

    {"events": ["mbuna_chase", "pump_gust"],
     "settle": 60,                                             ticks lived before the first message (default 30)
     "settings": {"tank_size": {"least": 1, "most": 3, "start": 1}},      what may be changed while it runs
     "seen": {"close": 0.12, "squash": 1.36},                  for the counter
     "species": [{"id": 0, "name": "mbuna", "mesh": "/Game/Aquarium/Cichlid/SM_Cichlid_Mbuna", "count": 14, "capacity": 24, "wpo_cm": 3,
                  "length_range": [0.07, 0.11], "variants": 4, "extra": 2, ...anything of your own...}]}

| In a row | Means |
|---|---|
| `id`, `name`, `mesh`, `count`, `capacity`, `wpo_cm` | must be there |
| `length` | metres: one number, or a list with one for each animal |
| `length_range` | `[least, most]` in place of `length`: drawn from the seed |
| `variants` | how many looks the mesh has, dealt in turn (0, 1, 2, 0, ...); or `variant`: a list, one for each |
| `scale_per_m` | an instance's scale for each metre of length: 1 (left out) for a mesh one metre long |
| `extra` | how many numbers beyond the record (0 to 64) |

The rest of a row, and the rest of the file, is the scene's: `self.scene`, and `self.cast.by_name["mbuna"]`.

## Cast(seed, scene=None)

`scene`: None (the view's own file), a path, or a dict already read (tests, trials).
`.scene .species` (rows, by id) `.by_name .first` (id -> first slot) `.n .seed` (per slot) `.length` (per slot, metres) `.kind` (per slot: its row's place in `.species`)
`.slots(name)` -> slice `.rows()` -> [(slot, row, its place in the species)] `.roster() .control_list()`.
One hook: `members(row)` -> dict with any of `length`, `scale`, `variant` (each `count` long), `tint` (count x 4, 0 to 255), where the row's own numbers do not say it.

## World(scene_dir=None, seed=0, views=None, night=0.0, scene=None)

Ready before `build()`: `self.cast .scene .seed .rng .views` (a list, never None) `.night .settings` (name -> value now) `.t .tick .dt` (1/60) `.teleported` (per slot).

| You write | |
|---|---|
| `build()`, `live()`, `write(records)` | must |
| `ask(species, what) -> bool` | if the file has `events`. For "pump_gust", where no species is called pump: `ask("pump", "gust")` |

| Only if you need it | Left out |
|---|---|
| `doing()` -> {slot: word} | nobody is said to be doing anything. Feeds `report()["on"]` and the counter |
| `changed(name, value)` | called when a setting has changed (not at the start: `build()` reads `self.settings`); `self.settings[name]` already holds it |
| `surge()` -> 8 numbers | zeros |
| `shapes()` -> rows for `shapes.pack_shapes`, or `(rows, width)` | no SHAPE part. With bubbles give both: `return my_rows + self.air.rows(), self.air.width` (while nothing is under water there is no row to take the width from) |
| `stats()` -> dict | what else belongs in the report |
| `bodies()` | for the counter: made from `write()` and the lengths |

Ready to use: `note(what, who=-1, quiet=False)`, `touch(what, n=1)`, `self.teleported[slots] = True` (dealt a new place: not blended).
A record starts with the teleport flag set where it should be; `rec["flags"] |= P.HIDDEN` hides one.

**Settling** is ordinary life: `t` runs on, and then the counts, the touches and the history start from nothing.
**Settings.** `setting(name, value)` comes from the service. It is held between `least` and `most`. A name the file does not have, or a value that is no number, changes nothing and is
listed in `report()["ignored"]`. How many animals there are is not a setting here: the roster would no longer fit. That is a new world, and the service's to make.
**Do not call anything `self.water` unless it can be given `.swell`:** the runner sets `world.water.swell` on every scene that has a `water`. The base says so at once if it cannot.

**One file, read by both.** The runner's parent makes the Cast from the seed alone, and the child makes the World. Both read `aquarium/scene/<view>.json` in the repo, and `scene_dir` is never looked in for
it: the numbers belong with the code that reads them, and the published slot is on /mnt/c. Large files made with the level (a rock's shape) are still read from `self.scene_dir`, in `build()`.

## write_bodies(rec, X, R, phase=0, amp=0, bend=0, pect=0, pamp=0, k=None, x=None)

One species, all at once, compiled. `X` (n, 3) world metres; `R` (n, 3, 3) axes as columns right, up, tail (swim.py's); `phase`, `pect` turns, any number;
`amp`, `pamp` 0..1; `bend` -1..1; `k` (n, 3) -1..1; `x` (n, extra) -1..1. A number stands for all. Clipped and rounded here.
The turn's sign is the big tank's: w is never negative. A body whose place or axes are not numbers is hidden instead of sent.

## tanks(views, shells, size=1.0) -> [Tank(origin, shell, views)]

Left to right. `shells`: one `tank_shell.Shell` for each tank, or a single one for a tank behind every TV. Each comes back fitted to its pane.
`origin`: where the shell's own origin (middle of the bottom edge of the glass) stands in the world, metres. A second screen that shows the same TV (a Lab screen) makes no second tank.
With fewer windows than shells, the others stand further along the wall and nobody sees them: the animals are the same everywhere.
`size` above 1: the box is that many times the pane's width and height, centred on it, and boxes that would overlap become one round both windows (`views` then has both).

`Tank.box`: (x0, x1, y0, y1, z0, z1) in the world. `Tank.room`: the dict that `solids.make(rooms=[...])` takes.

## With the other parts

A whole scene that runs on all of them, to copy from: `aquarium/handover/wip/platform/base/whole.py` (twelve mbuna, two tanks, a stone and gravel in each, a current, habits, rowing fins, real touches; 60 lines without its numbers). The lines that join them:

    S = SO.make(rooms=[t.room for t in self.tanks], solids=[...])
    self.water = flow.Flow(self.scene["water"], self.seed)           # it takes `.swell`, so it may be called `water`
    # in live():
    self.life.set_night(self.night)
    push = self.T.press(self.swim, S, h) ...; self.touched_by(self.T)       # once a tick: what a solids.Touch counted, by name
    for t, what, i in self.life.news(): self.note(what, i, quiet=True)      # note(what, who), the time is the world's own
    # surge(): return self.water.params(self.t, self.sent_at)      ask(): return self.life.event(f"{species}_{what}")

What the settling ticks did is forgotten once they are over: `counts`, `touches`, `history`, and the `deepest` of every solids.Touch given to `touched_by`
(zeroed in place, the same array). So `self.felt.deepest` after the build is the animals' own worst press (25 Dec, run 5).

`surge()` with a clock: the runner stamps a message with its own time, not the world's `t`. A scene whose picture of the swell must agree with its animals' water gives `params` both: `self.sent_at` is the
message's time while `surge()`, `write()` and `shapes()` are called. The two clocks run apart by the settling, and by every jump the runner makes after a stall.

## The checks: one line in `SCENES` of `test_scenes.py`

    "cichlid": Scene("aquarium.service.world.cichlid"),            # open water: moves_with_windows=False

Roster in both processes, mesh paths, the message there and back, same seed same bytes, a Lab screen or another eye changes nothing, events, night, unknown settings, cost (6 ms at the middle, message and all).
`lacks={"its_cost": "why"}` for a check that is known to fail: it tells you when it no longer does. `kw={...}`: more that its World is made with where two worlds are compared, not in the first world, which is timed as it runs live (the jellies: `threads=0`).

The finished scenes, 24 Dec, 14:40, on a full machine (not costs; the middle tick with its message): big tank 4.25 ms (54 animals), kelp 3.07 (101), home reef 5.50 (17), twenty fish 2.14. The big tank passes all.
Known to fail: kelp and home reef have no `setting()`; home reef's mesh names are bare (`SM_HomeReef_Clown`), so the plug-in as it is would not find them. The reef and the jellies have not been run.

25 Dec, run 5: kelp and home reef have `setting()` from base.World now and full mesh paths, and pass every check: their marks are gone. Added, every scene with a world:
goldfish, planted, deep sea, terrarium, penguins (all pass, under the same 6 ms), and the jellies. Middles on a busy machine, a tick with its message: kelp 5.77 ms (101), home reef 5.23 (17),
goldfish 2.29 (9), deep sea 4.04 (41; its own file allows 7), terrarium 4.86 (44), penguins 1.93 (28), jellies 2.52 (64).
The jellies are no base.World: their shoals step in threads and, live, skip a step that is late by the clock, so two worlds of one seed part on a busy machine; the table makes them
unthreaded where worlds are compared, as their own tests do, and time the threaded one. Known to fail: their `setting()` raises ValueError for a name it does not know. The tank shell has no world (it is the tanks' glass and water, `tanks.py`), so no line.
The reef (`sim.py`) runs only with AQ_REEF=1, as before.

## The counter

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.encounters cichlid [minutes=60] [--seed=1] [--night=0]

`encounters.run(World, minutes, seed, night, scene, close=, sight=, squash=, project=, hidden=, also=)`; the numbers come from the file's `seen`. `project(points, pane)` -> (x, y on the glass from its
lower left corner, metres behind it) for a view that is neither straight nor squashed, such as a dome.

Beside the finished scenes' own counters, same seed, two minutes each (`wip/platform/base/same_counts.py`): kelp and home reef say the same wherever both count the same thing; the big tank's differ in "two or more" (.688 against .667, .908 against .904)
and in one close visit. A visit still going on when the time is up counts here, as long as it has been; kelp's own leaves it out. A world that is not a `base.World` gives `bodies=`: that file has all three.

## For films

    w = kept.world_at(World, 200.0, seed=1)         # the world at second 200, from the nearest one kept
    tp = kept.tape(w, 10.0, fps=30)                 # what it sent: tp["mbuna"].X (frames, n, 3), .R, .phase, .amp ...
