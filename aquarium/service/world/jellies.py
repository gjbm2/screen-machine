"""The jellyfish's world: moon jellies and specks of dust in dark water, behind glass that is the screen itself. Nothing is scheduled and nobody
is directed: each animal swims by its own beats (jelly_sheet.py), wants to go its own way for a while, turns from a wall it is heading for, and
where they all are at any moment follows from that. Written to the scene switch's interface (docs/AQUARIUM_NEW_SCENE.md, section 3): World and Cast.

The frame is the scene's, at scale 1.0, so room metres: glass at z = 0, water at z < 0, x along the wall, y = 0 the TVs' middle.

**The tank is a box and the screen is its front glass** (owner, 24 Dec: "they should explore the available tank ... we may configure that
enclosure to be the size of the screen OR to be larger than the screen"). One box behind each window; two that would overlap are one tank seen
through both. Two screens with the same window (a Lab screen standing in for a TV) look into one tank. Animals need not be in view.

**Time.** The animals are worked out sixteen at a time (a block), 45 steps a second, the blocks in turn. That is done on one thread beside the
tick, which never waits for it: what is sent 60 times a second is a smooth curve through each block's last four steps, and a step that comes late
is bridged with the ones there are. The picture runs some 40 ms behind the newest step. Only a world run faster than the clock (a film, a test)
waits for its steps, so that its animals are no slower than its ticks. threads=0 does it all on the caller's thread.

**While it runs** two things can be set: setting("tank_size", 1 to 3) and setting("how_many", 1 to 24). Nothing jumps: an animal's walls
move slowly to where they now are and it swims into the new water, or is leant on by it; one more comes up out of the dark, one fewer goes into it.

numba compiles all this the first time, which takes a minute or two; do it before a start: ``python -m aquarium.service.world.jellies``.
"""
from __future__ import annotations

import json
import math
import time as clock
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from numba import njit

from aquarium.service import protocol as P
from aquarium.service import shapes
from aquarium.service.world import jelly_sheet as J

SCENE = Path(__file__).resolve().parents[2] / "scene" / "jellies.json"
DT = 1 / 60
ROWS, WIDTH, SPECK_ROW, SPECK_ROWS = 64, J.N, 64, 2     # of the message: a row an animal, then the specks
EVENTS: tuple[str, ...] = ()                            # nothing here can be asked for
SETTINGS = {"tank_size": (1.0, 3.0), "how_many": (1, 24)}
CM = 100 * J.UNIT_M                                     # a unit of jelly_sheet in centimetres
SHUT, FOLD = 0.86, 0.28                                 # the opening from which the rim's folds grow, and how much further it closes until they are full
SETTLE_S = 4.0                                          # a body made new is out of sight for so long: its arms unfold
WARM_S = 8.0                                            # they have been swimming when the scene opens


class Cast:
    """Room for as many animals as the message has rows. Which of them are in the water is the world's business (HIDDEN): it changes as it runs."""

    def __init__(self, seed: int, path: Path = SCENE):
        self.scene = json.loads(Path(path).read_text())
        self.species = sorted(self.scene["species"], key=lambda s: s["id"])
        self.first, n = {}, 0
        for s in self.species:
            self.first[s["id"]] = n
            n += s["capacity"]
        if n > ROWS:
            raise ValueError(f"{n} jellies: the message has {ROWS} rows for them")
        self.n = n
        self.seed = np.random.default_rng([seed, 1]).integers(1, 2**32, n, dtype=np.uint32)

    def roster(self) -> np.ndarray:
        r = np.zeros(self.n, P.ROST)
        for s in self.species:
            for i in range(self.first[s["id"]], self.first[s["id"]] + s["capacity"]):
                r[i] = (i, s["id"], i, 1.0, (255, 255, 255, 255), self.seed[i])          # the variant is the animal's row in the points
        return r

    def control_list(self) -> list[dict]:
        return [{k: s[k] for k in ("id", "name", "mesh", "capacity", "wpo_cm")} for s in self.species]


def windows(views) -> list[dict]:
    """Each different window once, from left to right: its middle and half its width and height, its eye. One plain 75-inch pane without any."""
    out = {}
    for v in views or [{"ll": [-.825, -.464, 0], "lr": [.825, -.464, 0], "ul": [-.825, .464, 0]}]:
        x0, x1, y0, y1 = v["ll"][0], v["lr"][0], v["ll"][1], v["ul"][1]
        eye = v.get("eye") or [(x0 + x1) / 2, (y0 + y1) / 2 - .065, 1.5]
        out[tuple(round(c, 2) for c in (x0, x1, y0, y1))] = dict(x=(x0 + x1) / 2, y=(y0 + y1) / 2, w=(x1 - x0) / 2, h=(y1 - y0) / 2, eye=eye)
    return [out[k] for k in sorted(out)]


def tanks(wins: list[dict], size: float, depth: float) -> list[np.ndarray]:
    """The boxes, each [low x, high x, glass, back, low y, high y] in metres from the glass inwards; those that overlap are one."""
    deep = depth * (.5 + .5 * size)
    boxes = [np.array([w["x"] - size * w["w"], w["x"] + size * w["w"], 0.0, deep, w["y"] - size * w["h"], w["y"] + size * w["h"]]) for w in wins]
    again = True
    while again:
        again = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a[0] < b[1] and b[0] < a[1] and a[4] < b[5] and b[4] < a[5]:
                    a[[0, 4]], a[[1, 5]] = np.minimum(a[[0, 4]], b[[0, 4]]), np.maximum(a[[1, 5]], b[[1, 5]])
                    del boxes[j]
                    again = True
                    break
            if again:
                break
    return boxes


def volume(box) -> float:
    return float((box[1] - box[0]) * (box[3] - box[2]) * (box[5] - box[4]))


# ------------------------------------------------------------------------------------------------ the lamp
# A black-light bar above the water along the top front of each tank, as the exhibits hang theirs: out of sight above the window, shining down
# and a little back through the surface (aquarium/handover/jellies.md, "The lamp"). A bar is [low x, high x, depth, height, aim in depth, aim up,
# beam, soft, water, scale, fill], metres: the light at a place is the bar's light in its beam, summed along its length (each piece as the
# square of the distance), lost in the water on the way, plus what the water and the walls scatter everywhere; `scale` makes the tank's mean 1.
LIGHT_MOST = 2.0                                        # an animal's light as the message carries it (x 40): more goes white in the grade, against one hue at a time
UM = J.UNIT_M

@njit(cache=True, fastmath=True)
def _bar(x, d, y, b):
    vd, vy = d - b[2], y - b[3]
    r = math.sqrt(vd * vd + vy * vy) + 1e-6
    c = max((vd * b[4] + vy * b[5]) / r, 0.0) ** b[6]
    rs = math.sqrt(r * r + b[7] * b[7])
    return (1 - b[10]) * b[9] * c * (math.atan((b[1] - x) / rs) - math.atan((b[0] - x) / rs)) / rs * math.exp(-b[8] * r) + b[10]


@njit(cache=True, fastmath=True)
def _lit(at, tank, bars, light, grad):
    """The light at each animal's middle (units), and how it changes there: d ln(light) / d metre, in Unreal's axes (depth, right, up)."""
    h = .02
    for i in range(len(at)):
        b = bars[tank[i]]
        x, d, y = at[i, 0] * UM, at[i, 1] * UM, at[i, 2] * UM
        e = _bar(x, d, y, b)
        light[i] = e
        grad[i, 0] = (math.log(_bar(x, d + h, y, b)) - math.log(_bar(x, d - h, y, b))) / (2 * h)
        grad[i, 1] = (math.log(_bar(x + h, d, y, b)) - math.log(_bar(x - h, d, y, b))) / (2 * h)
        grad[i, 2] = (math.log(_bar(x, d, y + h, b)) - math.log(_bar(x, d, y - h, b))) / (2 * h)


@njit(cache=True, fastmath=True)
def _shine(pos, live, bright, tumble, shine, group, tank, bars, eyes, glint, t, out):
    """The specks as the message wants them: centimetres, Unreal's axes, and how bright (x 25). Each is a flake of food or dust that tumbles as it
    drifts: it takes up more of the black light when it lies across the beam, and for a moment it throws the lamp's light at the eye, a glint,
    when it turns just so. All of it as much as the lamp gives where it is."""
    cm, k, peak = 100 * UM, glint[0], glint[1]
    for n in range(len(pos)):
        x, d, y = pos[n, 0] * UM, pos[n, 1] * UM, pos[n, 2] * UM
        out[n, 0], out[n, 1], out[n, 2] = pos[n, 1] * cm, pos[n, 0] * cm, pos[n, 2] * cm
        b, e = bars[tank[group[n]]], eyes[group[n]]
        L = _bar(x, d, y, b)
        lx, ld, ly = min(max(x, b[0]), b[1]) - x, b[2] - d, b[3] - y               # to the nearest of the bar
        q = math.sqrt(lx * lx + ld * ld + ly * ly) + 1e-6
        lx, ld, ly = lx / q, ld / q, ly / q
        ex, ed, ey = e[0] - x, e[1] - d, e[2] - y
        q = math.sqrt(ex * ex + ed * ed + ey * ey) + 1e-6
        hx, hd, hy = lx + ex / q, ld + ed / q, ly + ey / q                        # the way a flake must face to throw the lamp at the eye
        q = math.sqrt(hx * hx + hd * hd + hy * hy) + 1e-6
        tb = tumble[n]
        th = tb[0] * t + tb[1] + .7 * math.sin(tb[2] * t + tb[3])
        ph = tb[4] * t + tb[5]
        nx, nd, ny = math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)
        across = abs(nx * lx + nd * ld + ny * ly)
        g = abs(nx * hx + nd * hd + ny * hy) / q
        s = live[n, 0]
        out[n, 3] = 25 * bright[n] * min(L, 3.5) * (.7 + .6 * across + peak * shine[n] * g ** k) * s * s * (3 - 2 * s)


def bars(boxes: list[np.ndarray], s: dict) -> np.ndarray:
    """The lamp of each tank, from the scene's numbers (`lamp` in jellies.json), its light scaled so that the tank's mean is 1."""
    out = np.zeros((len(boxes), 11))
    a = math.radians(s["tilt"])
    for k, box in enumerate(boxes):
        wide = box[1] - box[0]
        out[k] = [box[0] + s["ends"] * wide, box[1] - s["ends"] * wide, box[2] + s["back"] * (box[3] - box[2]), box[5] + s["above"], math.sin(a), -math.cos(a),
                  s["beam"], s["soft"], s["water"], 1.0, 0.0]
        g = [np.linspace(lo + .06 * (hi - lo), hi - .06 * (hi - lo), 9) for lo, hi in ((box[0], box[1]), (box[2], box[3]), (box[4], box[5]))]
        mean = np.mean([_bar(x, d, y, out[k]) for x in g[0] for d in g[1] for y in g[2]])
        out[k, 9], out[k, 10] = 1 / mean, s["fill"]
    return out


class Shoal:
    """A block of animals and its last four steps. What it says of itself (`at`, `axis` ...) is of the newest step that has landed, so that
    nobody reads an animal while it is being worked out."""

    def __init__(self, block: J.Block, step_s: float, ahead: float, pool: ThreadPoolExecutor | None):
        L = J.LANES
        self.block, self.step_s, self.ahead, self.pool, self.job, self.out = block, step_s, ahead, pool, None, False
        self.steps, self.mids, self.newest = np.zeros((5, L, WIDTH, 4), J.F), np.zeros((5, 3, L)), 3      # four to draw from, one to write to
        self.T, self.put = 0.0, {}                                # its water's time; animals to be put somewhere before the next step
        self._seen()

    def _seen(self) -> None:
        b = self.block
        self.at, self.axis, self.open, self.swim, self.centre = b.middles(), b.axis.copy(), b.open.copy(), b.swim.T.copy(), b.centre.T.copy()
        self.rings, self.nring = b.rings.transpose(2, 0, 1).copy(), b.st.sc[J.S_NRING].astype(int)
        for lane, at in self.put.items():
            self.at[lane] = at

    def _work(self, others, me) -> None:
        k = (self.newest + 1) % 5
        self.block.step(self.T, others, me)
        self.block.sample(self.steps[k], self.mids[k])

    def begin(self, others: np.ndarray, me: np.ndarray) -> None:
        self.T, self.out = self.T + self.step_s, True
        if self.pool:
            self.job = self.pool.submit(self._work, others, me)
        else:
            self._work(others, me)

    def ready(self) -> bool:
        return self.job is None or self.job.done()

    def land(self) -> None:
        if self.job:
            self.job.result()                                     # a fault in there is a fault here
        self.job, self.out, self.newest = None, False, (self.newest + 1) % 5
        self._seen()

    def weights(self) -> tuple[list[int], list[float]]:
        """Which of the steps the picture is between now, the oldest first, and how much of each: a smooth curve through the middle two. When the next
        step is late, on along the newest two, and at the newest it waits."""
        f = 1 - self.ahead / self.step_s
        if f <= 1:
            w = [f * (-.5 + f * (1 - .5 * f)), 1 + f * f * (-2.5 + 1.5 * f), f * (.5 + f * (2 - 1.5 * f)), f * f * (-.5 + .5 * f)]
        else:
            f = min(f, 2.0)
            w = [0.0, (f - 1) * (f - 2) / 2, f * (2 - f), f * (f - 1) / 2]
        return [(self.newest + k) % 5 for k in (2, 3, 4, 0)], w


class World:
    dt = DT

    def __init__(self, scene_dir=None, seed: int = 0, views: list[dict] | None = None, night: float = 0.0, scene: Path = SCENE, hz: float = J.HZ, warm: float = WARM_S,
                 threads: int = 1):
        self.cast = Cast(seed, scene)
        s = self.cast.scene
        self.rng = np.random.default_rng([seed, 2])
        self.wins, self.night, self.tick, self.t = windows(views), float(night), 0, 0.0
        self.size, self.each = float(s["tank"]["size"]), int(s["how_many"]["each"])
        n, L = self.cast.n, J.LANES
        kind = self.cast.species[0]
        low, usual, high = kind["size"]
        self.sizes = np.where(self.rng.random(n) < .5, self.rng.triangular(low, usual, usual, n), self.rng.triangular(usual, usual, high, n))
        self.step_s = 1 / hz
        many, pool = n // L, ThreadPoolExecutor(threads, "aquarium-jellies") if threads else None
        self.shoals = [Shoal(J.Block(range(seed % 100000 * ROWS + b * L, seed % 100000 * ROWS + b * L + L), self.sizes[b * L:b * L + L], self.rng.uniform(*kind["strength"], L),
                                     self.rng.uniform(*kind["rest"], L), dt=self.step_s), self.step_s, (1 + b) / many * self.step_s, None) for b in range(many)]
        self.warm, self.late = warm, 0                            # late: ticks for which a step was not ready
        self.ticks = np.zeros(30)                                 # when the last half second's ticks were, by the clock
        self.own = self.rng.random(n)                             # each one's number: lobes, brightness, lengths of the locks
        self.home = np.zeros(n, int)                              # which tank it lives in
        self.light, self.wanted, self.new = np.zeros(n), np.zeros(n, bool), np.ones(n, bool)
        self.count = np.zeros(n, int)                             # steps it has had since it came
        self.out = np.zeros((n, WIDTH, 4), np.float32)
        self.middle = np.zeros((n, 3))                            # where each one is drawn, units
        self._tanks()
        self._people()
        self.light[self.wanted] = 1.0
        for _ in range(max(int(warm * hz), 5)):
            for b in range(many):
                self._next(b)
        for shoal in self.shoals:
            shoal.pool = pool
        self._specks(s["specks"])
        self._draw()

    # ------------------------------------------------------------------------------------------------ the tanks, and who lives in them

    def _tanks(self) -> None:
        s = self.cast.scene
        self.boxes = tanks(self.wins, self.size, s["tank"]["depth"])
        self.walls = np.array(self.boxes) / J.UNIT_M
        one = [w["w"] * w["h"] * 4 * s["tank"]["depth"] for w in self.wins]
        want = [self.each * (volume(b) / one[0]) ** s["how_many"]["fill"] for b in self.boxes]
        over = min(1.0, min(s["how_many"]["most"], self.cast.n) / sum(want))
        self.want = [max(1, int(w * over + .5 * (over == 1))) for w in want]
        self.lamps = bars(self.boxes, s["lamp"])                  # where each tank's lamp is to be; `lit`: where it is, as a size change eases in
        if getattr(self, "lit", None) is None or self.lit.shape != self.lamps.shape:
            self.lit = self.lamps.copy()

    def _in(self, at, box) -> float:
        """How far a place is outside a box."""
        return float(np.linalg.norm(np.maximum(np.maximum(box[::2] - at, at - box[1::2]), 0)))

    def _people(self) -> None:
        """The right number in each tank: those there stay, the nearest tank is theirs; too many and some go into the dark, too few and some come."""
        first = self.tick == 0 and not self.wanted.any()
        for i in np.flatnonzero(self.wanted):
            self.home[i] = int(np.argmin([self._in(self._at(i), w) for w in self.walls]))
        for k, want in enumerate(self.want):
            have = np.flatnonzero(self.wanted & (self.home == k))
            self.wanted[have[want:]] = False                      # the last ones in, so that whole blocks come free
            for _ in range(want - len(have)):
                free = np.flatnonzero(~self.wanted & (self.light == 0))
                back = np.flatnonzero(~self.wanted & (self.light > 0) & (self.home == k))
                if len(back):                                     # one that was just going stays
                    self.wanted[back[0]] = True
                elif len(free):
                    self._come(int(free[0]), k, first)
        for i in range(self.cast.n):
            if self.light[i] == 0 and self.new[i]:
                self._wall(i, None)

    def _come(self, i: int, k: int, first: bool) -> None:
        """An animal that nobody sees is put where there is most room, and its light comes up: later at the back. When the scene opens, anywhere in
        the tank as it is seen: across the whole of the glass and at every distance from it, from just behind the glass to the back wall (owner,
        27 Dec: "shouldn't all start in the middle of the tank, but all over, and at varying distances"). A place picked evenly in the box's volume
        lies in the back half as often as not, and from 1.5 m in front the back half is seen squeezed into the middle of the picture."""
        w = self.walls[k]
        if first:
            room = 1.05 * self.sizes[i]                           # its own bell's radius and a little: the glass and the walls are solid
            at, eye = self._sights(k, w[::2] + room, w[1::2] - room, 8)     # the best of a few: spread out, never pushed to the corners
            if self.rng.random() < .5:                            # but the edges of the picture are near the glass: every other one anywhere in the water
                at = self.rng.uniform(np.minimum(w[::2] + room, w[1::2] - room), np.maximum(w[::2] + room, w[1::2] - room), (8, 3))
            seen = lambda p: self._seen(p, eye)                   # noqa: E731
        else:
            lo, hi = w[::2] + 1.2, w[1::2] - 1.2
            lo[1] = (lo[1] + hi[1]) / 2
            at = self.rng.uniform(np.minimum(lo, hi), np.maximum(lo, hi), (60, 3))
            seen = lambda p: p                                    # noqa: E731
        them = [self._at(j) for j in np.flatnonzero(self.wanted | (self.light > 0)) if j != i]
        if them:
            at = at[np.argmax(np.min(np.linalg.norm(seen(at)[:, None] - seen(np.array(them)), axis=2), 1))][None]
        shoal, lane = self.shoals[i // J.LANES], i % J.LANES
        shoal.put[lane] = shoal.at[lane] = at[0]
        self.home[i], self.wanted[i], self.new[i], self.count[i] = k, True, True, 0
        self._wall(i, None)

    def _sights(self, k: int, lo: np.ndarray, hi: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
        """n places in tank k (units, within lo..hi), as one standing in front of a window of it sees them: each on a line of sight through a point picked
        evenly on the tank's front, at a distance picked evenly along that line where it is in the tank. And that window's eye."""
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        box = self.walls[k]
        mine = [w for w in self.wins if box[0] <= w["x"] / J.UNIT_M <= box[1]] or self.wins
        e = mine[int(self.rng.integers(len(mine)))]
        eye = np.array([e["x"], -1.5, e["y"] - .065]) / J.UNIT_M  # across, depth (in front of the glass), up: where one stands, never the viewer's own eye
        on = np.column_stack([self.rng.uniform(box[0], box[1], n), np.zeros(n), self.rng.uniform(box[4], box[5], n)])
        way = (on - eye) / -eye[1]                                # a unit of depth along each line
        near, far = np.full(n, lo[1]), np.full(n, hi[1])
        for q in (0, 2):                                          # where each line is within the walls at the sides, and above and below
            with np.errstate(divide="ignore", invalid="ignore"):
                a, b = (lo[q] - eye[q]) / way[:, q] + eye[1], (hi[q] - eye[q]) / way[:, q] + eye[1]
            a, b = np.where(np.abs(way[:, q]) > 1e-9, np.minimum(a, b), -np.inf), np.where(np.abs(way[:, q]) > 1e-9, np.maximum(a, b), np.inf)
            near, far = np.maximum(near, a), np.minimum(far, b)
        far = np.maximum(far, near)
        d = self.rng.uniform(near, far)
        return np.clip(eye + way * (d - eye[1])[:, None], lo, hi), eye

    def _seen(self, p: np.ndarray, eye: np.ndarray) -> np.ndarray:
        """Places as the eye sees them: where the line to them goes through the glass, and their depth (a little less)."""
        p = np.atleast_2d(p)
        k = -eye[1] / (p[:, 1] - eye[1])
        return np.column_stack([eye[0] + (p[:, 0] - eye[0]) * k, .7 * p[:, 1], eye[2] + (p[:, 2] - eye[2]) * k])

    def _at(self, i: int) -> np.ndarray:
        return self.shoals[i // J.LANES].at[i % J.LANES]

    def _wall(self, i: int, dt: float | None) -> None:
        """Its walls go to where its tank's are, slowly; dt None: at once."""
        w, to = self.shoals[i // J.LANES].block.walls[:, i % J.LANES], self.walls[self.home[i]]
        most = np.inf if dt is None else self.cast.scene["tank"]["ease"] / J.UNIT_M * dt
        w += np.clip(to - w, -most, most)

    # ------------------------------------------------------------------------------------------------ a step

    def _here(self) -> np.ndarray:
        """Who is in the water, by number."""
        return np.flatnonzero(self.wanted | (self.light > 0))

    def _next(self, b: int) -> None:
        """The step a block has been working on is taken over, and the next begun."""
        L, shoal = J.LANES, self.shoals[b]
        mine = slice(b * L, b * L + L)
        here = self.wanted | (self.light > 0)
        if shoal.out:
            shoal.land()
            self.count[mine] += 1
        if not here[mine].any():
            return
        for lane, at in shoal.put.items():
            shoal.block.put(lane, at)
            self.count[b * L + lane] = 0
        shoal.put = {}
        for i in np.flatnonzero(here[mine]) + b * L:
            self._wall(i, self.step_s)
        ids = np.flatnonzero(here)
        me = np.where(here, np.cumsum(here) - 1, -1)[mine]
        shoal.begin(np.column_stack([np.concatenate([k.at for k in self.shoals])[ids], self.sizes[ids]]), me)

    def step(self) -> None:
        self.tick += 1
        self.t = self.tick * DT
        fade = DT / self.cast.scene["how_many"]["fade_s"]
        up = self.wanted & (self.count > 4) & (np.repeat([g.block.steps for g in self.shoals], J.LANES) > SETTLE_S / self.step_s)
        self.light = np.clip(self.light + np.where(up, fade, np.where(self.wanted, 0, -fade)), 0, 1)
        now, k = clock.perf_counter(), self.tick % len(self.ticks)
        live = self.tick > len(self.ticks) and now - self.ticks[k] > .9 * len(self.ticks) * DT       # run by the clock, not as fast as it goes
        self.ticks[k] = now
        for b, shoal in enumerate(self.shoals):
            shoal.ahead -= DT
            if shoal.ahead < 0:
                if live and not shoal.ready():
                    self.late += 1
                    continue
                self._next(b)
                shoal.ahead = max(shoal.ahead + self.step_s, 0.0)          # behind by more than a step: it is slower for once, it does not hurry
        self.lit += (self.lamps - self.lit) * min(1.0, DT / 4.0)     # a lamp that moves with a larger tank goes there in some seconds
        self._dust()
        self._draw()

    def _draw(self) -> None:
        here = self._here()
        for b, shoal in enumerate(self.shoals):
            ids = here[here // J.LANES == b]
            if not len(ids):
                continue
            lanes, (at, w) = ids % J.LANES, shoal.weights()
            J.blend(shoal.steps, np.array(at), np.array(w), lanes, ids, self.out)
            self.middle[ids] = np.tensordot(w, shoal.mids[at], 1)[:, lanes].T
            o, ax = self.out[ids, :7, 3], shoal.axis[:, lanes]
            o[:, 0], o[:, 1], o[:, 2], o[:, 3] = self.sizes[ids] * CM, 100 * ax[1], 100 * ax[0], 100 * ax[2]
            o[:, 4], o[:, 5], o[:, 6] = 100 * self.light[ids], 100 * np.clip((SHUT - shoal.open[lanes]) / FOLD, 0, 1), 100 * self.own[ids]
            self.out[ids, :7, 3] = o
        light, grad = np.zeros(len(here)), np.zeros((len(here), 3))
        _lit(self.middle[here], self.home[here], self.lit, light, grad)
        self.out[here, 7, 3] = 40 * np.minimum(light, LIGHT_MOST)        # the lamp's light at its middle, and how it changes across it (x 10, a metre)
        self.out[here, 8:11, 3] = np.clip(10 * grad, -100, 100)

    # ------------------------------------------------------------------------------------------------ the dust

    def _reach(self) -> tuple[np.ndarray, np.ndarray]:
        """The water each window's specks fill: its tank, as far as anybody at the glass can see into it; half way each where two windows' meet."""
        lo, hi, self.reach = [], [], np.zeros(len(self.wins), np.int64)
        for n, w in enumerate(self.wins):
            k = self.reach[n] = int(np.argmin([self._in(np.array([w["x"], 0, w["y"]]) / J.UNIT_M, box) for box in self.walls]))
            b, wide = self.walls[k], 1 + self.boxes[k][3] / max(w["eye"][2], .3)
            x, y, a, c = w["x"] / J.UNIT_M, w["y"] / J.UNIT_M, w["w"] / J.UNIT_M * wide, w["h"] / J.UNIT_M * wide
            lo.append([max(b[0], x - a), b[2], max(b[4], y - c)])
            hi.append([min(b[1], x + a), b[3], min(b[5], y + c)])
        for i in range(len(lo) - 1):
            if hi[i][0] > lo[i + 1][0]:
                hi[i][0] = lo[i + 1][0] = (self.wins[i]["x"] + self.wins[i + 1]["x"]) / 2 / J.UNIT_M
        return np.array(lo), np.array(hi)

    def _specks(self, s: dict) -> None:
        n, r = SPECK_ROWS * WIDTH, self.rng
        self.lo, self.hi = self._reach()
        self.group = np.arange(n) * len(self.wins) // n           # each window has its share of the places
        self.speck, self.svel, self.sturn = r.uniform(self.lo[self.group], self.hi[self.group]), np.zeros((n, 3)), np.zeros((n, 3))
        self.big = r.random(n) ** 13                              # nearly all are very fine
        low, high, most = s["bright"]
        self.bright = np.minimum(r.uniform(low, high, n) * (1 + 2 * self.big), most)
        g = s["glint"]                                            # each one tumbles its own way, some fast; most are flakes that can glint
        self.tumble = np.stack([r.choice([-1, 1], n) * r.uniform(*g["turns"], n), r.uniform(0, 2 * np.pi, n), r.uniform(.3, 1.0, n), r.uniform(0, 2 * np.pi, n),
                                r.choice([-1, 1], n) * r.uniform(.4, .8, n) * r.uniform(*g["turns"], n), r.uniform(0, 2 * np.pi, n)], -1)
        self.shine = np.where(r.random(n) < g["flakes"], r.uniform(.35, 1.0, n), 0.0) * (1 + self.big)
        self.eyes = np.array([[w["x"], -1.5, w["y"] - .065] for w in self.wins])          # metres: across, depth, up. Where one stands at each window, not the viewer's own eye: the world is the same whoever looks
        self.live = np.stack([np.ones(n), r.uniform(0, s["life"][1], n)], -1)
        self.live[~self._shown(), :] = 0
        self.speck_rows = np.zeros((SPECK_ROWS, WIDTH, 4), np.float32)
        self._dust()

    def _shown(self) -> np.ndarray:
        """Which of the specks' places are in use: thinner in a larger tank, as many as the rows hold at most."""
        s = self.cast.scene["specks"]
        w = self.wins[0]
        one = w["w"] * w["h"] * 4 * self.cast.scene["tank"]["depth"] / J.UNIT_M ** 3
        size = np.bincount(self.group, minlength=len(self.wins))
        want = np.minimum(s["each"] * (np.prod(self.hi - self.lo, axis=1) / one) ** s["fill"], size)
        at = np.arange(len(self.group)) - np.concatenate([[0], np.cumsum(size)[:-1]])[self.group]
        return at < want[self.group]

    def _dust(self) -> None:
        ids = self._here()
        every = lambda name: np.concatenate([getattr(g, name) for g in self.shoals])[ids]       # noqa: E731
        rings, centre = every("rings"), every("centre")
        rings[:, :, :3] -= centre[:, None]
        J.stir_specks(self.speck, self.svel, self.sturn, self.live, self.big, self.lo, self.hi, self.group, every("at"), self.sizes[ids], every("swim"), rings,
                      every("nring"), J.WAVES, self.warm + self.t, self.tick, DT)
        dark = np.flatnonzero((self.live[:, 0] == 0) & (self.live[:, 1] < -.1))           # out for some ticks: it comes up somewhere else
        dark = dark[self._shown()[dark]] if len(dark) else dark
        if len(dark):
            g, life = self.group[dark], self.cast.scene["specks"]["life"]
            self.speck[dark] = self.rng.uniform(self.lo[g], self.hi[g])
            self.live[dark, 1] = self.rng.uniform(*life, len(dark))
            self.svel[dark] = self.sturn[dark] = 0
        g = self.cast.scene["specks"]["glint"]
        _shine(self.speck, self.live, self.bright, self.tumble, self.shine, self.group, self.reach, self.lit, self.eyes, np.array([g["sharp"], g["peak"]]),
               self.warm + self.t, self.speck_rows.reshape(-1, 4))

    # ------------------------------------------------------------------------------------------------ the interface

    def setting(self, name: str, value) -> None:
        """tank_size: 1 the size of the screen, to 3; how_many: animals in a tank the size of the screen, 1 to 24."""
        if name not in SETTINGS:
            raise ValueError(f"no setting {name!r}: one of {', '.join(SETTINGS)}")
        lo, hi = SETTINGS[name]
        value = min(max(float(value), lo), hi)
        if name == "tank_size":
            self.size = value
        else:
            self.each = int(round(value))
        self._tanks()
        self._people()
        self.lo, self.hi = self._reach()
        self.live[~self._shown(), 1] = np.minimum(self.live[~self._shown(), 1], 0)

    def event(self, name: str) -> bool:
        raise ValueError(f"no event {name!r}: nothing here is done on request")

    def set_night(self, level: float) -> None:
        """Their water is always dark: the hour changes nothing here."""
        self.night = float(level)

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        n, here = self.cast.n, self._here()
        rec = np.zeros(n, P.REC)
        rec["q"][:, 3] = 32767
        rec["p"] = self.middle[:, [1, 0, 2]] * CM
        flags = np.full(n, P.HIDDEN, np.uint8)
        flags[here] = np.where(self.new[here], P.TELEPORT, 0)
        rec["flags"] = flags
        groups = [(s["id"], self.cast.first[s["id"]], rec[self.cast.first[s["id"]]:self.cast.first[s["id"]] + s["capacity"]]) for s in self.cast.species]
        rows = [(int(i), shapes.JUMPED if self.new[i] else 0, None, self.out[i]) for i in here]
        rows += [(SPECK_ROW + k, 0, None, self.speck_rows[k]) for k in range(SPECK_ROWS)]
        self.new[here] = False
        return (P.pack_state(groups, (0.0,) * 8, seq=seq, time=time, epoch=epoch)
                + shapes.pack_shapes(rows, seq=seq, time=time, epoch=epoch, width=WIDTH))

    def in_view(self) -> list[int]:
        """How many bells' middles each window shows."""
        at, here = self.middle[self._here()] * J.UNIT_M, []
        for w in self.wins:
            e = w["eye"]
            k = e[2] / (e[2] + np.maximum(at[:, 1], 0))           # where the line to the eye goes through the glass
            x, y = e[0] + (at[:, 0] - e[0]) * k, e[1] + (at[:, 2] - e[1]) * k
            here.append(int(((np.abs(x - w["x"]) < w["w"]) & (np.abs(y - w["y"]) < w["h"])).sum()))
        return here

    def species(self) -> list[dict]:
        return self.cast.control_list()

    def report(self) -> dict:
        return {"active": int(self.wanted.sum()), "on": [], "night": self.night, "events": [], "tank_size": round(self.size, 2), "how_many": self.each,
                "tanks": [{"x": [round(float(b[0]), 2), round(float(b[1]), 2)], "y": [round(float(b[4]), 2), round(float(b[5]), 2)], "deep": round(float(b[3]), 2),
                           "animals": int((self.wanted & (self.home == k)).sum())} for k, b in enumerate(self.boxes)],
                "in_view": self.in_view(), "specks": int((self.live[:, 0] > 0).sum()), "steps_late": self.late}

    status = report


if __name__ == "__main__":                              # compile everything, and say what a tick costs
    w = World(seed=1)
    ms, begun = [], clock.perf_counter()
    for n in range(600):
        t = clock.perf_counter()
        w.step()
        w.message(n, n / 60)
        ms.append(1000 * (clock.perf_counter() - t))
        clock.sleep(max(begun + (n + 1) * DT - clock.perf_counter(), 0))
    print(f"{len(w._here())} animals: a tick {np.percentile(ms, 50):.2f} ms middling, {np.percentile(ms, 99):.2f} the hundredth, {w.late} steps late; {json.dumps(w.report())}")
