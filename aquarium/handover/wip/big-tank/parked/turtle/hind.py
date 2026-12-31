import time, numpy as np
from PIL import Image
from aquarium.tools import bigtank_turtle_skin as S, bigtank_turtle as T
t0 = time.time(); px = 1024
c, r = S.maps(px)
print("maps(%d) %.0fs" % (px, time.time() - t0), c.shape)
h, w = r.shape[1:]; per = w / (2 * T.HALF)
img = np.clip(c[2], 0, 1) ** (1 / 2.2)
z0, z1 = int(.60 * h / T.LENGTH), int(.95 * h / T.LENGTH)
x0, x1 = int((T.HALF + .02) * per), int((T.HALF + .60) * per)
crop = (img[z0:z1, x0:x1] * 255).astype(np.uint8)
Image.fromarray(crop).resize((crop.shape[1] * 2, crop.shape[0] * 2), Image.LANCZOS).save("/tmp/claude-1000/s/509632751876/scratchpad/turtle/hind.png")
