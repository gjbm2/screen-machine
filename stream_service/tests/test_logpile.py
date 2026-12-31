"""The log pile's rules (plugins/_lib/logpile.py), on known cases and on random lives of a fire.

1. A log comes to rest ON something: the floor or another log.  It never hangs (a gap above 0.6 mm) and is never
   left inside anything (below -4 mm).
2. When what holds a log up goes, or thins, the log comes down.
3. A pile at rest stays exactly where it is, and sleeps.
4. Nothing leaves the hearth, goes under the floor, or turns into NaN, whatever is done to the pile.
"""
import time
import numpy as np
import pytest

from stream_service.plugins._lib.logpile import Pile

HANG, INSIDE = 6e-4, -4e-3


def pose(c, axis, length, r):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    return np.concatenate([np.asarray(c, float) - 0.5 * length * a, a, [length, r]])


def _axis(p: Pile, j: int) -> np.ndarray:
    return p.poses()[j, 3:6]


def check(p: Pile, what: str = "") -> None:
    live = p.alive
    assert np.isfinite(p.x[live]).all() and np.isfinite(p.q[live]).all(), what
    g = p.gaps()[live]
    assert (g < HANG).all(), f"{what}: a log hangs in the air, gaps mm {np.round(g * 1000, 2)}"
    assert (g > INSIDE).all(), f"{what}: a log is inside something, gaps mm {np.round(g * 1000, 2)}"
    H = p.poses()[live]
    ends = np.concatenate([H[:, 0:3], H[:, 0:3] + H[:, 6:7] * H[:, 3:6]])
    assert (ends[:, 1] > -2e-3).all(), f"{what}: under the floor"
    assert (np.abs(ends[:, [0, 2]]) < 1.5).all(), f"{what}: it left the hearth"


def test_a_log_dropped_rests_on_the_floor():
    p = Pile(4)
    p.put(0, pose((0, 0.15, 0), (1, 0, 0), 0.4, 0.05))
    assert p.settle() < 3.0 and not p.awake
    assert abs(p.x[0, 1] - 0.05) < 5e-4
    check(p)


def test_a_log_across_two_rests_on_both():
    p = Pile(4)
    p.put(0, pose((0, 0.05, -0.1), (1, 0, 0), 0.5, 0.05))
    p.put(1, pose((0, 0.05, 0.1), (1, 0, 0), 0.5, 0.05))
    p.put(2, pose((0, 0.2, 0), (0, 0, 1), 0.4, 0.045))
    assert p.settle() < 3.0 and not p.awake
    assert abs(p.x[2, 1] - 0.145) < 1.5e-3                     # on top of both, not sunk in and not above
    assert np.abs(p.x[:2, 2] - [-0.1, 0.1]).max() < 2e-3       # and it has not shoved them aside
    check(p)


def test_a_log_leaning_past_its_balance_falls_over():
    p = Pile(2)
    p.put(0, pose((0, 0.21, 0), (0.5, 1, 0.1), 0.4, 0.04))    # 27 degrees off upright; it balances to 11
    p.settle(8)
    assert not p.awake and abs(p.poses()[0, 4]) < 0.05        # it lies flat
    check(p)


def test_a_log_stood_on_its_flat_end_stands():
    p = Pile(2)
    p.put(0, pose((0, 0.21, 0), (0.05, 1, 0.02), 0.4, 0.04))  # 3 degrees off upright
    p.settle(8)
    assert not p.awake and abs(p.poses()[0, 4]) > 0.99
    check(p)


def test_when_its_support_goes_it_comes_down():
    p = Pile(4)
    p.put(0, pose((0, 0.05, -0.1), (1, 0, 0), 0.5, 0.05))
    p.put(1, pose((0, 0.05, 0.1), (1, 0, 0), 0.5, 0.05))
    p.put(2, pose((0, 0.146, 0), (0, 0, 1), 0.4, 0.045))
    p.settle()
    y = p.x[2, 1]
    p.remove(1)
    assert p.settle() < 6.0 and not p.awake
    assert p.x[2, 1] < y - 0.02                                # it has come down: one end on the floor now
    check(p)


def test_as_logs_thin_what_lies_on_them_follows():
    p = Pile(4)
    p.put(0, pose((0, 0.05, -0.1), (1, 0, 0), 0.5, 0.05))
    p.put(1, pose((0, 0.05, 0.1), (1, 0, 0), 0.5, 0.05))
    p.put(2, pose((0, 0.146, 0), (0, 0, 1), 0.4, 0.045))
    p.settle()
    worst = 0.0
    for k in range(200):
        r = 0.05 * (1 - 0.6 * (k + 1) / 200)
        p.set_radius(0, r)
        p.set_radius(1, r)
        for _ in range(40):
            if not p.awake:
                break
            p.step(1 / 60)
        worst = max(worst, float(p.gaps()[2]))
    assert worst < HANG, f"the top log hung {worst * 1000:.2f} mm above the thinning ones"
    assert abs(p.x[2, 1] - (2 * 0.02 + 0.045)) < 3e-3           # it rode them all the way down
    p.settle()
    check(p)


def test_a_pile_at_rest_stays_exactly_where_it_is():
    p = Pile(4)
    p.put(0, pose((0, 0.05, -0.1), (1, 0, 0), 0.5, 0.05))
    p.put(1, pose((0, 0.05, 0.1), (1, 0, 0), 0.5, 0.05))
    p.lay(2, pose((0, 0.2, 0), (0.3, 0, 1), 0.4, 0.045))
    p.settle()
    x, q = p.x.copy(), p.q.copy()
    p.wake()
    for _ in range(240):
        p.step(1 / 120, 1)
    assert not p.awake
    assert np.abs(p.x - x).max() < 2e-4 and np.abs(p.q - q).max() < 2e-3
    assert not p.step(1 / 60)                                   # asleep: nothing is computed


def test_a_log_put_on_is_lowered_then_let_go():
    p = Pile(4)
    p.put(0, pose((0, 0.05, 0), (1, 0, 0), 0.5, 0.05))
    p.settle()
    p.lay(1, pose((0, 0.05, 0), (0, 0, 1), 0.4, 0.04))        # asked for where log 0 is: it goes on top instead
    assert p.held[1] and p.gaps()[1] > 0
    p.settle(8)
    assert not p.held[1] and not p.awake
    check(p)


# -- ironwork: fire-dogs (two bars front to back, the logs across them, the hearth clear beneath)
DOGS = [(-0.27, 0.12, -0.45, -0.27, 0.12, 0.26, 0.017), (0.27, 0.12, -0.45, 0.27, 0.12, 0.26, 0.017)]


def test_a_log_across_the_fire_dogs_rests_on_the_bars_clear_of_the_hearth():
    for r in (0.035, 0.05, 0.07):
        p = Pile(4, bars=DOGS)
        p.lay(0, pose((0.02, 0.2, 0.0), (1, 0, 0.05), 0.8, r))
        assert p.settle(10.0) < 10.0
        check(p, f"radius {r}")
        y = p.x[0, 1]
        assert abs(y - (0.12 + 0.017 + r)) < 3e-3, f"radius {r}: its axis at {y:.4f}, the bars' top + r is {0.137 + r:.4f}"
        assert abs(_axis(p, 0)[1]) < 0.02                # level


def test_a_piece_too_short_to_reach_both_dogs_falls_between_them_to_the_hearth():
    p = Pile(4, bars=DOGS)
    p.lay(0, pose((0.0, 0.3, 0.0), (1, 0, 0), 0.30, 0.04))
    assert p.settle(10.0) < 10.0
    check(p)
    assert p.x[0, 1] < 0.045                             # on the hearth floor


def test_a_log_on_the_dogs_that_breaks_in_two_drops_its_halves():
    p = Pile(4, bars=DOGS)
    p.lay(0, pose((0.0, 0.2, 0.0), (1, 0, 0), 0.8, 0.05))
    p.settle(10.0)
    g = p.poses()[0]
    a, b = g.copy(), g.copy()
    a[6] = 0.39
    b[0:3] = g[0:3] + 0.41 * g[3:6]
    b[6] = 0.39
    p.put(0, a)
    p.put(1, b)
    assert p.settle(15.0) < 15.0
    check(p, "the halves")
    H = p.poses()[:2]
    low = np.minimum(H[:, 1], H[:, 1] + H[:, 6] * H[:, 4])
    assert (low < 0.06).all(), f"a half still hangs on one bar: lowest ends at {low}"


def test_logs_piled_on_the_dogs_come_to_rest():
    rng = np.random.default_rng(4)
    for k in range(4):
        p = Pile(8, bars=DOGS)
        for j in range(4):
            p.lay(j, pose((rng.uniform(-0.03, 0.03), 0.2, rng.uniform(-0.25, 0.15)), (1, 0, rng.uniform(-0.15, 0.15)),
                          rng.uniform(0.62, 0.85), rng.uniform(0.045, 0.07)))
            p.settle(8.0)
        p.lay(4, pose((0.0, 0.3, -0.05), (1, 0, 0.1), 0.7, 0.05))
        assert p.settle(12.0) < 12.0, f"lay {k} never rests"
        check(p, f"lay {k}")
        assert (p.x[p.alive][:, 1] > 0.12).all(), f"lay {k}: a full-length log went through the bars"


@pytest.mark.parametrize("seed", range(12))
def test_random_lives_of_a_fire(seed):
    """Logs are laid, thinned, taken away and laid again in any order: the rules hold after every act."""
    rng = np.random.default_rng(seed)
    n = 6
    p = Pile(n)
    r0 = np.zeros(n)

    def lay(j):
        a = rng.uniform(0, np.pi)
        pitch = rng.uniform(-0.3, 0.3) if rng.uniform() < 0.3 else 0.0
        w = (np.cos(a) * np.cos(pitch), np.sin(pitch), np.sin(a) * np.cos(pitch))
        r0[j] = rng.uniform(0.03, 0.06)
        p.lay(j, pose((rng.uniform(-0.12, 0.12), 0.1, rng.uniform(-0.08, 0.08)), w, rng.uniform(0.2, 0.5), r0[j]))

    for j in range(3):
        lay(j)
        p.settle(8)
    check(p, f"seed {seed} start")
    for act in range(40):
        live = np.nonzero(p.alive)[0]
        free = np.nonzero(~p.alive)[0]
        kind = rng.choice(["thin", "thin", "thin", "remove", "lay"])
        if kind == "lay" and free.size:
            lay(int(free[0]))
        elif kind == "remove" and live.size > 1:
            p.remove(int(rng.choice(live)))
        elif live.size:
            for j in live:
                p.set_radius(int(j), max(p.R[j] - rng.uniform(0, 0.004), 0.012))
        t = p.settle(10)
        assert not p.awake, f"seed {seed} act {act} ({kind}): still moving after {t:.1f} s"
        check(p, f"seed {seed} act {act} ({kind})")


def test_a_new_log_is_laid_across_two_and_stays_on_them():
    from stream_service.plugins._lib.logpile import where_to_lay
    held_up = 0
    for seed in range(8):
        rng = np.random.default_rng(seed)
        p = Pile(6)
        p.put(0, pose((0, 0.05, -0.09), (1, 0, 0.1), 0.5, 0.05))
        p.put(1, pose((0.03, 0.045, 0.09), (1, 0, -0.1), 0.4, 0.045))
        p.settle()
        p.lay(2, where_to_lay(p.poses(), rng, 0.4, 0.048), lift=0.3)
        assert p.held[2] and p.x[2, 1] > 0.35                  # it starts above the fire and is lowered on
        assert p.settle(10) < 10 and not p.awake
        check(p, f"seed {seed}")
        held_up += p.x[2, 1] - p.R[2] > 0.03
    assert held_up == 8


def test_on_a_bare_hearth_the_log_goes_in_the_middle():
    from stream_service.plugins._lib.logpile import where_to_lay
    g = where_to_lay(np.zeros((6, 8)), np.random.default_rng(0), 0.4, 0.05)
    c = g[0:3] + 0.5 * g[6] * g[3:6]
    assert abs(c[0]) < 0.05 and abs(c[2]) < 0.05 and abs(g[4]) < 1e-9


def test_the_pile_in_its_own_process_does_as_the_one_here():
    import time
    from stream_service.plugins._lib.logpile import PileProc
    q = PileProc(4, back_z=-0.42)
    try:
        assert q._local is None
        q.lay(0, pose((0, 0.05, -0.1), (1, 0, 0), 0.5, 0.05)); q.settle()
        q.lay(1, pose((0, 0.05, 0.1), (1, 0, 0), 0.5, 0.05)); q.settle()
        q.lay(2, pose((0, 0.1, 0), (0, 0, 1), 0.4, 0.045), lift=0.3)
        assert q.awake
        t0 = time.monotonic()
        while q.awake and time.monotonic() - t0 < 20:          # driven a frame at a time, as the scene drives it
            q.step(1 / 60)
            time.sleep(0.002)
        assert not q.awake and q._local is None
        H = q.poses()
        assert abs(H[2, 1] - 0.145) < 2e-3 and abs(H[2, 4]) < 0.02      # on top of both
        g = q.gaps()
        assert (g[:3] < HANG).all() and (g[:3] > INSIDE).all() and abs(q.top() - 0.19) < 3e-3
        q.remove(1)
        while q.awake and time.monotonic() - t0 < 40:
            q.step(1 / 60)
            time.sleep(0.002)
        assert q.poses()[1, 7] == 0 and q.poses()[2, 1] + 0.2 * q.poses()[2, 4] < 0.14      # it has come down
    finally:
        q.close()


def test_if_its_process_dies_the_pile_carries_on_here():
    from stream_service.plugins._lib.logpile import PileProc
    q = PileProc(4)
    try:
        q.lay(0, pose((0, 0.05, 0), (1, 0, 0), 0.5, 0.05)); q.settle()
        before = q.poses()
        q._p.kill(); q._p.wait()
        q.lay(1, pose((0, 0.05, 0), (0, 0, 1), 0.4, 0.04))
        for _ in range(600):
            q.step(1 / 60)
        assert q._local is not None and not q.awake
        H = q.poses()
        assert np.abs(H[0] - before[0]).max() < 2e-3 and H[1, 7] > 0 and H[1, 1] > 0.08       # log 1 lies on log 0
    finally:
        q.close()


def test_a_hand_puts_logs_on_and_they_stay():
    """Logs put on a burning fire (lay with a lift) are brought in by a hand: each starts above the picture, is set
    down where a try showed it stays, and comes to rest on the dogs or the pile, none through the bars, none
    knocked off.  A log in the hand touches nothing: it starts outside a grate's walls and ends inside them."""
    rng = np.random.default_rng(4)
    p = Pile(8, bars=DOGS)
    for j in range(4):
        p.lay(j, pose((rng.uniform(-0.03, 0.03), 0.2, rng.uniform(-0.25, 0.15)), (1, 0, rng.uniform(-0.15, 0.15)),
                      rng.uniform(0.62, 0.85), rng.uniform(0.045, 0.07)), lift=1.3)
        assert j in p.carry and p.x[j, 1] > 1.2, "it starts in the hand, above the picture"
        assert p.settle(8.0) < 4.0, f"log {j} took too long to be put on and come to rest"
        check(p, f"log {j}")
        assert (p.x[p.alive][:, 1] > 0.12).all(), f"log {j}: one is off the dogs"
    hw, front = 0.2, 0.17
    p = Pile(8, back_z=-0.15, planes=[(1.0, 0.0, 0.0, -hw), (-1.0, 0.0, 0.0, -hw), (0.0, 0.0, -1.0, -front)])
    for j in range(3):
        p.lay(j, pose((0.0, 0.05, 0.0), (1, 0, 0.1 * j), 0.28, 0.032), lift=0.9)
        assert abs(p.x[j, 0]) > hw or p.x[j, 2] > front, "it starts outside the grate"
        p.settle(8.0)
        check(p, f"grate log {j}")
    assert (np.abs(p.x[p.alive][:, 0]) < hw).all() and (p.x[p.alive][:, 2] < front).all(), "one is outside the grate"


def test_a_fire_laid_ahead_is_put_back_as_it_lay_and_used_once(monkeypatch):
    """Between two fires the screen is black while the new one is laid: one of each is laid beforehand."""
    from stream_service.plugins.sources import log_fire as lf
    monkeypatch.setattr(lf, "FIREPLACES", {"hearth": lf.FIREPLACES["hearth"]})
    monkeypatch.setattr(lf, "LAY_AHEAD_WAIT_S", 0.0)
    monkeypatch.setattr(lf, "_LAID", {})
    lf._lay_ahead()
    end = time.monotonic() + 120.0
    while not lf._LAID.get("hearth") and time.monotonic() < end:
        time.sleep(0.1)
    (seed, laid), = lf._LAID["hearth"]
    assert (laid[:, 7] > 0).sum() == len(lf.build_pile(seed, "hearth"))
    pile = lf._lay_pile(lf.fireplace("hearth"), seed, laid)
    try:
        assert np.allclose(pile.poses(), laid, atol=1e-6)
        pile.settle(6.0)
        assert np.abs(pile.poses()[:, :3] - laid[:, :3]).max() < 0.03
    finally:
        pile.close()
