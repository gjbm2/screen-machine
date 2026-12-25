# Deep sea, Run 2, stage "world": the animals living in their set, and what each TV sees

24 Dec 2026. Begun 15:30, broken off by the restart, finished by the third builder from 19:30. Offline: no Unreal, no GPU. The first two builders' files are in commit a9fb80fa7; everything after 19:30 is not committed.

## What there is

- `aquarium/scene/deep-sea.json`: every number (eye, glass, lamps, water, gear, animals and their habits), each with its source in the `_from` beside it. The sketch tool, the films, the shapes stage's stills and the world all read it.
- `aquarium/service/world/deep_sea.py`: `World` and `Cast` on the shared `base.py`. One `Pieces` and one `Swim` (swim.py) hold the anglerfish and the comb jellies. Lanternfish are the shared `fins.py`, their habits the shared `life.py` (four of their own:
  loiter, dart, shift, follow). What touches what is `solids.py`, the current `flow.py`.
- `aquarium/service/world/deep_sea_angler.py`: the motion stage's fish, every sum of it compiled, at any size. `deep_sea_comb.py`: comb jellies, driven by four pairs of comb rows. `deep_sea_strands.py`: both siphonophores, limp strings drawn by their own bells.
  No shared part covers a string that swims or a body driven by combs: that is why these are this scene's own.
- `aquarium/service/tests/test_deep_sea.py`; `aquarium/tools/deep_sea_encounters.py` (the count); `aquarium/tools/deep_sea_film.py` (sheets and films of what the world sends, from the record alone).

    G=aquarium/tools/builder_cpu.sh                                                       # from the repo root
    M="python -W ignore -m aquarium.tools.deep_sea_film"
    $G env SCENE_FILM_SS=1 $M sheets 1,2 auto NAME      # NAME_both.jpg and NAME_beat.jpg under the film's frames
    $G env SCENE_FILM_SS=1 $M strand SEED START NAME    # the siphonophores, a comb jelly and a lanternfish, closer
    $G $M film SEED START PIECE                         # the full film in four pieces (0..3), one turn each; then: $G $M join
    $G $M close SEED START                              # 15 s of the one fish nearest the glass, nothing else
    $G python -W ignore -m aquarium.tools.deep_sea_encounters 20 --seed=1,2 --json=OUT.json
    $G python -m pytest -q -s -p no:cacheprovider aquarium/service/tests/test_deep_sea.py --tb=short

## How the anglerfish keeps its depth, and hangs

The motion stage's fish sank whenever it sculled, because it hangs head down and its scull pushes it that way. Now it is a little lighter than the water (`lift_n` .14 N for 59 cm) and its scull presses it down against that. It feels itself rise or sink, and
sculls harder or easier (`depth_gain`). It hangs head down because its lift acts behind its weight (`trim_m`). Those three go together. Measured in the water, four fish for six minutes: within .5 m of its own depth, nine tenths of the time; nose down 65 degrees
(39 to 78); rear beating the whole time, the wave .67 to .91 radians. With the old lift (.062) it wandered 2 m and lay level half the time, which showed the viewer its plain belly; with the lift much weaker than the couple it sank away; with .17 it hardly moved.

## What each field of the record means

Beyond the places every record has (`aquarium/service/protocol.py`). All of -1..1 or 0..1 as said; `deep_sea_angler.pose()` turns an anglerfish's numbers back into its pose, and the films are drawn from nothing else.

| Animal | phase | amp | bend | pect, pamp | k (3) | x |
|---|---|---|---|---|---|---|
| anglerfish | the rear's wave, turns | its size, of 1 radian | the curve that steers, of .55 radian | the left side fin's stroke; how hard both work | tail, back, belly fan: -1 shut, 1 open | 0,1 each side fin's sweep, 2,3 its feathering (of 1 radian; left, right); 4,5 and 6,7 cosine and sine of the plane it rows in; 8,9 its opening; 10 the rod's dip (of 1 radian); 11,12 how fast each fin sweeps (of 4 radians a second); 13,14,15 how far the soft rays of tail, back and belly fan lean over (of .7 radian); 16 the jaw, 0 shut, 1 wide; 17 how hard it sculls |
| comb jelly | the bands that run down the comb rows, turns | how hard the combs beat, of 2 | | pamp: lobes, 0 folded, 1 open | | 0..3 the four pairs' own beat, of 2: right-up, left-up, left-down, right-down |
| small siphonophore, rope | its bells' beat, turns (each bell of the small kind .382 behind the one before it, but all together in a bolt) | .6 swimming, 1 bolting | -1 drawn up short, 1 let down | pamp: how far its threads are out | | |
| lanternfish | the shared fish's record (`handover/platform/fins.md`) | | | | | |

The strings' points come in the shape message: `SHAPES` at the top of `deep_sea.py` says which row and which of its numbers.

## Rounds of looking, beside the MBARI film (0:08 to 0:32)

Sheets in `<workspace>/assets/deep-sea/world/`: `rN_both.jpg`, `rN_beat.jpg`, `rN_others.jpg`.

**Round 1** (`r1`, the builder before): no anglerfish in the pictures at all: they had sunk out of the windows. Water too teal.

**Round 2** (`r2`, new light, new lift, the shapes stage's fish in its own colours). Water and lure like the film; the rear snakes. Worst:
1. Near the glass the fish lay level and showed its smooth underside. → The lift and the couple above; it means to hang at 58 to 88 degrees.
2. Lanternfish were bright white matchsticks, hanging right over the predator. → Black backs over silver sides, and they keep three times further from it (`fears`).
3. Specks too bright, too many, all alike. → Fewer, dimmer, of very different sizes.

**Round 3** (`r3`). The fish hangs. Worst:
1. The glow behind the fish was a mid blue, so it did not stand out as the film's does. → The far lamp down by a third, the keys up a sixth.
2. The long siphonophore was a wire. → A stem thick with leaves, bells in two rows at its head.
3. The gear was plain grey solids. → The shapes stage's own gear and pane edge.

**Round 4** (`r4`). The hero now is the film's animal at a glance: rear in a long S twice as wide as the body, crown, lure and teeth first; and a second one far off is a smudge with a dot, as the film begins. Worst:
1. Comb jellies looked like peeled prawns: opaque. → Clear bodies are now only the light their edges, comb rows and gut catch.
2. The rope's threads were a fence. → Threads of all lengths that leave to any side and hang, with beads.
3. The rope was still thin. → More leaves, longer, paler.

**Round 5** (`r5`). Clear bodies and hanging threads are right in kind. Worst: 1. comb jellies six times too bright, white where they should be coloured; 2. clear things showed through the float and the rail in front of them; 3. the rope greyer than a real one. All three changed.

**Round 6** (`r6`, the last this stage may take). Comb jellies are glass with rainbow rows, as in photograph 1 of `photos_set.jpg`; what is behind the gear is hidden by it. After it I only took the comb rows' light down by a third.

**The film** (`<workspace>/review/deep-sea-world/world.mp4`, world 2 from 210 s, 20 s) and **the one fish near the glass** (`fish.mp4`, the same stretch, 15 s, nothing else moving: the keeper's "next card"). I looked at frames across all of both. The fish
turns from its face to its side while its rear folds in an S on every beat, .4 m behind the glass; the lanternfish string out and go left together; jellies glide; a small siphonophore hangs and drifts. Nothing snaps, slides stiff or shivers.
Both were drawn before the small siphonophores' float was mended (below). The numbers for the fish are the final ones.

## 25 Dec, the fourth builder: the keeper's last points, and both films made again

The keeper (23:18) found points 1 to 5 met in `fish.mp4` and `world.mp4` of 22:16. Two things were still to mend: the ruled edge where the tail fan joins the body, and the lure as a flat white disc. The shapes stage mended the edge and dimmed the gear (see `shapes.md`, "After the keeper's sheet"). Both films predated those mends, so they were drawn again.
- **The tail's root, side on, at 12 to 14 s** (`fish.mp4`, frame 390 beside the 22:45 film's): the dark band and the grey fan behind it are gone. The body runs into the fan in one skin.
- **The gear** is half as bright in the film's own light: bottle caps 81 down to 40 of 255, their bodies 38 down to 20. The water is unchanged (14 to 25).
- **The lure** (`deep_sea_film.py`, `Drawer.angler`): it was a hard-edged white egg, clipped, because the bulb's shading multiplied a light four times white. Now it is shaded as the film's pearl at 0:17.2: a white cap on top, grey-violet below (the film's 110 to 150 of 255), and a rim that goes into the dark. The glow round it is stronger close in (rings .010 m at .30 and .024 m at .07). Three stills of it, one per change, were laid beside the film's lure. The film's has more contrast, and a dark knob where the rod meets the bulb; that knob is the mesh's to add. In Unreal: an emissive pearl, brightest on top, with a soft bloom.
- **Both films drawn again on the final code** (25 Dec): `fish.mp4` (03:08, 720 x 720, 15 s, the same fish .41 to .44 m behind the glass) and `world.mp4` (03:56, 1920 x 540, 20 s, world 2 from 210 s, in four pieces joined). I looked at them in frames 2 s apart across the whole of each, and the first seam frame by frame. The fish hangs head down and turns from its face to its side, its rear folding in an S on every beat; the root of its tail stays one skin side on. Comb jellies glide past the left window, lanternfish string out, and small siphonophores hang. Nothing slides, snaps or stalls. Where the pieces join, a frame changes twice as much as usual (.27 against .11 of 255 a pixel). That is the encoder's fresh key frame and the comb rows' shimmer: nothing moves out of place.
- The tests were run again on the final code (25 Dec, 02:06): **16 pass** in 2 min 15 s. A step of the whole cast: middle 2.46 ms, 95 in 100 under 4.54 ms. A tick with its message: middle 4.96 ms, 95 in 100 under 12.9 ms (a machine full of other jobs), 6.45 kB.

## Faults found and mended on the way

- The small siphonophores rose out of the windows, 8 m in twelve minutes: they hang head up, so every swim starts upward. Now each trims the gas in its float to hang at its own depth, a force of at most half its float. After twelve minutes: -.8 to 1.4 m.
- A string that began upright had no side to its axes, so its record's quaternion was not one. Found by the shared scene test.
- An anglerfish's tail fan brushed the glass (2 cm in). It now keeps .42 m clear, not .30. In ten minutes nothing of it came within 38 cm.

## What each TV sees

Before: four anglerfish, four small siphonophores (15 minutes of one world). After: three and six, lure flicks and yawns about half as often, wider berths, floats mended: an hour, 20 minutes each of worlds 1, 2 and 3. Each cell: share of the time, times an hour, longest wait.

| In the picture | before: left | before: right | after: left | after: right |
|---|---|---|---|---|
| an anglerfish | 50%, 8, 200 s | 71%, 16, 158 s | 24%, 8, 980 s | 63%, 11, 502 s |
| an anglerfish, a clear dark shape (under 3 m) | 43%, 8, 200 s | 47%, 24, 301 s | 20%, 8, 1099 s | 37%, 13, 760 s |
| an anglerfish close (under 1.3 m) | 13%, 4, 529 s | 20%, 8, 410 s | 12%, 8, 1168 s | 20%, 8, 950 s |
| an anglerfish whole and near (under 2 m) | 28%, 16, 237 s | 22%, 20, 451 s | 10%, 10, 1193 s | 23%, 11, 847 s |
| a lure | 22%, 68, 200 s | 54%, 56, 162 s | 16%, 28, 1017 s | 52%, 49, 502 s |
| two anglerfish | 20%, 4, 540 s | 0%, 0, 900 s | 0%, 0, 1200 s | 19%, 8, 950 s |
| one far off (3.5 to 6 m) | 10%, 4, 690 s | 18%, 8, 474 s | 3%, 1, 1200 s | 30%, 11, 640 s |
| a comb jelly | 78%, 16, 152 s | 26%, 8, 664 s | 57%, 9, 574 s | 65%, 10, 442 s |
| a comb jelly near (under 1.2 m) | 54%, 20, 196 s | 0%, 0, 900 s | 20%, 7, 922 s | 22%, 11, 908 s |
| the long siphonophore | 43%, 4, 509 s | 72%, 4, 202 s | 39%, 4, 910 s | 41%, 3, 906 s |
| it, near (under 1.5 m) | 13%, 8, 686 s | 14%, 4, 576 s | 11%, 6, 1002 s | 13%, 2, 1200 s |
| a small siphonophore | 0%, 0, 900 s | 29%, 4, 636 s | 32%, 14, 810 s | 45%, 10, 804 s |
| something alive, not counting lanternfish | 96%, 12, 22 s | 100%, 4, 0 s | 88%, 15, 144 s | 98%, 7, 36 s |
| an anglerfish in both TVs at once | 41% | | 8% (9%, 9%, 5%) | |
| an anglerfish in either TV | 80% | | 79% (76%, 87%, 75%) | |
| the long siphonophore in both TVs at once | 21% | | 14% (10%, 24%, 9%) | |

In every world each TV always had some animal in it, and never went a second with lanternfish alone. I tried two anglerfish: 20 minutes went by without one near the left window. How much each TV gets is luck of the hour: an anglerfish was in the left one 17 to 34 % of the time, in the right one 51 to 75 %, and once the left one waited 16 minutes for one.
Over the hour they keep their depth: the middle one between -.3 and .6 m, the extremes -.6 and 1.1 m. The keeper's "over an hour it would end below the windows" is settled. Glass is touched a tenth of a time a minute for each animal, by comb jellies, which only feel it by touching.

## The tests

All 16 pass on the final code (24 Dec, 23:38, two and a half minutes): the shared scene checks, ten minutes in which nothing passes through anything, depth and pace, every event once, no chatter, the record gives back the pose, the wave agrees with the
drawing, a world can be kept and brought back. A step of everybody: middle 2.5 ms, 95 in 100 under 6 (on a machine full of other jobs); with its message 4.7 ms, 6.5 kB. In ten minutes the anglerfish went at 3.5 to 4.8 cm/s, about a twelfth of
their length a second (the film's: about a tenth).

## Still wrong, beside the film

1. **The skin is too smooth and evenly lit.** The film's skull glows warm from inside against a nearly black body; ours is a duller brown all over. That is a material's work (light through soft tissue), the first thing to do in Unreal.
2. **The glow in each window's inner top corner is bluer and brighter than the film's water.** It is the far lamp that dark bodies cross. If the keeper wants the film's even darkness, lower `mast` in the scene file.
3. **The yellow float still draws the eye** more than any animal but the fish, though it is a fifth as bright as it was. In the film's last seconds the fish passes in front of it with its mouth open, as if to bite it. That is chance.
4. **An anglerfish is in one TV or the other four fifths of the time.** To make it rarer, change its `count`; two gave gaps of 20 minutes at the near glass.
5. The comb jellies, both siphonophores and the lanternfish are drawn as stand-ins made in the film tool. They read well at their size but are not meshes: Unreal has nothing to draw for them yet.
6. In side view with the crown away, the lower jaw is a plain dome.
7. The lure is the film's pearl in kind, but with less contrast than the film's, and without the dark knob where the rod meets the bulb. The glow round it in the film tool is only a stand-in for Unreal's bloom.

## For the next stage

- Unreal: the anglerfish first, its bend in the material from `deep_sea_angler.pose()`'s numbers; `deep_sea_film.py`'s `Drawer.angler` does the same sums in Python and is the reference.
- Meshes named in the scene file that do not exist: `SM_DeepSea_Comb`, `SM_DeepSea_Nanomia`, `SM_DeepSea_Rope`, `SM_DeepSea_Lanternfish`. How they should look is in `Drawer.shell`, `frilled`, `threads` and the comb rows: clear bodies add light and hide nothing.
- The lamps going down now and then, the giant squid: not begun.
