import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank_manta_swim.py',[
("short0, short1, side, was, climbed, tracks, sizes, sand, air, rocks):","short0, short1, side, was, climbed, tracks, sizes, sand, air, rocks, shares):"),
("                        worst = max(worst, (min(much, 3.0) ** 2 + DEEP * max(much - 3.0, 0.0)) * np.exp(-k * A_.STEP / 6.0))\n                total += A_.YIELD * worst",
 "                        worst = max(worst, (min(much, 3.0) ** 2 + (DEEP if shares[j] >= 1.0 else 0.0) * max(much - 3.0, 0.0)) * np.exp(-k * A_.STEP / 6.0))\n                total += A_.YIELD * shares[j] * worst"),
("            tracks.append(t); sizes.append(A_._sizes(tuple(map(float, o.half)), o.pitch, o.bank))\n",
 "            tracks.append(t); sizes.append(A_._sizes(tuple(map(float, o.half)), o.pitch, o.bank))\n            # (who gives way, as in the look ahead: two mantas out of the same corner, each weighing the other as fully, both rose, side by side)\n            way = (o.pos - a.pos) / max(float(np.linalg.norm(o.pos - a.pos)), 1e-6)\n            share.append(1.0 if (o.rank, id(o)) > (a.rank, id(a)) or (-float(way @ a.A[:, 2]) > .5 and -float(way @ o.A[:, 2]) > .2) else A_.LESS)\n"),
("                         self.ahead.sand, self.ahead.air, r)","                         self.ahead.sand, self.ahead.air, r, np.array(share, float))"),
])
