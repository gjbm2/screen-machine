**27 Dec: both cards run the packaged program (`tools/slot_program.py`), HDR sent at 4K, ray tracing on the RTX 4060 (free in open ocean; +150 MB).** Every scene on both TVs, settled, drawn right:

| fps | open ocean | jellies | penguins | big tank | reef | planted | home reef | kelp | goldfish | deep sea | terrarium | cichlid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RTX 4060 (south) | 60 | 60 | 60 | 60 | 60 | 60 | 60 | 60 | 60 | 60 | 60 | 60 |
| P4000 (north) | 55 to 60 | 60 | 55 | 55 | 48 | 45 | 44 | 43 | 41 | 36 | 33 | 29 |

- Each engine fits its own share (`fit.py`): a better card in the P4000's place shows more with no setting changed.
- Sending 4K costs the P4000 about 2 ms a frame (reef 53 -> 48 fps, penguins 60 -> 55). Not the encoder's preset, nor its adaptive quantisation (`sm.HdrAq`), nor, any more, the scaling pass.
  Drawing at 0.42 instead of 0.5 won 4 fps in reef and none in penguins: not kept.
- `r.PSOPrecache.GlobalShaders=0` is needed: without it the P4000's engine ends at its start (it cannot build the ray-tracing shaders).
- `tools/scenes.sh SCENE...` measures scenes in turn on both TVs. Processor, whole PC, open ocean on both: 63 to 69 %.

**26 Dec, 21:00: the driver stalled with no Unreal engine running** (both closed at 20:56; the monitors off at 20:57:29, the 5K gone at 21:00:09). So the split is not its cause.

**26 Dec, 09:41: the driver stalled again, and Windows with it.** The monitors went off at 09:34:34. No aquarium was live and no screen had a session. What was running:
the cook of the packaged program (from 09:32) and one private Unreal on the P4000 (HDR, 1440 lines, up from about 09:36); its log's last frame is 480, at 09:40:35 or before.
Linux still ran; every `nvidia-smi` hung in `dxgkio_enum_adapters3`, Windows programs and Spectre did not answer, and it had not recovered by 10:12.
A dump taken during the stall: `C:\Users\Greg\monitor-wake-test\gpu-stall\stall-20261226-094154.dmp` (6.5 GB). So two live engines are not needed for this stall.
**Until its cause is fixed: no Unreal, private or cook, is started while the monitors are off** (last `display state` in `monitor-wake-test/display-watch.log`: 1 on, 0 off).
`tools/`: `ab.sh` (one set of switches against another on the Lab screens) and `guard.py`; the frozen open-ocean moment for `--play` is `~/.cache/ocean-moment.pkl`.

# One Unreal on each graphics card

The owner, 25 Dec: "use the more powerful card for world simulation, and one gpu per output device". **On since 26 Dec** (`sm-aquarium.env`).
Way back: take `--adapter 1` out and restart the aquarium.

**The run of 26 Dec, 08:38 to 08:43**: open ocean, devtest-l (4060) and devtest-r (P4000), 2560 x 1440, the P4000 empty before, the monitors awake.
`driver_stall.py` healthy before and after; the driver never took longer than 0.32 s to answer.

| | RTX 4060 | P4000 |
|---|---|---|
| frames a second, middle | 60 | 30 (35 falling to 27) |
| ms a frame on the card | 11.7 | 32.9 |
| least memory free, MB | 382 | 4211 |
| heat | 67 C | 82 C, and its clock fell from 1708 to 1544 MHz |

Start of both together: 31 s to live. The world's step: 3.6 to 5.6 ms on the processor, once for both.
Processor, settled (26 Dec, 08:45; Xeon W-2255, 10 cores, 20 threads): the whole PC 77 %. The two Unreals 3.8 and 1.9 threads, the renderer's two workers 1.3 and 0.7,
**the world's simulation 0.3**. About 4 threads could not be put to a program (Windows does not show its protected ones).

**Not tried: with the monitors asleep**, which is when the freeze of 25 Dec came. What follows was written before this run.

## Found, 25 Dec evening: the trigger was the desktop's 5K monitor, not the two engines
The Dell UP2715K (`DISPLAY\DEL40B6`, on the RTX 4060) falls off the card some time after Windows turns the monitors off. Windows' own log
(`Microsoft-Windows-Kernel-PnP/Device Management`, id 1010): its USB hub went at 11:02:40, the monitor at 11:02:43, back at 11:02:46; the driver stood still from 11:02:47.

| The 5K dropped, 23 to 25 Dec (`gpu_watch.jsonl` running) | times | driver stalls over 14 s in the next half hour |
|---|---|---|
| while Windows had the monitors off (24 Dec 11:21, 11:35; 25 Dec 01:35, 11:02, 11:06) | 5, in 3 episodes | all 5; each episode's first stall came 9 to 25 s after the drop |
| while the monitors were on | 16 | none (the gap after 24 Dec 19:10 is the PC restarting) |

- The first two episodes had no second live engine. So the split is not needed for the fault.
- It was a stall, not a dead driver: calls were answered at 11:04:43 (Linux: "did not find packet to complete"), 11:06:22, 11:11:39 (a monitor event at the same second) and 11:22:16, then it stuck again.
- Our 12 s encoder rule and the renderer's 10 s rule ended the programs that were waiting.
- Of the 16 with the monitors on, at least 9 (probably 14) were its mains being cut (its smart plug, Win+\), not the monitor dropping by itself; at 01:35, 10:27, 11:02 and 11:06 it dropped by itself. So "asleep" is not cleanly separated from "by itself".
- Being investigated in local-automation: `docs/GPU_STALL_ON_MONITOR_SLEEP.md` there. No newer driver covers both cards.
- **Not proved by experiment.** Why the driver holds both cards for this is not known. It is an inference from the times above.
- The blue screen of 20:06 came from the rescue (the 4060 was removed and re-added by `pnputil` at 20:01), not from the freeze.
- **Never touch the owner's monitor sleep settings (owner, 25 Dec: no).** The answer has to work with monitors that sleep. The memory guard below is not a fix for this.

## The freeze of 25 Dec, 11:02: what the logs say
| Time | |
|---|---|
| 11:00:15 | the desktop's monitors go off (display-watch.log) |
| 11:02:20 | both engines start; the build session is still on the P4000 |
| 11:02:39, :40 | both pictures are there |
| 11:02:44 | 4060: 7665 of 8188 MB. P4000 (the lead's reading, no time noted): 7690 of 8192 MB. The renderer still draws on both cards |
| 11:02:47 | card 0's engine hangs inside an NVENC call (it died at 11:02:58.9 by the 12 s rule) |
| 11:02:49 | the renderer has stopped on both cards; its two workers never answer again |
| 11:04:55 | card 1's engine: ended by the same rule, 12 s after its video link closed, so while its encoder was being closed |

- **Everything on both cards stopped within about 2 s, the renderer's CUDA too.** So it is the driver, not one engine's encoder.
- The card is chosen rightly: each log says `Chosen D3D12 Adapter Id` 0 and 1, and NVENC is opened on Unreal's own device (`SMEncoder.cpp`, `Open`). No CUDA in it.
- The drawing had finished: "the GPU did not finish a frame" comes after 10 s, before the 12 s rule, and neither log has it.
- **The cause is not proved.** Two things were new at once: a P4000 nearly full (7690 MiB; `private_engine.py` ends its engine at 7700), and two
  D3D12-to-NVENC engines encoding on both cards at the same time (`private_engine.py` never runs beside a live picture).
- Not the cause: a full 4060. It has had 171 minutes above 7500 MB since 22 Dec with no trouble (`gpu_watch.jsonl`).
- Another, older fault: the three resets of the 4060 (24 Dec 11:29 and 16:40, 25 Dec 01:48) each came 4 to 8 minutes after the monitors were woken, the card idle.
- Windows ended in a bugcheck at about 20:07 (0x3B, `dxgkrnl.sys`), after nine hours frozen.

## The guard (in the service since the evening of 25 Dec; does nothing with one `--adapter`)
The second engine starts only with 4800 MiB free on its card (`NEED_MB` + `KEEP_MB` in `engine.py`), read every second. With less than 1000 free it is stopped and
the first card draws its screen, until everybody has left or the scene changes. The build session on the P4000 (3398 MiB used, 4794 free, 25 Dec 20:20) is enough to refuse it.
It takes away the first suspect only. If two encoders are the cause, it does not help.

A next try changes one thing at a time, and only when the owner says so: the build session off the P4000 first, memory read on both cards before the second engine
starts, and `driver_stall.py` healthy before and after.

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

## Still to measure with the real Unreal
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
