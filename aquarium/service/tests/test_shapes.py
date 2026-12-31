import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.service import shapes as S


def cloud(seed, size=90.0, width=S.WIDTH):
    return np.random.default_rng(seed).uniform(-size, size, (width, 4)).astype(np.float32)


def test_round_trip_and_size():
    rows = [(0, 0, 100.0, cloud(1)), (63, S.JUMPED, None, cloud(2)), (79, 0, 400.0, cloud(3, 390.0))]
    m = S.pack_shapes(rows, seq=7, time=1.25, epoch=9)
    assert len(m) == 32 + 3 * (8 + 4608)
    [(h, body)] = S.split(m)
    assert h == P.Header(S.SHAPE, S.WIDTH, len(m) - 32, 7, 1.25, 3, 9)             # the flags say how many points a row has
    for (row, flags, reach, a), (row2, flags2, reach2, a2) in zip(rows, S.unpack_shapes(h, body), strict=True):
        assert (row, flags) == (row2, flags2) and reach2 == pytest.approx(reach or np.abs(a).max())
        assert np.abs(a - a2).max() <= reach2 / 32767 * 0.51


def test_a_whole_tick_and_none():
    m = S.pack_shapes([(r, 0, None, cloud(r)) for r in range(S.ROWS)], seq=0, time=0.0, epoch=1)
    assert len(m) == 32 + 80 * (8 + 4608) == 369312
    h, body = S.split(m)[0]
    assert [r[0] for r in S.unpack_shapes(h, body)] == list(range(80))
    h, body = S.split(S.pack_shapes([], seq=0, time=0.0, epoch=1))[0]
    assert S.unpack_shapes(h, body) == []


def test_values_are_held_at_the_range():
    a = np.zeros((S.WIDTH, 4), np.float32)
    a[0] = 150.0, -150.0, 50.0, 0.0
    h, body = S.split(S.pack_shapes([(5, 0, 100.0, a), (6, 0, None, a * 0)], seq=0, time=0.0, epoch=1))[0]
    held, empty = S.unpack_shapes(h, body)
    assert np.allclose(held[3][0], [100, -100, 50, 0], atol=0.01) and not empty[3].any()


def test_after_a_state():
    rec = P.records(np.zeros((2, 3)), *(np.zeros(2) for _ in range(8)), np.zeros((2, 3)), np.zeros(2, np.uint8))
    m = (P.pack_state([(0, 0, rec)], (0,) * 8, seq=3, time=2.0, epoch=4)
         + S.pack_shapes([(1, 0, None, cloud(4))], seq=3, time=2.0, epoch=4))
    (h, state), (h2, shape) = S.split(m)
    assert len(P.unpack_state(h, state)[1][0][2]) == 2 and (h.time, h.epoch) == (h2.time, h2.epoch)
    assert S.unpack_shapes(h2, shape)[0][0] == 1
    assert int.from_bytes(m[28:32], "little") == 4          # where the service reads the epoch


@pytest.mark.parametrize("rows", [
    [(80, 0, 1.0, cloud(1))], [(-1, 0, 1.0, cloud(1))], [(2, 0, 1.0, cloud(1))] * 2, [(0, 0, 1.0, cloud(1)[:, :3])],
    [(0, 0, -1.0, cloud(1))], [(0, 0, float("nan"), cloud(1))], [(0, 0, 1e9, cloud(1))],
    [(0, 0, 100.0, cloud(1) * np.nan)], [(0, 0, None, cloud(1) * np.inf)],
    [(0, 0, None, cloud(1)), (1, 0, None, cloud(2, width=1232))],                  # two widths in one message
    [(0, 0, None, cloud(1, width=S.MAX_WIDTH + 1))], [(0, 0, None, np.zeros((0, 4), np.float32))]])
def test_pack_refuses(rows):
    with pytest.raises(P.ProtocolError):
        S.pack_shapes(rows, seq=0, time=0.0, epoch=1)


def test_unpack_refuses():
    m = S.pack_shapes([(0, 0, 100.0, cloud(1)), (1, 0, 100.0, cloud(2))], seq=0, time=0.0, epoch=1)
    h, body = S.split(m)[0]
    twice = body[:8] + body[:8] + body[16:]
    outside = S.ROW.pack(80, 0, 1.0) + body[8:]
    endless = S.ROW.pack(0, 0, float("nan")) + body[8:]
    for head, bad in ((h, body[:-1]), (h, body + b"x"), (h._replace(index=1), body), (h._replace(type=P.STATE), body),
                      (h._replace(flags=0), body), (h._replace(flags=S.WIDTH + 1), body), (h._replace(flags=S.MAX_WIDTH + 1), body),
                      (h, twice), (h, outside), (h, endless)):
        with pytest.raises(P.ProtocolError):
            S.unpack_shapes(head, bad)
    for bad in (m[:-1], m + b"xx", b"X" + m[1:]):
        with pytest.raises(P.ProtocolError):
            S.split(bad)


@pytest.mark.parametrize("width", [1, 1232, S.MAX_WIDTH])
def test_a_scene_picks_its_own_width(width):
    rows = [(r, S.JUMPED if r else 0, None, cloud(r, width=width)) for r in (0, 7, 79)]
    m = S.pack_shapes(rows, seq=1, time=0.5, epoch=2)
    assert len(m) == 32 + 3 * (8 + width * 8) <= 32 + S.MAX_BODY
    [(h, body)] = S.split(m)
    assert h.flags == width and h.index == 3
    for (row, flags, _, a), (row2, flags2, reach2, a2) in zip(rows, S.unpack_shapes(h, body), strict=True):
        assert (row, flags, a2.shape) == (row2, flags2, (width, 4)) and np.abs(a - a2).max() <= reach2 / 32767 * 0.51
    h, body = S.split(S.pack_shapes([], seq=0, time=0.0, epoch=1, width=width))[0]
    assert h.flags == width and S.unpack_shapes(h, body) == []
