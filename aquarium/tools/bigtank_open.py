"""How an animal of the big tank finds its way: no course, no ring. It keeps going, its heading wanders a little, and it sees where the open water
is. `way` looks along a fan of curves it could swim from here and says how fast to turn now: early and gently from a wall far off, harder from a
near one, to the side with more water, going on with the turn it is in rather than dithering. `keen` is how strongly it likes the lit water at the
front. Rounds, lanes and passes along the glass come out of that and the walls; nothing here knows of a window. One row of numbers a kind:
sharpest (rad/s, the hardest turn it cruises with), clear (metres its middle keeps from a wall), sight (seconds ahead: at least the time it takes to turn right round, or one at
a wall does not see that turning helps), keen.
How often that brings it to the front: aquarium/tools/bigtank_open.py run as a program (points without bodies, minutes in a moment)."""
import numpy as np
from numba import njit

ROOM = (-10.5, 10.5, -15.0)                  # x0, x1, z at the back, metres: only what an animal has before the world tells it (`animal.room`, which
#                                              may change at any time: the tank's size is a setting). The glass is z = 0

LATER = .15                                  # ... and a later one, against the same turn now: it goes on straight while it can
GENTLE, EASY = .08, .40                      # rad/s, a turn it makes without a thought (a circle of ten metres); how much it dislikes a harder one
UNDO = .03                                   # rad/s each second: how fast a turn one way can be undone before one the other way begins (seen: .12 in 5 s)
SHUN = .5                                    # how much it dislikes a gentle turn towards an animal that is in the way there
WALL = 3.0                                   # how much it minds water too near a wall, against everything else it likes


@njit(cache=True)
def _effort(k):
    """How much it dislikes a turn: by how much it turns, however slowly (by its square, one endless gentle curve was better than a straight and a
    turn, and it circled), and more for a hard one."""
    k = abs(k) / GENTLE
    return k + .4 * max(k - 2.0, 0.0) ** 2


@njit(cache=True)
def _answer(r, to, dt, lag, undo=UNDO):
    """How fast it is turning a moment later. Out of a turn into the other way it must first roll back level: that goes at UNDO, whatever it asks."""
    if r * to < 0 and abs(r) > .01:
        return r - np.sign(r) * min(undo * dt, abs(r))
    return r + (to - r) * min(dt / lag, 1.0)


@njit(cache=True)
def way(x, z, yaw, speed, now, wander, sharpest, clear, sight, keen, x0, x1, back, w, lag, shun=0.0):
    """The turn it wants, rad/s, positive to its right (yaw 0 faces away from the glass, -z; 90 degrees is +x). `now`: the turn it wanted last;
    `wander`: where its own mind drifts (Mind.wander); `w`: how fast it is
    really turning, and `lag`: the seconds its body takes to answer, so that it does not count on turns it cannot make. `shun`: another animal keeps it from
    turning to that side (1 its right, -1 its left): it goes round the other way."""
    best, turn, n, dt = -1e9, 0.0, 17, .8
    drift = min(max(wander, -GENTLE), GENTLE)
    for i in range(n + 24):
        # a turn begun now, of every size; or on as its own mind drifts for a while and then round. (With only the first kind, straight on always
        # ended in a wall some seconds off, and it circled without end in the middle)
        if i < n:
            k = then = sharpest * (2.0 * i / (n - 1) - 1) * abs(2.0 * i / (n - 1) - 1) ** .5
            wait = 0.0
        else:
            j = i - n
            k, wait, then = drift, 3.0 * (1 + j // 6), sharpest * (1.0 if j % 2 else -1.0) * (.35 + .25 * (j % 6 // 2))
        px, pz, h, t, r, good, share, worst = x, z, yaw, 0.0, w, 0.0, 0.0, 0.0
        while t < sight:
            to = k if t < wait else then if abs(h - yaw) < 2.8 else 0.0                    # round as far as it needs, then on
            r = _answer(r, to, dt, lag)
            h += r * dt
            px += np.sin(h) * speed * dt
            pz -= np.cos(h) * speed * dt
            t += dt
            far = 1.0 - .6 * t / sight                               # what is near counts for more
            room = min(-.1 - pz, pz - back, px - x0, x1 - px) - clear
            good += far * keen / (1 + (px / 7) ** 2 + ((pz + 3) / 5) ** 2)
            share += far
            worst = max(worst, far * (np.exp(-room / .4) if room > 0 else 1.0 - 3 * room))      # (its worst moment, not the average: a brush with a wall counts)
        v = good / share - WALL * worst - EASY * (_effort(k - drift) + (LATER * _effort(then) if i >= n else 0.0) + .3 * _effort(k - now))
        first = k if i < n or wait > 3.5 else then                   # (what it does in the next seconds, on the side that is taken)
        v -= SHUN * max(shun * first, 0.0) / GENTLE
        if v > best:
            best, turn = v, k
    return turn


@njit(cache=True)
def last(x, z, yaw, speed, w, hard, lag, long, wing, x0, x1, back, first=0.0, hold=0.0, undo=UNDO):
    """(left, right): the least water, metres, it would have between itself and the walls it is making for, if it turned as hard as it can to
    that side from now until it makes for them no more. Below nothing it would touch. With `hold`: if it first did what it means to, the turn
    `first`, for that many seconds, and only then turned away: whether it could still get out of what it is about to do. `long`: from its middle to its nose; `wing`: across, to
    its wing's end. `undo`: how fast it undoes a turn, if not as UNDO says."""
    a = b = near = 9.0
    t = 0.0
    while t < hold:
        w = _answer(w, first, .35, lag, undo)
        yaw += w * .35
        sn, cs = np.sin(yaw), np.cos(yaw)
        x, z, t = x + sn * speed * .35, z - cs * speed * .35, t + .35
        if cs < 0:
            near = min(near, -z - .1 + cs * long - abs(sn) * wing)
        else:
            near = min(near, z - back - cs * long - abs(sn) * wing)
        if sn > 0:
            near = min(near, x1 - x - sn * long - abs(cs) * wing)
        else:
            near = min(near, x - x0 + sn * long - abs(cs) * wing)
    lean = yaw + .5 * w * lag                                        # (where the turn it is in will have brought it)
    front, rear = min(np.cos(yaw), np.cos(lean)) < .1, max(np.cos(yaw), np.cos(lean)) > -.1
    right, left = max(np.sin(yaw), np.sin(lean)) > -.1, min(np.sin(yaw), np.sin(lean)) < .1
    for side in (-1, 1):
        px, pz, h, t, r, least = x, z, yaw, 0.0, w, near
        f, e, g, l = front, rear, right, left
        while t < 14.0 and (f or e or g or l):
            r = _answer(r, side * hard, .35, lag, undo)
            h += r * .35
            sn, cs = np.sin(h), np.cos(h)
            px, pz, t = px + sn * speed * .35, pz - cs * speed * .35, t + .35
            if f:
                least = min(least, -pz - .1 - max(-cs, 0.0) * long - abs(sn) * wing)
            if e:
                least = min(least, pz - back - max(cs, 0.0) * long - abs(sn) * wing)
            if g:
                least = min(least, x1 - px - max(sn, 0.0) * long - abs(cs) * wing)
            if l:
                least = min(least, px - x0 - max(-sn, 0.0) * long - abs(cs) * wing)
            # a wall is dealt with once it goes away from it and is turning further away
            f, e = f and (cs < 0 or sn * r > 0), e and (cs > 0 or sn * r < 0)
            g, l = g and (sn > 0 or cs * r > 0), l and (sn < 0 or cs * r < 0)
        if side < 0:
            a = least
        else:
            b = least
    return a, b


class Mind:
    """The part of an animal's mind that finds the way. Ask `turn` ten times a second or so."""

    def __init__(self, seed, sharpest, clear, sight=12.0, keen=.5, wander=.25, tau=9.0, lag=1.2, cross=0.0, every=50.0):
        """`cross`: rad/s, how hard it turns when now and then (`every` seconds, about, and 20) it feels like going across: in towards the open middle, over
        it, and round the other way after. 0: it never does. Left to the walls alone it goes round one way for ever, for a wall is always on its
        outer side; and a room of 23 m has no long straights in it for a body whose easy circle is 11 m (checks/circles.py)."""
        self.rng = np.random.default_rng(seed)
        self.sharpest, self.clear, self.sight, self.keen, self.sd, self.tau, self.lag = sharpest, clear, sight, keen, wander * sharpest, tau, lag
        self.drift, self.now = float(self.rng.normal()) * self.sd, 0.0
        self.cross, self.every, self.over, self.next, self.other, self.aim = cross, every, 0.0, float(self.rng.uniform(5, 20 + every)), 0.0, np.zeros(2)

    def turn(self, pos, yaw, speed, dt, room=ROOM, eager=1.0, w=0.0, shun=0.0):
        """`dt`: since it was last asked. `room`: the walls as they are now; one that finds itself outside swims back in. `eager`: how much more than usual it likes the front just now (an urge)."""
        self.drift += -self.drift * dt / self.tau + self.sd * np.sqrt(2 * dt / self.tau) * self.rng.standard_normal()
        if self.cross:
            self.next -= dt
            self.other *= 1 - min(dt / 12.0, 1.0)                     # for a while after it does not care to turn back the old way
            if self.next < 0 and not self.over and abs(w) > .05:
                self.over, self.other, self.next = 14.0, float(np.sign(w)), 20.0 + float(self.rng.exponential(self.every))
                self.aim = np.array([.5 * (room[0] + room[1]) + self.rng.uniform(-2, 2), .5 * room[2] + self.rng.uniform(-2, 2)])
            if self.over:
                gx, gz = self.aim[0] - pos[0], self.aim[1] - pos[2]
                self.over = 0.0 if np.hypot(gx, gz) < 2.5 or eager > 1 else max(self.over - dt, 0.0)
                off = (float(np.arctan2(gx, -gz)) - yaw + np.pi) % (2 * np.pi) - np.pi
                self.now = float(np.clip(.6 * off, -self.cross, self.cross))
                if shun * self.now <= 0:                              # (not towards another animal that is in the way there: then as it goes otherwise)
                    return self.now
            shun = float(np.clip(shun + self.other * (abs(self.other) > .3), -1, 1))
        self.now = way(float(pos[0]), float(pos[2]), float(yaw), float(speed), self.now, self.drift, self.sharpest, self.clear, self.sight, self.keen * eager,
                       float(room[0]), float(room[1]), float(room[2]), float(w), self.lag, float(shun))
        return self.now


def points(kind, room=ROOM, seeds=12, minutes=10, speed=.75):
    """Bodiless swimmers with this mind: (share of time in one of two windows, close passes of a window (within 3 m) in ten minutes, share of
    time within 4 m of the glass, its nearest, how even its turning is left to right, net rounds one way in ten minutes, share of time turning harder than .15 rad/s, share nearly straight)."""
    out = []
    for s in range(seeds):
        r = np.random.default_rng(s); m = Mind([s, 1], **kind); p = np.array([r.uniform(-3, 3), 0, r.uniform(-9, -6)]); yaw, w, dt = r.choice([-1, 1]) * np.pi / 2 * r.uniform(.8, 1.2), 0.0, .1
        n = int(minutes * 600); T = np.zeros((n, 4))
        for i in range(n):
            w += (m.turn(p, yaw, speed, dt, room, w=w) - w) * dt / m.lag; yaw += w * dt
            p += np.array([np.sin(yaw), 0, -np.cos(yaw)]) * speed * dt; T[i] = p[0], p[2], w, yaw
        seen = np.zeros(n, bool)
        for x0 in (-1.99, 1.99): seen |= np.abs(T[:, 0] - x0) < .83 * (1.5 - T[:, 1]) / 1.5
        close = seen & (T[:, 1] > -3)
        out.append((seen.mean(), (np.diff(close.astype(int)) == 1).sum() * 10 / minutes, (T[:, 1] > -4).mean(), -T[:, 1].max(), (T[:, 2] > 0).mean(), abs(T[-1, 3] - T[0, 3]) / 2 / np.pi * 10 / minutes, np.abs(T[:, 0]).max(), T[:, 1].min(), (np.abs(T[:, 2]) > .15).mean(), (np.abs(T[:, 2]) < .05).mean()))
    return np.array(out)


if __name__ == "__main__":
    print("sight keen wander tau | in a window % | close passes /10 min | within 4 m of the glass % | nearest m | right % | net rounds | turning over .15 % | nearly straight % | furthest aside, back")
    for room in (ROOM, (-16., 16., -19.)):
        print("the tank %s" % (room,))
        for sight, keen, wander, tau in ((17, .4, .7, 12), (17, .4, .4, 15), (17, .2, .4, 15), (14, .3, .4, 15)):
            q = points(dict(sharpest=.22, clear=1.9, sight=sight, keen=keen, wander=wander, tau=tau, lag=2.8), room, seeds=8); m = q.mean(0)
            print("%4.0f %4.2f %5.2f %4.0f | %3.0f | %4.1f (%.0f..%.0f) | %3.0f | %.2f | %3.0f | %.1f | %3.0f | %3.0f | %.1f %.1f" % (
                sight, keen, wander, tau, 100 * m[0], m[1], q[:, 1].min(), q[:, 1].max(), 100 * m[2], q[:, 3].min(), 100 * m[4], m[5], 100 * m[8], 100 * m[9], q[:, 6].max(), q[:, 7].min()), flush=True)
