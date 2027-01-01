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
