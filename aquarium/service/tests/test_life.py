"""life.py: animals decide by their own clocks and needs, keep clear by looking ahead, and nothing but their wants is written.
Bodies here only follow their wants, late and with limits (Plain): the engine is what is tested, not the swimming."""
import math

import numpy as np
import pytest

from aquarium.service.world import life as LF
from aquarium.service.world import solids as SO

DT = 1 / 60


class Plain:
    def __init__(self, X, yaw, lag=.25, turn=4.0):
        self.X, self.vel, self.yaw, self.tip, self.lag, self.most = np.array(X, float), np.zeros((len(X), 3)), np.array(yaw, float), np.zeros(len(X)), lag, turn

    @property
    def fwd(self):
        c = np.cos(self.tip)
        return np.stack([np.sin(self.yaw) * c, np.sin(self.tip), -np.cos(self.yaw) * c], 1)

    def step(self, life):
        self.vel += (life.want - self.vel) * DT / self.lag
        self.X += self.vel * DT
        hard = self.most * (1 + 2 * life.alarm) * DT
        self.yaw += np.clip((life.head - self.yaw + math.pi) % (2 * math.pi) - math.pi, -hard, hard)
        self.tip += np.clip(life.tip - self.tip, -3 * DT, 3 * DT)


def box(solids=(), rooms=1):
    return SO.make([{"box": (3.0 * r, 3.0 * r + 1.6, 0.0, .9, -.6, 0.0), "bed": (.05, .10)} for r in range(rooms)], list(solids))


STONE = {"at": (.8, .3, -.3), "half": (.15, .25, .15)}
KEEPS = {"girth": [.12, .2], "clear": .15, "apart": .5}


def kind(name="fish", count=1, urges=None, **kw):
    return {"name": name, "count": count, "keeps": dict(KEEPS), "urges": urges or {"hang": {"for_s": [1, 3]}, "roam": {"weight": 2}}, **kw}


def world(rows, S=None, L=.1, seed=1, at=None, yaw=None, **kw):
    n = sum(r["count"] for r in rows)
    life = LF.Life(rows, np.broadcast_to(np.asarray(L, float), n), S if S is not None else box(), seed=seed, **kw)
    X, y = life.deal()
    X, y = X if at is None else np.array(at, float), y if yaw is None else np.array(yaw, float)
    life.begin(X, y)
    return life, Plain(X, y)


def run(life, b, seconds, each=None):
    for _ in range(int(seconds / DT)):
        life.step(DT, b.X, b.fwd, b.vel)
        b.step(life)
        if each:
            each()


class Go(LF.Habit):
    """To one place, once."""
    def begin(self, life, i, u):
        life.go_to(i, np.array(u["to"], float))
        return True

    def go(self, life, i, u, dt):
        return True


def test_it_goes_round_a_stone_and_arrives():
    S = box([STONE])
    least = []
    life, b = world([kind(urges={"go": {"to": [1.3, .3, -.3]}})], S, at=[[.3, .3, -.3]], yaw=[math.pi / 2], habits={"go": Go})
    run(life, b, 14, lambda: least.append(SO.nearest_many(b.X, 0, S)[0][0]))
    assert life.there(0), np.round(b.X, 2)
    assert min(least) > .008, "it brushed the stone"


def test_two_that_meet_head_on_pass_and_the_junior_gives_more():
    aside = []
    rows = [kind("low", rank=0, urges={"go": {"to": [1.3, .5, -.3]}}), kind("high", rank=5, urges={"go": {"to": [.3, .5, -.3]}})]
    life, b = world(rows, at=[[.3, .5, -.3], [1.3, .5, -.3]], yaw=[math.pi / 2, -math.pi / 2], habits={"go": Go})
    gaps = []
    run(life, b, 14, lambda: (gaps.append(life.gap[0]), aside.append(np.abs(b.X[:, 1:] - [.5, -.3]).max(1))))
    assert life.hang.all() and min(gaps) > 0
    low, high = np.max(aside, 0)
    assert low > high, "the higher in rank stood aside more"


def test_nobody_leaves_the_tank_or_goes_into_the_set():
    S = box([STONE])
    worst = []
    life, b = world([kind(count=8, rank=list(range(8)))], S, L=np.linspace(.07, .12, 8), seed=3)
    run(life, b, 60, lambda: worst.append(SO.nearest_many(b.X, 0, S)[0].min()))
    assert min(worst) > 0
    assert sum(life.counts.values()) > 40


def test_a_place_that_cannot_be_reached_is_given_up():
    S = box([{"at": (.8, .45, -.3), "half": (.05, .6, .5), "form": "block"}])          # a wall across the tank
    class There(Go):
        def go(self, life, i, u, dt):
            return not life.gave_up(i, {"patience_s": 2.0, "most_s": 60})
    life, b = world([kind(urges={"go": {"to": [1.3, .5, -.3], "mean_s": .01}, "hang": {"for_s": 3, "stays": 1}})], S, at=[[.3, .5, -.3]], yaw=[1.5], habits={"go": There})
    run(life, b, 25)
    assert life.counts[("fish", "go")] >= 2 and b.X[0, 0] < .75
    assert life.counts[("fish", "hang")] >= 1


def test_urges_clock_need_night_and_first():
    note = lambda what: type(what, (LF.Habit,), {"begin": lambda s, l, i, u: l.note(what, i) or True, "go": lambda s, l, i, u, dt: l.t < l.next[i] - 1})()     # noqa: E731
    urges = {"idle": {"do": "hang", "stays": 1, "for_s": [.5, 1]}, "tick": {"mean_s": 10}, "need": {"need": {"rise_s": 10, "at": 1}, "first": 2}}
    rows = [kind(count=12, urges=urges, night={"at": [.4, .6], "tick": 0.0}, temper={"spread": 0})]
    out = {}
    for night in (0, 1):
        life, b = world(rows, L=.05, night=night, habits={"tick": note("ticked"), "need": note("needed")})
        run(life, b, 100)
        out[night] = life.counts[("fish", "ticked")] / 12, life.counts[("fish", "needed")] / 12
    assert 6 < out[0][0] < 13 and 8 < out[0][1] < 11
    assert out[1][0] < 1.5 and 8 < out[1][1] < 11                                     # only what each began with


def test_an_event_is_taken_up_when_it_can_and_a_fright_at_once():
    rows = [kind(count=3, urges={"hang": {"for_s": [2, 3]}, "show": {"do": "look_about", "gap_s": [900, 1000]}}, events={"shark": {"startle": .9}})]
    life, b = world(rows)
    run(life, b, 2)
    was = life.want.copy(), life.spot.copy()
    assert life.event("fish_show") and not life.event("fish_dance") and not life.event("nothing")
    assert (life.want == was[0]).all() and (life.spot == was[1]).all(), "an event wrote a want"
    run(life, b, 20)
    assert life.counts[("fish", "show")] == 1
    assert life.event("shark", where=np.array([.8, .5, -.3]))
    run(life, b, 2)
    assert life.counts[("fish", "flees")] >= 3
    run(life, b, 12)
    assert (life.alarm < .1).all() and "flee" not in life.on
    assert ("flees" in [w for _, w, _ in life.news()]) and life.news() == []


def test_a_junior_too_near_is_seen_off_and_leaves():
    urges = {"hang": {"for_s": [3, 5], "stays": 1}, "see_off": {"need": {"rise_s": 1, "at": .5}, "first": 3}}
    life, b = world([kind(count=2, rank=[1, 0], urges=urges)], at=[[.8, .5, -.3], [.93, .5, -.3]], yaw=[math.pi / 2, math.pi / 2])
    near = np.linalg.norm(b.X[0] - b.X[1])
    run(life, b, 8)
    assert life.counts[("fish", "sees off")] >= 1 and life.counts[("fish", "flees")] >= 1
    assert life.history[0][2:] == ("sees off", 0)
    assert np.linalg.norm(b.X[0] - b.X[1]) > near


def test_a_bout_of_pecks_reaches_the_stone():
    S = box([STONE])
    places = {"stones": LF.on_stones(S)}
    assert len(places["stones"].at) > 20
    life, b = world([kind(urges={"graze": {"do": "peck", "hop": [0, 9]}})], S, at=[[.45, .4, -.3]], yaw=[1.5], places=places)
    near = []
    run(life, b, 60, lambda: near.append(SO.nearest_many(life.snout(0)[None], 0, S)[0][0]) if life.work[0] == 1 else None)
    assert life.counts[("fish", "peck")] > 8
    assert max(near) < .02 and min(near) > -.02


def test_sleepers_go_one_by_one_and_wake():
    S = box([STONE])
    urges = {"roam": {}, "sleep": {"do": "rest", "asleep": True, "first": 4}}
    life, b = world([kind(count=6, urges=urges, night={"at": [.2, .8]})], S, places={"stones": LF.on_stones(S)})
    run(life, b, 5)
    assert not life.asleep.any()
    life.set_night(.5)
    assert 0 < life.asleep.sum() < 6
    life.set_night(1)
    run(life, b, 25)
    assert life.on.count("sleep") >= 5
    life.set_night(0)
    run(life, b, 3)
    assert "sleep" not in life.on


def test_rooms_are_apart_and_the_same_seed_is_the_same_life():
    rows = [kind(count=4)]
    ends = []
    for _ in range(2):
        life, b = world(rows, box(rooms=2), tank=[0, 0, 1, 1])
        run(life, b, 20)
        ends.append(b.X.copy())
    assert (ends[0] == ends[1]).all()
    assert (ends[0][:2, 0] < 1.6).all() and (ends[0][2:, 0] > 3.0).all()


def test_an_ask_goes_only_to_one_whose_tank_has_the_place():
    """The places an urge goes to are only in tank 1: an ask is never handed to a fish in tank 0, where it would wait for ever (goldfish's arch)."""
    S = box(rooms=2)
    arch = LF.Places(np.array([[3.8, .5, -.3]]), room=1)
    row = kind(count=4, urges={"hang": {"for_s": [2, 3]}, "arch": {"do": "roam", "at": "arch", "hop": [0, 99], "stops": [1, 1], "gap_s": [900, 1000]}})
    life, b = world([row], S, tank=[0, 0, 1, 1], places={"arch": arch})
    assert not life.can(0, life.urges[0][1]) and life.can(2, life.urges[0][1])
    for _ in range(2):
        assert life.event("fish_arch")
    assert not life.event("fish_arch"), "a fish in the tank without the place was asked"
    assert life.asked[:2] == [None, None] and life.asked[2:] == ["arch", "arch"]


def test_a_pickled_life_goes_on_as_it_was():
    """kept.py keeps worlds by pickle: a Life brought back goes on exactly as the one it was taken from (its flags and their views are one again)."""
    import pickle
    life, b = world([kind(count=4)], box(rooms=2), tank=[0, 0, 1, 1])
    run(life, b, 3)
    again, b2 = pickle.loads(pickle.dumps((life, b)))
    assert np.shares_memory(again.hang, again.flags) and np.shares_memory(again.stay, again.flags)
    run(life, b, 4), run(again, b2, 4)
    assert np.array_equal(b.X, b2.X) and np.array_equal(life.spot, again.spot)


def test_it_says_what_is_wrong_with_a_row():
    with pytest.raises(ValueError, match="none of that name"):
        world([kind(urges={"dance": {}})])
    with pytest.raises(ValueError, match="one time only"):
        world([kind(urges={"hang": {"mean_s": 3, "need": {"rise_s": 1, "at": 1}}})])


# ------------------------------------------------------------------------------------------------------- on fins.py's bodies

def test_a_goldfish_on_real_bodies_gets_its_mouth_to_the_gravel():
    """The roundest body there is: it must come down to its place, tip its nose past its own belly, and press on until it is there."""
    from aquarium.service.tests import fins_kinds as K
    from aquarium.service.world import fins as FN
    S = SO.make([{"box": (0, 1.2, 0, .7, -.5, 0), "bed": (.1, .15)}], [])
    body = next(r for r in K.rows() if r["name"] == "ryukin")["body"]
    row = {"name": "gold", "count": 2, "body": body, "keeps": {"clear": .1},
           "urges": {"browse": {"do": "peck", "at": "gravel", "hop": [.5, 4], "steep": 1.15, "square": .87}}}
    life = LF.Life([row], [.11, .10], S, seed=2, places={"gravel": LF.on_bed(S, clear=.02)})
    X, yaw = life.deal()
    life.begin(X, yaw)
    b = FN.Bodies([row], life.L, X, yaw, 2, own={"gold": K.Ryukin})
    touch = SO.Touch(b.p, life.room, b.half, b.tall)
    for _ in range(60 * 45):
        life.step(1 / 60, b.X, b.fwd, b.vel)
        life.give(b)
        for _ in range(2):
            b.step(1 / 120, None, touch.press(b.swim, S, 1 / 120))
    assert life.counts[("gold", "peck")] >= 5
    assert np.isfinite(b.X).all()


def test_give_turns_the_ask_to_a_body_whose_nose_is_down():
    S = box()
    life = LF.Life([{"name": "f", "count": 2, "urges": {}}], [.1, .1], S)

    class Asked:
        pass
    b = Asked()
    for k, shape in dict(want=(2, 3), face=2, tip=2, urgent=2, stay=2, still=2, folded=2, spread=2).items():
        setattr(b, k, np.zeros(shape))
    life.begin(np.array([[.4, .3, -.3], [.8, .3, -.3]]), np.zeros(2))
    life.fwd = np.array([[0, 0, -1.0], [0, -math.sin(1), -math.cos(1)]])
    life.stay[:] = True
    life.want[:] = [0, -.05, 0]
    life.give(b)
    assert np.allclose(b.want[0], [0, -.05, 0])                              # level: as it was
    assert b.want[1, 2] < -.03                                               # nose down: along its nose is down
    b.tilts = True
    life.give(b)
    assert np.allclose(b.want[1], [0, -.05, 0])


@pytest.mark.parametrize("drop", [.12, .4])
def test_a_way_too_steep_for_its_nose(drop):
    """A little one it rows, as it lies; with much height to lose it comes down in a loose curve, and settles all the same."""
    rows = [{"name": "f", "count": 1, "keeps": {"slope": .4}, "urges": {"go": {"to": [.62, .6 - drop, -.3]}}}]
    life, b = world(rows, at=[[.6, .6, -.3]], yaw=[.5], habits={"go": Go})
    ways, stays, turned = [], [], b.yaw[0]
    run(life, b, 1.5, lambda: (ways.append(b.X[0].copy()), stays.append(bool(life.stay[0]))))
    aside = np.ptp(np.array(ways)[:, [0, 2]], 0).max()
    assert ways[-1][1] < .57
    assert all(stays[30:60]) and aside < .06 if drop < .2 else not any(stays[30:60]) and aside > .04
    run(life, b, 14)
    assert life.there(0) and abs(b.yaw[0] - turned) < 14                     # a curve or two, not a corkscrew


def test_a_feeding_stirs_an_idle_urge():
    S = box()
    row = {"name": "f", "count": 6, "urges": {"hang": {"for_s": [2, 4]}, "eat": {"do": "roam", "weight": .001}}, "events": {"feed": {"eat": 1.0}}}
    life, body = world([row], S, L=.06)
    run(life, body, 6)
    before = life.counts[("f", "eat")]
    assert life.event("feed")
    run(life, body, 12)
    assert life.counts[("f", "eat")] - before >= 3


# ------------------------------------------------------------------------------------------------------- air, and those that cannot stop

def test_a_need_always_ripens_again():
    """However high a kind sets the mark at which it acts, the need gets there."""
    life, b = world([kind(count=4, urges={"hang": {"for_s": [1, 2]}, "go": {"do": "look_about", "need": {"rise_s": 2, "at": [1.5, 3.0]}, "first": 1, "for_s": .2}})])
    run(life, b, 90)
    assert life.counts[("fish", "go")] > 4 * 8


def test_it_goes_up_for_a_breath_and_down_again_and_says_so():
    row = kind(count=3, urges={"hang": {"for_s": [2, 4], "at": "open"}, "air": {"do": "breathe", "need": {"rise_s": 20, "at": [.7, 1]}, "first": 2, "for_s": [.5, 1]}})
    row["keeps"]["band"] = [0, .6]
    life, b = world([row], L=.08, seed=4)
    top = np.zeros(3)
    run(life, b, 60, lambda: np.maximum(top, b.X[:, 1], out=top))
    assert (top > .9 - .02 - 2.5 * life.high).all(), top
    said = [(w, i) for t, w, i in life.news()]
    for i in range(3):
        mine = [w for w, k in said if k == i and w in ("goes up", "breathes", "goes down")]
        assert mine[:3] == ["goes up", "breathes", "goes down"]
    assert life.counts[("fish", "breathes")] >= 5


def test_a_cruiser_here_never_stops_and_keeps_its_depth():
    rows = [{"name": "jack", "count": 2, "keeps": {"moves": "cruise", "pace_bl": 1.0, "band": [.3, .7]}, "urges": {"swim": {"do": "cruise"}}}]
    life, b = world(rows, L=.15)
    speeds, turns = [], []

    def ahead():                                                             # its body: it goes where turn, climb and speed say
        b.yaw += life.turn * DT
        b.vel = b.fwd * life.speed[:, None]
        b.tip = life.climb.copy()
        b.X = np.clip(b.X + b.vel * DT, [.1, .1, -.5], [1.5, .8, -.1])
        speeds.append(life.speed.copy()), turns.append(life.turn.copy())
    for _ in range(60 * 60):
        life.step(DT, b.X, b.fwd, b.vel)
        ahead()
    assert np.min(speeds[60:]) > .3 * .15 and np.ptp(np.array(turns), 0).min() > .1
    assert ((b.X[:, 1] > .2) & (b.X[:, 1] < .75)).all()


def test_who_can_stop_makes_way_for_one_that_cannot():
    """A shark by its own code: here it only has a row, a track and a rank. The small fish in its way are elsewhere when it comes."""
    small = kind("small", 5, urges={"hang": {"for_s": [3, 6], "hop": [.2, 1]}})
    shark = {"name": "shark", "count": 1, "rank": 9, "keeps": {"moves": "cruise", "girth": .12}, "urges": {}}
    at = [[.5, .45, -.3], [.7, .5, -.32], [.9, .4, -.28], [1.1, .47, -.3], [.3, .44, -.3], [-.6, .45, -.3]]
    life, b = world([small, shark], L=[.08] * 5 + [.4], at=at, yaw=[0, 1, 2, 3, -1, math.pi / 2])
    least = []
    for k in range(60 * 8):
        life.step(DT, b.X, b.fwd, b.vel)
        b.step(life)
        b.X[5], b.vel[5], b.yaw[5], b.tip[5] = [-.6 + .3 * k * DT, .45, -.3], [.3, 0, 0], math.pi / 2, 0
        least.append(life.gap[:5].min())
    assert min(least) > 0, min(least)
    assert len(life.seen()) == 6 and life.seen([0])[0].half.shape == (3,)
