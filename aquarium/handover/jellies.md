# Jellyfish: the job's note

Session: "Next aquarium scene style picker". Started 23 Dec 2026.

**The owner's brief, 23 Dec, evening:** "the most compelling jelly tank I've ever seen was I think at the Boston Aquarium. It was quite dark, with some black light (I think) and phosphorescent jellyfish
were moving within it, along with tiny particles (because of the uv). it was arresting. That is the sort of thing we want I think. The models and the deformations and the fluency of the movements (and then the
swarming/schooling) is what makes this compelling NOT any sort of backdrop etc." And: "you'll need to do real research into the jellyfish mesh for this to work. There is lots of prior art I'm sure. We should use it."

This replaces the lit blue tank of `research_notes/Aquarium views/jellies.md` and the changing lamps; that note's biology and engine facts still hold.

**Pictures (23 Dec, 21:45).** The owner sent one ("one poss. visual reference. find others"): about fifteen moon jellies in blue-violet light on near-black, at every angle, some face-on; four bright rings, fine lines
running out to a bright rim, a hair-like fringe, dim blue ghosts further back, small specks. A board of twelve is at `C:\Users\Greg\Pictures\jelly-references.jpg`; the pictures stay out of git.
- **Boston, very likely found:** the New England Aquarium shows crystal jellies (*Aequorea*) under black light: faint violet bodies, a vivid green ring of dots at the rim, near-black water (2 and 3 on the board).
  https://www.neaq.org/illumination-under-the-ocean-understanding-bioluminescence-and-biofluorescence/ and https://www.neaq.org/jelly-culturing-at-the-aquarium/
- Others on the board:
  - 4: "Jellyfish's blues", Céline DILIS, BY-NC-SA: https://www.flickr.com/photos/130985743@N06/22526758218
  - 7: "Neon Blue Jellyfish", trindade.joao, BY: https://www.flickr.com/photos/11091003@N02/4765269237
  - 8: "Jellyfish!", Sam Howzit, BY: https://www.flickr.com/photos/12508217@N08/4806542941
  - 9: "Crystal jelly - Aequorea victoria", CorruptKitten, BY-SA: https://www.flickr.com/photos/88025588@N00/2112559044
  - 11: "Green fluorescent jellyfish @ Georgia Aquarium", Lars Juhl Jensen, BY: https://www.flickr.com/photos/24302237@N06/6371309903
  - 12: https://www.pakutaso.com/en/20160105021post-6655.html
- **The owner on them:** "the visual references are good. we could allow uv source to shift gradually (like it does with other live art scenes) to vary the colours we see. What's important is that any colour
  changes etc. don't distract from the real art which is watching the jellyfish deform fluently at high resolution."
  So: the light's colour drifts too slowly to be noticed happening, never a feature of its own; and pixels go to the animals. An unlit, dark scene needs none of the reef's lighting, so aim for full 4K inside the engine, not the reef's half.
- **Proposed, for the owner to judge:** moon jellies as the heroes (1, 4, 5), with crystal jellies and their green rims among them (2, 9).

**What follows from it**
- Glow adds up along the line of sight, whichever bell is in front. So the bells can be drawn additively, with no sorting: the old note's biggest engine risk goes.
- The effort goes into the mesh, the deformation, the trailing parts, the group and the particles that show the water moving. No tank, panel or lamps in view.

## Live (24 Dec, 19:38)

**In the dropdown as "Aquarium, glowing jellyfish"** (preset `aquarium-jellies`), published in Live_a by the reef's lead. Tried for a minute on both Lab screens: 60 fps, opened from the reef in 10 s, a step of the world 2.9 ms middling and about 7 ms the hundredth. Record 0233b42fb, menu entry bfc580342, rounder arms bf07473d1. The first good still: `~/.local/share/screen-machine-jellies/look/unreal_first.png`.

**The blur (owner, 24 Dec 20:3x: "weirdlty blurry"), fixed and live 21:08 (e8b37a7c9).** With two screens the picture was drawn at 1280x720 and stretched, and the engine's smoothing over several frames (TSR) made fog of see-through layers that move apart. `lines: 1440` and `render: {r.AntiAliasingMethod: 1}` in `aquarium/exhibits/jellies.yaml`: all of it is drawn, and smoothed within each frame. Two windows: 60 fps, 6.0-7.3 ms of the desktop card (the reef right after: 14.7), one run. Judge sharpness in frames of the live stream in motion, never in a still: a still gives the smoothing time to settle.

To do:
- (Seen before 21:00: at the opening the water went from the level's blue to the drift's colour in some 15 s. Not there in the run after the blur's fix; the service sends the first tint at once.)
- Dots along the arms' folds, which the sharper picture showed: a fold squeezes the torn strips to less than a pixel, and each pixel hit another one. Now their mean is drawn there (`lost` in `jellies_light.hlsl`), and the loose threads have their own direction and ride the frills only a little. A few faint dots are left, seen at four times the size. Live since 22:19 (b3e7e2e30): two windows 60 fps, 8.1 ms, one run; that run's stats said 129 late frames against 4 at 21:09, cause not known. Found by drawing sheets and loose threads apart (`jellies_still --steps level --vector Arm=...`), after three wrong guesses. No `ddx`/`ddy` in these shaders: `jellies_shader_check` knows `fwidth` only.
- A black hole in a bell now and then (owner, 25 Dec, 00:22): a bell pressed on the glass. The points are its inner sheet and stop at the glass; the outer skin lies up to 0.17 of a radius further out, went through, and the camera, which draws from the glass on, cut it off. The inner sheet, which takes light away, was left alone there. Now `jellies_place.hlsl` moves everything by one rising curve that never reaches the glass, so the gel is pressed flat. 410 looks at bells within 2.5 cm of the glass: 104 holes before, 0 after. `jellies_shader_check` draws from the glass on since then, so it would show such a hole.
- Some pinched folds in the arms close up.
- Tank size 3 (one merged tank, 64 animals) has never been tried; the settings have not been moved on a real screen.
- A moving clip as one review card, once the owner has had a look.

## Now (24 Dec, 11:00): the real scene is being built; the live page has stopped

The owner, 10:40: why test in artifacts "rather than just building the scene so that you get the benefits of the same logic that other scenes are using?" So no more work on the page. What it settled goes into the service and Unreal.
- **The contract is `jellies-contract.md` section 0.** Older sections of that file, and the 576-point animal, are out of date.
- **The tank is a box behind the glass, and the screen is its front face.** Owner, 10:35: the animals "don't all need to be in view at all times... they should explore the available tank"; the tank may be the screen's size or larger. So two settings: `tank_size` (1 to 3 times the screen) and `how_many` (1 to 24). Nobody is steered back into view.
- **Travel (fixed in the page's last version, 24, kept in `~/.local/share/screen-machine-jellies/page/`):** the steering was reversed. A harder squeeze pushes that side of the rim forward, so the outside of a turn squeezes harder and the inside first. With less drag: 0.10 to 0.15 bell widths a second, as in the papers.
- **Workflow `wf_c69fbe60-17e`** builds it, and commits nothing: one agent the world (`world/jelly_sheet.py`, `world/jellies.py`, `scene/jellies.json`), one the meshes and shaders, then the level and the still tool.
- **Written by the session itself, in test:** a scene's own settings reach its world (`world.setting(name, value)`), and a record may name a light of its own (`light:`). The scene's record, preset and picker entry are a second part that goes in only with a published level. `wip/jellies/scene.patch` is replaced by these.
- **After that:** the engine jobs through the lead's queue, a look at the stills, a moving clip for the owner.

## Where it stood, and what the page taught (24 Dec, from 04:15)

**The movement is being settled in a live page, not in Unreal yet:** `research_notes/Aquarium views/prototypes/jelly-silk/jellies-live.html` (open it in a browser; it needs nothing else). The owner judges it there. Do not build the world, meshes or points layout further until they like the stroke.
- **The animal:** a bell of 32 x 10 points, four arms of 28 x 5 and 32 fringe strands of 11, as soft sheets (1,232 points, not the contract's 576). It replaces the 16-meridian frame of `jelly-bell/`.
- **The stroke** is table 1 of `jellies-motion.md`: crown still, rim closing most and last. An even squeeze pinches the crown into a knob and looks wrong whatever the water does.
- **What drives it:** each piece of the bell pushes on the water it sweeps through (speed squared), nothing else. No squeeze, no travel: `node cause.js jellies-live.html 28 0 0` shows it. Each beat throws a rolling ring, a second is held under the bell; arms, fringe and specks feel both.
- **Turning** comes from a harder squeeze on one side, about 7 degrees a beat.
- **Compare with film like this:** `dump.js` then `strip.py` lay one beat out in 15 moments; lay real footage out the same way and look at both. That found in one look what an hour of tuning had not.
- **The owner so far:** v1 "smooth enough", but flailing, bouncing off the edge, rims too neat; v2 "the contraction CAUSES the propulsion"; v3 "why don't the tails follow it rapidly, elastically", "the whole hydrodynamics... doesn't look real". v4 "wispier and more floaty and a bit more elastic... but you shouldn't be relying on me for this": judge it against film before showing it. v5 is that.
- **The tails (v5):** the numbers are in `TAIL` at the top of the page: how far arms and threads give, how easily they slip lengthwise, how rough the wake is. The arms are drawn as torn streamers with loose threads; Unreal's arm material needs the same.
- **Rhythm (v6):** owner, 24 Dec: "some jfs pulse more rapidly in succession to achieve velocity, then relax. yours are too narrowly rhythmic". Each animal has a store of strength (`MOOD` in the page): it cruises, sets off in 3-7 quick beats when rested (sooner if it must turn or needs room), is spent, glides, and recovers. `node rhythm.js jellies-live.html 60 3` prints every gap, stroke and speed.
- **Rim threads (v6):** they were braced to the bell and drawn with a fixed curl, so they stood like hairs. Now limp, nearly weightless, pulled by the water where they are, and slack when pushed. Heavy threads act as a sea anchor and halve the speed: keep `TAIL.light` high.
- **v7 (owner, 24 Dec):** "weirdly angular and stuck on" (the arms' cut tops), "much larger than life", "the bell trails... just follow the motion of the bell and the propulsion", "absolutely silky smooth. no jerking". So: the four arms start as one tube, the mouth; the view is life size (nearest bell about a ninth of the width, most 6-10 %); the hem is one skirt of 1,300 drawn threads; force and gel are smoothed (`node smooth.js jellies-live.html 20 5` measures shake).
- **Cost and pace (v7):** 45 steps a second of 3 parts, a curve drawn between them; if the machine is busy it slows evenly and never skips. The tab's title shows frames a second and speed: 55-60 and 100 % with 12 animals in the owner's browser. Below 45 steps the animals swim slower.
- **Particles (v8):** owner: "some particles (at differing depths) which catch the uv too, mostly very fine ones, but show the currents", then "too many... half as much, and none so large". 4,500 fine specks through the depth of the tank, carried by the same water as the animals (`NS` and the point-size cap in the page).
- **The arena (v9):** owner: "within a few seconds all the jfs have left the visible arena". The arena is now what the window shows (`TANK`, sized from the window's real shape); the tank's water leans inward near the edges (`INWARD`), resting animals sink slowly (`SINK`). Steering alone cannot bring back a spent animal. `node inview.js jellies-live.html 90 0,1` gives each bell's share of time in view: 77-100 %, none gone.
- **Rim threads (v10):** owner: "your bell wisps still don't properly express the physics of movement. they trace their path through the water and the prevailing current. RESEARCH IT". Done: `jellies-motion.md` 4e. The threads are now limp lines carried by the water where they are, held only by tension, in the flow the moving bell wall makes (class `Skirt`, function `hold`, options `SKO`). They no longer pull on the bell. `node spikes.js jellies-live.html 20 5` lists the sharpest twitches and what happened then; that found a slack link snapping taut and a three-step tick in the cached water. The arms still use the older sprung sheets.
- **Locks (v11):** set beside the owner's still, the skirt was an even pleated sheet. The drawn threads now lean towards their lock's middle as they go out, each lock has its own length, and the skirt is brighter (the fringe's vertex shader in the page; drawing only, the 32 simulated strands are unchanged). Unreal's thread material needs the same.
- **The owner's review** is queued on the page "Aquarium review" (card `jellies-wisps-10`; the answer appears as `answers/jellies-wisps-10`). Do not end a turn on a question; read the answer at the next stage.
- **The points message is in the tree and in the build session (lead, 24 Dec, 05:36; plug-in commit 69f98cbdc):** `SMShape`, `SMPointsTexture` (the asset class a material names is `SMPointsTexture`), the row width in the header's flags (up to 2,048 points; only rows in use are uploaded), and `mpc:<View>.<Name>` for a view's own collection `/Game/Aquarium/<View>/MPC_<View>`. It compiles and runs without a fault, but **no SHAPE has been sent to a real Unreal yet: that first try is the jellies'.** The handover copies (`wip/jellies/plugin`, `link-service.patch`) are removed; `wip/jellies/scene.patch` (picker entry, lamp setting) still waits for the level.
- **The page rests by itself (v11, 05:30):** it took half of the RTX 4060 from the Lab's reef (23 frames a second instead of 47-50). Nothing is drawn or stepped while the tab is hidden or after 5 minutes without mouse or keys (`?rest=minutes`, 0 never); any movement goes on. Checked headless (`rest.py` in scratch) and on the desktop.
- **The animal in the service's own code (24 Dec, 07:40): ported, by the port's own checks.** `jelly_sheet.py` (numba, about 1,500 lines) steps the page's animal (live 11) and equals the page on every value at every step in the recorded scenarios (open water, the tank, two animals passing, the knobs, the arena's limits; 7,050 animal-steps). One animal costs about 1.9 ms a step on the builders' cores under load, 1.5-1.6 with the C library's maths (then it differs from the page by under 3e-11 bell radii). At 45 steps a second that is about 85 ms of one core each second for an animal: twelve animals need more than one core, so two processes, or fewer steps. The workflow's agent was cut off by the usage limit after writing this and before reporting; **I have not rerun its checks.** Code, notes and the runs' output: `~/.local/share/screen-machine-jellies/port/` (not in git: it carries ports of V8's maths, which are third-party; the service's copy should use the C library's and drop them). It follows live 11; the page has moved on since (next bullet), so it is ported again after the owner's yes.
- **The owner, 24 Dec 09:20-09:25: "lots of pulsing, no locomotion", and on the card "can't tell. need to see moving".** Measured in live 11 (`loco.js`, `loco2.js` beside the page): a beat carries an animal 0.1-0.3 bell widths, 0.07-0.10 widths a second (the papers: about 0.1-0.14 a beat and 0.10-0.13 a second for moon jellies, so the beat is right and the speed a little low). The real fault: over 150 s every animal measured (4, 5, 10, 11) ends at a limit of the arena (side edge, front or back), still beating, its own swimming cancelled by the water that leans inward there; forward progress along its axis about nil for a minute and more. **Cause: the steering was the wrong way round.** `beat()` squeezed the inside of a turn harder; a harder squeeze pushes that side of the rim forward, so the animal turns away from it, and the separate steering push (`SWIM.steer`) had the opposite sign and mostly cancelled it. In still water, wish 90 degrees off (`turn22.js`): squeeze reversed, 4 degrees a beat with that push off and 2 with it on. Fixed in live 13 (`edit23.py` in scratch, not yet in the repo's page): the outside squeezes harder, the inside squeezes first (as Costello 2024 describes), the push agrees with it (`SWIM.steer` -1.6); 6 to 9 degrees a beat. Second cause, too slow: drag `cd` 1.3 to 0.45, `still` 0.1 to 0.03, `row` 8 to 11. Three animals over 90 s now make 1.3 to 2.5 bell widths every 15 s, 0.10 to 0.15 a second, nearly all along their own axis, and none stalls. Still to run: all twelve in view (`inview2.js`), smoothness of animal 3 (animal 5 is smooth); then the page, a clip and the card. The next card carries a moving clip (`clip2.py`): the review page plays `kind: "video"`; one question of about twelve words, one clip.
- **Where the eye stands** (the owner to the keeper, 24 Dec 09:25 and 09:35, about the indoor tanks: "the face of the screen should BE the front face of the tank"; the point of view should be "standing in front of the screen", not the centre of the room). The jellies' level follows it (my reading: this is an indoor tank): `panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`, as the keeper's tanks use. Live it needs a per-scene eye strength in the exhibit record, which the keeper has asked the reef's lead for. The live page is one flat window at life size and does not change.
- **Unreal jobs go through the lead's queue** (24 Dec): `aquarium/tools/unreal_jobs.py add jellies --minutes 6 --who "jellies" "jellies_still --steps materials" ...`, then `wait <id>` in the background (`WORKING_ON_PC22.md`). Never take the lock directly. The day's plug-in build takes the jellies' pieces as committed in 518c06b79.
- **A record file for each scene** is in (bada20467): `aquarium/exhibits/<name>.yaml`. The jellies' own file goes in when its level is in a published slot.
- **The scene switch** is refitted on c4fd098df and handed to the reef's lead to commit (`wip/switch/`).
- **The builders' work** (24 Dec, all five done; nothing has run in Unreal). Keep: `service/glow.py` (the slow drift of the lamp's colour), `wip/jellies/scene.patch` (picker entry and colour setting), `service/shapes.py` (the points link, now in the plug-in too). Rework to the soft-sheet animal: `service/world/jellies.py`, `tools/jellies_export.py`, `unreal/Shaders/jellies_*.hlsl`, `scene/jellies.json`.
- **Known gaps before Unreal:** `SMParams.cpp` cannot set `MPC_Jellies` yet (nobody has done it); the old world's step was over its 6 ms at worst; the lines' white must not follow `max(Tint)`; the preset lands last, after the map is published.

## The film to match (the owner's own reference, 23 Dec, 23:45)

"Blacklight Jellyfish in 4k", Pall Sigurdsson: https://www.youtube.com/watch?v=tskL3a7jxxE (look, never copy). The owner on our first clip: "it's..._ok_. it's not especially sinuous, graceful or elegant, but it's plausible."
**Judge every clip beside this film, moving, not beside a photograph.** Seen in it, moon jellies at 24-31, 56-65 and 89-92 s (the film may be slowed; the look is what counts):
1. **They glide far more than they beat.** The big one at 24 s crosses the picture for four seconds and hardly changes shape. A beat is one slow squeeze, then a long rest. Ours pumped without a pause.
2. **The arms carry the grace.** Sheer veils 1 to 2 bell widths long, trailing where the animal has been, in long S-curves, each its own way, with a curl or a loop at the end. They hardly notice the beat. Their ruffles are few, soft and uneven.
3. **The bells are never neat domes.** Saucers, sagging or kinked to one side, a notch or a fold in the rim, slow to change. No two alike.
4. **Every angle:** many face-on with the four rings and the canals, some edge-on like a leaf, some upside down. They overlap and trail across each other.
5. **The fringe hardly shows.** A thin bright outline does the rim. Ours was heavy hair.
6. **Light:** dense and milky in the middle, almost nothing toward the rim, then the bright line. One hue at a time; near the lamp much brighter than far from it.

## Resume here (23 Dec, 23:00; the VS Code window was about to be reloaded)

**Done**
- All four research notes are written: `jellies-glow-reference.md`, `jellies-motion.md`, `jellies-mesh-prior-art.md`, `jellies-deformation.md` (all in `research_notes/Aquarium views/`).
- **A moon jelly that moves and glows**, drawn on the processor: `research_notes/Aquarium views/prototypes/jelly-glow/` (`glow.py`; `bell.py`, `world.py`, `film.py` are a copy of the research prototype from 22:40 with
  two changes in `world.py`: the arms are rooted below the stomach, and `under()` keeps them from going up through the bell). One beat was looked at as eight stills, and a group of five as one still: dome, horseshoes, fringe and
  frilled arms read like the owner's picture. No film has been watched yet, and the owner has not seen any of it.
- The scene switch is written and tested, **not committed**: `aquarium/handover/wip/switch/switch.patch` (untracked copy; the working folder is `S/switch/`).

**Was running** (S = `/tmp/claude-1000/s/315004999854/scratchpad`)
- The first film, 10 s at 60 a second: PIDs 517129, 517130, 517131, writing `S/clip/out/one-0.mp4` and `one-1.mp4`, joined into `S/clip/out/one.mp4`. If it died: `S/clip/film.sh one 10 one 60 1280x960 1.25`.
- **Subagents and workflows: none.** The research workflow (`wf_151100fa-d6a`, four agents) finished at 23:00 and all four notes are committed; nothing to restart.
- The deformation note says the stroke is too strong (the rim closes 39 %; footage about a quarter, moon jellies 15-18 %): lower `strength` before the next film.
- Otherwise nothing. Its final `prototypes/jelly-bell/` is newer than the copy in `jelly-glow/`; compare the two `world.py` before going on.

**Next, in order**
1. Look at frames of `one.mp4`, copy it to `C:\Users\Greg\Pictures`, open it with explorer.exe. The owner was promised a clip before anything goes into Unreal.
2. The switch: the reef's lead messages when to commit it, about half an hour after the new sea is live and steady. Before committing: check that the patch applies, run `test_service`, `test_link` and `test_the_runner` on the tree as it
   is then, commit only the patch's paths, push. The lead restarts the service.
3. A film of the group; the green-rimmed crystal jelly from the same bell; then the mesh, the glow material and the strands in Unreal.

**The big tank's record** (4c4bc2dcc, for the switch's `EXHIBITS`): world `aquarium.service.world.bigtank:World`, cast `aquarium.service.world.bigtank:Cast`, events `bigtank.EVENTS`, files `aquarium/scene/big-tank.json`, scale 1.0,
eye_back 2.5, eye_drop 0.2, map `/Game/Aquarium/BigTank/BigTank` (not built yet).

**As it was at 21:45**
- Research, four notes to come in `research_notes/Aquarium views/`: `jellies-glow-reference.md` (the Boston tank), `jellies-mesh-prior-art.md`, `jellies-deformation.md`, `jellies-motion.md`.
- `aquarium/service/world/jellies.py`: a first simulation (bell as a bending curve, two-roll water, trailing strands). It runs but has not been judged; expect it to change with the research. Nothing uses it.

**Agreed with the reef's lead (23 Dec)**
- No edits to the Unreal plug-in in the tree until the sea is published. The strands' message is written as new files, with the smallest hooks into `SMProtocol.h` and `SMStateLink.cpp`, in scratch until then.
- Look at how the anemones use the "species" feed first: it may do for the bells.
- Stills are fitted into the Unreal queue when the mesh and material are ready. The switch's design goes to the lead before any edit to `config.py`, `__main__.py`, `runner.py` or `publish.py`.
- One niced process at a time on cores 14-19.
