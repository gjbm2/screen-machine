# PC22: the log fire (Fireside): development here (21-22 Dec 2026)

**Written for a Screen Machine session on PC22. If you have just pulled and this file is new to you, this is a job
waiting for you.** The fire was built on the laptop on 21 Dec, in one long session with the owner watching it at
4K 60 fps. The owner, 21 Dec, 19:40: "commit and push everything INCLUDE handover notes to support PC22
screen-machine instance to create a new mode for fire etc. as needed. we will complete dev on that machine."
So the rest of the development, and finsbury's own mode, are yours. When it is done, say so at the top of this file
and take the pointer out of `CLAUDE.md` ("Deployments").

**PC22 picked this up on 21 Dec, 20:00, and worked on it with the owner on devtest until he left it to soak
overnight (22 Dec). The next section is that night's state; read it first. Everything after it is the laptop's note,
left as written: where the two disagree, the PC22 section is right.** The job is not closed: the owner has not yet
judged the result. (He entered Fireside on north and south on 22 Dec, 07:58; what he said then, and what was done
about it, is the first section below.)

## PC22, 24 Dec: the frame rate, and switching between heavy scenes (state at the PC's restart, 19:20)

Done, pushed and live; nothing half finished.
- **Switching heavy scenes** goes through black: fade out, build the new one alone, fade up (e117a2b6a). A scene is heavy
  if it says so (`heavy = True`) or takes over half a frame on its card. The next fire's logs are laid beforehand
  (6fdc8ccb5).
- **60 fps on the P4000.** The bonfire was at 15-30 because two controllers (`layers.py` the scene's own rate,
  `degrade.py` the stream's) each took the busy PC's stalls for the scene's cost. Both now go by what a frame typically
  takes. Bonfire 20 -> 58.7 new frames a second; victorian, palace, stove and hanging 58-59; two bonfires at once, one a
  card, 57-60 for a minute.
- `guard.py`: one frame the PC itself held up (swapping: 4.6-9.6 s) no longer stops the fire; two in a row do. Tested in
  pytest, not yet seen live.

Known limit: the fire takes about 14 of the 16.7 ms on the P4000, so another program on that card (Unreal, 15-31 % in
bursts) puts it to 30 until it stops.

Next, if picked up: the hearth (`log-fire`) has no reading by itself (56.5 seen beside a bonfire on the other card);
then the fire's cost on the P4000, for some room to spare (64 kernel launches and about 3 ms of Python a frame).
Measuring tools: `~/.local/state/screen-machine/log-fire-wip/tools-24dec/` (`fpswatch.py <screen> <seconds>`,
`watch2.py`, `seeds.py`, `kab.py`).

## PC22, 23-24 Dec, midnight: flames that sank in the first minutes

The owner: "devtest-r is dipping down rather tha lot... weird". It was neither the card nor the physics rate (120 and
240 steps give the same fires): how the logs lie decides it.
- **A wall of logs.** The Victorian, stove and great hall were laid with every log square across the front. The gas was
  there, but the flames got out thin at the ends and the room went dark. Their top tier is now criss-cross and the small
  grates' front log slimmer. New logs go on at an angle, the other way from the last (`_new_log_pose`); before, one that
  did not fit straight across was turned square, which made the wall again (`fp_fit`).
- **The governor goes by the wood's gas** (`GOV_GAS`), from lighting on. It went by the flames' height, learnt over the
  first ten minutes: nothing helped a fire in that time, and one tall thin tongue passed for a full fire.
- **The push sets how fast the wood burns, not the gas drawn into the flames** (`DRAW_*`). The flames' share of the
  picture goes as about the 2.7th power of the gas, so pushing both made a flare of every log that caught.
- **A log sooner:** a log that will not catch keeps the next off for 5.5 minutes, not 15, when the fire is short of gas
  (`COLD_LOG_S`); a pile may stand 2.9 logs high, not 2.2 (`TALL`); a log is asked for at a third of the wood.
- **The gate** also burns the first five minutes of four more starts (`openings.py`), and takes in the stove and hanging.
  Two runs of one seed differ (the logs land differently), so a single pass or fail says little: look at the pictures too.

## PC22, 23 Dec, evening: the surround lit live, and photographed surfaces

The owner, 23 Dec: "It's like the fire is real and everytthing else is from a video game 10 years ago"; "generally
shadow mapping doesn't map physical sense"; "great hall walls ... lit too evenly"; "grouting in palace too smooth";
"floor of hearth is also completely flat". Where this and the sections below disagree, this one is right.

- **What is built round the fire is lit live, pixel by pixel.** The pre-pass keeps how each pixel's surface faces, its
  roughness, polish, depth and what its own relief lets in (`g6`, `pk6`). `lf_comp` sums the live flame sources over it,
  matt and polished (GGX), times what `lf_lv1` found is seen of them. The baked light of the flames' places is used by
  the logs, the meter and the 4K detail layer only. (The "spot light" up the palace's front was a baked source.)
- **Bounce light** is traced, not guessed: `lf_gi0` (256 rays a cell, a few a frame after set-up), `lf_gi1` (smoothed),
  `lf_gi2` (each frame, by the flames' left, middle and right). It replaced the second whole pre-pass (`lv_gi`).
- **The embers are three lights**, each with its own shadows, weighted as the flames over them move: the stripes a
  grate throws on the floor shift.
- **Scans.** Brick, firebrick, dressed stone, flags, plaster, burnt ground, the ring's stones, travertine and walnut
  are scans from Poly Haven and ambientCG (both CC0) in `stream_service/plugins/sources/log_fire_scans/`: colour, normals, height, roughness. Their own relief
  shades them towards the fire. `SCAN_USE` says which goes where, its tint, offset and size; changing it needs no
  kernel compile. `stream_service/tools/fire/make_scans.py` packs them from the downloads. Iron, marble, tiles,
  other wood and slate are still worked out by formula.
- **The exposure** no longer squeezes near against far (`SURR_KNEE` 1.6, was 0.30); the brick hearth's toe is 0.10.
- **Rims.** A pixel half on one built surface and half on another takes each one's colour by the light it has.
- **The hanging fireplace's room** (owner, 23 Dec: "backdrop of hanging fireplace is a featureless nothingburger";
  "don't include a visible window"; "a corner of a nicely decorated luxury room, with attractive high end finish
  surfaces, NOT flat"): fluted travertine behind the fire, walnut slats on the wall beside it, brass let into the
  stone. The flutes and slats are real depth (`rib`, `rib_vis`: the eye's ray is followed into them, and they shade
  themselves). A brass lamp on the slats throws light up and down; two ceiling spots wash the stone. `lamps` in the
  fireplace's entry says where each is, how bright and how wide its beam, and needs no kernel compile. A room with
  lamps has warm room light (d4[2] below 0 tells `lf_comp`). The wall beside the corner is `of_right`.
- **The stove and the great hall** (owner, 23 Dec: "the stove surround is a bit dark and the stone surround of the great
  hall is a bit cave-like"; the rest "ok"): a ceiling light stands before the stove, and its `room` has a `brightest` of
  its own; the hall is sawn limestone in courses (`floor_tiles_02`, its joints cut deeper: `DEEPER` in make_scans.py).
- **Two screens in one room are a pair** (owner, 23 Dec: "the fireplaces probably need to be h-flipped ... one of them"):
  the left one (`mirrored`: by the Room map, else rooms.json's order) is written out mirrored by the last kernel, at no
  cost (`_mirror_src`: a small module of its own, so the big kernels stay the same ones).
- **A slice of gas or smoke thins out over its last 2 cm to the ground** (it was cut off there: a hard pale line under
  the front log). `lf_comp` is 3.2 ms on an idle P4000; reading its lights once a block, or leaving out the faint ones,
  made it slower.
- **Judge a still settled.** The exposure takes 20 s (`SURR_ADAPT_S`) to come up; a picture two seconds in is too dark.
- **Loading.** A fireplace loads only the scans it shows (`_scans_for`; 45 MB each on the GPU), four at a time. All of
  them one after another took 6 s in the render loop, whose limit is 10 s.

## PC22, 23 Dec, night: live shadows, hearth brick, the budget at 180, the stove and the hanging fireplace

The owner left the console at about 01:00 and asked for the shadows, real brick and the budget ("go at it hammer and
tongs. we don't want to compromise on the verisimilitude ... cut things that aren't relevant or visible"; "1920 I
think is a fair compromise ... we need to get everything on the P4000 at that resolution -- incl. the new shadows").
Where this section and the ones below disagree, this one is right.

- **Live shadows.** The flames' light was seven fixed balls whose shadows were baked at set-up: no shadow edge moved,
  and bars, posts and fire-dog feet cast almost nothing. Now `lf_chain` gathers the flame light into up to 12 live
  sources in a box that fits itself to the flames; `lf_lvs`, `lf_lv0` and `lf_lv1` work out, per 4 x 4-pixel cell,
  how much of it is seen past the logs and the fireplace's pieces (a third of the cells a frame: `SHADOW_LIVE_TURNS`);
  `lf_comp` rebuilds each pixel as indirect light plus visibility x direct light (its new last argument `gi`, the
  indirect picture; phi rows 24-99 are the sources, the cell map starts at row 100). The embers keep a baked shadow
  and are 10 x brighter below a grate's bottom bars: the Victorian's ash pit glows through the fret and fans light
  onto the hearth. `LogFire._lv_view` redoes the camera-dependent part on set-up and on a zoom / shift change.
  `lv_fp` is a copy of `fp_soft`'s shape-6 sum: change both together. Costs +0.3 to +0.7 ms.
- **Hearth brick** (materials 26 wall, 27 floor; the hearth's own, the other fireplaces' brick untouched). What read as
  CGI against photos of real firebacks: black lines along every joint, no soot layer, an even noise-filter lumpiness,
  bright pasted-on broken corners, rows of pits. Now: shallow worn joints with the pointing smeared over them, one
  batch of pale lime mortar, colour varying within a face, ragged soot clouds at several scales (black above the fire,
  burnt clean low behind it, ash on the lowest courses). +0.1 ms. References and before/after:
  `C:\Users\Greg\Pictures\log-fire\bricks2\dec23_*`. Still wrong: the wall is lit almost evenly to its corners (real
  ones fall to near black: the lift and room fill in lf_comp), the courses are perfectly regular, the soot is smooth at
  1:1 where real soot is feathered.
- **The budget.** At 1920 inside a 4K frame on the P4000 the fire was held to 120 steps a second (rate_check: 120 fails
  on the Victorian, the palace and the bonfire; 180 passes all five). Two cuts, no physics given up:
  `JACOBI` 20 -> 8 (the coarse grid already does the long wavelengths; measured with `ab.py`-style A/B at 180 steps,
  fuel frozen, all five: every flame and gas statistic within run-to-run noise, the flow 1.4-1.5 x as divergent,
  nothing to see side by side; 0.6-0.9 ms), and the room air's swirl worked out once a frame (`lf_rturb`), not at each
  step (its inputs are constant through a frame; 0.15 ms). Not worth it, measured: skipping empty air in blocks (only
  16-35 % of blocks are safely empty once the gas's travel is allowed for), the source path loop (0.03 ms).
  Live on devtest with everything in, 03:15-03:22, render p50 / p95 ms, all at 60 fps: hearth 11.6 / 13.1, great hall
  12.0 / 13.4, palace 11.8 / 13.0, bonfire 11.8 / 13.1, Victorian 11.4 / 12.5, stove 11.4 / 12.6, hanging 11.2 / 12.4.
  The fire fits its own rate (`_fit_hz`): most picked 180; the hearth stepped back to 120 once when the rest of the
  frame took more. The great hall is the tightest; `SHADOW_LIVE_TURNS = 4` is the cheapest cut if it needs room.
- **Cross-card balancing: decided against, by measurement.** The RTX 4060 runs the whole fire at 240 steps in a median
  6.3 ms (2.2 x the P4000, not more); two fires don't fit on it, so each card carries its own screen's fire.
- **`scene_state.flames`** for the sound (room_service/scene_sound.py): the logs' gas now (smoothed over half a minute
  of burning) against the brick hearth's at its default size burning well as laid (`HEARTH_GAS` 0.080). At their
  defaults: Victorian about 0.75, palace 1.07, great hall 2.1, bonfire 1.2.
- **The stove and the hanging fireplace** are the other PC22 session's ("Fire simulation fireplace types"), stacked
  last in the same file: piece shapes 7-9, materials 20-25, a closed firebox that shows its flames only inside, and the
  light a closed body hides given back to the wood. Their presets are that session's commit.
  - **Round 2 (23 Dec, morning; owner: "I specified a CORNER installation", the wall "weirdly glowing", logs that "clip
    through the firehood"):**
    - **Framing:** the owner's zooms are folded into both entries' views (stove 2.15; hanging 1.6, shift −0.2).
    - **Corner:** the back can be a room's corner (`back.corner` = left slope, right slope, x; FP VBK/VKR/VX/VWIN in
      fp_place), with a window down the right wall.
    - **Hood:** turned 0.40 rad (HANG_YAW), lens 0.27 m half height with its middle at 0.12 m, and the mouth up to 0.41 m.
    - **Light and wall:** room fill 60 → 3, lift_max 2. Material 22 is now micro-cement.
    - **New logs:** a closed fire is fed at its door (logpile `feed`: up from below in front, then in, taking the old
      path's time so the burn is unchanged). The hanging fire's governor is held like the Victorian's (0.9, 1.6).
    - **Stove:** its chamber is m26 brick, and the glass's specks are soot (m28).
    - **Open:** stove seed 2 gate flaky (sag at 35-50 min), also at 267098e85; PC22 session investigating.
- **Deploying a kernel change:** a first cue on a card with cold kernels fails over to art ("no answer from the render
  worker in 30 s": the great hall's and bonfire's builds take ~90 s). Build them first: every fireplace for 20 frames
  at 4K on the card (as `warm.py` did here), then restart stream, then cue.
- `tools/fire/rate_check.py` takes the new `_fit_hz` signature.
- **No more 10 s at 30 fps (6fd6ef39e).** Live, the scene dropped to every other frame for ~10 s at each start and twice in
  9 minutes. Causes: the fire's own making (first two seconds) and its rate fitting were judged as running cost, and a
  pair of renders a little over the line halved the rate at once. Now: a fire marks its first 120 frames and its
  fitting as not its running cost (`long_frames`, `fitting`), and layers halves the rate only when a scene is over the
  line for 1 s, or at once when far over it (1.4 x). Test: `test_a_scene_a_little_over_the_line_for_a_moment_is_not_slowed`.
- **The shadows move more (02943152d).** `SHADOW_SWING` 2 -> 6. Measured with a still-free check (each surround pixel
  against its own mean over 4 s, the flames' own pixels left out): the great hall's light had been an even pulse (its
  level swinging 15 % together, 9 % about the room); at 6 the moving part is 12 %, the pulse the same; Victorian 11 -> 12 %;
  bonfire and hearth already moved more than they pulsed. No cost (a number in phi).
- **Still wrong, 23 Dec early morning:**
  - The great hall's walls read lit evenly to the corners. Not the room's fill or bounce (both off: no change). The
    fire's light does fall off (2 x from beside the fire to the top corner), but the soot ring round a point low behind
    the fire makes the near wall half as light as the top, which undoes it. Moving the soot up over the fire (where smoke
    goes) was tried and changed little at that ring's reach; the next try is a smaller, higher soot patch and a steeper
    light fall-off for the big room.
  - The great hall fits at 120 steps, not 180: a step is 1.6 ms there (lf_scb_r 0.5 ms of it, already halved by its
    quiet-air short cut), so 180 would need ~15 ms live. 120 is a designed rate (the physics is rate-matched), not a cut.
  - The hearth's brick: at 1:1 the pale flush mortar read as flat paint with noise-ragged edges, the wall as a print.
    Done 04:40: the joints set back 4.5 mm (was 1.6), the ragged smears halved, the mortar a quarter darker; each brick
    now stands as a brick. Not yet seen by the owner; next if he still calls it CGI: the arris's dark inner line can read
    as a bevelled tile.
- **08:40, owner's look:** the palace opens at his zoom 1.2 and the great hall at 0.9 (built into their "view", as the
  Victorian's; the slider shows 1.0 there). The brick hearth's floor joints set back 4 mm (were 1.4: the low light had no
  edge to catch). "Zoom doesn't work until I change fireplace": no PATCH reached the room before the change (his page
  had been open on the session from before a restart); every zoom after it applied.
- **Next: the surround as real as the fire** (owner, 23 Dec: "It's like the fire is real and everything else is from a
  video game 10 years ago"). A research pass found the root: the surround's light is seven baked pictures re-mixed per
  frame, the live shadows only dim them per 4x4 cell, so no gradient, bump or highlight ever moves; the hearth bounce
  is six fixed hard point lights (the palace column's still "spotlight" from front and below, room hook ~6184-6212,
  `e *= 0.08f`); the ember light is three baked points (the Victorian floor's still stripes); the lift squeezes 4:1 to
  2.5:1; the 4K detail layer (lf_gbuf_q) is a fixed colourless brightness ratio; generic brick (m0, the palace) has its
  grit faded out at the palace's 1.3 mm pixel. Plan, by gain: (1) live direct light with GGX on the 12 live sources
  (~0.3-0.5 ms) and a light-aware 4K detail layer (~0.2 ms); (2) baked bounce light (GI) per fireplace/zoom replacing
  the hearth points, flat bounce, most fill and the lift (0 ms a frame); (3) scanned CC0 textures (Poly Haven,
  ambientCG) for brick, stone and marble with real joint relief, procedural kept for layout, wear and soot; then live
  ember strips (~0.07 ms) and camera grain (~0.05 ms). About 1 ms in all: fits but the great hall
  (SHADOW_LIVE_TURNS 4 buys it).

## Laptop, 22 Dec, afternoon: what changed there (merged with PC22's morning commit)

**The owner moved the work back to PC22 on 22 Dec, evening** ("We are going to transfer the workload to PC22"). Read
this section first: it is the newest. The laptop's servers are stopped.

The owner worked on the fire on the laptop's vj screen (4K60) through the afternoon. This section is that work, as
merged with PC22's morning commit (where they overlapped, PC22's brick, lay and light constants were kept). Nothing
here has been seen on north, south or devtest yet.

- **Gate before anything goes live: `stream_service/tools/fire/gate.py`.** Every fireplace burns 1.5 h of fuel from
  two lays (seeds 1, 2); all must pass never out, never a blaze, flames standing over the logs, no sag in their
  height. The owner asked for it after the laptop's Victorian died live ("need proper evals for this to manage the
  risk over time"). One lay is not enough: a setting passes one and dies in another. Run it on PC22 before PC22's
  next change ships.
- **Flicker.** The flames' own clock runs 1.6x real time (`FLOW_SPEED`; owner: "feels like I'm watching the fire in
  slow motion", then "clock rate is now kinda ok"). Only the gas: the wood, wind, cracks and crackle keep real
  time. Eddy sizes, `DIFF` 1.0 and `TURB2` 1.4 are the 22 Dec morning's again ("we had better flicking performance
  this morning").
- **Physics rate.** `_fit_hz` read "held" from the shortest gap ever seen between renders, so one early render cut
  every session to 60 steps a second from 45 s in. It now takes the renderer's own rate (`ctx.fps`).
- **Bonfire.** Wind 0.7 m/s, gustier, and its direction wanders round the compass over minutes (`WIND_VEER`; owner:
  "it can't always blow in one direction"); its box is centred (`shift` 0). Its smoke is soot off the flame tips
  (owner: "it's PARTICULATE smoke that comes FROM the flame, not from the firebase"), lit by the fire alone
  (`smoke_lit` 0.25: "your smoke is rendered as if it's luminescent") and spread wider (`smoke_spread` 3).
- **Light.** Places take their own `lift_max`, `typical` and `bounce_reach` (`room`); the palace is lit from the
  fire (fill 0.3, lift 1.5, bounce falling off from the opening; owner: "ambient light etc. for palace is awful").
  The flames' light is shared out more sharply among the three places (`s2` 0.05), so shadows swing more.
- **Victorian.** Open front (`open_front`: flames climb the front log's face) at `FACE_GAS` 0.3, on PC22's 0.8 box.
  The laptop's own shrinks (0.7 or 0.6 box, gas 0.8 or 0.65, face gas 0.5) each put it out at 40-50 min.
- **FPS badge.** The details panel has a big one-line mode, top right: `hud: "fps"` on the session, or the FPS
  tick on the scene settings page.

**Gate results for the merge (680e403e):** all ten runs passed never out, never a blaze, flames standing and no sag
in height. On flame area (weakest 20 minutes at least half the median, gated since) three failed: hearth seed 2
0.15, great hall seed 2 0.41, Victorian seed 1 0.49. Each sagged while waiting for a log.

**Not yet gated or seen live: f9d16f07**, the last commit. The shadows move with the flames (the three light
places are low left, high middle, low right, shared by the flames' height and lean, in `lf_chain`), and logs go on
earlier (`F_ADD_AT` 0.65; a sagging fire gets its log under 0.7 of its wood) for those three sags. Run the gate on
it before it goes on a screen; if the tending part fails, that is the place to work. A partial run finished after the hand-back:
the tending alone (before the shadows were added) passed two of the three sagging burns, hearth seed 2 (lowest
window 0.72 of median, was 0.15) and Victorian seed 1; great hall seed 2 was stopped before it ran. The full gate
on f9d16f07 is still owed.

**Still open from the owner, 22 Dec, on the laptop:**
- "texture/bump map for the bricks needs to be much higher res".
- The Victorian: "still a bit too large", and "no flames licking the front of the logs" (the open front at 0.3
  is all that holds; more put it out).
- Wind towards the viewer reads only as calm ("not essential for now").
- The palace's new light was seen as stills only.

## PC22, 22 Dec, morning: after the owner's first look on the TVs

The owner entered Fireside on north and south at 07:58 (the first time on finsbury), both on the Victorian grate,
and said: "Victorian fire still somewhat too large"; "All scenes overlit now -- fire should be the source of light,
but needs to responsive to actual flames"; "Starting log state should be semi-random, no? otherwise if two screens
are showing fires they start out looking basically identical which is synthetic"; "the brick backdrop to the hearth
fire actually looks less convincing than the old one did ... the bricks aren't very convincing so need better
texturing/bump maps/rendering". All four are in this build. Where this section and the night's below disagree, this
one is right.

- **Light.** The night's lift (`SURR_*`, `lf_meter`) brought every surround to nearly the same brightness whatever
  the fire did (`SURR_FOLLOW` 0.75: a fire half as bright dimmed its room by a fifth) and flattened the fall-off
  from the fire (up to 16 times on what was dim). Now `SURR_TYPICAL` 0.009, `SURR_FOLLOW` 0.42, `SURR_LIFT_MAX` 6,
  `SURR_LIFT_START` 1.3, `SURR_ADAPT_S` 20: the lift settles at 1.1 to 1.5 on a hearth and 2.6 on a small grate
  fire, the room falls away from the fire, and it brightens and dims with the flames. With no lift at all a small
  fire's room is black, which the owner refused on 22 Dec ("the bricks would almost always be visible when a real
  flame was showing"): do not take it to 1.
- **A new lay every time** (`seed` is now -1 by default: drawn at each setup, so two screens never match;
  a number gives that fire again, and the tools here pass one). `build_pile` varies each log's thickness and length,
  turns and shifts it (those lying on others more than those in the bed, those in a basket less than those on an
  open hearth), `LAY_VARY`; `first_fuel` varies how burnt each log starts and where the fire's heart is.
- **The Victorian is smaller**: its gas box is 0.8 of the hearth's (`"fire": {"scale": 0.8}`). Flames about 0.13 m
  over the logs (0.17 before), 0.21 m at most as laid (0.31, the top of its arch). What did not work is written
  where the number is: less gas starves it inside five minutes; more air to the gas shortens the flames, cools the
  wood and puts it out; a 0.7 box sags to nothing for a window on two lays in three; six places for logs in place
  of eight starves it. This fire has a high state and a low one and little between.
- **Brick** has its own function in the pre-pass (`fp_brick`: the hearth's wall and floor, the firebrick, the
  palace's chamber): each brick its own size, tone and face, worn and chipped arrises, mortar set back and coloured
  only where mortar is, joints shaded from where the flames are, soot in a fan rising behind the fire. No cost a
  frame; the pre-pass is within 5 %. Close to, faces are lumpy more than gritty (the pre-pass is about a pixel a
  millimetre), and how the relief moves with the flames was judged from stills only.

**Tested, 22 Dec 10:30.** 4 h at 60x on two lays of each fireplace: great hall 8 of 8 and 8; palace 8 and 8 (it was
7, and the dark stack with one flame at its end did not show in either); hearth 8 and 7 (seven pieces on at once);
bonfire 7 and 7 (pieces, as before). The Victorian on four lays: 8, 8, 6, 6; it never went out (lowest window
0.07 m over the logs), and one lay still swelled to 0.23 m for 40 minutes with seven pieces in the basket.
Real pipeline on devtest, P4000, 4K: 60 fps on all five, render 9.1 to 9.8 ms median. `fxtest` ok.

**Still wrong** is the night's list below, less its first item's palace half; and the Victorian's swell above.

## PC22, 21-22 Dec: what was done, how it was tested, what is still wrong

The owner's bar, 22 Dec: "generally it's not terrible. it just needs a lot of finessing for verisimilitude. the test
is whether someone looks at it and has to wonder whether it's a film of fire or generated". And for the night's
work: "soak test each of the fires properly ... a working version that you think meets the test of quality control
and consistency (variation but which is broadly in equilibrium overtime)".

**Where it runs.** devtest (the P4000, GPU 1) plays `log-fire` at `hevc-2160p60`; its `stream_switches.json` entry
is now 60 fps. Settings page: `http://<room>:8700/renderer/static/scene-settings.html?screen=devtest`.
North and south are untouched and still at 30 fps: whether Fireside asks for 60 there is the owner's to decide.

**What changed in the fire** (all in `log_fire.py` unless said; each line is something the owner asked for on
devtest):

- *A hand lays a new log* (`logpile.py`: carried in, lowered, let go where it will rest; 29 pile tests). It no
  longer falls from above or rolls off. A moving log redraws only itself; the rest of the picture is re-traced
  behind in tiles and swapped, so no box shows round a log (it did at high burn speed).
- *Burn speed* (`burn_speed`, Fire group on the settings page): the fuel's clock only. For testing.
- *Flames come from the logs.* Undersides let the gas out, the bed mostly heats (`F_BEDGAS` 0.3), a sheet takes a
  log's gas by how squarely it cuts its bark, no sheet stands in front of a log's near face, and a stack of logs on
  bars flames over its top log, not only at its two ends.
- *Each fireplace's fire is the size its fuel gives* (`lf_bark`, `bark_gain`, the breadth rule `F_KBETA`): the
  Victorian's flames stand about 0.15 to 0.2 m over its logs, the hearth's 0.2, the great hall's 0.3, the
  bonfire's 0.35 with one central column (the plume's warmth is carried with its smoke, `air.plume`).
- *How logs burn away*: char, necking, breaking, the bed taking what falls (wood conserved to 0.06 %).
- *Tending* (`_fuel_tick`): a log goes on when the logs' bulk has room and the wood is burning down; never more
  than two logs high on bars; a slow governor on how fast the wood gives its gas lifts a fire that sags (0.9 to
  2.5, never holds a fire down); the bed is raked together (`_kindle`, over 20 s of fuel) when a log goes on and
  when the flames sag. Before this, three of the five fireplaces went out within two hours.
- *Look*: less and deeper blue, flicker 1.4 at speed 35 (the owner's figures), coals and charred bark redone,
  surrounds with relief, materials and reflections, the wall beside the fire kept legible while there is flame
  (`lf_meter`, `SURR_*`).
- *Frame time* (the P4000 is about four times slower than the 4060 on these kernels): the pre-pass runs one thread
  a sample, re-trace work is capped per frame, physics steps down 240, 180, 120, 60 a second by itself
  (`_fit_hz`), and the bonfire's kernels are built in the background at start (a fireplace switch used to compile
  them inside one frame and the guard killed the session).

**How it was tested.**

- `stream_service/tools/fire/long_burn.py` burns a fireplace for hours of fuel in minutes (the fuel's clock run
  fast, the picture small) and checks eight things per 20-minute window: never out, never a blaze, no drift, flames
  stand, never black, not stuffed, not starved, not crowded. `python -m stream_service.tools.fire.long_burn
  --styles hearth,victorian --hours 4 --speed 60 --stills <dir>`; `LF_SRC=<file>` tests a copy. **The same file
  gives different tables run to run** (the pile is a process of its own): one table is one sample.
- Final build, 4 h at 60x, defaults, 22 Dec 05:20: hearth 8 of 8; great hall 8 of 8; Victorian 7 (drifts up, 0.12
  to 0.20 m; flames stand in at least 85 % of every window); bonfire 7 (ends with 8 pieces: broken parts, not
  logs); palace 7 (flames stand in 75 % of its weakest window).
- Real time on the P4000 at 4K, 3 to 4 minutes a fireplace: at 60 fps for 100 % of samples on the hearth and
  palace, 97 % Victorian and bonfire, 89 % great hall (render 9.1 to 9.9 ms median); no session lost. On the 4060
  the same frames take 3.8 to 4.6 ms.
- The renderer's crash check (`fxtest`) says ok on all five; switching fireplace while it plays runs on.

**Still wrong, in the order the owner would notice.**

1. **The palace after about 90 minutes** is a stack of dark logs with one flame at its end. It never goes out, and
   it does not convince. The Victorian's first 50 minutes are small (it is alight throughout).
2. **Shadows do not move with the flames** (owner, 22 Dec: "it shouldn't be a constant fluctuating glow, but a
   moving one"). One attempt was measured to move nothing and was dropped. Not done.
3. **Smoke is soft, not particulate** (owner: "a bit blurry rather than really ... smoky"). It lives on 4 mm
   cells, 10 px at 4K. Two attempts (speckle, sharpening) looked worse and were dropped. Not done.
4. Gaps between stacked logs do not vent: a lain-on log's gas comes out over the log above. The great hall's flame
   base can read as a straight bright line along its top log.
5. At a small Fire size (the owner's sliders of 21 Dec had it at 0.095, set when the Victorian was far too big)
   the hearth, Victorian and bonfire sag for a window in a 4 h burn. The defaults are what was tuned.
6. The first cue after `log_fire.py` changes compiles its kernels (about 80 s a size on the P4000), which is over
   the renderer's 30 s prepare limit: the session fails to prepare about three times and then starts. To avoid it,
   render one frame of each fireplace on each GPU first (any tool here that sets the scene up at 4K does it).
7. A single late frame still halves the rate for 3 s a few times in ten minutes (the renderer's own rule,
   `layers._adapt_rate`, left alone).

**Found on the way:** the nightly `stream_service/tools/calibrate.py` (cron, 02:00 to 06:00) killed and restarted
its two workers every 5 s all night whenever a GPU was busy: a waiting worker never touched the file its watchdog
reads. Each restart built a 4K context on a live TV's GPU. Fixed (the worker touches the file at start and each
time it waits); it was the cause of most 30 fps spells measured after 02:00.

**Fireside on finsbury** is as the laptop left it below: never entered here, its Sonos volume and lamp level
unchecked in the room.

## What it is

A renderer scene, `log-fire`, and a room mode, **Fireside**, that shows that one scene and nothing else of a show.
The owner's aim, in his words: "we want to make something here which a casual viewer would confuse for a video";
real fire, not filmed fire ("not sure we _want_ fire to look it's been filmed"); "real fire does flicker but it ALSO
wisps a _bit_, and then over the medium term it follows the contours of the fuel state -- so fuel physics matters";
"if we get the fuel physics right, then we can easily offer user a RANGE of fire types e.g. castle, bonfire, palace,
cosy Victorian"; "60fps is important here; and gpu should be able to cope just fine". For the room: the fire's sound
on the room's Sonos, and "lamps shouldn't flicker. they should be off or low / warm. the point isn't to simulate
fire on the lamps, but just to provide ambience (or nothing)".

The fire is simulated, not drawn: gas burning over a pile of logs, at real scale and real speed. The scene file's
own opening comment gives the method and its sources (Nguyen, Fedkiw & Jensen 2002; NVIDIA FlameWorks; Pirk et al.
2017 for wood). In short:

- **Gas:** five vertical sheets through the pile (`NL`, `ZL`), each a 2D simulation (velocity 256x192, fuel / air /
  temperature / soot 512x384), coupled to their neighbours so the fire burns as one body. 240 physics steps a
  second. Fuel comes off the logs where each sheet cuts them.
- **Fuel:** each log has a surface map (moisture, char, heat); it dries, gives off gas, chars, glows, thins, breaks
  in two and crumbles into an ember bed. How the logs lie changes how they burn (measured: the same four logs 20 cm
  apart, 3 cm apart, stacked gave flame tops of 0.40, 0.46, 0.65 m). A new log is laid when the fire runs low.
- **The pile:** rigid bodies in numpy, in a process of its own (`stream_service/plugins/_lib/logpile.py`, started
  by the scene as `logpile.py --serve`, one per playing fire, closed with it; `SM_PILE_INPROC=1` keeps it
  in-process). Logs rest on each other, on the hearth, on a fireplace's planes, and on fixed round bars.
- **Picture:** a ray-traced pre-pass of the fireplace and pile (re-traced in bands when the pile moves), black-body
  colour, a display transform with inset primaries (so bright yellow does not look clipped), sparks, smoke only
  from gas that leaves unburnt, heat haze.
- **Fireplaces:** `style` is one of `hearth` (default, brick), `great_hall`, `victorian`, `palace`, `bonfire`
  (table `FIREPLACES`). Presets: `log-fire`, `log-fire-great-hall`, `log-fire-victorian`, `log-fire-palace`,
  `log-fire-bonfire` (none of them offered to the art director).

## What is in this commit

| Path | What |
|---|---|
| `stream_service/plugins/sources/log_fire.py`, `log_fire.presets.yaml` | the scene and its presets |
| `stream_service/plugins/_lib/logpile.py`, `stream_service/tests/test_logpile.py` | the pile and its tests (28 pass) |
| `stream_service/static/scene-settings.html` | a settings page for whatever scene a screen is playing: `http://<room>:8700/renderer/static/scene-settings.html?screen=<screen>`. Sliders in two groups (Fire, Picture), calibration folded away, a Fireplace drop-down. It PATCHes the screen's live params through room_service |
| `stream_service/tools/fire/` | the development tools (below) |
| `smsound/fire.py`, `room_service/audio_files.py`, `tests/unit/test_room_audio_files.py` | the fire's sound. Replaced on PC22 on 21 Dec: see "The sound" below |
| `room_service/roomstate/schema.py`, `src/pages/Room/modeIcons.ts` | a `flame` icon for a mode's tile |
| `deployments/laptop/room/modes.json`, `deployments/laptop/live/stream_switches.json` | the laptop's Fireside mode; its one screen at 60 fps |
| `deployments/finsbury/room/modes.json` | a Fireside mode for finsbury, **written on the laptop from finsbury's files in git and never loaded on PC22** |
| `stream_service/guard.py`, `stream_service/sessions.py`, `stream_service/tests/test_gpu_guard.py` | two changes to the renderer itself (below). These are in the stream_service owner's area (docs/AV_PROGRAMME.md §11); that session was not on the laptop to tell, so tell it |

The two renderer changes, both after the fire was replaced on screen by another scene while the room was in Fireside
(the owner: "should never happen"):

- `guard.py`: a frame that reads longer than 30 s (`ASLEEP_MS`) is a machine that slept, not a GPU hang, and no
  longer trips the guard. (The laptop hibernated for 15 minutes; one frame read 883 s.)
- `sessions.py` `_recover`: when the art director is off for the session (a mode holding one scene), a scene that
  failed or ran slow is cued again itself, at most three times a minute, in place of a "safe" scene.

## To make it live on PC22

Pull, `python -m smconfig check`, restart room and stream (`scripts/ctl`; tell the other sessions first), and deploy
the frontend for the icon (`git status src/`, then `scripts/deploy-frontend`). No new server, port or Spectre card.

Then finsbury's mode is yours to make right. What is known about the one in git:

- It was never entered on PC22. Its lamp level (Hue 12, 500 mirek), its Sonos volume (22) and its screens were
  chosen on the laptop without the room; the Sonos volume is a guess.
- It names no stream profile. The fire has only been watched at `hevc-2160p60`, on one screen.
- finsbury's `stream_switches.json` holds its screens at 30 fps. The owner judges the fire at 60.
- Two TVs are two fires, each with its own simulation and pile process. The cost on PC22's cards is unmeasured.
  On the laptop's GPU (RTX PRO 1000, 8 GB) a 4K60 fire took about 0.9 ms + 1.15 ms a sheet per frame (five
  sheets: 6.4 ms in a bench, 4.2 to 4.8 ms live), about 1.7 GB of GPU memory.
- (Done 21 Dec: the Sonos URI written out is gone; Fireside's sound is the `ambience.fire` row. See "The sound".)

## Unfinished, and seen broken

1. **Changing the fireplace while it plays can leave the screen black** (owner, 19:09: "faded out...no fade in!").
   Not fixed. What happened, from the logs and the code:
   - On a change of `style` the scene fades its own output to black, then calls `setup()` again inside that one
     `render()` call. That frame took 3265 ms. The guard stops a scene whose single frame reaches 3000 ms
     (`HANG_MS`; the "budget 25 ms" in its log line is only reported). An earlier change took 1319 ms in one frame
     and passed.
   - `_recover` started at once and cued `log-fire` again; the new fire's `setup()` (in `prepare`, off the render
     thread) took 38 s because the laptop's GPU had just dropped to 180 MHz (item 7). The screen was black
     meanwhile.
   - It came back as `hearth`. A params-only PATCH goes to the playing scene and to `scene_spec`, never to
     `current_spec`, and `_recover` cues from `current_spec`; the cue then overwrites `scene_spec`, so every
     live-patched setting is rolled back, not only the fireplace. room_service still holds the fireplace asked for,
     so what it wants and what is on screen disagree, and nothing sends the params again.
   - `_recover` quarantines the scene from the art director for 10 minutes before it looks at whether the session
     is held on one scene, and each late spell adds to `log-fire`'s score in `late_scenes.json`.
   - A PATCH that carries `"scene"` already builds its new instance off the render thread and brings it in with a
     transition (`sessions.py`, `_make_scene`); a params-only PATCH, which is what the settings page sends, does
     not.
   - The fade itself (`FADE_OUT_S`, `FADE_IN_S`, `self.fade`) works in a test with no guard. It counts `dt` capped
     at 0.05 s, so it runs slow when the scene is held to every fourth frame or worse.
   - Read in `logpile.py`, not run: `PileProc._send` treats a full pipe as an exception that a raw non-blocking
     write does not raise, so a command sent to a child that is not reading would be lost without notice. A
     blocking `settle` is at most about 2 s; laying the pile is five of them.
2. **The palace chimneypiece and the light under raised grates were merged minutes before this commit** and are
   checked only as far as the last paragraph of this section says. The owner asked for the palace as "a grand marble or finely
   carved stone surround with lots of nice columnar detailing", and, of raised fires: "why is there no light
   downwards in Victorian etc. fireplace?", "there is obviously a grille under the fire in cases of raised beds, so
   the light should be through slatted metal". He has not seen either. Its author's own notes on it: the
   entablature's proportions, the 24 flutes and the grate bars' sizes are from memory; `room.hearth_bounce` (30) was
   set by eye; bands of light under the bars only show within a few millimetres of the bars as coded, so the hearth
   gets an even glow; the pre-pass now tests up to 54 pieces a ray for the palace and its cost is unmeasured.
3. **The great hall's logs rest on an invisible flat shelf** at the fire-dogs' height (`dogs.top`, 0.12 m). The pile
   can now hold logs on fixed bars and let short pieces fall between them (`Pile(bars=...)`, four tests), but the
   great hall does not use it yet.
4. **Frame cost since the fireplaces went in is not known.** Live readings went from 4.2 ms to about 7 ms, taken
   while other renders shared the GPU.
5. **A burning log thins evenly along its length**; it does not neck where it burns. A piece that is spent sinks
   into the bed over 1.6 s (`CRUMBLE_S`).
6. The fire is the same size in every fireplace, so the great hall's looks small for its opening. Flames and smoke
   do not know about a fireplace's cheeks, canopy or bars. A new log arrives straight down with nothing carrying
   it (the owner: an animation "if needed later"). Heat between logs reaches 4 cm; the ember bed's reaches further
   (`F_BEDR`). The `embers` setting does nothing in the two grates. A thin blue line can show along log edges.
   Log edges are stepped at less than full render scale. (HDR: done 27 Dec, `plugins/_lib/own_hdr.py`. `lf_comp`
   also writes how much more light each pixel has past white, and the scene encodes its own Main10 PQ stream, which the
   renderer sends on as it does the aquarium's. A card without the time sends every second picture and tries again
   after 5 s. SDR while anything lies over the fire. A change to `own_hdr.py` needs `scripts/ctl restart stream`.)
7. Laptop timings after 19:09:31 on 21 Dec are worthless: from then its GPU was under the laptop's own power cap
   (12 to 20 W, 180 to 500 MHz; 50 W and 2700 MHz before), with its battery at 9%. That is the laptop, not the
   fire: the fire then alternated between 10 ms a render and 300 to 480 ms, and the renderer between 30 and
   7.5 fps.

**What was checked on the file as committed** (laptop, stream stopped, 1280x720, under that power cap): each of
the five fireplaces sets up and renders 6 s; the brick hearth's picture at 6 s is the same in every pixel as before
the palace and grate work went in; the renderer's crash check (`fxtest`) says ok for the hearth and the palace (for the palace it reports `crackle`, `embers` and `haze` as changing nothing in its short window). Not run on it: changing fireplace while it plays, the
long burn, 4K, the cost of the palace's pre-pass, and the checks its author wrote but never ran. The pile's tests
and the guard's and the session's pass (28, 29, 19).

## How it was developed (it cost time to learn)

- **Never edit `log_fire.py` in place while it plays.** The renderer reloads a changed plug-in file and the playing
  fire breaks. Edit a copy, test the copy (`LF_SRC=<copy>` with the tools below), then copy it over, restart
  stream, wait about 9 s, re-enter the mode.
- **Stop the live stream before timing anything** (owner: "pause the live test if you're trying to do benchmarking
  otherwise you're competing with yourself"). Numbers taken with it running were up to twice out and reversed
  comparisons. Test renders on the same GPU also make the live fire stutter: one stalled it 400 ms a time.
- The renderer drops a scene to every second frame when it measures over 11.7 ms a render at 60, and brings it back
  only under 9.3 ms for 3 s (`layers.py` `_adapt_rate`). The fire caps a held render at one frame's physics steps
  so that it can come back.
- The owner judges it live, at 4K and 60 fps, in full screen. He said of the settings page: "there are now SO many
  sliders it feels dangerously parameterised"; it shows two short groups since.
- The crash check: `FX_GPU=0 python -m stream_service.tools.fxtest stream_service.plugins.sources.log_fire:LogFire
  --name log_fire --size 1280x720` (look for `"ok": true`). pytest is in `.venv`, not the stream venv.

Tools, in `stream_service/tools/fire/` (run from the repo root with the stream venv's Python; each takes `LF_SRC` to
load a copy of the scene; output under `/tmp/log_fire_dev/` unless `--out`):

- `render.py`: stills (`--t 6,9`), a video (`--video 13`), a bench (`--bench`), at `--size` and `--fps`, with
  `--preset '{"style": "palace"}'`, `--set NAME=v` for a `TUNE` constant, `--mod NAME=v` for a module constant.
- `measure.py <video ...>`: the flicker measures below, on any fire video, real or rendered (needs scipy: `.venv`).
- `diag.py`: the gas itself over 40 s (ribbing in the velocity, air speed, sideways drift, detached tips).
- `kernels.py`: time per kernel.
- `switch_test.py <out> <styles,comma> <burn> <frames>`: change fireplace on a running scene, add a log in each.
- `style_cost.py <styles...>`: how often the pile is awake and the picture is re-traced.
- `pile_burn.py`: a long burn at many times real speed, with stills.

## The owner's reference, and the measures

https://www.youtube.com/watch?v=1ieNfIk3Ruo (a real fire, 12 hours, 25 fps). The owner: "if you sample a number of
bits of that video you get a sense for different plausible expressions and configurations". Six 12 s pieces were
taken (at 600, 5400, 10800, 18000, 28800 and 39600 s); they are not in git.

| Measure (480x270 grey, flickering pixels only) | Real, six pieces | First simulation | Now (five sheets) |
|---|---|---|---|
| picture correlation, one frame apart (at 25 fps) | 0.19 to 0.25 | 0.67 | 0.69 |
| two frames apart | 0.06 to 0.18 | 0.47 | 0.59 |
| share of flicker above 5 Hz | 0.48 to 0.53 | 0.23 | 0.31 |
| flame-top step per frame, of its height | 0.10 to 0.15 | 0.04 | 0.075 |
| frames with a detached piece above | 0.21 to 0.73 | 0.05 | 0.44 |

The simulation sits well on the calm side of the footage on purpose: a version pushed towards the footage's numbers
was, to the owner, "MUCH too jittery ... frenetic and not connected to the fuel", and he asked for it to be wound
back; later, "I'd up the flickeriness a bit too", and "the top flickery parts should be more flickery". The numbers
are a check on a change, not a target; he decides by looking.

What he has said of the picture, in order, on 21 Dec: the first version "silky / wispy / liquidy"; ribbing in the
flames "distracting"; waves "like someone is wafting air" ("in a hearth, quite unlikely"; a drafty room gives "some
mild, usually self-damping wave"); colours "too homogenous"; "fire never has blocks of colour"; smoke "only when
flames die back a bit" ("particulate smoke is a function of incomplete combustion"); more white where flames
overlap, and tongues that "connect up (a bit) at the top"; yellow that "looks like we're just clipping the colour
gamut"; then, of the version that vents from spots at 4K60: "this is now the first time it actually begins to look
a bit like real fire". After that: "logs are floating in the air" (the rigid-body pile), fuel that reduces "in a
weird sudden clumsy way" (breaking and crumbling), fireplaces, and a fade between them.

## The sound (PC22, 21 Dec)

The owner, of the rule-made fire: "the sound effects are SHIT -- they sound nothing like a house fire"; "a
synthesised sfx is fine ONLY IF it's actually GOOD"; "do some research and ensure that it is ACTUALLY GOOD"; "if we
use a looping sample (a) it needs to fit for the accoustics of the room & fire type selected and (b) it needs to
modulate (within appropriate parmeters) for the scale of the fire shown"; and of where it plays: "it should use the
existing general purpose mechanism".

**Research.** Fire is among the hardest sounds to synthesise: listening tests find the crackle's artefacts are what
gives a synthetic fire away (Moffat & Reiss, "Perceptual Evaluation of Synthesized Sound Effects", ACM TAP 2018;
"Sound texture synthesis using RI spectrograms", arXiv 1910.09497). So the fire is now recorded fires, mixed live.

**Measured** (python, 21 Dec: level per 10 s, 50 ms noise floor, band shares, mains hum over its neighbours,
crackles = 1 ms bursts above 2 kHz 12 dB over their 200 ms median):

| | crackles/s | <150 Hz | 150-1k | 1-5k | >5k | hum | 10 s level spread | verdict |
|---|---|---|---|---|---|---|---|---|
| the rule-made fire (v1) | 0.33 | 56 % | 13 % | 15 % | 15 % | 1 dB | ±3 dB | a rumble with the odd pop |
| BBC 07059050 "Open fire burning" | 15.4 | 20 % | 28 % | 31 % | 21 % | 6 dB (50 Hz) | ±1.5 dB | **chosen: the crackle** |
| BBC 07046142 "Roaring wood fire - close" | 9.0 | 54 % | 37 % | 2 % | 5 % | 3 dB | ±1 dB (settled) | **chosen: the roar** |
| BBC 07025148 "Roaring wood fire" | 7.8 | 57 % | 37 % | 2 % | 4 % | 3 dB | ±1 dB | a bonfire's roar |
| BBC NHU05008080 "small fire, loud cracks" | 10.9 | 42 % | 39 % | 15 % | 4 % | 2 dB | ±0.5 dB | good; spare |
| BBC 07044053 "Wood fire, inside stove" | 3.9 | 2 % | 6 % | 24 % | 67 % | 4 dB | ±3 dB | -54 dBFS: mostly tape hiss |
| BBC 07059049 / 07002052 "match struck, fire lit" | 10 | 1 % | 25 % | 58 % | 16 % | 14.5 dB | ±4 dB | hum, a match |
| BBC NHU05002102 "fast burning fire" | 7.2 | 3 % | 6 % | 29 % | 60 % | 1 dB | ±5 dB | hissy, outdoors |

The new fire, 600 s rendered at the hearth's defaults: 14.7 crackles/s, bands 21/28/31/21 %, hum 3.7 dB, level
within ±1.5 dB a 10 s block; a join's 5 ms level step (median 2.5 dB) is smaller than the fire's own (2.9 dB), so the
joins can't be found in the signal. Size 0.15 -> 1.0 moves it -36 -> -21 dBFS; at full size with Sparks up its pops
touch the limiter's knee in under 0.1 % of samples. It costs 2-4 % of a core per listener.

**What is where (22 Dec: the sound is made by the scene).** The owner heard the fire on devtest with art on the
screen ("something weird about the architecture if it's even conceivably possible for it to play sound independently
of the scene"; "the sound is originally generated as a function of what is playing, notwithstanding where it gets
emitted ... like karaoke ... it must be TIED to the scene control"). The first build had the `ambience.fire` row
switch the sound on, with nothing tying it to a fire. Now:
- `room_service/scene_sound.py`: screen control makes a scene's sound. One per session it has live on a screen
  showing `log-fire`, found from screen control's own change signal and the renderer's session events, following
  that session's fire (style, fire_size, Sparks, and `scene_state` power and flare, which the scene publishes) once
  a second while the sound exists. `/audio/scene/<session>.wav` answers 404 without one and ends with it.
- `room_service/adapters/ambience.py`: the `ambience.fire` row says only where a fire is heard: `"screen"` (the
  default: the screen showing it), a Sonos or a named screen, or `"off"`. It can place a sound and never make one.
- `smsound/fire.py`: the recordings (fetched from the BBC once into the render cache), passages joined between
  crackles, the fireplaces' rooms as stereo reverbs, the mix following FireState.
- `src/pages/DisplayPage/AmbienceSound.tsx`: a screen's page playing it, only while that page is live.
- Fireside's row: `"ambience.fire": {"set": {"output": "sonos:drawing-room", "volume": 22}}`.

**Heard on devtest (21 Dec):** "bit too crackly for the fire depicted" (the crackle band now -6 dB); "sound vastly
too large for e.g. victorian", "bonfire should roar (a bit) more": the sound now scales with each fireplace's own
fuel (its lay's bark area against the hearth's: Victorian 0.55, palace 1.14, bonfire 1.92, great hall 2.4) x
fire_size x live power. At default size, against the hearth: Victorian -8.7 dB with its rumble (< 250 Hz) much lower
and no roar; bonfire +3.9 dB, roar 0.40 (from 0.27); great hall +7.5 dB, full roar. Still reasoned, not yet tuned by
ear: the per-fireplace rooms (STYLES). The Sonos volume 22 was set for
the old fire (median -30 dBFS); the new one sits at -32 dBFS at size 0.5.

**Heard on devtest (22 Dec):** "FAR FAR FAR too much crackling", "NOT ENOUGH gentle roaring". The open fire's pops
are now lifted out of its recording into stems of their own: one in ten plays, the rest 30 dB down (the scene's
Sparks brings them back); the roar is always there (its boom under 150 Hz and its own crackles turned down), growing
with the fire. At the hearth's default size: pops 14 dB over the fire's level 7.1/s -> 1.5/s, the band over 1 kHz
32 % -> 14 % of the sound, 250 Hz-1 kHz 16 % -> 26 %, the same level. Not yet heard by the owner as built (he was
given before/after clips).

