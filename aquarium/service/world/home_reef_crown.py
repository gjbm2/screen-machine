"""home-reef: how a bubble-tip anemone's crown is laid out: its disc as a surface, and where on it each finger stands, which way, how long and
how thick. One place for it, so that the mesh (aquarium/tools/home_reef_anemone.py) and whatever moves the fingers agree.

    from aquarium.service.world import home_reef_crown as HC
    c = HC.crown(rng, fingers=310, disc=.054, tilt=(38, -10))      # the scene file's `disc` and `tilt`; about the disc's middle, metres, world axes
    c["root"], c["rest"], c["len"], c["rad"], c["up"], c["out"], c["rho"], c["apron"], c["soft"]
    HC.surface(rho, phi, disc, HC.frame(tilt))      # points of the disc itself (rho 0 the mouth .. 1 the edge; phi 90 degrees its own front)

From the view's film (Chase Hancock, 45:03, 55:20 to 55:22), measured against its bigger fish, taken as 8 cm: the crown is about two and a
half fish across and one and a half tall. It is not a brush: the disc is wide, wavy at its edge and tipped forward down its rock. Long
fingers (6 to 8 cm) stand behind and at the sides, and lean in over the middle. The disc's front edge rolls over and hangs on the stone,
and is covered with an apron of short, close, stubby ones (2.5 to 4 cm). Between the two, round the mouth, is a bare hollow, where the
fish lies. A finger's shaft is 4 mm thick, a swelling 7 mm, its nipple 3 mm (mend: THIN). It is not even either (the keeper, 24 Dec): the edge lies in
eight to ten folds, whose fingers stand and lean together with a gap to the next; a few fingers are half as long again and limp, and arch right
over; the short ones on the front edge run from a bead to a small finger. The apron is the whole front half of the disc, from the mouth out, and not
only its edge (film-sheet rows 1 and 4): that is why a fish lying there is seen from end to end, with long fingers behind it and only a few across it.
"""
from __future__ import annotations

import numpy as np

MOUTH = .30                                     # the bare middle, a share of the disc's radius
ROLL = .30                                      # how far the front edge rolls down, disc radii
WAVES = ((3, .070, 1.1), (5, .045, 4.0), (2, .050, 2.4))        # the edge's folds: how many round, how high (disc radii), where
# mend (25 Dec), measured again on the film's frames beside ours at the same framing (a fish of 8 cm 170 pixels long in both): the film's shafts
# are 4 to 4.5 mm and its swellings about 7 mm, ours were 5 and nearly 10; its long fingers are limp and lie out and over, ours stood up like a brush
THIN = .80                                      # the fingers' thickness over what the shapes stage had (shaft 4 mm, the fullest swelling 6.9 with the mesh's 1.6)
UP = .55                                        # the pull toward the light over the shapes stage's: the long ones lie out over the stone
SPREAD = np.radians(10)                         # and lean out from the disc this much more at its edge


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def frame(tilt=(0, 0)):
    """The disc's own right, up (out of the disc) and front as columns, in the world: `tilt` degrees off upright toward the glass, and that
    turned to the right (the scene file's `tilt`; the same frame as the world's)."""
    tip, turn = np.radians(tilt)
    axis = np.array([np.sin(tip) * np.sin(turn), np.cos(tip), np.sin(tip) * np.cos(turn)])
    side = np.array([np.cos(turn), 0, -np.sin(turn)])
    return np.stack([side, axis, np.cross(side, axis)], 1)


def _level(rho, phi, disc):
    front = np.clip(np.sin(phi), 0, 1)
    y = .20 * rho ** 2 - .05                                               # a shallow dish,
    y = y + rho ** 3 * sum(h * np.sin(n * phi + p) for n, h, p in WAVES)   # its edge in folds,
    y = y - ROLL * front * _step(.55, 1.05, rho) ** 1.3                    # and rolled over at the front
    square = (np.abs(np.cos(phi)) ** 4 + np.abs(np.sin(phi)) ** 4) ** -.25 # the front edge lies along the stone: wide, not a point
    r = rho * (1 + (1.12 * square - 1) * np.clip(1.4 * front, 0, 1) * _step(.2, .9, rho))
    return np.stack([r * np.cos(phi), y, r * np.sin(phi)], -1) * disc


def surface(rho, phi, disc, Q=np.eye(3)):
    """The disc's skin about its middle, metres, in the world's axes."""
    rho, phi = np.broadcast_arrays(np.asarray(rho, float), np.asarray(phi, float))
    return _level(rho, phi, disc) @ np.asarray(Q).T


def _normal(rho, phi, disc):
    e = 1e-3
    a = _level(rho + e, phi, disc) - _level(np.maximum(rho - e, 1e-4), phi, disc)
    b = _level(rho, phi + e, disc) - _level(rho, phi - e, disc)
    n = _unit(np.cross(b, a))
    return n * np.where(n[..., 1:2] < 0, -1, 1)


def crown(rng, fingers=310, disc=.054, tilt=(38, -10)):
    """One animal. Lengths and thickness go with the disc's size. `up`: the pull toward the light, as the motion model takes it (radians a
    joint); `soft`: how much limper than a plain finger of its thickness (the thin inner ones)."""
    s, Q = fingers, frame(tilt)
    i = np.arange(s)
    rho = MOUTH + (1 - MOUTH) * ((i + .5) / s) ** .60                      # closer together toward the edge
    phi = (i * 2.399963 + rng.uniform(-.24, .24, s)) % (2 * np.pi)
    # tufts and gaps: the disc's edge lies in folds, and the fingers of a fold stand together and lean one way, with a gap to the next
    folds, turned = int(rng.integers(8, 11)), rng.uniform(0, 2 * np.pi)
    fold = np.floor((folds * phi + turned + .8 * np.sin(2 * phi + turned)) / (2 * np.pi)).astype(int) % folds
    edge = _step(.40, .75, rho)
    phi = phi - (.62 / folds) * edge * np.sin(folds * phi + turned + .8 * np.sin(2 * phi + turned) + np.pi)
    rho = np.clip(rho + .05 * edge * rng.normal(size=s), MOUTH, 1.0)
    phi = phi + .26 * _step(.4, .8, rho) * np.cos(phi)                     # near the edge, closer together on the front than behind
    front = np.sin(phi)                                                    # 1 its front .. -1 behind
    fore = _step(-.25, .45, front)
    apron = fore * _step(.28, .46, rho)                                    # 1: one of the short ones on the rolled front edge
    n, out = _normal(rho, phi, disc), np.stack([np.cos(phi), np.zeros(s), np.sin(phi)], 1)
    # which way it stands: off the skin where it grows, leaning out more toward the edge, and with its fold
    lean = np.radians(2 + (50 + 4 * fore) * rho ** 1.5 + rng.normal(0, 11, s) + edge * rng.normal(0, 13, folds)[fold]) + SPREAD * rho ** 1.5
    aside = rng.normal(0, .15, s) + edge * rng.normal(0, .34, folds)[fold]
    rest = (n * np.cos(lean)[:, None] + _unit(out - (out * n).sum(1, keepdims=True) * n) * np.sin(lean)[:, None] + _unit(np.cross(n, out)) * aside[:, None])
    long = (.95 + .45 * _step(.35, .9, rho)) * (1 - .25 * np.clip(front, 0, 1))              # disc radii
    short = rng.uniform(.30, .78, s)                                       # the front edge's: no two alike, from a bead to a small finger
    arch = (rng.uniform(size=s) < .07) & (rho > .5) & (apron < .6)         # a few long limp ones that arch right over
    length = disc * (long + (short - long) * apron) * rng.uniform(.70, 1.18, s) * np.where(arch, rng.uniform(1.25, 1.55, s), 1.0)
    length = length * (1 + .16 * edge * (1 - apron) * rng.normal(0, 1, folds)[fold].clip(-1.4, 1.4))
    inner = 1 - _step(.42, .62, rho)
    rad = THIN * (.4 + .6 * disc / .054) * (.0027 - .0006 * inner - .0001 * apron) * rng.uniform(.84, 1.18, s) * (1 + .12 * apron * rng.normal(size=s).clip(-1.5, 1.5))
    up = UP * np.array([0, 1.0, 0]) * (.03 + .055 * rho ** 2)[:, None] * np.where(arch, .3, 1.0)[:, None]
    return {"root": _level(rho, phi, disc) @ Q.T, "rest": _unit(rest) @ Q.T, "len": length, "rad": rad, "up": up, "out": out @ Q.T, "rho": rho, "apron": apron,
            "soft": (1 - .45 * inner) * np.where(arch, .55, 1.0), "Q": Q}
