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
| Floating at the surface | The everyday state in the water. Paddles with the feet, wings held out as keels, head under to look down, preens on one side | Others near it; things floating |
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

Tool: `aquarium/tools/penguins_sketch.py`. It sends rays from the room's eye through each real TV, down the bore, bends them at the dome and follows them through
the pool. The windows and the eye come from the room's record (`bigtank_tank.panes()`, life size). The layout's numbers are constants in the tool for now.
Picture: `<workspace>/review/penguins-1-film/layout.jpg`.

**One pool, two windows.**

| | |
|---|---|
| Opening | 1.10 m across at the TV's surface. Its top is 3 cm below the top of the TV. The TV's bottom edge cuts off the lowest 18 % |
| Rim | The bore is 22 cm deep and narrows to glass 1.00 m across. The glass is set 30 % of the way towards the room's middle, so the near rim is not a hairline |
| Dome | Height 0.66 of the glass's radius (33 cm) |
| Pool | 14 m from the near wall to the far one. Surface 0.80 m above the glass's middle. Floor 0.60 m below it at the wall and 1.05 m below it 4.5 m out, then climbing to a far bank from 6.5 m |
| Left window (south TV) | The foot of the beach: the floor climbs to the left and leaves the water 7 m left of the window. A slim rock stack through the surface in its left third, a boulder, two low rocks in the haze |
| Right window (north TV) | The deep end: a hollow, a dark floor grille 4 to 5 m out, the inlet pipe, a rock stack through the surface near its right edge, a bank beyond |

Measured (480 px a window, no bird in the picture):

| Share of the whole picture | Left TV | Right TV |
|---|---|---|
| Dark rock wall | 45.8 % | 45.8 % |
| Pale rim (with the glass's bright edge) | 16.3 % | 16.7 % |
| Floor within 9 m | 14.0 % | 11.6 % |
| Water surface from below, within 9 m | 13.5 % | 13.6 % |
| Set: rocks, grille, pipe | 6.4 % | 7.1 % |
| Open water (anything beyond 9 m) | 4.0 % | 5.3 % |
| All that is through the glass | 37.9 % | 37.6 % |

Of what is through the glass: floor 37 % and 31 %, surface 36 % and 36 %, set 17 % and 19 %, open water 11 % and 14 %.
A bird-sized grey body 1 m out covers 2 % of the picture.

What the tool showed that the notes did not:
- **The two views fan apart.** The room's eye is 0.9 to 1.1 m to one side of each TV. The left window sees 38 degrees to the left and 19 to the right; the
  right window 13 to the left and 40 to the right. Nothing within 14 m is in both. So a bird leaving one window is gone for 2 m or more before the other can show it.
  Each window's rocks had to be put inside its own fan; an island between the windows was seen by neither.
- **The rim is uneven by itself,** wide on the outer side and narrow towards the room's middle. That reads as a hole in a thick wall, from where people stand.
- At 30 cm deep the rim took 21 % of the picture and the water 33 %. At 22 cm: 16 % and 38 %, the research note's frame.
- It looks 28 degrees up and 25 down. A floor grille nearer than 3 m is below the TV's bottom edge.
- A bird 1 m out is 35 cm long on the TV: the research note's sum, confirmed by the rays.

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
- **A wing bent in the shader, as the manta's.** Each bird, beyond the wire record (position, attitude, stroke phase and strength), needs 16 numbers, this tick and last:
  left and right wing separately (flap, sweep, twist, bend: 8); neck side, up-down and reach (3); body arch (1: the curl in the turn); feet pitch and spread (2); tail up-down and side (2).
  The two wings differ in every turn, and fold back in a glide, so one stroke phase cannot carry them.
- **Air.** One number a bird for how much air its coat holds (the silver back), in a spare byte. Bubbles and splashes as events in the water, not attached to the bird.
- **A band and a seed** for each bird (a coloured flipper band, markings that differ): fixed, two bytes.
- **Its own eye and scale** in the scene switch: life size, and the eye from the room.
- **The count of what each TV sees** (the big tank's tool, made common).
- **Light on the floor** from the reef's patterns, with shorter waves. Soft shadows of low birds on the floor.
- **The dome's bend** in Unreal is this view's own risk (research note, section 7). The rim and rock as a still layer are this view's own.

## The owner's choices, and which I took

| Choice | Took | The other, kept cheap |
|---|---|---|
| How round the dome is | The shallower one (0.66): looks 28 degrees up and 25 down; a bird 1 m out is 35 cm long | A full hemisphere, `--bulge 1.0` (measured with the 0.90 m ring): 44 degrees up and down, bird 33 cm. Flat glass, `--bulge 0`: bird 47 cm, but only 7 degrees up and down, so 40 to 49 % of the glass is plain far water and the near floor and surface are gone |
| How big the ring | 1.10 m, lowest part cut off: water 38 % of the picture, rock 46 % | The whole circle at 0.90 m, `--ring 0.9`: water 24 %, rock 58 %. Also 1.20 |
| The rim from where people stand, or from straight on | From where people stand: uneven, wide on the outer side | An even ring: `LEAN = 1` in the tool |
| Sun or cloud | Sun, as in the film: the moving net of light is what makes an empty window alive | Bright cloud, as in the owner's picture. Only the light changes |
| Evening | The pool's clock shifted, so its afternoon falls in the owner's evening | An honest, nearly empty night. One number in the scene's file |
| How many birds | 28, so that the windows are rarely empty | Fewer. One number |

## Next: Run 2

1. **The roughest model of the one thing that matters, in one file** (`aquarium/tools/penguins_bird.py`): a rigid spindle with two hinged flat blades and trailing feet,
   moved by buoyancy, drag and a push from each half stroke; bursts and coasts; floats up when it stops. Draw it grey through this tool's rays, 1 m out.
2. Lay nine of its moments beside the film's dive (0:43 to 0:45) and close pass (0:56 to 0:58). If the kind of motion is wrong, change the model, not its numbers.
3. Add what the film shows beside the beat: the glide with wings folded back, the curl turn, the hull at the surface with its double.
4. The scene's file of habits (the table above) and a count of what each TV sees for 28 birds, by stepping the world without drawing.
5. **A 20-second grey clip through both windows,** found in a long run by stepping, not arranged. Card 2.
6. By 11:00: tell the reef's lead the 16 numbers and the air byte, as a patch on the plug-in round.
7. Have the first Unreal test ready offline: the empty window with three rings and two domes. This tool's flags draw the grey versions now.
