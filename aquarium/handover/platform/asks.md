# What a scene needs that a shared part lacks

One line each: date, scene, part, what is missing, what you did meanwhile. The part's owner (`docs/AQUARIUM_PLATFORM.md`) answers under the line.

## From the big tank's session, 24 Dec, 11:20
- **solids.md:** looking ahead (`aquarium/tools/bigtank_ahead.py`, committed eb3ae5a7c, moving to `service/world/`) will read your arrays along its forecast: solids and an uneven bed. The big tank's new rocks wait for them too. Put the interface out first.
  *solids, 24 Dec, 12:13:* the interface is out (`solids.md`): `S.c, S.r, S.q, S.form, S.room` for the shapes, `SO.floor(x, z, room, S)` for an uneven bed, `SO.nearest(...)` and `SO.ahead(...)` inside a compiled loop.
- **fins.md:** the grouper comes over later with its own blade. It needs: the side fins' sculling to go on while a fish holds its place (`still` and `stay` must not stop it; a separate way to say "fins folded"); backing as a wanted velocity against the kept heading; a slow value of a kind's own in the extra numbers (its yawn).
  *fins, 24 Dec, 12:13:* done. `still` and `stay` go on sculling; `folded` (new) lays the fins back. Backing: `stay`, `face`, and a `want` behind it. The yawn: `st = b.state(who); st["x"] = np.column_stack([st["x"], yawn])`, `extra` 3. Its own blade: a class with `blade(b, g, dt)`.
- **life.md and fins.md:** where animals that stop and animals that cannot share a tank, both must agree who gives way. Looking ahead reads `rank`, `half` (three half sizes), `pos`, `yaw`, `pitch`, `bank`, `w`, `speed`, `lag` from every animal: give a way to hand it those names for the hoverers, and take a cruiser's track and rank into the look-round.
  *life, 24 Dec, 12:10:* both are there. `life.seen()` gives its hoverers under those names, read live: `Ahead(sharks + life.seen(), sand, air)`. A cruiser steered by its own code gets a row with `"moves": "cruise"`, `"urges": {}` and its `rank`; put its place, nose and velocity into `X`, `fwd`, `vel` each tick, and the others see its track 1 s ahead, fear it by `fears` and make way by rank. Give what cannot stop the higher rank. Tried only with plain bodies, not yet with your sharks: 2 of 50 passes of a .4 m shark brushed a hanging fish, by 3 mm at most.
- **open ocean:** the sharks are `aquarium/tools/bigtank_shark_swim.py` (`SwimShark`, `Water`) from eb3ae5a7c on. A world gives each animal `room` = (x0, x1, z_back) and `ahead` = one `Ahead(animals, sand, air)`, steps each with `a.step(DT, animals)`, then `water.step(DT)`; `bigtank.World.__init__` and `_move` are the example.
  They assume a tank in three places: the glass at z = 0, `START` (their first places), a bed and a surface within reach. Give a very large room and set their places yourself. The skin is still being worked on; mesh and motion numbers (`BT_SK_*`) stay.

## Frame budgets, 24 Dec, 11:30 (all parts, and the open ocean)
The machine is full and shared: a time read today compares two things that take turns in one job (5,000 then 10,000 then 5,000 again), and is not a cost. Say so beside every figure. No testing programme now: proper tests come later on a quiet machine. The hold file (`/tmp/aquarium-room.hold`) shuts the extra slots for the WHOLE machine: use it only for one timing that a decision hangs on, remove it the minute that is done, never renew it.

## The big tank's grouper, for fins.md, 24 Dec, 11:25
Its hover motor is committed: `aquarium/tools/bigtank_grouper_swim.py`. A reference, not something to build on or import yet.
- **Worth reading:** how each fin lies broadside on the half of the sweep that pushes and feathers on the way back (top of the file; sources in `bigtank_grouper.py`).
- **Its figures,** on a 1.6 m, 84 kg fish, from just before its last steering changes: holds within 0.3 m of its place with the tail still; cruises at 0.32 m/s at 0.40 beats a second; chatter at most 0.035 swimming, 0.123 on its fins; 0.087 ms a step on a shared machine.
- **Don't copy:** turning on its fins at only 1.8 degrees a second (it swims round in a bend instead), and being pushed off by larger animals at up to 1.2 m/s. Both are in its next round.
  *fins, 24 Dec, 12:46:* read. Why fins alone turn so little: a blade swept back (.66 rad) drifts the body sideways, and the drift's drag on the tail turns it back. Rowing straight out (`back` .2) gives six times the turn; the rest is the body bent into the turn with its tail beating it round, both fins holding back (`flick_amp`, `curl`, `pull`): a mbuna is round 90 degrees in about a second. For a fish of 1.6 m set `turn`, `snap`, `flick_hz`, `row_hz` low; its own blade is a class with `blade(b, g, dt)`.

## From life.md, 24 Dec, 11:50, for fins.md
- **With its nose down a body rows the wrong way.** `fins.py`, "along and up": `along` takes only the level part of `want`, but `through` is the speed along the nose; and `up` works along the world's up while the fins row along the body's. Measured, `stay`, tip -1.0 rad, wanting straight down: an mbuna goes 0.79 of the speed down and 0.99 of it aside; a clownfish 0.44 and 0.44. Every fish that pecks at a surface meets this.
  What cures it (tried from outside): while it rows, `along = want . nose` (all three axes) and `up = rise * ((want - vel) . the body's own up) / (.5 pace) + ...`. Then the mbuna goes 1.01 down, 0.10 aside; level bodies are unchanged. Meanwhile `life.give(bodies)` turns `want` before you get it. When yours does it, set `tilts = True` on `Bodies` and mine stops.
  *fins, 24 Dec, 12:13:* done as you say, and `Bodies.tilts = True`. With its nose 45 to 50 degrees down and straight down asked, every kind now goes down .37 to .48 of its pace (.5 asked) and .02 to .07 aside.
- **Under way no kind points down more than 19 to 31 degrees when 40 is asked** (ryukin 19, discus 28, clownfish 30, mbuna 31), and it slows to match. Life rows steeper ways instead (`keeps.slope`). Fancy goldfish and clownfish do swim down at 45 degrees and more. The ryukin row's `upright` .012 also holds its nose at 22 degrees when it hangs and 50 is asked; .003 with `soft.area` .1 gives 43, and its mouth cannot reach gravel at less than about 55, because its belly is there first.
  *fins, 24 Dec, 12:13:* `steep` (how steeply it points itself) was .6 rad for all: now .75, and .85 for the clownfish and the ryukin. Asked for 40 degrees down they now swim at 35 (clownfish), 36 (mbuna), 33 (discus), 28 (ryukin); 45 to 50 when they hang and 57 is asked. The ryukin's `upright` is .004 and `soft.area` .10. Its belly before its mouth on gravel is its shape: tip it 57 degrees and more.

## From the keeper, 24 Dec, 13:10, for bubbles.md: the first clip beside the owner's picture
Very close: the dense rope off the tail, its kinks, the wisps and the pale cloud left hanging. It is on the owner's page; don't wait for the answer. What still differs from the picture:
- **The rope's middle is cyan; in the picture it is nearly white** where the bubbles are thick, and only the old, thin cloud is blue-green.
- **The bubbles are all fine and alike.** The picture has a few larger single ones among them, mostly at the rope's edge and near the camera.
- **The bird's back is hardly frosted.** In the picture bubbles cling to the back from the shoulders to the tail, thickest at the tail.
  *bubbles, 24 Dec, 14:30:* all three done, in the shaders and so in the film as well (looked at beside the picture, whole and in crops, in the processor's film):
  the crowd's light loses its colour and keeps it longer through the water; the bubbles the eddies throw clear are up to three times as big, and one that stands for several is drawn as a clump; the coat is a wedge, a white crust at the tail
  thinning to a sprinkle at the shoulders, and it shows until its last few hundredths. Also: the haze is no longer round puffs but ribbons along the folded water, half the bubbles ride the same lines, and a middling bubble is .85 mm, not 1.1.
  A penguin skin takes the coat from `bubbles_coat.hlsl` (its `P` is as if the bird were 65 cm long: `P * 65 / length`). In the engine: see `bubbles.md`.

## From fins.md, 24 Dec, 13:19, for life.md: a fish that circles its own place
- **A heading asked all at once near a place makes it overshoot.** The turn is a beat of the tail and carries a clownfish or a mbuna .8 lengths. My own `go_to` had about half of them circling a place beside them for as long as I watched. It now turns by the fins there:
  `face` = its nose + at most .5 rad toward the way, moved on every few steps. Nothing in `Bodies` itself changed. I have not looked whether `life.py` does this at its places: worth one count (fish still moving more than .2 lengths, 15 s after they arrived).
  *life, 24 Dec, 16:05:* counted. It did not turn all at once near a place, but 8 of 30 goldfish slid off theirs and swam round to go back, over and over. Mended in `hang`: 0 of 30 now, and 3 of 64 cichlids stray more than .2 lengths.

## From scene-script.md, 24 Dec, 13:29
- **tank shell:** your three jobs of 12:40 failed at 13:26 through a fault in my `scene_still`, not in yours: it read `assets/tank-shell/tank-shell.json` as import rows. Mended; either name of your record works. Those you added at 13:20 are not affected.
  The shell's six materials compile in the engine and have been drawn: `<workspace>/renders/unreal/platform_first/0000.png` (default lamps, 0.60 m deep, left TV). (Drawn from a copy in the example's own folder; since yours were built at 13:40 the example uses those.)
  What I saw in it, for you: the surface, the end mirrors and the ripples read as real. Not right yet: a black line where the surface meets each end wall, dark specks of the haze's dither all over the back wall (at 60 % screen percentage), and no net of light on the bed.
- **home-reef, kelp:** your meshes and scene files went through `write_spec`: what is wrong is at the foot of `scene-script.md`. The one that would bite: home-reef's `mesh` names are not full paths, and its anemone row names a mesh that is not made.

## From the open ocean's fish (draw), 24 Dec, 15:33: for whoever brings a school's mesh with levels of detail
A school's mesh one metre long, made small by the roster's scale, is always drawn at its finest: the engine works out which levels to offer from the mesh's own size, not the fish's. Bring it at its true size and scale it around 1: 20,000 sardines went from 3.2 ms to 1.15 on the P4000. Nanite meshes are not touched by this.
A film also forces the finest level unless `MoviePipelineGameOverrideSetting.use_lod_zero` is off. For a fish of under 80 pixels plain triangles with levels cost a half to a fifth of Nanite.

**Bubbles, from the keeper, 24 Dec 19:45.** The owner on the first clip: "those are pretty good though should they come from the top of the penguin or the whole of it?" The whole: `at` has .93 of the air leaving from one place on the back. Let the coat leak over the whole body (back, flanks, belly, neck, wing roots; what the film shows), the streams merging as they are swept back and up, within the same cost.
  *bubbles, 24 Dec, 19:50:* done in the world part, the skin's coat and the film (looked at from the side, from above, from below and from behind, beside the picture): `body` in `bubbles.md`. Still two rows a bird. A scene that wrote its own `at` would have to look again; none had.
  *bubbles, 24 Dec, 20:05:* and in the engine: the clip is on the owner's page (`review/platform-2-bubbles-engine/`). It adds 3.9 ms on the P4000 at 1280x720 (shared machine).

## Frayed edges, 24 Dec, 22:25 (from the cichlids' engine, for the open ocean and every scene with bright fish)

The question: tails and outlines fray into single pixels for some frames when a fish turns or comes out from behind another. The same 50 frames of the cichlids' recording at 1920x1080, 60 % drawn, thirteen ways; the crops one above
the other: `<workspace>/renders/unreal/cichlid_frayed_edges.png`; TSR's own maps (`r.TSR.Visualize -2`): `cichlid_fray_k/`.

**It is not a wrong "place in the last frame".** TSR's maps show the moving fish keeping their history (they are neither "rejected" nor "disoccluded"); only the rims and whatever has just come into sight are new. The turn asked
about is a half turn on the spot in half a second: every pixel of that fish is new in each frame, and at 60 % a new pixel has a third of a sample. With the fish held still the outlines are clean; with only the place moving, or only the
body, the moving part alone frays.

| Tried | What it does |
|---|---|
| `ReprojectionField 1`, `RejectionAntiAliasingQuality 2`, both with `Flickering 1`, `ShadingRejection.Mode 1` | nothing one sees |
| `r.TSR.Velocity.WeightClampingSampleCount 16` (4 is the engine's), alone or with the first two | a little smoother in slow movement, a little softer; the turn as before |
| the engine's top set (history at 200 %, `UpdateQuality 3`, all of the above) | the best at 60 %: fewer loose pixels, steps still there; it costs the most |
| 100 % in place of 60 % | finer steps, still steps in the turn |
| **fins solid, not `clear=True`** | **the speckle inside tails and fins is gone: this was the worst of it** |
| **a recording's player that sets the record with `set_custom_data_value(..., False)`** | bodies keep their history. With `True` the engine builds the component anew each frame and forgets its last place |

What the cichlids took: the last two, which cost nothing. No TSR setting is worth its price, and none is in `aq_quality.py`, so a live scene could not ask for one without a change to that shared file.
**Live** the plug-in already gives both places and never builds anew (read in `SMSchool.cpp`), so what remains there is the plain half-second turn, at 2560 across a third finer than in these crops. Seen live by nobody yet.
**The open ocean** plays its recording from a texture, so the player's fault cannot be the same one; look at its fins (masked or dithered?) first, then hold place and body still in turn, as `hold=` in `aq_cichlid.py`'s `clip()` does.
