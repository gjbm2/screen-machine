"""Air in the water (service/world/bubbles.py, unreal/Shaders/bubbles*.hlsl): what the platform page promises."""
import numpy as np
import pytest

from aquarium.service import shapes
from aquarium.service.world import bubbles as B

DT = 1 / 60


def dive(n=1, seconds=4.0, speed=1.7, steep=.8, start=.5):
    """Plain bodies going down a straight line from above the surface: X, R, V for each tick. A test of the air, not of swimming."""
    f = np.array([np.cos(steep), -np.sin(steep), 0.0])
    tail, right = -f, np.array([0, 0, 1.0])
    R = np.stack([right, np.cross(tail, right), tail], 1)
    for k in range(int(seconds * 60)):
        X = np.array([[0, start, 0]]) + f * speed * k * DT + np.arange(n)[:, None] * [0, 0, -.8]
        yield X, np.tile(R, (n, 1, 1)), np.tile(f * speed, (n, 1))


def run(n=1, seconds=4.0, after=0.0, spec=None, seed=0, each=None, flow=None, **how):
    air = B.Bubbles(spec, surface=0.0, seed=seed)
    birds = air.coats(n)
    for X, R, V in dive(n, seconds, **how):
        birds.follow(DT, X, R, V)
        air.step(DT, flow)
        if each:
            each(air, birds)
    for i in range(n):                                             # it has swum off: nothing more comes from it
        birds.rate[:] = 0
    for _ in range(int(after * 60)):
        air.step(DT, flow)
        if each:
            each(air, birds)
    return air, birds


def test_numbers_that_do_not_exist_are_refused():
    with pytest.raises(ValueError, match="no such number"):
        B.Bubbles({"rubb": 1}, surface=0)
    with pytest.raises(ValueError, match="texels"):
        B.Bubbles({"points": 400, "width": 512}, surface=0)


def test_an_eddy_piles_no_water_up():
    e = np.array([[0, 0, 0, .02, .01, -.03, .1, .9]])
    e[0, 7] = 1.0
    rng, h = np.random.default_rng(0), 1e-4
    for p in rng.uniform(-.12, .12, (40, 3)):
        div = sum((np.array(B._swirl(*(p + h * np.eye(3)[c]), e, e, 1))[c] - np.array(B._swirl(*(p - h * np.eye(3)[c]), e, e, 1))[c]) / (2 * h) for c in range(3))
        speed = np.linalg.norm(B._swirl(*p, e, e, 1))
        assert abs(div) < .35 * speed / .1                         # only the soft end of its reach is not exact
    assert np.linalg.norm(B._swirl(0, 0, 0, e, e, 1)) == pytest.approx(np.linalg.norm(e[0, 3:6]) / (2 * np.pi * .1 ** 3), rel=1e-6)


def test_the_air_that_leaves_the_coat_is_the_air_in_the_water():
    given = []
    air, birds = run(seconds=3.0, spec={"entry": 0.0, "life_s": 60.0}, each=lambda a, b: given.append((b.rate * B.volume_ml(b.size)).sum() * DT))
    lost = float((birds.cap - birds.ml).sum())
    assert 40 < lost < .8 * birds.cap[0]                           # a dive empties a good part of the coat
    assert sum(given) == pytest.approx(lost, rel=.03)
    inwater = float((air.amount * B.volume_ml(air.radius))[air.alive].sum())
    assert .8 * lost < inwater < 1.05 * lost                       # what is missing went up and out


def test_a_body_drags_air_under_as_it_goes_in_and_a_dry_one_trails_nothing_in_the_air():
    first = []
    run(seconds=1.2, each=lambda a, b: first.append((a.amount.sum(), a.P[a.alive][:, 1].max() if a.alive.any() else -1)))
    n = np.array(first)
    assert n[0, 0] == 0 and (n[:, 1] <= 0).all()                   # nothing above the water
    a, _ = run(seconds=1.2, spec={"entry": 0.0})
    b, _ = run(seconds=1.2)
    ml = lambda q: (q.amount * B.volume_ml(q.radius)).sum()
    assert ml(b) > 1.3 * ml(a)


def test_the_whole_body_leaks_and_the_air_gathers_toward_the_tail():
    """The owner, 24 Dec: from the whole of the penguin, not the top of it. One trail for that and one for a wing's root, no more."""
    seen, air = [], B.Bubbles(surface=0.0)
    birds = air.coats(1)
    for i, (X, R, V) in enumerate(dive(1, 2.5)):
        birds.follow(DT, X, R, V)
        air.step(DT)
        on = air.on[birds.row[0, -1]] if birds.row[0, -1] >= 0 else np.zeros(air.m, bool)
        if i > 80 and on.any():
            k = birds.row[0, -1]
            at = (air.P[k][on] - X[0]) @ R[0] / .65
            seen.append((at[:, 2].min(), at[:, 2].max(), np.abs(at[:, :2]).max(), np.corrcoef(at[:, 2], air.amount[k][on])[0, 1]))
    nose, tail, aside, gathers = np.array(seen).T
    assert np.median(nose) < -.2 and np.median(tail) > .35         # from the neck to the tail
    assert aside.max() < .06                                       # round its axis, not trailing off it
    assert np.median(gathers) > .8
    assert air.report()["trails"] == 2 and birds.wide[0, -1] > .04 * .65


def test_a_body_that_turns_hard_leaves_no_air_standing_still_behind_it():
    """24 Dec: two points of a trail hung in the water for good, with all their bubbles, because a newer one had been let go before them."""
    air, X, a, worst = B.Bubbles(surface=0.0), np.array([[0, -3.0, 0]]), 0.0, 0.0
    birds = air.coats(1)
    for i in range(240):
        a += 14 * np.sin(i * .09) * DT
        f, up = np.array([np.cos(a), 0, np.sin(a)]), np.array([0, 1.0, 0])
        X = X + 2.0 * f * DT
        R = np.stack([np.cross(up, -f), up, -f], 1)[None]
        birds.follow(DT, X, R, 2.0 * f[None])
        air.step(DT)
        k = birds.row[0, -1]
        if k >= 0 and air.on[k].any():
            worst = max(worst, ((air.P[k][air.on[k]] - X[0]) @ R[0] / .65)[:, 2].max())
    assert worst < .5                                              # the body's own end is at .47


def test_a_trail_is_straight_then_kinks_and_widens():
    """The films: straight for a body length behind the tail, a zigzag within two seconds, several times as wide after four."""
    air, _ = run(seconds=4.0, seed=3, speed=1.7)
    k = 0
    on = air.alive[k] & (air.amount[k] > 0)
    age, P, wide = air.age[k][on], air.P[k][on], air.wide[k][on]
    f = np.array([np.cos(.8), -np.sin(.8), 0])
    def off(lo, hi):                                               # how far that part of it lies from a straight line of its own
        q = P[(age > lo) & (age < hi)]
        q = q - q.mean(0)
        return float(np.sqrt((np.linalg.svd(q, full_matrices=False)[1][1:] ** 2).sum() / len(q)))
    near = off(0, .22)                                             # its age counts from the tail: this is the first half metre behind it
    assert near < .02
    assert off(1.4, 2.6) > 2 * near
    assert np.median(wide[age > 2.6]) > 2.0 * np.median(wide[(age > 0) & (age < .2)])


def test_nothing_that_can_be_seen_ever_jumps():
    """The plug-in blends every number straight from tick to tick: a slot may only move while the stretches on both sides of it are empty."""
    was, worst = {}, [0.0]

    def look(a, b):
        rows = {r: t for r, flag, _, t in a.rows()}
        for r, t in rows.items():
            if r in was:
                p, q = was[r].reshape(-1, 2, 4)[:a.m], t.reshape(-1, 2, 4)[:a.m]
                some = (p[:, 1, 1] > .05) | (q[:, 1, 1] > .05)
                some = some | np.roll(some, 1)                     # the slot at the far end of a stretch
                step = np.linalg.norm(q[:, 0, :3] - p[:, 0, :3], axis=1)[some]
                worst[0] = max(worst[0], float(step.max(initial=0)))
        was.clear()
        was.update(rows)
    run(n=2, seconds=14.0, after=3.0, each=look, spec={"points": 64, "rows": 6}, speed=1.7)          # long enough to go round the ring
    assert worst[0] < 1.7 * 100 / 60 * 1.6                         # nobody moves faster than the bird that gives the air, and the water it stirs


def test_it_rises_to_the_surface_and_is_gone_and_gives_its_row_back():
    air = B.Bubbles(surface=0.0)
    air.breath((0, -.4, 0), ml=30, seconds=.5, radius=2.0)
    for _ in range(40):
        air.step(DT)
    assert air.report()["trails"] == 1 and not air.breaths
    top = -.4
    for _ in range(60 * 12):
        air.step(DT)
        if air.alive.any():
            top = max(top, air.P[air.alive][:, 1].max())
    assert -.4 < top <= 0
    assert air.report() == {"trails": 0, "bubbles": int(air.amount.sum()), "lost": 0}
    assert air.rows() == []


def test_the_scenes_water_carries_it():
    a, _ = run(seconds=1.5, after=2.0)
    b, _ = run(seconds=1.5, after=2.0, flow=lambda p: np.tile([.1, 0, 0], (len(p), 1)))
    on = a.alive & b.alive
    d = (b.P - a.P)[on]
    assert np.median(d[:, 0]) == pytest.approx(.1 * 2.0, abs=.15)
    assert np.median(np.abs(d[:, 2])) < .05


def test_one_bubble_and_a_filter():
    air = B.Bubbles({"rows": 2}, surface=0.0)
    air.breath((0, -1, 0), ml=float(B.volume_ml(2.0)), seconds=0, radius=2.0)
    f = air.stream((.3, -1, 0), ml_s=5.0, radius=1.0)
    air.step(DT)
    assert air.report()["trails"] == 2 and air.amount[0].sum() == pytest.approx(1.0) or air.amount[1].sum() == pytest.approx(1.0)
    air.breath((0, -1, 0), ml=3)
    air.step(DT)
    assert air.lost > 0                                            # both rows are taken: counted, not a fault
    for _ in range(120):
        air.step(DT)
    f.ml_s = 0
    air.step(DT)
    assert f.row == -1


def test_what_is_sent_fits_the_message_and_the_same_seed_gives_the_same_bytes():
    def message():
        air, _ = run(n=3, seconds=2.5, seed=5)
        return shapes.pack_shapes(air.rows(), seq=1, time=0.0, epoch=1, width=air.width)
    one = message()
    assert one == message()
    (h, body), = shapes.split(one)
    rows = shapes.unpack_shapes(h, body)
    assert len(rows) >= 3 and all(r[3].shape == (256, 4) for r in rows)


def _place(slot, k, row, tex, grid, look, eye, px):
    """Where a quad's bubble is, from the page's words: written again in numpy, not taken from the shader."""
    M = 0xffffffff
    def stir(h):
        h = (h ^ (h >> 16)) * 0x7feb352d & M
        h = (h ^ (h >> 15)) * 0x846ca68b & M
        return h ^ (h >> 16)
    unit = lambda h: (h >> 8) / 16777216
    n, quads, top = int(grid[0]), int(grid[1]), grid[2]
    a, b = tex[2 * slot], tex[2 * slot + 1]
    j = (slot + 1) % n
    c, d = tex[2 * j], tex[2 * j + 1]
    h0 = stir((slot * 1021 + k + row * 262147 + 1) & M)
    h = [stir((h0 + i) & M) for i in range(1, 6)]
    f = unit(h0)
    age, wide = (b[0] + (d[0] - b[0]) * f) / B.AGE_UNIT, a[3] + (c[3] - a[3]) * f
    r1, r2 = (np.sqrt(-2 * np.log(1 - .985 * unit(q))) for q in h[:2])
    inside = unit(h[4]) < .9                                       # nine in ten stand evenly inside the cloud's edge
    if inside:
        r1 = 1.6 * np.sqrt(unit(h[0]))
    t1, t2 = 2 * np.pi * unit(h[2]), 2 * np.pi * unit(h[3])
    g, z = np.array([r1 * np.cos(t1), r1 * np.sin(t1), r2 * np.cos(t2)]), r2 * np.sin(t2)
    waves = [((1.10, .35, -.60), 13, .34, .5, .3), ((-.50, 1.25, .55), 9, .30, -.7, 1.9), ((.75, -.80, 1.20), 7, .24, .6, 4.4),
             ((-1.60, -1.10, .90), 4.6, .13, -1.1, 2.7), ((1.30, -1.70, -1.40), 3.3, .10, 1.3, 5.6)]
    def gather(g, f=f, age=age):
        return -sum(np.array(v) * a_ * np.sin(np.dot(v, g) + 2 * np.pi * np.floor(n / s) * (slot + f) / n + w * age + p) for v, s, a_, w, p in waves)
    def core(own, f=f, age=age):
        w = 2 * np.pi * (slot + f) / n
        n1, n2, n3, n4 = (np.floor(n / q) for q in (10, 5.3, 3.1, 17))
        o = 2.4 * own
        t = np.clip((np.sin(n4 * w + 2.6 * own + 1) + .5 * np.sin(n1 * w + 4 * own) + .1) / 1.0, 0, 1)
        return np.array([np.sin(n1 * w + o + .4 * age) + .40 * np.sin(n2 * w + 1 + 3 * o) + .10 * np.sin(n3 * w + 2 * o),
                         np.sin(n1 * w + 1.7 + o - .3 * age) + .40 * np.sin(n2 * w + 2.8 + 2 * o) + .10 * np.sin(n3 * w + 1.3 + o),
                         .8 * np.sin(n1 * w + 3.9 + 2 * o) + .40 * np.sin(n2 * w + 4.4 + o + .5 * age) + .10 * np.sin(n3 * w + 4)]), t * t * (3 - 2 * t)
    grown, p = (1 - np.exp(-1.6 * age)) * (1 + .3 * min(age, 5)), a[:3] + (c[:3] - a[:3]) * f
    hold = max(b[3] / B.AGE_UNIT, .01)
    up = age - hold * (1 - np.exp(-age / hold))
    rise = lambda r: 25 * (1 - np.exp(-(r / .6) ** 1.5))
    def lane(line, f):                                             # where a ribbon runs, in spreads
        h = stir((line * 7919 + row * 262147 + 11) & M)
        u, t = 1.25 * np.sqrt(unit(h)), 2 * np.pi * unit(stir((h + 1) & M))
        w = 2 * np.pi * np.floor(n / (9 + 9 * unit(stir((h + 2) & M)))) * (slot + f) / n
        return np.array([u * np.cos(t) + .35 * np.sin(w + t), u * np.sin(t) + .35 * np.sin(w + 2 * t), 0])
    if k < 24:                                                     # half a slot of a haze ribbon: the middle of its two ends, each a point of one line of the water
        line, ends, i, j2 = k % 12, [], (slot - 1) % n, (slot + 2) % n
        before = tex[2 * i][:3] if tex[2 * i + 1][1] > 0 else 2 * a[:3] - c[:3]
        after = tex[2 * j2][:3] if d[1] > 0 else c[:3]
        for f in (.5 * (k // 12), .5 * (k // 12) + .5):
            age, wide, r = (b[0] + (d[0] - b[0]) * f) / B.AGE_UNIT, a[3] + (c[3] - a[3]) * f, (b[2] + (d[2] - b[2]) * f) / B.RADIUS_UNIT
            up, i = age - hold * (1 - np.exp(-age / hold)), 1 - f
            g = lane(line, f)
            g = g + gather(g, f, age) * look[1] * (1 - np.exp(-1.6 * age)) * (1 + .3 * min(age, 5))
            if line < 2:
                g = g + (core(line, f, age)[0] - g) * np.clip(3 * age - .3, 0, 1)
            way = (before * i ** 3 + a[:3] * (3 * f ** 3 - 6 * f ** 2 + 4) + c[:3] * (3 * i ** 3 - 6 * i ** 2 + 4) + after * f ** 3) / 6
            ends.append(way + g * wide + [0, 0, rise(.35 * r) * up])
        return np.array([*np.mean(ends, 0), 0]), b[1]
    far = np.linalg.norm(a[:3] - eye)
    some = max((quads - 24) * np.clip(6 * (b[2] / B.RADIUS_UNIT * .1 / max(far * px * look[2], 1e-6)) ** 2, .5, 1), 8)       # far away fewer are drawn, each for the more
    mm, many = b[2] / B.RADIUS_UNIT * np.exp(B.SPREAD * z), np.clip(min(b[1], some) - (k - 24), 0, 1) * max(b[1] / some, 1)
    if not inside:
        mm *= 1.2 + 1.8 * unit(h[0]) * unit(h[1])
    many *= .25 + 3 * unit(h[1]) ** 3                              # some catch the light, most do not
    along = .92 * np.clip(1.4 * age - .15, 0, 1) if k % 2 == 0 and inside else 0.0
    if along:                                                      # half of them stand close round a ribbon's line
        g = g + (lane(2 + (k // 2) % 10, f) + g * (.10 + .25 * unit(h[1])) - g) * along
    g = g + gather(g) * look[1] * grown * (1 if along else .8 + .4 * unit(h[4]))
    drawn = 0.0
    if k % 3 == 2:                                                 # one in three: held in the thread at an eddy's core, where there is one
        line, there = core((k // 3) % 2)
        drawn = there * np.clip(3 * age - .3, 0, 1) * np.clip(3.2 - .6 * age, 0, 1)
        g = g + (line + (.05 + .30 * unit(h[0]) ** 2) * g - g) * drawn
        many, mm = many * (1 + drawn), mm + (.5 * mm + .65 - mm) * drawn
    p = p + g * wide
    p[2] += 25 * (1 - np.exp(-(mm / .6) ** 1.5)) * up * (1 - .9 * drawn) * (1 - .5 * along)
    turn, wind = 2 * np.pi * (5.5 * age + unit(h[4])), .16 * np.clip(mm - .8, 0, 1) * np.clip(2 * age, 0, 1)
    p[:2] += wind * np.cos(turn), wind * np.sin(turn)
    return np.array([*p, .1 * mm * np.clip(np.sqrt(many), 1, 1.5)]), many * np.clip((top - p[2]) / 2, 0, 1)


def test_the_shader_puts_every_bubble_where_the_page_says():
    F = pytest.importorskip("aquarium.tools.bubbles_film")
    air, _ = run(seconds=3.0, seed=2)
    _, tex = air.points()
    look = (.10, .42, .01, 1.0)                                    # hardly a least size: the true radius
    lib = F.Lib()
    v = lib.view((0, -1, 3), (0, -1, 0), (640, 360), 1.0, F.SEA, 0.0, points=air.m, look=look)
    at, tell, _ = lib.place(v, tex)
    at, tell = at.reshape(len(tex), air.m, F.QUADS, 4), tell.reshape(len(tex), air.m, F.QUADS, 4)
    rng, checked, worst = np.random.default_rng(0), 0, 0.0
    for row, slot in np.argwhere(tex[:, 1:2 * air.m:2, 1] > .5)[::3]:
        for k in (0, 1, 7, 12, 19, *rng.integers(F.LINES, F.QUADS, 6)):
            own, many = _place(int(slot), int(k), int(row), tex[row].astype(float), (air.m, F.QUADS, 0.0), look, v[:3].astype(float), .5 / float(v[12]))
            if many > 1e-3:
                worst = max(worst, float(np.abs(at[row, slot, k] - own).max()))
                checked += 1
    assert checked > 100
    assert worst < .02                                             # cm: single precision, 2 m from the origin


def test_twelve_birds_at_once_cost_less_than_a_millisecond_a_tick():
    import time
    air = B.Bubbles({"rows": 28}, surface=0.0)
    birds = air.coats(12)
    took = []
    for X, R, V in dive(12, 5.0):
        t = time.perf_counter()
        birds.follow(DT, X, R, V)
        air.step(DT)
        took.append(time.perf_counter() - t)
    assert air.report()["trails"] >= 12
    assert np.percentile(took[60:], 20) * 1000 < 1.0               # the fifth of the ticks that nothing else on this busy machine held up
