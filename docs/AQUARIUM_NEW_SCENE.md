# Starting a new aquarium scene

**First read `docs/AQUARIUM_PLATFORM.md`** (owner, 24 Dec): one simulation platform, a dozen specialised applications. It lists every shared part and its owner. A new scene stands on them.

For a session that builds another view (kelp, jellyfish, a tank ...) while the reef is still being worked on. 23 Dec 2026, 21:30.

**Read, in this order:** this file; the view's brief in `docs/AQUARIUM_VIEWS.md` (the owner's list, and their rules on tanks and windows), then
`research_notes/Aquarium views/gaps-and-answers.md` and the view's own note there; `docs/AQUARIUM.md` (the contract: frames, wire formats, ports);
`aquarium/README.md` (the push-and-look loop, and the things that cost time); `aquarium/handover/WORKING_ON_PC22.md` (rules for sharing this machine: **they bind you too**).

## The rule for every scene: nothing is staged (owner, 23 Dec)

"Animals are animals. We may fudge it a bit by configuring them to exhibit certain behaviours a bit more frequently than they might in nature. But we don't
want to stage things. The point is to configure and parametise a system and have the interactions emerge. For ALL scenes in this mode."

- Each animal acts as its kind acts: its own habits, urges and reactions to what is near it. No director, no schedule, no turns, no "one at a time".
- What a viewer sees (who comes to the glass, how often two meet) follows from the numbers in the scene's file. If it is too rare, change the numbers
  (an urge a little more frequent than in nature is allowed), never the outcome.
- **If the TVs are empty too long, add more life to the tank** (owner, 24 Dec: "it's what zoos do. They don't get to control the animals"). Stocking is
  the lever: more animals, another species. No animal knows where the TVs are, and none is drawn to them.
- Judge it by measuring: run the world and count what each TV would have seen. The big tank's is `aquarium/tools/bigtank_encounters.py`.
- Rules that keep bodies out of each other, the glass and the sand are physics, not staging: they stay, and they act where the animals are.

## 0. Who is building what (keep this true)

Add your row before you start, and message the sessions whose rows you touch. A row says who has it, not that it works.

| What | Session | State |
|---|---|---|
| Reef (`reef`) | "Acquarium core devtest deployment" (the lead) | live in the Lab |
| Jellyfish (`jellies`) | "Next aquarium scene style picker" | started 23 Dec (owner: next, because it is hard). **Dark water, glowing animals, fine particles, no backdrop.** In work: research into meshes, deformation and swarming; then the motion as a clip, without Unreal. Notes: `aquarium/handover/jellies.md` |
| **The switch between scenes** (section 3) | the jellyfish session, agreed with the lead first | written and rehearsed with the fake engine, **not in the tree yet**: it lands after the reef's sea, when the lead says. The design is at the end of section 3. The big tank uses it (scale 1.0, eye 2.0 m back, 0.2 m down) |
| Strands: many points per animal, sent to Unreal (`docs/AQUARIUM_VIEWS.md`, section 4, item 6) | the jellyfish session | not started |
| The tank's shell: glass, rim, lamp, waterline | "Aquarium scenes grind planning" (24 Dec) | its contract and grey sketch first (`aquarium/handover/tank-shell.md`), then meshes and materials. Neither jellies nor the big tank needs it |
| Big tank (`big-tank`) | "AQUARIUM_NEW_SCENE ocean megafauna tank" | started 23 Dec (owner: an ocean tank in a large public aquarium: manta rays, sharks, turtles). First test: one manta in empty blue water, its motion first, without Unreal. Uses the jellyfish session's scene switch. Has no rim, lamp or waterline in view, so it doesn't build the tank's shell |
| The other eight (`cichlid`, `goldfish`, `planted`, `home-reef`, `kelp`, `deep-sea`, `terrarium`, `penguins`) and **the tank's shell** | "Aquarium scenes grind planning", as workflow runs (builders cannot be messaged: tell that session) | started 24 Dec, 03:25. The plan and the runs: `docs/AQUARIUM_DAY.md`. Each view's note: `aquarium/handover/<view>.md` |
| **Open ocean** (`open-ocean`) and **the platform's shared parts** (`docs/AQUARIUM_PLATFORM.md`) | "Aquarium scenes grind planning" | started 24 Dec, 11:10 |

## 1. Where things stand

- One scene exists: the reef. It is live on the Lab's two screens (`/display/devtest-l`, `/display/devtest-r`; Room page, Lab, Aquarium), not yet on the
  drawing room's TVs. The RTX 4060 draws it and encodes devtest-l; the P4000 encodes devtest-r and carries the one Unreal build session.
- The reef has a lead session (find it with ListAgents: "Acquarium core devtest deployment") with builders on the sea, the reef's look and layout, schools, swimming, day and night,
  and anemones. The lead is the only one who publishes or restarts the aquarium.
- **A second scene can't be shown yet.** The names are there, the switch is not: see section 3. Whoever builds the second scene builds that switch.

## 2. What you get for nothing, and what is the reef's own

| Ready for any scene | The reef's own, needs a counterpart or a setting |
|---|---|
| Windows: `service/views.py` gives every screen its glass and eye from the room layout | `SCALE` = 1.6 is one constant for all |
| Link, supervisor, view hub, video, poster, reconnecting (`service/`, `_lib/aquarium_feed.py`) | the engine's map: always `/Game/Aquarium/Reef` |
| The plug-in: off-axis views, encoder, instanced "species" fed 60 times a second, `set`/`get` of light | `species.json` and `cast.py`: one cast |
| The swimming model (`animals.py`, `kicks.py`, `body.py`) and the schools, as far as they suit your animals | `brain.py`, `programme.py`, `night.py`, `terrain.py`: reef behaviour, sand at y -1.2 and surface at y 3.0 as constants |
| The fish generator (`tools/assets_fish*.py`), scans, Sketchfab fetch, corals | `reef.yaml`, `layout.py`, `reef_shape.py`, `reef_mesh.py`, `day.yaml` |
| The build session, stills, clips, bench, soak | `aq_level.py` builds the level Reef; `unreal_run.prepare()` reads `reef.json`; the water's numbers are `LOOK` in `aq_materials.py`, compiled into the shaders |
| The window's edge for outdoor views (`_lib/portal.py`; add the scene to `OUTDOOR`) | a tank's shell (glass, rim, lamp, waterline) does not exist |

**Animals that aren't fish** go through the same feed. A "species" is a mesh, a pool of instances and twelve numbers each for the shader, and its material may read those numbers as it likes.
The anemones do that (openness and touch in the swim fields), with no change to the plug-in. Look there first for jellyfish, fronds or penguins. The 32-byte record is
nearly full, and the swimming builder is taking its last spare bytes: ask the lead before you change it.

## 3. The switch between scenes: built (24 Dec)

**How it is now.** `config.EXHIBITS[name]` is a record per scene (the design below, landed), read from one file a scene: `aquarium/exhibits/<name>.yaml` (24 Dec; its README lists the lines). The scene shown is the one the connected viewer who
asked last wants. A change no longer restarts the engine: the service asks the running engine to open the other level itself (control op `map`;
`docs/AQUARIUM.md` section 3) and the world child is swapped. Measured 24 Dec: reef to big tank 4.2 to 4.7 s, big tank to reef 6.5 to 7 s from
the request to a good picture (it was about 30 s). If the engine says no, does not answer or shows no picture in time, the service falls back to
stop and start (about 27 s) by itself. To add a scene: its record file in `aquarium/exhibits/` (nobody edits a shared table; `python -m aquarium.service.config` checks it; `publish.py` copies the `files` it names), a preset with `modes: [aquarium]`
and `auto: false` (the Room page's chooser lists the mode's held scenes), and a 480x270 picture at
`~/.cache/sm-fxtest/out/<preset name>/sheet.png` for the chooser.

**What had to be built (kept as the record of why):** `GET /v1/view?exhibit=X` only checked that X was in `config.EXHIBITS`; a second name added there would have shown the reef.

1. `service/config.py`: `EXHIBITS` holds more than the map: the scene's files, scale, cast, world, day. `missing()` and `command()` already take `exhibit`, but `__main__.py` (`_missing`, `_command`) never passes it.
2. `service/__main__.py`: the service knows which exhibit is wanted, and changes to it: close the views, stop the world, start the engine on the other map (about a minute, the poster meanwhile), start its world.
   One engine holds one map, and there is graphics memory for one engine. So **all screens show the same scene**. What happens when two screens ask for different ones is not decided:
   the simplest rule is that the last one asked for wins, everywhere. Ask the owner before building anything cleverer.
3. `service/world/runner.py`: which world the child process runs. It needs `World(scene_dir, seed, views, night=)` with `step()`, `message(seq, time, epoch)`, `event(name)`, `set_night(level)`, `report()`;
   and a cast with `n`, `roster()`, `control_list()`. The list of events (`world/__init__.py`) is the reef's too.
4. `tools/publish.py`: `SCENE` copies only the reef's two files into the live slot. The map and assets go by themselves, because the whole project is copied.
5. `unreal/Python`: a level module of your own (`LEVEL` and `Seq_Reef` are fixed names in `aq_level.py` and `aq_render.py`), and your own `prepare()` in the tools.
   **`unreal_server level`, `push` and `import` build the reef**: running them for your scene would rebuild the reef's level.
6. The renderer: `exhibit` in `stream_service/plugins/sources/aquarium.py` (an `enum`), a preset `aquarium-<view>` in `aquarium.presets.yaml` with `modes: [aquarium]` and its own `settings`. Plug-in edits go live at once:
   finish them elsewhere first.

Steps 1 to 4 touch files that the reef's builders have open. Tell the lead first, make it one small commit that leaves the reef as it was, and let the lead restart the service.

**The design (23 Dec, 22:00, from the jellyfish session; agreed with the reef's lead; written, not landed):**

- `config.EXHIBITS[name]` becomes a record: `map`, `scale`, `eye_back` and `eye_drop` (room metres from the glass, and below the pane's middle; None: as the reef has it), `world` ("module:Class"), `cast` ("module:Class"), `files` (what the world reads from the slot's `scene/`),
  `events`, `day` (a yaml, or None for a scene that sets no light). The reef's record holds today's values.
- **The eye:** a scene that sets `eye_back` gets exactly that distance and drop; only the sideways place is blended with the room's shared eye. An indoor tank also sets `eye_strength: 0.0`: each TV is then seen by somebody standing square in front of it (owner, 24 Dec); left out, it is the service's own 0.5. The reef's windows come out as they do today.
- **"Where you stand"** (owner, 24 Dec: a setting on every aquarium): the scene's preset in `stream_service/plugins/sources/aquarium.presets.yaml` lists `viewpoint: {ends: [At the screen, Middle of the room]}` in its `settings`, and a scene whose record has an `eye_strength` gives the same number as `viewpoint` in its `params`. `test_service.py` checks both. So look at the scene at 0, 0.5 and 1, not only at its own eye.
- **A scene's own settings** (tank size, how many...): list them under `settings` in its preset (`CONVENTIONS.md`, "Scene settings") and give its World `def setting(self, name, value)`. Nothing else: the service passes on any name it does not use itself, once a tick, again to a restarted world, and forgets them when the scene changes. ValueError for a bad value; ignore unknown names. A scene with a lamp of its own names it in its record, `light: module:Class` (`service/glow.py`).
- **Water is not in the record:** each scene compiles its own into its own materials, and doesn't touch the reef's `LOOK`.
- **Which scene: the one that the connected viewer who asked last wants; with nobody connected, the one that is loaded.** So the reef comes back by itself when somebody stops trying the jellies. The renderer says when its
  scene was asked for (`asked=`, and again when it stops using it); a screen that merely reconnects changes nothing. A viewer of the other scene is told "another screen is showing ..." and stays on its poster.
  A change waits 1.5 s, because a mode brings its screens one after another.
- **A change:** `Supervisor.change()` goes to STOPPING without blocking, so the next start follows by itself with the new map. The old world ends with its engine, the new one starts with the next. Light set for the old scene is forgotten.
- `runner.py` takes the record's world and cast. `publish.py` copies every record's `files`.
- With one record in the table, nothing about the reef changes.

## 4. How to work beside the reef

- **Your own files, from the start:** `aquarium/scene/<view>.yaml`, `aquarium/unreal/Python/aq_<view>.py`, `Shaders/<view>_*.hlsl`, `aquarium/tools/<view>_*.py`, a world module of your own, assets in `<workspace>/assets/<view>/`,
  renders named `<view>_...`. Unreal names too: `/Game/Aquarium/<View>`, `M_<View>...`. Don't change the reef's materials, `LOOK`, `species.json` or the material collection for your scene.
- **There is one Unreal build session, and it is the bottleneck.** With everything running, Windows had 7 GB of memory free and the two cards 1.2 and 1.9 GB (23 Dec, 21:25), so a second session is not an option. Ask the lead for a place in the queue;
  tonight it is the sea, the reef's new layout, day and night, anemones. Hold the lock for single short jobs. A still takes about 4 minutes on the P4000.
- **Load your own map at the start of every job.** Whoever had the lock last leaves theirs open (the big tank's is `/Game/Aquarium/BigTank/BigTank`, built by `aq_bigtank.py`; the reef's is `/Game/Aquarium/Reef`).
- **So start with what needs no Unreal,** which is most of the first test: the animal's motion as a cheap clip, meshes and textures, the layout seen through the real windows, the world's logic with its tests.
- The service loads the working tree, also after a crash. Work in a scratch copy, and copy in only what runs.
- Unreal's project is shared: whatever is in it when the reef is published goes live with it. Leave your materials compiling.
- To see your scene live before the switch exists: don't. Stills and clips from the build session, shown to the owner, are enough to judge it.

## 5. What the reef taught us

- **Compose for the two real windows, not for one centred pane.** The reef was built for a pane at x -1.6 .. 1.6. When the windows moved to where the TVs hang (x -4.8 .. -1.6 and 1.6 .. 4.8, with 3.2 m of hidden wall between), its sand
  channel was behind the wall. Take the numbers from `views.windows()` (`devtest-l` is the south TV on the left, `devtest-r` the north), and never copy them: the owner can move "Room centre", the viewpoint, on the Room map.
  A tank per screen (see the list) needs its own place in the world for each screen.
- The eye is low, so the floor shows only from about 2 m behind the glass, at a shallow angle. Let it climb away from the viewer.
- **Research first, prior art before derivation.** The owner had the first fish thrown out for a guessed way of moving. Judge motion in clips, not stills.
- **Things must be seen to happen:** the owner asked for bigger schools, moving light, moonlight and anemones that open, each because the picture was too even.
- **The light moves.** Daylight changes the sun's angle, not only its strength, and night has moonlight. Plan it into an outdoor scene.
- **Two windows cost more than twice one.** One at 3840x2160: 12.4 ms of graphics card, 59.9 fps. Two at 2560x1440: 33 to 46 fps, held back by Unreal's render thread (21 to 30 ms), not by the card. Few draw calls: instances, few materials, no component per object.
- What moves in a vertex shader must report its previous position, or it smears. Thin things need at least 3 internal pixels.
- The world has 16.7 ms a step on a busy PC. Per-animal Python loops do not fit: numba (`world/compiled.py`) or whole arrays. Run `python -m aquarium.service.world.compiled` before a restart.
- Measure the true rate with `content_fps` in `curl :8702/api/diag`: the renderer halves the picture's rate when the PC is busy, and `out_fps` still says 60.

## Frame budgets and speed tests (owner, 24 Dec)
"We will have to manage frame budgets on ALL scenes, and do performance testing in due course, but that means isolating the relevant compute resources."

- **Every scene has a budget**, written in its handover note and split four ways, because any one of them can hold the picture back: the graphics card, Unreal's render thread, Unreal's game thread, the world's step. At 60 frames a second each has 16.7 ms for BOTH windows together, less what the video encoder and the Windows desktop take.
- **Figures so far are not budgets.** Those in section 5 and in the handover notes were read on a PC shared by many sessions. They say what was seen, not why, and not what a scene costs.
- **A speed test needs the resources to itself:** no job in the Unreal queue, builders' slots held shut, no other screen live on that card, its cores used by nothing else. The desktop shares the RTX 4060 and cannot be taken off it, so log its share beside each run. The testing is booked with the owner and the other sessions first; nobody stops another session's work for it.
- **Then:** same scene, seed, view and window size; change one thing; A and B in turn, several times; give the difference and its spread. A spread larger than the difference means "not known".
- Not agreed yet: each scene's figures, and when the tests run.

## 6. The first step

Do the first test in your view's brief, and nothing more, and show the owner. If it fails twice, stop and rethink (the owner's rule: every view we build is seriously good).
Then: the look in both windows, the motion, the switch (section 3), live in the Lab, and only then more animals.
