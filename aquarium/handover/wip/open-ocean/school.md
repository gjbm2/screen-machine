# The school of the open ocean: stage note

Begun 24 Dec 2026, 11:07; put down 14:50. Works and is ready for a scene; card `<workspace>/review/open-ocean-1-school/` (20.8 s, seed 12, 88 s in, south, the room's eye). Interface: `aquarium/handover/platform/open-ocean-school.md`. Files: `service/world/open_ocean_school.py` (the school), `tools/open_ocean_sharks.py`
(the big tank's swimming bodies with urges for open water), `tools/open_ocean_film.py` (a plain film of both), `service/tests/test_open_ocean_school.py`.

## The film

**"Sardines reacting to tuna"**, Eric Polk, Monterey Bay Aquarium, 29 s, CC BY-SA 4.0: https://commons.wikimedia.org/wiki/File:Sardines_reacting_to_tuna_-_MBA.webm . A nearly still camera, real *Sardinops*, yellowfin tuna and
mahi-mahi among them. In `<workspace>/assets/open-ocean/film/`, with two sheets of twelve frames.

| Seconds | What |
|---|---|
| 11.5 to 17 | **A fold.** The school lies as a comma: a thick head, a stream trailing down and away from it. In 5 s the head swells to twice its width, the stream lets go, and the fish at the top all lie one way while those below still face us |
| 14.5 to 21 | **The light comes on.** The share of bright points in the picture goes from 2 to 14 in a thousand and back, twice, with no start: whole parts of the school turn their flanks to the lamp as they come round |
| 16 to 21 | **A hole.** Fish pass above and below a dark slit where a mahi-mahi went through; it is there for at least 4 s, closing slowly from one end |
| 19.6 to 21.5 | **A turn seen close.** On the left the fish lie like iron filings round a bend: each a few degrees on from the last, spacing twice what it is in the thick of it. Nobody is in step; nobody is far out of it |

I found no openly licensed film of a wild ball with sharks. What a wave does under attack is from the papers.

## From the papers

- PLoS ONE 2023 (PMC10361475), the shimmer: 15,000 agents, each that sees an informed neighbour copies it 0.084 s later. Reacting to the hunter alone makes no wave. Its wave 10 m/s; anchovy at sea 7.5 (Gerlotto 2006).
- Tunstrom 2013 (PMC3585391), 30 to 300 golden shiners: swarm, one-way and milling are three steady states of the same fish; a push from outside (an edge, a disturbance) moves the school from one to another. The more fish, the longer a mill lasts.

## The model, in short

One row a fish, single precision. Each tick (60 a second): everybody into the grid; a sixth of the school thinks; starts spread; everybody swims.

| A fish minds | How | From |
|---|---|---|
| its seven nearest within sight, less those behind its tail | lies as they lie (those ahead count more; **one that is turning away catches the eye**: up to four times), keeps its room (closer side by side than nose to tail), goes after those ahead that draw away, hurries or waits | topological neighbours, Ballerini 2008; speed by who is ahead, Katz 2011 |
| on which side the fish are, where they thin out | leans that way. In the thick of it this is nothing: the school has a skin and no middle | |
| a body | off its line and round to its tail, more if it comes at it; quicker; and it shies | Bartashevich 2024 |
| a neighbour's roll within 0.85 m | rolls too after 0.084 s, 0.93 as strong; then 3.2 s of rest. Each has its own threshold | Rosenthal 2015, PMC10361475 |
| depth and the stretch of sea it knows | beyond the edge it would rather turn back, each by its own measure | |
| its own will | wanders; and about 1.5 times a second somebody among the ten thousand takes a notion to go another way, and means it for a second or two. Most are ignored, some start a fold | |

**What keeps it here, and why it is no leash.** Fish round a house in the open sea stay by it (floating and standing things gather pelagic fish), so each knows a stretch of water 15 x 8 m wide and likes the top 5 m. Inside that nothing pulls. At its
edge nothing stops a fish: the wish to turn back grows with the distance, and it can be over-ruled by its neighbours or a shark. The school turns because its front rank turned. The stretch is about twice the school's length, which is why it is always coming round on itself.

## Rounds of looking (sheets and maps beside the film)

| Round | Worst difference | Changed |
|---|---|---|
| 1 | A swarm: neighbours 70 degrees apart, a round ball. Then, lined up more, thin confetti one could see through | how strongly it lies as its neighbours do: the change from swarm to school is between 1.0 and 1.6. Spacing |
| 2 | Coherent, dense, handsome in the window, but **one blob that goes to and fro** like a single animal | fish go after those ahead; a turning neighbour counts for more; notions; a weaker skin |
| 3 | The map from above showed bends at last; from the front a **slab**, cut flat above and below by the depth it liked | a soft liking for depth, each its own; notions to dive |
| 4 | Commas, necks, rings round a shark, streams that let go. Close up the fish stood as far apart sideways as lengthways | room longer than wide |
| 5 | Seen close, tails were rings. On the map **the school's sides were cut straight along the grid's axes**, 5 m long: the fish at the edge lean to where the count of fish rises, and that count was blurred with a square | tail a fork; the blur is now four narrow means, which is round (`_crowd`) |
| 6 | Beside the owner's picture the plain water was too dark, its surface a pale smear | the water builder's own water behind the fish and its light on them (`--water open-ocean`). Both eyes looked at |

Beside the owner's picture now: the same patches that light up and go dark together, the lobes, a hollow with a shark in it, the loose edge, the bright broken surface. Different: his mass is denser, a wall one cannot see through,
and fills more of the picture; ours at 10,000 lets the water through where it is thin, and after two sharks have gone through one side it is scattered for some seconds.

## Measured, 24 Dec, 13:47 to 13:56

10,000 fish. The machine was full and shared: **every time below compares things that took turns in one job, and is not a cost.**

| What the eye sees | Ours | Real |
|---|---|---|
| How fast a flash runs | 7.3, 7.7 and 8.0 m/s in three waves; 0.6 s, 350 to 1,600 fish, 4 m across. A weak start (below about 0.5) dies within a metre | 7.5 m/s |
| To the nearest neighbour | 1.0 length as the median with three sharks about | 1.2 at ease, 0.7 in fear |
| Lying as the neighbours lie (1 = the same) | 0.93 | never perfect |
| Order of the whole school, 5 / 50 / 95 % of the time | .23 / .63 / .87 | untidy from .65 up |
| Longest to shortest axis, same | 1.5 / 2.4 / 4.3 | no figure found |
| A shark's hole (at .95 m/s, straight through) | within 0.7 m of its way: empty for 3 s, from 1.8 s before its middle comes to 1.2 s after; as many fish as before 2.3 s after (at 1.2 m/s, 3.2 s) | no figure found |
| Touched by a shark's skin | none, in every run | |
| Does it settle into one thing? | No. Order and length are unlike themselves after 15 s (correlation .09 and .05). Milling 2 % of the time | |

**A longer run** (17 minutes, seed 21, 14:40; a whole hour has not been run): the three thirds are alike in kind and none like the last. Order .27 / .71 / .89, .26 / .67 / .87, .27 / .68 / .87; milling at most 1 % of the time;
longest to shortest axis 1.9, 2.1, 2.1 as medians; more than 500 fish in a flash 11 % of the time. Neither order nor length remembers itself after half a minute. Nobody touched. The farthest straggler 15 m out. It does not fall into one steady spin;
it almost never mills at all, which real schools do for minutes: that is a lack, not a virtue. South was without the school 12 to 23 % of the time, north 2 to 28 %, never both.

A small dither, from the tape of a busy second with sharks about: on one frame in ten a fish's turn changes sign by more than half a radian a second (about a degree of heading). Speeds and noses are clean: a fish goes along its nose to .97 at worst.

What the TVs see (five minutes, seed 12): from the room's eye each TV is without the school 13 to 15 % of the time, never both at once; a shark is in each about half the time. From the nearer eye (1.1 m, `open-water.md`) south 16 %, north 35 %.
The patience is the owner's own wish (big animals need not always be in view); a world that wants more of it in the north window moves `water`.

| Fish | One core, ms a step, median of two turns | One in a hundred |
|---|---|---|
| 3,000 | 1.8 | 5 to 13 |
| 5,000 | 2.2 to 2.5 | 5 to 15 |
| 10,000 | 5.0 to 5.1 | 13 to 16 |
| 20,000 | 11 to 12 | 21 to 32 |

- With three sharks 10,000 come to 6.0; about 1 ms is theirs (Python). Earlier the same day, with fewer jobs about, 10,000 took 3.8.
- **More threads bought nothing here**: 10,000 with 1, 2, 3 threads took 5.5, 6.1 to 8.0, 6.1 to 6.9 ms; 20,000 with three 11.5. The test ran in one builder's slot among full cores, so it says nothing about a quiet machine. The answer is the same for any number of threads.
- The rare long steps are most likely the machine's: with fewer jobs about, one in a hundred was 9 ms. Not proved.

**How many the processor can carry.** Read between the measured counts: 6,000 to 7,000 with sharks fit the 6 ms with room to spare; 10,000 is at the limit on a busy machine and probably well inside it on a quiet one (to be timed there: that is the one number the scene hangs on).
20,000 only with every second tick left out (30 steps a second, blended by the plug-in between), which has not been tried.

**Is the graphics card worth it?** Not for the first version. 10,000 is a school that fills a window, and neither the wire nor the drawing asks for more thinking on the card. It becomes worth it if the owner wants the wall of his picture, 30,000 to 100,000 fish. The code is ready for
it: one row a fish, nothing kept per object, all choices from a sorted copy. What would have to change: counting sort becomes a prefix sum on the card; `_spread` (a fish writes to its neighbours) becomes "each asks whether a neighbour started", with 0.084 s kept as a time stamp;
the blurred count a small 3D texture. The sharks need the fish's places back once in 0.2 s, 220 of them. A guess: a week, most of it in Unreal, not in the rules; and the renderer's own card is the one that would carry it.

## Not good, or not done

- **It does not mill.** A drum turning for a minute, as in Tunstrom's film, came up 1 to 2 % of the time.
- **10,000 is not the owner's wall.** The picture shows several times as many. More fish wait for a time measured on a quiet machine.
- Some fish within a scared patch lie across the others for a second or two; close to the glass that reads as untidy, not as frightened.
- The sharks go at one pace. None rushes, none takes a fish. The body is the blacktip's, stretched.
- The film's small waves on the surface are made to tremble by hand; its fish are flat dashes. The look is judged in Unreal, not here.
- No film of a wild ball with sharks under an open licence was found, so holes and waves were held against papers and an aquarium's film.
- A whole hour, a quiet machine's times, both windows side by side in one full film: not done.

## What `shoal_core.py` should take in

In order of worth. Nothing there has been touched.

1. **The grid's fallback is a trap.** When the boxes would be more than `BOXES` (60,000), `grid` lowers `dim` but `_box` goes on dividing by the old `cell`, so all beyond the smaller grid fall into its last box. One straggler far off, and part of the
   school looks at each other all against all. Make `cell` larger instead and hand it back. Here: 240,000 boxes over a fixed stretch of sea, the cell never smaller than what fits (`School.step`).
2. **A copy sorted box by box** (`_sort`'s `q`: place, nose, turning rate). The neighbour loop then reads memory in a row, not `p[order[k]]` all over it.
3. **Seven nearest, not everybody in range** (`_think`): kept sorted as they are found, and the search radius shrinks to the seventh. In a tight ball the reef's "all within 1.7 spacings" grows with the cube of the density; seven stays seven.
4. **A start tells its neighbours** (`_spread`), instead of every fish asking its neighbours each time it thinks. Costs nothing when nobody starts, and the 0.084 s holds to a tick instead of to a turn of thinking (0.1 s): the front's speed depends on that.
5. **Each fish its own random numbers** (`_rand`), so the same seed gives the same school however many threads share it. Then `nogil` and a cut of the list for each thread.
6. **`every`**: the reef's own rule (4, then 6 above 1,500 fish) is what is used here too, with the change at 4,000. More than 6 has not been tried.
7. The blurred count of fish (`_crowd`, every sixth tick) for a school without a guide. The reef's have a guide, and do not need it.
