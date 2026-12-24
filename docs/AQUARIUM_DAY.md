# The aquarium, 24 Dec 2026: the groundwork for every remaining view, in one day

Written 24 Dec, 00:30, by the session "Aquarium scenes grind planning", which keeps this file and the review queue ("the keeper").
It rests on what the three scenes in work learned on 23 Dec: `aquarium/handover/wip/tomorrow/reef.md`, `jellies.md` and `big-tank.md`. They are short and worth reading whole.

This adds to `docs/AQUARIUM_NEW_SCENE.md` and `aquarium/handover/WORKING_ON_PC22.md`. Where it differs from them, this file holds for the day.

**How it is run (owner, 24 Dec, 03:30): the keeper runs it, by itself, through to a first version of every scene.** "you can't end up blocked on awaitinf my input"; "expect to operate
autonomously through to v1 of each scnee -- and it should be high quality." Nobody opens a window per view. The keeper starts one workflow run after another, builders only, one builder a view
(`cichlid`, `goldfish`, `planted`, `home-reef`, `kelp`, `deep-sea`, `terrarium`, `penguins`, and the tank shell). Each run leaves its state in files, so the next run, or a new session, carries on from them:
the view's note `aquarium/handover/<view>.md`, its tools `aquarium/tools/<view>_*.py`, its pictures in `<workspace>/assets/<view>/`, its cards in `<workspace>/review/`.

| Run | What | Started |
|---|---|---|
| 1. What are we making | the film and its frames, photographs, what must be seen, the grey layout through both windows | 24 Dec, 03:25. **Done 05:05:** all nine; a note and a sketch tool each (104b5a338); nine cards on the review page |
| 2. Does it move right | the rough model, the grey clip; then animals from photographs, the world, the count of what each TV sees; the Unreal job checked offline. The tank shell goes on into Unreal through the job queue | **24 Dec, 05:19; restarted 05:22 with the swim physics imported. Cut off at 07:44 by the account's usage limit** (home-reef's and kelp's motion stages done, the rest in the middle of work); **picked up at 09:17**, stopped at 09:28 for the owner's correction (the screen is the tank's front glass), and again at 09:37 for the viewpoint (somebody standing in front of each screen) (load 16, 19 GB available). A stage's notes: `aquarium/handover/wip/<view>/<stage>.md`; the owner's answers for a view, when there are any: `aquarium/handover/wip/answers/<view>.md` |
| 3. In the engine | the first test in Unreal; the record in the switch | after 2; needs the Unreal jobs' queue |
| 4 on. To a first version | each view against its film until it is good, live in the Lab through the switch | after 3 |

The reef's lead, the jellies and the big tank carry on from their own notes, and build the shared pieces below. A builder inside a run can't be messaged: tell the keeper.

## What the owner decided (23 Dec, midnight)

1. "we don't need anything running on the live screens tomorrow." The aquarium is not live in the Lab for the day. Its card, its memory and its cores go to building.
2. "whatever requires my review needs to be pipelined and cueed up -- but we don't want to stall the day's work on my input."
3. "I don't care what order we build things in -- we could do all the groundwork for all the remaining scenes in parallel tomorrow during the day, and then you could
   cue up actual review stages for me TO the ednt that is reuqired."

## The day's aim

By the evening, each of the eight views not yet started has its groundwork done, and is in the queue for the owner to look at:

| Done means | |
|---|---|
| Reference | a film of the real thing and three photographs to judge against |
| Layout | through both real windows, with what each window sees measured |
| Animals and set | meshes and skins, our own or from free scans. No purchases |
| World | the view's own world module, to the scene switch's interface, with its tests. Nothing staged: habits and numbers, and a count of what each screen would have seen |
| Motion | a clip drawn on the processor, looked at beside the film by the session |
| In Unreal | its own level and materials; the brief's first test as a still through both windows, and the animals seen in the running engine |
| Switch | its record file, so the Lab can show it |
| Review | its cards in the queue (below) |

A view that gets there early goes on to the rest of its brief. A view that does not get there says how far it got, on its card.

## What limits the day, and what that means for you

| Limit | Measured 23 Dec | So |
|---|---|---|
| **One Unreal build session** | busy 70 % of the evening with three scenes; waits of up to 32 minutes | **No view needs Unreal before noon.** Jobs go through the lead's job runner, never straight at the lock. About 10 jobs an hour if they are small. A view's first test goes before an older scene's polish |
| A job that fails in Unreal | the big tank checked its shaders (dxc, and the stroke against the Python) and its level module (a dry run against a stand-in `unreal`) offline: its first still was right at the first attempt, in one hold of 25 s | Hand the runner only what has passed those checks. Have the import ready early: the queue is the longest wait of the day |
| Stills | 2560x1440 with fish: 5 to 11 minutes. 1280x720 without fish: about 35 s | Judge light and layout from 1280x720 without fish. Judge animals only in the running engine. Build materials by name, never all |
| The processor | one job slot, load 16 to 30; a frame of 2 s took 4 to 8 | Builders have cores 6 to 19. Every heavy job goes through one wrapper with a fixed number of slots for the whole machine, niced, one thread. Never unpinned, not even a quick trace. Stills before films: find the moment by stepping the world without drawing. Cache what is slow to make |
| Helpers | the owner, twice: "fan out to accelerate your work". Helpers never collided in files, only on the processor and the lock | Start them at minute 20: one an animal, end to end; one on layout and look; one on films and the count of what each TV sees. Each owns named files, and only the session's lead commits. None runs Unreal: jobs go to the runner |
| Shared files | `brain.py`, `sim.py`, `runner.py`, `aq_materials.py`, `aq_level.py` were refitted again and again | **A view only adds files.** It never edits a shared one: it asks the owner of that file |
| The plug-in | 18.6 minutes from nothing; the record's layout is where scenes collide | One build for the day. Say what your animals need of it by 11:00 (below) |

**The screen IS the front glass of the tank (owner, 24 Dec, on the first cards).** For `cichlid`, `goldfish`, `planted`, `home-reef` and `terrarium`: the tank's front pane and the TV's picture are one rectangle, 1.65 x 0.93 m,
edge to edge. Never a tank seen inside a wall, with a rim, lamp, stand or drawn glass edge. The full rule: `docs/AQUARIUM_VIEWS.md`, top. Seen by somebody standing in front of that screen, not from the room's centre (owner, 24 Dec, 09:35): `panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`, the same for the porthole of `penguins`. In the scene's record: `eye_back: 1.5`, `eye_drop: 0.065`, `eye_strength: 0.0` (kelp and the deep sea leave `eye_strength` out). **It outranks every layout, size and "what the TV is" written in the views' notes before 24 Dec, 09:30.**

**The machine's rules for the runs (reef's lead, 24 Dec, 03:30; load 48 to 66, 1.6 GB of memory free):**
- **Every processor job goes through `aquarium/tools/builder_cpu.sh <command>`** (the big tank's, 23ec6cd84): one job, one slot, one thread; four slots for all the views together. It waits for a slot and never runs outside one.
  The keeper's governor also holds everything its builders start to cores 14-19 at idle priority (the lead's yes, 24 Dec, 07:28), and to 16-19 while an aquarium is on a screen.
- **Run 2 starts when both have held for 5 minutes:** the 1-minute load under 24, and 8 GB or more of memory available. Each job under 1.5 GB. The keeper pauses its jobs if available memory falls under 3 GB, or the live aquarium falls under 35 frames a second.
- **The processor is the day's narrowest place (measured 24 Dec, 06:55).** From Windows, all 20 threads of the chip (10 real cores) are 72 to 94 % busy, and Windows has promised 100 of its 111 GB of memory: the idle cores and the free memory that Linux shows are not spare. The gate stays at cores 14-19 and its slots. Seven jobs ran and 22 waited; a 20-second grey film took 15 minutes. So, and **this outranks the sizes in any brief:**
  - **A film you judge by is cheap:** each TV 640 x 360, 15 frames a second, 8 to 10 seconds; or one TV; or a strip of stills. Draw only what the round is about.
  - **One full-size film a stage:** the one for the card (each TV 960 x 540, 30 frames a second, 20 seconds), made once, when the rounds are over.
  - **One job in the queue at a time.** While it waits or runs, read and write; never queue several. Stop a job whose result you no longer need (your own, by its process id).
  - Time a few frames first and work out the whole film's cost before you start it. Anything over ten minutes of processor: make it smaller.
  - **A turn at the processor: one round of work, ten minutes at most, then the slot goes back** (24 Dec, 12:15). The few short commands of one round may go in one job, written down before it starts. **No script may hold a slot and take in new work as it goes** (a folder of commands, a loop that waits for the next one): two of ours held two of the
    four slots for up to two and a half hours while 80 jobs waited. If a holder of yours was ended, its jobs that had not begun are in its `q/aside/`; queue each by itself. A longer job (an hour's count of what the TVs see) goes in pieces.
  - **The scratchpad is shared by every builder:** make a folder of your own in it, named for your scene and stage, and keep every script and picture there (24 Dec: one builder's `job3.sh` overwrote another's while it was queued). The same for `/tmp`.
  - **Never start a job detached** (no `setsid`, no `nohup`): run it in the foreground or as the tool's own background job. The keeper's pause stops and resumes the whole chain (since 09:15), so a paused job waits; a detached one escapes the pause and the pin.
  - `aquarium/tools/scene_film.py` always draws at twice the size, which is most of its cost, and tints grey a little blue.
- **The window is `aquarium/service/panes.py`'s and nothing else:** `panes.panes(scale=1.0, eye_back=..., eye_drop=...)` for kelp and the deep sea, and for the indoor views the standing eye above (`strength=0.0`). Some of Run 1's sketch tools worked the eye out for themselves and differ from it. A view's eye numbers are written once (in `aquarium/scene/<view>.json`), its sketch tool reads them and calls `panes.py`, and everything is drawn through that.
- **A world never reads or writes `/mnt/c` while it runs** (the reef's lead, 24 Dec: it stalls the service). Load everything when the world is made.
- **Never stop the live aquarium to make room:** it unloads itself 10 minutes after its last viewer.
- **Run 3: jobs go through `aquarium/tools/unreal_jobs.py`** (running since 24 Dec, 05:15; how: `aquarium/handover/WORKING_ON_PC22.md`). What a hold may do, below, still counts. Before the queue it was: take `/tmp/aquarium-views.lock` first, then `/tmp/aquarium-unreal.lock` (`flock -w 900`; on a timeout go back to offline work), so only one view ever waits beside the reef and the big tank.
  One hold is 5 minutes at most. Offline first: dxc on every shader, a dry run of the level module. Only `Content/Aquarium/<View>/` and the view's own level; never save the reef's map, its materials or the shared collection;
  leave the session with the reef's level open; never stop or restart it (tell the lead if it is down). Skip the turn while north-screen is live. Only the lead publishes, by named files: the keeper gives it each view's list.
- **The plug-in list for the lead:** one list, with bytes an instance and the number of instances for each view. The build must not cost the reef a frame (about 46 a second now).

**How animals move (owner to the big tank, 24 Dec, for all animals if the cost allows):** "sharks do not 'translate' -- they ONLY propel from body movements / sail effects and currents." An animal's own shape pushes on the water and the sum moves it;
no animal follows a path. The physics for it is one shared module, `aquarium/service/world/swim.py` (the big tank session's). **Import it; never copy or edit it** (its owner, 24 Dec, 05:27). Settled, names and arguments: `Pieces(owner)` and its per-piece fields; `Swim(pieces, X, R, sink=None, righting=None)` with `start(velocity)` and `step(dt, water=None, push=None)`; for fish-shaped bodies `Spine(...)` and `Motor(...)` (their insides are being made faster, same interface). One `Pieces` and one `Swim` hold every body of a view. A body that is not a spine gets the view's own adapter that fills its slice of `Pieces` each step (examples, still in work: `aquarium/tools/bigtank_turtle_swim.py`, `bigtank_manta_swim.py`); how an animal sits in a world on it: `aquarium/tools/bigtank_shark_swim.py`. Notes: the module's header, and `aquarium/handover/big-tank.md`, "Motion by the body only, and the new look". What it lacks goes to its owner through the keeper, never into a fork.

Using `swim.py` (its owner, 24 Dec, 05:35; same names and arguments):
- `Swim.step`, `Spine.shape`, `Motor.sense` and `Motor.act` are compiled loops (numba, cached beside the file; the first run after `swim.py` changes waits about 7 s). One body costs about 40 microseconds a step, a spine's shape 22, its motor 30.
- So every array handed to it is float64 (the fields of `Pieces`, `push`, phase, amp, bend, arch, lean, fin, the motor's turn, speed, climb, hz); a `Motor`'s gains are one number each; a `Spine`'s pieces are one run of the `Pieces`. `Swim.X`, `R`, `xi`, `Pi` and the motor's senses are updated in place: copy one if you keep it to compare.
- **A plate past about 20 degrees to its flow** keeps a turning couple that a stalled plate loses. Take the extra out in your own adapter, as `aquarium/tools/bigtank_manta_swim.py` does in `Wings.loads` (`SEPARATES`); `aquarium/handover/wip/manta-swim/checks/stall_couple.py` shows its size.
- **A reflex must not chatter.** A fin or flipper that answers the raw turning rate of the last step reverses at 30 Hz: invisible, but false, and it amplifies rounding. Feel a rate about 0.1 s late (`swim.LAG`; `Motor.sense` does). **Every view's own check measures it:** over a steady 20 s, the share of steps in which the step-to-step change of each control, and of `xi[:, 3:6]`, reverses sign. Over 10 to 20 % is chatter (`aquarium/service/tests/test_swim.py::test_its_reflexes_do_not_chatter` is the pattern). The motion stage of Run 2 started before this was known: the world stage runs the check on the motion model first.
- **A fish that hovers** (found by home-reef's builder): `Motor` is a cruiser's reflexes, with no hover, holding station, backing up or turn on the spot; a `Spine`'s paired fins are fixed lifting plates; its arch gives a short deep fish almost no pitch, and the tail's lean is violent. So a clownfish, cichlid, goldfish, discus or anglerfish has rowing fins as pieces of its own after the `Spine`'s slice, one `Spine` a fish, and reflexes of its own: `aquarium/tools/home_reef_motion.py` is the pattern to read (a view never imports another view's file). The keeper has sent these to the module's owner. Do not copy `bigtank_*_behave.py`.

**A second Unreal session** on the RTX 4060 would double the first row. The card has room. Windows' memory has too, without restarting WSL (measured 24 Dec, 00:20: WSL's reserve fell from 32.8 to 23.2 GB
in three minutes, with nothing stopped). The lead runs this just before starting the second session, and nobody else without asking the lead (a running Unreal job re-reads its files afterwards); the hand-back lags a minute or two, and a second compaction helps:
`wsl.exe -u root -- sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches; echo 1 > /proc/sys/vm/compact_memory'`
`unreal_server` also has to learn to run two: about two hours of the lead's morning, untried. Plan for one session; a second is a gain if it comes.

**Never search the whole disk** (`find /`, `find /mnt/c`): on 24 Dec two such searches took most of a processor for minutes each and slowed everybody's queued jobs. Search the repo, `<workspace>` or the one folder you mean. The same goes for cutting up long films: name the seconds you want.

## One of each: the platform (owner, 24 Dec)

**Read `docs/AQUARIUM_PLATFORM.md` before you write anything general.** One simulation platform with a dozen specialised applications: that file lists every shared part, its module, its state, and what is settled (the fish record's meaning, mesh names, where numbers live).

- **A view's own:** its animals' shapes and skins, their habits, its set, its numbers. Nothing else.
- The movement stage may finish on its own code. **From the world stage on, a view stands on the shared parts and deletes its own copies** of them; its movement must come out as good beside the film as before.
- A part is usable when its note in `aquarium/handover/platform/` says **Ready** at the top. Until then do the scene file, the habits' numbers and the set, then look again. Don't write your own meanwhile.
- Something a shared part lacks: one line in `aquarium/handover/platform/asks.md` with your view's name, and in your result. Never fork it.

## The order inside a view

From the jellies and the reef. The jellies' first movement came from papers and was judged as stills: the owner found it "plausible", not graceful, and the meshes and world built on it need redoing.
The reef's corrections were nearly all things nobody had looked for: no sand in the windows, light always at one angle, schools too small.

1. **First hour: ask nothing. A real film, and photographs of every side the glass will show.** A film that is a pleasure to watch. Name its three or four telling seconds and lay twelve frames of them out in time. Write down:
   what must be seen in the first ten seconds; what moves and what does not; what kind of thing it is (the jelly was a limp sheet in moving water, not an umbrella that opens and shuts);
   what each animal does all day, not only how it moves; and, in one line, what the TV is (a pane at life size, a porthole, the front glass of a tank). No card.
   The big tank lost 25 minutes to a hall built from a picture that was meant as mood.
2. **Second hour: the layout, grey,** as seen through both real windows (`views.windows()`), with each window's shares measured: floor, open water, surface, set. `aquarium/tools/reef_sketch.py` does this for any grid.
3. **Third hour: the roughest model of the one thing that matters,** one file, moving in that grey layout. Lay its frames out beside the film's. If the kind of motion is wrong, change the model, not its numbers.
4. **A 20-second grey clip through both windows, and a card with the clip.** The session judges it beside the film and goes on; it does not wait.
5. **Meshes and the finished world follow the movement,** not the other way round. What does not depend on it starts at minute 20: the animals' shapes and skins from photographs, the layout, the light, the level's plain parts, the import.
   **The world starts from the scene's file** (each kind's habits, its urges with their own clocks and weights, who gives way) **and the tool that counts what each TV sees.** No state about the viewer or about whose turn it is.
   **Hero animals are built from open photographs and papers** (45 to 60 minutes each with a helper on the big tank), not from scans: one whose motion needs its own data is rebuilt anyway.
6. **Research is one helper for 30 minutes,** asked for films first with the seconds named, then sizes and rates. Search every note in `research_notes/Aquarium views/`, not only your view's:
   the reef needed the big schools' numbers, and they were in the kelp note. Trust the notes' sizes and rates, not their picture of the movement.
7. Offline work settles layout, behaviour and movement. Colour, brightness and how it reads are only seen in Unreal: get a plain still early in the afternoon.
8. **Nothing is "nearly done" for more than an hour.** Queue the part that is finished.

## Nothing waits for the owner

- **A review is never a stop.** The session judges its own work by eye against the film, decides, and goes on. The card says what it went on with.
- **Where the owner has an open choice** (the penguins' dome and ring, a tank's second layout, anything in `docs/AQUARIUM_VIEWS.md` section 2), build the recommended one, keep the other cheap, and queue the choice.
- **If the owner's "no" would undo more than about two hours,** turn to work that survives either answer until they have looked.
- "If it fails twice, stop and rethink" stays: the session applies it to itself, against the film, and writes the rethink on a card.
- Nobody asks the owner anything except through the queue. A true blocker (a passphrase, a purchase) goes on a card marked **blocks**, and the keeper tells the owner at once and carries on with everything else.

## The review queue

**What a card is (owner, 24 Dec, on the first cards: "incomprehensible over complicated nonsense", "you have misunderstood the point of this tool").** It is
for quick approvals. One thing to look at, big; one plain question of at most twelve words that can be answered yes or no by looking at it; nothing else.
- Ask only when a no would change the work. Most stages need no card. Never ask the owner to approve a reference film, a method, a list, a size or a trade-off: decide it.
- Movement is judged from a clip, never from stills. The clip shows the animal large enough to judge.
- No lists of what to look for, no explanations, no measurements, no costs, no choices, no "what went on meanwhile". If it needs explaining, it is not ready to show.
- The fields are `view`, `title` (the animal or the scene, a few words), `question`, `media` (one item; two at most; a caption only if the picture is unclear without it).
  The page shows nothing else. The keeper decides what goes up; builders write their explanations in their stage notes.

One page, private to the owner: **Aquarium review**, https://claude.ai/artifact/J8ioUgfekSTsNBtswibSLt . Each card is one picture or clip, one question, Yes or No, and room for a note.
The keeper reads the answers and writes them to `aquarium/handover/wip/answers/<view>.md` for the builders.

A builder offers a card as a folder, `<workspace>/review/<view>-<n>-<stage>/`: the clip as `.mp4` (H.264, at most 30 MB) or the picture as `.jpg` (at most 2560 px wide), and
`card.json` with only `view`, `title`, `question`, `media` (`[{"file": ..., "caption": ...}]`). The sheet that compares ours with the film goes in the same folder for the keeper, as `compare.jpg`, not in `media`.
In the evening the Lab's two screens can also show any view that reached the switch.

## Who does what

One builder a view in each run. Each owns its files by name from the start (`docs/AQUARIUM_NEW_SCENE.md`, section 4), only adds files, and does not commit: the keeper commits a run's files when it ends.

| View | Brief and notes | Needs from the shared work | First test in Unreal (queued, not waited for) |
|---|---|---|---|
| `cichlid` | VIEWS section 3; `cichlid-goldfish-cylinder.md` A | the tank shell | a rock pile, one lamp, sixteen fish, ten minutes |
| `goldfish` | `cichlid-goldfish-cylinder.md` B, `freshwater.md` | the shell; the jellies' sheets for long tails | one ryukin browsing, turning, stopping |
| `planted` | `freshwater.md` | the shell; leaves bent in the shader | two roots, leaf litter, three discus, thirty tetras |
| `home-reef` | `home-reef-and-night.md`, `night-macro-deep-and-seal.md` | the shell; the reef's anemones (`world/anemones.py`, `anemone*.hlsl`) | one anemone and one clownfish in white light |
| `kelp` | `kelp-and-school.md` | the window's edge; the reef's sea, sun and big schools; fronds bent in the shader | one plant at 3 m, one frond at 1.2 m, sun behind |
| `deep-sea` | `deep-sea.md` | the jellies' strands and specks; thick glass at the rim | three lamps, haze, specks, one anglerfish |
| `terrarium` | `terrarium.md` | the shell with air above water; the big tank's turtle | the empty enclosure, one log through the waterline, a lamp, a drip |
| `penguins` | `penguins.md` | the reef's surface from below; a wing bent in the shader, as the manta's | the empty window beside the owner's picture, three rings, two domes |

All notes are in `research_notes/Aquarium views/`; read `gaps-and-answers.md` first. What the reef already has for any scene (daylight, the supervisor, windows, swimming, ways through rock, sand and rock shaders): `reef.md`, answer 3.

**The shared work starts with the views. No view waits for it:** the morning needs none of it, and a tank view builds in a plain lit box until the shell lands.

| Piece | Who | When |
|---|---|---|
| Stop the live aquarium; land the scene switch (half an hour) | the lead, with the jellies session's patch | first thing |
| A record file for each scene, in place of an entry in the shared `config.py` | the jellies session | **in (bada20467):** a scene is `aquarium/exhibits/<name>.yaml` (`map`, `world`, `cast`, `events`, `files`, `day`, `scale`, `eye_back`, `eye_drop`; table in `aquarium/exhibits/README.md`). Check it with `python -m aquarium.service.config`. The picker's entry (the `exhibit` choice in `stream_service/plugins/sources/aquarium.py`, and a preset) is still added for each view |
| **The tank shell:** glass, rim, lamp, lit wall, waterline, end walls, a flat ruffled surface; one set of settings a view; the terrarium's variant with air above water | the keeper's ninth builder, `tank-shell` | a plain box by noon, the full shell in the afternoon. Five views need it: built once |
| The job runner for Unreal: a folder of job files, taken in the lead's order, one scene's jobs together, logged. The level and still tools with the scene as an argument | the lead (about two hours) | by noon |
| The same tools for any view, from the big tank's: the processor wrapper for the whole machine (`bigtank_cpu.sh`), the still driver, the `.glb` writer, the dry run against a stand-in `unreal`, the shader check, the photograph gatherer, the count of what each TV sees. A scene object in place of the globals in `aq_lib`, `aq_level`, `aq_import` | the big tank session, if it agrees; the lead for `aq_lib` | the wrapper first thing, the rest by noon |
| The plug-in, one build: Breeze, bending bodies, `k`, the jellies' points, and what the views ask for | the lead. Its base is the reef's round (Breeze and bending bodies, `aquarium/handover/wip/plugin-round/`). **Each view tells the lead by 11:00** what its animals need for each instance beyond the record (bones, flippers, a tail), as patches on top of that round's, not edits | built early afternoon |
| Soft thin things: a few dozen simulated animals use the jellies' SHAPE message and sheet solver (`silk.py`); hundreds of plants bend in the shader from a few numbers each, as the anemones do | the jellies session for SHAPE; each view its own shader | as they come |
| The review page | the keeper | made 24 Dec, 03:30 |

## The common tools (the big tank session, 24 Dec; all through `aquarium/tools/builder_cpu.sh`)

| Tool | For |
|---|---|
| `aquarium/service/panes.py` | the room's screens as panes for any scene: `panes.panes(scale=, eye_back=, eye_drop=)`, `panes.as_views(p)` for a world's `views`, `panes.floor(scene)` |
| `aquarium/tools/scene_film.py` | a plain film of bodies through a pane (motion, shape, markings; not the look): `F.film("OUT.mp4", pane, things, first, last)`; `things(t)` steps your own world and returns `[(skin, points, axes)]`; `F.Plain(points, faces)` is a grey skin |
| `aquarium/tools/reference_photos.py` | openly licensed photographs into contact sheets with credits: `FOLDER --commons "words" --inat "Taxon name"`; it refuses to write inside the repo |
| `aquarium/tools/scene_glb.py` | the mesh writer: `G.glb(G.folder("<scene>") / "SM_X.glb", "SM_X", points, faces, G.smooth(points, faces), [uv0, uv1], colours)`; `G.check(path)` |
| `aquarium/tools/unreal_dry.py` | a scene's Unreal builder run against a stand-in `unreal`, no engine, no lock: `aq_<scene> "bring()" "materials()" "level('south-screen', 'none')"`. A clean dry run is not a build |
| `aquarium/tools/scene_still.py` | the still driver: `--module aq_<scene> --shaders '<scene>*.hlsl' --name NAME --steps bring,materials,level,still`, under the locks. The module needs `bring()`, `materials()`, `level()`, `still()`, `leave()`, `live()`. Only run against a fake session so far: the first real hold is its test |

Not there yet: a scene object in `aq_lib`, `aq_level`, `aq_import` (the reef lead's files; `imported.json` is still shared by every scene). (`swim.py`'s interface is settled: see "How animals move" above.)

## Extra numbers for an animal's material (the reef's lead, 24 Dec, 05:20)

In the tree and in the build session, and tried in Unreal (05:45): 500 animals with 20 numbers each, every number in its place, at 60 frames a second. `docs/AQUARIUM.md` section 3 has the format too. Nothing else in the record changes.

- **World:** the species' row in `control_list()` gets `"extra": n` (0 to 64). Its records are the usual `REC` fields and then `x`: `n` numbers as signed bytes, where 127 is 1.0 (so -1 to 1; for a 0-to-1 number use 0 to 127). The record type is `protocol.rec_with(n)`. `pack_state` takes the records as they are.
- **Material:** per-instance custom data. Number `i` (from 0) is at float `18 + 2i` in this frame and at `19 + 2i` in the frame before; use the previous-frame switch, or it smears. The values arrive as -1 to 1, blended between ticks like the rest of the record; a teleport cuts them. Floats 0 to 17 are as they were.
- A species without `"extra"` is sent and drawn as today.
- **Scene-wide numbers** (a swell, a lamp's level): `set` with the path `mpc:<View>.<Name>`, for the view's own collection `/Game/Aquarium/<View>/MPC_<View>`.
- At most 20 bytes an instance is what the lead planned for; ask the keeper before going over. No bones in this build.
- Trying a mesh and its material in the engine without a world is `aquarium.tools.fake_world`. **A builder never runs it:** it needs graphics memory beside the build session, and the lead says when. Say you need it in your result; the keeper asks.
- Shapes sent as points (an anemone's tentacles, a siphonophore, a near kelp frond): the jellies' SHAPE message, `aquarium/handover/jellies-contract.md`.

## The shape of the day

1. **Morning:** every view on its film, layout and rough motion. The shared pieces above. No view in Unreal.
2. **Noon:** every view's grey clip in the queue. The switch, the runner and the plain box are in.
3. **Afternoon:** views go through the runner into Unreal: import, materials by name, level, a 1280x720 still, then animals in the running engine.
4. **About 18:00:** each view's record is in the switch; the lead publishes once and warms each scene on the card.
5. **Evening:** the queue is in order for the owner, and the Lab can show each view.

## Models and the room

- **The Sketchfab token is not on PC22 yet.** It needs the owner's passphrase once (`docs/PC22_AQUARIUM.md`, section 1); the keeper has asked. Until it is there, build from photographs.
- **Free models marked "non-commercial" may be used** (a private house; licences are the owner's business, not a question for them). `assets_sketchfab.py` takes cc0, by, by-nc and by-nc-sa (0b436e616), and credits each in `SOURCES.json`.
- **The room's record** now has both TVs at 1.65 x 0.93 m (the big tank corrected it). Whoever changes it again changes every scene's picture: tell the others first.

## Still off limits

- North and south, and whatever is live on them: no job starts on a card while a session is live there (`curl -s 127.0.0.1:8702/api/state`). No device in the house is contacted.
- The owner works on this PC, and its desktop is on the RTX 4060: keep 1.5 GB of that card free, and no job that fills it for minutes.
- Cores 0 to 5 belong to the house, the app and Windows.
- room_service, Flask and stream are not restarted. Only the lead restarts or publishes the aquarium, and only the lead starts or stops an Unreal session.
- One working tree: own files, small edits, `git commit -- <paths>`, no stash, checkout, reset, clean, worktrees or branches.
