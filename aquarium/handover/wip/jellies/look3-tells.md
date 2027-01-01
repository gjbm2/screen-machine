# Jellies, the third look: the tells. Why ours reads as drawn, in numbers

1 Jan 2027, evening. A study only: no file of the scene was changed, no Unreal job queued, nothing committed.
Ours: `C:\Users\Greg\sm-aquarium\renders\unreal\jellies_look_n3\0000.png` (2560 x 1440, the builder's third round, 17:24). The owner on it: "still doesn't look very realistic -- too synthetic".
The owner's target: `C:\Users\Greg\sm-aquarium\review\jelly-target.png` (554 x 554; his, never in the repo).
Real: ten photographs of moon jellies in dark tanks from Wikimedia Commons, one close-up of an arm, and one frame of the black-light film (list at the end). They are in scratch only.
Everything of mine is in `S = /tmp/claude-1000/s/881950641706/scratchpad/jl4/tells/` (a reboot clears it: copy what is wanted). Scripts `S/code/`, numbers `S/out/`, the faked pictures `S/fakes/`.

**V** = measured or looked at by me. **G** = my reading. W = the bell's widest width in that picture; lengths are pixels and a share of W.

## 0 In short

1. **Ours is grey.** Middle saturation of one animal: ours 0.13 to 0.17, photographs 0.45 to 1.0, target 0.50. In the target and in 9 of 11 real pictures the dim parts are strongly coloured and the bright parts paler; ours is the same pale grey at every brightness. That, with the lines, is the X-ray. Faking one lamp's hue (strong where dim, pale where bright) is the biggest single step.
2. **Every animal is at one distance.** In a real crowd the step at the silhouette runs from 0.35 to 3.6 % of W between animals of one picture (7 to 10 times) and the bell's light 4 to 18 times, together. Ours: 1.9 times and 3.2 times, and not tied to distance. Faking it gives the frame a depth at once.
3. **The bell is a shell, not a body.** In four of six real side views the light climbs from the silhouette to the inside over 14 to 19 % of W. Ours is at the inside's level within 0.5 % of W and then flat, with spikes. The target has a third form: a bright line, then a fall to 0.4 of the inside by 5 to 8 % of W. Ours has neither the climb nor the line and fall.
4. **The same fine lines on every animal.** Fine contrast inside the gel (at 1 % of W): ours 0.05 to 0.15 on all six animals at every angle; seven real pictures 0.007 to 0.024, three where the canals show 0.04 to 0.08, one 0.24.
5. **No light outside the silhouette.** At 1 / 2 / 4 / 8 % of W outside: ours 0.15 / 0.11 / 0.07 / 0.05 % of the edge's light; photographs (middle) 1.6 / 0.8 / 0.5 / 0.2 %. Seven to ten times less. But faked at the real level it hardly shows in an SDR still.
6. **Three things I expected to be tells are not, by the numbers:** the sharpness of the nearest animal's edge (ours 0.65 to 1.2 % of W, sharp photographs 0.35 to 0.8 %), grain, and how regular the canals and gonads are (ours varies as much as the real ones).
7. **The target is not a photograph either.** It is as line-rich as ours (0.11) and crisper than any real picture (edge 0.37 % of W). What it shares with the photographs, and we lack, is 1, 2 (as blur discs), 3 and 5.
8. All five faked together, gently, on our still: the whole frame reads as a photograph of a tank (`S/fakes/whole_ours_above_together.png`). The arms still read as paper strips and the rings as drawn: those are form, not light.

Not done: nothing moving, nothing in HDR or on a TV, one still of ours (the builder is still changing it), and every "how much it buys" is my eye on stills.

## 1 How it was measured (the same for every picture)

`S/code/tells.py`. Each picture is taken as sRGB and turned to linear light. The water's own level (an empty patch) is taken away. One animal is cut out by a threshold 10 codes over the water, closed and filled.
- **Tones:** display codes (0 to 255) of the animal's pixels. "Flat16" = the largest share of them inside any 16 codes. "Stops" = log2 of the 99th over the 10th hundredth, in linear light.
- **Edge:** up to 240 lines across a clean stretch of the dome's silhouette, each lined up on its steepest rise. Step = distance from 10 % to 90 % of the rise. Glow = the median line's light at 1, 2, 4, 8, 16 % of W outside, over its peak.
- **Crown to silhouette:** one hand-placed line from inside the bell out through the silhouette (`S/code/lines.py`). "Rise" = how far inside the silhouette the light first reaches 80 % of what it is 20 to 40 % of W inside.
- **Fine texture:** a patch of gel away from the gonads, every animal resampled to W = 400 px. Contrast (rms over mean) in four bands of about 0.5, 1, 2 and 4 % of W.
- **Colour:** saturation (1 - least / most channel) of the animal's pixels over code 40; its 10th, 50th, 90th hundredth; the dim third against the bright tenth; spread of hue.
- **Grain:** what is left of a patch after a soft copy is taken away, in codes.
- **Near to far:** the edge step and the bell's middle light for each animal of one picture (`S/code/nearfar.py`).
- **Regularity:** `S/code/regular.py` (section 2.8).

Limits (V): the W values are read off a grid by eye, about 5 % either way. In r01, r02, r03 and r05 the cut-out runs into neighbours or haze, so their tone rows are rough; their edge, glow and texture rows are local and hold. r04 and r06 have lit water, taken away as a smooth field. The photographs are JPEGs at 2 to 6 times our scale; grain and step are given at their own size and as a share of W. The film frame is 720p and compressed. What each measurement sat on is drawn in `S/out/dbg_*.png`.

## 2 The numbers, side by side

Ours = six animals of the still (side view, face-on, small left, right, bottom-left, top). Real = r01 to r10 and one film frame.

### 2.1 Tones of one animal

| | flat16 | of the bell | 10th | 50th | 90th | 99th | stops | at 250 or more |
|---|---|---|---|---|---|---|---|---|
| target | 0.16 | 0.14 | 32 | 99 | 195 | 234 | 5.9 | 1.0 % |
| ours, side | 0.17 | 0.22 | 43 | 132 | 185 | 226 | 5.0 | 0 |
| ours, face-on | 0.37 | 0.49 | 59 | 83 | 130 | 174 | 3.3 | 0 |
| ours, the other four | 0.16 to 0.24 | 0.18 to 0.30 | 57 to 74 | 99 to 123 | 148 to 187 | 186 to 222 | 2.9 to 4.1 | 0 |
| real, clean singles on black (r07 to r10) | 0.17 to 0.24 | 0.19 to 0.32 | 16 to 23 | 47 to 122 | 96 to 170 | 124 to 188 | 5.3 to 5.9 | 0 |
| real, the other six and the film | 0.12 to 0.26 | 0.17 to 0.28 | 11 to 68 | 38 to 171 | 76 to 214 | 87 to 234 | 3.8 to 6.8 | 0 to 78 % |

- **How much is one flat value:** side views are inside the real range. Face-on ours is not: 37 % of the animal, 49 % of its bell, inside 16 codes, against 26 % and 32 % at most in the photographs (V).
- **The floor is the bigger difference:** our dimmest tenth sits at code 43 to 74; on black water the real ones sit at 11 to 36 (the two in lit water 45 and 68). A real animal fades into the water through dim arms, fringe and haze. Ours is cut out: nothing in it is nearly dark. Range: ours 2.9 to 5.0 stops (middle 3.4), real 3.8 to 6.8 (middle 5.2), target 5.9 (V).
- Nothing of ours is burnt any more (0 at 250 or more); the cameras burn up to 15 % (and 78 % in one over-lit blue picture).

### 2.2 From the silhouette into the bell

Chart: `S/out/profile_clean.png` (red ours, yellow target, blue photographs; light as a share of the light 20 to 40 % of W inside).

| | rise to 80 % of the inside | light at 0.5, 1, 2, 3, 5, 8, 12 % of W inside, over the inside's |
|---|---|---|
| ours, side | 0.5 % of W | 0.83 0.97 0.98 0.91 0.85 0.86 1.58 |
| ours, top | 0.0 | 1.53 1.78 1.84 1.98 1.59 1.31 1.07 |
| ours, small | 0.1 | 1.14 1.32 1.28 1.21 1.15 1.65 1.90 |
| target | 0.5 | 0.80 0.86 0.72 0.56 0.42 0.39 0.80 |
| r07 Schönbrunn 3 | 14.4 | 0.25 0.29 0.34 0.43 0.54 0.56 0.62 |
| r08 Schönbrunn 8 | 15.6 | 0.54 0.64 0.62 0.57 0.57 0.66 0.70 |
| r09 Schönbrunn 12 | 18.8 | 0.17 0.22 0.28 0.32 0.40 0.56 0.61 |
| r06 auge24eu | 14.8 | 0.56 0.65 0.64 0.60 0.55 0.50 0.57 |
| r01 black light (phone) | 0.1 | 1.12 1.20 1.11 1.07 1.09 1.09 0.86 |
| film, black light | 0.2 | 0.91 1.00 1.01 1.00 0.97 1.06 1.03 |

- **Two real kinds (V).** Lit from the side on black, the gel is a milky body: 0.2 to 0.6 of the inside at the silhouette, rising smoothly over a sixth of the bell, as the way through a ball does. Under black light (r01, the film) it is an even glowing sheet with a clean edge, flat inside, and smooth.
- **The target is a third kind:** a line at the silhouette, then a fall to 0.4 within 5 to 8 % of W, then organs. The earlier note measured the same (peak to plateau 2.2 to 1).
- **Ours is none of them.** It steps to its plateau in half a percent, has no brighter line on side views (edge over plateau 0.85 and 0.94; on the other four, where the plateau is the faint gel, 2.7 to 4.6), no fall behind the edge (0.83 to 0.91 at 3 to 6 % of W), and then spikes of plus 50 to 100 % where lines cross. That profile, a flat top with needles, is what "a diagram" is in numbers (G).
- Across an arm, hem over middle: ours 2.1 and 2.6, target 3.1 and 4.2, a real arm close up 4.4 (`S/out/profile_across_arm.png`; two lines each, by hand) (V).

### 2.3 The sharpest edge

| | step, px | step, % of W |
|---|---|---|
| target | 1.25 | 0.37 |
| ours, six animals | 1.5 to 2.75 | 0.65 to 1.22 |
| real, in focus (r01, r03, r05, r07, r08, r10) | 6.5 to 16.5 at their size | 0.35 to 0.81 |
| real, soft (r02, r04, r06, r09, film) | | 1.0 to 2.9 |

**Not a tell for the nearest animal (V).** As a share of the bell our silhouette is as soft as a sharp photograph's, or a little softer. Nothing is gained by blurring the whole picture (fake 7 below: no change I could see).

### 2.4 Nearest to furthest, in one picture

| picture | step at the silhouette, sharpest to softest animal | bell's middle light, brightest to dimmest (linear) |
|---|---|---|
| ours, 6 animals | 0.65 to 1.22 % of W: **1.9 times**, not by distance | codes 148 to 85: **3.2 times**, not by distance |
| r03, 7 animals | 0.47 to 3.4 %: 7 times | codes 87 to 23: 11 times |
| r01, 3 animals (black light) | 0.35 to 3.6 %: 10 times | codes 86 to 22: 12 times |
| r04, 3 animals (a fourth's step read 2.75 % off haze: not counted) | 0.70 to 1.33 %: 1.9 times | 4.4 times (4 animals) |
| r10, the animal and one behind it | 0.81 to 1.54 %: 1.9 times | codes 51 to 18: 5.5 times |
| r13, a crowd (1920 px copy; boxes by hand) | not measured | near 0.21 to 0.45, ghosts 0.025 to 0.03: 8 to 18 times |
| film, 2 animals | 0.81 to 1.78 %: 2.2 times | 0.7 times |

In the photographs soft goes with dim: the animal behind is both (V). In ours the six differ a little in brightness by the lamp, and not at all in sharpness. The keeper's "every animal is equally sharp and equally bright whatever its distance" holds.

### 2.5 Glow outside the silhouette (share of the edge's peak)

| | 1 % of W out | 2 % | 4 % | 8 % | 16 % |
|---|---|---|---|---|---|
| ours, six animals | 0.11 to 0.18 % | 0.08 to 0.12 | 0.05 to 0.08 | 0.03 to 0.06 | 0.02 to 0.05 |
| target (teal water, rough) | 0.7 | 0.5 | 0.4 | 0.2 | 0.1 |
| real: r02, r03, r05, r07, r09 | 1.0 to 3.4 | 0.7 to 1.3 | 0.15 to 1.1 | 0.08 to 0.8 | 0.07 to 1.7 |
| real, lit water: r04, r06 | 3.0 | 1.1 to 1.8 | 0.6 to 0.9 | 0.2 | 0.03 to 0.1 |
| real, none: r01, r08, film | 0.1 to 0.3 | 0.1 to 0.2 | 0.1 to 0.2 | 0.04 to 0.2 | |

Seven of ten real pictures carry about 1 % of the edge's light a hundredth of a bell outside it, with a long tail (still 0.2 to 0.8 % at 8 % of W). Ours has a tenth of that. Three real pictures have none. (r10's row is left out: its rim hairs lie in the way.) A tail that long is haze in the lens and the water, not a tight bloom (G).

### 2.6 Fine texture inside the gel (contrast, rms over mean, at W = 400 px)

| | 0.5 % of W | 1 % | 2 % | 4 % | coarse over fine |
|---|---|---|---|---|---|
| ours, six animals | 0.030 to 0.097 | 0.049 to 0.152 | 0.049 to 0.205 | 0.050 to 0.234 | 1.3 to 2.7 |
| target | 0.087 | 0.113 | 0.154 | 0.203 | 2.3 |
| real, canals not showing (r01, r04, r06, r07, r08, r09, film) | 0.005 to 0.022 | 0.007 to 0.024 | 0.011 to 0.032 | 0.025 to 0.069 | 2.0 to 13 |
| real, canals showing, in focus (r02, r03, r05) | 0.029 to 0.063 | 0.043 to 0.079 | 0.036 to 0.098 | 0.032 to 0.106 | 0.95 to 2.4 |
| real, r10 (from below, canals dark on light) | 0.181 | 0.241 | 0.305 | 0.447 | 2.5 |

- In seven of eleven real pictures the gel shows almost no fine structure: 5 to 10 times less than ours. Where the canals do show (thin gel, in focus) they are about as strong as on our weaker animals. So the real range is wide, **by view and by animal**. Ours is one strength everywhere (V).
- The target is as line-rich as our strongest animal. Fine lines as such are wanted; the same lines at the same strength on every animal are the tell (G).

### 2.7 Colour inside one animal

| | saturation: 10th, 50th, 90th | dim third | bright tenth | hue spread |
|---|---|---|---|---|
| ours, six animals | 0.11 to 0.13, **0.13 to 0.17**, 0.17 to 0.22 | 0.14 to 0.20 | 0.09 to 0.12 | 9 to 20 degrees |
| target | 0.10, **0.50**, 0.97 | 0.88 | 0.08 | 10 |
| real: r07, r08, r09, r10 (Schönbrunn, on black) | 0.39 to 0.63, **0.45 to 0.73**, 0.58 to 0.80 | 0.56 to 0.78 | 0.38 to 0.61 | 3 to 17 |
| real: r03, r06 | 0.33 to 0.58, 0.51 to 0.69, 0.77 to 0.84 | 0.75 | 0.29 to 0.55 | 2 to 7 |
| real, one pure colour (r01, r02, r04, r05, film) | 0.70 to 0.98, **0.97 to 1.0**, 1.0 | 0.95 to 1.0 | 0.62 to 1.0 | 4 to 14 |

- **The largest gap in the whole study (V).** Ours is three to seven times less coloured than any real picture and than the target's middle.
- In every picture but two the dim third is more coloured than the bright tenth: by 0.16 to 0.46 in eight real ones, by 0.80 in the target. Ours: by 0.04 to 0.08. The earlier notes asked for "thin parts in the lamp's hue, dense parts pale"; the builder's third round has made everything pale.
- Hue: ours spreads more than most real ones (peach on grey-blue). Real animals are one hue; only r09 has a second (pink canals and gonads under violet light). So a second hue is not what is missing; strength of the one hue is.

### 2.8 Grain, and how regular the parts are

- **Grain (V):** water, ours 0.09 to 0.17 of a code; photographs 0.35 to 2.5 at their own size, which is about 0.1 to 0.6 at ours; target 0.5; film 0.1. **Not a tell.**
- **Canals round the bell** (light along a ring at about 0.8 of the radius, face-on animals): gap between lines, spread over mean: ours 0.42 and 0.66; real 0.47, 0.58 (r05, two animals), 0.74 (r02). Strength of the lines, spread over mean: ours 1.18 and 1.25; real 0.81 to 1.09. Lines found: ours 44 and 72, real 44 to 59. **Ours is not more regular than the real ones** (V). (Ours is seen a little from the side, which adds some spread to its gaps.)
- **The four gonads against each other** (area, spread over mean): ours 0.32 to 0.48 on four animals (arms hide parts of them); the one real animal where my cut-out worked (r03), 0.33. Two other real tries failed and are not counted. **No difference shown** (V). By eye ours are one C of even stroke in one flat colour; the real ones are soft loops of uneven width. The drawn stroke is the tell, not their likeness (G).
- **The frill along an arm** (wobble of one hem about its own smooth line): ours 1.5 to 2.0 % of W rms, target 0.7 to 1.3 %. A repeat was looked for (self-likeness at the first repeat): ours 0.01 to 0.30, target 0.03 to 0.14: **no clear period in either** (V). Our saw-tooth is not too regular; it is one size of wave on a narrow strip of one flat tone. The target has a wide smooth ribbon with a band of tight crimps on it. In no real picture is an arm's hem sharp enough to trace; the one close-up (r14) shows a soft milky sheet with a crisp crimped lip and fine fingers only where the lens is in focus.
- **One animal against the next:** see 2.4 and 2.6. Ours are alike in sharpness, in line strength and in colour; the real ones differ 2 to 10 times in each.
- **Direction of the light:** my number for it (how much the bell's light tilts across it) did not separate ours (0.43 to 1.66) from the real ones (0.68 to 3.1). Not shown either way.
- **Glints:** not measured. By eye r01 has a few small bright spots on the domes and r07 small pink bodies at the rim; the others none.

## 3 The proofs: one change at a time, faked on our still

`S/code/fake.py`, all in linear light on the 2560 x 1440 still. Each pair is the same region at 1:1, ours left, the fake right.

| # | fake | what was done | its own number: ours, after, real | by my eye |
|---|---|---|---|---|
| 5 | `S/fakes/pair_5_colour.png` | one lamp hue (0.16, 0.36, 1.0), strong where dim, paling to near white where bright; 15 % of our own colour kept | saturation 0.15, 0.44, 0.45 to 1.0; dim minus bright 0.06, 0.21, 0.18 | **Large.** Stops being an X-ray at once; reads as an animal under a lamp. Still drawn. |
| 6 | `S/fakes/pair_6_distance.png` | each animal its own distance: blurred up to a step of 3.4 % of W and dimmed down to a tenth | step ratio 1.9, 6.6, 7 to 10 in the two crowds; light ratio 3.2, 10, 4 to 18 | **Large for the frame, nothing for one animal.** The blurred dim one falls behind; the tank gets a depth. |
| 3 | `S/fakes/pair_3_volume.png` | light made to grow from the silhouette inward over 16 % of W, lamp above, a soft body of light under the lines | rise 0.1, 4.5, 14 to 19 % of W | **Medium.** The bells get a body. A fake from the outline only gets a third of the way. |
| 4 | `S/fakes/pair_4_milky.png` | lines inside the silhouette softened, outline kept | fine contrast 0.056, 0.027, 0.007 to 0.045 | **Medium.** Bells turn from diagrams to clear bodies; costs crispness, so it must go by depth of gel, not all over. |
| 2 | `S/fakes/pair_2_floor.png` | dim parts dimmer, bright held | 10th hundredth 57, 23, 12 to 36; stops 4.1, 6.1, 4.8 to 6.8 | **Small** alone: cleaner, more contrast. |
| 1 | `S/fakes/pair_1_glow.png` | haze fitted to the photographs (1.4 % of the edge at 1 % of W, 0.4 % at 8 %) | glow at 2 % of W: 0.1 %, 0.8 %, 0.7 to 1.8 % | **Small in an SDR still.** A hair of softness round the rims. Likely more on an HDR screen in a dark room, where a rim is some 750 nits: not tried. |
| 9 | `S/fakes/pair_9_irregular.png` | one smooth random push (two sizes) on the thin parts | hem wobble unchanged in kind | **None.** Bending a zigzag does not make a frill. |
| 7 | `S/fakes/pair_7_lens.png` | the whole picture softened by 0.7 px | step already in the real range | **None** that I could see at 1:1. |
| 8 | `S/fakes/pair_8_grain.png` | 0.7 of a code of grain | 0.12, about 0.7 (as added), 0.1 to 0.6 | **None** that I could see at 1:1. |

Together:
- `S/fakes/pair_C_top_five.png`: floor, volume, colour, distance, glow, at full strength.
- `S/fakes/pair_A_all.png`: all nine. Too soft: the nearest animals lose what the owner values.
- **`S/fakes/pair_D_together_gentle.png` and `S/fakes/whole_ours_above_together.png`** (`S/code/best.py`): the five, with the nearest animal left crisp and the lines softened by half. **The whole frame now reads as a photograph of a tank: one near animal, ghosts behind, one lamp's colour.** Seen honestly: it is too dim for a screen as it stands (exposure was not retuned), the arms are still zigzag strips, the rings are still drawn Cs, and the fringe is still a brush.
- `S/fakes/pair_E_together_gentle_pale.png`: the same without the colour. Less real than D: the depth and the body are there and it reads as a black-and-white photograph; the X-ray is weaker, not gone.
- `S/fakes/strip_ours_fake_real_target.png`: ours, D, two photographs and the target at one bell width. Beside the photographs even D is far crisper and more lined than life; beside the target D lacks the glassy line and fall at the silhouette and the ribbons.

A cruder check, the same nine measures taken on each fake (`S/out/score.json`; share of the gap to the photographs' range closed, mean of nine): colour 17 %, distance 32 %, glow 32 %, floor 23 %, volume 11 %, milky 1 %, lens 1 %, grain 1 %, irregular 16 %; C 76 %, D 71 %, E 57 %, A 55 %. Trust the order of the big ones only: glow scores high because its haze joins the cut-out and so lowers the floor (which is also why real floors are low), and "irregular" only because our step ratio sat just under the range's edge. **No fake closes the rise (4.5 of 14 % at best): that one needs the gel's depth, which the shader already adds up.**

## 4 The ranked list

| rank | tell | ours | real (and the target) | fixing it alone buys |
|---|---|---|---|---|
| 1 | **Grey, and the same grey at every brightness** | saturation 0.13 to 0.17; dim minus bright 0.04 to 0.08 | 0.45 to 1.0 (middle 0.73); 0 to 0.45 (middle 0.18). Target 0.50 and 0.80 | **Most.** The X-ray goes. Keep the owner's rule: one hue, drifting slowly; strong in thin and dim parts, pale in dense and bright ones. |
| 2 | **One distance for all:** far animals as sharp and as bright as near ones | step 1.9 times across animals, light 3.2 times, neither by distance | step 7 to 10 times in the two crowds (about 2 in pictures of two or three animals) and light 4 to 18 times, together | **Much, for the frame.** Depth in the tank. Nearest animals must stay crisp ("high resolution" is the owner's). |
| 3 | **A shell, not a body:** flat top with needles | rise 0 to 0.5 % of W; no line on side views (0.85 to 0.94 of the plateau); no fall behind it; dimmest tenth at code 43 to 74; 3.4 stops | rise 14 to 19 % of W in 4 of 6 (0.1 to 0.2 in the two black-light ones); tenth at 11 to 36; 5.2 stops. Target: line 1.6 to 2.2 times the plateau, fall to 0.4 by 5 to 8 % of W, 5.9 stops | **Medium by a fake, more if done in the gel.** The only gap no fake closed. Pick one of the two forms: the target's line and fall, or the photographs' climb. |
| 4 | **The same fine lines on every animal** | fine contrast 0.05 to 0.15, all six, every angle | 0.007 to 0.024 in 7 of 11; 0.04 to 0.08 where the canals show; one 0.24. Target 0.11 | **Medium.** Lines should weaken with the gel in front of them and with distance, not all over. |
| 5 | **No haze round bright parts** | 0.11 % of the edge's light at 2 % of W | 0.8 % (0.7 to 1.8 in 7 of 10; 0.1 to 0.2 in two and the film). Target about 0.5 | **Little in SDR, not known in HDR.** Cheap to try on a screen. |
| 6 | **Arms: one wave on a flat strip** | hem over middle 2.1 to 2.6; wobble 1.5 to 2.0 % of W in one size | target 3.1 to 4.2 and 0.7 to 1.3 % with tight crimps on a wide ribbon; real close-up 4.4, soft sheet, crisp lip | **Nothing by a picture trick** (fake 9). Needs the form: another study's. |
| 7 | Rings drawn as an even stroke | by eye only | soft loops of uneven width, the lamp's hue (peach only in white light) | not tried |
| 8 | Regular canals, like gonads | gap spread 0.42 to 0.66; gonad areas 0.32 to 0.48 | 0.47 to 0.74; 0.33 (one animal) | **Nothing: not a tell.** |
| 9 | Edge of the nearest animal too sharp | 0.65 to 1.2 % of W | 0.35 to 0.8 % in focus. Target 0.37 | **Nothing: not a tell.** Do not soften the whole picture. |
| 10 | No grain | 0.09 to 0.17 of a code | about 0.1 to 0.6 at our scale. Target 0.5 | **Nothing.** |
| - | Direction of light; glints | not separated by my number; not measured | | not known |

What the numbers say about where each could live (G, for the builder; none of it tried in Unreal):
- 1 and 3 are one change in `jellies_light.hlsl` and the grade: colour and light both from the gel's summed depth, as the two earlier notes propose. The figures to hit are in 2.2 and 2.7.
- 2 needs no blur pass for the lines: the shader already sizes lines by `fwidth`; a far animal can widen and dim its own lines and edge by its distance. Whether the bell's fill can be softened the same way without a second buffer is not known.
- 4 is the same depth again: a line behind more gel shows less.
- 5 is the bloom's shape: a wide weak tail, not a tight strong one.

## 5 The pictures used

Ours and the target as above. Real, all looked at by me and kept only in `S/refs/`:

| id | Commons file | licence | what |
|---|---|---|---|
| r01 | Moon Jellies blacklight.jpg | see its Commons page | a crowd under black light, phone |
| r02 | Moon Jellyfishes in blue light.jpg | see its Commons page | close, face-on, blue, burnt |
| r03 | JellyfishBlue.jpg | see its Commons page | a crowd at many depths, 6000 px |
| r04, r05 | Aurelia aurita Moon Jellyfish 0099 01.jpg, 0099 02.jpg | CC BY 4.0 | Toronto, teal on near black; r05 face-on |
| r06 | Aurelia aurita (auge24eu).jpg | CC BY 3.0 | two side views, lit water with specks |
| r07 to r10 | Aurelia labiata - Tiergarten Schönbrunn 3, 8, 12, 16.jpg | CC BY-SA 3.0 | single animals on black, 5184 px: the nearest thing to our scene |
| r13 | Aurelia aurita 2024-05-21 JM 5D412207.jpg (1920 px copy) | GFDL 1.2 | a dense crowd, near and ghost animals |
| r14 | Circuits and Lace (22270230889).jpg (1920 px copy) | CC BY 2.0 | an arm's lip, close up |
| film | "Blacklight Jellyfish in 4k" (the owner's film), one frame at 11.5 s of the 720p copy already in scratch | look, never copy | green-lit moon jellies |

Two more (Baltimore Aquarium) would not download. Commons limited the search, so the ten came from its category lists.
