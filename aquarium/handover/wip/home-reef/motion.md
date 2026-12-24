# home-reef, Run 2, stage "motion": two clownfish in their anemone, in grey

24 Dec. One builder, alone. Not committed (the lead commits).

## What exists

- **`aquarium/tools/home_reef_motion.py`** (new, about 1,000 lines, the only repo file of this stage besides this note). Nothing else in the repo was touched.
- **The card** for the owner: `<workspace>/review/home-reef-2-clip/` (`clip.mp4`, `close.mp4`, `compare.jpg`, `card.json`; stage "clip", "Does it move right?").
- **Pictures of every round**: `<workspace>/assets/home-reef/motion/` (not in the repo).

`<workspace>` is `aquarium.tools.common.workspace()`, here `/mnt/c/Users/Greg/sm-aquarium`.

## The model, in short

Nothing sets where an animal is or how fast it goes.

- **The clownfish** (8 cm and 6 cm, 8.0 g and about 3.4 g) are bodies of `aquarium/service/world/swim.py`, imported: one `Pieces` and one `Swim` for both. Each is a `Spine` (17 stations; outline, depth and width from the photographs) plus two pieces of its own after the spine's slice: the side fins, which **row** (broadside on the back sweep, feathered coming forward), can be held out as a **brake**, and can tilt their stroke up or down to lift or sink the fish.
- **Reflexes** (`Clown.steer`) turn "I want to be there" into a shape: swim at it with a C bend when it is ahead or far; turn on the spot with one fin rowing and one backing when it is close but beside; back up when it is just behind; hold, waddling, when there; height on the fins; brake when too fast; beat harder when held back by the fingers. The nose follows the slope to the place by the tail fin's lean (capped).
- **Urges** (`Mind`), each on its own clock: a place on a real finger's outer half, re-picked every 0.4 to 2 s; a speck 9 to 26 cm outside; the bigger fish lunges at the smaller when it is too near, the smaller gives way; back in when the water gusts. No turns, no schedule, nothing about the viewer.
- **The anemone** (`Anemone`, my own physics, not a swimming body): 170 fingers of 9 points, root fixed on a disc. Each joint has a weak spring that turns everything beyond it against that part's drag, so a long finger stands up slowly and a tip quickly. The water carries every point. A fish's body (flat ellipsoids per station) pushes fingers sideways out of itself, never along themselves; what that costs in drag is pushed back on the fish through `Swim.step(push=...)`, so it is slowed inside without anything saying so. Lengths are kept exact after contact.
- **The water** (`Flow`): a slow drift, five slow eddies, and the pump's gusts (0.6 s on, 1.4 s held, 0.8 s off, every 20 to 40 s, 0.30 m/s, the film's timing). Slower near rock and disc. The same water carries the fingers and the fish.

## How to run it

From the repo root, `PYTHONPATH=.`, python `~/.venvs/sm-aquarium/bin/python`, always through `aquarium/tools/builder_cpu.sh`. Start jobs detached (`setsid nohup ... &`, write a done-marker, poll): a job in the tool's own shell is lost when the keeper pauses it (see "Faults").

```
aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion check                 # the numbers below
aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion scout 70              # 70 s of the world, no drawing; saves the log
aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion auto 70 OUT.jpg <workspace>/assets/home-reef/references/film-sheet.jpg
                                                                                               # scout, find the film's four moments in ours, film's sheet above ours
aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion sheet OUT.jpg 8.45 38.63 22.83 46.03 <film-sheet.jpg>
aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion still OUT.png 12.0 close      # or tv
aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion film  OUT.mp4 8.5 20   # both TVs, 960 x 540 each: the card's clip
aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_motion close OUT.mp4 8.5 20   # the film's framing, 34 cm across: the card's second clip
```

The world is seed 1. It is kept every 5 s of its time in `~/.cache/sm-aquarium-film/home_reef_motion/`, keyed by the file's time stamp: any edit of the file throws the cache away (70 s of world then costs about 70 s of processor). A 20 s clip takes about 4 minutes on a free slot.

## What the checks measured (final model)

- A fish alone swims 1.4 to 3.3 lengths a second by its body wave. Its tightest swimming turn is 0.64 lengths, so near places are reached by turning on the spot with the fins.
- Told to hold a place 6 cm ahead, right, behind, above, below, up and right: all six held 1.7 to 3.4 cm off at 0.011 to 0.027 m/s, nose within 9 degrees, rolled at most 3.
- The anemone: leans 28 degrees in still water (its set), 43 at 0.03 m/s, 56 at 0.06, 76 at 0.3; back within 8 degrees of its set 0.95 s after a gust (the film: about 0.8 s).
- 70 s of the world (seed 1): gusts at 22.5 and 58.6 s; touching the anemone 71 % of the time (the film: about 9 s in 10); mean speeds 0.09 and 0.10 m/s; farthest from the anemone 0.49 and 0.67 m (both after a gust); nearest the front glass 2 cm; nose typically 12 to 14 degrees off level, at most 80; rolled typically 11 to 14, at most 82 (both in gusts and scuffles).
- Cost: about 1 s of processor for 1 s of world at 120 steps a second, one thread, a busy machine.
- The card's 20 seconds (world seconds 8.5 to 28.5): a fish touching the anemone 72 % of the time; the bigger fish within 10 cm of the crown's middle 61 % of the time, the smaller 33 %; the gust from clip second 14.1 to 16.8, the crown over to 63 degrees; both fish away from the crown (more than 13 cm) for 5.1 s in all, nearly all of it after the gust; nearest the front glass 2 cm at clip second 17.1 (blown there), otherwise 24 to 30 cm behind it; fastest 0.38 m/s (carried by the gust).

## The rounds of looking

Each sheet has the film's twelve frames (four moments, three frames each) above ours laid out the same. All in `<workspace>/assets/home-reef/motion/`.

1. `round1-sheet.jpg`, `round1-tv.png`. Worst: (1) the fish never get in, they perch on top of the crown; (2) the anemone is a flat daisy of straight stiff spikes on a stalk; (3) the fish cannot stay anywhere, they orbit. The gust was already the right kind. Changed the model: fingers give way sideways only; longer, kinked fingers; the disc sunk; a hold reflex; harder work when held back.
2. `round2-sheet.jpg`. Worst: (1) still no fish in the crown; (2) a starburst of straight pointed blades; (3) no holding, and one finger stretched into a streamer. Changed: the fish's place is a point on a real finger; three ways of getting there (dart, turn on the spot, back up); each finger has its own lasting curve, a mound with a drooping rim; exact lengths after contact.
3. `round3-sheet.jpg`. The anemone now reads as one (a mound of curved, bulb-tipped fingers). Worst: (1) a buried fish cannot be seen (280 fingers), and it dives in at a wild angle; (2) no holding, touching 50 to 67 %; (3) the pedestal shows, fingers all alike. Changed: height by the fins, the brake, level steering, 170 fingers.
4. `round4-sheet.jpg`. The fish ploughs in level and is covered within a second; in the gust both hold at the crown, heads into the current. Worst: (1) once in, the fish vanishes; (2) it is always level; (3) fingers alike, pedestal. Changed: the place is near the finger tips; the brake only when really going forward; a sticky hold.
5. `round5-sheet.jpg`. A fish half hidden among the tips; holding works. Worst: (1) after the gust the bigger fish sank to the sand and roamed there 16 s; (2) the gust blows both fish out; (3) no nose-up turn in its own length. Changed: the nose follows the slope to its place; the aim keeps off rock. (1) is gone: below the disc 0 to 1 % of the time.
6. `round6-sheet.jpg` (the card's `compare.jpg`), then the clips as strips: `final-close-strip-2fps.jpg`, `final-close-gust-5fps.jpg`, `final-tv-crop-1fps.jpg`, `final-tv-frame.jpg`. Row 1 (ploughing in) is the best match: the fish comes in at the top, lies across with fingers round it, is half buried a second later. Row 2: the small fish goes in and the fingers close. Row 3: the crown combs flat and stands up as the film's does, but our fish is carried away where the film's drives in. Row 4 is weak: a small fish nosing under the rim, not a fish lying in the hollow. No model change after this round (six rounds used); only the drawing (shapes cut off at the tank's front glass) and the choice of the clip's 20 seconds (from 8.5 s, where the fish are in frame most).

Film strips cut for the rounds: `film-strip-plough-10fps.jpg`, `film-strip-gust-5fps.jpg`, `film-strip-lie-5fps.jpg`.

## Still wrong, plainly

1. **The gust carries both fish out** of the anemone and they are gone from the close framing for about five seconds. The film's fish drive deeper in and stay. This is the biggest difference.
2. **No fish lies in the hollow** with fingers across its back for seconds. Ours is at the tips or the rim, or buried and unseen.
3. **No turn in its own length, nose up or on its side**, inside the crown. Pitch is only the capped lean of the tail fin; turning on the spot is level.
4. Touching the anemone 71 % of the time; the film about 90 %.
4a. **The fish reads too small and too hidden against the crown.** In the film's frames the fish is bold, about a third of the frame wide, lying on or in the outer fingers in plain sight; in ours it is a sixth to a quarter and mostly covered. Part is our close framing (34 cm across; going by an 8 cm fish the film's is nearer 25 cm), part is that our fingers are thicker and fewer than the film's thin, long, tangled ones, so they hide rather than veil. Check the anemone's size against the fish before the next round.
5. The fingers pass through each other, are all one thickness and length class (no thin limp inner ones), and in a gust the bundle pinches at the root and the pedestal shows.
6. The fish pass through each other in a scuffle. Now and then a fish is at a wild attitude (nose to 80 degrees, rolled to 82) in a gust.
7. Through the TV at life size the hero is small: the crown about 150 of 960 pixels across, the fish about 40. The motion reads, but only just. Whether the anemone should be nearer the glass or bigger is the layout's question, for the owner.
8. The right TV is the still grey sketch of the seahorse tank. Nothing in it is modelled and no film has been found for it.
9. Cost: about 1 s of processor a second. Too slow as it stands for a live 60 Hz tick beside a renderer.

## Faults and gaps in common tools (not edited; worked round here)

- `aquarium/tools/builder_cpu.sh`: a job run in the tool's foreground shell ended as "Stopped", exit 147, when the keeper paused it, and was lost (twice). Round it: detached jobs with a done-marker.
- `swim.py`: `Spine.arch` gives a short deep fish no pitch to speak of (0 to 1 degree in 0.6 s at 0.5). The only pitch control that works is the tail's `lean`, and it is violent (63 degrees and over on its back in 0.6 s at 0.45) and rolls the fish when the body is bent; so it is capped at 0.15 and used only when nearly straight. `Spine`'s paired fins are fixed lifting plates, so rowing fins are two own pieces after each spine's slice (and one `Spine` per fish, since a slice must be exactly its own pieces). `Motor` is a cruiser's (no hover, no hold): not used. Contact with soft things is not there, and went through `push` as intended.
- `home_reef_sketch.look()` takes the tank's base from the TV pane's height, so it cannot draw a background for any other pane: the close framing has a plain background of its own.
- **Panes.** The clips are drawn through the sketch's `panes("room")` so the hero sits in the layout the owner saw on card 1. Measured against `aquarium/service/panes.py` `panes(scale=1.0)`: same pane size (1.65 x 0.928 m) and same sideways eye offset (0.905 m and -1.085 m), but the sketch's eye is 2.5 m back and 6.5 cm below the pane's middle where panes.py's is 2.0 m back and 11 cm below. The picture differs a little in parallax (how much of the far end wall shows). Not redone here; the next stage should draw through panes.py's own eye, and the sketch with it.

## What the next stage should do first

1. **Shelter in a gust.** Look first at what the film's fish does in a gust (45:00 to 45:03, and find more gusts): in the strip I cut it drives in and stays among the fingers. Ours has the urge ("back in") but is swept off within 0.6 s, before it gets there. My guess, not checked: the water inside our crown is hardly slower than outside, and the fingers, combed flat, give no lee, where a real crown's inside is slow water. Measure that, and model the lee before touching any fish number.
2. **A steady pitch and roll control**, so a fish can stand nose-up or lie on its side inside the crown: the side fins as elevators and the dorsal and anal fins as pieces, not the tail's lean.
3. **Fingers that keep apart from each other** (a cheap spacing push between neighbouring fingers), and two kinds of finger (thick outer, thin limp inner). This is also what will let a fish lie *in* the hollow and be seen.
4. Fish that cannot pass through each other.
5. Cost: the anemone's contact and the 120 steps a second are the bulk. Try 60 steps a second with the same checks, then numba on the finger loop.
6. Draw through `aquarium/service/panes.py`'s eye (see "Panes").
7. A film for the seahorse tank.
