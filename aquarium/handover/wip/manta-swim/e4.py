import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank_ahead.py',[
("            share.append(1.0 if (o.rank, id(o)) > (a.rank, id(a)) else LESS)\n",
"""            mine_to = 1.0 if (o.rank, id(o)) > (a.rank, id(a)) else LESS
            if getattr(a, "behind_yields", False):               # coming up on one from behind it gives way, whoever ranks higher: the one in front cannot see it, or get away
                way = (o.pos - a.pos) / max(float(np.linalg.norm(o.pos - a.pos)), 1e-6)
                before, after = -float(way @ a.A[:, 2]), -float(way @ o.A[:, 2])
                mine_to = 1.0 if before > .5 and after > .2 else mine_to
            share.append(mine_to)
"""),
])
put('bigtank_manta_swim.py',[
("total = 6.0 * short + (CHANGE","total = SHORT * short + (CHANGE"),
("CHANGE = 3.0                                    # what changing sides on the way out from a wall costs, in the look ahead's units: half a metre of water","SHORT, CHANGE = 20.0, 8.0                       # what a metre too little before a wall costs on the way out from it, in the look ahead's units, and changing sides: a wall is\n                                                # certain, a meeting eight seconds off is not (at 6 it swam at a wall it was turning away from, for an animal it might have met)"),
("    sees_others = True ","    behind_yields = True\n    sees_others = True "),
])
