"""A moon jelly as limp sheets carried by water. Lengths in bell radii, seconds.
Bell: NM x NR polar grid. Four arms: NL x NW ribbons whose edges are longer than their middles, so they frill by themselves.
Solver: small-step XPBD distance constraints; drag relaxes each point to the water, quickly across the sheet, slowly along it."""
import numpy as np, numba as nb
NM, NR = 32, 10            # round the bell, out from the crown (ring 0 is a tiny ring)
NA, NL, NW = 4, 28, 5
NB = NM*NR; N = NB + NA*NL*NW
f8 = np.float64
bid = lambda m, r: (m % NM)*NR + r
aid = lambda a, i, j: NB + (a*NL + i)*NW + j

def build(rng, arm=2.1, frill=1.45, limp=1.0, odd=1.0):
    th = np.arange(NM)*2*np.pi/NM; r = (np.arange(NR)+.35)/(NR-.65)
    lob = 1 + odd*(.07*np.cos(th-rng.uniform(0, 7)) + .06*np.cos(2*th-rng.uniform(0, 7)) + .035*np.cos(3*th-rng.uniform(0, 7)))
    notch = 1 - .05*np.abs(np.cos(4*th))**12
    X = np.zeros((N, 3)); hgt = .42
    for m in range(NM):
        R = r*lob[m]*np.where(r > .8, 1+(notch[m]-1)*(r-.8)/.2, 1)
        X[bid(m, 0):bid(m, 0)+NR] = np.c_[R*np.cos(th[m]), R*np.sin(th[m]), hgt*(1-r**2.2)]
    C = []                 # i, j, rest, compliance, muscle weight, meridian
    d = lambda i, j: np.linalg.norm(X[i]-X[j])
    for m in range(NM):
        for k in range(NR):
            rr = r[k]; soft = 1e-5 + limp*2e-3*rr**3; bend = limp*(4e-4 + .035*rr**5)
            mus = np.clip((rr-.35)/.35, 0, 1)
            slack = 1 + .10*np.clip((rr-.6)/.4, 0, 1)**2*.7          # the rim is a little too long: it lies in folds
            C.append((bid(m, k), bid(m+1, k), d(bid(m, k), bid(m+1, k))*slack, soft, mus, m))
            C.append((bid(m, k), bid(m+2, k), d(bid(m, k), bid(m+2, k))*slack, bend, mus, m))
            C.append((bid(m, k), bid(m+4, k), d(bid(m, k), bid(m+4, k))*slack, bend*1.5, mus, m))
            C.append((bid(m, k), bid(m+7, k), d(bid(m, k), bid(m+7, k)), 2e-3 + limp*.12*rr**3, mus, m))
            if k < NR-1:
                C.append((bid(m, k), bid(m, k+1), d(bid(m, k), bid(m, k+1)), soft, 0, m))
                C.append((bid(m, k), bid(m+1, k+1), d(bid(m, k), bid(m+1, k+1)), soft*20+1e-3, .5*mus, m))
                C.append((bid(m+1, k), bid(m, k+1), d(bid(m+1, k), bid(m, k+1)), soft*20+1e-3, .5*mus, m))
            if k < NR-2: C.append((bid(m, k), bid(m, k+2), d(bid(m, k), bid(m, k+2)), bend, 0, m))
            if k < NR-4: C.append((bid(m, k), bid(m, k+4), d(bid(m, k), bid(m, k+4)), bend*2, 0, m))
        if m < NM//2: C.append((bid(m, 0), bid(m+NM//2, 0), d(bid(m, 0), bid(m+NM//2, 0)), 1e-5, 0, m))
        if m < NM//2: C.append((bid(m, 2), bid(m+NM//2, 2), d(bid(m, 2), bid(m+NM//2, 2)), 2e-3, 0, m))
    W = np.ones(N)
    for a in range(NA):
        t0 = (a+.5)*np.pi/2 + rng.normal(0, .15); L = arm*rng.uniform(.7, 1.2); ds = L/(NL-1)
        out = np.array([np.cos(t0), np.sin(t0), 0]); side = np.array([-out[1], out[0], 0])
        s = np.arange(NL)/(NL-1); wid = .46*np.sin(np.pi*np.clip(.12+.80*s, 0, 1))**.8*rng.uniform(.8, 1.2)
        for i in range(NL):
            for j in range(NW):
                q = (j-(NW-1)/2)/((NW-1)/2)
                X[aid(a, i, j)] = out*(.16+.25*s[i]) + side*q*wid[i]*.5 + np.array([0, 0, .30-L*s[i]]) + rng.normal(0, .01, 3)
        for i in range(NL):
            for j in range(NW):
                q = abs(j-(NW-1)/2)/((NW-1)/2); fr = 1 + (frill-1)*q**1.5*(.35+.65*np.sin(3.1*s[i]))
                if j < NW-1:
                    C.append((aid(a, i, j), aid(a, i, j+1), wid[i]/(NW-1), 1e-4, 0, 0))
                if i < NL-1:
                    C.append((aid(a, i, j), aid(a, i+1, j), ds*fr, 1e-5 if q < .1 else 2e-3, 0, 0))
                    if j < NW-1:
                        g = np.hypot(ds*fr, wid[i]/(NW-1))
                        C.append((aid(a, i, j), aid(a, i+1, j+1), g, .05, 0, 0)); C.append((aid(a, i, j+1), aid(a, i+1, j), g, .05, 0, 0))
                if i < NL-2: C.append((aid(a, i, j), aid(a, i+2, j), 2*ds*fr*.97, .12 if q > .1 else .06, 0, 0))
        for j in range(NW):                                       # the root hangs from the stomach
            for m in (int(t0/(2*np.pi)*NM), int(t0/(2*np.pi)*NM)+3, int(t0/(2*np.pi)*NM)-3):
                C.append((aid(a, 0, j), bid(m, 1), np.linalg.norm(X[aid(a, 0, j)]-X[bid(m, 1)]), 2e-4, 0, 0))
    C = np.array(C); perm = rng.permutation(len(C)); C = C[perm]
    return X, C[:, :2].astype(np.int64), C[:, 2].copy(), C[:, 3].copy(), C[:, 4].copy(), C[:, 5].astype(np.int64)

def eddies(rng, n=26, lo=2.2, hi=9., speed=.15):
    """Swirling water: waves whose push is across their own direction, so nothing piles up."""
    k = rng.normal(size=(n, 3)); k /= np.linalg.norm(k, axis=1)[:, None]; lam = np.exp(rng.uniform(np.log(lo), np.log(hi), n))
    a = np.cross(k, rng.normal(size=(n, 3))); a /= np.linalg.norm(a, axis=1)[:, None]
    amp = speed*(lam/hi)**.45*np.sqrt(2/n)*1.6
    return np.c_[k*(2*np.pi/lam)[:, None], a*amp[:, None], rng.uniform(0, 6.3, n), rng.normal(0, .35, n)/lam**.5]

@nb.njit(cache=True, fastmath=True)
def water(p, t, E, u):
    u[0] = u[1] = u[2] = 0
    for e in range(E.shape[0]):
        s = np.sin(E[e, 0]*p[0]+E[e, 1]*p[1]+E[e, 2]*p[2]+E[e, 6]+E[e, 7]*t)
        u[0] += E[e, 3]*s; u[1] += E[e, 4]*s; u[2] += E[e, 5]*s

@nb.njit(cache=True, fastmath=True)
def cr(X, Nn, i, a, b, c, d):
    ax = X[a, 0]-X[b, 0]; ay = X[a, 1]-X[b, 1]; az = X[a, 2]-X[b, 2]; bx = X[c, 0]-X[d, 0]; by = X[c, 1]-X[d, 1]; bz = X[c, 2]-X[d, 2]
    x = ay*bz-az*by; y = az*bx-ax*bz; z = ax*by-ay*bx; n = 1/(np.sqrt(x*x+y*y+z*z)+1e-9)
    Nn[i, 0] = x*n; Nn[i, 1] = y*n; Nn[i, 2] = z*n

@nb.njit(cache=True, fastmath=True)
def normals(X, Nn):
    for m in range(NM):
        for r in range(NR): cr(X, Nn, m*NR+r, ((m+1) % NM)*NR+r, ((m-1) % NM)*NR+r, m*NR+min(r+1, NR-1), m*NR+max(r-1, 0))
    for q in range(NA):
        for i in range(NL):
            for j in range(NW):
                o = NB+q*NL*NW; cr(X, Nn, o+i*NW+j, o+min(i+1, NL-1)*NW+j, o+max(i-1, 0)*NW+j, o+i*NW+min(j+1, NW-1), o+i*NW+max(j-1, 0))

@nb.njit(cache=True, fastmath=True)
def squeeze(t, up, down):
    if t <= 0: return 0.
    if t < up: return .5-.5*np.cos(np.pi*t/up)
    x = (t-up)/down
    return 0. if x > 1 else (.5+.5*np.cos(np.pi*x))

@nb.njit(cache=True, fastmath=True)
def step(X, V, Vb, Nn, IJ, L, K, MU, ME, E, act, thrust, t, dt, sub, kn, kt, hold):
    h = dt/sub; u = np.zeros(3); P = np.empty_like(X)
    c = np.zeros(3); top = np.zeros(3); rim = np.zeros(3)
    for i in range(NB): c += X[i]
    c /= NB
    for m in range(NM): top += X[m*NR]; rim += X[m*NR+NR-3]
    ax = top-rim; ax /= np.sqrt((ax*ax).sum())+1e-9
    Vb += dt*(thrust*ax*.9 - Vb*hold)
    U = np.empty_like(X); an = 1-np.exp(-kn*h); at = 1-np.exp(-kt*h)
    for i in range(X.shape[0]):
        water(X[i], t, E, u); dx = X[i, 0]-c[0]; dy = X[i, 1]-c[1]; dz = X[i, 2]-c[2]; g = np.exp(-(dx*dx+dy*dy+dz*dz)/2.6)
        for k in range(3): U[i, k] = u[k]+Vb[k]*g
    for s in range(sub):
        normals(X, Nn)
        for i in range(X.shape[0]):
            wx = U[i, 0]-V[i, 0]; wy = U[i, 1]-V[i, 1]; wz = U[i, 2]-V[i, 2]; wn = (an-at)*(wx*Nn[i, 0]+wy*Nn[i, 1]+wz*Nn[i, 2])
            V[i, 0] += at*wx+wn*Nn[i, 0]; V[i, 1] += at*wy+wn*Nn[i, 1]; V[i, 2] += at*wz+wn*Nn[i, 2]
            for k in range(3): P[i, k] = X[i, k]; X[i, k] += V[i, k]*h
        for q in range(IJ.shape[0]):
            i = IJ[q, 0]; j = IJ[q, 1]; l = L[q]*(1-MU[q]*act[ME[q]])
            dx = X[i, 0]-X[j, 0]; dy = X[i, 1]-X[j, 1]; dz = X[i, 2]-X[j, 2]
            n = np.sqrt(dx*dx+dy*dy+dz*dz)+1e-9; g = -(n-l)/(2+K[q]/(h*h))/n
            X[i, 0] += g*dx; X[i, 1] += g*dy; X[i, 2] += g*dz; X[j, 0] -= g*dx; X[j, 1] -= g*dy; X[j, 2] -= g*dz
        for i in range(X.shape[0]): V[i] = (X[i]-P[i])/h
    return c

class Jelly:
    def __init__(s, seed, pos=(0, 0, 0), up=(0, 0, 1), size=1., E=None, power=.30, gap=(3.5, 8.), **kw):
        s.rng = r = np.random.default_rng(seed); s.X, s.IJ, s.L, s.K, s.MU, s.ME = build(r, **kw)
        up = np.array(up, f8); up /= np.linalg.norm(up); a = np.cross(up, r.normal(size=3)); a /= np.linalg.norm(a)
        s.X = s.X@np.array([a, np.cross(up, a), up]) + np.array(pos, f8)/size
        s.size, s.E, s.power, s.gap = size, E, power, gap
        s.V = np.zeros_like(s.X); s.Vb = np.zeros(3); s.Nn = np.zeros_like(s.X); s.t = r.uniform(0, 50); s.next = s.t+r.uniform(.5, 4); s.beat()
    def beat(s):
        r = s.rng; s.t0 = s.next; pm = r.uniform(0, NM); d = np.abs((np.arange(NM)-pm+NM/2) % NM-NM/2)/(NM/2)
        s.delay = .55*d; th = np.arange(NM)*2*np.pi/NM
        s.amp = s.power*r.uniform(.7, 1.1)*(1+.3*np.cos(th-r.uniform(0, 7))+.15*np.cos(2*th-r.uniform(0, 7)))
        s.up, s.down = r.uniform(1.2, 1.7), r.uniform(2.6, 3.8); s.next = s.t0+s.up+s.down+r.uniform(*s.gap)*r.choice([.15, 1.])
    def advance(s, dt=1/60, sub=6, kn=9., kt=1.6, hold=.35):
        if s.t > s.t0+s.up+s.down+.6 and s.t >= s.next: s.beat()
        act = np.array([a*squeeze(s.t-s.t0-d, s.up, s.down) for a, d in zip(s.amp, s.delay)])
        rate = max(0., (act.mean()-getattr(s, 'last', 0.))/dt); s.last = act.mean()
        step(s.X, s.V, s.Vb, s.Nn, s.IJ, s.L, s.K, s.MU, s.ME, s.E, act, 1.1*rate, s.t, dt, sub, kn, kt, hold); s.t += dt
