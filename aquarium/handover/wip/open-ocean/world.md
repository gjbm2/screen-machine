# The open ocean as a scene's world: stage note

Begun 24 Dec 2026, 14:59, by the "world" builder of "Aquarium scenes grind planning". Brief: `keeper.md`. Before this: `school.md`, `draw.md`.
Files: `service/world/open_ocean.py`, `scene/open-ocean.json` (new); `service/world/open_ocean_school.py`, `tools/open_ocean_sharks.py`, `tools/open_ocean_film.py` (carried on).
Trials: `/tmp/claude-1000/s/881950641706/scratchpad/ocean-world/` (`trial.py`: mills, density and the time a step takes, a line a seed; `wall.py`: how much water shows through a picture's school).

## As it goes

- 15:03. The owner's picture by `wall.py` (water's colour fitted outside the school, a point inside is water if it is within twice the outside's own scatter): 6.6 % of the thick of it, and what it marks there is mostly flanks that happen to have the water's colour. So: nothing shows through.
- 15:04. New in the school: `turn_with` (it lies as its neighbours are about to lie, by the way each is turning), `skin` (all its seven on one side: it leans that way), and a calm fish with fish all round it looks for itself at every third turn only; between, it goes as the one before it goes. It keeps its own body and its own room, so it can neither touch nor slide.
- 15:04. Sharks: hunger that grows and is spent in a rush, in place of a clock for being keen.
- 15:30 to 15:45, 10,000 fish, no sharks, four minutes each, one seed. **The mill comes from room, not from a rule for it.** In a sea of 10 x 6 m it milled 7 % of the time; in 8 x 5.6 m 52 %, one drum lasting 130 s, order down to .07 and back to .85. The front meets the back of its own school, as Tunstrom saw in his tank.
  `turn_with` is not what does it: 0, .1, .16 s gave 52, 36, 48 %; .22 and more gave none or few; .4 and more (before a steady turn counted only up to .5 rad/s) every fish turned on its own spot for ever.
- 16:03, **round 1 of looking** (14,000, seed 2, `s1.jpg`; beside the owner's picture): the wall is there: solid, a clear edge, a notch in its top, a shark before it, patches of light along the top. Different: too far off (it fills half the picture's width, his nine tenths); the lower half dark all over, his lit in broad patches.
- 16:08. 14,000 with three sharks: 3 % of the sight lines through its thick meet no fish (10,000 at rest: 7 %; the old school, below). Two seeds: milling 42 and 1 %.
- A fish that looks for itself only at every third turn was held off by remembered fear, and with sharks about everybody remembers. Now by a body near enough to matter.
- 16:56, **round 2** (16,000, seed 1, second 130 on, `s2.jpg`): it fills the picture, a wall with light along its upper side, the bright surface over it. In the first frames a shark has been through: the fish stream apart and back together. Different: its lower third is under the picture's edge; so the liked depth went up and the water a little back.
- 17:05. **Times read on this machine lie.** Under full load a step is billed for the waits as well (jumps of 12 ms, in the simplest loop too). `_think` read 4 ms at 15:50 and 15 at 17:00, the same code. So from here: the lower fifth of the ticks beside the middle one.
- 18:40. 15,000 fish, a turn of thinking every 8 ticks, sorted into boxes on every second tick. **The parts of a tick, undisturbed** (the shortest of many tries, at 16,000; this chip was full all evening and adds 12 ms to a step at random): thinking 3.0, sorting .58, swimming 1.0, the count of the crowd .15, sharks .75, the record .6 and its message .8, shade .18.
- 18:55, **round 3** (15,000, seed 3, `s3.jpg`): the whole ball in the picture under the bright surface, two lobes, a fold down its top, two sharks beside it. The nearest yet to the owner's picture. 9 % of sight lines meet no fish here (the ball drawn out to 6.8 m after a shark), 4 % in seed 1. Different from his: some water still glimmers in the thin upper edge; ours is evenly peppered with light where his has one broad lit field.
- 18:55. From the room's eye as the other outdoor scenes have it (`strength` .5) each TV is without the school 42 to 53 % of the time, because the two windows look apart; at .2 9 to 16 %; at 0 never, but then both TVs show the same ball. `.2` taken.
- 19:16, **the scene as it stood** (15,000, sea 7.4 x 6 m, three sharks; `life.py`, one minute each of three seeds): no drum in any; polarised 39, 94, 49 %. One, one and two rushes. Sight lines that meet no fish 10, 3 and 17 % (the 17 just after a rush). Each TV without the school 0 to 12 % of the time.
- 19:20, **round 4** (the rushes of seeds 3 and 2, `rush_2afd228b_*.jpg`, beside the owner's picture, `r4.png`): a shark comes out of the depth of the ball, a round hole opens before it with every fish fanned away from it, a ring is left, and it closes from the sides within 3 to 4 s. The best thing in it. The wall: lit upper side, dark belly, a firm edge, a notch.
  Different from his: his fish lie along sweeping curves, ours nearly all one way; glints of water between ours in the belly; right after a rush the ball is thin for some seconds. So the drum is wanted for the look as well.

## Parked, 24 Dec, about 19:30 (the PC restarts). Where this stands

**No file is half edited.** `service/world/open_ocean.py`, `scene/open-ocean.json`, `service/world/open_ocean_school.py`, `tools/open_ocean_sharks.py`, `tools/open_ocean_film.py`, `tests/test_open_ocean_school.py`, one line in `tests/test_scenes.py` and `platform/open-ocean-school.md` hold together; none is committed.
The trial scripts are copied to `world-tools/` here (they name the old scratch folder in places: `run.sh`, `w8.sh`, `f.sh`; `trial.py` and `life.py` import each other, so put their folder on PYTHONPATH). The kept worlds, tapes and sheets in /tmp are gone with the restart; nothing depends on them.

**Next step, exactly:** the scan for the drum was stopped by the restart before a result was read. Run it again, in a builders' slot, as a background job (about 9 minutes):
`aquarium/tools/builder_cpu.sh env PYTHONPATH=.:aquarium/handover/wip/open-ocean/world-tools python aquarium/handover/wip/open-ocean/world-tools/scan.py aquarium/handover/wip/open-ocean/world-tools/g1.json 78 2`
(copy the tools to a scratch folder first: scan.py and life.py keep their worlds beside themselves.) It compares, at 30 ticks a second: the scene as it is; no sharks; `align` 1.0; `skin` .9 with `gather` .5; all three; a smaller sea; `turn_with` 0. Take what mills for one to two minutes at a time with sharks about, put it in the scene's `school`, then the shares over several seeds with `life.py SEEDS SECONDS_EACH`.

**Then:** (1) a fish that looks for itself at every third turn against all of them always (`WATCH` 1 and 3): spacing, order, by eye. (2) `test_open_ocean_school.py` and `test_scenes.py -k open-ocean`: neither has been run since the last changes (every 8 ticks, `_copy`, apart .92, the present sea); the first passed 9 of 9 before them. (3) The time of a tick at 15,000 by undisturbed parts: reckoned at 5.8 ms, NOT measured; fewer fish if it is over 6. (4) The cost paragraph of `platform/open-ocean-school.md` is the old one. (5) Read `platform/asks.md` again (read 19:22: nothing open for the ocean; the mesh is at its true size as the draw builder asks). (6) The final film (15 to 20 s, the scene's eye, `--scene own --water open-ocean`, under 30 MB), and the card `review/open-ocean-2-ball/` only if clearly better than the first.
**Not done:** the drum in the scene as it stands (0 % in three seeds of a minute); rushes may come too often (4 in about 5 minutes over three seeds); touches 82 fish-ticks once at an earlier setting, none in the last three; `exhibits/open-ocean.yaml` waits for a level (map, `aquarium.service.world.open_ocean:World|Cast|EVENTS`, scale 1.0, eye_back 1.1, eye_drop .30, eye_strength .2).

## Carried on, 24 Dec, 19:30

The owner at 17:43 on the first clip: "promising. ideally there would be more fish in the school" (`wip/answers/open-ocean.md`). The reef's lead: `test_its_cost` read 9.5 ms on a calmer PC. So: the drum, a cheaper step, then more fish, and a second fish for Unreal to draw beside each.
- 19:35, **why there was no drum: the sharks, and `turn_with`** (`scan.py`, seed 2, 2 to 6 minutes each). No sharks: a drum forms by itself within 40 s and lasts till the end (5 minutes, 85 %). Sharks as they were: 0 %, a rush a minute. `turn_with` 0, the same sharks: 66 %, drums of 46 and 70 s, broken by a rush and formed again.
  `align` 1.0: 4 %; `skin` .9 with `gather` .5: 0 %, but tighter (3 % see-through); a smaller sea: 8 %.
- 19:40. New: a fish that thinks looks for its seven afresh at every second look; between, it minds the same seven where they now are. And `place`: beside each fish a free place, kept off its neighbours and off the places beside those, slowly eased; it goes in the record's `k`.
- 19:58, **the drum is there, sharks and all** (`scan.py`, seed 2, four minutes, `turn_with` 0): sharks as they were, milling 55 % (drums of 95 and 42 s); sharks content 2 to 5.5 m off and hungry after 200 to 500 s: 60 %, one drum of 145 s, then loose, then to and fro; the same with a deeper, shallower-fronted sea: 73 %, drums of 163 and 50 s. The second is in the scene now.
  A drum forms in 20 to 40 s, a rush breaks it, and nothing in the code knows that there is such a thing.
- 19:58, **two fish for one**: sight lines that meet no fish .053 to .007 and .077 to .003. As plain spindles 5 to 9 % of the fish touch somebody when single, 22 to 26 % when doubled. To be looked at.
- 19:54, the parts of a tick (15,000, this evening's PC; shortest twentieth / quarter / middle, ms): thinking 3.0 / 3.9 / 4.5, swimming .8 / 1.2 / 1.5, sharks .7 / .9 / 1.1, sorting and copying .35 / .5 / .6, record .54 / .7 / .76, the message round it .65, light from above .19 a tick; together 7.7 / 10 / 11.6. Then made cheaper: an uneasy fish looks at two turns of three, one that is wary at each; boxes every 4 ticks.
- 20:18, the scene's own world (`life.py`, about 2 minutes each, `turn_with` 0, sharks as now): milling 11, 0 and 0 % (seeds 1 to 3), against 55 to 73 % in `scan.py` with the thinking of 19:40. Why: being looked into (since then uneasy fish look less often).
- 20:21, `test_scenes.py`: all pass but the cost: 7.3 ms at 15,000 (was 9.5). Since then: no power function, the crowd's slope from the same eight numbers, one random number for three, boxes no larger than they need be, places beside eased more slowly; thinking every 10 ticks, 14,000 fish.
- The free places were hardly better than chance (a step too long, and the blind water behind the fish): mended. On a school held still 21 % of second fish touch somebody at random places, 8.5 % at these.
- 20:24, **round 5** (`drum_acd5ca74_1.jpg`, `rush_acd5ca74_3_135.jpg`; two fish drawn for one, 30,000 in all): a solid ball with a hard edge, bright crown, dark belly, nothing seen through it; as it turns the light runs over it in bands; a shark crosses before it. Nearest yet to the owner's picture. Different: half the picture's width, his nine tenths;
  where a rush has passed, the outer fish hang in a loose fringe for two or three seconds.
- 20:33, `scan.py`, two seeds, 4 to 5 minutes each, the cheaper thinking: milling 43 and 45 %, drums 69, 65, 41, 109 s. Roomier (`apart` 1.02, `near` .72): 63 and 0 %.
- 20:50, asked by the coordinator: get to a version that can go live and freeze it. `test_open_ocean_school.py` 10 of 10. `test_scenes.py -k open-ocean`: 7 of 8, the cost 6.47 ms at 14,000. So 12,000 fish with a little more room each (`apart` .98, `near` .68).
- 20:56, **the scene's own world mills too** (14,000, 1.7 minutes each of seeds 1 to 3): 42, 0, 27 %; the drums begin after about a minute and were still turning at the end. The runs before had been too short or unlucky; the tick's length is not it.
  A TV without the school (under a tenth of its fish in its picture): strength .2: S 0, 3, 7 %, N 0; at .12 never. `.15` taken: each TV still looks at the ball from its own side.
- The parts of a tick at 14,000 now (shortest twentieth / quarter / middle): thinking 1.6 / 2.1 / 2.6, swimming .7 / 1.05 / 1.4, sharks .65 / .9 / 1.1, sorting and copying .2 / .3 / .4, record .44 / .56 / .66; together with the message 4.8 / 6.8 / 8.0 (11.6 this afternoon's code, same evening).

## FROZEN FOR A FIRST PUBLISH, 24 Dec, 21:03

On the real files: `test_open_ocean_school.py` 10 of 10 (20:52); `test_scenes.py -k open-ocean` 8 of 8 (21:03), `test_its_cost` **5.62 ms** the middle one, 95 in 100 under 8.2 (12,000 sardines, 3 sharks, a step with its message, one core of a shared machine).
The files, by the first eight of their sha1 (none is changed from here on until the coordinator says it is published; trials go on in copies):
49069f7b aquarium/service/world/open_ocean.py
5b1c635e aquarium/service/world/open_ocean_school.py
e77a1c01 aquarium/tools/open_ocean_sharks.py
6f63980e aquarium/scene/open-ocean.json
For `exhibits/open-ocean.yaml` (not made here: it needs the level's map): `aquarium.service.world.open_ocean:World`, `:Cast`, `:EVENTS`, scale 1.0, eye_back 1.1, eye_drop .30, eye_strength .15.
- 21:07, **the cost is not safe yet:** `test_its_cost` on the same frozen files read 6.29 ms five minutes after 5.62. The coordinator knows. Counts of 12,000, 11,000 and 10,000 are being timed turn about (`world-tools/ab.py`).
- 21:08, two and a half minutes each of the frozen scene (12,000): milling 0, 0, 20 %; one or two rushes each. A TV without the school at `strength` .2: S 12, 2, 5 %, N 9, 0, 0 %; at .12: S 5, 0, 0 %, N 4, 0, 0 %; never both.
- 21:09, **round 6** (`rush_69d0699d_3_143.jpg`, two drawn for one): solid; a shark comes out through it, a ring stands open and closes. Close to, the front fish lie a little bristly, more than his.

## FROZEN FOR A FIRST PUBLISH, second time, 24 Dec, 21:43 (this replaces 21:03: only the scene file differs)

The coordinator read 6.95 ms at 12,000 (21:06 to 21:11) and asked for fewer fish. Turn about in one job (`ab.py`, 12 rounds; the middle one, the most, rounds over 6 ms): 12,000: 5.66, 8.5, 4 of 12; 10,000: 4.92, 9.1, 3; **9,000: 4.55, 6.8, 1**; 8,000: 4.46, 7.5, 1; 7,000: 4.27, 5.0, 0. A thousand fish are only some .3 ms: what is left is the sharks, the message and the machine.
So **9,000**, and a tenth more room for each (`apart` 1.08, `near` .75), which keeps the ball as large as 12,000 made it.
On the real files: `test_open_ocean_school.py` 10 of 10, `test_scenes.py -k open-ocean` 8 of 8, `test_its_cost` **4.40 ms** (95 in 100 under 6.6) at 21:42 and **5.86 ms** (95 in 100 under 16.7) at 21:43 in a burst of load. Both pass; the second only just.
Its behaviour at 9,000 (`scan.py`, 60 ticks a second, five seeds, 26 minutes in all): milling 47, 7, 61, 1, 41 %, by minutes **30 % milling, 10 % polarised, 20 % loose, 40 % between**; drums of a minute and more: 98, 59, 132, 94 s; three rushes in each five minutes; 65 touches (fish times ticks) in all.
Of the straight sight lines through its thick 12 to 15 % meet no fish with one fish for each: it needs its followers to be a wall.
Sha1: open_ocean.py 49069f7b, open_ocean_school.py 5b1c635e, open_ocean_sharks.py e77a1c01, scene/open-ocean.json 5a5d92c0.
- 21:49, **round 7** (the frozen scene, three drawn for one, both windows; seed 1, seconds 118 to 136: a drum met by a rush), beside the first clip, the owner's picture and four frames of the Monterey film. The first was a net with holes; this is a turning ball with a lit crown and a dark belly. The south TV keeps a third of it all the time.
  Not good: **strays at the edge show in twos and threes**, parallel, a hand apart: the followers give themselves away where a fish is alone (for the engine: let the followers of a fish with few about it shrink to nothing, or spread them there); near neighbours cross more than in the real film, where they lie almost alike;
  the ball fills half to two thirds of one window, his nine tenths.
- 22:07. The film: `review/open-ocean-2-ball/the-bait-ball.mp4`, 16.5 s, 1280 x 720, 30 a second, 27 MB, north TV, the scene's own eye, drawn on the processor; card written.
- `open_ocean_film.py --times 3` draws the followers by the engine's rule. The tape of a rush upon a drum: `world-tools/hunt.py`.

**Next, after the publish (in copies until then):** neighbours that lie more alike at the near side (`align`, or less room between wishes); a drum in every seed (two of five hardly milled); the sharks' .65 ms; how `asks.md` stands for the ocean: nothing open at 22:07.
- 22:10. Of straight sight lines through the thick of the filmed ball, those that meet no fish (six moments, both windows): one fish for each 8 to 13 %, two .3 to 2.4 %, **three .1 to .7 %**. (By the picture's colours the owner's own reads 6.6 or 12.7 % by the two versions of the rule, all of it flanks of the water's colour; ours by colours was last read at round 3, 24 to 30 %, and not again.)
