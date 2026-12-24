# Jellies: what 23 Dec taught (for the brief of the eight remaining views)

Written 24 Dec, 00:15, from the session's own time stamps. The scene started 21:22, so this is under three hours of work, nothing of it yet in Unreal.

**1. Where the time went (21:22 to 00:15, overlapping).** Choosing and briefing 10 min. Research by four helpers 21:30 to 23:00. The scene switch about 60 min spread over the evening, plus refits after three commits underneath it. First prototype and its film 22:00 to 23:30. Session reload 23:00 to 23:07. Five builders 23:23 onward, three done by 00:01. Redoing the movement from 23:33. Waiting for the Unreal lock: none yet, the turn has not come. Waiting for processor time: at least 25 min, with one shared job slot and a load of 16 to 25.

**2. What the owner corrected.**
- "The models and the deformations and the fluency of the movements... NOT any sort of backdrop." My plan had begun with the tank. Asking "which real one have you seen that you loved?" first would have caught it.
- "why aren't you parallel processing all the real work". I had held the build until the look was settled.
- "it's..._ok_. it's not especially sinuous, graceful or elegant, but it's plausible" (first clip).
- "have you relied on videos like this for reference of fluency and motion?" I had taken numbers from papers and film, and judged my clip as stills beside photographs. A reference film agreed in the first ten minutes, and my clip watched beside it, would have caught both.

**3. Built, and useful to others.**
- The scene switch: general (see A).
- `aquarium/service/shapes.py` and the plug-in part in `handover/wip/jellies/plugin/`: general transport (see B).
- `silk.py` (scratch, moving into the repo next): limp sheets carried by water. Small-step position-based solver, drag that is quick across a sheet and slow along it, swirling water from a few waves. General for anything thin and soft: kelp blades, veil fins of fancy goldfish, plant leaves, deep-sea animals. Build another grid and list of links.
- `draw.py` beside it: draws thin sheets as glowing gauze on the processor. Only for glowing or see-through things.
- `aquarium/tools/jellies_shader_check.py`: compiles shader files with dxc and draws their own text on the processor. The method is general, the file is ours.

**4. Shared things.** `config.py`, `__main__.py`, `runner.py`, `supervisor.py`, `hub.py`, `views.py`, `publish.py` for the switch; `SMProtocol.h`, `SMStateLink`, `SMSubsystem.cpp` for the plug-in; the unbuilt AquariumDev folder; one processor slot; the unreal/ folder that every command copies. With eight scenes these collide: the plug-in, the engine's build folder, the lock and the processor. Not the worlds, exporters, meshes or materials, if each scene has its own files.

**5. What I could not shift myself.** My turn in Unreal, the plug-in compile, the switch going live, processor time.

**6. The research beforehand.** The brief in AQUARIUM_VIEWS.md was about the tank and its light: of little use after the owner's own brief. Held: pulse rates, sizes, the green ring. Misleading: reading "a pulse" as the thing to animate. In the owner's film most animals mostly glide and fold. No written source said so; twelve frames of film did.

**7. How far offline work carried.** It settles movement, shape and most of the look of a glowing scene. It cannot settle bloom, video compression of dark gradients, frame rate, or how it reads on the wall. For lit scenes (planted, terrarium) expect it to settle movement only.

**8. Helpers.** Four researchers, then five builders (meshes, material, world, link, light) against a one-page contract. The contract worked: no collisions in files. The fault was order: meshes and world were built on a movement the owner then found only plausible, so both need rework. Next time: link and light at once, meshes and world only after the owner has liked a moving clip.

**9. Costs measured (niced, crowded cores, one thread).** A 1280x960 frame of the first renderer: many seconds. The sheet version: 7 animals, about 7 ms a frame each at 6 small steps, compile time included; a 800x450 frame about 2 s. Mesh export 35 s. dxc 25 s. SHAPE 369 kB a tick, packing 0.7 ms median. Unreal stills, imports, material builds: don't know yet. Nothing here cost the live picture frames that I know of; I did not measure it.

**10. AQUARIUM_NEW_SCENE.md: the paragraph to add.** "Before research: get one real film the owner loves, name its three or four telling seconds, and lay twelve frames of them out in time. Write down what moves and what does not. Every clip you make is laid out the same way and put beside it. Do not start meshes or a world until a rough moving clip has been liked."

**11. My first three hours tomorrow.** 0:00 film and its frames. 0:20 the roughest physical model of the one thing that matters, in one file, no contract. 1:00 a nine-moment sheet beside the film's; change the model, not its numbers, if the kind of motion is wrong. 1:30 a ten-second clip to the owner: that is the earliest thing worth showing. After a yes: the contract, then helpers. 3:00 first import waiting in the Unreal queue.

**12. Left before it is live and seriously good.** The sheet movement into the world and the points layout, meshes to match, the plug-in compiled, materials tried in Unreal, stills, a live run, the scene's settings and picker entry. My guess, not a measurement: one more working day, and four to six holds of the Unreal lock.

**A. The switch.** Written and tested in a copy (178 tests and the rehearsal pass; a last recheck on tonight's newest commits is running). Not committed: the reef's lead calls the moment. A scene supplies a record in `config.EXHIBITS`: map, world, cast, events, its files, scale, the eye's distance and drop. Today that is one entry in a shared file. Letting each scene have a record file of its own would be a small change and is worth making before eight scenes start.

**B. SHAPE and the points texture.** It carries positions: up to 80 rows of 576 points, one more number each, every tick, for one scene at a time. Good for a few dozen soft animals whose shape is simulated. Kelp, plants and anemones by the hundred should bend in the shader from a few numbers each instead; flippers and bones belong in the record or a skeleton. The plug-in part is written and passes the compiler's syntax check, never linked or run. The sheet version of our own animal needs about 880 points, so its width will probably grow. The size should be a scene's choice.

**C. The four-agent research run.** 57 to 90 minutes. Worth it for the glow (what fluoresces, what colour) and for ruling out bought or borrowed models. Poor value for movement. Next time: one helper, 30 minutes, asked for films first with the seconds named, then sizes and rates; a second only where the science is really unknown.

**D. What would have reached graceful sooner.** A film to match before any code, and asking "what kind of thing is this?" The first version was an umbrella frame that opens and shuts. The animal is a limp sheet in moving water. Changing that took under half an hour once seen; tuning the umbrella would never have got there.
