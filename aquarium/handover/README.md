# The aquarium: handed over to PC22

Written on the laptop, 23 Dec 2026, evening. The owner moved all aquarium work to PC22 while it was being built, so
some of it is finished, some half done. **Set the machine up first with `docs/PC22_AQUARIUM.md`**, then work from here. When a
builder's note is used up, delete it; when they all are, delete this folder and its line in CLAUDE.md.

## Read in this order

| | |
|---|---|
| `docs/PC22_AQUARIUM.md` | setting PC22 up, step by step |
| `docs/AQUARIUM.md` | the contract: frames, wire formats, ports, the service |
| `aquarium/README.md` | how the picture is made, and the push-and-look loop |
| `single-fish.md`, `schools.md` | how animals move: the model is `research_notes/Aquarium animal motion/model.md` |
| `sea.md` | the FFT sea that replaces today's surface |
| `look.md` | the reef's look, its open faults, and every weak spot the builders reported |
| `portal.md` | the window edge (underwater-house frame) |
| `night-and-soak.md` | day into night, and the long-run checker |
| `docs/AQUARIUM_VIEWS.md` | the owner's agreed list of views to build after the reef |

`wip/<name>/` holds unfinished work that is **not** in the running code; the note of the same name says how to apply it.

## What the owner asked for

Their words, 23 Dec: "want a fully featured first scene ready for integration into the app, proprely built"; "realism and
verisimilitude are the main requirements -- this should be visually scintilating and enaging". Watching it live they then said:

1. "your fish are swimming backwards"; "we need a much more sophisticated movement model for the fish. again, don't guess; start with
   research first"; the bodies "don't seem to articulate / bend"; schooling, scattering from a predator and re-forming from prior art. → `single-fish.md`, `schools.md`
2. "wave model is far too static ... something less linear"; "don't do first principles research on how seas move ... there are lots of
   mature implementations". → `sea.md`
3. "still stuttering/halting tho. not continuous pacing". → next section
4. "delays are fine -- nothing we're building is reacting in real time (yet)": always trade delay for evenness.
5. By name: moving caustics, volumetric light, sun rays, the water surface, iridescence, distance limiting visibility.

Standing rules: no Unreal editor window, everything scripted; prior art before derivation; one running session that is pushed into.
Keep replies to the owner very short.

## The live picture's path, and what made it halt

Unreal (Windows, HEVC over a socket) → aquarium service :8707 → stream_service scene `aquarium` (decodes on the card, holds a few frames)
→ encoder → the page. On the laptop it halted for two reasons, both fixed there:

- **The encoder pipe.** With `encoder: ffmpeg` every frame leaves the card, goes through a pipe and back: at 2560 x 1440 the write alone took
  18 ms (p95 47) of the 16.7 ms a frame has. `"encoder": "nvenc", "workers": "proc"` keeps frames on the card. PC22's screens already
  have both. Its `default` is still `ffmpeg`, so a new screen would get the slow path.
- **An empty page buffer.** The page never rebuilt its half second once it had run dry. `MseLivePlayer.ts` now pauses once to
  refill (4 stalls in 3 s, at most every 10 s). **This changes every live screen, not only the aquarium.** Not yet seen to fire live.

Also changed: profile `hevc-1440p60` (500 ms at the page, up to 16 finished frames waiting for the encoder, and 4 s of overload before 60 -> 30 fps:
`slots` and `patience_s` in `profiles.py`; other profiles keep their old behaviour); the scene keeps 9 decoded frames in hand.

**Measured on the laptop** (one 8 GB laptop card, live reef and builders on it together): no late frames for most of a minute, 410-510 ms in hand on the page,
60 fps for about 35 s, then 30 when the card got busy. **60 fps held over a long time has never been shown**, and later that evening the card was
power-capped, so measure afresh. Unreal alone drew the reef in 8-9 ms at 2560 x 1440, `--resolution 0.5`.

To see where frames are lost: `curl :8702/api/diag` (`window`: `late_pct`, `write_ms`, `encode_queue`; `client`: `buffered_ms`, `stalls`) and
`curl :8707/api/v1/status` (`views.*.missed`, `engine.stats`, `world.p99_ms`). `aquarium/handover/tools/pace.py <screen>` and `window.py` print both every few seconds (run from the repo root with `PYTHONPATH=.`).
The frame-rate badge: Room page, the screen's card, More, "Frame rate on the screen".

Written but not yet built into the plug-in that ran: `DrawBehind` 0.150 s in `SMSubsystem.cpp` (was 0.050), which hides uneven world ticks. The next
`unreal_build` picks it up; the live run still had 0.050.

## What must be decided or measured on PC22

- **Which card draws and which encodes.** The laptop did everything on one. On PC22 the RTX 4060 is GPU 0 (also the desktop's) and the P4000 is GPU 1,
  which Unreal 5.9 calls out of support; nobody has tried it. The owner may replace the P4000 with a 5000-series card: don't bend the design round it.
- **Two windows into one world** (north and south screens): the plug-in and service support several views; only one has ever been live.
- **The Aquarium mode is only in the laptop's `room/modes.json`.** finsbury needs its own entry (copy it; the lamps and the profile are the laptop's choice) and
  the `aquarium` capability on, last.
- The TVs' true sizes and places, for the off-axis windows.

## Suggested order

1. Set-up (`docs/PC22_AQUARIUM.md`), then a still, then live on one screen with the code as it is.
2. The fish movement: finish, watch it, put it live. It is what the owner complained of most.
3. The FFT sea. 4. The look's open faults. 5. The portal edge. 6. Night. 7. A soak of several hours. 8. A Spectre card. 9. The next views.
