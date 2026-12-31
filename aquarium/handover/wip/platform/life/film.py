"""A grey film of a cast through its pane, somebody 1.5 m before the glass; or a sheet of its paths.
    SCENE_FILM_SS=1 python .../film.py goldfish[:seed[:night]] SECONDS [from] [name]    -> <workspace>/platform/life/<name>.mp4, .png (a sheet of twelve moments), .paths.png"""
import sys, os
sys.path[:0] = ["aquarium/handover/wip/platform/life", "aquarium/handover/wip/platform"]
import numpy as np
from PIL import Image, ImageDraw
import real, fins_show as FS
from aquarium.tools import scene_film as F, common

HUE = {"goldfish": (.75, .30, .10), "zebra": (.35, .50, .85), "demasoni": (.12, .20, .60), "lab": (.85, .70, .12)}


def set_things(S):
    out = []
    u, v = np.meshgrid(np.linspace(0, np.pi, 14), np.linspace(0, 2 * np.pi, 20, endpoint=False), indexing="ij")
    ball = np.stack([np.sin(u) * np.cos(v), np.cos(u), np.sin(u) * np.sin(v)], -1).reshape(-1, 3)
    faces = FS._grid(14, 20, True)
    for m in range(S.c.shape[0]):
        P = S.c[m] + (ball * S.r[m]) @ S.q[m].T
        out.append((F.Plain(P, faces[:, ::-1], (.16, .15, .14)), P, np.eye(3)))
    from aquarium.service.world import life_core as C
    b = S.box[0]
    x, z = np.meshgrid(np.linspace(b[0], b[1], 40), np.linspace(b[4], b[5], 24), indexing="ij")
    P = np.stack([x.ravel(), C.floors(x.ravel(), z.ravel(), 0, S), z.ravel()], 1)
    out.append((F.Plain(P, FS._grid(40, 24), (.34, .30, .24)), P, np.eye(3)))
    return out


def main(what, seconds, start=30.0, name=None):
    cast, seed, night = (lambda p: p + ["1", "0"][len(p) - 1:])(what.split(":"))
    name = name or f"{cast}_{seed}_{night}"
    out = common.workspace() / "platform" / "life"
    out.mkdir(parents=True, exist_ok=True)
    w = real.World(cast, int(seed), float(night))
    b = w.S.box[0]
    pane = {"eye": np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2 - .065, b[5] + 1.5]), "ll": np.array([b[0], b[2], b[5]]), "lr": np.array([b[1], b[2], b[5]]), "ul": np.array([b[0], b[3], b[5]])}
    still = set_things(w.S)
    mesh = [FS.Mesh(g.row if g.row["name"] in ("ryukin", "mbuna") else {**g.row, "name": real.BODY[g.row["name"]]}, real.BODY[g.row["name"]] == "ryukin") for g in w.b.groups]
    names = [g.row["name"] for g in w.b.groups]
    skins = [F.Plain(np.zeros((len(mesh[k].colours), 3)), mesh[k].faces, mesh[k].colours / .3 * .6 * np.array(HUE[names[k]])) for k in w.b.kind]
    while w.t < start:
        w.step()
    size, track, sheet, said = (640, 360), [], [], []

    def things(t):
        while w.t < start + t - 1e-9:
            w.step()
        track.append(w.b.X.copy())
        for when, what_, who in w.life.news():
            said.append(f"{when - start:5.1f}  {who:2d} {w.life.name[who]} {what_}")
        return still + [(skins[i], mesh[w.b.kind[i]].points(w.b, i), w.b.R[i]) for i in range(w.b.n)]
    film = F.Film(out / f"{name}.mp4", size)
    n = int(seconds * F.FPS)
    for k in range(n):
        pic = F.picture(things(k / F.FPS), pane, k / F.FPS, None, F.WATER, size, None)
        film.add(pic)
        if k % (n // 12) == 0:
            sheet.append(Image.fromarray(pic))
    film.close()
    big = Image.new("RGB", (3 * 640, 4 * 360))
    for k, p in enumerate(sheet[:12]):
        ImageDraw.Draw(p).text((6, 4), f"{k * (n // 12) / F.FPS:.1f} s", fill=(255, 255, 255))
        big.paste(p, (k % 3 * 640, k // 3 * 360))
    big.save(out / f"{name}.png")
    # the paths over the next minute and a half, from the front and from above: the fluency of the ways, which a still cannot show
    line = [w.b.X.copy()]
    act = [list(w.life.on)]
    for k in range(int(60 * 60)):
        w.step()
        if k % 6 == 5:
            line.append(w.b.X.copy()), act.append(list(w.life.on))
    line = np.array(line)
    sc = 900
    im = Image.new("RGB", (int((b[1] - b[0]) * sc), int((b[3] - b[2] + b[5] - b[4]) * sc) + 10), (16, 20, 26))
    d = ImageDraw.Draw(im)
    top = int((b[3] - b[2]) * sc) + 10
    front, above = lambda p: ((p[0] - b[0]) * sc, (b[3] - p[1]) * sc), lambda p: ((p[0] - b[0]) * sc, top + (p[2] - b[4]) * sc)
    for m in range(w.S.c.shape[0]):
        for f, a in ((front, 1), (above, 2)):
            x, y = f(w.S.c[m])
            d.ellipse([x - w.S.r[m, 0] * sc, y - w.S.r[m, a] * sc, x + w.S.r[m, 0] * sc, y + w.S.r[m, a] * sc], outline=(70, 70, 70))
    rng = np.random.default_rng(1)
    for i in range(w.b.n):
        c = tuple(int(v) for v in np.clip(np.array(HUE[w.life.name[i]]) * 255 * rng.uniform(.6, 1.3), 40, 255))
        for f in (front, above):
            d.line([f(p) for p in line[:, i]], fill=c, width=2)
            for p in line[::10, i]:
                x, y = f(p)
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255))
    im.save(out / f"{name}.paths.png")
    print(out / f"{name}.mp4", *said, sep="\n")


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 30.0, sys.argv[4] if len(sys.argv) > 4 else None)
