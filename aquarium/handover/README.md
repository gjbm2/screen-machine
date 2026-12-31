# The aquarium: where it stands

**Start here after a restart: [RESUME.md](RESUME.md)** (24 Dec, 00:15: what is live, what is in hand, the order).

23 Dec 2026, 21:30, PC22. The reef came from the laptop that evening and is live in the Lab. One lead session runs it, with several builders. When a builder's note
is used up, delete it; when they all are, delete this folder and its line in CLAUDE.md.

**Starting another scene? Read `docs/AQUARIUM_NEW_SCENE.md` instead of this.**

## Read in this order

| | |
|---|---|
| `WORKING_ON_PC22.md` | the rules for sharing this machine, the build session and the files |
| `docs/AQUARIUM.md` | the contract: frames, wire formats, ports, the service |
| `aquarium/README.md` | how the picture is made, and the push-and-look loop |
| `sea.md`, `look.md`, `schools.md`, `single-fish.md`, `night-and-soak.md`, `portal.md` | one note per job. All were written on the laptop; a job's builder brings its own up to date. **Where a note and the git log disagree, believe the log** |
| `docs/AQUARIUM_VIEWS.md` | the owner's agreed list of views to build after the reef |
| `docs/PC22_AQUARIUM.md` | setting a machine up from nothing (done here) |

`wip/<name>/` holds unfinished work and measuring scripts that are not in the running code.

## Live now

- Two windows onto one reef, `devtest-l` and `devtest-r` (Room page, Lab, Aquarium), at 2560 x 1440 each, 33 to 46 fps. One window alone is drawn at 3840 x 2160 and held 59.9 fps.
- The windows are the drawing room's two TVs' (`devtest-l` the south one, `devtest-r` the north), seen from the room's point "Room centre". Since 24 Dec, 22:11 the TVs show the aquarium too, in the drawing room's Aquarium mode: **before any restart or publish, `/healthz` must say 0 viewers**, for the owner may be sitting in front of it.
- The sun crosses the sky with the daylight setting, and the moon has its own way at night. Fish swim by kicks, scatter from the shark and form up again.

## In work (see the git log for what has landed)

| Job | State at 21:30 |
|---|---|
| Sea surface (FFT) | written; its first build showed a checkerboard, being rebuilt. **First in the Unreal queue** |
| Reef layout and look | being laid out again for the two real windows, with open sand in both; new coral colours written, not yet rendered. Second |
| Day and night | night colours and stronger low-sun beams written; they need the plug-in that goes out with the sea. Third |
| Anemones | design settled, preview being made. Fourth |
| Schools | big schools (up to 1,000), hunting; code only |
| Swimming | 9.3 ms a step in its last test, on a busy core, against a goal of 8; whole-spine bending next, which needs a plug-in build |

Also open: two windows at 60 fps (Unreal's render thread, 21 to 30 ms); a soak of several hours; a Spectre card; the window's edge checked on the live picture; the TVs' measured sizes.

## What the owner asked for

Their words, 23 Dec: "want a fully featured first scene ready for integration into the app, proprely built"; "realism and
verisimilitude are the main requirements -- this should be visually scintilating and enaging"; "really compelling and convincing". And, watching it live:

1. "your fish are swimming backwards"; "we need a much more sophisticated movement model for the fish. again, don't guess; start with research first"; the bodies "don't seem to articulate / bend"; schooling,
   scattering from a predator and re-forming from prior art. → `single-fish.md`, `schools.md`
2. "wave model is far too static ... something less linear"; "don't do first principles research on how seas move ... there are lots of mature implementations". → `sea.md`
3. "still stuttering/halting tho. not continuous pacing". → next section
4. "delays are fine -- nothing we're building is reacting in real time (yet)": always trade delay for evenness.
5. By name: moving caustics, volumetric light, sun rays, the water surface, iridescence, distance limiting visibility.
6. "on the 4060 at least we should be able to maintain 60fps at 4K. it may be we have to compromise on the P4000".
7. "daylight change setting should surely vary angle of incident sunlight too"; "at night there should be moonlight".
8. "I'd have thought to see much larger schools of fish sometimes"; "one of the most beauiful things is watching very alrge schools".
9. "you should be taking the viewpoint geometry from the room config"; a viewpoint in the room layout, not one named for the aquarium.
10. "neither of the dev windows now shows any sand --- bit of a shame."
11. "I'd like to see some sea anemones in the mix, waving / opening / lcosing etc".

Standing rules: no Unreal editor window, everything scripted; prior art before derivation; one running session that is pushed into.
Keep replies to the owner very short.

## The live picture's path, and what makes it halt

Unreal (Windows, HEVC over a socket) → aquarium service :8707 → stream_service scene `aquarium` (decodes on the card, holds a few frames)
→ encoder → the page. What has made it halt so far:

- **The encoder pipe.** With `encoder: ffmpeg` every frame leaves the card, goes through a pipe and back: at 2560 x 1440 the write alone took
  18 ms (p95 47) of the 16.7 ms a frame has. `"encoder": "nvenc", "workers": "proc"` keeps frames on the card. All of finsbury's screens have both (`deployments/finsbury/live/stream_switches.json`); the `default` is still `ffmpeg`, so a new screen
  would get the slow path.
- **An empty page buffer.** `MseLivePlayer.ts` pauses once to refill (4 stalls in 3 s, at most every 10 s).
- **A busy PC.** The renderer halves the rate of a screen it can't keep up with ("60 -> 30 fps: computer busy"). `out_fps` still says 60; the true rate is `content_fps`.

To see where frames are lost: `curl :8702/api/diag` (`window`: `late_pct`, `write_ms`, `encode_queue`, `content_fps`; `client`: `buffered_ms`, `stalls`) and
`curl :8707/api/v1/status` (`views.*.missed`, `engine.stats` with `rt_ms` and `gpu_ms`, `world.p99_ms`). `aquarium/handover/tools/pace.py <screen>` and `window.py` print both every few seconds
(run from the repo root with `PYTHONPATH=.`).
