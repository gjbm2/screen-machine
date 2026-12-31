# Terrarium, stage "legs" (v2 of the turtle's limbs and haul-out, 27-28 Dec 2026)

The owner, 27 Dec, having watched it on the TVs: "terrarium: turtles can't climb out properly. the models need to be far better, I think, in order to
navigate plausibly in and out of the water."

## What was wrong

- **The limbs were hoses.** The Unreal stills (`renders/unreal/terrarium_c2_*`) show long thin corrugated tubes with rake-like claws: the swimmer's legs hang
  straight down under it, a basking turtle's hind leg drops vertically off the north bank into the water. Cause, in the model: two equal bones of .22 shell
  lengths each from a root .11 inside the shell (reach .44 / .49 from the shoulder), a hand of only .078 (real: about .12 to .13), an elbow bent toward a pole
  pointing forward and up (a turtle's points out to the side), and "rolls of loose skin" of 8.5 % of the limb's girth all along the upper arm.
- **Haul-outs and going in**, measured (`terrarium_contact`, turtles only, 4 min x 2 seeds, before): see the table below.

## The films looked at (`<scratchpad>/tfilm`, fetched with yt-dlp)

| film | what it shows | what was taken from it |
|---|---|---|
| "Watch a Turtle - Climbing onto Platform" (iJ6XFNv29n4, 0:36) | a red-eared slider climbs onto a platform and walks to the camera | standing: upper arm out sideways, forearm upright, a broad flat hand flat on the ground, the shell carried a thumb clear of the ground; the forearm as wide as the head at the wrist |
| "Red-Eared Terrapin Swimming (Slow Motion Animation Reference)" (wVoaepcY0iE, 5:12, an albino slider in a glass tank) | strokes from the side and from below, pushing along the gravel, rearing onto a stone | limbs work in the shell's plane, not under it; hands reach forward with fingers spread and sweep back palm down-and-back; hind feet are broad webbed fans; a stretched arm reaches about half a shell past the shoulder |
| "Relaxing Wildlife: Turtles Emerging from the Lake" (2AKQH7Fr4wk, the scene's own film) | climbs onto a log | the climb (unchanged) |
| kBWn0IBUdU8, BR7Q7c4jqPw, 7CAEwclyWw8, lZ1_IKkiDAY, 96Vp6ErduKs, BKuFyex0yHM | dock climbs, pond logs, a slide off a log, a slow-motion walk | contact sheets only |

(Results, clips and numbers: filled in below as they ran.)

## The model (v2)

- **Legs on real bones** (`service/world/terrarium_turtle.py`, `tools/terrarium_turtle.py`, `unreal/Shaders/terrarium_turtle.hlsl`, line for line):
  - Upper and lower bones of unequal length (`BONE` fore .170/.145, hind .190/.160 shell lengths) from a shoulder or hip only .05 inside the rim (`ROOT`). Reach is .27/.30 (`LEG`; it was .36/.40).
  - The elbow and knee bend toward a pole out, up and back (`POLE`), so the limb sprawls: upper arm sideways, forearm upright. They lengthen only past .995 of full reach. The ankle never goes further from the shoulder than the bones reach (`ARM_REACH`).
  - The forearm is broad and flat and the thigh fleshy (`_FORE`, `_HIND`). Skin rolls are 2.8 % (was 8.5).
  - Hands are a web .074 x .080 with claws; hind feet are fans .104 x .112 (`FOOT`). The free hand turns palm down (`_ways`).
  - A held foot stands `STAND_AT` .115 under the hip, `STANCE` .40 out from the midline. `EL_DOWN`/`EL_LIFT` are -14/26 degrees.
  - The record's encoding is unchanged (`REC_HIP`, `REC_LEG`), so the record and the engine contract stay the same.
- **Same cost on the processor:** 56,896 faces as before. `terrarium_move_check 40 turtle`: 44 poses x 30,195 vertices, shader vs Python worst 0.000 mm.
- **The paddle pushes at the middle of the webbed foot**, not at the ankle. On the short real legs the thrust had dropped. Swim speed is now median .070 m/s (before .066), turn rate 6 deg/s (before 7).

## The movement (v2)

- **The head clears the set** (`_head_clear`): out of the water, the neck lifts and draws in where the head would go into wood or sand. The record's `out` and `look` carry it.
- **Going in, it avoids a slantwise way across a steep flank** (`_drop`, `CROSS_SLOPE` .55): it walks down the log, not off its front.
- **On its back it tries the other side** after 6 s (`TRY_SIDE`), and its neck reaches .9 shell lengths down (`RIGHTS`; was .66, GUESS). Put on its back by the glass, it now rights itself in 1 to 34 s; before, 5 of 7 spots took over 60 s.
- **A turtle that needs air goes round another one at the surface**, not under it. One waited under another for two minutes, with a hind leg in the sand; that was what made `test_no_leg_disappears` fail.
- **Going in costs it little breath** (leave debt share .12, was .5): it walks to the edge and slides in.

## The set (v2, south tank only)

- **The log is tilted into the water** (`to` [-0.28, -0.2, 0.43], about 17 degrees; the butt and prongs moved with it). Its water end is now a ramp. Before, its round end stood 9 cm out of the water, and the real-size legs could not get onto it (south: 0 haul-outs in 12 tries with the old log).
- **The bank's lip above the water is 1.5 cm** (`cut` .015, was .05). `land` .195 (was .16), so the bank behind stands where it stood. The new key `cut_below` .05 keeps the drop under the water, where the fish turn (`terrarium_set.rise`).
- Re-exported: SM_Terrarium_Log, Ground_South, Litter_South, Plants_South, Moss_South (Limbs and Rocks were rewritten but are unchanged). Brought in job 28-030325.

## Numbers, before and after

Turtles only, 5 min, seeds 1 to 4 (`both.py`: haul-outs / tries, [south, north]):

| | south hauled | north hauled | kicks free S / N | longest on its back |
|---|---|---|---|---|
| before | 7 / 17 | 13 / 20 | 69 / 66 | 25 s |
| v2 | 13 / 21 | 17 / 23 | 24 / 22 | 14 s |

Contact (`terrarium_contact`, 4 min, seeds 1 and 2; mm into the set, 99th percentile):

| | held feet sole (median) | hard shell | limbs | neck, head | kicks |
|---|---|---|---|---|---|
| before | +4.7 | 37 / 32 | 54 / 54 (worst 85) | 86 / 65 (worst 135) | 19 / 15 |
| v2 | +4.5 / +4.4 (0-0.3 % float > 10 mm) | 21 / 25 | 41 / 44 (worst 60) | 11 / 12 (worst 60) | 4 / 5 |

P4000 GPU ms a frame (2560 x 1440 at 60 %, moment a, 120 frames, `cost_read.py`), 25 Dec vs v2: south 37.62 -> 38.20, north 40.15 -> 40.57. The rise is ShadowDepths +0.2 and Lights +0.2 to 0.3: the two-bone vertex maths runs once per shadowing lamp. That is about 1.5 % (about half a frame a second at 35 fps).

## Still wrong

- **South, the shallow slope by the glass** (u -0.1 to -0.25, d .16, 8 cm under the water): a roaming turtle still noses into it and kicks free every 7 s for up to a minute. It turns at only about 7 degrees a second, in the water as before.
- **Falls off the log's front.** A climber sometimes falls back off the front flank of the log onto the beach by the glass. It rights itself within about 30 s now, but it falls.
- **Fish over the water: a pre-existing edge, not mine.** `test_nothing_goes_through_anything` asks for fish centres strictly under the waterline. A fish squeezed where the bed meets the surface pokes 0.3 to 3 mm out, before as well (before tree, seeds 1 and 2: 0.6 and 0.3 mm, at the north shore). On seed 3 it passes or fails by chance. The fish code is shared and was left alone.

## Clips and stills

- Ours next to the films: `<renders>/unreal/terrarium_legs2_beside/beside_haulout_20s.mp4`, with a sheet of it in `beside_20s_sheet.jpg`. Ours is the south tank, seed 1, 140.5 to 160.5 s, unasked. A turtle comes up out of the water by the glass, walks the low bank and climbs onto the log's front. The other two are the scene's lake film (0:26) and iJ6XFNv29n4 (0:14).
- Ours alone at 1280 x 720 and 60 fps: `ours_south_haulout_20s.mp4`; frames in `<renders>/unreal/terrarium_legs2_clip2/`. The approach under water (134 to 146 s) is in `terrarium_legs2_clip/`.
- Leg sheet, before over after: `legs_before_after.jpg`.
- Cost stills: `terrarium_legs2_cost_south` and `terrarium_legs2_cost_north`.
- The tape's `points.exr` was put back afterwards, and the boa's still material was rebuilt from it (job 28-034409).

## 28 Dec, after going live (Live_b)

- **Fish kept out of things** (`terrarium.World._clear`, in the live file): every touch on a body bears an equal share in `solids.press`, so a fish caught between two things was pressed into one of them. Checked at every step over ten minutes:
  - a turtle rising under a fish lifted it 1.6 mm out of the water;
  - a fish pinned on the bed went up to 11 mm into it. The tests look only every 30th step, which hid this.
  - Now, after its substeps, a fish's middle is moved back 0.05 L clear of whatever is nearest (except a turtle) and loses its speed into it. This runs twice, then a final hold under the surface. Its momentum is left alone: resetting it (`swim.Pi = None`) threw fish 75 mm into the bed.
  - Every step: fish in the set 0, worst 2.1 mm under the water, fish in a turtle 11.7 mm, step median 2.6 ms.
- **The bank's section against the front glass** (`terrarium_set.hlsl`, `aq_terrarium.SKIRT`): it was near black over a quarter of the left TV. It now glows with the lamps' level times its own colour times 0.8. That is full at the top edge, falling every 8 cm to 0.35, and never black (the goldfish gravel's answer).
  - It is on only for the Ground instances, through the material vector `Skirt`, which says where the section starts in V.
  - Face brightness (mean luminance) went from 0.014 to about 0.04 in the south, which is wet soil under the waterline, and from 0.15 to 0.19 in the north.
  - P4000 GPU ms: south 37.9, north 40.1, unchanged.
  - Stills: `terrarium_face2_cost_south`, `terrarium_face2_cost_north`.
