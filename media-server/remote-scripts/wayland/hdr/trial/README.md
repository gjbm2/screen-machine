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
