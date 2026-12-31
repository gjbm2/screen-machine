import sys; sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/manta')
from put import put
put('bigtank_ahead.py',[
("worst = max(worst, (min(much, 3.0) ** 2 + deep * max(much - 3.0, 0.0)) * np.exp(-k * STEP / 6.0))      # (`deep`: how it goes on growing. Without it a deep meeting costs the same whatever it does, and it does nothing)",
 "worst = max(worst, (min(much, 3.0) ** 2 + (deep if share[j] >= 1.0 else 0.0) * max(much - 3.0, 0.0)) * np.exp(-k * STEP / 6.0))      # (`deep`: how it goes on growing for one it gives way to. Without it a deep meeting costs the same whatever it does, and it does nothing; for one that gives way to it, it dived from a fast shark into a fish below)"),
])
put('bigtank_manta_swim.py',[
("        if lid > 0:\n            climb = min(climb, .15 - lid * .45)\n",
 "        if lid > 0:\n            climb = min(climb, .15 - lid * .45)\n            climb = max(climb, -.45 + .40 * float(np.clip((max(abs(turn), abs(self.bank) / 2.5) - .16) / .10, 0, 1)))      # (nor here: banked 79 degrees in a hard turn under the surface it was asked down, and spiralled into a ledge)\n"),
])
