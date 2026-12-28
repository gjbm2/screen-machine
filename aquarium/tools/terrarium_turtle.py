"""The yellow-spotted river turtle (Podocnemis unifilis) as a shape, posed from what terrarium_motion moves (24 Dec 2026, Run 2, stage "shapes").

Built from open photographs (the numbers in the note aquarium/handover/wip/terrarium/shapes.md): the shell's outline and plates from above from
iNaturalist turtle_inat_052 and _021, the side from _021 and turtle_009, below from turtle_023, the head from turtle_inat_010 and _012 and turtle_008,
legs and feet from turtle_020, _035, _009 and turtle_inat_049. The skin is terrarium_turtle_skin.

Everything is in shell lengths (the carapace is 1 long, nose at z = -.5; x right, y up, z to the tail), the frame of terrarium_motion.mesh, whose joints
(NECK_AT, HIP, LEG, SIDE) are used and not repeated. One mesh, in four kinds of point (`kind`), so that a shader can pose it from the same few numbers:

    0 SHELL   rigid: the point itself
  (and a limb's or the neck's first part is one loose skin with the body between the shells: `stay` 1 .. 0 says how much of a point is held at its `anchor`
  in the shell's frame, the rest goes with the bone: so it stretches and folds at the shoulder, the hip and the neck, with no edge and no gap)
    1 LEG     three bones, hip - knee - ankle - toes, as one tube: along (0..3: 0 the hip, 1 the knee, 2 the ankle, then shell lengths of foot), `lat`
              towards the leg's lateral edge, `thick` towards the palm or sole. `leg` 0..3: front left, front right, hind left, hind right
    2 NECK    along 0 (in the shell) .. 1 (the head), then right and up
    3 HEAD    rigid on the end of the neck: right, up and forward from the neck's end

`pose` is the whole of the movement (numpy; the shader copies it): each ankle, which way its toes point and its sole faces, how spread it is, the neck's
reach and look, which way is up. `stance` makes those from the motion model's own words (a hold, or a rowing foot and its azimuth).
"""
from __future__ import annotations

import functools

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.service.world import terrarium_turtle as TT
from aquarium.tools import terrarium_motion as M

SHELL, LEG, NECK, HEAD = range(4)
C0 = np.array([0.0, -.03])                              # the plan's own middle (x, z)
T = lambda t: t - .5      # noqa: E731                  # 0 the front edge .. 1 the back, along the middle line
# half the width at each station, from above (turtle_inat_052)
_OUT = np.array([(0, .058), (.012, .115), (.04, .195), (.14, .285), (.29, .336), (.45, .362), (.56, .374), (.66, .377), (.75, .360), (.83, .322), (.90, .262), (.955, .180), (.988, .095), (1.0, .02)])
RIM_FRONT, RIM_BACK = .026, -.004                       # the rim is raised over the neck and lowered behind
MARGIN = .845                                           # where the rim's plates end, as a share of the way out
FLOOR = M.FLOOR_Y


@functools.lru_cache
def outline(n=512):
    """The carapace's edge from above: angle about C0 (0 front, + to the right), radius: a table to read between."""
    t = np.concatenate([[0], np.linspace(.0005, .9995, 900), [1]])
    w = PchipInterpolator(_OUT[:, 0], _OUT[:, 1])(t)
    w[-1] = 0
    x, z = np.concatenate([[0], w]), np.concatenate([[T(0) + .006], T(t)])           # a shallow notch over the neck
    a = np.arctan2(x - C0[0], -(z - C0[1]))
    r = np.hypot(x - C0[0], z - C0[1])
    k = np.argsort(a)
    g = np.linspace(0, np.pi, n)
    r = np.interp(g, a[k], r[k])
    from scipy.ndimage import gaussian_filter1d
    r = gaussian_filter1d(r, n * .008, mode="nearest")
    return g, r


def edge(a):
    """The radius of the outline at angle `a` (any sign)."""
    g, r = outline()
    a = np.abs((np.asarray(a) + np.pi) % (2 * np.pi) - np.pi)
    return np.interp(a, g, r)


def plan(a, r):
    e = edge(a) * r
    return C0[0] + e * np.sin(a), C0[1] - e * np.cos(a)


def polar(x, z):
    """(angle, share of the way out) of a plan point."""
    dx, dz = x - C0[0], -(z - C0[1])
    a = np.arctan2(dx, dz)
    return a, np.hypot(dx, dz) / edge(a)


WARP = .35                                              # the map gives the steep edge more room than it has from above


def out_to_map(r):
    r = np.clip(r, 0, 1)
    return ((1 + WARP) - np.sqrt((1 + WARP) ** 2 - 4 * WARP * r)) / (2 * WARP)


def map_to_out(q):
    return q * (1 + WARP * (1 - q))


_SIDE = PchipInterpolator([0, .15, .32, .50, .66, .78, .87, .94, 1.0], [1, .984, .932, .840, .700, .520, .325, .150, 0])
_BACK = PchipInterpolator([0, .15, .32, .50, .66, .78, .87, .94, 1.0], [1, .984, .925, .800, .600, .385, .200, .080, 0])
_FRONT = PchipInterpolator([0, .15, .32, .50, .66, .78, .87, .94, 1.0], [1, .984, .930, .825, .660, .465, .280, .125, 0])


def rim(a):
    c = np.cos(a)
    return M.RIM_Y - .006 * np.sin(a) ** 2 + RIM_FRONT * np.maximum(c, 0) ** 3 + RIM_BACK * np.maximum(-c, 0) ** 2


def dome(a, r):
    """The carapace's height over the plan."""
    c = np.cos(a)
    b, f = np.maximum(-c, 0) ** 1.5, np.maximum(c, 0) ** 1.5
    h = _SIDE(r) * (1 - b - f) + _BACK(r) * b + _FRONT(r) * f
    x, z = plan(a, r)
    keel = .005 * np.exp(-(x / .045) ** 2) * np.exp(-((z + .02) / .24) ** 2)                 # the low keel on the second and third middle plates
    return rim(a) + (M.RIM_Y + M.DOME - rim(a)) * h + keel - .004


# ---------------------------------------------------------------------------------------------------------------- pieces of mesh

CELL = {"top": (0.0, 0.0), "under": (.5, 0.0), "skin": (0.0, .5), "head": (.5, .5)}        # the sheet: four maps, each half as wide
NECK_AT_, FORE_AT, HIND_AT, SOCK_AT, TAIL_AT, CLAW_AT = (0, 0, .5, .5), (.5, 0, 1, .5), (0, .5, .5, 1), (.5, .5, 1, .8), (.5, .8, .75, 1), (.75, .8, 1, 1)      # within "skin"
HEAD_AT_, EYE_AT, NOSE_AT = (0, 0, 1, .8), (0, .8, .2, 1), (.25, .8, .45, 1)                                             # within "head"
PLAN_W, PLAN_L = .84, 1.08                              # what a plan map covers
GUT = .006                                              # texture kept clear of a map's edge, as a share of it


def sheet(cell, box, u, v):
    (cx, cy), (x0, y0, x1, y1) = CELL[cell], box
    u, v = x0 + (x1 - x0) * (GUT + (1 - 2 * GUT) * u), y0 + (y1 - y0) * (GUT + (1 - 2 * GUT) * v)
    return np.stack([cx + u / 2, cy + v / 2], -1)


def plan_uv(cell, x, z, warp=True):
    if warp:
        a, r = polar(x, z)
        q = np.where(r > 1e-6, out_to_map(r) / np.maximum(r, 1e-6), 1 + WARP)
        x, z = C0[0] + (x - C0[0]) * q, C0[1] + (z - C0[1]) * q
    return sheet(cell, (0, 0, 1, 1), x / PLAN_W + .5, z / PLAN_L + .5)


def quads(rows, cols, flip=False):
    """The faces of a grid of rows x cols points."""
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
    a, b, c, d = i * cols + j, i * cols + j + 1, (i + 1) * cols + j, (i + 1) * cols + j + 1
    f = np.concatenate([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3)])
    return f[:, ::-1] if flip else f


class Parts:
    def __init__(self):
        self.p, self.f, self.uv, self.kind, self.leg, self.name, self.n = [], [], [], [], [], [], 0
        self.anchor, self.stay = [], []

    def add(self, name, p, f, uv, kind, leg=0, anchor=None, stay=None):
        p = np.asarray(p, float).reshape(-1, 3)
        self.anchor.append(np.zeros_like(p) if anchor is None else np.asarray(anchor, float).reshape(-1, 3))
        self.stay.append(np.zeros(len(p)) if stay is None else np.asarray(stay, float).ravel())
        self.p.append(p)
        self.f.append(np.asarray(f) + self.n)
        self.uv.append(np.asarray(uv, float).reshape(-1, 2))
        self.kind.append(np.full(len(p), kind))
        self.leg.append(np.full(len(p), leg))
        self.name.append((name, self.n, self.n + len(p), len(f)))
        self.n += len(p)


def _shell(S, na=128, nr=30):
    a = np.linspace(-np.pi, np.pi, na + 1)
    r = np.concatenate([np.linspace(0, .84, nr - 10, endpoint=False), np.linspace(.84, 1, 11)])
    A, Rr = np.meshgrid(a, r)
    x, z = plan(A, Rr)
    # the back edge is a little scalloped, one shallow lobe a plate
    y = dome(A, np.minimum(Rr, 1))
    top = np.stack([x, y, z], -1)
    S.add("carapace", top, quads(len(r), na + 1, True), plan_uv("top", x, z), SHELL)
    # round the edge and under the rim's plates: into the hollow at front and back, down to the plastron at the bridge
    x1, z1 = plan(a, 1.0)
    b = np.exp(-((z1 + .075) / .205) ** 6)                               # the bridge: z -.27 to .12
    rows, uvs = [], []
    y0 = rim(a) - .004
    for rr, hollow, bridge in ((1.0, 0, 0), (1.004, -.004, -.004), (1.003, -.009, -.009), (.992, -.013, -.013), (.965, -.014, -.016), (.92, -.013, -.022), (.87, -.010, -.032), (.82, -.004, -.045),
                               (.77, .016, -.058), (.72, .045, -.068), (.65, .080, -.076), (.55, .10, -.081), (.44, .11, -.083)):
        px, pz = plan(a, rr)
        rows.append(np.stack([px, y0 + hollow * (1 - b) + (bridge * (y0 - (FLOOR + .012)) / .083 if bridge < -.013 else bridge) * b, pz], -1))
        uvs.append(plan_uv("under", px, pz))
    S.add("under", np.stack(rows), quads(len(rows), na + 1, True), np.stack(uvs), SHELL)


# the plastron from below (turtle_023): half its width at each station from its front edge to the tips behind, and the notch over the tail
_PLA = np.array([(-.452, 0), (-.448, .050), (-.430, .098), (-.39, .138), (-.33, .160), (-.26, .170), (-.20, .185), (.02, .185), (.09, .168), (.17, .160), (.25, .146), (.31, .122), (.345, .098), (.365, .070), (.368, .052)])
NOTCH = (.022, .285)                                    # the notch's inner end: half its width, where


def plastron_line(n=260):
    z, w = _PLA[:, 0], _PLA[:, 1]
    k = np.concatenate([[0], np.cumsum(np.hypot(np.diff(z), np.diff(w)))])
    g = np.linspace(0, k[-1], n // 2 - 14)
    right = np.stack([PchipInterpolator(k, w)(g), PchipInterpolator(k, z)(g)], 1)
    q = np.linspace(0, 1, 14, endpoint=False)[1:]
    notch = np.stack([.052 * (1 - q) ** 1.3 + 0 * q, .368 - (.368 - NOTCH[1]) * q ** .8], 1)
    right = np.concatenate([right, notch, [[0, NOTCH[1]]]])
    left = right[-2:0:-1] * (-1, 1)
    p = np.concatenate([right, left])
    return np.concatenate([p, p[:1]])


def _plastron(S):
    e = plastron_line()
    c = np.array([0, -.03])
    rows, uvs = [], []
    lift = lambda z: .014 * np.clip((-z - .30) / .15, 0, 1) ** 2 + .006 * np.clip((z - .15) / .2, 0, 1) ** 2      # noqa: E731
    for k, y in ((.0, 0), (.25, 0), (.5, 0), (.7, 0), (.85, 0), (.94, .0005), (.98, .003), (.997, .007), (1.0, .012), (.99, .018), (.95, .021), (.8, .022), (.4, .022)):
        p = c + (e - c) * k
        dish = .004 * (1 - k ** 2)
        rows.append(np.stack([p[:, 0], FLOOR + y + lift(p[:, 1]) + (dish if y < .012 else 0), p[:, 1]], -1))
        uvs.append(plan_uv("under", p[:, 0], p[:, 1]))
    S.add("plastron", np.stack(rows), quads(len(rows), len(e)), np.stack(uvs), SHELL)


def _sock(S, nu=48, nv=32):
    """The soft body between the two shells, seen in the openings round the neck, the legs and the tail."""
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, nu + 1), np.linspace(.03, np.pi - .03, nv))
    se = lambda q, n: np.sign(q) * np.abs(q) ** (2 / n)      # noqa: E731
    ring = np.sin(v) ** .22
    below = np.sin(u) < 0                                                  # flat underneath and square at its corners: it lies on the lower shell and closes the gap
    z = -np.cos(v) * .425 - .006
    p = np.stack([.272 * ring * se(np.cos(u), 2.7), -.056 + np.where(below, .066 * se(np.sin(u), 5.0), .070 * se(np.sin(u), 2.7)) * ring, z], -1)
    S.add("body", p, quads(nv, nu + 1, True), sheet("skin", SOCK_AT, u / (2 * np.pi), v / np.pi), SHELL)


def _in_body(p):
    """Below 0: inside the soft body between the shells."""
    x, y, c = p[..., 0], p[..., 1] + .056, np.clip((p[..., 2] + .006) / .425, -1, 1)
    n = np.where(y < 0, 5.0, 2.7)
    k = (np.abs(x / .272) ** 2.7 + np.abs(y / np.where(y < 0, .066, .070)) ** 2.7) ** (1 / 2.7) * (y >= 0) + (np.abs(x / .272) ** n + np.abs(y / .066) ** n) ** (1 / n) * (y < 0)
    return k - np.maximum(1 - c * c, 0) ** .11


def _on_body(inner, q):
    """Where the lines from `inner` through the points q come out of the soft body."""
    lo, hi = np.zeros(len(q)), np.full(len(q), 4.0)
    for _ in range(40):
        m = (lo + hi) / 2
        out = _in_body(inner + (q - inner) * m[:, None]) > 0
        lo, hi = np.where(out, lo, m), np.where(out, m, hi)
    return inner + (q - inner) * lo[:, None]


GAP = (-.120, .034)                                     # between the shells, where a limb comes out: from the lower shell to under the rim


def _socket(j, ph, tab):
    """The ring in the soft body that a leg's skin grows out of, one point for each angle `ph` round the leg."""
    side, fore = M.SIDE[j], j < 2
    root = TT.ROOT[j]
    e = _unit(np.array([side * .72, -.30, -.60 if fore else .62]))                              # a leg's middle way out
    w = _unit(np.cross(e, _unit(np.array([0, -.6, .8 if fore else .5]))))
    b = np.cross(w, e)
    at = _on_body(root, (root + e * .1)[None])[0]
    lat, th = (float(np.interp(.4, tab[:, 0], tab[:, k])) for k in (1, 2))
    q = at + 1.42 * lat * side * np.cos(ph)[:, None] * w + 1.30 * th * np.sin(ph)[:, None] * b
    q = _on_body(root, q)
    q[:, 1] = np.clip(q[:, 1], *GAP)
    return q


def _tail(S, nu=16, nv=14):
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, nu + 1), np.linspace(0, 1, nv))
    r = .040 * (1 - v) ** .75 + .002
    p = np.stack([r * np.cos(u) * 1.1, -.062 - .020 * v - .020 * v ** 2 + r * np.sin(u), .36 + .165 * v], -1)
    S.add("tail", p, quads(nv, nu + 1), sheet("skin", TAIL_AT, u / (2 * np.pi), v), SHELL)


# a leg: along, half its width across (lat), half its thickness (towards the palm)
# v2 (27 Dec): the forearm a broad flat paddle nearly as wide as the head at the wrist, the thigh fleshy, the shank flat (iJ6XFNv29n4, wVoaepcY0iE); (along, half wide, half thick)
_FORE = np.array([(0, .086, .070), (.35, .080, .064), (.80, .066, .052), (1.0, .064, .046), (1.25, .068, .036), (1.6, .067, .030), (1.88, .062, .026), (2.0, .058, .023)])
_HIND = np.array([(0, .112, .086), (.35, .102, .080), (.80, .082, .066), (1.0, .076, .058), (1.3, .070, .044), (1.65, .066, .037), (1.9, .064, .031), (2.0, .064, .028)])
FOOT = {0: dict(length=TT.FOOT_LONG[0], web=.074, fan=.080, toes=np.array([-.80, -.42, 0.0, .42, .80]), bump=.028, claw=(.034, .0105)),
        2: dict(length=TT.FOOT_LONG[2], web=.104, fan=.112, toes=np.array([-.72, -.26, .22, .66]), bump=.030, claw=(.032, .0110))}
ROLL = .028                                             # v2: the loose skin's folds round the upper limb (was .085: a corrugated hose)


def _leg(S, j, nu=24):
    hind = j >= 2
    tab, ft = (_HIND if hind else _FORE), FOOT[2 if hind else 0]
    side = M.SIDE[j]
    SLEEVE, ROWS = .72, 22                                                 # the skin is loose from the body to this far down the upper arm
    t = np.linspace(0, 1, ROWS)
    s = np.concatenate([.10 + (SLEEVE - .10) * t, np.linspace(.78, 1.22, 12), np.linspace(1.3, 1.8, 11), np.linspace(1.86, 2.0, 5)])
    ph = np.linspace(0, 2 * np.pi, nu + 1)
    c, d = np.cos(ph), np.sin(ph)                                          # c towards the lateral edge, d towards the palm
    lat, th = (PchipInterpolator(tab[:, 0], tab[:, k])(s)[:, None] for k in (1, 2))
    thin = lat[-1, 0], th[-1, 0]
    swell = 1 + .10 * np.exp(-((s - 1.32) / .16) ** 2)[:, None] * np.maximum(-d, 0) + (.16 * np.exp(-((s - 1.0) / .10) ** 2)[:, None] * np.maximum(-d, 0))      # the forearm, the point of the elbow
    # the sleeve: rolls of loose skin round the limb, wider towards the body it grows out of
    k = np.concatenate([t, np.ones(len(s) - ROWS)])[:, None]
    roll = ROLL * np.sin(2 * np.pi * (3.4 * k ** 1.2 + .10 * np.sin(2 * ph + 1) + .06 * np.sin(3 * ph + j))) * np.sin(np.pi * np.minimum(k, 1)) ** .8 * (.7 + .3 * np.sin(ph + 2 * j))
    swell = (swell + roll) * (1 + .18 * (1 - k) ** 2)
    lat = lat * (1 + roll) * (1 + .22 * (1 - k) ** 2)
    ring = _socket(j, ph, tab)
    stay = (1 - k * k * (3 - 2 * k)) ** 1.15
    # its first rows run along the body's own surface, sinking a little into it: no edge shows
    dip = -.010 * np.clip(1 - 7 * k, -.4, 1)
    out = _unit(ring - ring.mean(0) + 1e-9)
    anchor = ring[None] + dip[..., None] * _unit(np.array([side * .72, -.30, .62 if hind else -.60])) - out[None] * (.030 * np.minimum(k * 3, 1))[..., None]
    rows = [np.stack([np.repeat(s[:, None], nu + 1, 1), lat * c, th * d * swell], -1)]
    # the foot: from the ankle to the toes' tips, a fan with the toes standing out of the web, each tip a little beyond it
    v = np.linspace(0, 1, 17)[1:]
    toes, L_ = ft["toes"], ft["length"]
    bump = lambda q, w: np.exp(-((q[..., None] - toes) / w) ** 2).max(-1)      # noqa: E731
    reach = L_ * (1 - .20 * np.abs(c) ** 2.2) + ft["bump"] * (bump(c, .13) - .45)
    foot = []
    for q in v:
        w = thin[0] + (ft["web"] - thin[0]) * np.sin(np.pi / 2 * min(q / .8, 1)) ** 1.2
        t = (thin[1] * (1 - q) ** 1.1 + .0135 * q ** .5 * (1 - q) ** .10 * (1 - .15 * q)) * (1 - (1 - .34 - .98 * bump(c, .13)) * min(q * 1.6, 1))
        t = t * (1 if q < .97 else .45)
        foot.append(np.stack([2 + q * reach, w * c, t * np.sign(d) * np.abs(d) ** .8], -1))
    rows.append(np.stack(foot))
    mid = np.stack([2 + reach * 1.004, ft["web"] * c * .97, 0 * c], -1)[None]
    P = np.concatenate(rows + [mid])
    V = np.concatenate([s / 2 * .66, .66 + .34 * np.concatenate([v, [1]])])
    uv = sheet("skin", HIND_AT if hind else FORE_AT, np.repeat(ph[None] / (2 * np.pi), len(P), 0), np.repeat(V[:, None], nu + 1, 1))
    P[..., 1] *= side                                                      # `lat` grows towards the same edge (the little toe's) on both sides
    more = len(P) - len(s)
    S.add("leg%d" % j, P, quads(len(P), nu + 1, side < 0), uv, LEG, j, np.concatenate([anchor, np.zeros((more, nu + 1, 3))]), np.concatenate([np.repeat(stay, nu + 1, 1), np.zeros((more, nu + 1))]))
    for q in toes:                                                         # the claws
        long, fat = ft["claw"]
        a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 9), np.linspace(0, 1, 7))
        r = fat * (1 - b) ** .7 + .0004
        base = L_ * (1 - .20 * abs(q) ** 2.2) + ft["bump"] * .55 - .012
        p = np.stack([2 + base + b * long, (ft["web"] * q * (1 + .10 * b) + r * np.cos(a) * .8) * side, r * np.sin(a) * 1.15 + .002 + .012 * b ** 2], -1)
        S.add("claw%d" % j, p, quads(7, 9, side > 0), sheet("skin", CLAW_AT, a / (2 * np.pi), b), LEG, j)


_NECK = np.array([(0, .165, .078), (.18, .135, .074), (.40, .092, .071), (.62, .070, .064), (.85, .056, .053), (1.0, .046, .044)])


def _neck(S, nu=40, nv=32):
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, nu + 1), np.linspace(0, 1, nv))
    w, h = (PchipInterpolator(_NECK[:, 0], _NECK[:, k])(v) for k in (1, 2))
    c, s = np.sin(u), -np.cos(u)                                           # the seam runs along the throat
    # its first part is a loose collar that grows out of the body's front between the shells
    k = np.clip(v / .46, 0, 1)
    roll = 1 + .075 * np.sin(2 * np.pi * (2.6 * k + .10 * np.sin(2 * u) + .05 * np.sin(5 * u))) * np.sin(np.pi * k)
    stay = (1 - k * k * (3 - 2 * k)) ** 1.1
    x, y = .205 * c, -.048 + np.where(s > 0, .074, .068) * s
    ring = _on_body(np.array([0, -.050, -.20]), np.stack([x, y, np.full_like(x, -.40)], -1).reshape(-1, 3)).reshape(*x.shape, 3)
    ring[..., 1] = np.clip(ring[..., 1], *GAP)
    anchor = ring + np.stack([0 * k, 0 * k, .010 * np.clip(1 - 7 * k, -.4, 1)], -1)
    S.add("neck", np.stack([v, w * c * roll, h * s * roll * (1 - .06 * (s > 0))], -1), quads(nv, nu + 1), sheet("skin", NECK_AT_, u / (2 * np.pi), v), NECK, 0, anchor, stay)


# -- the head, in head lengths (M.HEAD shell lengths): u 0 its back .. 1 the snout, y up from the mouth's corner's level, x half its width.
# From turtle_inat_010 (the side, 690 px a head), turtle_inat_043 (above), turtle_008 (in front)
_HU = np.array([-.10, .04, .16, .30, .42, .54, .64, .72, .79, .86, .92, .965, .99, 1.0])
_HTOP = np.array([.105, .185, .215, .225, .228, .236, .258, .262, .240, .212, .196, .186, .160, .110])
_HLOW = np.array([-.175, -.255, -.283, -.272, -.250, -.236, -.222, -.205, -.180, -.142, -.090, -.040, .000, .040])
_HWID = np.array([.215, .312, .340, .335, .318, .296, .276, .258, .232, .196, .154, .112, .076, .036])
EYE = np.array([.690, .150])                                               # (u, y)
NOSE = (.052, .038, .136, .088)                                            # half its width and height, how high, how far out from u .930
EAR = np.array([.175, -.035, .108, .088])                                  # (u, y, half its length, half its height)
_h = {k: PchipInterpolator(_HU, v) for k, v in (("top", _HTOP), ("low", _HLOW), ("wid", _HWID))}
MOUTH = PchipInterpolator([.0, .20, .36, .50, .58, .66, .78, .90, .965, 1.0], [-.155, -.140, -.105, -.056, -.084, -.090, -.066, -.022, .012, .020])


def head_plain(u, ph):
    """The head before its features: (x, y) at `u` along it and `ph` round it (0 the throat, pi the crown)."""
    top, low, wid = (_h[k](u) for k in ("top", "low", "wid"))
    c, s = np.sin(ph), -np.cos(ph)
    yc = low + (top - low) * .50
    n_up, n_dn = 2.55, 2.25
    e = np.where(s > 0, 2 / n_up, 2 / n_dn)
    x = wid * np.sign(c) * np.abs(c) ** (2 / 2.5)
    y = yc + np.where(s > 0, top - yc, yc - low) * np.sign(s) * np.abs(s) ** e
    x = x * (1 - .20 * np.clip((yc - y) / np.maximum(yc - low, 1e-6), 0, 1) ** 1.5)                 # narrower towards the throat
    x = x * (1 - .16 * np.clip((y - yc) / np.maximum(top - yc, 1e-6), 0, 1) ** 2 * np.clip((u - .4) / .2, 0, 1))
    return x, y


def head_features(u, x, y):
    """How far the skin stands out from that (head lengths)."""
    side = np.abs(x)
    d = np.hypot(u - EYE[0], (y - EYE[1]) * 1.02)
    flank = np.clip(side / np.maximum(_h["wid"](u), 1e-6) * 1.6 - .5, 0, 1)
    out = flank * (.030 * np.exp(-(d / .085) ** 2) - .040 * np.exp(-(d / .058) ** 4) + .015 * np.exp(-((d - .076) / .014) ** 2))
    e = np.hypot((u - EAR[0]) / EAR[2], (y - EAR[1]) / EAR[3])
    out += flank * (.010 * np.clip(1 - e * e, 0, 1) - .015 * np.exp(-((e - 1.02) / .10) ** 2) + .008 * np.exp(-((e - 1.24) / .11) ** 2))      # the drum: a low dome in a groove, skin raised round it
    g = np.clip((u - .47) / .04, 0, 1)
    out += -.011 * np.exp(-((y - MOUTH(u)) / .009) ** 2) * g + .006 * np.exp(-((y - MOUTH(u) - .035) / .025) ** 2) * g
    out += -.012 * np.exp(-(x / .026) ** 2) * (y > .1) * np.exp(-((u - .78) / .10) ** 2)              # the furrow between the eyes
    out += -.016 * np.exp(-((u - .47) / .040) ** 2) * np.clip((y + .02) / -.1, 0, 1) + .012 * np.exp(-((u - .60) / .07) ** 2 - ((y + .15) / .06) ** 2)                    # the jaw's back edge
    out += .006 * np.exp(-(((u - .962) / .032) ** 2 + ((y - .125) / .042) ** 2)) * (side < .12)        # the snout's little tube
    out += .010 * np.clip(np.abs(y - .12) < .04, 0, 1) * 0
    return out


def _head(S, nu=128, nv=64):
    q = np.linspace(0, 1, nv)
    u1 = -.10 + 1.10 * (1 - (1 - q) ** 1.45)
    u, ph = np.meshgrid(u1, np.linspace(0, 2 * np.pi, nu + 1), indexing="ij")
    x, y = head_plain(u, ph)
    f = head_features(u, x, y)
    top, low, wid = (_h[k](u) for k in ("top", "low", "wid"))
    nx, ny = x / np.maximum(wid, 1e-6) ** 2, (y - (top + low) / 2) / np.maximum((top - low) / 2, 1e-6) ** 2
    m = np.maximum(np.hypot(nx, ny), 1e-6)
    x, y = x + f * nx / m, y + f * ny / m
    P = np.stack([x, y, u], -1)
    tip = np.repeat([[[0, .075, 1.004]]], nu + 1, 1)
    P = np.concatenate([P, tip])
    v = np.concatenate([(u1 + .10) / 1.10, [1.0]])
    S.add("head", _to_neck(P), quads(nv + 1, nu + 1), sheet("head", HEAD_AT_, np.repeat(ph[:1] / (2 * np.pi), nv + 1, 0), np.repeat(v[:, None], nu + 1, 1)), HEAD)
    for s in (-1, 1):                                                       # the eyeballs: a pole looks outward, a little up and forward
        x0, y0 = _side_at(EYE[0], EYE[1])
        out = np.array([s * .90, .22, .20])
        out /= np.linalg.norm(out)
        r = .064
        c = np.array([s * (x0 - .043), EYE[1] - .003, EYE[0]])
        a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 25), np.linspace(0, 1.75, 14))
        ax = np.cross((0, 1, 0), out)
        ax /= np.linalg.norm(ax)
        ay = np.cross(out, ax)
        p = c + r * (np.cos(b)[..., None] * out + np.sin(b)[..., None] * (np.cos(a)[..., None] * ax + np.sin(a)[..., None] * ay))
        k = np.clip(b / 1.75, 0, 1) * .49
        S.add("eye", _to_neck(p), quads(14, 25, True), sheet("head", EYE_AT, .5 + k * np.cos(a), .5 - k * np.sin(a)), HEAD)
    # the nose: a short double-barrelled tube out of the snout's top (turtle_008)
    q = np.concatenate([np.linspace(0, .75, 6), np.linspace(.80, 1.0, 5)])                          # along the tube, round its lip
    a = np.linspace(0, 2 * np.pi, 41)
    rows, uvs = [], []
    ring = lambda a, w, h: (w * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .82, h * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .9)      # noqa: E731
    for t in q:
        x, y = ring(a, *np.array(NOSE[:2]) * (1.95 - .95 * min(t / .8, 1) ** .55) * (1 - .16 * max(t - .75, 0) ** 1.0 * 4 * .5))
        rows.append(np.stack([x, NOSE[2] + y - .010 * (1 - t), .930 + NOSE[3] * np.sin(min(t, .97) * np.pi / 2) + 0 * a], -1))
        uvs.append(np.stack([.5 + x / (NOSE[0] * 3), .5 - y / (NOSE[1] * 3)], -1))
    for g in np.linspace(.86, 0, 15)[1:]:                                    # the front, with the two nostrils sunk in it
        x, y = ring(a, *np.array(NOSE[:2]) * .92 * g)
        hole = np.exp(-(((np.abs(x) - .0275) / .0165) ** 2 + (y / .0205) ** 2) ** 2)
        rows.append(np.stack([x, NOSE[2] + y, .930 + NOSE[3] * 1.0 - .040 * hole + 0 * a], -1))
        uvs.append(np.stack([.5 + x / (NOSE[0] * 3), .5 - y / (NOSE[1] * 3)], -1))
    uvs = np.stack(uvs)
    S.add("nose", _to_neck(np.stack(rows)), quads(len(rows), 41), sheet("head", NOSE_AT, uvs[..., 0], uvs[..., 1]), HEAD)
    for s in (-1, 1):                                                       # two barbels under the chin
        a, b = np.meshgrid(np.linspace(0, 2 * np.pi, 9), np.linspace(0, 1, 5))
        r = .015 * np.sqrt(np.maximum(1 - b ** 2, .02))
        p = np.stack([s * .035 + r * np.cos(a), -.200 - .026 * b, .735 + r * np.sin(a)], -1)
        S.add("barbel", _to_neck(p), quads(5, 9), sheet("head", HEAD_AT_, .02 + 0 * a, .70 + 0 * a), HEAD)


def _side_at(u, y):
    ph = np.linspace(np.pi / 2 * .4, np.pi * .98, 400)
    x, yy = head_plain(np.full_like(ph, u), ph)
    k = np.argsort(yy)
    return float(np.interp(y, yy[k], x[k])), y


BIG = 1.12                                               # a head is a fifth of the shell (turtle_inat_021), a little more than the motion's
BACK = .035                                             # the head's back lies this far behind the neck's end (shell lengths)


def _to_neck(p):
    """Head lengths (x, y, u) -> right, up and forward of the neck's end, shell lengths."""
    return np.stack([p[..., 0] * M.HEAD * BIG, (p[..., 1] + .025) * M.HEAD * BIG, p[..., 2] * M.HEAD * BIG - BACK], -1)


@functools.lru_cache
def build():
    """The whole turtle at rest-of-nothing: every point in its own part's coordinates. -> dict of arrays.
    About 57k faces since 25 Dec (93k before): the parts' rows and rings were cut where they were finer than the window's own pixels (the carapace's dome is
    smooth, its plates are in the map; the head keeps 128 round it for the mouth's line). Six turtles drew 4 ms a window of lamp shadows on the P4000
    (wip/terrarium/engine.md, "Cost")."""
    S = Parts()
    _shell(S)
    _plastron(S)
    _sock(S)
    _tail(S)
    for j in range(4):
        _leg(S, j)
    _neck(S)
    _head(S)
    m = {"p": np.concatenate(S.p), "faces": np.concatenate(S.f), "uv": np.concatenate(S.uv), "kind": np.concatenate(S.kind), "leg": np.concatenate(S.leg),
         "anchor": np.concatenate(S.anchor), "stay": np.concatenate(S.stay), "names": S.name}
    P = pose(m, **stance(**REST))                                 # turn every part's faces outward: a closed part has a positive volume
    k = 0
    for name, _a, _b, nf in S.name:
        f = m["faces"][k:k + nf]
        c = P[f].mean((0, 1))
        A, B, D = (P[f[:, i]] - c for i in range(3))
        if name not in ("under",) and (np.einsum("ij,ij->i", A, np.cross(B, D))).sum() < 0:
            m["faces"][k:k + nf] = f[:, ::-1]
        k += nf
    return m


# ---------------------------------------------------------------------------------------------------------------- the pose

def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _bent(s, p0, p1, p2, p3, foot, d1=.22, d2=.13):
    """A leg's middle line at `s` (0 hip, 1 knee, 2 ankle, then shell lengths along the foot), its two corners rounded. -> (points, directions)"""
    e1, e2, e3 = p1 - p0, p2 - p1, p3 - p2
    s = s[:, None]
    at = np.where(s < 1, p0 + e1 * s, np.where(s < 2, p1 + e2 * (s - 1), p2 + e3 / foot * (s - 2)))
    t = np.where(s < 1, _unit(e1), np.where(s < 2, _unit(e2), _unit(e3)))
    for c, a, b, d, db in ((1.0, e1, e2, d1, d1), (2.0, e2, e3, d2, d2 * .22)):               # round each corner with a parabola between a little before and a little after
        k = (s > c - d) & (s < c + db)
        q = np.clip((s - (c - d)) / (d + db), 0, 1)
        q = np.where(s < c, .5 * (s - (c - d)) / d, .5 + .5 * (s - c) / db)
        corner = p1 if c == 1.0 else p2
        A = corner - a * d
        B = corner + (b * db if c == 1.0 else e3 / foot * db)
        at = np.where(k, (1 - q) ** 2 * A + 2 * q * (1 - q) * corner + q * q * B, at)
        t = np.where(k, _unit((1 - q) * (corner - A) + q * (B - corner)), t)
    return at, t


def stance(foot, az, spread, held, out, look, up=(0.0, 1.0, 0.0), stands=None):
    """What `pose` takes, from the motion model's own words: foot 4 x 3 (shell lengths), az and spread, held (0 free .. 1 on a hold), and the way out of
    what each foot stands on (left out: straight up)."""
    up = _unit(np.asarray(up, float))
    a, t, p = np.empty((4, 3)), np.empty((4, 3)), np.empty((4, 3))
    for j in range(4):
        n = up if stands is None else _unit(np.asarray(stands[j], float))
        TT._ways(j, 1.0, np.array(foot[j], float), float(az[j]), float(held[j]), np.array(n), np.array(up), a[j], t[j], p[j])
    return dict(ankle=a, toe=t, palm=p, spread=spread, out=out, look=look, up=up)


PLAN = (.42, .52)                                       # the shell's plan, as an ellipse: half wide, half long (shell lengths). An elbow inside it is under the shell


POLE = (.90, .50, .30)                                  # v2: where an elbow points: out to the side, up, and back (a knee: forward). A turtle's limbs sprawl: upper arm and thigh
                                                        # out sideways, forearm and shank down to the ground or out along the stroke (iJ6XFNv29n4, wVoaepcY0iE)


def elbow(j, hip, f):
    """Leg j's elbow (or knee) from its shoulder (or hip joint) `hip` and its wrist (ankle) `f`, shell lengths: two bones of their own lengths (TT.BONE), the
    joint toward POLE. Only if the world puts the wrist further than the bones reach (it keeps it to TT.ARM_REACH) do the bones lengthen, never shorten.
    One that would stand above its root while under the shell is bent lower, the pole turned down about the line from root to ankle in steps, until it is not:
    a turtle's elbow goes out and down, never up into its shell (mend, 25 Dec). The shader (terrarium_turtle.hlsl) does exactly this."""
    fore, side = j < 2, M.SIDE[j]
    l1, l2 = TT.BONE[j]
    d = f - hip
    far = np.linalg.norm(d)
    k = max(far / (.995 * (l1 + l2)), 1.0)
    l1, l2 = l1 * k, l2 * k
    fc = max(far, abs(l1 - l2) + 1e-3)
    x = (l1 * l1 - l2 * l2 + fc * fc) / (2 * fc)
    bend = np.sqrt(max(l1 * l1 - x * x, 0.0))
    u = d / max(far, 1e-9)
    pole = np.array([side * POLE[0], POLE[1], POLE[2] if fore else -POLE[2]])
    pole = _unit(pole - (pole @ u) * u)
    down = np.array([side * .5, -1.0, 0.0])
    down = _unit(down - (down @ u) * u)
    for k in (0.0, .25, .5, .75, 1.0):
        q = _unit(pole * (1 - k) + down * k)
        knee = hip + u * x + q * bend
        if knee[1] <= hip[1] or (knee[0] / PLAN[0]) ** 2 + (knee[2] / PLAN[1]) ** 2 >= 1:
            break
    return knee


def pose(m, ankle, toe, palm, spread, out, look, up=(0.0, 1.0, 0.0)):
    """Every point in the body's frame, shell lengths. ankle, toe, palm: 4 x 3 (the ankles in shell lengths: divide the world's by L; the ways the toes point
    and the sole faces); spread: 4; out, look: the neck; up: which way is up, in the body's frame."""
    P = m["p"].copy()
    up = _unit(np.asarray(up, float))
    for j in range(4):
        k = np.flatnonzero((m["kind"] == LEG) & (m["leg"] == j))
        fore, side = j < 2, M.SIDE[j]
        ft = FOOT[0 if fore else 2]
        p = m["p"][k]
        hip = TT.ROOT[j]
        f, t0, face = np.asarray(ankle[j], float), _unit(np.asarray(toe[j], float)), _unit(np.asarray(palm[j], float))
        knee = elbow(j, hip, f)
        at, t = _bent(p[:, 0], hip, knee, f, f + t0 * ft["length"], ft["length"])
        s = p[:, :1]
        w0 = np.cross(_unit(knee - hip), _unit(np.array([0, -.6, .8 if fore else .5])))
        w1 = np.cross(t0, face)
        g = np.clip((s - .5) / 1.3, 0, 1)
        g = g * g * (3 - 2 * g)
        w = w0 * (1 - g) + w1 * g
        w = _unit(w - (w * t).sum(1, keepdims=True) * t)
        b = np.cross(w, t)
        fan = 1 + (.68 + .34 * spread[j] - 1) * np.clip((s - 2) / .04, 0, 1)
        P[k] = at + w * p[:, 1:2] * fan + b * p[:, 2:3]
    # the neck: the same line as terrarium_motion.mesh
    look = np.asarray(look, float)
    nd = np.array([np.sin(look[0]) * np.cos(look[1]), np.sin(look[1]), -np.cos(look[0]) * np.cos(look[1])])
    base = M.NECK_AT + np.array([0, .005, .07])
    reach = .05 + out * M.NECK
    p1 = base + np.array([0, 0, -1.0]) * (.07 + reach * .15)
    p3 = p1 + (nd * .8 + np.array([0, 0, -.2])) * reach * .70
    hd = _unit(nd - .75 * (nd @ up) * up)
    p4 = p3 + (.6 * hd + .4 * nd) * .06
    b0 = np.array([0, -.048, -.31])
    span = np.linalg.norm(p4 - b0)
    c1, c2 = b0 + np.array([0, .0, -1.0]) * span * .50, p4 - hd * span * .33
    side = _unit(np.cross(hd, up))
    crown = np.cross(side, hd)
    k = np.flatnonzero(m["kind"] == NECK)
    s, a, b = m["p"][k].T[:, :, None]
    at = (1 - s) ** 3 * b0 + 3 * s * (1 - s) ** 2 * c1 + 3 * s ** 2 * (1 - s) * c2 + s ** 3 * p4
    t = _unit((1 - s) ** 2 * (c1 - b0) + 2 * s * (1 - s) * (c2 - c1) + s ** 2 * (p4 - c2))
    w = np.array([1.0, 0, 0]) * (1 - s) + side * s
    w = _unit(w - (w * t).sum(1, keepdims=True) * t)
    P[k] = at + w * a + np.cross(w, t) * b
    k = np.flatnonzero(m["kind"] == HEAD)
    P[k] = p4 + m["p"][k] @ np.stack([side, crown, hd])
    k = np.flatnonzero(m["stay"])
    q = m["stay"][k, None]
    P[k] = P[k] * (1 - q) + m["anchor"][k] * q              # the loose skin at the neck's and the legs' roots
    return P


def _stand(x_f=.40, z_f=-.42, x_h=.40, z_h=.36, y=-.185):
    return np.array([[-x_f, y, z_f], [x_f, y, z_f], [-x_h, y, z_h], [x_h, y, z_h]])


REST = dict(foot=_stand(), az=np.full(4, np.pi / 2), spread=np.full(4, .9), held=np.ones(4), out=.9, look=(0.0, .25))      # standing, the neck out
SWIM = dict(foot=M.HIP + .72 * np.array([[-.27, -.10, -.12], [.27, -.12, .10], [-.26, -.12, .20], [.22, -.10, .30]]), az=np.radians([70, 110, 120, 150]), spread=np.array([.9, 1, 1, .8]),
            held=np.zeros(4), out=.7, look=(0.15, .05))


def of_trace(d, f, i):
    """The pose of turtle `i` at frame `f` of a run kept by terrarium_motion, and where it stands: (pose's numbers, X, R, L)."""
    L = float(d["L"][i])
    held = np.array([0, .45, 1.0])[np.asarray(d["leg"][f, i], int)]
    return dict(foot=d["foot"][f, i] / L, az=d["az"][f, i], spread=d["spread"][f, i], held=held, out=float(d["out"][f, i]), look=d["look"][f, i], up=d["R"][f, i][1]), d["X"][f, i], d["R"][f, i], L


def shader_numbers() -> dict:
    """The numbers terrarium_turtle.hlsl is filled in with (@NAME@): the joints, and the rest pose the mesh was made in (its POSITION), so that the shader
    can turn each normal from the rest frame to the posed one. The export writes them into the import rows; the move check reads them here."""
    r = stance(**REST)
    root = TT.ROOT - TT.HIP
    out = {"FOOT_F": float(TT.FOOT_LONG[0]), "FOOT_H": float(TT.FOOT_LONG[2]), "BONE_F": tuple(float(v) for v in TT.BONE[0]), "BONE_H": tuple(float(v) for v in TT.BONE[2]),
           "ROOT_IN": float(-root[1, 0]), "ROOT_Z": float(root[0, 2]), "POLE_X": POLE[0], "POLE_Y": POLE[1], "POLE_Z": POLE[2],
           "PLAN_X": PLAN[0], "PLAN_Z": PLAN[1], "NECK_Y": float(M.NECK_AT[1]), "NECK_Z": float(M.NECK_AT[2]), "NECK": float(M.NECK),
           "REST_OUT": float(r["out"]), "REST_LOOK": tuple(float(v) for v in r["look"]), "RS": tuple(float(v) for v in r["spread"])}
    for j in range(4):
        out[f"RA{j}"], out[f"RT{j}"], out[f"RP{j}"] = (tuple(float(v) for v in r[k][j]) for k in ("ankle", "toe", "palm"))
    return out


def of_world(turtles, i):
    """The pose of turtle `i` of a world as it is now, for `pose`; with where it stands: (numbers, X, R, L)."""
    f, L, R = turtles.frame(), float(turtles.L[i]), turtles.swim.R[i]
    return dict(ankle=f["ankle"][i] / L, toe=f["toe"][i], palm=f["palm"][i], spread=f["spread"][i], out=float(f["out"][i]), look=f["look"][i], up=R[1]), turtles.swim.X[i], R, L


def of_record(x, spread, R, L):
    """The same from what a world sends (terrarium.py's header): x the numbers beyond the record."""
    foot = x[3:15].reshape(4, 3) * 1.25 * TT.REC_LEG[:, None] + TT.REC_HIP
    return dict(ankle=foot, toe=x[15:27].reshape(4, 3), palm=x[27:39].reshape(4, 3), spread=spread, out=float(x[0]), look=x[1:3] * 1.2, up=R[1])


def hidden(m, P, R=np.eye(3), X=(0, 0, 0), L=1.0, touch=None):
    """How much of each leg, elbow to toes, cannot be seen from anywhere: a share for each of the four that is inside the shell, and one inside what it
    stands on (`touch`: points in its frame -> how deep each is, metres)."""
    out = np.zeros((4, 2))
    for j in range(4):
        k = np.flatnonzero((m["kind"] == LEG) & (m["leg"] == j) & (m["p"][:, 0] > .9))
        p = P[k]
        a, r = polar(p[:, 0], p[:, 2])
        bridge = np.where(r < .80, np.exp(-((p[:, 2] + .075) / .205) ** 6), 0)                 # beside the middle the two shells join; before and behind that the openings are free to see into
        inside = (r < .97) & (p[:, 1] < dome(a, np.minimum(r, 1))) & (p[:, 1] > (rim(a) - .012) * (1 - bridge) + (FLOOR + .01) * bridge) | (_in_body(p) < 0)
        out[j, 0] = inside.mean()
        if touch is not None:
            out[j, 1] = (touch(p * L @ np.asarray(R).T + np.asarray(X)) > .0015).mean()
    return out
