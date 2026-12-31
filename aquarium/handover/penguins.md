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

## The window, 28 Dec

**The owner, 27 Dec, on the bubble live:** "the hemispherical thing is just distracting because so much of the screen around it is dead space and also FUGLY dead
space"; "instead of a strict concave hemisphere, let's make an extruded concave glass shape that projects into the penguin's enclosure 50cm or something with an
appropriate optical transform effect as a result, but which goes to the edge of the window (less rounded corners than you'd presumably need in the glass
manufacture)"; "something weird and ugly with pixelation of middle of window ... Surely Unreal can cope elegantly enough with an optical transform at output
without a shitty lossy pixelation??"

**Real curved viewing panels** (found 27-28 Dec):
- Big curved aquarium windows are cast acrylic, thermoformed in ovens to the shape (Reynolds Polymer forms spheres, barrels, cones, curved tunnels; its Churchill
  seal exhibit has "concave demi-tunnels", and it makes pop-up panels children put their heads into): https://www.reynoldspolymer.com/capabilities/forming/ ,
  https://www.reynoldspolymer.com/wp-content/uploads/2020/12/Acrylic-in-Modern-Aquarium-Exhibits.pdf (tunnel walls 6 inches thick for a polar bear pool; flat
  mega-panels 15 inches; panels designed to 800 psi membrane stress, a safety factor of about 11).
- Hydrosight's Ozeaneum window: one spherically curved panel about 13 m wide, formed to the radius of its concrete opening, no posts or joints:
  https://www.hydrosight.com/projects/curved-aquarium-window-ozeaneum . Panels are frameless, sealed straight into a rebate in the concrete:
  https://www.hydrosight.com/other/public-aquariums ; builders hide the sealant joint as far as they can: https://www.poolspanews.com/?p=28570 . So the room sees a
  thin dark joint at the edge, no frame.
- Bend radius: cold bending needs about 300 to 330 times the sheet's thickness (https://www.acrylite.co/resources/knowledge-base/article/what-is-the-minimum-raduis-acrylite-acrylic-sheet-can-be-cold-bent);
  hot forming goes much tighter, and no published minimum for thick cast sheet was found. A panel this small (1.65 x 0.93 m, 0.5 m deep, in 2 m of water) would be
  about 50 mm thick: corners of a few cm are taken as what forming allows.

**The optics, and why the bubble pixelated.** Through a curved panel the pool's light bends where it leaves the glass (air to water), so the panel shows a wider
view than its opening, squeezed toward the edges. The bubble drew a wide picture from a camera 40 cm in front of the TV and then re-drew it through the glass: in
the middle that enlarged the engine's picture about 1.9 times, and the live engine (TAA, half the lines, upscaled after) enlarged it again. That is the blocky
middle. Measured on 28 Dec (`<scratchpad>` traces, kept in this note's numbers): for any panel this deep on a window 0.93 m high, the middle needs the camera of a
viewer 2 m back (flat water magnifies 1.33 times), while the edges need the same sharpness across a field 2 to 3 times wider. One camera and a re-draw enlarges the
middle 2 to 3 times; a second camera for the edges still leaves them 2.5 to 3 times enlarged even at full size; rendering it all sharply costs 6 to 9 times the
pixels. So the bend is not drawn after the picture: **each point is moved to where the glass shows it, and the engine draws the bent view at the picture's own
pixels**, as the platform already does for tank glass (`aq_tank_shell.squash`).

**What is built** (`aquarium/scene/penguins.json`, `window` and `eye`; `aquarium/service/world/penguins_set.py`, `panel`, `Glass`):
- One acrylic panel per TV, its mouth the TV's whole face, bulging 0.5 m into the pool. Across it the depth is 1 - r^4 of 0.5 m, r measured to the edge along a
  superellipse of power 24 (was 12): a broad, nearly flat middle, edges rolling back steeply to the frame, corners about 2.4 x 1.3 cm round. The pool's near wall is the TV's
  plane (`rim_deep` 0); the pool's numbers are unchanged, so everything stands 0.5 m nearer the viewer than with the bubble's mouth.
- Seen from a standing eye 1.5 m in front (the camera too): 39 degrees to either side and about 36 up and down in the water (a flat window would show 22 and 13),
  the floor curving up and the surface curving down at the sides. A bird 1 m beyond the glass's front is about 34 cm long on the TV (the bubble's 15). Glass
  to the screen's edge: a grey silicone joint of 2 mm (a few pixels) round it, and the wall it is set in at the corners, both lit by the room and a
  little by the pool beside them, never black. 28 Dec, live at 04:17: the 1.2 cm joint and power 12's 5 x 3 cm corners read as black bands down each side and a
  wedge along the top and bottom; the owner asked for glass that "goes to the edge of the window". (That change is in wip/penguins/next2 until published.)
- **In Unreal:** the camera is the standing viewer's (`eye.back` 1.5, the exhibit record's `eye_back` must be 1.5 too), its picture exactly the TV's pane. Every
  surface material of the scene, the shared water's surface and backdrop and the bubbles included, has `penguins_lens.hlsl` on its world position offset (put on
  by `aq_penguins._lensed`, which wraps the scene's `graph`): for each point, where on the glass the light from it to the eye goes through (Fermat) is read
  from a table of the converged solve (`T_Penguins_Lens`, made by `aquarium/tools/penguins_lens.py` when the spec is written: 192 x 128 x 32 whole floats, by
  the slopes of the point's straight line from the eye and its depth; one table for both TVs) and made exact by one Newton step (none in shadow passes, through
  a Shadow Pass Switch, and none for the bubbles and specks); the point is drawn that far from the eye along the line through that place. Which TV: the eye nearest the view's line (in shadow passes the light's view
  is centred on the camera). A post pass (`penguins_panel.hlsl`, `M_Penguins_Panel`) reads each pixel at its own place and adds only the glass's own light: the
  room in the acrylic (Fresnel, strongest where the edge turns away), a faint green where the light crosses more acrylic, the joint and the acrylic's lit edge.
  `M_Penguins_Bubble` is no longer used. The shadows and fog are worked out on the moved points (as the tank shell's are).
- Test: `aq_penguins.grid(screen)` puts a 3 x 1.8 m checked board (5 cm squares, red every 25 cm) 1.5 m beyond the glass.
- **Cost, P4000, the right TV, 1280 x 720 at 60 % of the lines, 90 frames, all 80 birds of the moment at 476 s** (the same job as the bubble's 40.1 ms):
  **23.3 ms**; shadows 6.1 (11.8), movement 6.2 (10.9), base pass 3.2 (9.0); the bend on every point costs less than the wide camera's extra pool did.
  That job is not the live view. **Live** (28 Dec; `penguins_tree_cost`, a private copy of the live slot `unreal/AquariumPanel`, the north TV as the service opens
  it: 2560 x 1440, half the lines, HDR, TAA, the birds builder's cvars, the 80 birds): the bubble 13.9 ms, 60 a second; the panel with the solve in the shader
  **27.4 ms, 35 a second**: velocities 8.6 (1.7), translucency 3.9 (1.3), shadows 2.6 (0.35), base pass 1.5 (0.44). The solve (march, six Newton steps,
  halvings: 85 sums of the glass's shape a point) ran in every vertex pass, the velocity pass twice. With the table and two Newton steps: 19.0 ms, 52 a second.
  With one step (none for shadows, bubbles, specks and birds) and the set kept out of the velocity pass and its shadow pages kept
  (`world_position_offset_writes_velocity` False, shadow cache `Rigid`: it never moves): **15.8 ms, 60 a second** (59.4 pictures, 12 gaps; the profile's
  median 16.2): velocities 2.7 (1.7), translucency 1.8 (1.3), post 1.8 (1.7), shadows 0.4 (0.35). What is left over the bubble is mostly the birds, now
  twice as large on the TV.
  The table alone is p90 1.6 px out; one step makes it p99 0.18 px (the old shader's own solve was p99 12.7 px out: the corner streaks).
  The pg world sends its first state 27 to 56 s after the engine opens (a cold build; saved.py keeps it after); a cost run must settle longer than that.
- Seen at 100 %: the middle is drawn at the picture's own pixels (birds, floor and grid sharp). In the last few pixels round the edge, most at the corners,
  where both edges roll at once, the pool is squeezed hard and its light (worked out on the moved points) streaks: the glass's edge, as a real one blurs.
- **The shape and the tell, 28 Dec** (in `wip/penguins/next3` until published). The owner: "the shape of it is unusual and so when you see it with the
  animals in, it isn't intuitive ... (a) make its shape a little less strange (e.g. less 'sharp' edges) and (b) add some visual hints as to its shape (e.g.
  some subtle reflections as a tell?)". (a) The panel is now a **pillow**, `window.form` "pillow": depth -D (1 - |x/A|^2)(1 - |y/B|^2), D 0.35 m: one even
  bow across the whole sheet, as a thermoformed sheet sags, no flat middle and no knee near the edge; it meets the frame at the 2 mm joint, the corners are
  where both bows reach zero. Each TV sees about 32 degrees to either side, 30 up and 27 down (power 24 at 0.5 m: 39 and 36); a 65 cm bird 1 m beyond the
  glass is 31 cm long on the TV. Lens table rebuilt for it (p99 0.02 px after the Newton step). (b) Real curved windows and tunnels show their shape by the
  room's lights reflected in them, the ceiling fixtures above all, bending along the curve; curved panels gather reflections from round corners
  (https://www.nikonusa.com/learn-and-explore/c/tips-and-techniques/how-to-take-great-photos-at-the-aquarium ,
  https://www.the-digital-picture.com/Photography-Tips/aquarium-photography-tips.aspx). `penguins_panel.hlsl` traces each pixel's reflected ray into the
  viewing room: two diffuse ceiling panels (1.3 m up, 0.9 and 2.4 m out, soft, about 40 cm wide, `LAMP` 1.0 in `aq_penguins`) give soft sheens that bend with
  the glass, Fresnel brightens them toward the edges, and the viewer's own dark shape sits faintly in the dim room term. Thin 12 cm strips at `LAMP` 2 read as
  scratches or fishing line (first stills), so they were widened and halved.
  Live cost (P4000, the same live setup as above, warm world): 16.3 ms, 59-60 a second (profile median 16.5 against the power-24 panel's 16.2; the post
  pass with the traced reflections 1.8 ms, unchanged).
- Stills of the TVs are taken with `view_panel.json` (the cameras from this window's eye, written by `scene_glb.view_doc` from the pg copy) until the repo's
  `aquarium/scene/penguins.json` has the new `window` and `eye`: scene_still writes view.json from the repo's at every job.

## The window, 27 Dec (the bubble: replaced 28 Dec, above)

**The owner, 27 Dec:** "the penguins are meant to be behind a fisheye glass window -- like the one in london zoo ... we're meant to see far more"; "it's a big concave
hemisphere that kids climb into"; "because of the concavity of the glass, it also has a slightly fisheye effect"; "tank too small & featureless".

**What London has** (sources found on 27 Dec; the exact size and the acrylic's thickness are published nowhere that was found):
- ZSL calls it the **underwater viewing bubble** ("see them diving down to catch their fish from our underwater viewing bubble"):
  https://www.londonzoo.org/zoo-stories/blog/seven-zoonormous-things-see-london-zoo . A guide: a transparent dome that comes out into the pool, among the
  penguins: https://www.greatbritain.info/en/london/things-to-do-london/london-zoo/ . Designcurial (Wharmby Kozdon, 2011): laminated glass at two of the pool's
  edges, and a porthole under a bridge: https://www.designcurial.com/news/penguin-beach-at-zsl . The porthole itself: https://www.youtube.com/watch?v=uCC9KDb4xN4 at 2:42 to 2:47.
- Penguin Beach: about 1,200 m2, 450,000 litres, 1.5 m deep on average (the old pool was 0.5 m), three underwater viewing places, Humboldt penguins:
  https://londonzoo.org/chill-out-penguin-beach-summer , https://blooloop.com/?p=68630 , https://www.buxtonbuilding.co.uk/projectportfoliopage/penguin-beach%2C-london-zoo
- The owner's picture: a round opening in dark red-brown sculpted rock, a yellow-ochre rim, a broad pale aqua band (the acrylic's own thick edge, carrying the pool's
  light), and through it the whole bright pool: the pale floor curving away below, the surface close overhead, birds small and far. **Size:** a child of about 1 m
  standing in the bubble is about 0.75 of the opening's height, and stands further off than the rim, so the opening is about 1.5 to 1.7 m: **1.6 m** is used.

**The optics.** Seen from the middle of a hemisphere every ray meets the glass square on and goes straight through (why camera dome ports have no bend). From
further back the rays meet the glass slant, and going from air into water they bend toward the glass's normal, which points out from the middle: so they spread.
The view through a concave bubble is wider than through a flat window of the same size, and straight lines bow, more toward the rim: a slight fisheye. With this
layout (eye 3.3 m from the mouth), flat glass of 1.6 m would show 14 degrees either side; the hemisphere shows 43 (`penguins_sketch`).

**What is built** (numbers in `aquarium/scene/penguins.json`, `window`; `aquarium/service/world/penguins_set.py`, `Glass`, `away`):
- A full acrylic hemisphere 1.6 m across, bulging 0.8 m out into the pool, seen from its hollow side; round it an 8 cm pale aqua flange and a 7 cm ochre lip in the
  rock wall. In the pool its mouth is 0.5 m behind the TV and its top 25 cm under the surface (0.68 room metres, the water block's).
- The picture is what somebody standing 1.5 m in front of the TV sees: the whole round window centred, the lip taking 92 % of the TV's height, rock in the corners and
  sides. For that the mouth stands 3.34 m from that eye (in the picture's own frame, moved from the pool's by `Glass.shift`).
- Through it: 43 degrees up, down and to either side, bent by Snell at the glass (air to water). A bird 1 m beyond the bubble's front is about 15 cm long on the TV.
- **In Unreal:** the engine's camera stands 40 cm in front of each TV (`eye.back`, and the record's `eye_back`), which takes in about 49 degrees up and down and 64 to
  either side. A post-process pass (`aquarium/unreal/Shaders/penguins_bubble.hlsl`, `M_Penguins_Bubble` on the level's post volume, before the bloom) redraws the
  whole screen from the standing eye: the wall (the stone's map, tinted, raked by a lamp, the pool's light spilling round the window), the lip, the flange, and in
  the glass each pixel's ray bent at the hemisphere and followed through the pool by the engine picture's own depth (22 steps and 5 halvings), so near birds are
  seen from the glass, not from the camera. The shared water, surface, specks and bubbles are bent with everything else. The old wall and rim meshes are no longer placed.
- **The pool** (`set`): 30 m across between the beach and the bank, 16.5 m to the far bank, 2 m deep at the wall, 2.45 m where the birds dive, climbing to a far bank;
  the beach rising to the left (the left TV looks up it), a bank on the right; 14 rocks of eight shapes (stacks through the surface before each window, a long low
  shelf along the near wall, an island out of the water in the middle distance, boulders, humps up the beach and at the far bank), the grille and the inlet.
  It stays inside the water's own reach (`water.far` 14: its volume ends about 17 m out and 14 m to either side); a bigger pool needs that raised first.
- The birds come to the glass's front now (`Pool.domes`: the front of the bubble, 0.8 m out), and the bubble is a solid sphere they keep off.
- **Tried and dropped:** following each ray by the engine picture's own depth (a march, then a fixed-point guess): the depth is coarser than the picture and tore
  near birds into blocks and fragments. The rays now go to the pool's surface or floor (each a level plane), at most 15 m: clean everywhere; a bird near the rim is a
  little out of place.
- **Cost, P4000, the right TV, 1280 x 720 at 60 % of the lines, 90 frames** (`aquarium/handover/wip/terrarium/cost_read.py`, median GPU): before (flat glass, 5 birds)
  14.6 ms; now with no birds 11.2 ms (the bubble's pass itself 0.37 ms, as the post-processing before it was 0.34); now with all 80 birds of the moment at 476 s
  40.1 ms: their shadows (11.8), movement (10.9) and base pass (9.0). The close camera's wide picture takes in the whole pool, so every bird is drawn.
- Stills: `<workspace>/renders/unreal/penguins_bubble3_south/0000.png`, `penguins_bubble3_north/0000.png`; the chooser `<workspace>/review/penguins-v1/chooser.jpg`.

## The layout, and what each window sees (24 Dec: the old porthole, replaced by the bubble above)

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

**Superseded 27 Dec ("The window, 27 Dec": the bubble is drawn, bent, in Unreal). Was: not in Unreal's first version: the dome's bend.** Unreal draws flat glass (11 degrees up and down where the dome's bend gives 30/26), because the shared water's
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
