"""The aquarium's wire formats (docs/AQUARIUM.md section 3). The C++ copy is Plugins/SMAquarium/.../SMProtocol.h.

Little-endian, packed. Python converts to Unreal's frame once, in ``unreal_pos`` and ``unreal_quat``.
"""
from __future__ import annotations

import struct
from typing import NamedTuple

import numpy as np

MAGIC = 0x51414D53            # b"SMAQ" little-endian
VERSION = 1
HEADER = struct.Struct("<IBBHIIdHHI")
HEADER_BYTES = 32
STATE, ROSTER, VIDEO, SHAPE = 1, 2, 3, 4  # SHAPE: shapes.py
KEY, DISCONTINUITY = 1, 2                 # VIDEO flags
HIDDEN, TELEPORT = 1, 2                   # REC flags
MAX_PAYLOAD = 16 << 20

SURGE = struct.Struct("<8f")              # dir x, dir z, amplitude, wavenumber, angular frequency, phase, current x, current z
GROUP = struct.Struct("<HHIII")           # species, stride, count, first slot, flags
REC = np.dtype([("p", "<f4", 3), ("q", "<i2", 4), ("phase", "<u2"), ("pect", "<u2"), ("amp", "u1"), ("pamp", "u1"),
                ("bend", "i1"), ("flags", "u1"), ("k", "i1", 3), ("spare", "u1")])
ROST = np.dtype([("slot", "<u4"), ("species", "<u2"), ("variant", "<u2"), ("scale", "<f4"), ("tint", "u1", 4),
                 ("seed", "<u4")])
MAX_EXTRA = 64                            # the most numbers of its own that a species can have after its REC
FULL_K = 7.0                              # curvature that fills a byte, per body length
assert HEADER.size == HEADER_BYTES and SURGE.size == 32 and GROUP.size == 16 and REC.itemsize == 32 and ROST.itemsize == 20


def rec_with(extra: int) -> np.dtype:
    """REC, and after it ``extra`` numbers of the species' own (field ``x``; 127 is 1.0). Its control_list row says ``"extra": n``."""
    if not 0 <= extra <= MAX_EXTRA:
        raise ValueError(f"{extra} numbers: {MAX_EXTRA} at most")
    return np.dtype(REC.descr + [("x", "i1", (extra,))]) if extra else REC


# world (x right, y up, view along -z, metres) -> Unreal (X = -z, Y = x, Z = y, centimetres)
C = np.array([[0.0, 0.0, -1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])


class Header(NamedTuple):
    type: int
    flags: int
    size: int
    seq: int
    time: float
    index: int
    epoch: int


class ProtocolError(ValueError):
    """The peer sent something that is not this protocol: drop the connection."""


def pack_header(type_: int, size: int, *, flags: int = 0, seq: int = 0, time: float = 0.0, index: int = 0,
                epoch: int = 0) -> bytes:
    if size > MAX_PAYLOAD:
        raise ProtocolError(f"payload of {size} bytes")
    return HEADER.pack(MAGIC, VERSION, type_, flags, size, seq & 0xFFFFFFFF, time, index, 0, epoch)


def unpack_header(b: bytes) -> Header:
    if len(b) != HEADER_BYTES:
        raise ProtocolError(f"header of {len(b)} bytes")
    magic, ver, type_, flags, size, seq, time, index, _, epoch = HEADER.unpack(b)
    if magic != MAGIC or ver != VERSION or type_ not in (STATE, ROSTER, VIDEO, SHAPE) or size > MAX_PAYLOAD:
        raise ProtocolError(f"bad header: magic {magic:#x} version {ver} type {type_} size {size}")
    return Header(type_, flags, size, seq, time, index, epoch)


def unreal_pos(p: np.ndarray) -> np.ndarray:
    """World metres (N, 3) -> Unreal centimetres."""
    p = np.asarray(p)
    return np.stack([-p[..., 2], p[..., 0], p[..., 1]], -1) * 100.0


def unreal_quat(yaw: np.ndarray, pitch: np.ndarray, roll: np.ndarray) -> np.ndarray:
    """(N,) radians -> (N, 4) x y z w in Unreal's frame. yaw: heading, 0 = into the scene (-z), + = towards +x (the
    viewer's right); pitch: + = nose up; roll: + = right side down (Unreal's FRotator senses)."""
    sp, cp = np.sin(pitch / 2), np.cos(pitch / 2)
    sy, cy = np.sin(yaw / 2), np.cos(yaw / 2)
    sr, cr = np.sin(roll / 2), np.cos(roll / 2)
    return np.stack([cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy,
                     cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy], -1)


def heading(yaw: np.ndarray, pitch: np.ndarray) -> np.ndarray:
    """The nose direction in the world frame for that yaw and pitch."""
    cp = np.cos(pitch)
    return np.stack([np.sin(yaw) * cp, np.sin(pitch), -np.cos(yaw) * cp], -1)


def records(pos_m, yaw, pitch, roll, phase, pect, amp, pamp, bend, spine, flags) -> np.ndarray:
    """Pack the world's arrays (world frame, SI, radians, phases in turns) into REC. ``spine`` (n, 3): curvature per body length."""
    r = np.zeros(len(pos_m), REC)
    r["p"] = unreal_pos(pos_m)
    r["q"] = np.rint(unreal_quat(yaw, pitch, roll) * 32767)
    r["phase"] = (np.floor(np.mod(phase, 1.0) * 65536)).astype(np.int64) & 0xFFFF
    r["pect"] = (np.floor(np.mod(pect, 1.0) * 65536)).astype(np.int64) & 0xFFFF
    r["amp"] = np.rint(np.clip(amp, 0, 1) * 255)
    r["pamp"] = np.rint(np.clip(pamp, 0, 1) * 255)
    r["bend"] = np.rint(np.clip(bend, -1, 1) * 127)
    r["k"] = np.rint(np.clip(np.asarray(spine) / FULL_K, -1, 1) * 127)
    r["flags"] = flags
    return r


def pack_state(groups: list[tuple[int, int, np.ndarray]], surge: tuple, *, seq: int, time: float, epoch: int) -> bytes:
    """groups: (species, first slot, array of REC or rec_with(n))."""
    parts = [SURGE.pack(*surge)]
    for species, first, rec in groups:
        parts += [GROUP.pack(species, rec.dtype.itemsize, len(rec), first, 0), rec.tobytes()]
    body = b"".join(parts)
    return pack_header(STATE, len(body), seq=seq, time=time, index=len(groups), epoch=epoch) + body


def unpack_state(h: Header, body: bytes) -> tuple[tuple, list[tuple[int, int, np.ndarray]]]:
    surge, at, out = SURGE.unpack_from(body), SURGE.size, []
    for _ in range(h.index):
        species, stride, count, first, _f = GROUP.unpack_from(body, at)
        at += GROUP.size
        if not REC.itemsize <= stride <= REC.itemsize + MAX_EXTRA or at + count * stride > len(body):
            raise ProtocolError(f"group of {count} x {stride} bytes")
        out.append((species, first, np.frombuffer(body, rec_with(stride - REC.itemsize), count, at)))
        at += count * stride
    if at != len(body):
        raise ProtocolError(f"{len(body) - at} bytes left over")
    return surge, out


def pack_roster(rows: np.ndarray, *, epoch: int) -> bytes:
    body = np.asarray(rows, ROST).tobytes()
    return pack_header(ROSTER, len(body), epoch=epoch) + body
