"""Draws the sheets as glowing gauze: a thin sheet seen edge on is brighter, which makes the outline and the creases by itself."""
import numpy as np, numba as nb, subprocess
from scipy.ndimage import gaussian_filter
from silk import *

def spline(n, k, closed):
    """Matrix of a Catmull-Rom curve through n points, k steps a gap."""
    m = n*k if closed else (n-1)*k+1; M = np.zeros((m, n))
    for q in range(m):
        i, t = divmod(q, k); t /= k
        for o, w in zip((-1, 0, 1, 2), (-.5*t+t*t-.5*t**3, 1-2.5*t*t+1.5*t**3, .5*t+2*t*t-1.5*t**3, -.5*t*t+.5*t**3)):
            M[q, (i+o) % n if closed else min(max(i+o, 0), n-1)] += w
    return M
KM, KR, KL, KW = 6, 5, 5, 4
Sm, Sr, Sl, Sw = spline(NM, KM, True), spline(NR, KR, False), spline(NL, KL, False), spline(NW, KW, False)

@nb.njit(cache=True, fastmath=True)
def tri(img, P, D, F):
    H, W = img.shape
    for f in range(F.shape[0]):
        a, b, c = F[f]
        if P[a, 2] < .2 or P[b, 2] < .2 or P[c, 2] < .2: continue
        x0, y0, x1, y1, x2, y2 = P[a, 0], P[a, 1], P[b, 0], P[b, 1], P[c, 0], P[c, 1]
        ar = (x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(ar) < 1e-7: continue
        for y in range(max(0, int(np.ceil(min(y0, y1, y2)))), min(H-1, int(np.floor(max(y0, y1, y2))))+1):
            for x in range(max(0, int(np.ceil(min(x0, x1, x2)))), min(W-1, int(np.floor(max(x0, x1, x2))))+1):
                u = ((x1-x)*(y2-y)-(x2-x)*(y1-y))/ar; v = ((x2-x)*(y0-y)-(x0-x)*(y2-y))/ar; w = 1-u-v
                if u >= 0 and v >= 0 and w >= 0: img[y, x] += u*D[a]+v*D[b]+w*D[c]

def quads(a, b, closed, off=0):
    i, j = np.meshgrid(np.arange(a if closed else a-1), np.arange(b-1), indexing='ij'); i2 = (i+1) % a
    q = [off+x.ravel() for x in (i*b+j, i2*b+j, i2*b+j+1, i*b+j+1)]
    return np.r_[np.c_[q[0], q[1], q[2]], np.c_[q[0], q[2], q[3]]]
FB = quads(NM*KM, (NR-1)*KR+2, True); FA = quads((NL-1)*KL+1, (NW-1)*KW+1, False)

def nrm(G, closed):
    du = (np.roll(G, -1, 0)-np.roll(G, 1, 0)) if closed else np.gradient(G, axis=0); n = np.cross(du, np.gradient(G, axis=1))
    return n/(np.linalg.norm(n, axis=-1, keepdims=True)+1e-12)

th = np.arange(NM*KM)*2*np.pi/(NM*KM); rr = np.r_[0, np.linspace(.035, 1, (NR-1)*KR+1)]; TH, RR = np.meshgrid(th, rr, indexing='ij')
def bellskin():
    d = .75*(1-RR**2)**1.1+.03                                       # milky middle, almost nothing outside
    q = (TH % (np.pi/2))-np.pi/4; ring = np.exp(-((np.hypot((RR-.33)*1.0, q*.33)-.125)/.022)**2)*(RR*np.cos(q) > .27-.02)
    can = np.zeros_like(d)
    for k in range(16): 
        w = (TH-k*np.pi/8+.05*np.sin(9*RR+k)+np.pi) % (2*np.pi)-np.pi; can += np.exp(-(w*RR/.011)**2)*np.clip((RR-.45)*4, 0, 1)
    can[:, 0] = 0; return d, 2.2*ring, .10*can+.35*np.exp(-((1-RR)/.012)**2)
SK = bellskin()

def cam(P, eye, f, W, H):                                             # looks along +y
    q = P-eye; return np.c_[W/2+f*W*q[..., 0].ravel()/q[..., 1].ravel(), H/2-f*W*q[..., 2].ravel()/q[..., 1].ravel(), q[..., 1].ravel()]

def draw(js, W, H, eye, f, focus, lamp=None):
    out = np.zeros((H, W))
    for J in js:
        im = np.zeros((H, W)); G = np.einsum('am,mrk,br->abk', Sm, J.X[:NB].reshape(NM, NR, 3), Sr)*J.size; G = np.concatenate([np.broadcast_to(G[:, :1].mean(0, keepdims=True), (len(G), 1, 3)), G], 1)
        def sheet(G, closed, dens, F, cap):
            n = nrm(G, closed); n[:, 0] = n[:, 2] if closed else n[:, 0]; v = G-eye; v /= np.linalg.norm(v, axis=-1, keepdims=True); c = np.abs((n*v).sum(-1))
            tri(im, cam(G, eye, f, W, H), (dens/np.sqrt(c*c+cap*cap)).ravel(), F)
        sheet(G, True, SK[0]*.55+SK[2], FB, .16); sheet(G, True, SK[1]*.8, FB, .5)
        for a in range(NA):
            A = np.einsum('am,mrk,br->abk', Sl, J.X[NB+a*NL*NW:NB+(a+1)*NL*NW].reshape(NL, NW, 3), Sw)*J.size
            s = np.linspace(0, 1, A.shape[0])[:, None]; q = np.abs(np.linspace(-1, 1, A.shape[1]))[None]
            sheet(A, False, (.10+.10*q**6+.30*np.exp(-s*9))*(1-.55*s), FA, .13)
        y = (J.X[:NB, 1].mean()*J.size-eye[1]); b = abs(1-focus/y)*W*.012
        if b > .5: im = gaussian_filter(im, b)
        out += im*getattr(J, 'lum', 1.)
    return out

def finish(I, col=(.05, 1., .55), back=(.0015, .004, .028)):
    I = I+.35*gaussian_filter(I, I.shape[1]*.006)+.12*gaussian_filter(I, I.shape[1]*.03)
    c = np.array(col); H = I.shape[0]; bg = np.array(back)*np.linspace(1.6, .25, H)[:, None, None]
    x = bg+I[..., None]*.55*c+np.maximum(I[..., None]-1.2, 0)*.12
    return (255*np.clip(1-np.exp(-1.25*x), 0, 1)**(1/2.1)).astype(np.uint8)
