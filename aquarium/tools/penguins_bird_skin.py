"""The Humboldt penguin's maps: colour, relief and wetness of its body, and of its wings, feet, tail and eyes. Drawn, not projected from photographs.

Where every marking runs was measured on "DSC 0672-Humboldt-Pinguin" (Luna Moonshine, CC BY-SA 4.0) straightened along the bird's spine: the numbers in the
curves below are (along, below the spine), in lengths of the bird. The face from "Zoo Antwerpen upper body-8 (2)" (Simon) and "Humboldt Penguin (9217788426)"
(Aurelien Guichard); the breast spots, the band's width and the wing's mottled underside from the London film at 0:50.0 and 0:56.9.

What makes it read as plumage: a penguin's coat is short stiff feathers in rows, laid like shingles with their tips to the tail. Each feather here has one
colour, its own, chosen where it is rooted: so the bands' edges are ragged by whole feathers, as they are in the photographs, and dark feathers show a paler hem.

    body(kind) -> {"colour": 4096 x 2048 x 3 linear, "relief": metres, "wet": roughness 0..1, "air": 0..1 where its coat of air sits}     kinds: "a", "b", "c", "young"
    limbs()    -> the same for the 2048 x 2048 atlas of penguins_bird.ATLAS
"""
from __future__ import annotations

import functools

import numpy as np
from numba import njit
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom

from aquarium.tools import penguins_bird as B
from aquarium.tools import penguins_joints as J

rgb = lambda *v: np.array(v, np.float32)      # one colour, linear (single precision, or the big maps take twice the memory)
LEN = B.LEN
W, H = B.GIRTH
ss = B.ss

DARK, BACK, WHITE = rgb(.0125, .0120, .0125), rgb(.0195, .0170, .0162), rgb(.74, .73, .70)
SKIN, BILL, HORN = rgb(.47, .245, .245), rgb(.012, .012, .0135), rgb(.36, .36, .35)

# the photograph's own edges, below the spine: (along, belly, back)
EDGES = np.array([(.10, .024, -.035), (.12, .036, -.048), (.15, .058, -.060), (.20, .068, -.066), (.25, .078, -.062), (.28, .097, -.063), (.30, .108, -.070), (.33, .117, -.085),
                  (.35, .118, -.095), (.40, .119, -.122), (.45, .121, -.135), (.50, .121, -.146), (.55, .119, -.152), (.60, .116, -.155), (.65, .110, -.150), (.70, .106, -.142),
                  (.75, .099, -.134), (.80, .092, -.120), (.85, .080, -.095), (.90, .064, -.070), (.95, .040, -.045), (1.0, .020, -.025)])
MID, TOP = 9.0, -9.0                          # the belly's middle and the back's
# the black band: round the breast and back along the flank
BAND = [(.297, MID), (.300, .095), (.311, .070), (.324, .035), (.338, .004), (.360, -.004), (.410, -.013), (.460, -.024), (.505, -.034), (.530, -.050), (.552, -.078), (.580, -.098),
        (.605, -.094), (.650, -.056), (.700, -.038), (.750, -.014), (.800, .005), (.850, .028), (.885, .040), (.905, .064), (.870, .066), (.840, .054), (.800, .034), (.750, .016),
        (.700, .007), (.650, .003), (.600, .006), (.550, .010), (.500, .018), (.450, .029), (.405, .038), (.378, .052), (.360, .078), (.352, .100), (.345, MID)]
# the dark back, crown and nape: everything above this line
CROWN = [(.103, TOP), (.105, -.050), (.118, -.0535), (.138, -.0575), (.150, -.0540), (.165, -.0530), (.180, -.0510), (.200, -.0460), (.215, -.0420), (.250, -.0380), (.275, -.040), (.300, -.040),
         (.325, -.029), (.345, -.017), (.362, -.012), (.400, -.034), (.460, -.050), (.500, -.064), (.540, -.080), (.580, -.118), (.605, -.124), (.650, -.102), (.700, -.084), (.750, -.060), (.800, -.042),
         (.850, -.018), (.900, .002), (.930, .014), (.950, .030), (1.02, .030), (1.02, TOP)]
# the black of the face: chin, cheek, round the back of the eye and in a crescent over it (its bare ring is drawn on top)
CHEEK = [(.080, MID), (.080, .000), (.080, -.036), (.100, -.0400), (.118, -.0470), (.130, -.0500), (.142, -.0480), (.152, -.0400), (.163, -.0350), (.172, -.0365), (.184, -.0360), (.196, -.0320), (.210, -.0265), (.230, -.0225),
         (.250, -.0195), (.266, -.012), (.275, .000), (.2765, .013), (.269, .027), (.254, .043), (.237, .053), (.219, .060), (.206, MID)]
# bare skin: over the bill's base, down before the eye, and the patch under the corner of the mouth
BARE = [(.100, MID), (.095, .012), (.103, .002), (.121, -.002), (.133, -.007), (.137, -.018), (.134, -.030), (.125, -.039), (.117, -.047), (.125, -.0540), (.140, -.0560), (.1475, -.0490), (.1490, -.0370),
        (.1530, -.0260), (.1540, -.0120), (.1500, -.001), (.146, .012), (.139, .021), (.126, .027), (.114, .029), (.107, MID)]
YOUNG_BACK = [(.098, -.028), (.112, -.044), (.130, -.034), (.150, -.018), (.185, .004), (.215, .030), (.250, .036), (.280, .030), (.310, .024), (.350, .020), (.400, .012), (.460, .002), (.520, -.012), (.600, -.024),
              (.700, -.022), (.800, .006), (.850, .028), (.890, .044), (.950, .040), (1.02, .030), (1.02, TOP), (.098, TOP)]


def turn(s, v):
    """The angle round the body (0 the belly's middle, pi the back's) of a point the photograph shows `v` below the spine at `s`."""
    if v == MID:
        return 0.0
    if v == TOP:
        return np.pi
    b, t = np.interp(s, EDGES[:, 0], EDGES[:, 1]), np.interp(s, EDGES[:, 0], EDGES[:, 2])
    return float(np.arccos(np.clip(1 - 2 * (b - v) / (b - t), -1, 1)))


@functools.lru_cache(None)
def _scale():
    """For each row of a quarter-size map: s, and metres round and along of one of its points."""
    v = (np.arange(H // 4) + .5) / (H // 4)
    s = B.along_back(v)
    a = np.linspace(-np.pi, np.pi, 257)
    x, y = B.ring(np.repeat(s, 257), np.tile(a, len(s)))
    round_ = np.hypot(np.diff(x.reshape(-1, 257), axis=1), np.diff(y.reshape(-1, 257), axis=1)).sum(1)
    return s, round_, np.gradient(s) * LEN


def inside(points):
    """How far inside a marking each point of a quarter-size map is, metres (negative outside)."""
    h, w = H // 4, W // 4
    def draw(sign):
        im = Image.new("L", (w, h), 0)
        p = []
        n = len(points)
        for k in range(n):                                                      # the curve between two measured points follows the skin
            (s0, v0), (s1, v1) = points[k], points[(k + 1) % n]
            a0, a1 = turn(s0, v0), turn(s1, v1)
            for t in np.linspace(0, 1, 8, endpoint=False):
                s, a = s0 + (s1 - s0) * t, a0 + (a1 - a0) * t
                p.append(((.5 + sign * a / (2 * np.pi)) * w, float(B.along(s)) * h))
        ImageDraw.Draw(im).polygon(p, fill=1)
        return np.asarray(im) > 0
    m = draw(1) | draw(-1)
    s, round_, dl = _scale()
    # a distance with the local size of a point of the map: near enough along a marking's edge
    unit = (np.sqrt(np.clip(round_ / w, 1e-7, 1) * dl))[:, None]
    q = np.concatenate([m[:, -w // 2:], m, m[:, :w // 2]], 1)
    d = distance_transform_edt(q) - distance_transform_edt(~q)
    return (gaussian_filter(d, 1.2)[:, w // 2:w // 2 + w] * unit).astype(np.float32)


def cloud(rng, shape, size, wrap=True):
    """Soft noise of about `size` points, spread 1, joined round the girth."""
    k = max(int(size / 5), 1)
    g = gaussian_filter(rng.normal(0, 1, (shape[0] // k + 2, shape[1] // k)), size / k / 2.2, mode=("nearest", "wrap" if wrap else "nearest"))
    g = np.concatenate([g, g[:, :1]], 1)
    g = zoom(g, ((shape[0] + 1) / g.shape[0], shape[1] / (g.shape[1] - 1)), order=1)[:shape[0], :shape[1]]
    if g.shape != tuple(shape):
        g = np.pad(g, ((0, shape[0] - g.shape[0]), (0, shape[1] - g.shape[1])), "edge")
    return ((g - g.mean()) / g.std()).astype(np.float32)


@njit(cache=True, fastmath=True)
def _hash(a, b, c):
    q = np.sin(a * 127.1 + b * 311.7 + c * 74.7) * 43758.5453
    return q - np.floor(q)


@njit(cache=True, fastmath=True)
def plumes(rows, count, long, wide, out):
    """Which feather is on top at every point of a map, and where on it. `rows` (h): the feather row, as a running number, at each line of the map; `count` (rows + 8):
    feathers round the body in each row; a feather is `long` rows long. out (h, w, 5): the row and turn (0..1) it is rooted at, how far along it (0 root, 1 tip), how far
    across (-1..1), its own random number."""
    h, w = out.shape[:2]
    for y in range(h):
        R = rows[y]
        for x in range(w):
            u = (x + .5) / w
            done = False
            for back in range(int(long) + 1, -1, -1):
                r = int(np.floor(R)) - back
                if r < 0:
                    r = 0
                n = count[r]
                off = _hash(r, 1.0, 0.0)
                best, bl, bw, bk, bs = 9.0, 0.0, 0.0, 0.0, 0.0
                c0 = int(np.floor(u * n - off))
                for c in range(c0 - 1, c0 + 3):
                    k = c % n
                    jit, slip, rnd = _hash(r, k, 2.0), _hash(r, k, 3.0), _hash(r, k, 4.0)
                    at = (c + off + .5 + (jit - .5) * .7)
                    ww = (u * n - at) / wide
                    if abs(ww) >= 1:
                        continue
                    l = (R - r - (slip - .5) * .8) / (long * (.88 + .24 * rnd))
                    if l < 0 or l > 1 - .34 * ww * ww:
                        continue
                    if abs(ww) < best:
                        best, bl, bw, bk, bs = abs(ww), l, ww, ((at / n) % 1.0), rnd
                if best < 9.0:
                    out[y, x, 0], out[y, x, 1], out[y, x, 2], out[y, x, 3], out[y, x, 4] = r, bk, bl, bw, bs
                    done = True
                    break
            if not done:
                out[y, x, 0], out[y, x, 1], out[y, x, 2], out[y, x, 3], out[y, x, 4] = np.floor(R), u, .5, 0.0, .5


def _take(a, u, v):
    """`a` (a quarter-size map) at u, v in 0..1, between its points, joined round the girth."""
    h, w = a.shape
    x, y = u * w - .5, np.clip(v * h - .5, 0, h - 1.001)
    i, j = np.floor(y).astype(np.int32), np.floor(x).astype(np.int32)
    f, g = y - i, x - j
    j0, j1 = j % w, (j + 1) % w
    return (a[i, j0] * (1 - g) + a[i, j1] * g) * (1 - f) + (a[i + 1, j0] * (1 - g) + a[i + 1, j1] * g) * f


@functools.lru_cache(1)
def coat():
    """The feathers of the whole body, the same for every bird: where each is rooted, and the relief."""
    v = (np.arange(H) + .5) / H
    s = B.along_back(v)
    pitch = lambda s: .00150 + (.0040 - .00150) * ss(.20, .40, s)              # metres between rows: fine on the head, coarse on the body
    g = np.linspace(-.02, 1.04, 4000)
    run = np.concatenate([[0], np.cumsum(np.diff(g) * LEN / pitch((g[1:] + g[:-1]) / 2))])
    rows = np.interp(s, g, run).astype(np.float64)
    at = np.interp(np.arange(int(run[-1]) + 9), run, g)
    a = np.linspace(-np.pi, np.pi, 129)
    x, y = B.ring(np.repeat(np.clip(at, .002, B.END), 129), np.tile(a, len(at)))
    round_ = np.hypot(np.diff(x.reshape(-1, 129), axis=1), np.diff(y.reshape(-1, 129), axis=1)).sum(1)
    count = np.maximum((round_ / (pitch(at) * .64)).astype(np.int64), 6)
    out = np.zeros((H, W, 5), np.float32)
    plumes(rows, count, 3.0, .88, out)
    return s.astype(np.float32), at, out, pitch(s)


SPOTS = {"a": (40, 1), "b": (34, 4), "c": (82, 9), "young": (16, 12)}
WIDER = {"a": .000, "b": .0045, "c": -.0045, "young": 0.0}       # metres the band's edges are moved out


def spots(kind):
    """Dark spots on the white breast and belly, thickest behind the band and out to the sides: each a few feathers, no two alike."""
    n, seed = SPOTS[kind]
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        s, a = .355 + .50 * rng.beta(1.15, 2.0), rng.uniform(-1.35, 1.35)
        if rng.random() < .35 + .65 * min(abs(a) / .9, 1):
            out.append((s, a, rng.choice([.0019, .0029, .0040], p=[.50, .38, .12]) * rng.uniform(.78, 1.05), rng.uniform(.8, 1.25)))
    return np.array(out)


@functools.lru_cache(1)
def body(kind="a"):
    s, at, F, pitch = coat()
    rng = np.random.default_rng({"a": 21, "b": 22, "c": 23, "young": 24}[kind])
    young = kind == "young"
    u = (np.arange(W) + .5) / W
    rooted = np.interp(F[..., 0], np.arange(len(at)), at).astype(np.float32)
    fu, fv = F[..., 1], B.along(rooted).astype(np.float32)
    l, w, rnd = F[..., 2], F[..., 3], F[..., 4]
    q = (H // 4, W // 4)
    wander = gaussian_filter(rng.normal(0, 1, q), (3, 2), mode=("nearest", "wrap"))
    wander = (wander / wander.std() * .0011 + cloud(rng, q, 26) * .0013).astype(np.float32)
    tame = (.35 + .65 * ss(.19, .27, B.along_back((np.arange(H // 4) + .5) / (H // 4))))[:, None].astype(np.float32)      # the face's edges are the neatest
    here = lambda points: _take(inside(points) + wander * tame, fu, fv) + (rnd - .5) * (.0034 * ss(.24, .36, s) + .0010)[:, None]
    soft = lambda d: ss(-.0004, .0004, d)
    dark = soft(here(CROWN))
    colour = np.empty((H, W, 3), np.float32)
    colour[:] = WHITE * rgb(1.0, 1.0, 1.0)
    colour *= (.965 + .06 * rnd)[..., None]
    a = (fu - .5) * 2 * np.pi
    grey = 1 - (.04 + .22 * (rnd > .90)) * ss(.62, .95, l)                              # some white feathers have a grey hem
    colour *= grey[..., None]
    colour *= (1 - .06 * np.clip(_take(cloud(rng, q, 60), fu, fv), -1, 2))[..., None] * rgb(1.0, .985, .955)
    belly = np.zeros((H, W), np.float32)
    for sp, ap, r, tall in spots(kind):                                         # spots
        k = (np.abs(s - sp) < .02)[:, None]
        lines = np.flatnonzero(k.any(1))
        if not len(lines):
            continue
        y0, y1 = lines[0], lines[-1] + 1
        rad = .16 * LEN * np.interp(sp, [.3, .5, .8], [.62, .82, .62])
        mine = lambda f, own: .05 * f[y0:y1] + .95 * own                             # mostly where it is, a little where its feather is rooted: a soft round dot
        dx, dy = (mine(a, ((u - .5) * 2 * np.pi)[None]) - ap) * rad, (mine(rooted, s[y0:y1, None]) - sp) * LEN
        d = r * (1 + .05 * np.sin(3 * np.arctan2(dy, dx) + sp * 900)) - np.hypot(dx * tall, dy / 1.15)
        belly[y0:y1] = np.maximum(belly[y0:y1], ss(-.0005, .0005, d + (rnd[y0:y1] - .5) * .0003))
    if young:                                                                   # a bird under a year: a grey head, no band, the back brown
        back = soft(here(YOUNG_BACK))
        face = ss(.31, .20, rooted) * back
        tone = rgb(.050, .046, .045) * (.55 + .9 * rnd)[..., None]
        pale = rgb(.17, .165, .16)
        cheek = np.exp(-((rooted - .215) / .05) ** 2 - ((np.abs(a) - 1.25) / .38) ** 2) * face
        colour = colour * (1 - back[..., None]) + (tone * (1 - .75 * cheek[..., None]) + pale * .75 * cheek[..., None]) * back[..., None]
        flank = soft(here(BAND)) * ss(.36, .42, rooted) * .55
        colour = colour * (1 - flank[..., None]) + rgb(.16, .155, .15) * flank[..., None]
        ink = back
    else:
        band = soft(here(BAND) + WIDER[kind])
        cheek = soft(here(CHEEK))
        ink = np.maximum(band, cheek)
        tone = DARK * (.6 + .9 * rnd)[..., None] + (np.exp(-(w / .18) ** 2) * ss(.3, .6, l) * ss(.5, 1.0, rnd))[..., None] * rgb(.030, .028, .027)
        hem = ss(.60, .92, l) * (.25 + .75 * (rnd > .35)) * ss(.36, .46, rooted) * band                    # flank feathers: grey hems, thicker to the rear
        tone = tone + hem[..., None] * rgb(.070, .068, .066) * ss(.40, .60, rooted)[..., None]
        colour = colour * (1 - ink[..., None]) + tone * ink[..., None]
        tone = BACK * (.70 + .55 * rnd)[..., None]
        hem = ss(.55, .95, l) * (.2 + .8 * rnd) * (.35 + .65 * ss(.24, .38, rooted))
        tone = tone * (1 + .7 * hem[..., None]) + hem[..., None] * rgb(.009, .008, .007)
        quill = np.exp(-(w / .16) ** 2) * ss(.30, .55, l) * ss(1.0, .80, l) * ss(.35, 1.0, rnd) * ss(.18, .34, rooted)      # the pale line down a feather: the back's fine streaks
        tone = tone + quill[..., None] * rgb(.145, .126, .110)
        brown = np.clip(.5 + .5 * _take(cloud(rng, q, 90), fu, fv), 0, 1)[..., None]
        tone = tone * (1 + brown * rgb(.55, .30, .12) * {"a": .5, "b": .9, "c": .25}[kind])
        colour = colour * (1 - dark[..., None]) + tone * dark[..., None]
        ink = np.maximum(ink, dark)
    for kind_, wider in (("wing", .0035), ("leg", .0030)):                       # the skin that goes on into a wing or a leg is black: penguins_joints.py
        m = B.joint(kind_, B.DETAIL[0])
        s_, a_ = np.meshgrid(B.along_back((np.arange(H // 4) + .5) / (H // 4)), np.abs((np.arange(W // 4) + .5) / (W // 4) - .5) * 2 * np.pi, indexing="ij")
        z_, q_ = m[1].flat(s_, a_)
        d = np.where(np.abs(z_) < .12, J.within(m[0], z_, q_, wider), -.05).astype(np.float32)
        on = soft(_take(d + 1.4 * wander, fu, fv) + (rnd - .5) * .0030)
        tone = DARK * (.6 + .9 * rnd)[..., None] + (ss(.7, .98, l) * (.2 + .8 * rnd) * .006)[..., None]
        colour = colour * (1 - on[..., None]) + tone * on[..., None]
        ink = np.maximum(ink, on)
    belly = belly * (1 - np.clip(ink, 0, 1))
    colour = colour * (1 - belly[..., None]) + DARK * 1.3 * belly[..., None]

    # relief: shingles, the coat's own waves, and the quills' line
    thick = np.interp(s, [0, .2, .42, 1], [.00008, .00012, .00036, .00036])[:, None]
    quiet = 1 - .82 * (1 - np.clip(ink, 0, 1)) * ss(.24, .34, s)[:, None]        # the white breast lies tight and smooth
    tall = thick * quiet * (l + .30 * (1 - w ** 2) - .22 * np.exp(-(w / .10) ** 2) * (l > .15))
    rng2 = np.random.default_rng(3)
    waves = gaussian_filter(rng2.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (7, 26), mode=("nearest", "wrap"))
    waves = zoom(waves / waves.std(), 2, order=1)
    patch = zoom(np.clip(.55 + .5 * cloud(rng2, (H // 4, W // 4), 80), 0, 1.4), 4, order=1)
    upper = ss(.35, .75, np.abs(u - .5)[None] * 2)                             # deeper on the back and flanks than on the tight belly
    relief = tall + waves * patch * (.00011 + .00016 * upper) * ss(.24, .40, s)[:, None]
    wet = np.full((H, W), .46, np.float32) + .10 * (rnd - .5) - .06 * ink

    # what is not feathered: the bill, the bare skin at its base and round the eye
    n = int(B.along(.215) * H)
    S = np.repeat(s[:n, None], W, 1)
    A = np.repeat(((u - .5) * 2 * np.pi)[None], n, 0)
    uu, vv = np.repeat(u[None], n, 0), np.repeat(((np.arange(n) + .5) / H)[:, None], W, 1)
    hh, _, _, _, _ = B.section(S[:, 0])
    x, y = B.ring(S.ravel(), A.ravel())
    m = B.section(S[:, 0])[2][:, None]
    y = y.reshape(S.shape) - m
    x = x.reshape(S.shape)
    big = lambda size, seed: zoom(cloud(np.random.default_rng(seed), (n // 2, W // 2), size), 2, order=1)[:n, :W]
    pad = lambda a: np.pad(a, ((0, n - a.shape[0]), (0, W - a.shape[1])), "edge") if a.shape != (n, W) else a
    own = {"a": 0, "b": 10, "c": 20, "young": 30}[kind]                       # every bird's face is its own (keeper, 24 Dec: "it differs from bird to bird")
    n1, n2, n3 = pad(big(14, 5 + own)), pad(big(40, 6 + own)), pad(big(6, 7 + own))
    # the bare skin runs out softly (keeper, 24 Dec, and the dry close-up): its edge wanders by a few millimetres, and beyond it pink shows in flecks
    # between the short black feathers for as far again, most under the eye and toward the gape
    inn = _take(inside(BARE), uu, vv)
    wander, fleck = pad(big(26, 8 + own)), pad(big(3, 9 + own))
    core = ss(-.0012, .0010, inn + .0016 * wander + .0004 * n3)
    below = ss(.0, -.6, y / hh[:, None])                                       # under the middle of the head: more of it
    fringe = ss(-(.0035 + .0025 * below), -.0006, inn + .0018 * wander) * ss(.05, .9, fleck + .35 * n1) * (.55 + .3 * below)
    bare = np.maximum(core, fringe)
    base = np.interp(np.abs(A), [0, .5, 1.1, 1.7, 2.3, np.pi], [.092, .090, .094, .101, .100, .102])          # where the horn ends, round the bill
    horn = ss(.0011, -.0011, S - base + n1 * .0006)
    grain = gaussian_filter(np.random.default_rng(8).normal(0, 1, (n, W)).astype(np.float32), (60, 1.6), mode=("nearest", "wrap"))
    grain /= grain.std()
    gape = y + 0 - B.gape_height(S[:, 0])[:, None]
    up = ss(-.0004, .0004, gape)
    # horn: near black, a pale saddle across both halves behind the hook, streaks running along it
    pale = np.exp(-((S - (.036 + .008 * up) - .010 * (y / hh[:, None])) / (.0085 + .004 * up)) ** 4) * (.60 + .18 * n2) * np.interp(y / hh[:, None], [-1, -.6, 0, .35, .8, 1], [.15, .75, .9, .75, .25, .05])
    streak = np.clip(.5 + .9 * grain, 0, 1.4) * ss(.045, .085, S) * .12
    amber = ss(.052, .088, S) * (1 - up) * np.clip(.55 + .45 * grain, 0, 1)
    c = BILL * (1 + .25 * np.clip(grain, -.8, 2))[..., None]
    c = c + (HORN - c) * np.clip(pale, 0, .92)[..., None]
    c = c + (rgb(.17, .165, .165) - c) * np.clip(streak * up, 0, .8)[..., None]
    c = c + (rgb(.34, .20, .085) - c) * (amber * .62)[..., None]
    nare = np.exp(-((S - .0735) / .0085) ** 4 - ((y - .24 * hh[:, None] + .0009 * (S - .0735) / .0085) / .00055) ** 2)
    c = c * (1 - .92 * nare[..., None])
    line = np.exp(-(gape / .00042) ** 2) * (S > .003) * (S < base)
    c = c * (1 - .85 * line[..., None])
    # skin: pink going grey, finely pimpled, freckled black toward the feathers
    k = SKIN * (1 + .14 * n2 + .20 * n3)[..., None]
    k = k * (1 - .30 * np.clip(n1 - .4, 0, 1))[..., None]
    # freckles: fine, few, thickest toward the feathers (the dry close-up: single dark dots in smooth pink, not blotches; Run 5's mend)
    edge = ss(.0045, .0005, inn + .0016 * wander)
    freckle = ss(1.5, 2.1, fleck) * (.25 + .75 * edge) * .8
    lore = np.exp(-((S - .131) / .0095) ** 2 - ((y - .30 * hh[:, None]) / .0042) ** 2) * ss(-.2, .8, n2 + .7)
    k = k + (DARK * 1.5 - k) * np.clip(np.maximum(freckle, lore), 0, 1)[..., None]
    fold = np.exp(-((gape + .0012 * np.sin((S - .10) * 90)) / .0006) ** 2) * (S >= base) * ss(.152, .140, S)
    k = k * (1 - .55 * fold[..., None])
    r = np.hypot((S - B.EYE.s) * LEN, y - B.EYE.y * LEN) * np.where(np.abs(A) > .3, 1, 9)                       # the ring round the eye
    ring = ss(.0096, .0080, r + .0004 * n3)
    k = k * (1 - ring[..., None]) + rgb(.215, .155, .160) * (1 + .25 * n3)[..., None] * ring[..., None]
    crease = np.exp(-((r - .0083) / .0004) ** 2) * (.55 + .4 * n3.clip(-1, 1))
    k = k * (1 - .22 * crease[..., None])
    if young:
        k = k * rgb(.62, .66, .70)
        c = c * .75
    bare = np.maximum(bare, ring)
    for part, amount in ((k, bare), (c, horn)):
        colour[:n] = colour[:n] * (1 - amount[..., None]) + part * amount[..., None]
    naked = np.maximum(bare, horn)
    rough = .00006 * n3 - .00022 * crease - .0003 * fold
    keratin = .00004 * np.clip(grain, -1.5, 1.5) * ss(.030, .060, S) - .00050 * line - .0006 * nare + .00003 * n1
    keratin = keratin + .0005 * ss(.0010, -.0010, S - base) * ss(-.010, 0, S - base)                          # the horn's lip stands a little proud
    relief[:n] = relief[:n] * (1 - naked) + (rough * (1 - horn) + keratin * horn) * naked
    wet[:n] = wet[:n] * (1 - naked) + (.42 * (1 - horn) + .30 * horn) * naked
    air = (ink * upper * ss(.30, .42, s)[:, None]).astype(np.float32)          # where the coat of bubbles sits: the dark plumage of the back
    return {"colour": np.clip(colour, .002, 1).astype(np.float32), "relief": relief.astype(np.float32), "wet": np.clip(wet, .05, 1).astype(np.float32), "air": air}


def _tilt(relief, du, dv):
    """A normal map (x along u, y along v, z out; 0..1) from metres of relief and the metres one point is wide and long."""
    gx = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) / (2 * du)
    gy = np.gradient(relief, axis=0) / dv
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1).astype(np.float32)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def body_normals():
    a = body("a")["relief"]
    s, round_, dl = _scale()
    lines = (np.arange(H) + .5) / 4 - .5
    r, d = np.interp(lines, np.arange(len(s)), round_) / W, np.interp(lines, np.arange(len(s)), dl) / 4
    return _tilt(a, np.maximum(r, 3e-6)[:, None], np.maximum(d, 3e-6)[:, None])


# ------------------------------------------------------------------------------------------------------------- wings, feet, tail, eye

SIZE = 2048


def _region(name):
    a = B.ATLAS[name]
    return [int(round(q * SIZE)) for q in a]


@functools.lru_cache(1)
def limbs():
    colour = np.zeros((SIZE, SIZE, 3), np.float32) + DARK
    relief, wet = np.zeros((SIZE, SIZE), np.float32), np.full((SIZE, SIZE), .48, np.float32)
    normal = np.zeros((SIZE, SIZE, 3), np.float32) + np.array([0, 0, 1.0], np.float32)

    def put(name, c, r, k, wide, long):
        x0, y0, x1, y1 = _region(name)
        colour[y0:y1, x0:x1], relief[y0:y1, x0:x1], wet[y0:y1, x0:x1] = np.clip(c, .002, 1), r, k
        t = _tilt(np.asarray(r, np.float32), wide / (x1 - x0), long / (y1 - y0))
        t[:, 0], t[:, -1] = t[:, 1], t[:, -2]
        normal[y0:y1, x0:x1] = t

    # the wing: scale-like plumes in fine rows out to the tip, tight and stiff along the leading edge, a fringe along the trailing one
    for name, seed in (("wing_top", 31), ("wing_under", 32)):
        x0, y0, x1, y1 = _region(name)
        w, h = x1 - x0, y1 - y0
        rng = np.random.default_rng(seed)
        e, c = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w * sum(B.CHORD_MAP) - B.CHORD_MAP[0], indexing="ij")
        lead, trail = (np.interp(e, B.WING[:, 0], B.WING[:, k]) for k in (1, 2))
        t = np.clip((c + lead) / (lead + trail), 0, 1)                          # 0 the leading edge, 1 the trailing
        F = np.zeros((h, w, 5), np.float32)
        lean = np.linspace(0, B.REACH / .0021, h)
        plumes(lean, np.full(int(lean[-1]) + 12, int(sum(B.CHORD_MAP) / .0017)), 2.5, .88, F)
        l, across, rnd = F[..., 2], F[..., 3], F[..., 4]
        big, mid = cloud(rng, (h, w), 90, False), cloud(rng, (h, w), 26, False)
        edge = ss(.985, .955, t)
        if name == "wing_top":
            c_ = rgb(.0135, .0125, .0132) * (.55 + .9 * rnd)[..., None] * (1 + .18 * big)[..., None]
            c_ = c_ + (ss(.7, .98, l) * (.2 + .8 * rnd) * .009)[..., None]
            c_ = c_ * (1 + .5 * np.exp(-((e - .18) / .16) ** 2) * ss(.2, .6, t))[..., None]
        else:                                                                   # below: a pale middle blotched dark, dark along both edges and at the tip (film, 0:50.0, 0:56.9)
            pale = np.exp(-((t - .50) / .30) ** 4) * ss(.15, .30, e) * ss(.99, .72, e)
            blot = ss(-.25, .55, .75 * big + .75 * mid + .5 * (rnd - .5) * 2 - 1.05 * (pale - .55))
            streak = ss(.35, .75, np.exp(-((t - .30 - .10 * e) / .10) ** 2)) * ss(.75, .35, e)
            pale = np.clip(pale * (1 - blot) + .30 * streak * pale, 0, 1)
            c_ = rgb(.0155, .0145, .0150) * (.6 + .8 * rnd)[..., None]
            c_ = c_ + (rgb(.40, .345, .325) * (.75 + .5 * rnd)[..., None] - c_) * (.80 * pale)[..., None]
        white = ss(.945, .975, t + .02 * mid * .5 + (rnd - .5) * .02) * ss(.14, .30, e) * ss(1.0, .93, e)        # the white hem of the trailing edge
        c_ = c_ + (WHITE * .92 - c_) * (white * (.60 if name == "wing_top" else .70))[..., None]
        ribs = np.sin(t * 95 + 3 * e) * ss(.72, .90, t)                       # the fringe: short stiff quills
        r = .00011 * (l + .3 * (1 - across ** 2)) * (.6 + .4 * ss(.05, .3, t)) + .00006 * ribs
        r = r + .0010 * np.exp(-((t - .20 - .04 * np.sin(7 * e)) / .045) ** 2) * ss(.95, .3, e) * ss(.11, .24, e) + .0007 * np.exp(-((t - .36) / .04) ** 2) * ss(.75, .25, e) * ss(.11, .24, e)      # the bones under the skin
        r = r + .00010 * mid
        c_ = c_ * (1 - .25 * (1 - edge))[..., None]
        put(name, c_, r, .46 + .08 * (rnd - .5), sum(B.CHORD_MAP), B.REACH)

    # feet: a net of small scales, scutes across the toes, black webs with pinkish grey wear between
    for name, seed in (("foot_top", 41), ("foot_sole", 42)):
        x0, y0, x1, y1 = _region(name)
        w, h = x1 - x0, y1 - y0
        rng = np.random.default_rng(seed)
        l, a = np.meshgrid((np.arange(h) + .5) / h * B.FOOT_MAP[1], ((np.arange(w) + .5) / w * 2 - 1) * B.FOOT_MAP[0], indexing="ij")
        on, scute, claw = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
        for ang, long, ac in ((-.42, .060, -.0078), (.02, .075, .0), (.44, .063, .0078)):
            p = (l - .026) * np.cos(ang) + (a - ac) * np.sin(ang)
            q = -(l - .026) * np.sin(ang) + (a - ac) * np.cos(ang)
            near = ss(.0100, .0062, np.abs(q)) * ss(-.006, .002, p) * ss(long + .002, long - .002, p)
            on = np.maximum(on, near)
            joint = np.abs(((p / .0042 + .25 * np.cos(q / .004)) % 1) - .5) * 2
            scute = np.where(near > .3, ss(.75, 1, joint), scute)
            claw = np.maximum(claw, near * ss(long * .79, long * .82, p))
        cells = np.minimum.reduce([np.hypot(((l / .0021) + dx) % 1 - .5, ((a / .0021) + dy) % 1 - .5) for dx, dy in ((0, 0), (.5, .5))])
        net = ss(.24, .36, cells + .05 * cloud(rng, (h, w), 14, False))
        wear, fine = cloud(rng, (h, w), 70, False), cloud(rng, (h, w), 18, False)
        pink = np.clip(ss(.5, 1.6, wear + .5 * fine) * (.20 + .16 * on) + (.07 if name == "foot_sole" else .02), 0, 1)
        c_ = rgb(.021, .0195, .020) * (1 + .25 * fine + .35 * wear)[..., None]
        c_ = c_ + (rgb(.22, .145, .13) - c_) * pink[..., None]
        c_ = c_ * (1 - .55 * np.maximum(scute * on, net * .7))[..., None]
        c_ = c_ * (1 - claw[..., None]) + rgb(.020, .018, .017) * claw[..., None]
        ribs = np.sin(np.arctan2(a, l + .01) * 70) * (1 - on) * .00012
        r = -.00022 * scute * on - .00010 * net * (1 - claw) + ribs + .00003 * fine
        put(name, c_, r, .44 - .16 * claw, 2 * B.FOOT_MAP[0], B.FOOT_MAP[1])

    # the leg: feathers going to scales
    x0, y0, x1, y1 = _region("leg")
    w, h = x1 - x0, y1 - y0
    rng = np.random.default_rng(51)
    F = np.zeros((h, w, 5), np.float32)
    long = B.LEG_MAP[1] - B.LEG_MAP[0]
    plumes(np.linspace(0, long / .0026, h), np.full(60, 26), 2.4, .88, F)
    v = ((np.arange(h) + .5) / h)[:, None]
    bare = ss(.20, .32, v + .06 * cloud(rng, (h, w), 40) + .08 * (F[..., 4] - .5))
    cells = np.minimum.reduce([np.hypot((v * 26 + dx) % 1 - .5, ((np.arange(w) + .5)[None] / w * 34 + dy) % 1 - .5) for dx, dy in ((0, 0), (.5, .5))])
    net = ss(.26, .36, cells)
    feathers = np.broadcast_to(DARK, (h, w, 3)) * (.6 + .9 * F[..., 4])[..., None]
    scales = rgb(.024, .021, .021) * (1 + .6 * np.clip(cloud(rng, (h, w), 60), -.8, 2))[..., None] * (1 - .5 * net)[..., None]
    put("leg", feathers * (1 - bare[..., None]) + scales * bare[..., None], (.0002 * F[..., 2]) * (1 - bare) - .00016 * net * bare, .45, .075, long)

    # the tail: four stiff feathers side by side, each with its quill and frayed barbs
    x0, y0, x1, y1 = _region("tail")
    w, h = x1 - x0, y1 - y0
    rng = np.random.default_rng(61)
    v, uu = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w * 4, indexing="ij")
    q = (uu % 1) * 2 - 1
    barb = np.sin(np.abs(q) * 16 - v * 170 + 2.2 * cloud(rng, (h, w), 40, False))
    quill = np.exp(-(q / .10) ** 2)
    fray = ss(.55, 1.0, np.abs(q) + .3 * cloud(rng, (h, w), 12, False)) * ss(.2, .9, v)
    c_ = rgb(.015, .013, .0125) * (1 + .15 * barb + .4 * cloud(rng, (h, w), 70, False) * .5)[..., None] + (quill * .006 + fray * .008)[..., None] * rgb(1.0, .88, .78)
    put("tail", c_, .00010 * barb * (1 - quill) + .0007 * quill - .0008 * np.abs(q), .50, .04, .05)

    # the eye: under water it is a pale blue-grey ring about a wide pupil, in a pink rim
    x0, y0, x1, y1 = _region("eye")
    w = x1 - x0
    X, Y = np.meshgrid(((np.arange(w) + .5) / w * 2 - 1) * 1.4, ((np.arange(w) + .5) / w * 2 - 1) * 1.4)
    r, an = np.hypot(X, Y), np.arctan2(Y, X)
    rng = np.random.default_rng(71)
    rays = cloud(rng, (w, w), 5, False) * .5 + np.sin(an * 46 + 3 * np.sin(an * 7)) * .5
    iris = (rgb(.040, .028, .025) * (1 + .22 * rays)[..., None]) * (1 - .45 * ss(.72, .92, r))[..., None] + rgb(.010, .013, .017)
    pupil = ss(.60, .54, r)
    c_ = iris * (1 - pupil[..., None]) + rgb(.006, .006, .008) * pupil[..., None]
    lid = ss(.90, .98, r)
    c_ = c_ * (1 - lid[..., None]) + rgb(.25, .180, .185) * (1 - .35 * ss(1.22, 1.4, r))[..., None] * lid[..., None]
    c_ = c_ * (1 - .7 * np.exp(-((r - .94) / .035) ** 2))[..., None]
    put("eye", c_, -.0002 * np.exp(-((r - .96) / .05) ** 2), np.where(r < .92, .06, .42), .0174, .0174)
    x0, y0, x1, y1 = _region("band")
    put("band", np.full((y1 - y0, x1 - x0, 3), .75, np.float32), np.zeros((y1 - y0, x1 - x0)), .30, .06, .006)
    return {"colour": colour, "relief": relief, "wet": wet, "normal": normal, "air": np.zeros((SIZE, SIZE), np.float32)}


# ------------------------------------------------------------------------------------------------------------- keeping them

def srgb(a):
    a = np.clip(a, 0, 1)
    return (np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055) * 255 + .5).astype(np.uint8)


def maps():
    """Everything as bytes, kept until this file or the mesh's changes: about two minutes to make."""
    from aquarium.tools import scene_film as F

    def make():
        out = {}
        for kind in ("a", "b", "c", "young"):
            m = body(kind)
            out[f"body_{kind}"] = srgb(m["colour"])
            if kind == "a":
                out["body_n"] = ((body_normals() * .5 + .5) * 255 + .5).astype(np.uint8)
                out["body_m"] = (np.stack([m["wet"], np.clip(m["relief"] / .002 + .5, 0, 1), m["air"]], -1) * 255 + .5).astype(np.uint8)
        m = limbs()
        out["limbs"], out["limbs_n"] = srgb(m["colour"]), ((m["normal"] * .5 + .5) * 255 + .5).astype(np.uint8)
        out["limbs_m"] = (np.stack([m["wet"], np.clip(m["relief"] / .002 + .5, 0, 1), m["air"]], -1) * 255 + .5).astype(np.uint8)
        return out
    return F.kept("penguins-skin", make, __file__, B.__file__, J.__file__)


def export(out):
    names = {"body_a": "T_Penguins_Body_A_C", "body_b": "T_Penguins_Body_B_C", "body_c": "T_Penguins_Body_C_C", "body_young": "T_Penguins_Body_Young_C", "body_n": "T_Penguins_Body_N",
             "body_m": "T_Penguins_Body_M", "limbs": "T_Penguins_Limbs_C", "limbs_n": "T_Penguins_Limbs_N", "limbs_m": "T_Penguins_Limbs_M"}
    for k, a in maps().items():
        Image.fromarray(a).save(out / f"{names[k]}.png")
        print(names[k], a.shape)
