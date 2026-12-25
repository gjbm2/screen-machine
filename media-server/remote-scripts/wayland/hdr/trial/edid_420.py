#!/usr/bin/env python3
"""edid_420.py < EDID > EDID: the TV's own EDID, except that 3840x2160 at 60 Hz (VIC 97) is offered in 4:2:0 only.

Why: at 4K60 in RGB 10 bit doesn't fit the port (742 MHz, the port does 594), and the Intel driver then drops to 8 bit
before it ever thinks of 4:2:0. If the mode is 4:2:0 only, 10 bit fits (371 MHz) and the driver takes it.
How: a CTA "YCbCr 4:2:0 Video Data Block" (e2 0e 61). The HDR10+ block goes, to make room: nothing here sends HDR10+."""
import sys


def only_420(edid, vic=97):
    e = bytearray(edid)
    assert e[:8] == b"\0\xff\xff\xff\xff\xff\xff\0", "not an EDID"
    c = next(i for i in range(128, len(e), 128) if e[i] == 2)          # the first CTA block
    end = e[c + 2]                                                      # the detailed timings start here
    blocks, i = [], 4
    while i < end:
        n = 1 + (e[c + i] & 31); blocks.append(bytes(e[c + i:c + i + n])); i += n
    assert any(b[0] >> 5 == 2 and vic in [x if x > 192 else x & 127 for x in b[1:]] for b in blocks), "the TV doesn't list that mode"
    assert not any(b[0] >> 5 == 7 and b[1] == 14 for b in blocks), "already has a 4:2:0-only block"
    blocks = [b for b in blocks if not (b[0] >> 5 == 7 and b[1] == 1 and b[2:5] == b"\x8b\x84\x90")] + [bytes([0xE2, 14, vic])]
    data = b"".join(blocks); timings = bytes(e[c + end:c + 127]).rstrip(b"\0")
    body = data + timings
    assert 4 + len(body) <= 127, "no room"
    e[c + 4:c + 127] = body.ljust(123, b"\0")
    e[c + 2] = 4 + len(data)
    e[c + 127] = -sum(e[c:c + 127]) & 255
    return bytes(e)


if __name__ == "__main__":
    sys.stdout.buffer.write(only_420(sys.stdin.buffer.read()))
