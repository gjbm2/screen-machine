"""The Sketchfab pipeline stands a crooked fish up and names its parts; every scan is credited. (Built files: assets_check.py.)

    ~/.venvs/sm-aquarium/bin/python -m pytest aquarium/tools/assets_test.py -q
"""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from aquarium.tools import assets_sketchfab as S
from aquarium.tools.assets_picks import PICKS
from aquarium.tools.fetch_assets import sources

def test_every_scan_is_credited():
    have = sources()["smithsonian"]
    for name, p in PICKS.items():
        s = have[str(p.scan)]
        assert s["licence"] == "CC0-1.0" and s["url"].startswith("https://3d-api.si.edu/") and s["source"].startswith("http"), name


# ---------------------------------------------------------------------------------------------- the scan pipeline

EYE = (.12, .03, .018)


def grid(P, flip=False):
    h, w = P.shape[:2]
    i = np.arange(h * w).reshape(h, w)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    f = np.concatenate([np.stack([a, b, c], -1), np.stack([a, c, d], -1)])
    return P.reshape(-1, 3), f[:, ::-1] if flip else f


def plain_fish(bend=0.0):
    """A body, a tail sheet, two pectoral sheets: nose -z, back +y, dark on top with dark eyes. Returns verts, faces, light, part."""
    z, a = np.meshgrid(np.linspace(0, .8, 150), np.linspace(0, 2 * np.pi, 96), indexing="ij")
    r = np.sin(np.pi * (z / .8) ** .55) ** .8 + .06
    parts = [(*grid(np.stack([.07 * r * np.cos(a), .15 * r * np.sin(a), z], -1)), 0)]
    s, t = np.meshgrid(np.linspace(0, 1, 26), np.linspace(-1, 1, 26), indexing="ij")
    for off, flip in ((.002, False), (-.002, True)):
        parts.append((*grid(np.stack([0 * s + off, t * (.04 + .12 * s), .76 + .24 * s], -1), flip), 1))
        for side in (-1, 1):
            parts.append((*grid(np.stack([side * (.062 + .09 * s) + off, t * .05 * (.4 + s) - .03, .27 + .13 * s + 0 * t], -1), flip), 2))
    v = np.concatenate([p[0] for p in parts])
    count = np.cumsum([0, *(len(p[0]) for p in parts)])
    f = np.concatenate([p[1] + k for p, k in zip(parts, count)])
    part = np.concatenate([np.full(len(p[0]), p[2]) for p in parts])
    light = np.where(v[:, 1] > 0, .25, .6)
    eye = (np.hypot(v[:, 2] - .12, v[:, 1] - .03) < .018) & (part == 0)
    light[eye] = .01
    v[:, 0] += bend * (v[:, 2] - .4) ** 2
    return v, f, light, part, eye


def turned(v, seed):
    q = np.linalg.qr(np.random.default_rng(seed).normal(size=(3, 3)))[0]
    return v @ (q * np.sign(np.linalg.det(q))) * 173 + [40, -9, 300]


@pytest.mark.parametrize("seed", range(6))
def test_a_scan_lying_any_way_stands_up(seed):
    v, f, light, part, _ = plain_fish(bend=.35)
    out = S.measure(S.stand(turned(v, seed), f, light, S.Pick("x", EYE)), S.Pick("x", EYE))
    out = S.measure(S.straighten(out, S.thin(out, S.normals_of(out, f))), S.Pick("x", EYE))
    straight = plain_fish()[0]
    straight = S.measure(straight, S.Pick("x", EYE))
    body = part == 0
    assert abs(np.ptp(out[:, 2]) - 1) < 1e-6 and abs(out[:, 2].min() + .5) < 1e-6
    assert np.abs(out[body] - straight[body])[:, 2].max() < .03                       # nose first, right way round
    assert np.corrcoef(out[body, 1], straight[body, 1])[0, 1] > .99                    # back up
    assert np.corrcoef(out[part == 2, 0], straight[part == 2, 0])[0, 1] > .98          # and not mirrored
    k = np.digitize(out[body, 2], np.linspace(-.45, .25, 12))
    assert max(abs(np.median(out[body, 0][k == i])) for i in range(1, 12)) < .012      # the bend is gone (it was 0.05)


def test_parts_are_named():
    v, f, light, part, eye = plain_fish()
    v = S.measure(v, S.Pick("x", EYE))
    sheet = S.thin(v, S.normals_of(v, f))
    assert sheet[part > 0].mean() > .9 and sheet[(part == 0) & (v[:, 2] < .2)].mean() < .05
    red = S.pectorals(v, f, sheet)
    assert (red[part == 1] == 0).all() and red[part == 2].max() > .95
    far = np.abs(v[:, 0])
    assert red[(part == 2) & (far > .14)].mean() > .6 > .3 > red[(part == 2) & (far < .08)].mean()
    back = S.fold(v, f, red, angle=10)
    tips = (red > .8) & (v[:, 0] > 0)
    assert back[tips, 2].mean() > v[tips, 2].mean() + .015 and np.abs(back - v)[(part == 0) & (v[:, 2] < -.35)].max() == 0
    look = S.eyes(v, EYE)
    assert look[eye].mean() > .8 and look.sum() < 1.5 * eye.sum()
    uv = np.stack([v[f][..., 2] + .5, v[f][..., 1] + .5], -1)                          # a flat map from the side: x along, y up
    d = S.eye_texels(v, f, uv, EYE, 512)
    assert d[int((.5 + EYE[1]) * 512), int(EYE[0] * 512)] < .2 and d[256, 400] == 9


def test_a_ray_stands_up():
    s, a = np.meshgrid(np.linspace(0, 1, 40), np.linspace(0, 2 * np.pi, 80), indexing="ij")
    lobe = .3 + .2 * np.abs(np.cos(a))
    P = np.stack([s * lobe * np.cos(a), .05 * (1 - s) ** .7, s * np.sin(a) * np.where(np.sin(a) > 0, .30, .22) + .1], -1)
    top, f = grid(P)
    low, g = grid(P * [1, -.6, 1], True)
    v, f = np.concatenate([top, low]), np.concatenate([f, g + len(top)])
    light = np.repeat([.1, .7], len(top))
    p = S.Pick("x", EYE, flat=True)
    out = S.measure(S.stand(turned(v, 4), f, light, p), p)
    assert abs(np.ptp(out[:, 0]) - 1) < 1e-6 and out[:len(top), 1].mean() > out[len(top):, 1].mean()


def test_clean_keeps_the_hue_and_marks_silver():
    im = np.zeros((128, 128, 3), np.uint8)
    im[:64], im[64:, :100] = (90, 90, 92), (90, 40, 10)
    base, _, orm = (np.asarray(m, float) for m in S.clean(Image.fromarray(im), .8))
    assert orm[30, 60, 2] > 120 and orm[95, 40, 2] < 30
    assert base[30, 60].mean() > 150 and base[95, 40, 0] > 2 * base[95, 40, 2] and base[95, 103].sum() > 30


def test_a_wrong_guess_can_be_turned_over():
    v, f, light, *_ = plain_fish()
    v = v - v.mean(0)
    a, b = S.stand(v, f, light, S.Pick("x", EYE)), S.stand(v, f, light, S.Pick("x", EYE, upside=True, backwards=True))
    assert np.allclose(a * [1, -1, -1], b)


def test_licences_are_checked():
    info = {"uid": "u", "name": "n", "user": {"displayName": "a"}, "viewerUrl": "w", "license": {"slug": "cc0", "label": "CC0"}}
    assert S.credit(info)["licence"] == "CC0"
    with pytest.raises(ValueError):
        S.credit({**info, "license": {"slug": "by-nc", "label": "CC BY-NC"}})
    with pytest.raises(ValueError):
        S.credit({**info, "license": None})


def test_an_archive_cannot_leave_its_folder(tmp_path):
    import zipfile
    for name, ok in (("textures/a.png", True), ("../evil", False)):
        with zipfile.ZipFile(tmp_path / "a.zip", "w") as z:
            z.writestr(name, b"x")
        (tmp_path / "in").mkdir(exist_ok=True)
        if ok:
            S.unpack(tmp_path / "a.zip", tmp_path / "in")
            assert (tmp_path / "in" / name).read_bytes() == b"x"
        else:
            with pytest.raises(ValueError):
                S.unpack(tmp_path / "a.zip", tmp_path / "in")
    assert not (tmp_path / "evil").exists()
