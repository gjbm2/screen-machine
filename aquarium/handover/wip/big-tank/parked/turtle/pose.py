"""Which drawn pose is missing for a tight turn without a skid: the hind flippers rolled on edge, and the held inner front flipper turned broadside, each
put into the pieces only (nothing drawn), measured in the same turn."""
import sys, numpy as np
from aquarium.service.world import swim as W
from aquarium.service.tests import turtle_plain as P
from aquarium.tools import bigtank_turtle_swim as TS
DT = 1/60; h = len(TS.SHELL) + 1; S = TS.STRIPS; g = h + 2*S
def go(edge=0., broad=0., ask=-35., keel=1.0):
    class Body(P.Turtle):
        lean = 0.0
        def shape(self, *a, **k):
            super().shape(*a, **k); p = self.p; L = self.lean
            def roll(rows, axis, ang):
                c, s = np.cos(ang), np.sin(ang)
                if axis == "t": n, b = p.n[rows].copy(), p.b[rows].copy(); p.n[rows], p.b[rows] = c*n + s*b, c*b - s*n
                else: n, t = p.n[rows].copy(), p.t[rows].copy(); p.n[rows], p.t[rows] = c*n + s*t, c*t - s*n
            if edge: roll(slice(g, g+4), "t", np.radians(edge) * min(abs(L), 1))
            if broad and abs(L) > .3:
                side = 0 if L < 0 else 1
                roll(slice(h + side*S, h + (side+1)*S), "b", np.radians(broad) * min(abs(L), 1))
    p = W.Pieces(np.zeros(TS.PER, int)); b = Body(p, slice(0, TS.PER), 1, 1.0)
    w = W.Swim(p, [[0,0,0]], [np.eye(3)], sink=[0.0], righting=b.mass*W.G*TS.METACENTRE); m = P.Reflex(b); who = np.array([0]); o = []
    for k in range(int(45/DT)):
        m.turn[:] = np.radians(ask) if k*DT > 25 else 0
        m.sense(w, who, DT); b.lean = float(np.clip(-b.rudder[0]/.75, -1, 1)); m.act(DT); w.step(DT, push=m.push())
        if k*DT > 33:
            v, R = w.xi[0,:3], w.R[0]; o.append((-np.degrees(w.xi[0,4]), v @ -R[:,2], v @ R[:,0], np.hypot(v[0], v[2]), np.degrees(np.arcsin(R[1,0]))))
    a = np.array(o); return "edge %3.0f broad %+4.0f ask %+.0f: %+.1f deg/s, %.2f m/s forward, %.2f sideways, skid %.0f deg, bank %+.0f" % (edge, broad, ask, a[:,0].mean(), a[:,1].mean(), np.abs(a[:,2]).mean(), np.degrees(np.arctan2(np.abs(a[:,2]).mean(), a[:,1].mean())), a[:,4].mean())
for ask in (-35., -20.):
    for e, br in ((0,0),(80,0),(0,60),(0,-60),(80,60),(80,-60)): print(go(e, br, ask), flush=True)
