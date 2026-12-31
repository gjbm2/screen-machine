import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank_manta_swim.py',[
("EAGER, PATIENCE = 6.0, 60.0 ","EAGER, PATIENCE = 6.0, 100.0 "),
("            self._way = self.mind.turn(self.pos, self.yaw, self.speed, .1, self.room, eager, self.w, self.shun)\n",
"""            self._way = self.mind.turn(self.pos, self.yaw, self.speed, .1, self.room, eager, self.w, self.shun if not self.nearing or abs(self.shun) > .5 else 0.0)
            if self.nearing:
                self._way = float(np.clip(self._way, -NEARING_TURN, NEARING_TURN))
"""),
("FAR_FROM_GLASS = 6.0 ","NEARING_TURN = .17                              # rad/s: it comes round for the glass no harder than this\nFAR_FROM_GLASS = 6.0 "),
])
put('bigtank_manta_swim.py',[
(" + .4 * c * c + .2 * ((climb - climbed) / steepest) ** 2 + (4.0 if climb < -.01 else 0.0)"," + 1.5 * (c - RISES) ** 2 + .2 * ((climb - climbed) / steepest) ** 2 + (4.0 if climb < -.01 else 0.0)"),
("            if self.pos[1] < self.top - reach - .5 and over_them > -.01:\n                climb = max(climb, RISING)\n",""),
("checks/ahead_of_turn.py. So it rises out of it)\n","checks/ahead_of_turn.py. So it would rather rise out of it, RISES, unless that is at somebody)\n"),
("RISING = .15                                    # radians it asks its nose up in a hard turn from a wall\n","RISES = .75                                     # the share of its steepest climb it likes best in a hard turn from a wall\n"),
("            climb = over_them if abs(over_them) > .01 else climb\n","            climb = over_them\n"),
("    behind_yields = True\n","    behind_yields, steady = True, STEADY           # its look ahead: coming up on another from behind it gives way; and it keeps to the side it chose\n"),
("SHORT, CHANGE = 20.0, 8.0 ","STEADY = 8.0                                    # how much more than the others it keeps to a dodge once chosen: two mantas swapped sides five times in six seconds, and met\nSHORT, CHANGE = 20.0, 8.0 "),
])
put('bigtank_ahead.py',[
("tracks, sizes, share, room, sand, air, rocks):\n    \"\"\"(turn, climb, how near","tracks, sizes, share, room, sand, air, rocks, steady=1.0):\n    \"\"\"(turn, climb, how near"),
(" + .3 * ((t - last_t) / hardest) ** 2 + .2 * ((c - last_c) / steepest) ** 2"," + steady * .3 * ((t - last_t) / hardest) ** 2 + steady * .2 * ((c - last_c) / steepest) ** 2"),
("np.array(share, float), np.array(a.room, float), self.sand, self.air, r)","np.array(share, float), np.array(a.room, float), self.sand, self.air, r, float(getattr(a, \"steady\", 1.0)))"),
])
