import numpy as np
from aquarium.tools import bigtank_manta as M, bigtank_manta_swim as MS
s = M.shape(121, 40); P = s["points"]; print({k: getattr(v, "shape", None) for k, v in s.items()})
F = s.get("faces", s.get("tris", s.get("triangles")))
if F is not None:
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    v = np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6
    print("mesh volume %.5f cubic lengths; at 1.59 m: %.4f m3 = %.0f kg of sea water" % (abs(v), abs(v) * 1.59 ** 3, abs(v) * 1.59 ** 3 * 1025))
print("span %.3f lengths, thickness at the middle: top %.3f low %.3f" % (2 * M.HALF, P[:, 1].max(), P[:, 1].min()))
p, wg, sw, mo = MS.alone(); print("strips' mass %.1f kg, area %.2f m2" % (wg.mass[0], wg.area_all[0]))
