# The propeller's churn: what real footage shows, and the model (24 Dec 2026)

The owner on the offline clip (24 Dec, 09:24): "Propellers cause more turbulence and churn underwater than this depicts. Otherwise, boat is fine".

## Real footage (looked at, not kept in the repo: Storyblocks watermarked previews found with "underwater boat propeller")
- **A small inboard fishing boat, propeller behind a rusty rudder, wash blown past the hull** (search results 1 and 12 of 24 Dec, 25 of 23 Dec: one scene, 12 is a processed copy of 1; 8 s). The nearest to ours, and the only inboard boat found.
- **An outboard under way, from half a metre** (search result 59 of 24 Dec, 13 s): the jet close to.

1. At the blades the wash is **solid**: nothing is seen through it. It thins from its edges inwards, not as a whole.
2. It has **light and shade**: lobes lit cream-white on top, hollows between them, a duller underside. That is what reads as violent. The old wash was one flat white with a varying opacity: a haze.
3. It fills the water **from the surface to one and a half times the propeller's depth**, with a round, bulging front, and is thrown past where it started at a run.
4. Single bubbles fly out of it all round as sharp points; under it fine trails hang down.
5. The surface over it is broken white, and its double hangs above it: cloud and double make one body.

## The model (wash.py here; SMWake.usf in Unreal, line for line)
- **The jet at its true speed.** 1.59 n D sqrt(Kt) behind a propeller that holds a boat fast (Fuehrer and Roemisch): 3.2 m/s for 0.38 m at 9 turns a second. It was 1.1. The boat's own way takes from it. It slows as every round jet does, its speed as one over the distance.
- **Eddies that belong to the jet**: 24 waves of 2.6 m down to 10 cm that blow across themselves; 0.9 of its speed (root mean square, all three directions together; a free round jet has about 0.45: chosen by eye, the owner asked for more), as large as the jet is wide, carried along with it at half its speed, the small ones dying first. They fold clear water in: lobes.
- **Three threads off the blade tips and one off the hub**; each parcel leaves at its own moment within the frame, so a thread is a helix and not a row of dots.
- **Clumps.** The blades shed their bubbles in lumps 20 and 50 cm apart; the eddies draw those out into folds, torn edges and streaming tails. A parcel has almost no speed of its own beside the eddies' (3% of the jet's): 10% blurred every fold within a second, and the cloud was fog.
- **It leaves as a cone** (24 Dec, afternoon). The body of the wash leaves from the inner 0.42 of the blades and fans out as it goes; the eddies grow with the distance the jet has carried a parcel (full at 55 cm), not with its age: at a slow start the jet has
  hardly moved by then, and the cloud stood up like a wall at the blades. Nothing is white at once: each parcel comes up over a stretch of its own, 35 cm to 1.2 m (the threads off the tips 20 cm). So rudder and sternpost show through the first of it.
  The double in the surface fades in with it over the first metre (`surface.hlsl`).
- **A range of sizes, thinning unevenly.** Parcels are 0.4 to 2.4 times their plain size, many small and few big (up to 131,072 of them, 9,000 a second), and swell half as much as before: swelling merged them into fog after 7 s.
  Lumps half a metre to three metres long last 0.12 to 1.5 times the plain life, so the trail opens in some places while others stay white.
- **Light**: four slices of 42 cm across the trail; the sun's way down through the bubbles is worked out for each, then they are laid over each other from the viewer's side. The shade that one row hands to the next fades by a fifth each 5.6 cm: light comes in from all round, so each lobe has its own lit top and dull underside. Without that the whole cloud was dark below its top 20 cm. The bubbles' own brightness is set so that lit tops stay just under white: brighter, and the film curve makes the whole cloud one flat white (seen, and mended).
- **The water about it**: more and wider boils, the slick reaches further back, and the sun's beams and the bright net on the sand are cut where bubbles hang above.

## Judged (24 Dec, by eye and by one number)
- First version (`LOOK` A to F in the git history): enough of it, but flat white in the full scene, cut off straight at the blades, round dots in the trail. Not good enough.
- **Third version** (`boat_wash3.mp4`; `wtest.py movie`, frames 0.2 s apart beside the inboard film's): the cloud rolls over, tears into lobes that sink and are left behind, thins from the edges in. Reads as violent water.
- In the full scene (`boat_wash3.mp4`, below): bright tops, duller hollows, a torn underside with single bubbles; the first burst plunges to about 2 m, rolls over and is left behind while the jet drives on. The cloud hides the rudder. Near the blades it still starts at a rather straight edge.
- The lead on it: begins at a dead straight edge at the stern; flat, foggy and even after 7 s; the amount is right.
- **This version** (24 Dec, 15:40; frames of the full scene, 0.4 s apart): a torn cone from the blades that widens aft; lobes with fine shreds at their rims; from the eighth second blue opens between the lumps while others stay white.
- `rate.py` (on the third version): how much of the wash's brightness is still the same a moment later, coarse detail measured in propeller widths. Film: 0.46 after 0.2 s, about one turn of its propeller (15.75 blades a second pass; read as 4 or 5 turns a second, if the camera does not deceive).
  Ours: about 0.25 after a turn (0.11 s). So ours is livelier than the film, turn for turn. The film's boat goes astern and its scale is unknown: a check that the pace is right within a factor of two, no more.

- **Evening, version R** (`wtest.py`; the engine's first stills had read as round puffs). The cause was the drawing, not the motion: one point of the wash's picture was 1.4 cm, three and a half pixels of a 1080 screen, with a blur on top, and parcels were discs up to 20 cm wide.
  Nothing finer than about 14 pixels could show, and what makes the films violent is fine: single bubbles, shreds, streaks. Now:
  - **grain**: every parcel also leaves a point of 7 mm, drawn out over its own way in half a sixtieth of a second, in a layer twice as fine; single bubbles are nothing but that;
  - parcels a quarter narrower, half as many again (14,000 a second, 262,144 kept), eddies a tenth stronger; **what is thin counts as clear water**, so folds have edges;
  - **each fold has its own light**: brighter where there is less bubble 4 cm above it, duller where there is more; bubbles in front catch the light;
  - **at the blades it is solid**, lumps form over the first 80 cm (a trough between two lumps right at the rudder was the dark gap in the engine's still); the blades' coil is irregular.

Clip, 10 s from half a second after the engine starts, 960 x 540, 15 frames a second: `C:\Users\Greg\sm-aquarium\renders\clips\boat_wash3.mp4` (the approved one is `boat_clip2.mp4` beside it).

**In the engine** (24 Dec, 20:00, `stills/9` and `10`): the same grain, streaks and torn lobes as offline; thick at 5 to 12 s, curtains at 14 to 17 s, nearly clear at 26 s. The boat's waves no longer get the sea's steepening (`surface.hlsl`): it made white ovals in the surface.

## The jet swung like a loose hose: version T (24 Dec, 21:00 to 22:30)
The lead saw it in `boat_engine1.mp4`: the jet's angle over its first 2 m went from -41 to +46 degrees and back every 1.6 s (`unreal/jetangle.py`, measured on the clip itself; the offline model gives the same, `angle.py`).
A real one does not swing at all (Storyblocks 059, an outboard driving, four seconds): a cone straight astern, narrow at the blades, torn only at its rim. Five causes, each mended by its own physics:
1. **The stern bobbed 0.8 m in the engine's sea** (wind 7; the approved film had wind 5.2 and 0.45 m). Its springs' periods were right for the hull (1.8 t and 4.5 t of water that goes with it: 1.77 s in heave, 1.67 s in pitch), but water's drag and carried mass act on
   how the hull moves *against the wave*. A plain spring swings 1.8 times over at its own period, this 1.1 times (`Float` in SMWake.usf). A wave also pushes less the deeper the hull reaches (0.8 for the long tile, 0.5 for the short).
2. **The wash hung in still water while the boat rode the waves.** Now each parcel stands on the water it is in (`Lift`): at the blades that moves with the hull, 3 m on with the waves. The wash's sheet reaches 0.35 m over the calm level for that.
3. **The jet lost half its speed in 0.75 m.** It keeps it for 1.6 m (four times the propeller) and then falls as one over the distance.
4. **The screw came up slowly** (4 turns a second for 1.5 s): 8 in 0.6 s, 12 at 2.2 s, so 2.9 to 4.3 m/s while the boat still stands. The boat's own speed is as before.
5. **Its own eddies bent it**: near the blades none is wider than the jet now, and they grow over 1.2 m and not 0.55; from 1.5 to 4 m on the big ones come in and fold it. Gusts in its direction 3% (were 10%), in its bubbles 0.30 (were 0.55: they made gaps at the blades).
19,000 parcels a second (were 14,000), because a faster jet spreads them further.
Offline, three seas, each 0.1 s: within 10 degrees of the shaft 96 to 100% of the time, standard deviation 3.5 to 4 (it was 12 to 15).
On the engine's own clips the white shape still leans more than the water in it does: see the table in `RESUME.md`. `angle.py` and `look2.py` compare with `wash_R` (= `wash.py` of commit c4d3bf8a6) and `wash_S` (a step between); both are in `keep/w_T.tgz`.
