"""The SHAPE message (type 4): the points the jellies are drawn from, sent right after STATE in the same bytes
(aquarium/handover/jellies-contract.md section 2). The C++ copy is Plugins/SMAquarium/.../SMShape.h.

A row is 576 points of four values, in Unreal's axes and centimetres; ``w`` carries the row's own numbers.
"""
from __future__ import annotations

import struct

import numba
import numpy as np

from . import protocol as pr

SHAPE = 4
WIDTH, ROWS = 576, 80                     # points in a row, rows in all: the texture is WIDTH x 2 ROWS
JUMPED = 1                                # row flag: do not blend it with the tick before
ROW = struct.Struct("<HHf")               # row, flags, range in cm
ROW_BYTES = WIDTH * 4 * 2                 # int16 x 4
MAX_RANGE = 100_000.0                     # a kilometre: anything beyond is a fault
MAX_BODY = ROWS * (ROW.size + ROW_BYTES)
assert ROW.size == 8 and MAX_BODY < pr.MAX_PAYLOAD


@numba.njit(cache=True, error_model="numpy")
def _largest(a):
    """The largest size of any value; infinite if one is not a number."""
    most = np.float32(0.0)
    for v in a.flat:
        v = abs(v)
        if not v <= most:
            if v != v:
                return np.float32(np.inf)
            most = v
    return most


@numba.njit(cache=True, error_model="numpy")
def _whole(a, scale, out):
    a, out = a.ravel(), out.ravel()
    for i in range(a.size):
        out[i] = np.int16(np.rint(a[i] * scale))


def pack_shapes(rows, *, seq: int, time: float, epoch: int) -> bytes:
    """rows: list of (row, flags, range_cm, array [576, 4] in cm). Values beyond the range are held at it, ``w`` too, so the
    range has to cover ``w`` (up to 100) as well; None measures it, which is the safe choice."""
    n = len(rows)
    heads, data, seen = bytearray(), np.empty((n, WIDTH, 4), "<i2"), set()
    for i, (row, flags, reach, a) in enumerate(rows):
        if not 0 <= row < ROWS or row in seen:
            raise pr.ProtocolError(f"shape row {row}: outside 0-{ROWS - 1}, or sent twice")
        a = np.ascontiguousarray(a, np.float32)
        if a.shape != (WIDTH, 4):
            raise pr.ProtocolError(f"shape row {row}: {a.shape}, not ({WIDTH}, 4)")
        most = float(_largest(a))
        reach = most if reach is None else float(reach)
        if not (most < np.inf and 0 <= reach <= MAX_RANGE):
            raise pr.ProtocolError(f"shape row {row}: range {reach}, largest value {most}")
        seen.add(row)
        heads += ROW.pack(row, flags, reach)
        if most > reach:
            a = np.clip(a, -reach, reach)
        _whole(a, np.float32(32767.0 / reach if reach > 1e-6 else 0.0), data[i])
    size = len(heads) + data.nbytes
    return b"".join((pr.HEADER.pack(pr.MAGIC, pr.VERSION, SHAPE, 0, size, seq & 0xFFFFFFFF, time, n, 0, epoch), heads,
                     data.tobytes()))


def unpack_shapes(h: pr.Header, body: bytes) -> list[tuple[int, int, float, np.ndarray]]:
    n = h.index
    if h.type != SHAPE or n > ROWS or len(body) != n * (ROW.size + ROW_BYTES):
        raise pr.ProtocolError(f"shape of type {h.type}, {n} rows, {len(body)} bytes")
    out, seen = [], set()
    for i in range(n):
        row, flags, reach = ROW.unpack_from(body, i * ROW.size)
        if row >= ROWS or row in seen or not 0 <= reach <= MAX_RANGE:
            raise pr.ProtocolError(f"shape row {row}, range {reach}")
        seen.add(row)
        a = np.frombuffer(body, "<i2", WIDTH * 4, n * ROW.size + i * ROW_BYTES).reshape(WIDTH, 4)
        out.append((row, flags, reach, a * np.float32(reach / 32767.0)))
    return out


def split(message: bytes) -> list[tuple[pr.Header, bytes]]:
    """A world's message -> its parts, STATE then SHAPE (``protocol.unpack_header`` does not know type 4)."""
    out, at = [], 0
    while at < len(message):
        if len(message) - at < pr.HEADER_BYTES:
            raise pr.ProtocolError(f"{len(message) - at} bytes left over")
        magic, ver, type_, flags, size, seq, time, index, _, epoch = pr.HEADER.unpack_from(message, at)
        at += pr.HEADER_BYTES
        if magic != pr.MAGIC or ver != pr.VERSION or type_ not in (pr.STATE, pr.ROSTER, SHAPE) or at + size > len(message):
            raise pr.ProtocolError(f"bad header: magic {magic:#x} version {ver} type {type_} size {size}")
        out.append((pr.Header(type_, flags, size, seq, time, index, epoch), message[at:at + size]))
        at += size
    return out
