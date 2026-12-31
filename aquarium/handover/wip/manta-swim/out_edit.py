s0=open('/tmp/claude-1000/s/509632751876/scratchpad/manta/round_edit.py').read()
exec(s0[:s0.index("put('aquarium/tools/bigtank_manta.py'")])
P='aquarium/tools/bigtank_manta_swim.py'; s=open(P).read()
def sub(a,b,c=1):
    global s
    assert s.count(a)==c,(a[:70],s.count(a)); s=s.replace(a,b)
# ---- the order: others first, then the walls with the last word on the turn, but knowing the others
a=s.index("        # THE WALLS again, all four: if even"); b=s.index("        # THE OTHERS: the tank's one look ahead"); c=s.index("        climb = max(climb, -.45 + .40 * float(np.clip((max(abs(turn)")
d=s.index("        # THE SAND AND THE SURFACE, the same: where it is going")
walls, others, caps = s[a:b], s[b:c], s[c:d]
def cut(t, x, y):
    assert t.count(x)==1,(x[:60],t.count(x)); return t.replace(x,y)
others=cut(others, '''            if wall > 0 and pushed:                     # and if that turn would meet nobody, the wall it is
                kept = getattr(self.ahead, "kept", None)
                free = 1.0 if kept is None else float(np.clip((kept[id(self)][6] - .4) / .4, 0, 1))
                turn += wall * free * (side * TURN_MOST - turn)
''','')
others=cut(others, '''        # What it wants, a turn away from a wall as well, is weighed there with everybody else in view. (The walls had the last word: two mantas,
        # each turned away from a wall it still had four metres to, were steered into one another)
''','')
walls=cut(walls, 'O.last(*me, self.steering[0], HOLD, UNDO)','O.last(*me, float(np.clip(_makes(turn), -HARD, HARD)), HOLD, UNDO)')
walls=cut(walls, '''        self.way_out = side if wall > 0 else 0.0
''','''        # Which side, and over or under whom: weighed against where everybody will be. (It took the side with most water, knowing nobody: two mantas,
        # each turned from a wall it still had four metres to, were steered into one another. And the look ahead by itself lets a wall wait too
        # long for a body this slow: given the last word it let one swim straight at the glass from five metres)
        if wall > 0 and hasattr(self.ahead, "animals"):
            if not self.way_out or self.looks % 6 == 0:
                self.out = self._out(clear, side, spared, climb)
            side, over_them = self.out
            climb = over_them if abs(over_them) > .01 else climb
        self.way_out = side if wall > 0 else 0.0
''')
s=s[:a]+others+caps+walls+s[d:]
sub('        self.way_out = 0.0 ','        self.out = 0.0, 0.0                                          # that side, and the climb past the others, as last weighed (_out)\n        self.way_out = 0.0 ')
sub('    def _ground(self):','''    def _out(self, clear, side, spared, climb):
        """(side, climb): the hard turn away from a wall that meets the others least. A side the walls leave no water on is weighed only if the other is no better."""
        a, tracks, sizes, share = self, [], [], []
        mine = np.array(A_._sizes(tuple(map(float, a.half)), a.pitch, a.bank)); reach = float(a.speed) * A_.SEEN + mine.max()
        for o in self.ahead.animals:
            if o is a or np.linalg.norm(o.pos - a.pos) > reach + o.speed * A_.SEEN + max(o.half) + 1.0:
                continue
            ot, oc = getattr(o, "steering", (o.w, o.pitch)); t = np.empty((A_.TRACK, 4))
            A_._track(tuple(map(float, o.pos)), float(o.yaw), float(o.pitch), float(o.w), float(o.speed), float(ot), float(oc), float(o.lag), A_.KEEPS, t)
            tracks.append(t); sizes.append(A_._sizes(tuple(map(float, o.half)), o.pitch, o.bank))
        r, (x, _, z) = self.ahead.rocks, a.pos
        r = r[(r[:, 0] - x < reach) & (x - r[:, 1] < reach) & (r[:, 4] - z < reach) & (z - r[:, 5] < reach)]
        short = [max(spared - c, 0.0) for c in clear]                # metres too little to each side
        return _best_out(tuple(map(float, a.pos)), float(a.yaw), float(a.pitch), float(a.w), float(a.speed), HARD_LAG, mine, HARD, a.steepest, float(short[0]), float(short[1]),
                         float(side), float(self.way_out), float(self.out[1]), np.array(tracks) if tracks else np.empty((0, A_.TRACK, 4)), np.array(sizes, float).reshape(-1, 3),
                         self.ahead.sand, self.ahead.air, r)

    def _ground(self):''')
sub('class SwimManta(B.Manta):','''@njit(cache=True)
def _best_out(pos, yaw, pitch, w, speed, lag, size, hard, steepest, short0, short1, side, was, climbed, tracks, sizes, sand, air, rocks):
    best, take, over = 1e18, side, 0.0
    mine = np.empty((A_.TRACK, 4))
    for s in (-1.0, 1.0):
        short = short0 if s < 0 else short1
        for c in A_.CLIMBS:
            climb = c * steepest
            total = 6.0 * short + (.6 if was != 0 and s != was else 0.0) + (.2 if s != side else 0.0) + .4 * c * c + .2 * ((climb - climbed) / steepest) ** 2
            A_._track(pos, yaw, pitch, w, speed, s * hard, climb, lag, 8.0, mine)
            for j in range(len(tracks)):
                worst = 0.0
                for k in range(A_.TRACK):
                    dx, dy, dz = mine[k, 0] - tracks[j, k, 0], mine[k, 1] - tracks[j, k, 1], mine[k, 2] - tracks[j, k, 2]
                    far = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
                    if far > 7.0:
                        continue
                    gap = far - A_._reach(size, mine[k, 3], dx / far, dy / far, dz / far) - A_._reach(sizes[j], tracks[j, k, 3], dx / far, dy / far, dz / far)
                    want = A_.WATER + A_.UNSURE * k * A_.STEP
                    if gap < want:
                        worst = max(worst, min((want - gap) / want, 3.0) ** 2 * np.exp(-k * A_.STEP / 6.0))
                total += A_.YIELD * worst
            for k in range(A_.TRACK):
                bad = max(sand + A_.SAND + size[1] - mine[k, 1], 0.0) + max(mine[k, 1] + size[1] + A_.SAND - air, 0.0)
                if len(rocks):
                    bad += A_._into(mine[k, 0], mine[k, 1], mine[k, 2], mine[k, 3], size, rocks)
                total += 2.0 * bad * np.exp(-k * A_.STEP / 3.0) * A_.STEP
            if total < best:
                best, take, over = total, s, climb
    return take, over


class SwimManta(B.Manta):''')
sub('from aquarium.tools import bigtank_behave as B, bigtank_open as O ','from aquarium.tools import bigtank_ahead as A_, bigtank_behave as B, bigtank_open as O ')
# ---- no steep climb while nothing is close
sub('            climb, glide = max(climb, sand * .45), False\n','            climb, glide = max(climb, .18 * min(2 * sand, 1.0) + .27 * max(2 * sand - 1, 0.0) * float(np.clip((.25 - under) / .25, 0, 1))), False     # (steep only when it is nearly there: after a steep climb its nose stays up for seconds, and with it up it cannot turn)\n')
# ---- not put down low over a ledge
sub('            m.rocks = np.array([r for r in tank.get("rocks") or ()], float).reshape(-1, 6)\n','''            m.rocks = np.array([r for r in tank.get("rocks") or ()], float).reshape(-1, 6)
            m.pos[1] = max(m.pos[1], m._ground() + .5 * m.span * .5 + .25 + OVER_ROCK * (len(m.rocks) > 0))      # (put low over a ledge it began with its steepest climb)
            self.swim.X[mantas.index(m), 1] = m.pos[1]
''')
q='aquarium/tools/.manta_new'; open(q,'w').write(s); py_compile.compile(q,cfile='/tmp/claude-1000/s/509632751876/scratchpad/manta/x.pyc',doraise=True); os.replace(q,P); print('in')
