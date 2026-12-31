# The fishing boat: what real pictures show, and the method

23 Dec 2026, PC22. A try (owner, 23 Dec); nothing is in the reef. Windows and distances: `docs/AQUARIUM_VIEWS.md`, "Rare visitors from above".

## What real footage shows
Looked at, not kept in the repo: Storyblocks watermarked previews 8222-9, 6255-A, 6262-A, 5626 and 6265-A (small wooden inboard boats, camera 0.5 to 1 m down, 2 to 6 m off, near level), and one clip of a boat over coral;
photo "boats from below at cape greko" (flickr.com/photos/44665066@N00/38318549, BY-NC), **the nearest to our windows**: a few metres down, about 10 m off, over a reef.

1. The mirror is confirmed: no sky but a few steep glints, the hull with a complete upside-down double. No footage disagrees.
2. The double is whole near the waterline and tears into long level spikes away from it. Its edge is the liveliest thing in the picture; the hull itself is still.
3. **There is a thin bright line along the waterline** (skylight on the paint just under the surface, and its double). Our description lacked it. It makes hull and double read as two things.
4. Glints come in rows near the hull, where its own small waves are steep.
5. At about 10 m the boat is a soft band, only a little darker than the water, without colour or detail. Outboard legs and swimmers' limbs show as small dark shapes under it.
6. Propeller wash is not a string of bubbles: it is a pale cloud, brightest in the sun, with ragged billows, up to the propeller's depth and a bit below, that hangs for many seconds and thins from below. Single bubbles show only close by.
7. Not found: a side view, from some distance, of a small boat starting up and leaving slowly. Wash and wake at 9 m are therefore judged from the parts, not from one matching clip.

## Method
- **Disturbed water**: Tessendorf's eWave (2014, jtessen.people.clemson.edu/reports/papers_files/ewavealgorithm.pdf): height and velocity potential on one square map, moved on exactly by FFT, so every wavelength runs at its own true speed and any time step is
  stable. A published algorithm, our own code. No ready-made version with a usable licence was found; MIT FFT code is already in the plug-in (GodotOceanWaves).
- **The hull is a pressure on that map** that pulls the water towards the hull's own bottom, less the sea that is there already. Out of that one term come the calm in its lee, the rings when it bobs, and Kelvin's wake when it moves.
- The map wraps round and is fixed to the world; a band that absorbs waves travels with the boat, at the far side of the wrap. Nothing is resampled, nothing accumulates.
- Kelvin (deep water): wake 19.5 degrees each side; crests across the track 2 pi v^2 / g apart: 1.4 m at 1.5 m/s, 2.6 m at 2. Hull Froude number 0.2 to 0.28: waves of a few cm.
- **Bubbles** rise at about 0.02, 0.06, 0.11 and 0.23 m/s for 0.2, 0.5, 1 and 3 mm across (Clift, Grace and Weber, in sea water): the cloud thins from below and the finest hang for a minute.
