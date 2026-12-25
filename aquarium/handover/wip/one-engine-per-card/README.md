# One Unreal on each graphics card

The owner, 25 Dec: "use the more powerful card for world simulation, and one gpu per output device". Written and tested with the stand-in engine
only. **Not applied, and never run with the real Unreal.** No plug-in change, so no build.

- `service.patch`: the service can run several engines. With today's flags (`--adapter 0`) it does what it did: one engine draws every screen.
- `switch-on.patch`: `--adapter 0 --adapter 1` in `sm-aquarium.env`. **Way back: take the second one out** and restart the aquarium.

## How it works
- One world, one day, one breeze, one scene, in the service as before. Every engine gets the same roster, states and settings. The waves come from
  the world's time, so they are the same in both.
- The world is worked out on the processor (3 to 5 ms a step), not on a card. So neither card pays for it.
- A screen is drawn on its own card: `live.gpu` in `publish-destinations.json`. That number must be Unreal's number for the card; here they agree.
- A card with one window open draws it at `--size` (3840x2160), with two at `--size-shared`. **So HDR goes out at 4K on both TVs as soon as this is
  on.** For a first try at today's size: `--size 2560x1440`.
- HDR: with two engines a window gets half of `--bitrate-hdr-mbps` (40 of 80) from the start, also when it is alone. Otherwise the first TV's
  picture would break when the second joins.
- One engine dies: the other's picture goes on untouched. After 2 failures in a row, or a start longer than 90 s while the other has a picture,
  the other engine draws that screen too. It goes back when the slow one is up, or, after failures, when the scene changes or everybody has left.
- `/healthz` as before. `/api/v1/status`: `engine` is the first one that is live, `engines` has them all with `adapter` and `screens`.
- Logs of the second: `aquarium_engine_1.log`, and Unreal's own `aquarium_1.log`.

## To measure with the real Unreal, before it stays on
1. Memory of the P4000: 4.6 to 5.4 of 8 GB was in use without this, and the engine took 3.7 GB for two windows. If it does not fit, the
   build session has to leave the card first (through its queue; not built here).
2. A start of both at once: it was about 25 s for one.
3. Each card's ms a frame and each TV's frames a second, against 29 for both on one card (open ocean, 25 Dec 10:46).
4. Two Unreals from the same slot at once (`Live_a`): nothing known against it, and not tried.

## Known differences between the two pictures
The boat's wash: its bubbles are random in each engine (`SMWake.cpp`), so they do not match across the gap between the TVs. Its place and shape do.

## Tests
`test_two_engines.py`: 10, over real links, with two stand-in engines. With the existing link, hub, supervisor, exhibits and service tests: all pass.
`sharp-4k/aquarium-4k-hdr.patch` has been refitted: it goes on after `service.patch`. The two together pass the service tests and the feed tests.
