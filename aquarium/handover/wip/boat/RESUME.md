# The fishing boat: where it stands (23 Dec 2026, about 23:15)

A try (owner, 23 Dec); he judges a clip beside real footage before anything goes in. **Nothing is in Unreal or in the live reef.** Offline only: no Unreal lock, no graphics card, one process at a time.
What real footage shows, and the method: `research_notes/Aquarium views/fishing-boat.md`.

## Done
- Research. The mirror is confirmed; two things we lacked: a thin bright line along the waterline, and wash that is a ragged pale cloud.
- The boat's own wave map (eWave), the hull pressing on it, heave, pitch and roll, propeller wash, sunbeams with the hull's gap. Checked: Kelvin crests 2.5 m apart at 2 m/s (2.56 is right); the sea port's slopes
  match `sea.md`; rings 4 to 9 m off a resting boat 1.8 cm rms in a sea of about 5.
- A renderer on the processor with the reef's own water numbers and surface shader (as of 22:50: STEEP 1.9, GLINT_SOFT 0.07). Gain 2.50 and sun 0.70, fitted to `sea_e_070_devtest-r/-l`: 4.5 of 255 off on average.
- **Judged from stills only, by the builder:** reads clearly as a boat; waterline, glints, wash and its double look right. Hull is pale and soft at this distance. **Nobody has seen it moving.**

## Numbers (surface y 2.0, `views.windows()` of commit 12ee1ead1, right window)
| metres behind the glass | waterline, % of picture height | top of the double | hull, % of width | green, blue contrast left |
|---|---|---|---|---|
| 5 | 95 | 111 | 83 | 42, 47 |
| 6 | 89 | 103 | 74 | 35, 40 |
| 7 | 84 | 97 | 66 | 30, 35 |
| 8 | 80 | 92 | 61 | 25, 30 |
| 9 | 77 | 87 | 56 | 21, 26 |

The surface enters the picture 4.4 m behind the glass; it is seen from 9 to 13 degrees below. The clip has the boat 7.8 m behind the glass. The new reef (004b47380) is open there: rock at 7 to 9 m stays under y 0.6
in both windows, and the keel is at y 1.4. Rock at 3 to 4 m reaches y 1.4: the boat keeps off it.

## Where things are
`S` = `/tmp/claude-1000/s/275215689325/scratchpad/boat` (a reboot clears it; these scripts are the copy that counts, the frames can be made again).
- `S/w/`: the scripts. `S/w/s3/`: 841 simulated moments, 30 a second, from t = 8 s; the engine starts at 20 s (number 360). `S/reefnew/`: the new reef's distance grid, copied from `S/../life/scene/next/`.
- `S/w/f3/`: the clip's frames, 960 x 540, numbers 0060 to 0779 (720). 77 were there when this was written.
- `S/w/f1/`: stills at 1280. `S/ref/sb/`: real footage previews (watermarked, to look at only; 026, 031, 025 and 002 are the good ones). `S/ref/greko_t.png`: the photo nearest to our windows.

## Still running
The clip: `film.py s3 f3 a=60 b=780 w=960 spp=2`, process ids 523680 523693 , log `S/f3.log`, about 4.5 s a frame. It may die with the session.
When all frames are there its own shell makes `S/boat_water_test.mp4`.

## Next
1. `cd S/w; ls f3 | wc -l`. If under 720 and nothing is running, start the same line again: it skips frames that exist (look at the last one: it may be cut short; delete it first).
   `../go.sh film.py s3 f3 a=60 b=780 w=960 spp=2 > ../f3.log 2>&1`
2. `cd f3; ffmpeg -framerate 30 -start_number 60 -i %04d.png -c:v libx264 -threads 2 -crf 15 -pix_fmt yuv420p ../../boat_water_test.mp4` (with `taskset -c 14-19 nice -n 19`).
3. Look at frames in sequence, whole and in crops, beside the real footage: does the water move right, does the wash rise and thin, does the wake stay. Report to main with the path and an honest judgement.
4. Then the hull stage: weed, planking, a hand line if wanted, 1280 x 720. Then the cost in Unreal, to be measured there and not yet known. It would touch: a pass of its own beside SMSea (`SMWake.*`), a hook each in `surface.hlsl`,
   `surface_move.hlsl` and `SMSeaCaustic.usf` (the sea's owner), one species row, `programme.py`. Only after main says so.

`draw.py` reads `../reefnew/reef_sdf.npz`: run from `S/w`, or put that file beside this folder. `SURFACE` (2.0) and `REEF` (1) are environment variables.
