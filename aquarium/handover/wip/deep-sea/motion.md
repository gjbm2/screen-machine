# Deep sea, Run 2, stage "motion": the anglerfish moving, grey, through both TVs

24 Dec 2026, from 05:20. One builder, offline: no Unreal, no GPU. Nothing is committed.

## What exists

| | |
|---|---|
| `aquarium/tools/deep_sea_motion.py` | the fish as pieces on `aquarium/service/world/swim.py` (imported), its reflexes and urges, the water, the grey drawing, the scout, the film and the judging sheets |
| `aquarium/tools/deep_sea_sketch.py` | two small additions: `dress(r, k)` (the rim's painting, as a function; `main` calls it) and `window()` also returns `z_set` (how far out the gear is at each pixel). Its picture is unchanged |
| `<workspace>/assets/deep-sea/motion/` | every clip, its record (`NAME.npz`: where each fish was and what its fins were doing at every picture) and its sheets. Not in the repo |
| `<workspace>/review/deep-sea-2-clip/` | card 2: the clip, the comparison, `card.json` |

## The model

**What kind of thing it is.** A dark, nearly weightless bag that hangs head down and is turned and nudged by small fans. It does not swim by
bending its body. Both MBARI films show it: the seadevil (`VqPMP9X-89o`) faces the camera with its mouth lowest and its tail fan uppermost; the
dreamer (`hGOJZsiEAC4`, 0:12 to 0:21) hangs tail up and turns about its own length, a quarter turn in about 7 s, with its side fins held out
like hands.

**A correction to the view's note:** the film's "arrival" between 0:11 and 0:17 is the edit, not the fish. A strip at one frame a second shows
a ghost of the next framing at 0:12 and at 0:15: two dissolves between closer shots. The fish itself only hangs, slides and turns. Nothing in
either film swims in. So in our water an arrival takes minutes (the current is about 1 cm/s and the fish's own sculling 1 to 3 cm/s), and a
20-second clip cannot hold one.

**The body, in pieces on swim.py** (13 pieces a fish; `Angler`): seven stations of a stout bag 36 cm long, 29 cm deep and 23 cm wide (12.3 kg;
the rear third bends with the tail); the tail fan; the back fan and the belly fan; the two side fins; the rod. Every fan's area, the water it
carries and its trailing edge change as its rays open and close. The same sums place the pieces and the grey fish that is drawn.

**What moves it** (nothing sets a position or a speed):
- the tail fan sweeps quickly one way with its rays open and comes back slowly with them closed: that turns a level fish. Swept evenly, with
  its soft rays trailing the stalk, its trailing edge pulls the fish forward;
- the side fins row: broadside and open on the stroke, feathered and closed on the return, in whichever plane the push is wanted. Rowed
  against each other up and down they turn a head-down fish about its own length; rowed down together they hold it against sinking;
- its weight (5.5 mN in water: it sinks about half a centimetre a second if it does nothing) and a trim: its weight acts 0.07 mm toward the snout
  and belly from its lift, so it hangs about 63 degrees head down and does not right itself;
- one slow current (1.1 cm/s, with wide eddies of 0.5 cm/s) carries the fish and the specks alike.

**Reflexes** (`Reflex`): turn about the vertical, by whichever fins can do it as it now hangs; scull on; keep from sinking (but not against its
own dive); keep its back from rolling under. It does not hold its pitch. **Urges** (`Habits`, each with its own clock): turn (every 16 s or
so, 7 to 15 degrees a second for 3 to 8 s), scull off (every 45 s, 2 to 5 cm/s wanted for 8 to 22 s), flick the lure (every 8 s, 0.23 to 0.56 s),
open or close each fan (every 5 s). One reaction: glass close ahead of its snout: stop sculling, back with the side fins, turn away.
No urge knows a TV or a viewer. The urges come more often than in nature; their sizes are the film's and the research note's.

**What the body does when asked** (`check`; still water, no urges):

| Asked | Result |
|---|---|
| Left alone, hanging head down | stays within 5 degrees of its hang, sinks 0.2 to 0.5 cm/s, drifts round at about 1 degree a second |
| Left alone from level | tips head down in 10 s and nods about its hang by 20 degrees or so, once in 22 s, dying away slowly |
| Level, turn at 12 degrees a second (the tail) | about 4 degrees a second: 90 degrees in 24 s (first gains) |
| Head down, turn at 12 degrees a second (the side fins) | 6 to 7 degrees a second after 12 s: 150 degrees in 24 s (first gains) |
| Head down, 4 cm/s | 1 cm/s (the sink reflex was fighting its own dive: changed since) |
| Cost | 4 to 12 ms a step for one fish on today's machine (load 13 to 16); most of it swim.py's solve |

## How to run it

```
aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion check                     # the table above
aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion scout 1,2,3,4,5 60          # which 20 s to film, from worlds stepped without drawing
aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion first 1,2,3,4,5 60          # the same, then three small stills of the best
aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion clip SEED START NAME        # the 20 s clip (both TVs, 1920x540, 30 a second) and its sheets
aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_motion sheets NAME                 # the sheets again, from the clip's record
```
Start jobs in the background (`run_in_background`), not in the foreground: twice a foreground job of mine was stopped by a signal from outside
a few seconds in, the shell call returned, and the stopped job was left behind for good (see tool faults).

## The rounds of looking

Each round: the film's twelve frames above ours at the same spacing in time (ours framed as the film is, a part of the window round the near
fish, and then both TVs whole); the film's turn at five frames a second (0:22 to 0:26.8) beside the 5 s in which our near fish turns most; and
the far fish closer. The sheets are kept in `<workspace>/assets/deep-sea/motion/`: `rN_twelve.jpg`, `rN_turn.jpg`, `rN_far.jpg`.

**Before any picture** (the numbers of `check`). Asked to turn at 12 degrees a second a level fish made 4 and rolled over steadily; a fish
left alone tipped head down. Both films' fish hang head down, where a turn about the vertical is a roll about the fish's own length, which the
first reflex could not drive at all. Changed the model, not the gains: the turn is wanted about the world's vertical and shared between the
tail and the side fins by how the fish hangs; the side fins keep its back up; the sink reflex no longer fights the fish's own dive.

**Round 1** (`r1`, world 5 from 35 s; near fish 1.1 m, far 2.7 m). The three worst differences:
1. The fins were the wrong kind of shape: short stiff combs and a closed stub of a tail. The film's are long soft sails whose rays trail.
2. The side fins beat about once a second and flipped between broad and edge-on: a rhythm. The film has no beat.
3. The lure sat on a long straight stick ahead of the snout and the mouth did not read. In the film the dot rides just above the brow of a
   big gape. (And the near fish of that stretch hung in front of the float and turned only 17 degrees in 5 s; the far one turned well.)

Changed: fans half as long again with soft rays in two parts, whose outer part trails the fan's own motion; side fins at a quarter to half a
beat a second, half feathered, less restless; a turn is left to coast (it brakes only above 7 degrees a second); a short upright rod; the
skin drawn in along the mouth; the scout marks down a near fish low in the window, in front of the gear.

**Round 2** (`r2`, world 11 from 28 s; near fish 0.9 m, others at 1.7 and 4.3 m). The three worst differences:
1. Tone: ours was a pale plaster fish, brighter than the water wherever the key lamp reached. The film's body is dark, a little brighter
   than the water; the dreamer's is darker than it.
2. Fins: flat paper fans with deep zigzag edges, and the side fin still flipped to a thin line every 2 s.
3. The stretch: the near fish hung in the top corner of the left TV, half behind the rim, its lure hidden for 3 s.

Right by then: the whole body turns smoothly, 32 degrees in 5 s (the film: about 40); the back fan opens over a few seconds and stays, as the
film's does; the fish at 4.3 m is a pale smudge with one white dot, and it sculls off and shrinks.

Changed: a dark skin (a twentieth of the light back, fans a little more); finer rays and shallow scallops; the side fins feather 42 degrees,
not 62; a lure of 2.2 cm; the scout wants its near fish's middle within the inner 70% of the window.

**Round 3** (`r3`, world 8 from 15 s; near fish 0.9 m in the right TV; this one was also filmed whole: `r3.mp4`). The three worst differences:
1. Where it hung: against the mast's cable, which crossed its body as a dark bar for all 20 s, and the far fish (3.9 m) was straight behind
   it and never seen. Nothing in the model knew the gear was there: a fish could hang in a cable, or pass through it.
2. The fins were opaque card paddles. The film's are skins between rays: the water shows through them and they have no hard outline.
3. It showed its back: the lure went out of sight at 4 s and did not come back, and the mouth never showed. (The film's camera keeps the
   face; ours cannot, but the stretch can be one where a face is toward the room.)

Right by then: tone (a dark body, a little brighter than the water where the key reaches, the lure the brightest thing in the picture); the
turn (29 degrees in its fastest 5 s, the whole body round its own hang, no beat to be seen); the side fins no longer flip.

Changed (the model, not its numbers): the sphere's gear is solid and felt. Every piece that reaches a tube, the float or the tray is pushed
straight out of it by the same springy wall as the glass; and the fish feels a solid thing within 30 cm of its skin (`berth`), swings its
snout away from it and sculls off, and does not scull toward it. The fans are drawn as skins: 62% their own, the rest whatever is behind
them. The scout wants a far fish that is not behind the near one, marks up a face toward the room and marks down gear crossing the near fish.

Seen in `r3.mp4` itself, after the sheets: two fish in the left TV hung in one place, one through the other. Added before round 4: a fish
feels another fish as it feels the gear (same `berth`), and two that touch press each other apart.

**Round 4** (`r4`, world 22 from 38 s; near fish 1.35 m in the left TV, another at 1.7 m, a far one at 4.2 m; the right TV holds only water
and gear for these 20 s). The three worst differences:
1. The lure hung in open water, 5 cm off the brow: the rod was as dark as the skin and too thin to see from most sides. In the film the
   pale stalk shows and the dot sits on it.
2. The near fish turned slowly in this stretch: 17 degrees in its fastest 5 s, about 70 in the 20 s (the film: about 40 in 5 s). The fish at
   1.7 m turned faster. The kind is right (the whole bag comes round its own hang); the rate is at the low end of the urge.
3. The fans are a small stiff crest at the top of the bag, and the body is a smooth egg with a cleft: no jaw line, no teeth. The film's
   fans are longer with fine rays; its jaw and teeth are most of what the eye goes to.

Right by then, and for the first time like the film at a glance: a dark bag hanging head down with the lure the brightest thing in the
picture; its face toward the room for the whole clip, coming round from side-on to face-on; fans the water shows through; and the far fish
(4.2 m) a smudge barely darker than the water, whose lure comes into sight as a white dot at 8 s as it turns: the film's "the lure shows
first".

Changed: the rod is drawn pale (as the film's stalk is), nothing else. The same 20 s were filmed again as `r5`.


## Picked up at 09:17 (the run before was cut off at 07:44, in the middle of round 5)

What was found: the model, the tool and four rounds' sheets, all as written above; `r5` had never been filmed; there was no card. The second
builder looked at round 4's three sheets and at frames of `r3.mp4`, and at both films again (a strip of each), and carried on from round 4's list.

**Changed before round 5** (the model and the shape; no gain was tuned):
- **The eye is written once**, at the top of `deep_sea_sketch.py` (`EYE_BACK = 2.50`, `EYE_DROP = 0.065`), and the sketch's `panes()` now calls
  `aquarium/service/panes.py` with them. Before, it read the room's record and called `views.windows` itself. The windows are the same to four
  decimals (checked: left TV glass x -2.815 to -1.165, eye x -1.085; right TV glass x 1.165 to 2.815, eye x 0.905).
- **Chatter** (the plan, "A reflex must not chatter"): the tool has the measure now (`chatter`, also at the end of `check`). Read before it
  was run: each side fin's restlessness was fresh noise added every step, which a fin cannot follow and which reverses on half of all steps.
  It is now noise evened out twice (0.45 s each) before a fin follows it. The two hard edges in the reflexes (the slow turn it leaves alone,
  the sinking it leaves alone) are soft bands now: nothing switches on at full strength.
- **The mouth and teeth.** A wider gape, drawn further in, and twenty thin pale teeth standing on both lips, the middle ones longest (2.9
  and 3.5 cm). In both films the jaw is what the eye goes to and what says which way the fish faces.
- **Fans whose rays trail the water.** Each fan's soft rays lean over with the water that passes them (9 radians for each m/s across the
  fan, evened out over 0.6 s): in a turn the back and belly fans trail, in a slide the tail does. Drawn only; the plates' push is unchanged.
- **A steeper hang:** the weight sits a little further toward the snout, so it hangs about 70 degrees head down (it was 63; the film's fish
  hangs steeper still while it faces the camera).
- **Specks that show:** 3,600 fine grains and 36 flakes a window (1,500 and 16), the fine ones brighter. In `r3.mp4` they could hardly be seen;
  in both films they are the brightest things after the lure, and they are what shows the current.
- **The scout** also marks up a stretch in which the near fish comes round in some 5 s as the film's does.
