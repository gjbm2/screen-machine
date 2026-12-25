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

So it is the new stack, not the HDR clip. Not measured: the new stack with HDR off. The graphics clock was at its most (1200 MHz) in all three looks. **Do not leave it on until this is mended.**

## Why it drops, and the mends to try (25 Dec, 05:00; off the TVs only, the TVs have not seen the mends)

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
- `tv_trial.py` tries it on the north TV against HDR off and the first version, and reads the real signal from the driver. It ends on `kiosk.service`.
- 10 bit at 4K60: the 6.8 driver drops RGB to 8 bit before it thinks of 4:2:0. `edid_420.py` makes the TV offer 4K60 in 4:2:0 only, and then 10 bit fits. By the source; not tried.
- In the headless bench Chrome's hardware decoder sometimes stops for good (`DECODER_UNDERFLOW`), on both stacks. Cause not known; those runs are marked and don't count.
