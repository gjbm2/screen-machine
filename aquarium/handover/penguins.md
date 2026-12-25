# Penguins: what we are making (Run 1, 24 Dec 2026)

Written by the builder of Run 1. Nothing here has been in Unreal. Nothing is committed.
The research is in `research_notes/Aquarium views/penguins.md`; where this note differs, this note is from the film and the measured layout.

## The owner's brief, in their words

- The list (`docs/AQUARIUM_VIEWS.md`, 23 Dec): "The underwater window of a zoo's penguin pool. The reference is London Zoo's: a big round window set deep in
  dark rock, a thick pale rim, bright turquoise water, a pale sloping floor, the rippling surface seen from below, a penguin gliding past. Nobody in front of it."
- The owner called the window hemispherical (research note, line 3).
- For every indoor view: "You can see it is a container ... The TV should read as a window into a real space, not a screen."
- For every scene: "Animals are animals ... we don't want to stage things. The point is to configure and parametise a system and have the interactions emerge."
- Their picture: `OneDrive\Private\penguins-london-zoo-window.png`. It has somebody's child in it. It is not in the repo and not on any card.

## The film

**London Zoo, Penguin Beach, filmed in sun by D&B TRAVELS (2017, 4K): https://www.youtube.com/watch?v=5QVVPDpeiJk , 0:42 to 0:58.**
It is the pool in the owner's picture, with the same birds, in bright turquoise water. The camera is at a flat side panel at the waterline, not at the porthole.

The telling seconds:
1. **0:43 to 0:45, the dive.** A floating bird tips its head down, throws both wings out, drags a plume of air under, beats three or four times and is up again, gliding.
2. **0:47, the empty window.** No near bird for two seconds. A pale floor under a moving net of sunlight, and one far bird as a pale hull joined to its double.
3. **0:49 to 0:51, the hull.** A bird paddles along the surface, half out of the water, one wing hanging down.
4. **0:56 to 0:58, the close pass and the turn.** One bird slides past belly to the glass with its wings folded back. A second curls its whole body and turns in its own length.

Twelve frames of these, in time order: `<workspace>/assets/penguins/references/film-sheet.jpg` (the part of each frame under water; the tops show the zoo's visitors).
The film at 1080p and the frames are in `<workspace>/assets/penguins/references/film/`. They are other people's work and stay out of git.

Looked at and not chosen (frames of each were viewed):

| Film | What it is | Why not |
|---|---|---|
| https://www.youtube.com/watch?v=dI62MB6XfCw (2011) | The same pool from under water for 50 s: a flock passing, the floor grille, a leaf | 480p and green. **Keep as the second reference: it shows the flock, and where birds are in the water** |
| https://www.youtube.com/watch?v=uCC9KDb4xN4 at 2:42 to 2:47 (2025) | The porthole itself, from outside and through it | No birds in it. **Keep for the window:** it sits under a timber bridge in dark rock; green-turquoise water, a pale floor streaked with algae |
| https://www.youtube.com/watch?v=0PXELRXvAas | One Humboldt in a dark indoor tank | Watermarked, dark. Shows steep dives and a bird hanging at the surface with its head under |
| https://www.youtube.com/watch?v=HMc3dmHlelk | Stock clips: birds paddling at the surface, heads | Murky water. Good for plumage |
| https://www.youtube.com/watch?v=7JXgZBAlhk8 | Edinburgh Zoo's window | Gentoos, murky green |
| https://www.youtube.com/watch?v=3ELF4iGMjJA , https://www.youtube.com/watch?v=pMgbBgBXvMk | Rostock; London's feeding show | Filmed from above the water only |

## What the TV is

**A round porthole 1.10 m across, bored through a thick dark rock wall into a zoo's penguin pool. The TV is the face of the wall.** The glass is a shallow dome
22 cm behind it. The pool is life size. The dome makes everything smaller: a 65 cm bird 1 m out is drawn 35 cm long.
The container is the wall, the pale rim, the pool's floor and banks, and its surface.

## What must be seen in the first ten seconds

1. A hole in a dark wall, with a thick pale rim that is wider on one side and lit from inside by the pool.
2. Bright turquoise water over a pale floor, and light moving on that floor.
3. The surface from below across the top, rippling, as bright as the floor.
4. A bird: most often a pale hull at the surface joined to its upside-down double.
5. Often, not always: one bird crossing about 1 m out. Nothing is staged, so the stocking has to make this likely (see "all day").

## What moves and what does not (seen in the twelve frames and the stretches between)

- **Bursts, then coasting.** In the dive the wings beat about three times a second for one second. Then the bird glides for a second or more with no beat.
  In the close pass there is no beat at all for 1.1 s: the wings lie back along the flanks and the bird slides across the picture at about 1 m/s.
- **The head leads.** Bill and neck are stretched forward. In the dive the head goes down first and the body follows as one stiff piece, about 25 degrees nose down.
- **The wing is a flat stiff blade.** It hinges at the shoulder, a third of the way along the body. The root leads and the tip follows. It goes from straight out
  to straight down. It does not ripple.
- **The body does not bend to swim.** It bends only to turn: the whole bird curls into a C and comes round in half a second, within its own length.
- **The feet trail** behind the tail, together, and splay to steer. At the surface they paddle.
- **Air lags.** A dive drags a plume under. The back wears a silver coat of bubbles for seconds afterwards. Bubbles stay where they were shed and rise.
- **What only drifts:** floating birds bobbing, the net of light sliding over the floor, far birds as pale shapes, a leaf.
- **What does not move:** the floor, the banks, the wall, the rim, the rock.

## What kind of thing the hero is

**A buoyant, rigid spindle rowed by two stiff blades.** It flies under water in bursts and coasts between them. When it stops it floats up. It steers by rolling
and by arching its whole body, with the feet as rudders. It carries a coat of air that leaks.

It is not a fish (no wave runs down the body). It is not a bird flapping along a drawn path at a steady beat.
So the model is a rigid body with buoyancy and drag, a push from each half of each stroke, and two hinged plates. It is not a flap cycle played on a spline.

## What a Humboldt penguin does all day

One kind of animal. Numbers are from the research note unless marked "film".

| Habit or urge | Numbers | Reacts to |
|---|---|---|
| Being in the water at all | A quarter of the day (24.6 % at one UK park). Almost none at night: 28 swims in 63 nights at one zoo | Light, the others, the feed |
| Floating at the surface | The everyday state in the water. Paddles with the feet, one wing hanging as a keel and the other laid back along the water line (film, 0:49 to 0:51), head under to look down, preens on one side | Others near it; things floating |
| Diving and flying | Speed 0.8 to 2.1 m/s. Beat 1.4 to 2.5 a second in the measured data; about 3 a second in the film's dive | Its own urge; a neighbour passing |
| Gliding | Whole seconds with no beat, wings back (film, 0:56). Slow birds glide more; above 1.25 m/s they beat steadily | |
| Floating up | Always, when it stops beating. It never hangs still in mid water | |
| Turning | Belly to the inside of the turn. 6 degrees of bank in gentle turns, 15 in tight ones. A tight turn is a curl of the whole body (film, 0:58) | Walls, banks, the glass, each other |
| Following | Two to four together, 6 to 10 times an hour, matched in speed, not in stroke | A neighbour setting off |
| The flock swim | 12 to 20 birds lapping one way for 2 to 5 minutes, two or three times an hour. The 2011 film shows about 17 at once, thinning and refilling within a minute | Enough birds in the water at once |
| Looking in | 4 to 6 an hour: slows 1 to 1.5 m out, stops beating, slides past at 0.5 to 0.8 m/s with one eye to the glass, under 2 s | The glass, as a thing in its pool. Not the viewer |
| Chasing | Two or three an hour, mostly young birds | Another bird close |
| Going in and out | Walks in from the beach or plunges; one or two leaps an hour | The beach; the others |
| The leaf | Young birds tug at floating things, about once in two hours | A floating thing |
| The feed | Once a day. Everyone is in the water | The keeper's time |

**Stocking is the lever.** 28 birds, so about 7 in the water by day and 12 to 20 in a flock swim. The research's sum: with 8 under water, some bird is in view
98 % of the time and a bird at least 25 cm long on the TV passes about 3.6 times a minute. Run 2 counts this for the real layout.
In the film's 16 seconds four birds came within a metre of the glass. That was a busy sunny day and is not a rate to copy.

## The layout, and what each window sees

**Redone 24 Dec, 09:40, for the owner's viewpoint** ("standing in front of the screen", not the room's centre). `<workspace>/review/penguins-1-film/layout.jpg` shows the old one.

Tool: `aquarium/tools/penguins_sketch.py`. It sends rays from the eye of somebody standing in front of each TV, down the bore, bends them at the dome and follows them
through the pool. The window is `aquarium/service/panes.py`'s: `panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`. **Every number of the layout is in
`aquarium/scene/penguins.json` (`eye`, `window`, `set`), and the tool, the world and the films read it there** (`aquarium/service/world/penguins_set.py`). Picture: `<workspace>/assets/penguins/motion/layout-standing-eye.jpg`.

**One pool, two windows.**

| | |
|---|---|
| Opening | 1.10 m across at the TV's surface. Its top is 3 cm below the top of the TV. The TV's bottom edge cuts off the lowest 18 % |
| Rim | The bore is 22 cm deep and narrows to glass 1.00 m across. Seen straight on, it is even all round |
| Dome | Height 0.66 of the glass's radius (33 cm) |
| Pool | 14 m from the near wall to the far one. Surface 0.80 m above the glass's middle. Floor 0.60 m below it at the wall and 1.05 m below it 4.5 m out, then climbing to a far bank from 6.5 m |
| Left window (south TV) | The foot of the beach. A slim rock stack through the surface in its left third, a boulder at its foot, a low far rock right of the middle |
| Right window (north TV) | The deep end: a dark floor grille 4 to 5 m out, the inlet pipe, a broader stack further off in its right third, the same low far rock left of the middle |

Measured (480 px a window, no bird in the picture):

| Share of the whole picture | Left TV | Right TV |
|---|---|---|
| Dark rock wall | 45.8 % | 45.8 % |
| Pale rim (with the glass's bright edge) | 19.8 % | 19.8 % |
| Floor within 9 m | 14 % | 13 % |
| Water surface from below, within 9 m | 12.5 % | 13 % |
| Set: rocks, grille, pipe | 4 to 5 % | 5 % |
| Open water (anything beyond 9 m) | 3 % | 3 % |
| All that is through the glass | 34.4 % | 34.4 % |

- Each window looks 31 degrees to either side, 30 up and 26 down. From 3.3 m out the two share some of the pool, so a far bird can be in both at once, as in a real pool.
- A bird 1 m out is 30 cm long on the TV (it was 35 cm from the room's centre). A bird that passes the dome itself is two to three times that.
- A floor grille nearer than 3 m is below the TV's bottom edge.
- At 30 cm deep the rim takes much more of the picture: the bore stays at 22 cm.

Judged by eye: both windows read as a hole in a wall with water behind, and neither repeats the other. The rocks are plain ellipsoids and look it.
The grey picture cannot say whether nearly half a TV of dark rock reads as rock on the real panel: that is the first Unreal test.

## Photographs

Open licences only (Wikimedia Commons, iNaturalist). In `<workspace>/assets/penguins/references/`:
`photos-bird.jpg` (every side of the bird) and `photos-set.jpg` (windows, pool floors, rockwork, the surface from below), each with a `.sources.md` beside it
(title, author, licence, link). Everything gathered (260 pictures) is in `photos/raw/` with `found.json`.
No open photograph of London's porthole itself was found: for its rim and rock there are only the owner's picture and the 2025 film at 2:43.

## What the view needs from the shared work

- **The tank shell: no.** The container here is the wall, the rim and the pool. They are this view's own.
- **The reef's surface from below,** rewritten for a shallow pool: at these angles it is a mirror, so it shows the pale floor, each floating bird's double, and rings.
- **A wing bent in the shader, as the manta's.** Each bird sends the wire record and 15 numbers more, this tick and last. What each one means, and its scale, is
  written once, above `to_record` in `aquarium/service/world/penguins_body.py`: each wing by itself (flap at the shoulder and the tip, sweep, twist at the shoulder and at
  seven tenths), each leg and web, the air in its coat; the curl, the head and the arch are in the usual fields. The two wings differ in every turn and lie still in a
  glide, so one stroke phase cannot carry them. `from_record` reads it back, and the grey films are drawn from that.
- **Air.** One number a bird for how much air its coat holds (the silver back), in a spare byte. The bubbles are the shared part (`platform/bubbles.md`): the owner's word is that a bird that dives in must trail them.
- **A band and a seed** for each bird (a coloured flipper band, markings that differ): fixed, two bytes.
- **Its own eye and scale** in the scene switch: life size; `eye_back: 1.5`, `eye_drop: 0.065`, `eye_strength: 0` in its record.
- **The count of what each TV sees** (the big tank's tool, made common).
- **Light on the floor** from the reef's patterns, with shorter waves. Soft shadows of low birds on the floor.
- **The dome's bend** in Unreal is this view's own risk (research note, section 7). Not in Unreal's first version (flat glass): the shared water and bubbles have no lens for a scene, and live the camera is the plug-in's (`wip/penguins/together.md`, "Not in this version"). The rim and rock wall are this view's own meshes, unlit (`penguins_room.hlsl`).

## The owner's choices, and which I took

| Choice | Took | The other, kept cheap |
|---|---|---|
| How round the dome is | The shallower one (0.66): looks 28 degrees up and 25 down; a bird 1 m out is 35 cm long | A full hemisphere, `--bulge 1.0` (measured with the 0.90 m ring): 44 degrees up and down, bird 33 cm. Flat glass, `--bulge 0`: bird 47 cm, but only 7 degrees up and down, so 40 to 49 % of the glass is plain far water and the near floor and surface are gone |
| How big the ring | 1.10 m, lowest part cut off: water 38 % of the picture, rock 46 % | The whole circle at 0.90 m, `--ring 0.9`: water 24 %, rock 58 %. Also 1.20 |
| The rim from where people stand, or from straight on | **Settled by the owner, 24 Dec:** somebody standing in front of each TV; the rim is even all round | |
| Sun or cloud | Sun, as in the film: the moving net of light is what makes an empty window alive | Bright cloud, as in the owner's picture. Only the light changes |
| Evening | The pool's clock shifted, so its afternoon falls in the owner's evening | An honest, nearly empty night. One number in the scene's file |
| How many birds | 28, so that the windows are rarely empty | Fewer. One number |

## Where it stands (Run 5, 25 Dec, after the engine stage)

The stages' notes: `aquarium/handover/wip/penguins/` (`motion.md`, `world.md`, `shapes.md`, `mend.md`, `together.md`, and **`engine.md`: the first pictures from Unreal**).
The scene's record for the switch is `aquarium/handover/wip/penguins/penguins.yaml` (not yet in `aquarium/exhibits/`: the keeper and the reef's lead put it there).

In Unreal (`engine.md`): the meshes, maps, materials and both TVs' levels are made in `/Game/Aquarium/Penguins/`, and stills of both TVs have been judged in rounds
beside the film, the owner's picture of London's window and the live scenes. It reads as a round window in warm brown rock with a pale aqua rim, onto a turquoise
pool over a pale floor with its moving net of light; the world's own birds, drawn where the world has them, read as Humboldts close to the glass, and the one soft
skin holds over a whole stroke (no tear at a shoulder or hip). The chooser's still: `<workspace>/review/penguins-v1/chooser.jpg`.

**Not in Unreal's first version: the dome's bend.** Unreal draws flat glass (11 degrees up and down where the dome's bend gives 30/26), because the shared water's
surface, specks and shafts and the shared bubbles have no place for a scene to bend their points, and the plug-in brings its own camera.

**Worst in the still** (`engine.md`, "Still wrong"): the wall reads as a flat painted panel; the rim a little like a metal ring; HDR headroom 1.72x, short of 2.5;
the birds' backs mid-grey, not near-black. The pool's own daylight map is made by `penguins_spec` but not yet brought into Unreal (the reef's blue stands in).

**Not yet seen: the birds moving in the engine.** Posed stills cannot show ghosts, the engine's in-between or motion blur; that needs the plug-in (live or `private_engine`).

## Next: in the engine

`engine.md`'s "Next" has the order. Briefly: the keeper puts `penguins.yaml` into `aquarium/exhibits/` and the lead publishes only `Content/Aquarium/Penguins`;
then the first look at the birds moving through the plug-in (ghosts, the in-between, `lines`); then the worst of the still: `engine.md`, "Still wrong".

To make it again from nothing, each a single job of the Unreal queue, with `Q="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs add penguins --minutes 5 --who Penguins"`
and `T="scene_still --module aq_penguins --shaders penguins_*.hlsl"`, after `aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_spec` (it also makes the pool's daylight map):

1. `$Q "$T --name penguins_bring --steps bring"`
2. `$Q "$T --name penguins_materials --steps materials"` (the water's volume may say DID NOT COMPILE on its very first creation: run `--call "materials=materials(['water'])"` again)
3. A still of a moment of the world: `aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_engine moment --at 476 --seed 2`, then
   `$Q "$T --name penguins_moment_north --size 1280x720 --steps level,still --call \"level=level('north-screen', 'moment')\" --rest \"level('north-screen', 'none')\""`
   (`'none'` for no birds, `'hero'` for the posed hero; `--call "still=still({out}, {w}, {h}, exr=True)"` for a scene-linear EXR to measure the headroom).
