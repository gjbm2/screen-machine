"""patch_rates.py folder : item 3, the others forecast a swimming manta from what its body is doing (its turn rate, its pitch and pitch rate), not
from the asks its mind keeps changing. Applied to <folder>/bigtank_manta_swim.py in place."""
import sys
p = sys.argv[1] + "/bigtank_manta_swim.py"; s = open(p).read()
a = '''        self.steering = float(np.clip(_makes(turn), -HARD, HARD)), float(np.clip(climb, -.5, 1.1))      # what the others are to count on
'''
b = '''        # (what the others are to count on is what its body is doing, set after each stroke by the water: from its asks, which change, two
        # mantas forecast each other from turns neither then flew, and both dodged the same way, or neither)
'''
c = '''            m.slide = float(sw.xi[j, :3] @ sw.R[j][:, 0])
'''
d = '''            m.slide = float(sw.xi[j, :3] @ sw.R[j][:, 0])
            m.steering = float(np.clip(m.w, -HARD, HARD)), float(np.clip(m.pitch + 1.2 * float(r["e0"]), -.5, 1.1))   # the turn it is in, the climb its nose is going to
'''
for x, y in ((a, b), (c, d)):
    assert s.count(x) == 1, x[:60]
    s = s.replace(x, y)
open(p, "w").write(s)
print("patched", p)
