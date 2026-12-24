"""What gets a manta that has stopped going again, and round: from rest in open water, wings set by hand. Heading and way made after 5, 10, 15 s."""
import numpy as np
from bench import fly
rows = [(1, 0, .36, 0), (1, 0, .5, 0), (1, 0, .7, 0), (.7, .3, .36, 0), (.7, .3, .5, 0), (1, .3, .5, 0), (.45, .3, .3, 0), (.45, .3, .5, 0), (.45, .3, .7, 0), (.6, .5, .5, 0), (1, .8, .5, 0), (1, .3, .5, .3), (1, .3, .5, -.3), (1, .3, .5, .15), (.6, .5, .7, 0), (1, 0, .5, .3)]
n = len(rows); amp, lean, hz, twist = (np.array([r[k] for r in rows]) for k in range(4))
def program(t, mo): mo.fixed[:] = hz; mo.hz[:] = hz
def hands(m): m.s.left[:], m.s.right[:], m.s.roll_trim[:], m.s.pitch_trim[:] = amp + lean, amp - lean, twist, 0
L = fly(n, 16, program, hands=hands, at_rest=True)
for j, r in enumerate(rows):
    print("size %.2f lean %.2f rate %.2f twist %+.2f |" % r, "; ".join("%2d s: head %+4.0f speed %+.2f went %.2f m roll %+4.0f pitch %+3.0f" % (s, np.degrees(L["head"][s * 60 - 1, j]), L["u"][s * 60 - 1, j],
          np.hypot(L["x"][s * 60 - 1, j], L["z"][s * 60 - 1, j]), np.degrees(L["roll"][s * 60 - 1, j]), np.degrees(L["pitch"][s * 60 - 1, j])) for s in (5, 10, 15)))
