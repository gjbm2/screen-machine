import math

import numpy as np
import pytest

from aquarium.service import protocol as P


def rot(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def test_header_round_trip_and_rejection():
    b = P.pack_header(P.VIDEO, 5, flags=P.KEY, seq=7, time=1.25, index=2, epoch=9)
    assert b[:4] == b"SMAQ" and P.unpack_header(b) == P.Header(P.VIDEO, P.KEY, 5, 7, 1.25, 2, 9)
    for bad in (b"XXXX" + b[4:], b[:4] + b"\x02" + b[5:], b[:5] + b"\x09" + b[6:], b[:-1]):
        with pytest.raises(P.ProtocolError):
            P.unpack_header(bad)
    with pytest.raises(P.ProtocolError):
        P.pack_header(P.VIDEO, P.MAX_PAYLOAD + 1)


def test_the_nose_points_where_the_heading_says():
    rng = np.random.default_rng(1)
    yaw, pitch, roll = rng.uniform(-3, 3, 50), rng.uniform(-1.2, 1.2, 50), rng.uniform(-1, 1, 50)
    q = P.unreal_quat(yaw, pitch, roll)
    want = P.unreal_pos(P.heading(yaw, pitch)) / 100
    for i in range(50):
        assert np.allclose(rot(q[i])[:, 0], want[i], atol=1e-9)
    # roll about the nose, + = right side down; level: right side (+Y) is horizontal, back (+Z) is up
    r = rot(P.unreal_quat(np.array([0.3]), np.array([0.0]), np.array([0.2]))[0])
    assert r[2, 1] < 0
    r0 = rot(P.unreal_quat(np.array([0.3]), np.array([0.0]), np.array([0.0]))[0])
    assert np.allclose(r0[:, 2], [0, 0, 1])


def test_state_round_trip():
    n = 4
    z = np.zeros(n)
    rec = P.records(np.array([[1.0, 2.0, -3.0]] * n), z + math.pi / 2, z, z, z + 1.25, z + 0.9999999, z + 1, z + 0.5, z - 1,
                    np.array([[9.0, -3.5, 0.0]] * n), np.array([0, 1, 2, 3]))
    assert np.allclose(rec["p"][0], [300, 100, 200]) and rec["phase"][0] == 16384 and rec["pect"][0] == 65535
    assert rec["bend"][0] == -127 and rec["k"][0].tolist() == [127, -64, 0]
    m = P.pack_state([(3, 10, rec), (4, 14, rec[:0])], tuple(range(8)), seq=5, time=2.0, epoch=1)
    h = P.unpack_header(m[:32])
    surge, groups = P.unpack_state(h, m[32:])
    assert surge == tuple(map(float, range(8))) and [(g[0], g[1], len(g[2])) for g in groups] == [(3, 10, 4), (4, 14, 0)]
    assert (groups[0][2] == rec).all()
    with pytest.raises(P.ProtocolError):
        P.unpack_state(h, m[32:] + b"x")


def test_a_species_with_numbers_of_its_own():
    rec = np.zeros(3, P.rec_with(5))
    rec["p"], rec["x"] = [[1, 2, 3]] * 3, np.arange(15).reshape(3, 5) - 7
    plain = np.zeros(2, P.REC)
    m = P.pack_state([(3, 0, rec), (4, 3, plain)], (0.0,) * 8, seq=1, time=1.0, epoch=1)
    assert rec.dtype.itemsize == 37 and m[64:68] == b"\x03\x00\x25\x00" and len(m) == 32 + 32 + 2 * 16 + 3 * 37 + 2 * 32
    _, groups = P.unpack_state(P.unpack_header(m[:32]), m[32:])
    assert (groups[0][2] == rec).all() and (groups[1][2] == plain).all() and P.rec_with(0) is P.REC
    with pytest.raises(ValueError):
        P.rec_with(P.MAX_EXTRA + 1)
