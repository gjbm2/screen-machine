"""A plain film of one manta swimming by its own wings: from above (left) and from the side (right), over half-metre squares."""
import subprocess, sys
import numpy as np
from PIL import Image, ImageDraw
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M

from PIL import ImageFont
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 19)


def run(out, T=92, px=115, size=(1920, 810)):
    p, wg, sw, mo = MS.alone()
    who = np.array([0]); dt = 1 / 60; half = size[0] // 2
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % size, "-r", "30", "-i", "-", "-pix_fmt", "yuv420p", "-crf", "20", out], stdin=subprocess.PIPE)
    cam = np.zeros(3); ns = wg.ns; said = "from rest"
    for i in range(int(T / dt)):
        t = i * dt
        mo.glide[:] = 24 <= t < 36
        mo.turn[:] = np.radians(12) if 44 <= t < 58 else 0.0
        mo.climb[:] = np.radians(25) if 64 <= t < 74 else (np.radians(-15) if 78 <= t < 84 else 0.0)
        said = "from rest, to cruise" if t < 24 else "glide, wings held" if t < 36 else "beating again" if t < 44 else "asked to turn right, 12 deg/s" if t < 58 else "level" if t < 64 else "asked to climb 25 deg" if t < 74 else "level" if t < 78 else "asked to go down 12 deg" if t < 84 else "level"
        mo.sense(sw, who, dt); mo.act(dt)
        push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push); sw.step(dt, push=push)
        if i % 2:
            continue
        R, X = sw.R[0], sw.X[0]
        lead, trail = wg.lead[0] @ R.T + X, wg.trail[0] @ R.T + X
        cam += (X - cam) * .03
        im = Image.new("RGB", size, (8, 40, 74)); d = ImageDraw.Draw(im)
        for view, (a, b, flip) in enumerate(((0, 2, 1), (2, 1, -1))):
            ox = half * view + half / 2; oy = size[1] / 2
            to = lambda q: [(ox + (u - cam[a]) * px, oy + flip * (v - cam[b]) * px) for u, v in q[:, [a, b]]]
            g0 = np.floor((np.array([cam[a], cam[b]]) - np.array([half, size[1]]) / 2 / px) * 2) / 2
            for j in range(int(half / px * 2) + 3):
                u = ox + (g0[0] + j * .5 - cam[a]) * px
                if half * view <= u < half * (view + 1): d.line([(u, 0), (u, size[1])], fill=(13, 54, 92))
            for j in range(int(size[1] / px * 2) + 3):
                v = oy + flip * (g0[1] + j * .5 - cam[b]) * px; d.line([(half * view, v), (half * (view + 1), v)], fill=(13, 54, 92))
            order = np.argsort(-(lead[:, 0] if view else lead[:, 1]))[::-1] if view else range(2 * ns)
            for k in (order if view else range(2 * ns)):
                side = k // ns; j = k % ns
                quad = np.stack([lead[k], trail[k]])
                # a strip as the band between it and its neighbour toward the tip
                if j + 1 < ns:
                    quad = np.stack([lead[k], lead[k + 1], trail[k + 1], trail[k]])
                else:
                    tip = (lead[k] + trail[k]) / 2 + (lead[k] - lead[k - 1]) * .5
                    quad = np.stack([lead[k], tip, trail[k]])
                shade = int(70 + 60 * j / ns) if not view else int(60 + 90 * side + 30 * j / ns)
                d.polygon(to(quad), fill=(shade, shade + 6, shade + 12), outline=(30, 34, 40))
            if j:  # the body between the two inmost strips
                pass
            mid = np.stack([lead[0], lead[ns], trail[ns], trail[0]])
            d.polygon(to(mid), fill=(64, 70, 78), outline=(30, 34, 40))
        d.line([(half, 0), (half, size[1])], fill=(200, 200, 200))
        fwd = -R[:, 2]
        d.text((14, 10), "from above", fill=(235, 235, 235), font=FONT); d.text((half + 14, 10), "from the side", fill=(235, 235, 235), font=FONT)
        d.text((14, size[1] - 34), "t %5.1f s   %s   |   speed %.2f m/s   beat %.2f Hz   glide %.1f   pitch %+.0f   bank %+.0f   height %+.2f m"
               % (t, said, sw.xi[0, :3] @ fwd, mo.hz[0] * (1 - mo.hold[0]), wg.held[0], np.degrees(mo.pitch[0]), np.degrees(mo.roll[0]), X[1]), fill=(235, 235, 235), font=FONT)
        ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait()

if __name__ == "__main__":
    run(sys.argv[1])
