"""draw.py REC.pkl tv|top OUT.mp4 FROM TO: seconds into the recording"""
import sys, pickle, numpy as np
from PIL import Image, ImageDraw, ImageFont
from aquarium.tools import bigtank_film as FM, bigtank_jack as J
d = pickle.load(open(sys.argv[1], "rb")); kind, out, a, b = sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
F, L, var, fps, pane, floor = d["frames"], d["len"], d["variant"], d["fps"], d["pane"], d["floor"]
jack = {i: J.JackSkin(look) for i, look in enumerate(d["row"]["variants"])}
def fish(fr, n, M): return J.swim(M, fr["phase"][n], fr["amp"][n], fr["bend"][n], 1.0) * L[n] @ fr["R"][n].T.astype(float) + fr["pos"][n]
if kind == "tv":
    eye, mid, width = pane["eye"], pane["mid"], pane["width"]; skins = {}; film = FM.Film(out)
    for fr in F[int(a * fps):int(b * fps)]:
        things = []
        for k, make, P, A, pos in fr["animals"]:
            if k not in skins: skins[k] = FM.skin_for(make, k)
            things.append((skins[k], P.astype(float), A))
        p = fr["pos"]; k = eye[2] / (eye[2] - p[:, 2]); x, y = eye[0] + (p[:, 0] - eye[0]) * k, eye[1] + (p[:, 1] - eye[1]) * k
        for n in np.nonzero((np.abs(x - mid[0]) < width / 2 + L * k) & (np.abs(y - mid[1]) < width * FM.H / FM.W / 2 + L * k))[0]:
            sk = jack[int(var[n])]; things.append((sk, fish(fr, n, sk.mesh["points"]), fr["R"][n].astype(float)))
        film.add(FM.picture(things, pane, fr["t"], floor))
else:
    W, H, PX = 1600, 900, 190.0; film = FM.Film(out, (W, H)); sel = F[int(a * fps):int(b * fps)]
    c = np.median(np.concatenate([f["pos"] for f in sel]), 0); M = jack[0].mesh["points"]
    # the 10 s hold still: the water does not move with the fish
    to = lambda q: np.stack([(q[:, 0] - c[0]) * PX + W / 2, (q[:, 2] - c[2]) * PX + H / 2], 1)
    trail = []
    for i, fr in enumerate(sel):
        im = Image.new("RGB", (W, H), (14, 46, 66)); dr = ImageDraw.Draw(im)
        for g in range(-30, 31):
            u = to(np.array([[g, 0, g]], float))[0]; dr.line([(u[0], 0), (u[0], H)], fill=(24, 62, 84)); dr.line([(0, u[1]), (W, u[1])], fill=(24, 62, 84))
        trail.append(to(fr["pos"])); tr = trail[-fps:]
        for n in range(len(L)):
            if len(tr) > 1: dr.line([tuple(t[n]) for t in tr], fill=(90, 140, 160), width=2)
        pic = np.asarray(im).copy()
        for k, make, P, A, pos in sorted(fr["animals"], key=lambda q: q[4][1]):
            q = to(P).astype(int); ok = (q[:, 0] >= 1) & (q[:, 0] < W - 1) & (q[:, 1] >= 1) & (q[:, 1] < H - 1); q = q[ok]
            for ox in (-1, 0, 1):
                for oy in (-1, 0, 1): pic[q[:, 1] + oy, q[:, 0] + ox] = (60, 78, 92)
        order = np.argsort(fr["pos"][:, 1])
        for n in order:
            q = to(fish(fr, n, M)); q = np.concatenate([q, q + .5]).astype(int); ok = (q[:, 0] >= 1) & (q[:, 0] < W - 1) & (q[:, 1] >= 1) & (q[:, 1] < H - 1); q = q[ok]
            h = np.clip((fr["pos"][n, 1] + 1.6) / 4.6, 0, 1); col = np.array([150, 185, 205]) + h * np.array([100, 65, 45])
            if fr["alarm"][n] > .3: col = np.array([255, 170, 90])
            for ox in (0, 1): pic[q[:, 1], q[:, 0] + ox] = col.astype(np.uint8)
        film.add(pic)
film.close(); print("done", out)
