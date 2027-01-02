# Jellies, realism pass: the keeper's notes for the builders (1 Jan)

The first pass (3c719c266) is live since 17:52, 1 Jan. The owner on its still: "still doesn't look very realistic -- too synthetic ... MUCH more sophistication is required here".

Seen in the live films at 1:1 (the lead's check after publishing; SDR feed, not a TV):
- Some canals break into dots along their length, and the dots change a little from frame to frame. Look there first for shimmer.
- The frills' edges read as regular saw teeth.
- Bells that cross each other add up to a pale tangle.
- Hairs, margin and frills held their places over six consecutive frames.
- Lab rates at all 2160 lines: RTX 4060 60 fps with one dip to 53; P4000 52-55 fps (the Lab's renderer decodes and encodes 4K beside it, so the north TV should differ; not measured). There is little to spare on the P4000: what the realism pass adds must be paid for.

## Stages 0 and 1 live (1 Jan, 22:12, slot Live_b, commit 4e909d94f)

The lead's check on the Lab at 4K, one run each, SDR films, not a TV:
- RTX 4060, south view: 60 fps, card 46-48 % busy (first pass 57-59 %), +1,864 MB with the scene open (first pass +1,970).
- P4000, north view on the Lab: 58-59.5 fps with one 2 s dip to 54 (first pass 52-55). The card is 99 % busy.
- By eye in SDR: an even cyan-teal more than a deep blue; crossing bells no longer burn pale; the domes still read as a flat film inside an outline.
- Not seen by anyone: a TV, HDR on a TV, or the picture judged moving.

## After stages 4 and 2 (2 Jan, 01:45): the keeper's eye on the Unreal stills beside the target

Better: the zigzag arms are gone, the dome has a clear band and a second wall, the dots are mended.
Still a drawing, biggest first:
1. **Everything is one saturated blue.** The target's animal is near white: its arms and margin are the palest parts, and only the thin dome is tinted. Ours reads as a blue line drawing. Dense tissue (arm middles and folds, the margin, the bowl) should reach near white; blue belongs to thin gel only.
2. **A face-on animal is a flat disc**: a hard outline, a fan of ruled canals to the centre, four hard-edged peach rings. Most animals in a whole view are face-on or three-quarter, so this is most of the picture.
3. **Every line is equally sharp and of one weight**, near or far. No halo, no softness with distance.
4. Arms splay singly and end in plain points; the target's hang as one frilled bunch.

## The "sliced bell" seen live (2 Jan, 03:30): it is the fringe, and it is old

The lead's film of stages 4 and 2 showed a side-on open bell with a straight upright edge, as if cut. Diagnosed on the processor:
- **The bell is not cut.** The line is the fringe curtain hanging plumb from the rim's end, seen edge-on. The curtain's light is divided by `sqrt(c * c + 0.04)` (the last line of the `part == 5` block in `jellies_light.hlsl`), so it is up to 5 times brighter edge-on: a straight bright bar under the rim. When the bell closes the hairs stream and the bar goes.
- **The first pass and stage 1 have it too**; stage 4's crisper corner above it makes it read more as a cut. The tank's walls, stage 4's tests and stage 2's kept vertex are cleared.
- **How often:** any open, crown-up, coasting bell seen about side-on; very roughly 2 % of the time a screen.
- **Smallest mend, drawn on one processor moment only:** multiply that line by `smoothstep(0.0, 0.5, c)`. Edge columns fall from 41 to 20 codes; the curtain face-on is unchanged. It softens the bar and keeps the shape.
- **The cure is the fringe itself:** hairs that clump, curl and differ in length, not one even sheet hanging plumb (`skirt()` in `jellies_move.hlsl`, or the world's strands).
- **Stage 5's builder: take the mend and as much of the cure as the stage allows**, and judge it on a side-on open bell. Pictures, the changed text and the kept world moment (seed 1, 153.5 s, animal 14, north): `C:\Users\Greg\sm-aquarium\renders\check_jellies_cut\`.

## Stages 3 and 5 live (2 Jan, 06:05, slot Live_b, commit 34aef519e)

The lead's check on the Lab at 4K, one run each, SDR films, not a TV:
- RTX 4060, south view: 60 fps, card 57-59 % busy (stages 4 and 2: 42-54 %).
- **P4000, north view on the Lab: 59.5-60 fps, but the card is 90-99 % busy** (stages 4 and 2: 82-84 %). It holds 60 with nothing to spare. **The line for every later stage is therefore 13.4 ms by `private_engine`, not the plan's 15.5**; stage 9 wins room back first.
- One dip to 40 fps for 2 s in north's film fell on a 0.6 s pause of the aquarium service itself; not put down to this change.
- **The sliced edge:** the bright bar is gone. The fringe still hangs plumb from the rim's end, so an open bell's outer side is for a moment a straight upright line, faint and fading downward; it reads as hairs, not as a cut.
- In a small far bell the fine line where the dome meets the bowl looks slightly stepped at 1:1.
- Not seen by anyone: a TV, HDR on a TV, or the picture judged moving.

## 2 Jan, 11:30: stages 9, 8 and 6 built (644d57ec2), sent for publish

North view 10.5 ms by `private_engine` (what is live: 13.3). My eye on `jellies_r6_n4k` at 1:1: a well-lit animal is near the target now (milky body, layered arms, white fringe). What still reads as drawn is in stage 10's list (the half-lit animal first: it is most of a whole view) and stage 11 (every bell the same round shape). The line for stages 10 and 11 is 12.0 ms, so the north card keeps room on the Lab. Nobody has watched stage 6's arms moving.

## 2 Jan, 11:25: stages 9, 8 and 6 live (Live_a, 11:13), by the lead's film

Both cards 59.5 to 60 fps on the Lab at 4K; the P4000 69 to 73 % busy (was 90 to 99), the 4060 47 to 52 %. Two things for stage 10, written into it: the gonads are nearly lost on south (stage 8 overshot; back to midway), and the film has more single-frame flicker than stage 5's from a very low level (hems or fringe, not yet separated; `check_jellies_r10\scripts\flick.py`). Not seen: a TV, HDR, the picture moving.
