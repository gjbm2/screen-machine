"""A plain film of the turtle swimming by itself: from above (top half) and from the side (bottom half), over half-metre squares."""
import subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T

FLOOR, SURF = -1.45, 1.25
W_, H_ = 1280, 1080
PX = 185.0
FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 24)

def tour(t, m):
    m.hang[:] = t < 3
    m.settle[:] = False; m.breathe[:] = False; m.turn[:] = 0; m.climb[:] = 0; m.speed[:] = .36
    note = "at rest" if t < 3 else "from rest: it beats, then beats and glides as it needs"
    if 22 <= t < 34: m.speed[:] = .10; note = "wants to go slowly: it glides, and the speed dies away"
    elif 34 <= t < 48: m.turn[:] = np.radians(15); note = "turns right: the outer flipper harder, the head and flippers lean in"
    elif 48 <= t < 56: note = "straight"
    elif 56 <= t < 84: note = "rises to breathe"
    elif 84 <= t < 98: m.climb[:] = -.30; note = "down again"
    elif t >= 98: m.settle[:] = True; note = "settles on the sand: lungs let down, flippers folded"
    return note

def main(out, T_end=124, fps=25, t0=0.0, t1=1e9):
    p, b, w, m = TS.alone()
    mesh = T.shape(.11)
    P, F, part = mesh["points"], mesh["faces"], mesh["points"][:, 3]
    base = np.array([[70, 86, 58], [96, 104, 84], [88, 96, 78], [104, 110, 88]], float)[part[F[:, 0]].astype(int)]
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W_, H_), "-r", str(fps), "-i", "-", "-threads", "1",
                           "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "21", out], stdin=subprocess.PIPE)
    dt = 1 / 60; who = np.array([0]); cam = np.zeros(3); state = "up"; t_top = None
    every = int(round(60 / fps))
    light = np.array([.3, .9, -.3]); light /= np.linalg.norm(light)
    for i in range(int(T_end / dt)):
        t = i * dt
        note = tour(t, m)
        if 56 <= t < 84:                                   # the breath: up, a while at the top with the head out, away
            y = w.X[0, 1]
            if state == "up":
                m.climb[:] = .34
                if y > SURF - .42: state, t_top = "top", t
            if state == "top":
                m.breathe[:] = True; note = "breathes: light, head out"
                if t - t_top > 6: state = "done"
            if state == "done": m.climb[:] = -.30; note = "down again"
        m.sense(w, who, dt); m.act(dt)
        w.step(dt, push=m.push(FLOOR, SURF))
        cam += (w.X[0] - cam) * .04 / every
        if i % every or not (t0 <= t < t1):
            continue
        pose = T.posed(b.record(0))
        Q = T.stroke(P, b.phase[0], **pose) @ w.R[0].T + w.X[0]
        tri = Q[F]
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        im = Image.new("RGB", (W_, H_), (10, 52, 88)); d = ImageDraw.Draw(im)
        half = H_ // 2
        # from above: screen x = world x, screen y = world z
        ox, oy = W_ / 2 - cam[0] * PX, half / 2 - cam[2] * PX
        for g in np.arange(np.floor((cam[0] - 4) * 2) / 2, cam[0] + 4, .5):
            d.line([(g * PX + ox, 0), (g * PX + ox, half)], fill=(16, 64, 104))
        for g in np.arange(np.floor((cam[2] - 3) * 2) / 2, cam[2] + 3, .5):
            d.line([(0, g * PX + oy), (W_, g * PX + oy)], fill=(16, 64, 104))
        order = np.argsort(tri[:, :, 1].mean(1))
        sh = np.clip(.35 + .65 * np.abs(nrm @ light), 0, 1)
        for k in order:
            d.polygon([(q[0] * PX + ox, q[2] * PX + oy) for q in tri[k]], fill=tuple((base[k] * sh[k] * 1.6).clip(0, 255).astype(int)))
        d.rectangle([0, half - 2, W_, half + 2], fill=(4, 20, 36))
        # from the side: screen x = -world z (it starts toward the right), screen y = -world y
        sx = lambda z: W_ / 2 - (z - cam[2]) * PX
        sy = lambda y: half + half * .5 + (-(y) + (FLOOR + SURF) / 2) * PX
        d.rectangle([0, sy(FLOOR), W_, H_], fill=(150, 140, 110)); d.rectangle([0, half + 2, W_, sy(SURF)], fill=(150, 190, 210))
        for g in np.arange(np.floor((cam[2] - 4) * 2) / 2, cam[2] + 4, .5):
            d.line([(sx(g), sy(SURF)), (sx(g), sy(FLOOR))], fill=(16, 64, 104))
        order = np.argsort(-tri[:, :, 0].mean(1))
        lit = np.clip(.35 + .65 * np.abs(nrm @ np.array([.5, .8, .2]) / np.linalg.norm([.5, .8, .2])), 0, 1)
        lo, hi = int(half + 3), H_
        for k in order:
            pts = [(sx(q[2]), sy(q[1])) for q in tri[k]]
            if min(pp[1] for pp in pts) > lo:
                d.polygon(pts, fill=tuple((base[k] * lit[k] * 1.6).clip(0, 255).astype(int)))
        fwd = -w.R[0][:, 2]
        d.text((14, 10), "from above      t %5.1f s   %s" % (t, note), fill=(235, 235, 235), font=FONT)
        d.text((14, half - 40), "from the side (below)   speed %.2f m/s   %s   nose %+.0f deg   air in its lungs %+.2f" % (w.xi[0, :3] @ fwd, "beating" if m.beating[0] else "gliding", np.degrees(np.arcsin(fwd[1])), -m.air[0]), fill=(235, 235, 235), font=FONT)
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait()

if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 124, 30, *(float(x) for x in sys.argv[3:5]))
