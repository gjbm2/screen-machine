"""group.py film OUT SECONDS WxH FPS | sheet OUT SECONDS_APART WxH : a small group like the film at 0:53"""
import sys, time, subprocess, numpy as np
from PIL import Image
from draw import *
def group(seed=5, warm=14.):
    rng = np.random.default_rng(seed); E = eddies(rng)
    P = [((-1.5, 6, .55), (.1, -.1, 1), .85, 1.5), ((.1, 5.4, .1), (-.35, -.3, .9), .8, .8), ((1.75, 6, .35), (.95, .1, .25), .9, .7),
         ((.25, 6.2, -.95), (.3, -.5, -.8), .7, .8), ((-2.7, 6.4, -.15), (.2, .5, 1), .8, 1.3), ((.9, 7.8, 1.25), (-.2, -.8, .5), .7, .5), ((-2.5, 8.5, 1.5), (.6, -.7, .3), .7, .5)]
    js = []
    for i, (p, up, z, lum) in enumerate(P):
        J = Jelly(seed*10+i, p, up, z, E); J.lum = lum; c0 = J.X[:NB].mean(0)
        for k in range(int(warm*60)): J.advance()
        J.X += c0-J.X[:NB].mean(0); js.append(J)
    return js
if __name__ == '__main__':
    mode, out, sec = sys.argv[1], sys.argv[2], float(sys.argv[3]); W, H = map(int, sys.argv[4].split('x')); eye = np.array([0, 0, .1]); f = .78
    t = time.time(); js = group(); print(f"warm {time.time()-t:.0f}s finite {all(np.isfinite(J.X).all() for J in js)}", flush=True)
    if mode == 'sheet':
        ims = []
        for k in range(9):
            ims.append(finish(draw(js, W, H, eye, f, 6.)));
            for J in js:
                for _ in range(int(sec*60)): J.advance()
        Image.fromarray(np.vstack([np.hstack(ims[i:i+3]) for i in (0, 3, 6)])).save(out)
    else:
        fps = int(sys.argv[5]); p = subprocess.Popen(f"ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r {fps} -i - -c:v libx264 -crf 16 -preset fast -pix_fmt yuv420p {out}".split(), stdin=subprocess.PIPE)
        for k in range(int(sec*fps)):
            p.stdin.write(finish(draw(js, W, H, eye, f, 6.)).tobytes())
            for J in js:
                for _ in range(60//fps): J.advance()
        p.stdin.close(); p.wait()
    print(f"{time.time()-t:.0f}s")
