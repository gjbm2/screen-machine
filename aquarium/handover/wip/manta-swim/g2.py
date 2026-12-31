import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank.py',[
("            if not self._way_clear(i, do):\n","            if not getattr(a, \"judges\", False) and not self._way_clear(i, do):      # (one that looks for itself, when it gets there, has the wish either way)\n"),
("            if arg * a.pos[0] > 0:  ","            if arg * a.pos[0] > 0 and not getattr(a, \"judges\", False):  "),
])
put('bigtank_manta_swim.py',[
("    behind_yields, steady = True,","    judges = True                                  # it takes a wish whoever is at the glass just then: it gets there half a minute later, and looks first (_begin)\n    behind_yields, steady = True,"),
("self.nearing, self.mind.aim = True, np.array([self.mind.rng.uniform(.6 * self.room[0], .6 * self.room[1]), self.glass - 3.0])",
 "s = 1.0 if self.pos[0] < 0 else -1.0             # (on a slant, towards the emptier side: come nose on it had to be turned from the glass by the walls' rule)\n                    self.nearing, self.mind.aim = True, np.array([float(np.clip(self.pos[0] + s * self.mind.rng.uniform(.7, 1.3) * (self.glass - 3.0 - self.pos[2]), .75 * self.room[0], .75 * self.room[1])), self.glass - 3.0])"),
("FAR_FROM_GLASS = 6.0 ","FAR_FROM_GLASS = 8.0 "),
])
