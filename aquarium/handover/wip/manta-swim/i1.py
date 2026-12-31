import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank_ahead.py',[
("rocks, steady=1.0):\n","rocks, steady=1.0, deep=0.0):\n"),
("worst = max(worst, min((want - gap) / want, 3.0) ** 2 * np.exp(-k * STEP / 6.0))","much = (want - gap) / want\n                        worst = max(worst, (min(much, 3.0) ** 2 + deep * max(much - 3.0, 0.0)) * np.exp(-k * STEP / 6.0))      # (`deep`: how it goes on growing. Without it a deep meeting costs the same whatever it does, and it does nothing)"),
("float(getattr(a, \"steady\", 1.0)))","float(getattr(a, \"steady\", 1.0)), float(getattr(a, \"deep\", 0.0)))"),
])
put('bigtank_manta_swim.py',[
("                        worst = max(worst, min((want - gap) / want, 3.0) ** 2 * np.exp(-k * A_.STEP / 6.0))","                        much = (want - gap) / want\n                        worst = max(worst, (min(much, 3.0) ** 2 + DEEP * max(much - 3.0, 0.0)) * np.exp(-k * A_.STEP / 6.0))"),
("    behind_yields, steady = True,","    deep = DEEP\n    behind_yields, steady = True,"),
("STEADY = 2.5 ","DEEP = 6.0                                      # a meeting it cannot quite avoid goes on costing more the deeper it is: two mantas sure to overlap by 1.7 m did nothing, for every way out cost the same\nSTEADY = 2.5 "),
("        self.way += (_asks(self._way) - self.way) * (1 / 60 / .6)\n",
"""        self.way += (_asks(self._way) - self.way) * (1 / 60 / .6)
        # (there, it slants in to it and follows it: left to its mind it went along four metres off, and forgot)
        if self.plan and self.plan[0][1] in ("sweep", "climb") and self.pos[2] > self.glass - 6.5 and abs(_inward(self.yaw)) < 1.0:
            s = 1.0 if np.sin(self.yaw) >= 0 else -1.0
            if (self.room[1] - self.pos[0] if s > 0 else self.pos[0] - self.room[0]) > 5.0:
                return s * (np.pi / 2 + float(np.clip(.25 * (self.glass - .5 * self.span - .9 - self.pos[2]), -.3, .5)))
"""),
("-1.5 < s * (o.pos[0] - x) < 7.0 for o in others)","-1.5 < s * (o.pos[0] - x) < 5.5 for o in others)"),
])
