# Jellyfish: the job's note

Session: "Next aquarium scene style picker". Started 23 Dec 2026.

**The owner's brief, 23 Dec, evening:** "the most compelling jelly tank I've ever seen was I think at the Boston Aquarium. It was quite dark, with some black light (I think) and phosphorescent jellyfish
were moving within it, along with tiny particles (because of the uv). it was arresting. That is the sort of thing we want I think. The models and the deformations and the fluency of the movements (and then the
swarming/schooling) is what makes this compelling NOT any sort of backdrop etc." And: "you'll need to do real research into the jellyfish mesh for this to work. There is lots of prior art I'm sure. We should use it."

This replaces the lit blue tank of `research_notes/Aquarium views/jellies.md` and the changing lamps; that note's biology and engine facts still hold.

**Pictures (23 Dec, 21:45).** The owner sent one ("one poss. visual reference. find others"): about fifteen moon jellies in blue-violet light on near-black, at every angle, some face-on; four bright rings, fine lines
running out to a bright rim, a hair-like fringe, dim blue ghosts further back, small specks. A board of twelve is at `C:\Users\Greg\Pictures\jelly-references.jpg`; the pictures stay out of git.
- **Boston, very likely found:** the New England Aquarium shows crystal jellies (*Aequorea*) under black light: faint violet bodies, a vivid green ring of dots at the rim, near-black water (2 and 3 on the board).
  https://www.neaq.org/illumination-under-the-ocean-understanding-bioluminescence-and-biofluorescence/ and https://www.neaq.org/jelly-culturing-at-the-aquarium/
- Others on the board:
  - 4: "Jellyfish's blues", Céline DILIS, BY-NC-SA: https://www.flickr.com/photos/130985743@N06/22526758218
  - 7: "Neon Blue Jellyfish", trindade.joao, BY: https://www.flickr.com/photos/11091003@N02/4765269237
  - 8: "Jellyfish!", Sam Howzit, BY: https://www.flickr.com/photos/12508217@N08/4806542941
  - 9: "Crystal jelly - Aequorea victoria", CorruptKitten, BY-SA: https://www.flickr.com/photos/88025588@N00/2112559044
  - 11: "Green fluorescent jellyfish @ Georgia Aquarium", Lars Juhl Jensen, BY: https://www.flickr.com/photos/24302237@N06/6371309903
  - 12: https://www.pakutaso.com/en/20160105021post-6655.html
- **The owner on them:** "the visual references are good. we could allow uv source to shift gradually (like it does with other live art scenes) to vary the colours we see. What's important is that any colour
  changes etc. don't distract from the real art which is watching the jellyfish deform fluently at high resolution."
  So: the light's colour drifts too slowly to be noticed happening, never a feature of its own; and pixels go to the animals. An unlit, dark scene needs none of the reef's lighting, so aim for full 4K inside the engine, not the reef's half.
- **Proposed, for the owner to judge:** moon jellies as the heroes (1, 4, 5), with crystal jellies and their green rims among them (2, 9).

**What follows from it**
- Glow adds up along the line of sight, whichever bell is in front. So the bells can be drawn additively, with no sorting: the old note's biggest engine risk goes.
- The effort goes into the mesh, the deformation, the trailing parts, the group and the particles that show the water moving. No tank, panel or lamps in view.

## The look, beside the owner's picture (1 Jan)

The owner sent one picture (`C:\Users\Greg\sm-aquarium\review\jelly-target.png`; his, never in git) and said: "compare this image with the version we are
rendering. needs a LOT of work to improve what we have", and "there must be good prior art for this too we can learn from". First pass: materials, shaders and
a finer mesh on today's points. **Built in the build project, not published, not committed** (since then: live from 17:52, committed as 3c719c266). The world, the scene file, `glow.py` and the exhibit record
are untouched, so nothing is staged under `wip/jellies/next/`. The three notes it was built from: `research_notes/Aquarium views/jellies-render-prior-art.md`
(its "Take these" list), `research_notes/Aquarium views/jellies-anatomy-look.md`, `aquarium/handover/wip/jellies/look2-diagnosis.md`.

**What changed, and whose method it is**
- **Light adds up as depth and is mapped once** (prior art, Take 1: NVIDIA's thick volumes 2003, Pelagic's tissue material). Every sheet returns depth times
  colour; `jellies_grade.hlsl` maps the sum with `1 - exp(-1.25 v)` a channel and nothing else. The pull to white from 0.55 is gone from the grade (the specks do
  it themselves now, `jellies_speck_light.hlsl`, so they look as on 27 Dec). Sheets that pile up and animals that overlap get paler, never flat white.
- **Colour** (Take 3): the lamp's hue, made pale by a power: `pow(lamp, Pale.x)` for gel, `Pale.y` for tissue, `Warm.rgb * pow(lamp, Pale.z)` for the gonads
  (peach). It still follows the lamp's drift (`glow.py` as it is); violet and blue-green ends were drawn and both stay pale with a cast.
- **Bell**: noises out of the fills; the skin is `0.042 / sqrt(cos^2 + 0.005)`, so the silhouette is the bright part; the gel is the two-sheet distance as before.
- **Gonads** (Take 4): four horseshoes by exact arc distance with a one-pixel edge and a tube's profile. **Canals**: four ranks of box-filtered lines (16, 16,
  32, 64: about 106 ends at the margin), fading to their mean where crowded; a band at the margin; the margin's ribbon even.
- **Fringe** (Take 5): a new mesh part 5, a curtain on the 32 strands that carries 240 hairs as a filtered pattern in two combs, plus 48 real threads (were
  1,300 ribbons leaned into locks with a veil). Locks gone from `skirt()` in `jellies_move.hlsl`.
- **Arms** (Take 6): whole ribbons to the tip, no torn strips; mesh 200 x 14 an arm (was 72 x 10); the middle 0.72 of the world's sheet is drawn; frills in two
  sizes (17 waves, and a coarser 0.29 of that), out of the sheet only, none at the mouth; a hem line; folds show by the edge-on term. Same points, same trailing.
- **Lamp range**: what an animal gets is `pow(light, Lamp.y = 0.5)`, and the day's boost is taken as `pow(Body, Lamp.z = 0.4)` in the material (2.2 becomes 1.37).
- **Bloom** 0.13 to 0.04 (`SCENE` in `jellies_export.py`; in the level, so `--steps live` was run).
- Numbers: `LOOK` in `aquarium/tools/jellies_export.py` (new vectors `Pale`, `Warm`; `Thread`, `Arm`, `Rim`, `Lamp`, `Fold` mean new things: read the comments).
  Mesh: 36,672 / 6,432 / 1,288 triangles (was about 34,000 near), 20,611 points; no texture added.
- `jellies_shader_check`: its compile step now runs at `-HV 2018`. At 2021 it passed a loop counter that clashed with a later name, which the engine refused
  ("redefinition of 'q'"). It also takes `--body` and `--ss`.

**Three earlier rulings the new picture replaces** (the keeper should know): torn streamer arms (24 Dec) against whole frilled ribbons; "the fringe hardly
shows" against clear hairs; the day boost of 2.2, made for cobalt, now 1.37 on the animals.

**What I saw.** Processor drawings every round, then the engine itself from a private copy of the live slot (`unreal/AquariumJelliesLook`, mine; `sets/old`
and `sets/new` hold the two `Content/Aquarium/Jellies` folders, swapped in by hand between runs). Pictures in `C:\Users\Greg\sm-aquarium\renders\jellies_look\`:
`jellies_look_before_after.png` (the same moment, old and new), `jellies_look_north_live.png`, `jellies_look_south_live.png`, `jellies_look_crops_1to1.png`,
`jellies_look_beside_target.png`, `jellies_look_new_south.mp4` and `jellies_look_old_south.mp4` (14 s and 8 s of the engine, 4K, SDR). Clean stills:
`renders/unreal/jellies_look_s4/0000.png`, `jellies_look_n4/0000.png`.
- Pale clear domes with a bright edge and margin, four peach horseshoes, fine canals to the margin, separate hairs, ribbon arms with frilled edges. Overlapping
  animals keep their tones. Pixels with every channel over 0.98: 0.0007 % of the lit ones (old look, same moment: 0.41 %).
- **HDR** (read from the HDR video, PQ to nits, one frame of each): new median 33, p99 167, most 786 nits, 0.6 % of lit pixels over 200; old median 12, p99 522,
  4 % over 200. So the bodies are brighter and even, and only lines, hems and rims go high. **Not seen on a TV.**
- **Movement: consecutive frames were looked at, no video was watched.** Hairs, canals and frills sit in the same places from frame to frame; I saw no crawl.
  The mean change a lit pixel makes from one frame to the next is 2.5 times the old look's (0.0146 against 0.0058 of full scale), which crisp lines that move
  will do; whether it reads as shimmer must be judged moving on the TV. The arms ride the same points as before.

**Cost** (P4000, `private_engine`, the north TV as the service opens it: 3840 x 2160, 0.77 of the lines, HDR; old and new alternated, 20 s each after 30 s):
new 13.3 to 13.7 ms in seven runs, old 14.6 to 15.1 in five; 60 a second in all, 0 or 1 gap; card memory the same (1,026 against 1,025 MB). All the lines
(the south TV's share) on the P4000: new 16.6, 16.6, 17.1 ms (58 to 59 a second), old 18.6, 18.1 (52 to 54). **The RTX 4060 was not measured** (no jobs on
it); nothing points to it being worse.

**To publish** (the keeper): `Content/Aquarium/Jellies` of the build project, and commit the eight changed files (five shaders, `aq_jellies.py`,
`jellies_export.py`, `jellies_shader_check.py`) with this note and the contract's mesh line.

**What is left, beside the picture**
- Arms: flat grey ribbons with saw-toothed edges, not soft crimped lips with bright folds; no midrib groove or V section; they bunch into a bright tangle
  at the mouth. Next: a V-section arm mesh with a midrib, frills that flatten where the world's sheet is taut (read from the points), rounder lobes (A and B).
  If the frills still look pasted on: finer arm points from the world, 40 x 7 (C; the row grows to about 1,800, contract section 0).
- Arm length and width are the world's (1.5 to 3.25 radii, narrowing to 0.15); the picture's hang 0.67 of a bell width and are broad to the tip (D, with a
  swim check).
- Dome: an even milky fill with a bright edge, not glass with a thick clear rim band; no highlight on the skin from the lamp's side (Take 7, A). Seen side-on
  the near and far walls' canals cross into a net near the rim: the far wall needs dimming, which needs a spare interpolant (A).
- Bell shape in mid-beat has a sharp corner at the rim and is shallower than the picture's (D).
- Gonads are flat drawn bands; the picture's are frilled double loops (A). No rhopalia at the margin (A).
- Fringe: an even comb; the picture's hairs curl and vary more. Fine at life size, regular when near (A).
- `r.AntiAliasingMethod` and the day's look were not tried on a TV; the 4060's cost and HDR on a TV are not measured.

**Realism pass, stage 0 (1 Jan, 19:55): the experiments that decide, and a first step.** The owner on the first pass, live: "still doesn't look very
realistic -- too synthetic. again, MUCH more sophistication is required here". The plan is `wip/jellies/look3-plan.md`; its stage 0 now holds what each of
the six experiments said, and a dated line in every later stage they decide. **In the tree and the build project (they match); not published, not committed.**
Nothing is staged under `wip/jellies/next/`: the world, the scene file, `glow.py` and the exhibit record are untouched.
- **What changed, and why.** Three numbers of `LOOK` (`jellies_export.py`) and one switch. `Pale` 0.32, 0.10 to 0.80, 0.35: the gel and the lines take the
  lamp's hue, because the first pass was grey at every brightness (middle saturation 0.15; photographs 0.45 to 1.0, the owner's picture 0.50) and that grey,
  with the lines, is the X-ray. `Lamp.y` 0.5 to 1.0: the light falls as the lamp and the water make it fall, so the tank has a front and a back (brightest
  animal to dimmest 4.4 to 1 in the still, was 2.1). `Depth.w` 1.0 to 1.2, which keeps the brightest animal and the nearest body where they were. And the
  second pass that told an upscaler how the sheets moved is off (`materials()` in `aq_jellies.py`): the TVs smooth within each frame and never used it.
- **What I saw.** Stills of both TVs' views as the TVs smooth them, beside the first pass in five 1:1 crops and beside the owner's picture; the real engine
  with both views at 4K (south SDR, north HDR), four frames of it at 1:1, and the processor's picture at two other moments, by day, and at both ends of the
  lamp's drift. The animals are the lamp's blue where thin and near white where dense, the peach gonads stand against it, and the far ones sink into the
  dark: an animal under a lamp, not an X-ray (middle saturation 0.42). Moving, hairs, frills and rim are as steady as before. Without the velocity pass the
  still is the same to the last pixel. In HDR a body is dimmer (middle 20 nits, was 30: blue carries little brightness) and the lines hotter (over 200 nits:
  0.7 to 1.2 % of the lit pixels, was 0.3 to 0.8 %; nine tenths of it lines, the largest patch some 38 px square).
- **What still reads as drawn, beside his picture:** everything but colour and depth. The bell is one flat tint inside a wire outline, with no thickness,
  no lit side and no clear rim band; rim and canals are drawn strokes of one weight, and a far animal keeps bright lines over a faded body; gonads are
  flat peach bands with a hard edge; arms are flat ribbons with a zigzag hem; the fringe is a comb; the animals are copies of each other; everything is
  equally sharp. Colour is still set a sheet at a time, so it pales with brightness and not with density (dim third 0.45, bright tenth 0.30; the
  carrier's draft 0.53 and 0.16): stage 1's resolve does that properly and replaces these numbers.
- **Nobody has looked at:** a TV; the 4060's view or its cost; the day and the lamp's ends in Unreal (processor only). **At the blue-green end the animals
  are turquoise** (saturation 0.53) and the gonads lose their peach: the drift takes over an hour end to end, but it is now the strongest colour change in
  the scene, and it is the first thing for the owner's eye.
- **Cost, the north view on the P4000 as the service opens it** (3840 x 2160, 0.77, HDR; 20 s after 30 s; first pass and stage 0 alternated, three pairs,
  19:44 to 19:51): first pass 13.6, 13.5, 13.9 ms; stage 0 **12.3, 12.4, 12.3 ms**; 60 a second, no gaps (one in the first pass's third run), 1,025 MB.
  The 1.3 ms is the velocity pass. Pictures and the clip: `C:\Users\Greg\sm-aquarium\renders\check_jellies_r0\` (`r0_north_2560.jpg`,
  `r0_south_2560.jpg`, `north_today_vs_r0_*.png`, `target_beside_r0_*.png`, `r0_south_engine_14s_1080.mp4`).
- **To publish:** `Content/Aquarium/Jellies` of the build project (built 19:42 from the tree: `jellies_export spec`, then `jellies_still --steps materials`,
  `level,still`, `live`). For the lead, the one line a builder cannot measure: the south view's rate and the 4060's memory before and after.
- **Left:** stages 1 to 7 of the plan. Stage 1 starts from the carrier's drafts in `check_jellies_r0\drafts\` (road A: the three sums reach the grade
  unmixed, at no cost), and must mend one thing the plan did not foresee: two roll-offs in a row take the HDR highlights away.

**Realism pass, stage 1 (1 Jan, 22:10): one resolve, colour by density, the lamp in full.** The plan's stage 1, and where the pictures said otherwise I left
it (all of that is in the plan file, under stage 1, with the reason for each). **In the tree and the build project (they match); not published, not
committed.** Nothing is staged under `wip/jellies/next/`: the world, the scene file, `glow.py` and the exhibit record are untouched.
- **What changed, and why.** The sheets no longer add colour. They add three sums (`jellies_light.hlsl`: the light of gel and tissue, the depth of stuff
  in the way, the gonads' light) and `jellies_grade.hlsl` turns them into light once a pixel: a pile is as opaque as its depth says and as bright as the
  mean light in it, and its colour comes from how dense it is. Thin is the lamp's hue, dense is near white, and between them it pales as a camera's picture
  of a coloured light does: each colour by its own power, so blue goes through azure to white. (Mixed with white, as I first built it, the gel was
  lavender, a tint laid on the animal.) Dimming now acts on light alone, so a far animal's lines dim with its body. The camera's curve is straight up to a
  shoulder (two soft curves in a row left nothing for HDR: stage 0). The light falls as the lamp makes it fall (`Lamp.y` 1), with a soft ceiling on what
  one animal takes (`Lamp.w`, in `jellies_place.hlsl`) and the day's boost under that ceiling: without it the bodies right under the bar, and all the
  near ones by day, were white patches. The lamp's colour is taken half-way between as sent and stretched to full, and no purer than the scene's blue.
  The specks add light and a little depth of their own, so a glint is still paler. Numbers: `LOOK` `Hue`, `Film` (new), `Lamp.w`, `Depth.w` 0.75,
  `Warm`; `SCENE` `Speck` 0.62. `jellies_shader_check` knows the new inputs and has `--sums` (the three sums before the grade, to try its numbers on).
- **What I saw.** Stills of both TVs' views from the tree, whole beside stage 0 and in five 1:1 crops, and beside the owner's picture; the engine's own
  recording of the north view in HDR and of the south view (14 s), three frames in a row of it at 1:1; the processor's picture by day and at both ends
  of the lamp. The animals are the lamp's azure where thin, with pale limbs, white canals and rims, and blue arms that belong to the same light; a pile
  of dim animals stays blue. Middle saturation 0.63 (stage 0: 0.42; the plan asked 0.45 to 0.7); inside the nearest side-on animal it runs from 0.38 to
  0.72 (was 0.32 to 0.42): one animal now spans pale to blue. Brightest body to dimmest 10 to 1; codes as before (88/133/208/241); water black (1).
  In HDR, from the engine's recording: a body's middle 16 nits (20), the 99th hundredth 185 (205), the brightest point 565 (790), over 200 nits 0.8 % of
  the lit pixels (1.05 %), and one patch over 300 nits of 880 px, where the limbs of two overlapping domes cross under the lamp (stage 0: 470 px). Three frames in a row hold their colour where sheets
  cross; one-frame colour blips are 0.11 % of the lit pixels (stage 0: 0.05 %), all at fine pale lines over the blue.
- **Two builds I threw away, so nobody repeats them.** Paling held back fully in dim light ("a far animal blue all through"): sharp far animals became
  flat blue discs, worse than stage 0. And exposure judged by luminance: the TVs' HDR pass opens a pixel by its BRIGHTEST colour (`SMHdr.usf`), a blue
  body's blue runs far ahead of its luminance, and whole dome limbs stood at 350 nits in the recording. The rule and a script that reckons it from a
  still are in the plan, section 2.
- **What still reads as drawn, beside his picture:** nearly everything the later stages are for. The dome is an even blue film inside an outline: no
  thickness, no clear band, no lit side (most of its depth is the two skins, not the gel). Canals and rim are scribed lines of one weight. Gonads are
  flat rings with a hard edge, cream on a bright animal and brown on a dim one, less peach than in stage 0. Arms are flat ribbons with a zigzag hem,
  and now a deeper blue than the bell. The fringe is a comb. The animals are copies. Everything is equally sharp. His animal is near white in blue
  water; ours carries the colour itself, because our water is black.
- **Nobody has looked at:** a TV, in SDR or HDR; the clip moving (I looked at frames); the 4060's view or its cost; the day and the lamp's ends in
  Unreal (processor only). **For the owner's eye first: the ends of the lamp's drift.** The animals are teal at the blue-green end and lilac at the violet
  end, each as saturated as the blue (0.62, 0.50). The drift takes over an hour, but these are now whole-animal colours.
- **Cost, the north view on the P4000 as the service opens it** (3840 x 2160, 0.77, HDR; 20 s after 30 s; stage 0 and stage 1 alternated): on the final
  shaders, five pairs (21:38 to 21:58): stage 0 12.18, 12.19, 12.17, 12.28, 12.28 ms; stage 1 **12.39, 12.24, 12.45, 12.32, 12.47 ms**; 60 a second,
  1,025 MB; gaps 0 but for one run each (stage 0: 4, stage 1: 1). So 0.15 ms more than stage 0, and about 3.0 ms under the line of 15.5. The south view
  alone, SDR, in the engine: 11.5 ms, 59 a second, 3 gaps, 871 MB. Pictures, the clip and the scripts: `C:\Users\Greg\sm-aquarium\renders\check_jellies_r1\`
  (`r1_north_2560.jpg`, `r1_south_2560.jpg`, `north_r0_vs_r1_*.png`, `south_r0_vs_r1_*.png`, `target_beside_r1_*.png`, `r1_south_engine_14s_1080.mp4`,
  `processor_south_plain_day_bluegreen_violet.png`).
- **To publish:** `Content/Aquarium/Jellies` of the build project (built 21:51 from the tree: `jellies_export spec`, then `jellies_still --steps
  materials`, `level,still`, `live`). For the lead, the one line a builder cannot measure: the south view's rate and the 4060's memory before and after.
- **Left:** stages 2 to 7. The plan has a dated line from this stage in stages 3, 4 and 5.

**Realism pass, stage 4 (2 Jan, 00:15): the bell as a glass body, and the canals' dots.** Built before stage 2 (the keeper's order). **In the tree and
the build project (they match: built from the tree at 23:55, when `live.txt` said Live_b); not published, not committed.** Nothing is staged under
`wip/jellies/next/`: the world, the scene file, `glow.py` and the exhibit record are untouched. The private project's set is `r4`.
- **What changed, and why.** A dome was an even milky fill inside an outline. Now it is three things, as in the owner's picture: a fine line at the
  silhouette, a clear band of gel behind it, and inside that the pale inner bowl.
  - *The gel is clear and thick at the shoulder* (`jellies_move.hlsl`, `deep()`): `0.21 R (1 - u^4.5)`, each animal 0.85 to 1.15 of it, and its depth
    a sixth of what it was (`Gel.y` 0.40 to 0.065).
  - *The skin is a film* (`jellies_light.hlsl`, part 0): next to nothing face on, and at the silhouette the mean of 1 / cos over the pixel, plus a
    two-pixel line (`Rim.w`). `Power.x` 1.4 to 1.0. *The under sheet is the body* (`Power.y` 2.0 to 3.0), and a dense sheet gives back up to 1.45
    times a thin one's light (`Shade.w`: milky).
  - *The skin's normal is now its own.* It was the under sheet's, up to 6 degrees out on the thick shoulder, which lost the line there. It is worked
    out from how the sheet's slopes change (4.9 degrees to 0.4 in the move check), and it is kept from turning over where a kinking bell is creased
    more sharply than the gel is thick.
  - *The far wall's drawing is a third* (`Shade.z`) where it is seen through the near wall: side on, near and far canals no longer cross into a net.
  - *The bell shades what is under it* (`jellies_place.hlsl`): the wall turned from the lamp, and arms, threads and hairs under the bell, take 0.71
    of the light. It is faint, as the physics says it is (`Shade.x`, `.y`).
  - *The canals' dots (the keeper's first note) were not the canals' filter.* The pixel shader threw its dice (`die`) on the animal's number as it
    arrived from the corners of a triangle, and on a graphics card that number trembles in its last bit: times 43,758 in the dice, every pixel drew
    a slightly different canal, gonad edge and hair. The processor does not tremble, so its pictures never showed it. Proved in Unreal with stage
    1's shaders and that one line changed (`jellies_r4_own_n`: 26 % of the lit pixels differ from stage 1's still by more than 8 codes). The number
    is now put back on its steps in the pixel shader (`k.own`, the first line of `jellies_light.hlsl`). This alone is worth publishing.
- **Where I left the plan, and why** (all of it in the plan file, under stage 4): the numbers for the dome's edge are the owner's picture's, measured
  the same way, not the plan's (a line 1.2 times the inside, not 1.6 to 2.2; the band 0.3 to 0.4 of the inside). The shade is not a ray against an
  ellipsoid with the ring's and gonads' shadows: that cost 4.5 ms (below). It is the bell's mouth as a disc, and one even wall.
- **What I saw.** Every round: the processor's north picture whole and in 1:1 crops beside stage 1 and the owner's picture. At the end: Unreal
  stills of both TVs' views from the tree, whole and in crops beside stage 1 and beside his picture; the engine's own recording of the south view
  (14 s) and three frames in a row of it at 1:1; its HDR recording of the north view, one frame read in nits; on the processor a 120-frame clip of
  the nearest animal through a beat (with the first shade; the final shade was measured at every vertex over the same 120 moments instead), 14
  looks at bells touching the glass, the day, both ends of the lamp, both far meshes. The near side-on and the left animal now read as a dome of
  glass over a body, which is the structure of his. Along a line across the dome's edge (Unreal, north, two animals): the line 1.13 and 1.48 times the
  inside (his 1.23), the band behind it 0.31 and 0.42 of the inside (his 0.38), the line 3.5 times the band (his 3.3). Stage 1: the band 0.94 and
  1.46 of the inside, the line 1.1 to 1.2 times the band. One animal spans 6.2 stops (5.6). The
  canals are whole lines and the gonads' edges clean. The glass: no hole in 14 looks (nearest point 0.27 cm from it). The shade: its change at a
  vertex from one frame to the next is 0.04 to 0.06 at the 999th thousandth (of a range of 0.29); my first writing of it popped by the whole range at one
  fringe vertex in ten, found only by that measure, not by looking at frames.
- **It is dimmer.** The middle of a body is 11 nits in the engine's HDR recording (stage 1: 16), the 99th hundredth 168 (186), over 200 nits 0.76 %
  of the lit pixels (0.86 %), the brightest point 737 (536). That is the fill that was taken out of the domes. More light on everything
  (`Depth.w` 0.81, 0.88) put whole rims and gonads over the HDR knee, so I left the exposure where it was. **For the owner's eye.**
- **What still reads as drawn, beside his picture.** The inner bowl has a bright hard outline, and its face is a fan of ruled canals; his is a soft
  pale body with short fine lines near the margin only. The dome's band is one even blue, his is lit from one side and near white. The silhouette
  line has one weight all the way round. A face-on animal is still a flat outlined disc: the glass shows only from the side (stage 5's, or a far
  wall that is blurred, stage 3's). Gonads are flat bands (his: frilled double loops). Arms are flat ribbons with a zigzag hem and a deeper blue
  than the bell (stage 2). The fringe is a comb. The animals are copies but for their thickness. Bells that cross still add up to a tangle, less
  than before. Everything is equally sharp.
- **Nobody has looked at:** a TV, in SDR or HDR; the clips at speed (I looked at frames and measured); the 4060's view or cost; the day and the
  lamp's ends in Unreal (processor only); the final shade in a moving picture (measured, not seen).
- **Cost, the north view on the P4000 as the service opens it** (3840 x 2160, 0.77, HDR; 20 s after 30 s; alternated; 23:57 to 00:04): stage 1
  12.33, 12.37, 12.39 ms; stage 4 **13.50, 13.34, 13.51 ms**; 60 a second, 0 gaps, 1,025 MB. **1.1 ms more; 2.0 ms under the line of 15.5.** The
  plan allowed 0.3. The south view alone, SDR: 12.3 ms, 60 a second, 0 gaps, 872 MB (stage 1: 11.5).
- **What the cost taught (for every later stage).** A value carried from the vertex shader to the pixel shader in a place of its own costs about
  2.5 ms here, whatever it is: the same two numbers cost 15.0 to 15.2 ms as a new value (`Veil`) and 12.7 to 13.1 riding in the fourth place of
  `Lit` and `Nrm`, which were three wide. My reading is that the engine works the whole vertex out once more for each such value; that is a
  reading, what is measured is the 2.5 ms. And work in the vertex shader is dear: a bowl fitted to twelve points and two rays against it cost
  4.5 ms. Runs: `check_jellies_r4/scripts/cost*.txt`. Not tried: whether carrying fewer values (there are three) gives milliseconds back.
- **To publish:** `Content/Aquarium/Jellies` of the build project (`jellies_export spec`, then `jellies_still --steps materials`, `level,still`,
  `live`, all from the tree). For the lead: the south view's rate and the 4060's memory before and after, as for stage 1.
- **Pictures, clips, scripts, drafts and the text I started from:** `C:\Users\Greg\sm-aquarium\renders\check_jellies_r4\` (`r4_north_2560.jpg`,
  `r4_south_2560.jpg`, `north_r1_vs_r4_*.png`, `south_r1_vs_r4_*.png`, `target_beside_r1_r4_*.png`, `canal_dots_8x_*.png`,
  `r4_south_engine_14s_1080.mp4`, `clip_south_3_frames_in_a_row_1to1.png`).
- **Left:** stages 2, 3, 5, 6, 7. The plan has a dated line from this stage in section 2 and in stages 2, 3 and 5.

**Realism pass, stage 2 (2 Jan, 01:40): the arms as gathered blades, and 3.5 ms found.** **In the tree and the build project (they match: built from
the tree at 01:20 with `live.txt` at `Live_b`); not published, not committed.** No live file changed, nothing staged under `wip/jellies/next/`.
- **Room first: the vertex was being worked out thirteen times.** The engine asks a carried value for each of its four numbers in a separate call
  (`HLSLMaterialTranslator.cpp`: `VertexInterpolator%i(Parameters).x`, `.y`, ...), and each call ran the whole of `jellies_place.hlsl` again. It now
  keeps its answer in statics, keyed on `Old` (its first lines). The picture is the same (Unreal north still against `jellies_r4_n`: 10 pixels of
  461,607 differ, by 1 code) and the north view went from 13.4 to 13.8 ms down to **9.0 to 9.1 ms** (three alternated pairs, `cost_cache.txt`).
  `jellies_shader_check` wraps the text in `#define static`, since there a static would outlive the vertex.
- **The arm (`JELLY::arm`, `jellies_move.hlsl`).** The world's whole sheet as a blade: the pod's outline, a V fold with a rounded keel, a slow
  twist, and the outer 0.4 of each half as a lip gathered in a meander (the sine-generated curve, by its Bessel series, so heights, overhang and
  normals are exact): a big size (0.45 of `Fold.w` waves) and a middle one (`Fold.w` = 22) bent in the mesh, a crimp (3.1 times) drawn in the
  pixel as a tilted normal. **Where I left the plan and the study:** form 2.2 pushes the hem straight out of the lip's plane. Drawn, that is
  stretched cloth: fins and thorns. Here every fibre from the lip's seam to the hem keeps its length and curls as an even arc until the hem is at
  the meander's height, and a wave is no taller than 0.6 of the lip it is gathered in (without that a narrow arm's waves all hit the fibre's limit
  and the hem stood in square teeth). The mesh's columns are moved towards the hems in the shader (`w (1.4 - 0.4 w^2)`), no new mesh.
- **Its light (`jellies_light.hlsl`, part 3).** A dense middle (a narrow and a broad rib), a sheer lip (0.45), a rolled hem as a filtered line, the
  crimp's scallop in bunches, and gel's slab term (`look3-gel.md` 2.2) from the crimped normal's cosines to the eye and the lamp, so a fold has a
  lit and a turned-away side. Three numbers ride in places an arm left free (no new carried value): the arm's direction against the eye and the
  lamp in `Lit.x`, `Lit.y`, the blade's half width in `Tell.z`. On the coarser meshes (64 and 16 steps) the middle ruffle cannot be bent, so the
  pixel draws it as tilt: the small animal is the same picture at level 0 and 1 (`level0_vs_level1_small_animal_2x.png`).
- **Numbers** (`LOOK`; `Fold.zw` and `Arm.zw` mean new things, their comments say so): `Fold` (0.035, 0.35, **1.3, 22**), `Arm` (0.0030, 0.10,
  **3.4**, 2.6). Fullness 1.3 was the plan's "try before calling it done": fuller lobes than 1.1, no fins. Not built: the fingers as a comb (the
  bunched scallop stands in for them), any torn arm, the bend response (stage 7).
- **What I saw.** Unreal, both TVs' views at 2560 x 1440 beside stage 4's, and the 1:1 crops: the zigzag ribbons are gone everywhere. Side-on:
  two broad blades with a paler middle and a soft ruffled hem, lobes uneven and in bunches. Face-on and the top group: the crumpled paper over the
  bell is now pale folded sheets. The pile and the south's low group: veils, no saw edges. Moving: 60 moments in a row of the near animal on the
  processor at the TV's size, and the engine's own recording at the TV's size (frames in a row): the ruffles ride the blade, nothing crawls or
  sparkles (frame-to-frame change even: 11.6 to 19.5 codes on the processor through beat and glide, 4.7 to 4.8 in the engine), and the arms trail
  as before (the points are untouched). Water as stage 4's by the same measure.
- **Worse than stage 4, said plainly.** Where two blades cross over a face-on bell the patch over 300 nits is 587 px (as at 4K; stage 4's largest
  was 101 px; median 12 against 11 nits, 99th 214 against 200). I brought the blade's depth down from 4.0 to 3.4 for it and stopped there: his
  arms are the palest part of his animal.
- **What still reads as drawn, beside his picture** (`target_beside_r4_r2_side.png`). His frills are dense, deep, curled lobes all along both
  lips, tight as lettuce; ours are a ruffled hem on a flat blade, sparser and shallower, and a few arms are still near-smooth leaves. His arms
  are white and hang together; ours are bluer than the bell and splay (the world's). The midrib is a soft stripe, not a folded groove. The
  crimp's teeth, when seen at 3 times, are a little even. The tips end in a plain point.
- **Nobody has looked at:** a TV, in SDR or HDR; the clips at speed (frames and measures only); the 4060; the day (`--body 2.2`) and the lamp's
  ends with the new arms; an animal pressed on the glass; the film at 24 to 31 s side by side (I judged trailing against stage 4's frames). Not
  measured: the plan's hem over middle (3 to 4.4).
- **Cost, the north view on the P4000 as the service opens it** (3840 x 2160, 0.77, HDR; 20 s after 30 s; alternated). Stage 4 13.30, 13.34,
  13.28 ms; stage 2 **9.99, 9.90, 9.90 ms** (01:11 to 01:18, three pairs; fullness 1.1). After fullness 1.3, two pairs more: stage 4 13.41,
  13.39; stage 2 **10.01, 9.78 ms**. 60 a second, 0 to 2 gaps in both sets alike, 1,024 MB. **3.5 ms less than stage 4; 5.5 ms under the line.**
  The arms themselves cost 0.6 to 0.7 ms (cache alone 9.20, 9.23; with the arm draft 9.78, 9.90). The south view was not timed.
- **To publish:** `Content/Aquarium/Jellies` of the build project, as for stage 4. For the lead: the south view's rate and the 4060's memory
  before and after.
- **Pictures, clips, scripts, drafts and the text I started from:** `C:\Users\Greg\sm-aquarium\renders\check_jellies_r2\` (`pictures\`:
  `r2_north_2560.jpg`, `r2_south_2560.jpg`, `north_r4_vs_r2_*.png`, `south_r4_vs_r2_low_group.png`, `target_beside_*.png`,
  `jellies_r2_north_engine_12s.mp4`, `jellies_r2_near15_cpu.mp4`, the two frame sheets). Stills `renders/unreal/jellies_r2_n`, `jellies_r2_s`.
  Private-project sets: `r2` (final); `r2_cache`, `r2_d1` (can be deleted).
- **Left:** stages 3, 5, 6, 7. The plan has a dated line from this stage in section 2 and in stages 2, 3 and 7.

**Realism pass, stage 3 (2 Jan, 03:00): depth in the tank, and pale where dense.** **In the tree and the build project (they match: built from the
tree at 02:30 with `live.txt` at `Live_a`, that is after the lead had published stages 4 and 2); not published, not committed.** No live file changed,
nothing staged under `wip/jellies/next/`. Publish with `--steps live` already run: the halo's numbers are in the levels.
- **A lens in the grade** (`jellies_grade.hlsl`, its item 0; `Lens` in `jellies_export.py`). The grade reads its own pixel and 16 neighbours: 8
  opposite pairs on a fixed spiral inside the widest blur disc (15 px of a 2160-line picture, scaled with the picture). Every neighbour has its own
  disc, from its own distance in the scene's depth: opening 3 cm, sharp from the glass to `Depth.y` (0.45 m), growing behind that. What a neighbour
  gives is a share of its light that sums to 1 over any disc, so light is kept, a sharp point gives nothing away, and nothing steps at the limit.
  **Each tap is resolved to light by its own sums and then added** (not the plan's later "gather the sums, resolve once": a lens spreads light, and a
  spread depth would pale and dim what lies beside a soft animal. Decided by that reasoning, not drawn both ways). With `Lens.x` at 0 the picture is
  stage 2's grade exactly.
- **The depth.** The animals have their second pass back (`moon(velocity=True)`, now the default; `jellies_still --no-depth` builds without it). The
  specks do not write depth: a pixel whose depth is the water's wall counts as sharp, so a speck over water stays a point. (First try: specks in the
  depth, pulled forward to the sharp limit; their squares punched sharp holes into soft animals.) A speck in front of a soft animal softens with it.
- **The halo is the engine's bloom at its one smallest size** (`post()`, `SCENE` `Bloom` 0.03 and `Halo` 1.25), not part of the gather. (First try, in
  the gather: in the engine's HDR frame an even band with a hard outer edge, and a ring of dots round each speck.) The engine gives each of its six
  sizes a sixth of the intensity and skips a size set to 0 (`PostProcessBloomSetup.cpp`), so: intensity 6 x 0.03, size 1 at 1.25, sizes 2 to 6 at 0.
  Before it was 4 % over all six, a haze that reached 40 px and more. **It is fainter than the plan asked**: about 0.1 % of an animal's light at 2 %
  of a bell's width, not 0.5 %. Left there on purpose: the owner's picture has next to no halo, and the TV and the eye add their own.
- **Widened lines keep their light** (`jellies_place.hlsl`: the ribbons; `jellies_light.hlsl`: the margin's band): a line drawn wider than it is has
  its depth lowered so that its light is what is spread (`-ln(1 - share (1 - exp(-t)))`, the camera study's 4b). 2.4 % of lit pixels change by more
  than 2 codes, the most 16, on small and far animals. Canals and hairs are as they were (thin: the rule is within 10 to 15 % of what they have).
- **Pale where dense (the keeper's first point).** `Hue` 0.92, 0.05, 8.0, 2.0 (the paling's power was 1.7) and `Film.z` 1.0 (0.5): a sheet of depth
  0.2 is already pale, so the arms' middles and folds, the margin and the bowl of a near animal are near white and the blue is left in the thin dome
  and the hairs; a dim far animal stays blue all through, which soft reads as behind, where sharp it read as a flat disc. Saturation, the middle of
  all lit pixels: north 0.67 to 0.47, south 0.66 to 0.46. `Film.x` 1.26 (1.3) pays back the light the halo adds.
- **What I saw.** The whole north and south stills; six crops of north (1:1 or at 2 times) and two of south, stage 2 beside stage 3; the near side-on animal beside
  the owner's picture at 2560 and at 4K; the far face-on animal of the 4K still at 3 times; the engine's own HDR recording (north, as the service
  opens it): a pile of three at 2 times beside stage 2's, four frames in a row of a soft animal at 1:1, six frames over 12 s of a 1:1 cut; the
  lens's opening swept from 0 to 6 cm on one moment.
  - The near animals are pale bodies now, close to the owner's picture in tone; stage 2 beside them is a blue line drawing. Eight of north's twelve
    animals are within 0.46 m and stay exactly as sharp as before (the sweep changes the nearest one by 0.00 codes at every step). The four behind
    (57 to 80 cm; discs 3 to 8 px at 4K) lose their fine canals into tone and their outline goes soft: in a crossing group the rear one reads as behind.
  - Water: more than 120 px from anything lit the most is code 1 and the mean 0.291, stage 2's own (0.295: it is the grade's grain). Between 10 and
    120 px the mean is 0.292 where stage 2 had 0.379 (the old haze is gone); within 10 px 0.68 (0.69). In the HDR recording 0.012 nits (0.013).
  - Nothing boils: the taps are fixed, and a soft animal's frame-to-frame change is even (1.9 to 2.0 codes). No ghost copies at 4K.
  - HDR, frame 900 of the recording, stage 2 in brackets: middle 15 nits (12), 90th hundredth 66 (48), 99th 197 (217), most 707 (821), over 200
    nits 0.98 % of lit (1.15 %), over 300 nits 4,167 px (4,115). The largest patch is 881 px (625): **the near animal's gonad, which over the paler
    bowl is cream there, not peach (stage 2's was pale there too; it is larger now).** Stage 5 owns the gonads; it should give them their peach back there.
- **What nobody has looked at.** The clips moving (I can only look at frames of them). An animal truly swimming across 0.45 m in the moving picture
  (the sweep of the opening stands in for it). Day and the two ends of the lamp's colour in Unreal (on the processor only: by day 3.3 % of lit is over
  code 215 and 0.27 % over 250; the violet and blue-green ends are calmer than before). The south view on the 4060. A TV.
- **Cost (P4000, north as the service opens it, 3840 x 2160 at 0.77, HDR, 20 s after 30 s, five alternated pairs, 02:33 to 02:46):** stage 2 as
  published 9.75 to 9.97 ms; stage 3 **11.80 to 11.97 ms**; 1,025 MB (1,024). **2.0 ms, of which 1.4 is the depth pass; 3.5 ms under the line.**
  60.0 a second with 0 gaps in three of the five runs, 59.8 with 2 gaps and with 1 in the other two, where stage 2 had none. The per-frame files say
  what those are: one stall of 67 to 117 ms (4 to 7 pictures lost at once), at a different moment each time, and stage 2 has one too (1 of its 11
  runs today, 3 of my 11). That is not the frame's cost (12 ms of 16.7). **Whether the stage makes a stall likelier is not known.** The south view on
  the P4000, one run: 11.84 ms, 60.0 a second, 0 gaps. For the lead's line on the 4060: nothing added but the second pass and 16 lookups; no texture.
- **Still reads as drawn** (beside his picture): a face-on animal is a flat blue disc with a hard outline, a fan of ruled canals and four hard peach
  rings, soft or not (stage 5). The dome is one even tone inside a white line of one weight. The arms are flat, bluer than the bell, with a shallow
  hem where his are deep white frills, and end in plain points. The fringe is an even comb. The animals are copies. A pile of three near animals is
  one pale grey wash. A far animal stays sharp where a near one lies over it (one depth a pixel). Two thirds of north's animals are in front of the
  limit, so most of the frame is as sharp as it was: if the tank should have more back to it, that is `Depth.y` or the world's, not more blur.
- **Tools.** `jellies_shader_check picture` draws the grade with the lens (the shader's own text through stand-ins for the engine's lookups) and
  keeps `FILE_far.npy` with `--sums`; its halo is the bloom's, about. Its `move` and `compile` pass from the tree. No test names these files.
- **Pictures, clips, scripts, drafts and the text I started from:** `C:\Users\Greg\sm-aquarium\renders\check_jellies_r3\` (`pictures\`:
  `r3_north_2560.jpg`, `r3_south_2560.jpg`, `r3_south_as_live_1920.jpg`, `north_r2_vs_r3_*.png`, `south_r2_vs_r3_*.png`, `target_beside_*.png`,
  `north_r3_4k_far_face_on_x3.png`, `engine_hdr_r2_vs_r3_pile_x2.png`, `engine_r3_four_frames_soft_animal_1to1.png`,
  `jellies_r3_north_engine_12s.mp4`, `jellies_r3_north_engine_1to1_12s.mp4`, `jellies_r3_south_engine_12s.mp4`). Stills `renders/unreal/jellies_r3_n`,
  `jellies_r3_s`, `jellies_r3_s_live`, `jellies_r3_n4k`. Private-project sets: `r3` (final), `r2_live` (what is published, for timing against);
  `r3_d1`, `r3_d2`, `r3_d3` (can be deleted).
- **Left:** stages 5, 6, 7. The plan has a dated line from this stage in section 2 and in stages 3, 5 and 6.

**Realism pass, stage 5 (2 Jan, 06:00): bodies inside the bell, and no two alike.** **In the tree and the build project (they match: built from
the tree at 05:38 with `live.txt` at `Live_a`, `--steps live` run); not published, not committed.** No live file changed, nothing staged under
`wip/jellies/next/`. Two new vectors in `LOOK` (`Own`, `Gonad`): `jellies_export spec` has been run, so the shared numbers have them.
- **The gonads are bodies** (`jellies_light.hlsl`, the under sheet). Four soft rolls, each round its own loop: its own size, its own opening (nearly
  closed to an open horseshoe), ends hooked in and thinner, width changing along it. Each animal is fuller or emptier (its rolls denser more than
  wider). They lie 0.055 R over the sheet (`Gonad.y`): the place looked up is shifted along the sight, held to 0.08, so they move against canals
  and outline as the bell tilts. A roll is solid, dimmer to its flanks, with a pale ridge along the side of its back turned to the lamp, a little
  broken along it; it hides the sheet under it, lies in a pale pouch, and the tissue round it carries some of its glow (`Gonad.w`). Its light has
  its own ceiling (`Gonad.z` 0.62) and falls more slowly than the body's on a dim animal (power 0.75), so dim ones are light peach, not brown.
  **First written as a tube brighter along its two edges: that is an outlined ring, and read as drawn. Changed to the solid roll.**
- **Nothing new is carried from the vertex.** The sheet's outward direction and the lamp's way along it come from `ddx`/`ddy` of `UV0.x`, `Lit.x`
  and the place, in the pixel shader. **A fourth carried value still costs 2.4 ms** (16.94 to 17.29 ms with one, 14.58 to 14.85 without, same
  picture): the plan's line from stage 2, that it would now cost its own arithmetic only, is wrong.
- **The bowl is a body, not a film with a drawing on it.** Thin and clear over the crown, 6 times denser towards the margin, unevenly. Canals start
  at 0.30 to 0.64 R, come up out of the tissue slowly, wander, differ in weight; a third of the finest never grow; nothing crosses the middle.
  The margin's weight follows the lobes (full along a lobe, thin in a notch) with a small bright body in each notch; the margin's own line the same,
  and 65 % fainter where the margin is seen flat. **What is seen of the bowl's own depth has a ceiling (0.30):** without it the dense zone edge on
  was a band past the HDR knee along a near animal's far rim (below).
- **No two alike** (`Own`; 0 gives the old copies). Eight unequal lobes: each notch its own depth, a broad dip round it, the spacing strays
  (`jellies_noise.hlsl`, `lobe()`); one animal in six has a healed cleft. A dent in four of ten, shallower while the bell is shut, and a margin that
  turns in and flares in places (`jellies_move.hlsl`, `shape()`; both sheets alike, so the gel adds up). Fringe: lengths spread as logs, a few
  long, in clumps of three to nine that lean together, let out more in one animal than the next. Arms: each animal's gather 0.70 to 1.25 of
  `Fold.z` (the plan: 0.65 to 1.35); one animal in five has lost the end of one arm (drawing only: the world carries the whole arm).
- **The keeper's "sliced bell": mended.** The fringe's last line times `smoothstep(0, 0.5, c)`, and the curtain is no longer an even comb. On the
  keeper's moment (`check_jellies_cut/world_9502.npz`, processor, old beside new) the straight bar under the rim's end is gone.
- **Not built, and why.** **An oval bell and a crown off the middle:** written four ways (through `bell()`'s slopes; as one stretch of the finished
  point; with and without their own texture reads), each cost 1.2 to 1.9 ms, and still 1.7 with `Own.x` set to 0 at run time, so it is not their
  arithmetic. `[branch]` on the kept-answer check and a `[loop]` guard round the whole node changed nothing. **Cause not known.** They belong in
  the world's points, where they are free. Canals that join a neighbour (no time). The gonads' hue (the plan says no).
- **What I saw.** The tree's north and south stills whole; six crops of north at 1:1 to 3 times, stage 3 beside stage 5; two of south; the side-on
  animal and the near group beside the owner's picture; the keeper's moment on the processor; from the engine's HDR recording (north as the service
  opens it) four frames in a row of the near animal at 1:1, one face-on animal at four moments over 13 s, and the patches over 300 nits marked.
  - A near face-on animal is no longer a ruled fan and four flat rings: a clear middle, short fine canals near the margin, rolls with a lit top.
    Side on, the gonads show through the dome as pale peach with a light core, nearer his. In a whole view the animals differ in outline and gonads.
  - Over 13 s one animal's four gonads keep their own shapes; over four frames in a row nothing pops, and the frame changes less than stage 3's
    (2.6 codes a frame against 3.1 on lit pixels; 1,200 to 1,300 pixels change by over 60 codes against 1,700 to 1,800).
  - Water (stage 3 in brackets): more than 120 px from an animal the stills' mean is 0.184 codes north (0.184) and 0.187 south (0.186); between
    10 and 120 px 0.231 (0.224) and 0.259 (0.247); in the recording 0.012 nits (0.012).
  - **HDR (the engine's recording, every 150th frame of 20 s, stage 3 of the same series in brackets):** over 300 nits 2,625 px in the mean
    (3,821), the largest patch 550 px in the mean and 1,063 at most (806; 1,216), 99th hundredth 162 nits (181), most 929 (837: single lines).
    Before the bowl's ceiling stage 5 was the hotter: 4,360 px, largest patch 1,181 in the mean and once 2,386.
  - By day (processor only, `--body 2.2`): 99th hundredth 231 nits (stage 3 284), over code 250 0.12 % of lit (0.28 %).
- **What nobody has looked at.** The clips moving (frames only), so the gonads' shift as a bell tilts is not judged in motion. A torn arm, a cleft
  and a dent each found and looked at in an Unreal still (the card's dice are not the processor's, so I could not aim at one). What the largest
  bright patches are after the ceiling. A 4K still (the recording's 1:1 frames instead). Day and the lamp's colour ends in Unreal. The 4060. A TV.
- **Cost (P4000, north as the service opens it, 3840 x 2160 at 0.77, HDR, 20 s after 30 s, three alternated pairs, 05:40 to 05:47):** stage 3
  11.91, 11.82, 11.80 ms; stage 5 **13.36, 13.41, 13.15 ms**; 1,025 MB both. **1.4 to 1.5 ms; 2.1 ms under the line.** Stage 5: 60.0 a second
  with 0, 1 and 0 gaps (stage 3: 2, 0, 2). The series before the ceiling: 13.29, 13.33, 13.13 against 11.79, 11.84, 11.79, no gaps in six.
  Where it goes, from single probes: the vertex (shape, lobes, margin) 0.4; bowl, canals and margin 0.5; fringe 0.4 to 0.5; gonads 0.2.
  South view on the P4000, one run: 13.14 ms, 60.0 a second, 0 gaps. For the lead's line on the 4060: no texture, no mesh, no new pass.
- **Still reads as drawn** (beside his picture). The gonads are still the strongest marks in a whole view: even peach rings, smooth as piped
  icing, where his are pale frilled tubes hardly darker than the bell. A face-on bell is still a blue translucent disc: its pale zone is slight,
  its middle dark. The canals near the margin are straight ticks of like length. The dome's silhouette line is one weight. The arms are flat
  ribbons with a shallow hem and plain points (his: deep white frills in layers). The fringe is sparse and blue where his is a long fine pale
  curtain. A pile of near animals is one pale wash. The whole is still clean and luminous in the way of an illustration or an X-ray.
- **Tools.** `jellies_shader_check`: `Own`, `Gonad`, `ddx`/`ddy` of the place and of two numbers, `sincos`. `move` and `compile` pass from the tree.
- **Pictures, clips, scripts, drafts, every timing series and the text I started from:** `C:\Users\Greg\sm-aquarium\renders\check_jellies_r5\`
  (`pictures\`: `r5_north_2560.jpg`, `r5_south_2560.jpg`, `north_r3_vs_r5_*.png`, `south_r3_vs_r5_*.png`, `target_beside_r3_r5_*.png`,
  `keeper_moment_fringe_r3_vs_r5_processor_x4.png`, `engine_r5_*.png`, `engine_hdr_over300_r3_vs_r5_before_ceiling.png`,
  `jellies_r5_north_engine_12s.mp4`, `jellies_r5_north_engine_1to1_12s.mp4`, `jellies_r5_south_engine_12s.mp4`). Stills
  `renders/unreal/jellies_r5_n`, `jellies_r5_s`. Private-project sets: `r5` (final), `r3`, `r2_live`.
- **Left:** stages 6 and 7. The plan has dated lines from this stage in section 2 and in stages 5, 6 and 7.

**Realism pass, stage 9 (2 Jan, 08:25): room on the P4000.** **In the tree and the build project (they match: built from the tree at 07:58 with
`live.txt` at `Live_b`, `--steps live` run); not published, not committed.** No live file changed, nothing staged under `wip/jellies/next/`; no
new number in `LOOK`, no mesh, no texture. Cost only: nothing of the look was meant to change, and nothing of it has, with one exception that must
be read before the pictures are compared (the dice, below).
- **The cost: 13.3 ms to 9.6 ms.** North view as the service opens it, P4000, `private_engine`, three alternated pairs: stage 5 (set `r5`) 13.39,
  13.13, 13.41 ms; stage 9 (set `r9`) **9.55, 9.69, 9.57 ms**; 60.0 a second, 0 gaps, 1,025 MB in all six. South view, one pair: 13.24 and 9.40.
  **3.7 ms back** (the plan asked for 1.5). Where it came from, each timed alone against what stood before it:
  1. **What the vertex carries to the pixel rides in the mesh's spare coordinate sets: 3.3 ms** (12.63, 12.73 to 9.28, 9.47). The engine writes
     each "vertex interpolator" out in a scope of its own, and a Custom node is another function in every scope, with its own kept answer
     (`HLSLMaterialTranslator.cpp`, `GatherCustomVertexInterpolators`). So stage 2's statics made thirteen runs of `jellies_place` a vertex into four, not
     one: the place, and once more for each of `Nrm`, `Tell`, `Lit`; and the same again in the depth pass (`VelocityShader.usf` works the carried values out
     too). This is also why "a new carried value
     costs 2.4 ms" (stages 4 and 5): it was one more run in both passes. Customized UVs 2 to 7 are written in the place's own scope: one
     function, one run (`aq_jellies.py`, `moon()`, `carried()`). **All eight coordinate sets are now in use:** a carried number no longer costs
     a run, but there is no place left for a thirteenth.
  2. **"Where the vertex was" is this frame's answer: 0.5 to 0.9 ms.** The depth pass is the engine's velocity pass, which asks every vertex a
     second time with last frame's inputs; those were another function again, run from last frame's points. Nothing reads the movement vectors
     (the TVs smooth within each frame, `r.AntiAliasingMethod 1`; no motion blur). The vertex now gets its place, its local place and the eye as
     text that is the same for both frames and `Old` stays 0, so the second question is answered from what was kept. The vectors now say how
     the animal drifted, not how it beat. Alone, this is the same still as stage 5's to the last pixel (0 of 3.7 million differ).
  3. **The pixel shader does no work whose answer is exactly nothing: 0.5 ms** (five pairs, 0.3 to 0.7). The bell's end and its lobes only near the
     rim; a canal only where one of its rank can have started; the arms' crimp only in the lips; a hair's length only where the hair crosses
     the pixel, and no fringe past the longest hair.
- **The dice are `precise`, and each animal's own traits fell afresh, once.** The plan's test was "stills within 1 code of stage 5's". They are
  not, and could not be. `NOISE::die` is `frac(sin(x * 127.1 + y * 311.7) * 43758.5)`: a compiler that joins the multiply and the add in one place
  and not in another gets another last bit, and the sine times 43758 makes another number of it. So the driver threw other dice whenever the text
  round a throw changed: with change 3 alone, five of north's twelve animals had other gonads; with change 1 alone, most differed a little all over, in the arms' crimp,
  the bowl and the fringe (`pictures\unreal_*`). Every earlier stage will have reshuffled them too, unseen, and the vertex and the pixel shader, which
  both ask `die(own, 21)` (how full the arms are, which arm is torn), need not have agreed. `die` now binds the compiler (`precise`:
  `jellies_noise.hlsl`). **The proof that nothing else changed:** with `precise`, the text stage 9 started from, and that text with change 3,
  with change 1, and with all three, give the same north still: 8, 69 and 77 pixels of 3.7 million differ, each by one code. Against stage 5's
  still the individuals differ (which bell has a dent, each gonad's shape, each arm's frill, each fringe's length: 6 % of the picture by more
  than a code); the whole does not (lit codes at the 10th, 50th, 90th and 99th hundredth 74, 116, 174, 228 against 75, 116, 174, 227;
  saturation the same to two places; south the same). **From now on a still of unchanged shaders repeats to the last pixel, and a stage's
  change can be told from chance.**
- **What I saw.** Both views' stills whole, and 1:1 beside stage 5's and beside the owner's picture: the same animals in kind, no bell or arm
  worse for its new dice; the distance to his picture is stage 5's, unchanged (its list above stands). The engine's own recording (north, HDR,
  20 s): four frames in a row at 1:1, changes only along moving edges, nothing flickers, no part swaps its pattern; HDR by
  `check_jellies_r5\scripts\patches.py`, eight frames each: over 300 nits 2,686 px in the mean (stage 5 2,674), largest patch 570 (571), 99th
  hundredth 162 nits (162). The water is what it was: 60.3 % of north's still exactly black (stage 5 60.2), south 60.7 (60.7), and nothing over
  code 1 more than 120 px from anything lit, in either.
- **Nobody has looked at:** a TV. The 4060: whether its sine throws the same dice as the P4000's; if not, an animal has other traits on the south
  TV than on the north one (that was as possible before, and `precise` cannot mend it: only dice without a sine would). The Lab's own busy share
  of the P4000 with this live: `private_engine` says 3.7 ms, the lead's check must say what the Lab says.
- **Where a frame goes now** (reckoned from the probes below, not measured again): the empty tank 5.3 ms; the animals' pixel shader about 2.9;
  their vertices about 0.9 (one run in each pass); specks, the lens on lit pixels and the rest about 0.5. The pixel shader is now the dearest
  thing by far; arms are 58 % of the vertices.
- **Probes, each one run on the P4000 against stage 5 at 13.3 to 13.5** (`scripts\cost_*.txt`): no animals 5.27; the animals' pixel shader
  returning a constant 9.91; no depth pass 11.83; nothing at all done in the depth pass's vertices 11.77; no arms in it 12.68; "where it was"
  not worked out in it 12.53; the south tank's animals collapsed 13.31 (what is out of view already costs nothing).
- **Tried and dropped:** the carried values as constants in the depth pass (nothing: they were never the cost there); the lens reading a
  tap's depth before its colour (0.3 ms worse); `Old` as a constant alone (nothing: the function was still another). The mesh's corners are
  merged (20,609 vertices for 36,672 triangles on the nearest level): nothing to win there.
- **Tools.** `jellies_still --steps materials --draft FOLDER --keep NAME`: a draft built, kept as the private project's set NAME, and the tree's
  own built again in the same job, so the build project never holds an experiment. `jellies_shader_check` knows `precise` and compiles without
  joined multiply-adds, so two texts that differ only in skipped work draw the same picture to the last bit; its pictures have other dice
  than those drawn before today.
- **For whoever changes these materials.** (1) The vertex node must stay ONE function: every input the same text in both frames and in every
  scope. A `g.vertex(...)` on it, or a node that differs for last frame among its inputs, brings the runs back (3 ms and more); time it. (2)
  Compare stills with `scripts\cmpst.py`: anything over 1 code is the change's own doing now. (3) Bit-identical on the processor does not
  mean identical on the card; only an Unreal still says. (4) Rows 80 and up of the points (last frame's) are no longer read by the animals'
  material; the world still writes them. (5) Other scenes whose Custom node feeds both a world offset and vertex interpolators pay the same
  price; the specks here do too (two runs a corner; small, left alone).
- **Pictures, the clip, scripts, drafts, every timing series, the text I started from and the text as it ends:**
  `C:\Users\Greg\sm-aquarium\renders\check_jellies_r9\` (`pictures\`: `r9_north_2560.jpg`, `r9_south_2560.jpg`, `north_r5_vs_r9_*`,
  `south_r5_vs_r9_*`, `target_beside_r5_r9_*.png`, `engine_r9_four_frames_in_a_row_1to1.png`, `jellies_r9_north_engine_12s.mp4`, a viewing copy
  of the recording; `unreal_pixel_skips_alone_reshuffle_gonads.png`, `unreal_coordinate_sets_alone_without_precise.png`). Stills
  `renders/unreal/jellies_r9_n`, `jellies_r9_s`; the proof's stills `jellies_r9_{v0,vx,vr,vc,p0,px,pc,pf}_n`. Private-project sets: `r9`
  (final), `r5` (what is live).
- **Left:** stages 8, 6 and 7. Room against the line of 13.4 is 3.8 ms by `private_engine`; how much of it the Lab's card should keep is the
  keeper's to say. The plan has dated lines from this stage in section 2 and in stages 9, 8 and 6.

**Realism pass, stage 8 (2 Jan, 09:45): the face-on animal, and the gonads' weight.** **In the tree and the build project (they match: built
from the tree at 09:18 with `live.txt` at `Live_b`, `jellies_export spec` and `--steps live` run); not published, not committed.** No live file
changed, nothing staged under `wip/jellies/next/`; no mesh, no texture, no vertex work. Changed: `jellies_light.hlsl`, `LOOK` in
`jellies_export.py` (new `Milk`, `Line`; `Thread`, `Power.w`, `Gonad.x`, `Lamp.w`), two inputs of the light node in `aq_jellies.py`, and
`jellies_shader_check.py` to match.
- **What changed, and why.**
  1. **The bell's milk.** The inner bowl carries a pale body from crown to margin (`Milk`): a seen depth that follows the gel's thickness, denser
     in the middle, uneven by clouds in the sheet's own flat coordinates (each animal its own), and not growing edge on. It is kept apart from the
     tissue in the sums (`MK`): it pays out 0.85 of the tissue's light for its depth, is not the dense sheet that takes more of the lamp, and
     carries none of the gonads' glow. The bell's tissue has a lit side across the animal (`Milk.z`, from `Lit.x`). The tissue's own edge-on
     ceiling fell from 0.30 to 0.10 (`Milk.w`) so that the milk stands where that was. The plan asked for the milk in the gel; I put it on the
     bowl, because in the gel it filled stage 4's clear band on a side view.
  2. **The gonads.** Fat beaded tubes (beads of uneven size and spacing, strong on some stretches, thin stretches in the loop), depth 0.55 for
     0.9 with a soft ceiling of 0.6, hiding 0.45 of the tissue under them for 0.85 and none of the milk, a small pale share (`Line.z` 0.12) with
     their own peach. They are now a little lighter than the bell round them, cream with a peach tint, as in the owner's picture.
  3. **Lines with a weight.** The silhouette's line goes by how the skin is turned to the lamp, and is uneven round the bell; the margin's line
     and ribbon go by the lamp's side of the animal (`Line.x` 0.25 away from it, `Line.y` 1.5 on it).
  4. **Canals.** The two finest ranks start on a coarser neighbour and leave it over a tenth of the radius (a fork), later than before.
  5. **The fringe.** 320 hairs for 240, finer, longer, 2.5 times the stuff in each, so a hair is dense enough to pale: a white curtain. Its
     gain edge on is held (0.30 for 0.04 under the root), which ended a bright even picket on face-on bells.
  6. **`Lamp.w` 1.25 to 1.15.** With the milk an animal under the bar is dense over far more of its face; in the engine's recording the largest
     patch over 300 nits grew from about 700 px to 1,500 (the crown seen edge on, gonads over milk). At 1.15 the top of the picture is where
     stage 9's was; animals below half of it are untouched.
- **Left out.** Item 6 (structure in a pile): not built. A pile's wash is the resolve's nature (mean light times an opacity that is full by a
  depth of about 2), and the milk adds about 0.4 to every bell wall; changing the resolve is stage 3's ground and nothing free was found. Piles
  are paler than stage 9's; arms, rims and gonads still read in them (`north_r9_vs_r8_pile_2x.png`). Nothing was left out for want of room.
- **The cost: 9.5 ms to 10.0 ms.** North view as the service opens it, P4000, `private_engine`, alternated: stage 9 (set `r9`) 9.48, 9.62, 9.48,
  9.56, 9.64 ms; stage 8 (set `r8`) **10.02, 10.01, 10.17, 10.02, 10.01 ms**; 60.0 a second, 0 gaps, 1,025 MB in all ten. (The first three pairs
  were run before `Lamp.w` changed: the same shader text, one number.) South view, one pair:
  9.45 and 9.83. **Room against 13.4: 3.4 ms.** Parts, two runs each in the same series: without the fringe's change 10.00, 9.99 (it costs
  nothing); without the forks 9.81, 9.67 (about 0.2 to 0.3 ms); without the clouds and beads 9.98, 9.69 (not told apart: the card's other load
  fell during the second round). The first draft alone was 10.06, 9.97, 10.05 against 9.52, 9.63, 9.70. Series: `scripts\cost_1.txt` to `cost_4.txt`.
- **What I saw.**
  - Both views whole at TV size, beside stage 9's (`north_r9_vs_r8_whole.png`, `south_r9_vs_r8_whole.png`): the first things seen are pale
    bells and arms; the rings no longer lead. Lit codes of the north still at the 10th/50th/90th/99th hundredth: 76, 125, 179, 225 (stage 9:
    66, 113, 172, 227). Water exactly black at as many pixels as stage 9's, less the wider fringe (2,220,912 against 2,222,313 of 3.69 million).
  - 1:1 beside the owner's picture (`target_beside_r9_r8_{top,right,side,south}.png`) and the 4K still at 1:1 (`r8_north_4k_*_1to1.png`): a lit
    face-on animal is a pale milky body whose middle is not its darkest part; a half-lit one is still a blue-grey disc (it has a third of the
    light; that is the tank's depth, not touched). The side-on animal keeps the clear band and now has a fine white fringe.
  - The engine's recording (north, HDR, 20 s): four frames in a row at 1:1, near and far
    (`engine_r8_four_frames_in_a_row_{,top_}1to1.png`): change only along moving edges and hairs; the milk's clouds and the gonads hold still.
    HDR, every 150th frame, stage 9 of the same series in brackets: over 300 nits 1,807 px in the mean (2,714), largest patch 482 px in the
    mean and 831 at most (495; 708), 99th hundredth 153 nits (164), most 882 (989).
  - The processor's picture of the same moment by day (`--body 2.2`): over 300 nits 5,436 px against stage 9's 6,961, largest patch 330 against 690.
- **Nobody has looked at:** the two ends of the lamp's colour; the far mesh levels on their own; the 4060 (a builder cannot); the forks in
  motion (in stills they read as lines of unequal length, a few meeting; I cannot call them forks at TV size).
- **Still reads as drawn** (said plainly): the fringe on a face-on bell is an even comb of straight hairs round the whole rim; the gonads are
  airbrushed tubes with no structure inside them (his have rungs); a lit bowl seen from the side is an even frosted cap with a hard bright
  edge; arms are untouched flat ribbons; half-lit face-on animals are still flat blue discs; a thin dark zigzag line crosses some bowls (in
  stage 9's stills too; probably an arm's edge seen through the bell, not looked into).
- **To publish:** `Content/Aquarium/Jellies` of the build project. Materials changed: `M_JellyMoon` (the others rebuilt as they were); no mesh,
  no texture, no service file. Give the lead the south view's rate and the 4060's memory before and after.
- **Pictures, the clip, scripts, drafts, every timing series, the text I started from and the text as it ends:**
  `C:\Users\Greg\sm-aquarium\renders\check_jellies_r8\` (`pictures\`, with `jellies_r8_north_engine_12s.mp4`, a viewing copy of the recording;
  `processor\`; `scripts\edit.py` and `final.py` make the final text from `start\`). Stills `renders/unreal/jellies_r8_n`, `jellies_r8_s`,
  `jellies_r8_n4k`. Private-project sets: `r8` (final), `r8_d1` (first draft), `r8_pA`, `r8_pB`, `r8_pC` (the parts), `r9`, `r5` (what is live).
- **Left:** stages 6 and 7. The plan has dated lines from this stage in section 2 and in stages 8 and 6.

**Realism pass, stage 6 (2 Jan, 11:10): meshes: a second lip inside each lip of the arms.** **In the tree and the build project (they match:
built from the tree at 10:47 with `live.txt` at `Live_b`; `jellies_export mesh spec check` and `--steps live` run); not published, not
committed.** No live file changed, nothing staged under `wip/jellies/next/`; no texture, no new `LOOK` number, `aq_jellies.py` untouched.
Changed: `jellies_move.hlsl`, `jellies_place.hlsl`, `jellies_light.hlsl`, `jellies_export.py` (`LEVELS`, `MOST`, `columns()`, the second lips'
strips, `JELLIES_MESH`), `jellies_shader_check.py` (`move` checks the second lips' normals), a new tool `jellies_private.py`; the meshes
`SM_JellyMoon` and `SM_JellyMoon_L1`; the contract's mesh lines (`jellies-contract.md`, section 0 and section 3's table: tell the jellies' lead).
**The new mesh and the new material must be published together:** the live material would draw the second lips as arms that do not exist.
- **What changed, and why.**
  1. **Second lips.** His picture has frills in layers; ours had one flat blade with one wavy hem. Inside each gathered lip of an arm now hangs
     another: two more strips an arm (128 steps by 3 on the nearest level, 64 by 2 on the next, none on the farthest), part 3 with
     `UV1.y` = arm + 4 and arm + 8 and `UV0.y` from root to hem. `JELLY::arm` roots it on the blade at 0.38 of the half width, stands it off
     the blade by 0.25 to 0.8 rad and gives it 0.47 to 0.84 of the blade's half width, both changing along the arm, so its hem weaves in and
     out of the first lip's; it is gathered over its whole width by the same meander with 0.78 of the waves. It is a sheer sheet with a
     lighter hem (0.55 of the first's), none at the mouth nor at the tip. The pixel shader fades it out between bells of about 110 and 70
     pixels across, so it is gone before the farthest level (which has none) takes over at 62: no pop. No new points from the world.
  2. **The arm's columns stand in the mesh where the sheet bends** (`columns()`): four of the six a half in the lip, which curls (three until
     now, by a cubic in the vertex shader, which is gone).
  3. **Tools.** `JELLIES_MESH=NAME jellies_export mesh check` writes a mesh under work beside the live one (no spec); `jellies_private --mesh
     NAME ...` is `private_engine` with that mesh; `scripts\mkdraft6.py` makes the `--draft` folder that brings it and stands the still's
     animals in it.
- **Where I left the plan, and what was left out (none of it for want of room).**
  - **Arm 240 x 18: not taken.** Drawn and timed as the first draft (200 x 18 with second lips of 200 x 5: 59,072 triangles): 1.35 ms. On the
    processor, at three times the size of the nearest animal in view, 18 columns could not be told from 12, nor lips of 200 x 5 from 160 x 4,
    160 x 3, 128 x 3 (`processor\near_3x_*.png`). Every animal in the north view is 310 to 430 lines across, so a step of the arm is already
    about 2 pixels. Kept: 200 x 12 and 128 x 3, 39,616 triangles, 0.5 ms.
  - **"A level between": not built.** The second lips are on the two nearer levels and fade by size in the pixel shader instead.
  - **Gonads as tubes of mesh: not built.** The resolve adds sheets up; a tube cannot lie under another sheet's milk, which is what stage 8
    found they need, and stage 5 found that tubes bright along both edges read as outlined rings. The shader's gonads already shift against
    the canals as the bell tilts. What a mesh would still bring (rungs inside the tube) is not worth that risk to me; the room is there
    (2.9 ms) if the keeper wants it tried.
  - **A second fringe curtain: not built.** The fringe is not the weakest thing in the picture; the plan had it "last, if at all".
- **The cost: 10.0 ms to 10.5 ms.** North view as the service opens it, P4000, `private_engine`, alternated, three pairs: stage 8 (set `r8`)
  10.02, 9.97, 10.04 ms; stage 6 (set `r6`) **10.54, 10.47, 10.58 ms**; 60.0 a second, 0 gaps, 1,025 MB in all six. South view, one pair:
  10.03 and 10.46. **Room against 13.4: 2.9 ms.** Parts, two rounds alternated (`scripts\cost_2.txt`; the final series are `cost_4.txt` and `cost_4s.txt`), on the first draft: stage 8 10.08, 10.15;
  18 columns alone 10.42, 10.36 (0.3 ms); with the second lips' vertices and no pixels of theirs 11.07, 11.13 (0.7 ms more); all of it
  11.41, 11.29 (0.3 ms more for their pixels). So an arm's vertex costs about 0.07 ms a thousand points of the nearest level, and that is
  where the first draft's 1.35 ms went. The first draft against stage 8, three pairs: 11.35, 11.37, 11.28 against 10.18, 9.98, 9.77.
- **What I saw.**
  - Both views whole at TV size (`r6_north_2560.jpg`, `r6_south_2560.jpg`) and beside stage 8's in crops (`north_r8_vs_r6_*.png`,
    `south_r8_vs_r6_*.png`), the 4K still at 1:1 (`north_4k_r8_vs_r6_*.png`), and 1:1 beside the owner's picture
    (`target_beside_r8_r6_*.png`): every arm has a second scalloped layer inside its hem; arms crumpled under a face-on bell and the arms of
    south's largest animal read as gathered tissue where they were a smooth sheet with a wavy edge. Bells, gonads, fringe: as stage 8's
    (same text). The finished stills equal the last draft's to the pixel (same text, the mesh under its real name).
  - Lit codes of the north still at the 10th/50th/90th/99th hundredth: 84, 128, 185, 229 (stage 8: 82, 126, 180, 226). Pixels over code 215:
    11,574 (9,360); south 12,360 (9,476). Water exactly black at 2,219,464 of 3.69 million pixels (2,220,912: the arms are fuller).
  - The engine's recording (north, HDR, 20 s), four frames in a row at 1:1 on the side-on animal's arms (the last draft's run, which equals the final), beside stage 8's of the same series
    (`engine_r6_four_frames_in_a_row_1to1.png`, `engine_r8_...`): no single pixels flashing; the change from frame to frame lies along the
    hems as before, and there is 1.5 times as much of it (13.6 against 9.0 in the mean of the difference times 8), because there are more
    hems. HDR, every 150th frame, stage 8 of the same series in brackets: over 300 nits 2,165 and 2,103 px in the mean of two runs (1,796 and 1,776), largest patch 579 and 508 px in
    the mean and 1,032 at most (446 and 446; 872), 99th hundredth 165 nits (153 to 156), most 854 (948). The top of the picture is up a fifth
    by area (the arms are denser), still under stage 9's 2,714 px; `Lamp.w` was not touched.
- **Nobody has looked at:** the clip at speed (frames and measures only), so whether the finer frills shimmer on a TV is not known; a TV;
  the 4060; the day and the lamp's two ends; the middle level on its own (no animal in either view is that small: its second lips are smooth
  strips, and the fade was reckoned, not seen).
- **Still reads as drawn** (said plainly): the frills are fine lace drawn in bright hem lines, where his arms have a smooth glassy blade and
  a bold, deeply lobed, milky frill (the lobes' depth is the arm's own model, which this stage may not touch; giving the second lip the
  weight of the large waves changed nothing to see, `processor\near_2x_final_vs_bold_lobes.png`); at three times the size the flounces have
  straight sides; the gonads are still airbrushed loops with nothing inside them; the fringe on a face-on bell is still an even comb;
  half-lit face-on animals are still flat blue discs; a lit bowl from the side is still a frosted cap with a hard bright edge. The thin dark
  line stage 8 saw across some bowls is not the arms: it follows the margin's lobed outline at about 0.8 of the radius all the way round
  (`north_4k_r8_vs_r6_face_on_2x.png`), so it is the under sheet's own drawing; not mended.
- **If the hems glitter on the TV:** the second lip's hem is `roll`'s `(1.0 - 0.45 * two)` in `jellies_light.hlsl`; at 0.70 with 1.6 times
  the sheet's body it is a softer layer with less line (`processor\near_2x_final_vs_denser_lip.png`; drawn on the processor only, not timed).
- **Three things I did that were not the plan's.** (1) I first copied my working copy into an older scratch folder by mistake
  (`scratchpad/jl6`, an earlier stage's): its copy of the tree and its `start/` were overwritten with today's text; that stage's record is in
  `check_jellies_r4`. (2) The first `bring` with a draft imported the live `SM_JellyMoon`, its levels and `SM_JellySpecks` again from their
  unchanged files (same triangle counts in the log). (3) The meshes under work (`SM_JellyMoonR6*`, `SM_JellyMoonR6a*`) stood in the build
  project's folder beside the live one while I built; they are removed again (`drafts\clean_aq_jellies.py`), and their files in
  `assets\jellies\` are left (not read by anything).
- **To publish:** `Content/Aquarium/Jellies` of the build project. Changed: the meshes `SM_JellyMoon` (39,616 triangles for 36,672) and
  `SM_JellyMoon_L1` (8,480 for 6,432), about 0.16 MB more on disk; the material `M_JellyMoon` (the others rebuilt as they were); no texture, no service
  file. Mesh and material together. Give the lead the south view's rate and the 4060's memory before and after.
- **Pictures, the clip, scripts, drafts, every timing series, the text I started from and the text as it ends:**
  `C:\Users\Greg\sm-aquarium\renders\check_jellies_r6\` (`pictures\`, with `jellies_r6_north_engine_12s.mp4`, a viewing copy of the
  recording; `processor\`; `scripts\edit.py`, `edit_a.py`, `edit_t.py` and `final.py` make the final text from `start\`). Stills
  `renders/unreal/jellies_r6_n`, `jellies_r6_s`, `jellies_r6_n4k`. Private-project sets: `r6` (final), `r6_d1` (first draft), `r6_d2` (the
  last draft, equal to the final), `r6_pA`, `r6_pB` (the parts), `r8`, `r5` (what is live).
- **Left:** stage 7. The plan has dated lines from this stage in section 2 and in stages 6 and 7.

## The lamp, the specks, the opening (owner, 27 Dec)

Asked: "where the blacklight element is placed ... a bit more verisimilitude"; "particles ... should scintillate more -- they are uv illuminated after all"; "jellyfish shouldn't all start in the middle of the tank, but all over, and at varying distances".
- **The lamp is a bar of black light above the water along the top front of each tank** (`lamp` in `scene/jellies.json`; `bars()`, `_bar()` in `world/jellies.py`): 22 cm over the surface, 15 % of the depth back from the glass, the tank's width less 6 % at each end, aimed 30 degrees back from straight down, beam cos^1.2, soft over 5 cm. Each piece of it lights as the square of the distance, the water takes 0.45 a metre (UV-A, Kd(380) is 0.02 to 2.3 /m from clear ocean to turbid coast), 30 % is scattered everywhere; scaled to 1 on the tank's mean, so the exposure is as before. Top of the tank about 1.8, bottom 0.58, front 1.2, back 0.57, at most 3.9 just under the bar (an animal's is held at 2: brighter went white in the grade). It is not drawn: exhibits hide the fixture above the window, and the brief says no lamps in view. A size change moves it in some seconds.
  Why there: our own reading of the New England Aquarium's photo (water brightest at top centre, 0.024 blue, against 0.0075 median and 0.002 in the corners: `research_notes/Aquarium views/jellies-glow-reference.md` §4, §6 "one narrow violet source from above and slightly in front"); jelly galleries hang their lamps over the water out of sight (NEAQ moved its luminaires above the water, out of view; older galleries used lights "up high to emulate sunlight"); Monterey's coloured jelly tanks are lit from soffits behind (not a black light, and the brief has no lit back). The reference film shows the same blue haze above the animals.
- **In the picture:** the world sends each animal's light at its middle (texel 7 w) and its slope (texels 8-10 w, contract §0). The bell's sheets take the middle's light (its gel adds up only if every sheet of one animal has the same weight: varying it per vertex made black holes), the lamp side of the gel and the sheets turned to the lamp are brighter (`Lit`, which replaced `Mid`), the arms and threads vary along their length towards and away from the lamp (`Lamp.x` of the look, at most e^1).
- **The specks** (`_shine`): each is a flake that tumbles at 1.2 to 3.6 radians a second; its glow follows the lamp where it is and how squarely it lies across the beam (0.7 to 1.3), and 70 % of them are flakes that throw the lamp's light at a standing viewer for a moment when they turn just so (up to 16 times, 50 to 130 ms: `glint` in the scene file); a glint is a little whiter. Brightness is sent x 25 (it was x 100 and clamped at 1 in the shader); the shader's own glint of the big ones is gone. Count and sizes unchanged.
- **The opening:** they were put evenly in the box's volume with 15.6 cm kept from every wall. Half of a box is its back half, and from 1.5 m in front the back wall is seen at 0.56 of the window: so 40 % of them opened in the two middle cells of a 4 x 3 grid of the picture, 8 % in its top or bottom quarter, none within 13 cm of the glass. Now every other one is put on a line of sight through a point picked evenly on the tank's front, at a distance picked evenly along the part of that line inside the tank, the rest anywhere in the water; 1.05 of its own radius from the walls; the best of 8 for room as the eye sees it (across the picture and in depth). Eight seeds: 51 % in the outer picture (was 33 %), 26 % in the top or bottom quarter (was 8 %), depths 6 cm to 1.07 m, median 0.30 m (was 0.57). It holds as they swim: 40 % at 10 s, 52-58 % after 40 s, which is where the old opening's animals also got to by themselves. The eye used is where one stands at the window (1.5 m, 6.5 cm down), never the viewer's own, so the world is the same whoever looks.
- Seen: an Unreal still as live (`renders/unreal/jellies_lamp27/0000.png`) and a 4 s clip from the opening drawn by the shaders' own text on the processor (`jellies_shader_check`), beside the reference film: glints rise from about 55 to 150-160 of 255 for some 3 frames at 30 a second. The owner has not seen them.
- **Black water (owner, 27 Dec, 23:2x: "dark navy I'm pretty sure is just wrong ... almost perfectly black except for the flecks that catch uv and the creatures"):** `jellies_water.hlsl` returns 0. Before, its blue floor (0.0006, 0.0018, 0.013, lifted towards the top) went through the grade's pow(1/2.1) to about (9,15,38) at the top, (7,12,31) in the middle, (4,6,16) at the bottom of 255; darkest pixel 12. Now the water is 0 and 80 % of a still is 0-1; more than 120 px from anything lit the 99th percentile is 1, the most 2; within 10 px of an animal the bloom's glow reaches about 10. Nothing else lifts black: no fog, sky light, GI or reflections in the level (`post()`), the grade maps 0 to 0 (its grain adds at most half a step), the HDR pass scales the SDR picture (0 stays 0; a dither of half a 10-bit code), the stream is BT.709 limited range and tagged so. Still: `renders/unreal/jellies_black27/0000.png`.
- The check tool drew every animal with its centre as the third value the vertex shader hands on, whatever the shader sent; it now draws what the shader sends.

## Live (24 Dec, 19:38)

**In the dropdown as "Aquarium, glowing jellyfish"** (preset `aquarium-jellies`), published in Live_a by the reef's lead. Tried for a minute on both Lab screens: 60 fps, opened from the reef in 10 s, a step of the world 2.9 ms middling and about 7 ms the hundredth. Record 0233b42fb, menu entry bfc580342, rounder arms bf07473d1. The first good still: `~/.local/share/screen-machine-jellies/look/unreal_first.png`.

**The blur (owner, 24 Dec 20:3x: "weirdlty blurry"), fixed and live 21:08 (e8b37a7c9).** With two screens the picture was drawn at 1280x720 and stretched, and the engine's smoothing over several frames (TSR) made fog of see-through layers that move apart. `lines: 1440` and `render: {r.AntiAliasingMethod: 1}` in `aquarium/exhibits/jellies.yaml`: all of it is drawn, and smoothed within each frame. Two windows: 60 fps, 6.0-7.3 ms of the desktop card (the reef right after: 14.7), one run. Judge sharpness in frames of the live stream in motion, never in a still: a still gives the smoothing time to settle.

To do:
- (Seen before 21:00: at the opening the water went from the level's blue to the drift's colour in some 15 s. Not there in the run after the blur's fix; the service sends the first tint at once.)
- Dots along the arms' folds, which the sharper picture showed: a fold squeezes the torn strips to less than a pixel, and each pixel hit another one. Now their mean is drawn there (`lost` in `jellies_light.hlsl`), and the loose threads have their own direction and ride the frills only a little. A few faint dots are left, seen at four times the size. Live since 22:19 (b3e7e2e30): two windows 60 fps, 8.1 ms, one run; that run's stats said 129 late frames against 4 at 21:09, cause not known. Found by drawing sheets and loose threads apart (`jellies_still --steps level --vector Arm=...`), after three wrong guesses. No `ddx`/`ddy` in these shaders: `jellies_shader_check` knows `fwidth` only.
- A black hole in a bell now and then (owner, 25 Dec, 00:22): a bell pressed on the glass. The points are its inner sheet and stop at the glass; the outer skin lies up to 0.17 of a radius further out, went through, and the camera, which draws from the glass on, cut it off. The inner sheet, which takes light away, was left alone there. Now `jellies_place.hlsl` moves everything by one rising curve that never reaches the glass, so the gel is pressed flat. 410 looks at bells within 2.5 cm of the glass: 104 holes before, 0 after. `jellies_shader_check` draws from the glass on since then, so it would show such a hole.
- Some pinched folds in the arms close up.
- Tank size 3 (one merged tank, 64 animals) has never been tried; the settings have not been moved on a real screen.
- A moving clip as one review card, once the owner has had a look.

## Now (24 Dec, 11:00): the real scene is being built; the live page has stopped

The owner, 10:40: why test in artifacts "rather than just building the scene so that you get the benefits of the same logic that other scenes are using?" So no more work on the page. What it settled goes into the service and Unreal.
- **The contract is `jellies-contract.md` section 0.** Older sections of that file, and the 576-point animal, are out of date.
- **The tank is a box behind the glass, and the screen is its front face.** Owner, 10:35: the animals "don't all need to be in view at all times... they should explore the available tank"; the tank may be the screen's size or larger. So two settings: `tank_size` (1 to 3 times the screen) and `how_many` (1 to 24). Nobody is steered back into view.
- **Travel (fixed in the page's last version, 24, kept in `~/.local/share/screen-machine-jellies/page/`):** the steering was reversed. A harder squeeze pushes that side of the rim forward, so the outside of a turn squeezes harder and the inside first. With less drag: 0.10 to 0.15 bell widths a second, as in the papers.
- **Workflow `wf_c69fbe60-17e`** builds it, and commits nothing: one agent the world (`world/jelly_sheet.py`, `world/jellies.py`, `scene/jellies.json`), one the meshes and shaders, then the level and the still tool.
- **Written by the session itself, in test:** a scene's own settings reach its world (`world.setting(name, value)`), and a record may name a light of its own (`light:`). The scene's record, preset and picker entry are a second part that goes in only with a published level. `wip/jellies/scene.patch` is replaced by these.
- **After that:** the engine jobs through the lead's queue, a look at the stills, a moving clip for the owner.

## Where it stood, and what the page taught (24 Dec, from 04:15)

**The movement is being settled in a live page, not in Unreal yet:** `research_notes/Aquarium views/prototypes/jelly-silk/jellies-live.html` (open it in a browser; it needs nothing else). The owner judges it there. Do not build the world, meshes or points layout further until they like the stroke.
- **The animal:** a bell of 32 x 10 points, four arms of 28 x 5 and 32 fringe strands of 11, as soft sheets (1,232 points, not the contract's 576). It replaces the 16-meridian frame of `jelly-bell/`.
- **The stroke** is table 1 of `jellies-motion.md`: crown still, rim closing most and last. An even squeeze pinches the crown into a knob and looks wrong whatever the water does.
- **What drives it:** each piece of the bell pushes on the water it sweeps through (speed squared), nothing else. No squeeze, no travel: `node cause.js jellies-live.html 28 0 0` shows it. Each beat throws a rolling ring, a second is held under the bell; arms, fringe and specks feel both.
- **Turning** comes from a harder squeeze on one side, about 7 degrees a beat.
- **Compare with film like this:** `dump.js` then `strip.py` lay one beat out in 15 moments; lay real footage out the same way and look at both. That found in one look what an hour of tuning had not.
- **The owner so far:** v1 "smooth enough", but flailing, bouncing off the edge, rims too neat; v2 "the contraction CAUSES the propulsion"; v3 "why don't the tails follow it rapidly, elastically", "the whole hydrodynamics... doesn't look real". v4 "wispier and more floaty and a bit more elastic... but you shouldn't be relying on me for this": judge it against film before showing it. v5 is that.
- **The tails (v5):** the numbers are in `TAIL` at the top of the page: how far arms and threads give, how easily they slip lengthwise, how rough the wake is. The arms are drawn as torn streamers with loose threads; Unreal's arm material needs the same.
- **Rhythm (v6):** owner, 24 Dec: "some jfs pulse more rapidly in succession to achieve velocity, then relax. yours are too narrowly rhythmic". Each animal has a store of strength (`MOOD` in the page): it cruises, sets off in 3-7 quick beats when rested (sooner if it must turn or needs room), is spent, glides, and recovers. `node rhythm.js jellies-live.html 60 3` prints every gap, stroke and speed.
- **Rim threads (v6):** they were braced to the bell and drawn with a fixed curl, so they stood like hairs. Now limp, nearly weightless, pulled by the water where they are, and slack when pushed. Heavy threads act as a sea anchor and halve the speed: keep `TAIL.light` high.
- **v7 (owner, 24 Dec):** "weirdly angular and stuck on" (the arms' cut tops), "much larger than life", "the bell trails... just follow the motion of the bell and the propulsion", "absolutely silky smooth. no jerking". So: the four arms start as one tube, the mouth; the view is life size (nearest bell about a ninth of the width, most 6-10 %); the hem is one skirt of 1,300 drawn threads; force and gel are smoothed (`node smooth.js jellies-live.html 20 5` measures shake).
- **Cost and pace (v7):** 45 steps a second of 3 parts, a curve drawn between them; if the machine is busy it slows evenly and never skips. The tab's title shows frames a second and speed: 55-60 and 100 % with 12 animals in the owner's browser. Below 45 steps the animals swim slower.
- **Particles (v8):** owner: "some particles (at differing depths) which catch the uv too, mostly very fine ones, but show the currents", then "too many... half as much, and none so large". 4,500 fine specks through the depth of the tank, carried by the same water as the animals (`NS` and the point-size cap in the page).
- **The arena (v9):** owner: "within a few seconds all the jfs have left the visible arena". The arena is now what the window shows (`TANK`, sized from the window's real shape); the tank's water leans inward near the edges (`INWARD`), resting animals sink slowly (`SINK`). Steering alone cannot bring back a spent animal. `node inview.js jellies-live.html 90 0,1` gives each bell's share of time in view: 77-100 %, none gone.
- **Rim threads (v10):** owner: "your bell wisps still don't properly express the physics of movement. they trace their path through the water and the prevailing current. RESEARCH IT". Done: `jellies-motion.md` 4e. The threads are now limp lines carried by the water where they are, held only by tension, in the flow the moving bell wall makes (class `Skirt`, function `hold`, options `SKO`). They no longer pull on the bell. `node spikes.js jellies-live.html 20 5` lists the sharpest twitches and what happened then; that found a slack link snapping taut and a three-step tick in the cached water. The arms still use the older sprung sheets.
- **Locks (v11):** set beside the owner's still, the skirt was an even pleated sheet. The drawn threads now lean towards their lock's middle as they go out, each lock has its own length, and the skirt is brighter (the fringe's vertex shader in the page; drawing only, the 32 simulated strands are unchanged). Unreal's thread material needs the same.
- **The owner's review** is queued on the page "Aquarium review" (card `jellies-wisps-10`; the answer appears as `answers/jellies-wisps-10`). Do not end a turn on a question; read the answer at the next stage.
- **The points message is in the tree and in the build session (lead, 24 Dec, 05:36; plug-in commit 69f98cbdc):** `SMShape`, `SMPointsTexture` (the asset class a material names is `SMPointsTexture`), the row width in the header's flags (up to 2,048 points; only rows in use are uploaded), and `mpc:<View>.<Name>` for a view's own collection `/Game/Aquarium/<View>/MPC_<View>`. It compiles and runs without a fault, but **no SHAPE has been sent to a real Unreal yet: that first try is the jellies'.** The handover copies (`wip/jellies/plugin`, `link-service.patch`) are removed; `wip/jellies/scene.patch` (picker entry, lamp setting) still waits for the level.
- **The page rests by itself (v11, 05:30):** it took half of the RTX 4060 from the Lab's reef (23 frames a second instead of 47-50). Nothing is drawn or stepped while the tab is hidden or after 5 minutes without mouse or keys (`?rest=minutes`, 0 never); any movement goes on. Checked headless (`rest.py` in scratch) and on the desktop.
- **The animal in the service's own code (24 Dec, 07:40): ported, by the port's own checks.** `jelly_sheet.py` (numba, about 1,500 lines) steps the page's animal (live 11) and equals the page on every value at every step in the recorded scenarios (open water, the tank, two animals passing, the knobs, the arena's limits; 7,050 animal-steps). One animal costs about 1.9 ms a step on the builders' cores under load, 1.5-1.6 with the C library's maths (then it differs from the page by under 3e-11 bell radii). At 45 steps a second that is about 85 ms of one core each second for an animal: twelve animals need more than one core, so two processes, or fewer steps. The workflow's agent was cut off by the usage limit after writing this and before reporting; **I have not rerun its checks.** Code, notes and the runs' output: `~/.local/share/screen-machine-jellies/port/` (not in git: it carries ports of V8's maths, which are third-party; the service's copy should use the C library's and drop them). It follows live 11; the page has moved on since (next bullet), so it is ported again after the owner's yes.
- **The owner, 24 Dec 09:20-09:25: "lots of pulsing, no locomotion", and on the card "can't tell. need to see moving".** Measured in live 11 (`loco.js`, `loco2.js` beside the page): a beat carries an animal 0.1-0.3 bell widths, 0.07-0.10 widths a second (the papers: about 0.1-0.14 a beat and 0.10-0.13 a second for moon jellies, so the beat is right and the speed a little low). The real fault: over 150 s every animal measured (4, 5, 10, 11) ends at a limit of the arena (side edge, front or back), still beating, its own swimming cancelled by the water that leans inward there; forward progress along its axis about nil for a minute and more. **Cause: the steering was the wrong way round.** `beat()` squeezed the inside of a turn harder; a harder squeeze pushes that side of the rim forward, so the animal turns away from it, and the separate steering push (`SWIM.steer`) had the opposite sign and mostly cancelled it. In still water, wish 90 degrees off (`turn22.js`): squeeze reversed, 4 degrees a beat with that push off and 2 with it on. Fixed in live 13 (`edit23.py` in scratch, not yet in the repo's page): the outside squeezes harder, the inside squeezes first (as Costello 2024 describes), the push agrees with it (`SWIM.steer` -1.6); 6 to 9 degrees a beat. Second cause, too slow: drag `cd` 1.3 to 0.45, `still` 0.1 to 0.03, `row` 8 to 11. Three animals over 90 s now make 1.3 to 2.5 bell widths every 15 s, 0.10 to 0.15 a second, nearly all along their own axis, and none stalls. Still to run: all twelve in view (`inview2.js`), smoothness of animal 3 (animal 5 is smooth); then the page, a clip and the card. The next card carries a moving clip (`clip2.py`): the review page plays `kind: "video"`; one question of about twelve words, one clip.
- **Where the eye stands** (the owner to the keeper, 24 Dec 09:25 and 09:35, about the indoor tanks: "the face of the screen should BE the front face of the tank"; the point of view should be "standing in front of the screen", not the centre of the room). The jellies' level follows it (my reading: this is an indoor tank): `panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`, as the keeper's tanks use. Live it needs a per-scene eye strength in the exhibit record, which the keeper has asked the reef's lead for. The live page is one flat window at life size and does not change.
- **Unreal jobs go through the lead's queue** (24 Dec): `aquarium/tools/unreal_jobs.py add jellies --minutes 6 --who "jellies" "jellies_still --steps materials" ...`, then `wait <id>` in the background (`WORKING_ON_PC22.md`). Never take the lock directly. The day's plug-in build takes the jellies' pieces as committed in 518c06b79.
- **A record file for each scene** is in (bada20467): `aquarium/exhibits/<name>.yaml`. The jellies' own file goes in when its level is in a published slot.
- **The scene switch** is refitted on c4fd098df and handed to the reef's lead to commit (`wip/switch/`).
- **The builders' work** (24 Dec, all five done; nothing has run in Unreal). Keep: `service/glow.py` (the slow drift of the lamp's colour), `wip/jellies/scene.patch` (picker entry and colour setting), `service/shapes.py` (the points link, now in the plug-in too). Rework to the soft-sheet animal: `service/world/jellies.py`, `tools/jellies_export.py`, `unreal/Shaders/jellies_*.hlsl`, `scene/jellies.json`.
- **Known gaps before Unreal:** `SMParams.cpp` cannot set `MPC_Jellies` yet (nobody has done it); the old world's step was over its 6 ms at worst; the lines' white must not follow `max(Tint)`; the preset lands last, after the map is published.

## The film to match (the owner's own reference, 23 Dec, 23:45)

"Blacklight Jellyfish in 4k", Pall Sigurdsson: https://www.youtube.com/watch?v=tskL3a7jxxE (look, never copy). The owner on our first clip: "it's..._ok_. it's not especially sinuous, graceful or elegant, but it's plausible."
**Judge every clip beside this film, moving, not beside a photograph.** Seen in it, moon jellies at 24-31, 56-65 and 89-92 s (the film may be slowed; the look is what counts):
1. **They glide far more than they beat.** The big one at 24 s crosses the picture for four seconds and hardly changes shape. A beat is one slow squeeze, then a long rest. Ours pumped without a pause.
2. **The arms carry the grace.** Sheer veils 1 to 2 bell widths long, trailing where the animal has been, in long S-curves, each its own way, with a curl or a loop at the end. They hardly notice the beat. Their ruffles are few, soft and uneven.
3. **The bells are never neat domes.** Saucers, sagging or kinked to one side, a notch or a fold in the rim, slow to change. No two alike.
4. **Every angle:** many face-on with the four rings and the canals, some edge-on like a leaf, some upside down. They overlap and trail across each other.
5. **The fringe hardly shows.** A thin bright outline does the rim. Ours was heavy hair.
6. **Light:** dense and milky in the middle, almost nothing toward the rim, then the bright line. One hue at a time; near the lamp much brighter than far from it.

## Resume here (23 Dec, 23:00; the VS Code window was about to be reloaded)

**Done**
- All four research notes are written: `jellies-glow-reference.md`, `jellies-motion.md`, `jellies-mesh-prior-art.md`, `jellies-deformation.md` (all in `research_notes/Aquarium views/`).
- **A moon jelly that moves and glows**, drawn on the processor: `research_notes/Aquarium views/prototypes/jelly-glow/` (`glow.py`; `bell.py`, `world.py`, `film.py` are a copy of the research prototype from 22:40 with
  two changes in `world.py`: the arms are rooted below the stomach, and `under()` keeps them from going up through the bell). One beat was looked at as eight stills, and a group of five as one still: dome, horseshoes, fringe and
  frilled arms read like the owner's picture. No film has been watched yet, and the owner has not seen any of it.
- The scene switch is written and tested, **not committed**: `aquarium/handover/wip/switch/switch.patch` (untracked copy; the working folder is `S/switch/`).

**Was running** (S = `/tmp/claude-1000/s/315004999854/scratchpad`)
- The first film, 10 s at 60 a second: PIDs 517129, 517130, 517131, writing `S/clip/out/one-0.mp4` and `one-1.mp4`, joined into `S/clip/out/one.mp4`. If it died: `S/clip/film.sh one 10 one 60 1280x960 1.25`.
- **Subagents and workflows: none.** The research workflow (`wf_151100fa-d6a`, four agents) finished at 23:00 and all four notes are committed; nothing to restart.
- The deformation note says the stroke is too strong (the rim closes 39 %; footage about a quarter, moon jellies 15-18 %): lower `strength` before the next film.
- Otherwise nothing. Its final `prototypes/jelly-bell/` is newer than the copy in `jelly-glow/`; compare the two `world.py` before going on.

**Next, in order**
1. Look at frames of `one.mp4`, copy it to `C:\Users\Greg\Pictures`, open it with explorer.exe. The owner was promised a clip before anything goes into Unreal.
2. The switch: the reef's lead messages when to commit it, about half an hour after the new sea is live and steady. Before committing: check that the patch applies, run `test_service`, `test_link` and `test_the_runner` on the tree as it
   is then, commit only the patch's paths, push. The lead restarts the service.
3. A film of the group; the green-rimmed crystal jelly from the same bell; then the mesh, the glow material and the strands in Unreal.

**The big tank's record** (4c4bc2dcc, for the switch's `EXHIBITS`): world `aquarium.service.world.bigtank:World`, cast `aquarium.service.world.bigtank:Cast`, events `bigtank.EVENTS`, files `aquarium/scene/big-tank.json`, scale 1.0,
eye_back 2.5, eye_drop 0.2, map `/Game/Aquarium/BigTank/BigTank` (not built yet).

**As it was at 21:45**
- Research, four notes to come in `research_notes/Aquarium views/`: `jellies-glow-reference.md` (the Boston tank), `jellies-mesh-prior-art.md`, `jellies-deformation.md`, `jellies-motion.md`.
- `aquarium/service/world/jellies.py`: a first simulation (bell as a bending curve, two-roll water, trailing strands). It runs but has not been judged; expect it to change with the research. Nothing uses it.

**Agreed with the reef's lead (23 Dec)**
- No edits to the Unreal plug-in in the tree until the sea is published. The strands' message is written as new files, with the smallest hooks into `SMProtocol.h` and `SMStateLink.cpp`, in scratch until then.
- Look at how the anemones use the "species" feed first: it may do for the bells.
- Stills are fitted into the Unreal queue when the mesh and material are ready. The switch's design goes to the lead before any edit to `config.py`, `__main__.py`, `runner.py` or `publish.py`.
- One niced process at a time on cores 14-19.
