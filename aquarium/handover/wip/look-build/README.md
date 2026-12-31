# The final look on the reef and the open ocean: built, not published (25 Dec)

Code: fb619804f (platform/look). Built in the shared project (jobs 25-081109-reef, 25-081122-open-ocean); tested as `unreal/AquariumLook` = Live_a + the 11 files.

## To publish: all of it together, then a restart
- `publish/paths.txt`: 11 assets (reef level, 8 reef materials, the open ocean's surface and level). No plug-in Source or Binaries.
- `publish/day.yaml`, `publish/open-ocean.json` -> `aquarium/scene/`; `publish/test_daylight.py` -> `aquarium/service/tests/`.
- Never one without the other: day.yaml's night rows are made for the new level (fill 0.30, was 0.65).
- Until open-ocean.json is in, building the open ocean's materials or level puts the old numbers back in the shared project.

## Night
Rows 0.0, 4.4, 5.4, 18.6, 19.6, 20.6: `sky` x 2.167, `water` x 0.769; exposure + 0.1 on all but 18.6. Rows 6.2 and 17.8: x 1.3 and x 1.15, so that the coral's
fill does not rise while the sun goes down. Day rows untouched. Difference from live, same frame, in stops (water / coral / sand, both windows):

| hour | water | coral | sand |
|---|---|---|---|
| 0:00 | -0.07 | -0.07 to -0.11 | +0.03 to +0.05 |
| 5:40 | -0.10 to -0.12 | -0.12 to -0.16 | -0.06 to -0.09 |
| 6:12 | -0.29 to -0.40 | -0.27 to -0.42 | -0.28 to -0.35 |
| 7:00 | -0.41 to -0.56 | -0.37 to -0.55 | -0.31 to -0.49 |
| 12:00 | -0.55 to -0.58 | -0.42 to -0.49 | -0.18 to -0.26 |
| 16:30 | -0.40 to -0.51 | -0.39 to -0.65 | -0.19 to -0.20 |
| 17:48 | -0.24 to -0.29 | -0.19 to -0.44 | -0.14 to -0.19 |
| 18:30 | -0.14 | -0.13 to -0.19 | -0.08 to -0.11 |
| 20:00 | -0.04 to -0.06 | -0.04 to -0.08 | +0.02 to +0.05 |

The darkest places at 0:00, 18:30 and 20:00 are down by up to 0.26. Without the change to the rows, night was 0.4 to 0.75 darker.

## Cost (P4000, two windows 2560x1440, old and new engines in turn)
Reef at noon, 60 % of the lines: 43.6 -> 43.9 ms (3 turns each). The local contrast switched on and off in one engine: about +0.4 ms, so it is all of it.
Open ocean, all lines: 31.7 -> 31.8 ms (2 turns each), inside the scatter.

## Pictures: `stills/`, old left, new right.

Flicker: with everything held still, new is as steady as old (whole picture at most 0.02 % of full scale from frame to frame).
