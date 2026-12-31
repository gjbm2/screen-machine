# The first try on the TVs (25 Dec 2026, 04:12 to 04:21; nobody watching)

The TVs are back on `kiosk.service`. HDR is off in `~/kiosk-hdr/kiosk-hdr.env`. Clips: `~/kiosk-hdr/clips` on the mini-PC (192.168.1.10).

| | |
|---|---|
| Over and back | under 10 s to both pages connected, each time (four switches) |
| Art with HDR off | the same as the old stack to the last value (`grim`, both TVs; the art was dimmed for the night, brightest value 3, so look again by day) |
| Chrome 159 and room_service | was blocked: a page from the public address may not reach the LAN (Local Network Access). Mended: `--ip-address-space-overrides` for our own address in `kiosk-hdr-launch`. It does not show in `--headless`: `lna2.sh` tests it in a headless sway |
| HDR on north | sway says on. **Chrome only sees it if HDR is on when it starts**: turned on later, `(dynamic-range: high)` stays false. Set it in `kiosk-hdr.env`, then restart the unit. Then it is true on both TVs' Chromes, south too, though south's output is SDR |
| Depth on the wire | not proven. The driver's plane and pipe say bpp=24 (8 bit) with HDR on; read before Chrome saw HDR |
| Has anybody seen it | no |

**Dropped frames** (north, 10 s each, `ab.sh`; shown a second)

| clip | new stack, HDR on | old stack |
|---|---|---|
| ocean-sdr, 1440 lines | 52.2, 52.1 | 59.9, 59.9 |
| ocean-hdr, 1440 lines | 52.4, 52.5 | 58.5 |
| art, 4K | 44.9 (hdr) | 60.0 (sdr) |

So it is the new stack, not the HDR clip. (The new stack with HDR off was measured later: no drops.) The graphics clock was at its most (1200 MHz) in all three looks. **Mended since: see the trial at 04:54, below, and what is still open there.**

## Why it dropped (25 Dec, 05:00; found off the TVs)

The mini-PC's planes take *compressed* buffers only in 8 bit (read from the driver). For HDR, Chrome drew in compressed half float, so nothing it
drew could go straight to the screen, and sway copied every 4K frame.
Graphics engine used at 4K60, clip ocean-sdr, two runs each where the clip played (`headless_bench.py`):

| | sway | Chrome | together |
|---|---|---|---|
| SDR, straight to the screen | 0% | 26% | 26% |
| SDR, copied by sway | 62% | 19% | 81% |
| HDR as first tried (half float, copied) | 66% | 35% | 101% |
| HDR in 10 bit, still copied | 67% | 34% | 101% |
| **HDR in plain 10 bit, straight to the screen** | **0%** | **52-54%** | **52-54%** |

- The mend is in wlroots (`build/wlroots-client-formats.patch`, `KIOSK_HIDE_F16`, `KIOSK_HIDE_CCS`; on by default): sway no longer offers Chrome the formats the screen can't take.
- `tv_trial.py` tries versions on the north TV and reads the real signal from the driver. It ends on `kiosk.service`.
- In the headless bench Chrome's hardware decoder sometimes stops for good (`DECODER_UNDERFLOW`), on both stacks. Cause not known; those runs are marked and don't count.

## The trial on the TVs (25 Dec, 04:54 to 04:59; `tv_trial.py`, north, 8 s a clip; nobody watching)

Shown a second, and the graphics engine's time for sway:

| | ocean-hdr | ocean-sdr | art, 4K | sway |
|---|---|---|---|---|
| old kiosk | 58 | 59.4 | 60 (sdr) | 0% |
| new stack, HDR off | 60 | 60 | 60 (sdr) | 0% |
| HDR as first tried, twice | 52.5, 52.5 | 52.5, 52.5 | 45, 44.9 | 65-70% |
| **HDR mended, twice** | **60, 60** | **56.5, 60** | **59.9, 60** | **0%** |
| mended, 4:2:0 asked for but not in force | 60 | 60 | 60 | 0% |
| mended, `KIOSK_VIDEO=copy` | 52.4 | 60 | 11.4 | 0% |

- **The mend works and is the default now**: HDR on north, off on south. South's Chrome is no longer told about HDR.
- **10 bit was not tested**: in `mended-420` there was no mode set. The driver works out format and depth only when something about the signal
  changes, and the marks left by the try before were the same. Both mode sets that the log has with HDR on were 8-bit RGB, 594 MHz.
- **It left north marked as HDR.** The old kiosk's sway doesn't know the HDR10 and BT.2020 marks, so it left them, and north was sent SDR art flagged as
  HDR after each try, until 05:02. By wlroots' source these two are all the new sway sets that the old one doesn't. Now the unit's stop step clears them
  on every way out (`kiosk-hdr-signal`), and 25 s later the whole driver state is compared with the clean kiosk's and logged in `/var/log/kiosk.log`.

**True 10 bit** (`KIOSK_10BIT_NORTH=on`; not yet tried on the TVs): the driver is given the TV's EDID with 4K60 in 4:2:0 only, so that 10 bit fits (371 MHz).
It makes 4:2:0 with the BT.709 matrix though the TV is told BT.2020: greys stay, but a strong red loses about 25 in 1000 of its signal. A matrix in the display
pipe undoes that, exactly on paper. Without 10 bit: 8 bit, limited range, 219 steps for the whole HDR range, so banding is to be expected in dark
and smooth areas. The driver dithers only to 6 bit and sway not at all; whether Chrome can dither video is not known.

**Still open before it stays on:** the 10-bit tries, and somebody looking at it (`tv_trial.py --show`).

## True 10 bit works (25 Dec, 05:08, `tv_trial.py`, both tries once)

| try | clips shown a second (ocean-hdr, ocean-sdr, 4K art-hdr) | on the cable to north, from the driver's own log of the mode set |
|---|---|---|
| `10bit` | 60, 60, 60, none dropped | YCbCr 4:2:0, 10 bit, 371250 kHz, colour matrix off |
| `10bit-colour` | 60, 60, 60, none dropped | YCbCr 4:2:0, 10 bit, 371250 kHz, colour matrix on |

South stayed RGB, 8 bit, SDR. Afterwards: "clean, the same as before the HDR kiosk", also in the check 25 s later. The stop step, the fresh mode set and the matrix are
thereby proven to run. **Not known: how it looks.** Nobody has seen it, and only an eye can say whether the colours are right with the matrix.

Next: the owner compares by eye, `sudo python3 ~/kiosk-hdr/trial/tv_trial.py --show 10bit-colour` (3.5 minutes, comes back by itself).
From 04:21 (or a little before) to 05:02 north was told HDR while the old kiosk showed SDR art: the lead's first tries went back without clearing it.

## The graphics chip has almost nothing to spare in HDR (26 Dec)

Frames really shown (Chrome's presentation times, `tools/room/tv_smooth`), chip load in brackets:

| On the TVs | North | South |
|---|---|---|
| open ocean on both, HDR, as sent before | 57-58, 99-173 late a minute | 60, 7-50 late a minute (83-86%) |
| the same, after the changes below | 60.0, 12 late a minute | 60.0, 17 late a minute (86%) |
| jellies on both, not HDR, sent as 4K60 | 55.8 | 57.1 (101%) |
| open ocean on north, an art clip on south | 51.8 | 28.3 (101%) |

Changed: no dither layer on an HDR screen, HDR sent at 30 Mbit/s a TV (two were 82-86 on a link whose slowest twentieth is 81), and the P4000 may draw a
little less than the scene asks for.

**The next gain is a newer kernel.** Chrome has to draw in plain 10 bit because 6.8 cannot show compressed 10 bit. Off screen, both TVs' clips paused: 29 and 39%
of the chip plain (the 29 run stalled), 25 and 28% compressed. The kernel's source has it: `tgl_plane_format_mod_supported` in 6.17's
`skl_universal_plane.c` allows compressed 2101010, 6.8's `gen12_plane_format_mod_supported` does not. Then `KIOSK_HIDE_CCS=0`. 
**Done, 26 Dec 20:25: the kiosk runs 6.17.0-42** (`kernel_617.sh`, then `keep`), compressed 10 bit straight to both TVs (AB30, 30 bits on the wire):

| On the TVs | North | South |
|---|---|---|
| open ocean on both, 45 s, settled | 60, 4 late a minute | 60, 4 late a minute (52-58%, mostly at 650-950 MHz, not 1200) |
| jellies on both, not HDR | 60, 0 | 60, 10 (72%) |
| open ocean on north, an art clip on south | 60, 6 | 30, the clip's own rate (87%) |

The driver's YCbCr matrix is still BT.709 in 6.17, so `kiosk-hdr-signal`'s colour matrix is still right. Way back: `grub-set-default` to the 6.8 entry
(still installed); `KIOSK_HIDE_CCS` follows the kernel by itself, in `~/kiosk-hdr/kiosk-hdr.env`.

The kiosk's network port went down by itself at 17:45:00 and 19:39:31, three seconds each; at 19:39 both TVs had no data for 9.6 s.
