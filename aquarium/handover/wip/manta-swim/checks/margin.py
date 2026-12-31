import numpy as np
from aquarium.tools import bigtank_manta as M, bigtank_manta_swim as MS
p, wg, sw, mo = MS.alone()
v = np.linspace(0, 1, 2001); f = v ** .5 * (1 - v) ** .95; print("a section's volume centres at %.3f of its chord" % ((v * f).sum() / f.sum()))
lead, trail = wg.lead[0, :, 2], wg.trail[0, :, 2]; chord = trail - lead; L = wg.L[0]
mass = wg.p.mu[wg.at].reshape(-1, 2).sum(1); lift = wg.slope * wg.area[0]
for name, cm in (("mass at mid-chord (as it was)", .5), ("mass at the volume's centre", (v * f).sum() / f.sum())):
    cg = (mass * (lead + cm * chord)).sum() / mass.sum(); ac = (lift * (lead + .25 * chord)).sum() / lift.sum()
    mac = (wg.area[0] * chord).sum() / wg.area[0].sum()
    print("%s: mass centre %+.3f m from the origin (tailward +), lift centre %+.3f m, so the lift acts %.3f m (%.1f%% of the mean chord %.2f m) %s the mass" % (
        name, cg, ac, abs(ac - cg), 100 * abs(ac - cg) / mac, mac, "AHEAD of" if ac < cg else "behind"))
# the mesh's own centre of volume
s = M.shape(121, 40); P, F = s["points"], s["faces"]; a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
vol = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6; cen = ((a + b + c) / 4 * vol[:, None]).sum(0) / vol.sum()
print("the drawn mesh's centre of volume: z %+.3f lengths = %+.3f m from the origin, y %+.3f lengths" % (cen[2], cen[2] * L, cen[1]))
