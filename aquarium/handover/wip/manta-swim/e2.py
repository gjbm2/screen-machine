import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank_manta_swim.py',[
('OVER_ROCK = .35 ','CHANGE = 3.0                                    # what changing sides on the way out from a wall costs, in the look ahead'"'"'s units: half a metre of water\nLEANS = 1.0                                     # radians it leans in the hardest turn it makes: what it needs of water over the sand and the ledges for one\nOVER_ROCK = .70 '),
# the side holds: half a metre of water has to speak for the other, not a grazing look
("total = 6.0 * short + (.6 if was != 0 and s != was else 0.0)","total = 6.0 * short + (CHANGE if was != 0 and s != was else 0.0)"),
("def _best_out(pos, yaw, pitch, w, speed, lag, size, hard,","def _best_out(pos, yaw, pitch, w, speed, lag, size, over, hard,"),
("    best, take, over = 1e18, side, 0.0\n    mine = np.empty","    best, take, best_climb = 1e18, side, 0.0\n    mine = np.empty"),
("                bad = max(sand + A_.SAND + size[1] - mine[k, 1], 0.0) + max(mine[k, 1] + size[1] + A_.SAND - air, 0.0)","                bad = max(sand + A_.SAND + over[1] - mine[k, 1], 0.0) + max(mine[k, 1] + over[1] + A_.SAND - air, 0.0)"),
("A_._into(mine[k, 0], mine[k, 1], mine[k, 2], mine[k, 3], size, rocks)\n                total += 2.0","A_._into(mine[k, 0], mine[k, 1], mine[k, 2], mine[k, 3], over, rocks)\n                total += 2.0"),
("                best, take, over = total, s, climb\n    return take, over","                best, take, best_climb = total, s, climb\n    return take, best_climb"),
("float(a.speed), HARD_LAG, mine, HARD, a.steepest,","float(a.speed), HARD_LAG, mine, np.array(A_._sizes(tuple(map(float, a.half)), a.pitch, max(abs(a.bank), LEANS))), HARD, a.steepest,"),
("            if not self.way_out or self.looks % 6 == 0:\n                self.out","            if not self.way_out or self.looks % 12 == 0:\n                self.out"),
])
