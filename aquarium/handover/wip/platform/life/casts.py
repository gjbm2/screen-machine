"""Three real casts for proving life.py, from the scenes' notes: numbers only (goldfish.md, cichlid.md and their motion notes)."""
import numpy as np
from aquarium.service.world import solids as SO, life as LF

W, H = 1.65, .93


def tank(depth, bed, solids, x0=0.0):
    return {"box": (x0, x0 + W, 0.0, H, -depth, 0.0), "bed": bed}, solids


def goldfish():
    """The stone tank of goldfish.md: five fancy goldfish, open gravel along the front, stones two thirds along."""
    room, st = tank(.60, (.07, .21), [
        {"at": (1.08, .20, -.36), "half": (.13, .15, .12), "turn": (20, 0, 0)}, {"at": (1.25, .18, -.42), "half": (.10, .11, .09)},
        {"at": (.95, .16, -.46), "half": (.08, .08, .07)}, {"at": (.40, .17, -.45), "half": (.07, .06, .06)}])
    S = SO.make([room], st)
    rects = [(.12, 1.52, -.17, -.07), (.30, .85, -.34, -.17)]
    row = {"name": "goldfish", "count": 5, "length": [.125, .115, .11, .10, .09],
           "keeps": {"pace_bl": 1.3, "hurry_bl": 2.5, "apart": .5, "clear": .12, "slack": .25, "look_s": 1.2, "band": [0, .6]},
           "temper": {"spread": .3, "rank": .2},
           "urges": {"hang": {"weight": 1.5, "for_s": [2, 6], "hop": [.4, 2]},
                     "roam": {"weight": 0.6, "stops": [1, 2], "hop": [2, 6], "pause_s": [0.5, 2]},
                     "browse": {"do": "peck", "weight": 9, "at": "gravel", "hop": [1, 3.5], "bout": [4, 9], "on_s": [.3, .8], "off_s": [.6, 1.6], "next": [.05, .35], "back": .38,
                                "steep": .6, "square": .2, "reach": .34, "into": -.25},
                     "look": {"do": "look_about", "mean_s": 16, "turn": 1.4},
                     "shoulder": {"do": "see_off", "need": {"rise_s": 45, "at": [.7, 1]}, "first": 3, "within": 1.2, "patience_s": 1.0, "for_s": [.4, .8]},
                     "yields": {"first": 3, "after_s": 3.0},
                     "sleep": {"do": "rest", "asleep": True, "first": 4, "at": "gravel", "off": .6}},
           "night": {"at": [.5, .85], "browse": .2, "shoulder": .1, "roam": .3},
           "events": {"feed": {"browse": 1.0}, "shadow": {"startle": .8}}}
    return S, [row], np.array(row["length"]), {"gravel": LF.on_bed(S, 0, rects, clear=.02)}


def cichlid(count=16, seed=3):
    """The left tank of cichlid.md, its sketch's boulders as they are; sixteen mbuna of three kinds, squabbling by rank."""
    from aquarium.tools import cichlid_sketch as K
    t = dict(K.TANK)
    b = K.box(t)
    r = K.boulders(K.LAYOUTS["south-screen"], t)
    r[:, 1] += b["floor"]
    x = b["left"]
    zs = np.linspace(b["back"], 0, 8)
    bed = {"x0": b["left"], "z0": b["back"], "cell": (b["right"] - b["left"], (0 - b["back"]) / 7), "h": [[b["floor"] + float(K._sand(z, t))] * 2 for z in zs]}
    S = SO.make([{"box": (b["left"], b["right"], b["floor"], b["surface"], b["back"], 0.0), "bed": bed}],
                [{"at": q[:3], "half": q[3:]} for q in r])
    urges = lambda chase, d: {                                                                     # noqa: E731
        "hang": {"weight": 3, "at": "stones", "for_s": [2, 6], "hop": [.6, 3], "off": .85, "stays": .4, "near": .5, "tilt": [-.55, .45]},
        "cross": {"do": "roam", "weight": d, "at": "open", "hop": [3, 9], "stops": [1, 2]},
        "graze": {"do": "peck", "need": {"rise_s": 16, "at": [.6, 1]}, "at": "stones", "hop": [.5, 3.5], "bout": [4, 9], "on_s": [1.0, 2.0], "off_s": [.1, .3], "back": .0, "swing": .5,
                  "next": [.15, .55], "steep": .95, "first": 1},
        "look": {"do": "look_about", "mean_s": 18, "turn": 1.6},
        "see_off": {"need": {"rise_s": chase, "at": [.6, 1]}, "first": 3, "within": 1.8, "patience_s": .4, "for_s": [.35, .8], "whom": ["zebra", "demasoni", "lab"]},
        "display": {"do": "see_off", "manner": "show", "need": {"rise_s": 260, "at": [.6, 1]}, "first": 2, "within": 1.6, "patience_s": .8, "show_s": [2, 5]},
        "yields": {"first": 2, "after_s": 2.5},
        "sleep": {"do": "rest", "asleep": True, "first": 4, "at": "stones", "off": .5}}
    keeps = lambda **k: {"pace_bl": .9, "hurry_bl": 4.5, "apart": .5, "clear": .1, "slack": .25, "look_s": .8, "band": [0, .92], **k}      # noqa: E731
    night = {"at": [.45, .85], "graze": .05, "see_off": .1, "display": 0, "cross": .1}
    rows = [{"name": "zebra", "count": 6, "length": [.11, .105, .10, .095, .09, .08], "rank": 1, "keeps": keeps(), "temper": {"spread": .3, "rank": 1.2},
             "ground": {"radius_m": .30, "at": "stones"}, "urges": urges(170, .4), "night": night},
            {"name": "demasoni", "count": 5, "length": [.07, .068, .065, .062, .06], "rank": 0, "keeps": keeps(), "temper": {"spread": .3, "rank": 1.0},
             "ground": {"radius_m": .25, "at": "stones"}, "urges": urges(45, .1), "night": night},
            {"name": "lab", "count": 5, "length": [.10, .095, .09, .085, .08], "rank": 0, "keeps": keeps(), "temper": {"spread": .3, "rank": .5},
             "urges": urges(160, 3), "night": night}]
    return S, rows, np.concatenate([r["length"] for r in rows]), {"stones": LF.on_stones(S, 0, clear=.012)}


CASTS = {"goldfish": goldfish, "cichlid": cichlid}
