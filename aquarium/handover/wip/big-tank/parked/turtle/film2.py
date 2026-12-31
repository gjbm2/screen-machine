"""The turtle by its own flippers in the tank's own measures (sand, surface, glass), by itself: from above (top half) and through the glass (bottom
half), over half-metre squares. film2.py plan | film2.py draw OUT t0 t1"""
import subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T

TANK = {"floor": -1.665, "surface": 3.35}
W_, H_, PX, FPS = 1280, 1080, 170.0, 30
FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 23)
SAY = {("cruise", 0): "on its rounds", ("glass", 0): "to the glass: back into the tank for a straight run", ("glass", 1): "to the glass", ("glass", 2): "turns along the glass and passes it",
       ("glass", 3): "off the glass", ("breathe", 0): "up to breathe, by its flippers", ("breathe", 1): "at the surface", ("breathe", 2): "down again"}

def run(draw=None, t0=0.0, t1=1e9, T_end=1e9):
    t = TS.SwimTurtle([-4.2, -.05, -5.0], np.radians(90), 1.0, 1, .1, TANK["floor"], TANK["surface"], seed=3)
    t.speed = 0.0                                                        # from rest
    wa = TS.Water([t], TANK); m = wa.reflex
    dt, i, asked, events, under, last, cam = 1 / 60, 0, 0, [], None, None, np.array([-4.2, -.05, -5.0])
    pit = []; nearz = -9.0; outs = []; fl = -9.0
    while i * dt < T_end:
        now = i * dt
        if asked == 0 and now >= 9.0: t.tell("glass", (0.0, 1.0)); asked = 1
        if asked == 1 and now > 12 and t.do == "cruise" and not t.plan: t.tell("breathe"); asked = 2
        t.step(dt); wa.step(dt)
        st = (t.do, t.stage)
        if st != last: events.append((round(now, 1), st, np.round(t.pos, 2).tolist())); last = st
        if now < 9: pit.append(np.degrees(t.pitch))
        if t.do == 'glass': nearz = max(nearz, t.pos[2])
        if t.nose > TANK['surface']: outs.append(now)
        if t.do == 'breathe': fl = max(fl, float((wa.swim.X[0, 1] + (wa.p.r[8:24] @ wa.swim.R[0].T)[:, 1]).max()) - TANK['surface'])
        if asked == 2 and t.do == "breathe" and t.stage == 2 and under is None: under = now
        if draw is None and under is not None and now > under + 9: break
        cam += (t.pos - cam) * .03
        if draw is not None and i % (60 // FPS) == 0 and t0 <= now < t1:
            draw(now, t, wa, m, cam)
        i += 1
    print('nearest the glass on its pass: z %.2f; nostrils out %.1f s (%s .. %s); a front flipper strip reached %+.2f m of the surface' % (nearz, len(outs) / 60, outs[:1], outs[-1:], fl)) if draw is None else None
    return events, i * dt, pit, wa

def painter(out):
    mesh = T.shape(.11)
    P, F, part = mesh["points"], mesh["faces"], mesh["points"][:, 3]
    base = np.array([[70, 86, 58], [96, 104, 84], [88, 96, 78], [104, 110, 88]], float)[part[F[:, 0]].astype(int)]
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W_, H_), "-r", str(FPS), "-i", "-", "-threads", "1",
                           "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "21", out], stdin=subprocess.PIPE)
    light = np.array([.3, .9, .3]); light /= np.linalg.norm(light)
    half = H_ // 2
    def draw(now, t, wa, m, cam):
        b, w = wa.body, wa.swim
        Q = T.stroke(P, b.phase[0], **T.posed(b.record(0))) @ w.R[0].T + w.X[0]
        tri = Q[F]
        nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        sh = np.clip(.35 + .65 * np.abs(nrm @ light), 0, 1)
        col = (base * sh[:, None] * 1.6).clip(0, 255).astype(int)
        im = Image.new("RGB", (W_, H_), (10, 52, 88)); d = ImageDraw.Draw(im)
        # from above: screen x = world x, the glass (z = 0) towards the bottom
        ox, oy = W_ / 2 - cam[0] * PX, half / 2 - cam[2] * PX
        X, Z = (lambda x: x * PX + ox), (lambda z: z * PX + oy)
        for g in np.arange(np.floor((cam[0] - 4) * 2) / 2, cam[0] + 4.5, .5): d.line([(X(g), 0), (X(g), half)], fill=(16, 64, 104))
        for g in np.arange(np.floor((cam[2] - 2) * 2) / 2, cam[2] + 2.5, .5): d.line([(0, Z(g)), (W_, Z(g))], fill=(16, 64, 104))
        if Z(0) < half: d.rectangle([0, Z(0), W_, half], fill=(40, 44, 52)); d.line([(0, Z(0)), (W_, Z(0))], fill=(200, 220, 230), width=3)
        for k in np.argsort(tri[:, :, 1].mean(1)):
            pts = [(X(q[0]), Z(q[2])) for q in tri[k]]
            if max(p[1] for p in pts) < half: d.polygon(pts, fill=tuple(col[k]))
        d.rectangle([0, half - 2, W_, half + 2], fill=(4, 20, 36))
        # through the glass: screen x = world x, up is up
        Y = lambda y: half + half / 2 - (y - cam[1]) * PX
        if Y(TANK["surface"]) > half + 3: d.rectangle([0, half + 2, W_, Y(TANK["surface"])], fill=(168, 200, 216))
        if Y(TANK["floor"]) < H_: d.rectangle([0, Y(TANK["floor"]), W_, H_], fill=(150, 140, 110))
        for g in np.arange(np.floor((cam[0] - 4) * 2) / 2, cam[0] + 4.5, .5): d.line([(X(g), max(Y(TANK["surface"]), half + 2)), (X(g), min(Y(TANK["floor"]), H_))], fill=(16, 64, 104))
        for g in np.arange(np.floor((cam[1] - 2) * 2) / 2, cam[1] + 2.5, .5):
            if TANK["floor"] < g < TANK["surface"]: d.line([(0, Y(g)), (W_, Y(g))], fill=(16, 64, 104))
        for k in np.argsort(tri[:, :, 2].mean(1)):
            pts = [(X(q[0]), Y(q[1])) for q in tri[k]]
            if min(p[1] for p in pts) > half + 3: d.polygon(pts, fill=tuple(col[k]))
        nose = t.nose - TANK["surface"]
        d.text((14, 10), "from above (the glass is the pale line)   t %5.1f s   %s" % (now, SAY.get((t.do, t.stage), t.do)), fill=(235, 235, 235), font=FONT)
        d.text((14, half + 10), "through the glass   %.2f m/s   %s   nose %+3.0f deg   %s" % (max(t.speed, 0), "beating" if m.beating[0] else "gliding", np.degrees(t.pitch),
               ("nostrils %.0f cm out of the water" % (nose * 100)) if nose > 0 else ("%.1f m from the glass" % -t.pos[2]) if t.do == "glass" else ""), fill=(235, 235, 235), font=FONT)
        ff.stdin.write(im.tobytes())
    return draw, ff

if __name__ == "__main__":
    if sys.argv[1] == "plan":
        ev, end, pit, wa = run()
        for e in ev: print(e)
        print("ends %.1f s; nod in its first 9 s from rest %+.1f .. %+.1f deg" % (end, min(pit), max(pit)))
    else:
        draw, ff = painter(sys.argv[2])
        run(draw, float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[4]))
        ff.stdin.close(); ff.wait()
