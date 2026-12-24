"""The small animals together, on the built reef through the owner's two windows: one list of slots, room for each, and they mind each other."""
import pickle
import subprocess
import sys
from types import SimpleNamespace as NS

import numpy as np
import pytest

from aquarium.service import config
from aquarium.service import protocol as P
from aquarium.service.views import windows
from aquarium.service.world import brain, settled
from aquarium.service.world.runner import WorldRunner
from aquarium.service.world.sim import World

DT = 1 / 60


def two():
    v = windows()
    return [v["devtest-l"], v["devtest-r"]]


@pytest.fixture(scope="module")
def w():
    if not (config.built_scene() / "reef.json").exists():
        pytest.skip("no reef built here")
    return World(config.built_scene(), 1, two())


def gap(a, b):
    a, b = np.reshape(a, (-1, 3)), np.reshape(b, (-1, 3))
    return float(np.linalg.norm(a[:, None] - b, axis=-1).min(initial=np.inf))


def test_a_scene_without_them_has_none():
    for s in (settled.load("", 1), settled.nobody(1)):
        assert len(s) == 5 and not len(settled.rows(s, 9)) and not settled.groups(s, 9) and not len(settled.spots(s))
        assert not [row for k in s for row in k.who() + k.control_list()]


def test_every_scene_file_that_a_build_opens_is_in_the_kept_worlds_key(w):
    """A process of its own: what is read while the modules load counts too. A file missing here would let an old world be read back after an edit."""
    from aquarium.service.world import saved
    code = f"""
import sys
seen = set()
sys.addaudithook(lambda e, a: e == "open" and seen.add(str(a[0])))
from aquarium.service.world.sim import World
w = World({str(config.built_scene())!r}, 1, {two()!r}); w.warm()
print("OPENED", *sorted({{s.rpartition("/")[2] for s in seen if s.rpartition("/")[0] == {str(saved.SCENES)!r}}}))
"""
    out = subprocess.run([sys.executable, "-c", code], cwd=saved.REPO, capture_output=True, text=True, timeout=300)
    opened = set(next((l for l in out.stdout.splitlines() if l.startswith("OPENED")), "").split()[1:])
    assert len(opened) >= 3, out.stderr[-2000:]
    assert opened <= {f.name for f in saved.scene_files(saved.sources("aquarium.service.world.sim"))}


def test_the_runner_and_the_world_name_the_same_animals(w):
    r = WorldRunner(config.built_scene(), 1, two())
    _, rows = r.roster()
    assert (rows["slot"] == np.arange(len(rows))).all()
    assert (rows[w.cast.n:] == settled.rows(w.settled, w.cast.n)).all()
    m = w.message(0, 0.0)
    _, groups = P.unpack_state(P.unpack_header(m[:32]), m[32:])
    at = 0
    for species, first, rec in groups:
        assert first == at and (rows["species"][at:at + len(rec)] == species).all()
        at += len(rec)
    assert at == len(rows)
    mesh = {q["id"]: q["mesh"] for q in r.species()}
    room = {q["id"]: q["capacity"] for q in r.species()}
    assert len(mesh) == len(r.species()) and all((rows["species"] == k).sum() <= n for k, n in room.items())
    who = [q for s in w.settled for q in s.who()]           # what the film tools draw
    mine = rows[w.cast.n:]
    assert [q["mesh"] for q in who] == [mesh[int(k)] for k in mine["species"]]
    assert np.allclose([q["scale"] for q in who], mine["scale"]) and [q["variant"] for q in who] == mine["variant"].tolist()


def test_worms_that_begin_in_their_tubes_are_sent_so(w):
    t = settled.load(config.built_scene(), 1, 0.9, w.windows, w)[3]
    assert (t.hid > 0.9).sum() > 0.2 * t.n and np.abs(t.groups(0)[0][2]["phase"] / 32767 - t.hid).max() < 1e-3


def test_nobody_lives_where_another_does(w):
    goby, burrow = np.array([h.at for h in w.gobies.holes]), np.array([p.at for p in w.watchmen.pairs])
    moray, worms = w.moray.spots(), w.treeworms.eyes
    assert len(goby) == 2 and len(burrow) == 2 and len(moray) and len(worms) > 50 and len(w.hawkfish.fish) == 4
    assert gap(goby, burrow) > 0.45 and gap(goby, moray[:, :3]) > 0.45 and gap(burrow, moray[:, :3]) > 0.45
    assert gap(goby, worms) > 0.3 and gap(burrow, worms) > 0.3 and gap(worms, moray[:, :3]) > 0.13
    a = w.anemones
    for p in (goby, burrow, worms, moray[:, :3]):
        assert (np.linalg.norm(p[:, None] - a.foot, axis=-1) > a.R).all()
    L = float(w.animals.L[w.hawkfish.i].min())
    for f in w.hawkfish.fish:
        seats = np.concatenate([np.reshape(q, (-1, q.shape[-1]))[:1, :3] for q in [*f.home.perch, *f.home.nook]])
        assert gap(seats, worms) > 0.5 * L and gap(seats, moray[:, :3]) > 0.13 + 0.5 * L
        assert not w.features._stung(seats, 0.5 * L).any()
    assert gap(np.concatenate([m["mouth"] for m in w.butterflies.menus]), worms) > 0.03


@pytest.mark.parametrize("name", ["butterflyfish", "wrasse"])
def test_one_that_swims_low_over_the_worms_sends_them_in(w, name):
    t, a = w.treeworms, w.animals
    i = int(w.cast.slots(name)[0])
    one = int(np.argmax(t.up[:, 1]))                         # a worm that stands upright, and those about it
    middle, up = t.eyes[one], np.array([0.0, 1.0, 0.0])
    mine = np.flatnonzero(np.linalg.norm(t.eyes - middle, axis=1) < 0.08)
    t.dread[:] = t.weary[:] = 0
    for k in range(t.n):                                    # all of them out
        t.plan[k], t.due[k], t.moves[k] = [], np.inf, False
        t.hid[k] = t.was[k] = t.goal[k] = t.rest[k]
    n = len(a.pos)
    alone = NS(active=np.arange(n) == i, asleep=np.zeros(n, bool), L=a.L, pos=a.pos.copy(), yaw=np.full(n, np.pi / 2), pitch=np.zeros(n), v=np.full(n, 0.35),
               flown=np.zeros(n, bool), alarm=np.zeros(n))
    stub = NS(animals=alone, tick=0, dt=DT, night=NS(level=0.0), school=NS(menace=w.school.menace, sits=w.school.sits))

    def pass_by(over, s):
        most = 0
        for k in range(int(s / DT)):
            stub.tick += 1
            alone.pos[i] = middle + up * (over + 0.2 * a.L[i]) + [0.35 * (k * DT - s / 2), 0, 0]
            t.live(stub)
            most = max(most, int((t.hid[mine] > 0.8).sum()))
        return most
    assert not pass_by(1.5, 2.0), "one that passes far overhead is nothing to them"
    assert pass_by(0.02, 3.0) >= 0.7 * len(mine)


def test_a_world_that_is_read_back_goes_on_the_same(w):
    """What world/saved.py does with it, and the order of the ticks and the messages the same as in the running tank."""
    data = pickle.dumps(w, 5)
    a, b, c = (pickle.loads(data) for _ in range(3))
    c.warm()
    for k in range(90):
        for x in (a, b):
            x.step()
        if k == 20:
            a.event("near_school"), b.event("near_school")
        assert a.message(k, k * DT) == b.message(k, k * DT)
    assert c.t == w.t


def test_two_minutes_together(w):
    a, h, t = w.animals, w.hawkfish.i, w.treeworms
    worst, frights = np.inf, 0
    for n in range(7200):
        w.step()
        if n % 30 == 0:
            m = w.message(n, w.t)
            _, groups = P.unpack_state(P.unpack_header(m[:32]), m[32:])
            assert sum(len(g[2]) for g in groups) == w.cast.n + len(settled.rows(w.settled, 0))
            still = h[a.v[h] < 0.02]
            worst = min(worst, gap(a.pos[still], t.eyes))
            frights = max(frights, int((t.hid > 0.8).sum()))
    assert worst > 0.4 * a.L[h].min()
    assert 0 < frights < 0.6 * t.n
    assert all(p.state is not None for p in w.watchmen.pairs) and np.isfinite(w.moray.x).all()


def test_fish_go_round_the_morays_head():
    """Sent straight at its face, none swims through it (a quarter did before school.py knew of it)."""
    if not (config.built_scene() / "reef.json").exists():
        pytest.skip("no reef built here")
    w = World(config.built_scene(), 2, two())
    a, m, rng, sent = w.animals, w.moray, np.random.default_rng(2), 0
    for _ in range(300):
        w.step()
    if not m.n or m.gone:
        pytest.skip("no moray looks out of this reef")
    for name in ("anthias", "bannerfish", "surgeonfish", "snapper"):
        s = w.cast.by_name[name]
        for i in range(w.cast.first[s["id"]], w.cast.first[s["id"]] + min(3, s["count"])):
            for _ in range(80):                             # a way past its face with clear water at both ends
                u = rng.normal(size=3) * [1, 0.3, 1]
                u -= m.h.f * (u @ m.h.f) * rng.uniform(0.3, 1)
                u *= 0.7 / np.linalg.norm(u)
                p, q = m.head - u, m.head + u
                if w.terrain.clear(p, (m.head + 0.06 * m.h.f)[None], 0.1 * a.L[i])[0] and min(w.terrain.distance(p), w.terrain.distance(q)) > 0.3 * a.L[i]:
                    break
            else:
                continue
            a.base[i], a.pos[i], a.yaw[i], a.pitch[i] = p, p, np.arctan2(u[0], -u[2]), 0.0
            w.brain._go(i, q, max(0.12, s["cruise"] * a.L[i]), brain.MOVE)
            w.brain.until[i], sent = w.t + 20, sent + 1
            for _ in range(300):
                w.step()
                if m.gone:
                    return
                way = np.array([np.sin(a.yaw[i]) * np.cos(a.pitch[i]), np.sin(a.pitch[i]), -np.cos(a.yaw[i]) * np.cos(a.pitch[i])])
                off = m.head - a.pos[i]
                assert np.linalg.norm(off - np.clip(off @ way, -0.45 * a.L[i], 0.45 * a.L[i]) * way) > 0.025 + 0.13 * a.L[i], name
    assert sent > 6
