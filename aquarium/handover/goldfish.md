# Goldfish tank (`goldfish`): what we are making

> **CORRECTED BY THE OWNER, 24 Dec, 09:25: the screen IS the front glass of the tank.** "We shouldn't show a PICTURE OF A TANK, the face of the screen should BE the front face of the tank." The front pane is the TV's whole picture, 1.65 x 0.93 m, edge to edge. No rim, hood, lamp in view, stand, shelf, room wall or drawn glass edge. **And it is seen by somebody standing in front of the screen, not from the room's centre (09:35):** `panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`, so both end walls show alike. The container shows from inside: both end walls, back corners, bed, the surface from below. Everything below about a tank smaller than the screen (1.56 x 0.72 m, its lamp, rim, waterline above the glass, shelf, lit wall, and the measured shares) is out of date: the next builder of this view rewrites it.

Run 1 of the aquarium day, 24 Dec 2026, 03:20 to 04:35. One builder, offline. Nothing here has moved yet and nothing has been in Unreal.
Pictures and films are in the workspace, not in git: `<workspace>/assets/goldfish/references/` and the owner's card `<workspace>/review/goldfish-1-film/`.

## The owner's brief, in their words

- The list (`docs/AQUARIUM_VIEWS.md`, section 1): "Fancy goldfish, gravel, a few plants, perhaps a sunken castle".
- Tanks (23 Dec): "Indoor tanks look like real tanks. You can see it is a container: walls and corners, the lamps, the water's surface, the edge of the glass.
  The TV should read as a window into a real space, not a screen."
- Screens (23 Dec): a tank per screen. "No two screens ever show the same layout"; two variations on one theme are fine.
- Every scene (23 Dec): "Animals are animals. ... we don't want to stage things. The point is to configure and parametise a system and have the interactions emerge."
- The first test (section 3): one ryukin browsing, turning and stopping, beside film of a real one. Start with short-tailed breeds.

## The one thing that matters

One short-tailed ryukin browsing gravel: it hangs nose-down over a patch, works its mouth, turns on the spot with a wobble, goes a little way and stops again.

## The film

**"ソイル水槽に金魚導入！ 〜１匹目はショートテール琉金〜"** (a short-tail ryukin goes into a new gravel tank), channel きんぎょのくぅ, 1080p, 7:37.
https://www.youtube.com/watch?v=9TdfY9ys5a0 . Fetched at 720p: `references/film/ryukin_on_gravel_9TdfY9ys5a0.mp4`.

The fish is in the tank only from 4:29. Before that a man sets the tank up. Use 4:48 to 6:18 (close) and 6:20 to 7:25 (the whole tank, fish small).

**The telling seconds**, laid out as twelve frames in `references/film_sheet.jpg`:

| Seconds | What happens |
|---|---|
| 5:01.5 to 5:02.3 | From tail-on it turns a quarter circle on the spot and tips nose-down |
| 5:02.3 to 5:12.9 | It browses one patch for ten seconds, side-on, almost without moving along |
| 5:13.0 to 5:14.6 | It lifts, turns away in half a second, and waddles off tail-on: about 1.5 body lengths in one second, then it slows |
| 5:45.7 to 5:51 | Facing the glass, low over the gravel, mouth opening and closing |

**Why this one.** Twenty-one films were found and sixteen looked at as frames. This is the only one found with one short-tailed ryukin, close, on gravel, in a bare-glass tank. It is a hand-held hobby film with captions, not a polished one.
**Second reference, for the whole tank:** Solid Gold Aquatics, "Relaxing Goldfish Tank | 10 Minutes of Goldfish", https://www.youtube.com/watch?v=7qRpcTUwYHM
(`references/film/whole_tank_7qRpcTUwYHM.mp4`). A bare-glass tank seen whole, plants, six fancy goldfish, fixed camera. Its fish are too small in frame to copy movement from.
**Also good:** "Dragon Ryukin Aquarium Tank" 4K 60 fps (youtube `e7iO3RlZMlc`): crisp ryukins and the waterline seen from below, but a bare floor. "Luca Foraging" (youtube `Fu8fAapH_4o`): a fantail pecking among pebbles, close.

## What I saw (from the frames, at 2 and at 10 a second, whole and in crops)

**What the TV is.** A glass tank smaller than the screen, at life size, on a shelf in a lit recess in the wall. Its far end, its waterline, its lamp and the wall behind it are in the picture.

**What must be seen in the first ten seconds.**
1. A fat red-and-white fish, as tall as it is long, hanging nose-down a centimetre or two above pale gravel, its shadow directly under it.
2. It stays on one patch for five to ten seconds, lips pushed out at the grains, side fins paddling.
3. It turns on the spot in under a second, the short double tail swinging round like a fan, and waddles a body length or two to the next patch.
4. Sooner or later a face at the glass: two eyes, a white chin, a mouth opening about twice a second.
5. That it is a tank: the far glass end, a bright waterline with a shivering mirror under it, the lamp, a strip of shelf.

**What moves, and how.**
- The body does not bend. From the side it keeps its egg shape through every frame. Only the tail stalk swings.
- The side (pectoral) fins never stop. Side-on, one shows as a pale paddle under the gill, in a different place in every frame at 10 a second. Face-on they stick out like oars and scull one after the other.
- The tail is a short double fan held high. It opens and shuts between frames while the fish holds still. In a turn it swings wide first and the body follows.
- The mouth leads the browsing. Side-on the lips push out as a short tube towards the grains. Face-on the mouth opens to a round O about every 0.4 s.
- The top fin stands like a sail the whole time. The paired belly fins splay under it like feet.
- Travelling, seen from behind, the body rocks from side to side with each tail flick.
- The shadow on the gravel sits right under the fish and shows how close to the floor it is.
- What does not move: the gravel (no grain was seen to shift at this size), the water (no current), the fish's place during a browse.
- The fish's mirror image appears in the tank's end glass when it is near it (5:16).

**Not seen.** A grain being spat out. Chewing with the body level after a peck. The film is too small for grains; look in the 720p frames around 5:02 to 5:12, or in "Luca Foraging". Until one is seen on film, do not animate spitting from the notes alone.

**What kind of thing the hero is.** A stiff, buoyant egg that is rowed and steered by its fins. It is closer to a little airship with oars and a fan than to a fish that swims by bending.
It moves in short pushes and long stops, it turns about its own middle, and it rocks because it is round and top-heavy with a hump.
The wrong model is the reef's: a body wave that glides. The reef's swimming (`animals.py`, `kicks.py`, `body.py`) will make a submarine of it.

## What each animal does all day

Numbers marked F are measured from this film; N are from `research_notes/Aquarium views/cichlid-goldfish-cylinder.md` part B (mostly marked there as guesses). No published time budget for fancy goldfish was found.
One caution on F: this is a new fish in an empty tank with a person at the glass.

**Ryukin, short tail (the hero).**
- Browses the gravel most of the time. F: about 36 of 55 seconds (65 %) nose-down at the gravel. N: 45 %.
- A browse lasts 5 to 11 s on one patch (F: 10.5, 6, 9 s), nose down 20 to 35 degrees, 1 to 3 cm above the grains, drifting less than a body length.
- Between patches it goes 1 to 3 body lengths at about 1.3 body lengths a second (F), then stops. N: cruising 3 to 6 cm/s when it is going somewhere.
- A quarter turn takes 0.5 to 0.9 s, on the spot (F, three turns).
- The mouth works about 2.5 times a second while it faces us (F).
- It keeps to the bottom third (F, the whole film).
- It comes to the front glass and faces out. F: three times in 50 s, with a person there. Give the kind a small pull towards its own front glass and let that be a number. It does not know about the TV or the room.
- It reacts to: food on the surface (N: twice a day everyone rushes up, then twenty minutes of searching), another fish on its patch (N: shoulders, one gives way), a person at the glass (F).
- From the notes, not seen: hanging still with small fin strokes (N 15 %), following another in a loose line (N 5 %), going through an arch (N: about twice an hour).

**Red-cap oranda (the right tank's first fish; no film read yet).** N: slow and stately, keeps to the middle. The same kind of body and the same habits, slower. Fins of medium length.

**Pearlscale (later; no film read yet).** N: a golf ball with a tail, wobbles more, tips nose-down, paddles hard to go nowhere. Short fins.

**Black moor, tosakin, veiltail.** Long trailing fins: only after a long fin has been proved on the jellies' sheets (`research_notes/Aquarium views/freshwater.md`, "Goldfish: can a trailing fin lag and drape?").

**The world, when it is written (not in this run).** One file of habits per kind: the urge to browse, to move on, to look out, to rest, to follow, each with its own clock and weight; who gives way. Four to six fish in each tank.
The arch, the pot and the meetings follow from where the fish wander. Count what each TV saw; if it is too quiet, change the numbers or add a fish.

## Photographs

All openly licensed, from Wikimedia Commons. `references/photos_hero.jpg`: a ryukin from the side (both ways), from behind, from behind and to the side, head-on, from above and below.
`references/photos_set.jpg`: gravel close up, a goldfish nose-down at gravel, an ornament in a tank, a bare-glass tank with its waterline, a home tank as a container, an air stone, ribbon grass, a broad-leaved plant.
Sources (title, author, licence, link): `references/SOURCES.md` and `sources.json`.

**Gaps.** No open photograph of a castle ornament was found (Commons' search was refusing requests; categories were used instead). No photograph straight from the front of a ryukin: use the film's frames at 5:48.
Photographs straight from behind are of a fantail, which has the same double tail.

## The layout, grey

`aquarium/tools/goldfish_sketch.py` draws both tanks as grey solids through both TVs and prints the shares. It takes the windows and the eye from `views.windows()` and the room's record at life size, as `bigtank_tank.py` `panes()` does.
Water is drawn by stretching each ray's depth by 1.36 inside the water (the same as squashing the water by 1/1.36 and leaving the eye alone). The layout's numbers are constants in that file for now.

**The tank (both screens the same shell):** 1.56 m wide, 0.72 m high, 0.55 m front to back, 12 mm glass, bare top, water 3.5 cm below the glass's top edge. Its front glass is in the TV's plane, centred, its foot 3 cm above the picture's lower edge.
A lamp bar hangs 10 cm over it. The recess's wall is 12 cm behind it. Each tank stands directly behind its own TV, so the two are about 4 m apart with the wall between them.

**The eye.** As recorded: 2.5 m back, 6.5 cm below the TVs' middle, and to the side of each TV's middle (0.90 m for the left TV, 1.08 m for the right, towards the room's middle). So each tank shows the inside of its far end and a sliver of the outside of its near end.
The eye is below the waterline: the surface is only ever seen from underneath, as a strip about 4 cm high.

**Left TV (`south-screen`): the castle tank.** Gravel 5 cm deep at the front, 19 cm at the back. The castle a third of the way along from the far end, turned a little towards the room, leaning 5 degrees, foot buried:
39 cm wide, 34 cm high, its arch 14 cm wide and 14 cm high (a ryukin is about 7 cm wide and 13 cm tall with its fins). Three clumps of ribbon grass behind it, up to 56 cm tall. Six smooth stones.
A broad-leaved plant on the largest stone. The air stone's column in the near back corner. Open gravel at the front and right for browsing.

**Right TV (`north-screen`): the stone tank.** Gravel 4.5 to 17 cm. No castle. A group of big smooth stones two thirds along (the largest 30 cm long) with two broad-leaved plants, a tall stand of ribbon grass at the far end (60 cm), a clay pot on its side, two low stones. No air stone.

**Measured shares of each picture** (the as-built rows at 1200 pixels across each window, the others at 480):

| | Gravel floor | Open water | Surface | Set | Walls or rim | of which: tank ends / glass edges and dry band / lamp / wall and shelf |
|---|---|---|---|---|---|---|
| Left TV, as built | 12.6 % | 29.7 % | 4.5 % | 12.2 % | 40.9 % | 8.3 / 6.9 / 5.2 / 20.6 |
| Right TV, as built | 10.9 % | 31.7 % | 4.5 % | 11.0 % | 42.0 % | 9.3 / 7.8 / 5.2 / 19.6 |
| Left, eye straight in front (`--eye centre`) | 12.7 | 29.7 | 4.8 | 12.5 | 40.3 | |
| Right, eye straight in front | 10.9 | 33.0 | 4.8 | 10.7 | 40.5 | |
| Left, tank 1.50 x 0.60 x 0.50 (`--tank`) | 12.0 | 20.4 | 2.8 | 12.0 | 52.9 | |
| Right, tank 1.50 x 0.60 x 0.50 | 10.2 | 22.6 | 2.8 | 10.7 | 53.7 | |

The tank's front is 73 % of the picture. A life-size ryukin (11.5 cm of body, 17 cm with its tail) is about a tenth of the picture's width: near 400 pixels on a 4K screen.
The first sketch had a flat bed (5 to 14 cm): gravel was 9 % and 8 % and read as a strip. Banking it gave an eighth of the picture.
Pictures: `references/layout_grey.jpg`, `layout_grey_central_eye.jpg`, `layout_grey_small_tank.jpg`. The warm shapes are stand-in fish and are not counted.

**What the grey sketch does not show.** Mirrors in the end glass and under the surface, the lamp's real falloff, shadows, pits in the gravel, anything curved or leaning in the grass. Its water haze is a sketch's.

## What this view needs from the shared work

**The tank shell** (`aquarium/handover/tank-shell.md`; it went with the same size and the same eye):
- Bare glass top, so the waterline and the glass edge show. The shell's note suggests a black frame for goldfish: see the choices below.
- The end glass as a mirror of the inside. The film shows the fish's reflection there.
- The underside of the surface as a shivering mirror, and a bright line where the water meets the front glass.
- A lamp that casts the fish's shadow straight down onto the gravel. The shadow is what says "a centimetre above the floor"; without it the browsing will not read.
- A painted mid blue-grey back, a lit wall behind, a strip of shelf.
- Two enclosures in one world, each behind its own TV, each seen through its own window. Scale 1.0, the eye as the room records it.
- Water depth squashed by 1/1.36 in one shared step, this frame and the last.
- An air stone's column of bubbles: one tank only.

**For each goldfish, beyond the record (position, attitude, stroke phase, strength): five numbers, no bones.**
1. Mouth: how far open (0 to 1). The head is about 80 pixels and the mouth is the joke.
2. and 3. Left and right side fin: where each is in its paddle. They scull separately and are plain face-on.
4. Tail fan: how far open.
5. Tail swing: how far the fan lags to one side of the body (it leads a turn and trails a push).
Roll and pitch are already in the attitude, so the wobble and the nose-down hold are free. The body needs no bending at all.
Long-tailed breeds later: simulated strips on the jellies' sheets (SHAPE), about eight strips of twelve points a fish.

**Other instances.** Spat grains, if a spit is ever seen on film: a "grain" kind of about twenty instances, record only. Ribbon grass and leaves: bent in the shader from two numbers a plant, as the planted tank's. Gravel: real grains in the front 25 cm, a texture behind.

**Not needed.** The reef's sea, sun, breeze, schools, ways through rock. The reef's swimming model is the wrong kind for this animal.

## The owner's open choices, and which I took

| Choice | Took | The other, kept cheap |
|---|---|---|
| The film to match | The short-tail ryukin on gravel | Solid Gold Aquatics' whole tank: kept as the second reference |
| Tank size | 1.56 x 0.72 x 0.55 m | 1.50 x 0.60 x 0.50: `--tank`, measured above, clearly worse |
| The eye | The room's, as recorded | Straight in front of each tank: `--eye centre`, measured above, little different |
| Top of the tank | Bare glass, waterline and lamp in view (as the film; the owner's rule names the surface and the glass's edge) | A black frame and hood, as the shell's note suggests for goldfish: a shell setting |
| Left tank's ornament | A sunken castle ("perhaps a sunken castle") | None, or a bridge: one entry in the layout |
| Right tank | Stones, plants, a clay pot on its side, no castle (the note: "two castles kill the joke") | Without the pot: one entry |
| Gravel | Pale buff, rounded, 3 to 5 mm, banked to the back | The film's brown soil granules: a material |
| First fish's colour | Red and white, as the film | Orange and white, as photograph 1: a skin |
| Looking out at the glass | A small pull towards the tank's own front glass, as a number of the kind | None |
| How many fish | One for the first test; four to six a tank later (the note) | |

## Next: Run 2

1. **The roughest ryukin, in one file** (`aquarium/tools/goldfish_rough.py`): a rigid egg with a hump, two side fins as paddles, a fan tail on a short stalk, a mouth.
   It is moved by pushes from those fins, not by a path: a nose-down hold with the side fins sculling, a turn on the spot led by the tail, a push of one to two body lengths, a stop with a rock that dies away.
   Habits with their own clocks choose what it does. Nothing is aimed at the viewer.
2. Draw it in grey in `goldfish_sketch.py`'s tanks, from the side and face-on, at the film's seconds. Lay twelve frames beside `film_sheet.jpg`. If it reads as a submarine or a toy, change the model, not its numbers.
3. Step the world without drawing to find twenty seconds that hold a browse, a turn, a push and a look out. Count what each TV sees over ten minutes.
4. **A 20-second grey clip through both windows** (card 2), the left TV's ryukin in the castle tank and one fish in the stone tank, with its shadow on the gravel.
5. Look in the 720p frames for a peck and a spit before animating either.
6. Tell the reef's lead the five numbers a fish (above) for the plug-in round, as a patch on top of the round's, not an edit.
7. Only after the clip has been liked: the mesh and skin from the photographs, the scene's file, the world module with its tests.
