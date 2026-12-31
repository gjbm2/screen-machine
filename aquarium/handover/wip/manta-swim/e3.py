import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank_manta_swim.py',[
('"roll_first": 1.0','"roll_first": 0.0'),
(" + .4 * c * c + .2 * ((climb - climbed) / steepest) ** 2"," + .4 * c * c + .2 * ((climb - climbed) / steepest) ** 2 + (4.0 if climb < -.01 else 0.0)"),
("            climb = over_them if abs(over_them) > .01 else climb\n",
 "            climb = over_them if abs(over_them) > .01 else climb\n            # (Its hardest turn takes 2.5 m of water with its nose asked up a little, 3.3 level, 3.9 going down: checks/ahead_of_turn.py. So it rises out of it)\n            if self.pos[1] < self.top - reach - .5 and over_them > -.01:\n                climb = max(climb, RISING)\n"),
("CHANGE = 3.0 ","RISING = .15                                    # radians it asks its nose up in a hard turn from a wall\nCHANGE = 3.0 "),
])
