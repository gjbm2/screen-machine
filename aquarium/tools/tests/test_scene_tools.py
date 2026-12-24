"""The scenes' common tools (scene_film, scene_glb, scene_still, reference_photos, unreal_dry): no Unreal, no card, no network, nothing of the house."""
import contextlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[3]


# -- scene_glb

def test_glb_round_trip(tmp_path):
    from aquarium.tools import scene_glb as G
    rng = np.random.default_rng(2)
    P = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1.0]])
    F = np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
    uv0, uv1, col = rng.uniform(0, 1, (4, 2)), rng.uniform(-2, 2, (4, 2)), rng.uniform(0, 1, (4, 4))
    G.glb(tmp_path / "SM_T.glb", "SM_T", P, F, G.smooth(P, F), [uv0, uv1], col, quiet=True)
    m = G.read(tmp_path / "SM_T.glb")
    assert m["name"] == "SM_T" and np.array_equal(m["faces"], F) and np.allclose(m["POSITION"], P)
    assert np.allclose(m["TEXCOORD_0"], uv0, atol=1e-6) and np.allclose(m["TEXCOORD_1"], uv1, atol=1e-6)
    assert np.array_equal(m["COLOR_0"], np.rint(col * 255).astype("u1"))
    c = G.check(tmp_path / "SM_T.glb")
    assert c["finite"] and c["winding_agrees"] == 1 and c["uv_sets"] == 2 and c["normal_length"] == [1.0, 1.0]
    assert not (tmp_path / "SM_T.part").exists()
    with pytest.raises(ValueError):
        G.glb(tmp_path / "bad.glb", "bad", P, F, G.smooth(P, F)[:3], [uv0], col, quiet=True)
    assert not (tmp_path / "bad.glb").exists()


# -- scene_film

def _blob_at(F, where, turn=np.eye(3)):
    P, faces = F._blob(.8, .2, .3)
    skin = F.Plain(P - [0, 0, .4], faces)
    return [(skin, (skin.mesh["points"] + where) @ turn.T, turn)]


def _seen(F, things, pane, size=(96, 54)):
    with_it, without = F.picture(things, pane, 1.0, size=size), F.picture([], pane, 1.0, size=size)
    mask = (with_it != without).any(2)
    ys, xs = np.nonzero(mask)
    return mask.sum(), xs.mean(), ys.mean()


def test_film_draws_through_any_pane():
    from aquarium.tools import scene_film as F
    pane = {"eye": np.array([0, 0, 2.0]), "ll": np.array([-.8, -.45, 0]), "lr": np.array([.8, -.45, 0]), "ul": np.array([-.8, .45, 0])}
    area, x, y = _seen(F, _blob_at(F, np.array([.4, 0, -1.0])), pane)
    # 1 m behind glass that is 2 m from the eye: it shows two thirds of the way out from the eye's line, so 0.267 m right of the middle of 1.6 m
    assert area > 20 and x == pytest.approx(96 * (.5 + .4 * 2 / 3 / 1.6), abs=1.5) and y == pytest.approx(27, abs=1.5)
    a = np.radians(35)                                               # the same room turned and moved: the same picture
    turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    moved = {k: v @ turn.T + [3, 0, -2] for k, v in pane.items()}
    things = [(s, P + [3, 0, -2], ax) for s, P, ax in _blob_at(F, np.array([.4, 0, -1.0]), turn)]
    area2, x2, y2 = _seen(F, things, moved)
    assert area2 == pytest.approx(area, rel=.08) and x2 == pytest.approx(x, abs=1) and y2 == pytest.approx(y, abs=1)
    behind = _blob_at(F, np.array([0, 0, 3.0]))                      # behind the eye: not drawn
    assert not (F.picture(behind, pane, 1.0, size=(96, 54)) != F.picture([], pane, 1.0, size=(96, 54))).any()


def test_film_takes_a_background(tmp_path):
    from aquarium.tools import scene_film as F
    pane = {"eye": np.array([0, 0, 2.0]), "ll": np.array([-.8, -.45, 0]), "lr": np.array([.8, -.45, 0]), "ul": np.array([-.8, .45, 0])}
    asked = []

    def red(size, t, p):
        asked.append((size, t))
        back = np.zeros((size[1], size[0], 3))
        back[..., 0] = .5
        return back, back
    F.film(tmp_path / "one.png", pane, lambda t: [], 2.0, 3.0, background=red, size=(32, 18))
    from PIL import Image
    pic = np.asarray(Image.open(tmp_path / "one.png"))
    assert asked == [((32, 18), 2.0)] and pic.shape == (18, 32, 3) and pic[..., 0].min() > 150 and pic[..., 1:].max() < 3


# -- scene_still

def test_still_steps_in_order_and_always_leaves(tmp_path, monkeypatch):
    from aquarium.tools import scene_still as S
    (tmp_path / "unreal").mkdir()
    (tmp_path / "unreal" / "session.log").write_text("UnrealEditor.exe Aquarium.uproject " + S.ADAPTER)
    for d in ("Python", "Shaders"):
        (tmp_path / "proj" / d).mkdir(parents=True)
    said, fail = [], set()

    def session(body):
        call = body.splitlines()[-1]
        said.append(call)
        if ".still(" in call:
            (tmp_path / "renders" / "unreal" / "pic" / "done.txt").write_text("ok")
        return not any(f in call for f in fail)
    monkeypatch.setattr(S.us, "session", session)
    monkeypatch.setattr(S.us, "running", lambda: True)
    monkeypatch.setattr(S.ur, "proj_dir", lambda: tmp_path / "proj")
    monkeypatch.setattr(S.ur, "gpu_lock", contextlib.nullcontext)
    monkeypatch.setattr(S, "workspace", lambda: tmp_path)
    monkeypatch.setattr(S, "renders", lambda: tmp_path / "renders")
    monkeypatch.setattr(S, "win", str)
    args = ["--module", "aq_bigtank", "--shaders", "bigtank*.hlsl", "--name", "pic", "--size", "640x360",
            "--call", "level=level('north-screen', 'posed')", "--call", "still=still({out}, {w}, {h}, warmup=8)", "--rest", "level('south-screen', 'none')"]
    S.main(args)
    out = tmp_path / "renders" / "unreal" / "pic"
    assert said == ["aq_bigtank.bring()", "aq_bigtank.materials()", "aq_bigtank.level('north-screen', 'posed')",
                    f"aq_bigtank.still(r'{out}', 640, 360, warmup=8)", "aq_bigtank.level('south-screen', 'none')", "aq_bigtank.leave()"]
    copied = sorted(p.name for p in (tmp_path / "proj").rglob("*") if p.is_file())
    assert "aq_bigtank.py" in copied and all(n == "aq_bigtank.py" or n.startswith("bigtank") for n in copied)      # nobody else's files
    said.clear()
    fail.add(".level('north")                                         # a step that fails: nothing after it, but the level is put back and left
    with pytest.raises(SystemExit):
        S.main(args)
    assert said == ["aq_bigtank.bring()", "aq_bigtank.materials()", "aq_bigtank.level('north-screen', 'posed')",
                    "aq_bigtank.level('south-screen', 'none')", "aq_bigtank.leave()"]
    said.clear()
    with pytest.raises(SystemExit):
        S.main(["--module", "aq_bigtank", "--shaders", "nothing-is-named-this*.hlsl", "--name", "pic"])
    with pytest.raises(SystemExit):
        S.main(["--module", "aq_bigtank", "--name", "pic", "--steps", "bring,polish"])
    assert said == []                                                 # a mistake in the asking reaches nothing


# -- reference_photos

def test_photos_stay_out_of_the_repo_and_say_nothing_private(tmp_path, monkeypatch):
    from PIL import Image

    from aquarium.tools import reference_photos as R
    with pytest.raises(SystemExit):
        R.outside_repo(str(REPO / "research_notes" / "ref"))
    with pytest.raises(SystemExit):
        R.outside_repo(str(REPO))
    out = R.outside_repo(str(tmp_path / "ref"))
    out.mkdir()
    assert R.CLIENT == {"User-Agent": "reference-image-lookup/1.0"}
    asked = []

    def get(url, limit=0):
        asked.append(url)
        if "commons.wikimedia.org/w/api.php" in url:
            return json.dumps({"query": {"pages": {str(i): {"title": f"File:Kelp {i}.jpg", "imageinfo": [{
                "thumburl": f"https://upload.example/{i}.jpg", "descriptionurl": f"https://commons.example/{i}",
                "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 4.0"}, "Artist": {"value": "someone"}}}]} for i in range(3)}}}).encode()
        import io
        b = io.BytesIO()
        Image.new("RGB", (300, 200), (10, 90, 160)).save(b, "JPEG")
        return b.getvalue()
    monkeypatch.setattr(R, "_get", get)
    rows = R.gather(out, ["giant kelp"], [])
    assert [r["n"] for r in rows] == [0, 1, 2] and rows[0]["licence"] == "CC BY-SA 4.0" and (out / "002.jpg").exists()
    assert "gsrsearch=giant+kelp" in asked[0]
    rows = R.gather(out, ["giant kelp"], [])                          # again: nothing new, nothing renumbered
    assert [r["n"] for r in rows] == [0, 1, 2] and json.loads((out / "rows.json").read_text()) == rows
    made = R.sheets(out, [r["n"] for r in rows])
    assert [p.name for p in made] == ["sheet0.jpg"] and Image.open(made[0]).size == (R.TILE[0] * R.ACROSS, R.TILE[1])


# -- unreal_dry: in a process of its own, because it stands in for `unreal` and guards every write in that process

SCRIPT = '''
import os
import unreal
import aq_lib
from aq_lib import Graph

def tabled(inputs):
    g = Graph("M_Tabled")
    with open(os.path.join(aq_lib.PROJECT, "Shaders", "demo.hlsl")) as f:
        code = f.read().replace("@GAIN@", "2.0")
    g.custom("tabled", code, {k: g.scalar(k, 1) for k in inputs}, ret=1, outs=(("Extra", 3),))

def good():
    g = Graph("M_Demo")
    c = g.custom("demo", "Extra = B.rgb; return A + B.x;", {"A": g.scalar("A", 1), "B": g.vector("B", (1, 2, 3))}, ret=1, outs=(("Extra", 3),))
    g.to(c, "Extra", "BASE_COLOR")
    g.done()

def loose():
    g = Graph("M_Loose")
    c = g.custom("loose", "return @SCALE@ * A;", {"A": g.scalar("A", 1)})
    d = g.node("Custom", code="return 1;", description="by hand")
    one = unreal.CustomInput()
    one.set_editor_property("input_name", "Unfed")
    d.set_editor_property("inputs", [one])
    g.wire(g.scalar("Z", 1), "", c, "Nope")
    g.to(c, "Missing", "BASE_COLOR")

def writes():
    open(__file__ + ".written", "w").write("x")

def refuses():
    if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name().startswith("/Game/Demo."):
        raise RuntimeError("another level is open")
'''


def _dry(tmp_path, *calls):
    (tmp_path / "aq_demo.py").write_text(SCRIPT)
    (tmp_path / "Shaders").mkdir(exist_ok=True)
    (tmp_path / "Shaders" / "demo.hlsl").write_text("// a shader of the test's own\nfloat3 glow = float3(A, B, A * B) * @GAIN@;\n"
                                                    "Extra = glow * 0.5 + float3(0.1, 0.2, 0.3);\nreturn dot(glow, float3(0.3, 0.6, 0.1));\n")
    (tmp_path / "demo_tables.py").write_text('NODES = {"demo": (("demo",), "float A, float B", "float3 Extra")}\n')
    return subprocess.run([sys.executable, "-m", "aquarium.tools.unreal_dry", "aq_demo", *calls, "--python", str(tmp_path), "--work", str(tmp_path),
                           "--project", str(tmp_path), "--nodes", "demo_tables"], cwd=REPO, capture_output=True, text=True, timeout=120,
                          env={**os.environ, "PYTHONPATH": f"{REPO}{os.pathsep}{tmp_path}"})


def test_dry_run_passes_a_sound_script(tmp_path):
    r = _dry(tmp_path, "good()", "open=/Game/Reef.Reef", "!refuses()", "open=/Game/Demo.Demo", "refuses()", "tabled(['A', 'B'])")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "dry run: clean (2 Custom nodes" in r.stdout and "refused, as it should" in r.stdout and "node 'tabled': 2 inputs, 1 more outputs = demo" in r.stdout


def test_dry_run_finds_the_faults(tmp_path):
    r = _dry(tmp_path, "loose()", "writes()", "!good()", "tabled(['A', 'C'])")
    assert r.returncode == 1, r.stdout + r.stderr
    for words in ("'Nope'", "@SCALE@", "'Missing'", "'by hand': inputs with no wire: ['Unfed']", "DID NOT RUN: writes()", "RAN, and should have refused: good()",
                  "'tabled' is demo: only the node has ['C'], only the shader's table has ['B']"):
        assert words in r.stdout, (words, r.stdout)
    assert "does not write outside its own folder" in r.stderr and not (tmp_path / "aq_demo.py.written").exists()
