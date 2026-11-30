"""A video for a screen ends at the screen's size, as a still does (routes/generate.video_finish)."""
import base64
import io
import json
from argparse import Namespace
from pathlib import Path

from PIL import Image

from routes.generate import video_finish

WORKFLOWS = Path(__file__).resolve().parents[2] / "routes" / "workflows"


def graph(name="h3-loop.json"):
    return json.loads((WORKFLOWS / name).read_text())


def img(w, h):
    b = io.BytesIO()
    Image.new("RGB", (w, h)).save(b, "JPEG")
    return {"name": "input.png", "image": base64.b64encode(b.getvalue()).decode()}


def parts(g):
    loader = next(n for n in g.values() if n["class_type"] == "UpscaleModelLoader")
    fin = next(n for n in g.values() if "{{VIDEO-FINISH}}" in n["_meta"]["title"])
    return loader["inputs"]["model_name"], (fin["inputs"]["width"], fin["inputs"]["height"])


def test_a_16_9_still_on_a_4k_screen_comes_back_at_exactly_4k_through_x4():
    g = graph()
    assert video_finish(g, Namespace(width=1344, height=768, images=[img(3840, 2160)]), (3840, 2160)) == (3840, 2160)
    assert parts(g) == ("RealESRGAN_x4plus.pth", (3840, 2160))


def test_a_1080p_screen_needs_only_x2():
    g = graph()
    video_finish(g, Namespace(width=1344, height=768, images=[img(1920, 1080)]), (1920, 1080))
    assert parts(g) == ("RealESRGAN_x2plus.pth", (1920, 1080))


def test_a_portrait_picture_keeps_its_shape_inside_the_screen():
    g = graph("h3-i2v.json")
    video_finish(g, Namespace(width=768, height=1344, images=[img(1080, 1920)]), (3840, 2160))
    model, (w, h) = parts(g)
    assert model == "RealESRGAN_x2plus.pth" and h == 2160 and abs(w / h - 1080 / 1920) < 0.01


def test_every_video_graph_finishes_after_the_upscale_and_before_the_in_betweens():
    for name in ("h3-loop.json", "h3-i2v.json", "h3-fl2v.json", "h3-film.json"):
        g = graph(name)
        fin = next(k for k, n in g.items() if "{{VIDEO-FINISH}}" in n["_meta"]["title"])
        assert "{{UPSCALE_FLAG}}" in g[fin]["_meta"]["title"], name           # skipped with the upscale, inline
        assert g[g[fin]["inputs"]["image"][0]]["class_type"] == "ImageUpscaleWithModel", name
        rife = next(n for n in g.values() if n["class_type"] == "FrameInterpolate")
        assert rife["inputs"]["images"] == [fin, 0], name


def test_a_first_to_last_video_can_rest_on_its_two_pictures():
    from routes.generate import hold_ends
    g = graph("h3-fl2v.json")
    video = next(k for k, n in g.items() if n["class_type"] == "CreateVideo")
    drawn = g[video]["inputs"]["images"]
    hold_ends(g, 0.5, (2048, 2048))
    end = g[g[video]["inputs"]["images"][0]]
    start = g[end["inputs"]["image1"][0]]
    assert start["inputs"]["image2"] == drawn                       # the drawn video sits between the holds
    first, last = g[start["inputs"]["image1"][0]], g[end["inputs"]["image2"][0]]
    assert first["inputs"]["amount"] == last["inputs"]["amount"] == 24  # 0.5 s at the graph's 48 fps
    for held, tag in ((first, "{{LOAD-IMAGE}}"), (last, "{{LOAD-IMAGE-2}}")):
        scale = g[held["inputs"]["image"][0]]
        assert (scale["inputs"]["width"], scale["inputs"]["height"]) == (2048, 2048)
        up = g[scale["inputs"]["image"][0]]
        assert up["class_type"] == "ImageUpscaleWithModel"          # as sharp as the video's frames
        assert tag in g[up["inputs"]["image"][0]]["_meta"]["title"]
    for k, n in g.items():                                          # every link points at a node
        for v in n["inputs"].values():
            assert not (isinstance(v, list) and len(v) == 2 and isinstance(v[0], str)) or v[0] in g, (k, v)


def test_no_hold_leaves_the_graph_alone():
    from routes.generate import hold_ends
    assert hold_ends(graph("h3-fl2v.json"), 0, (1024, 1024)) == graph("h3-fl2v.json")
    assert hold_ends(graph("h3-i2v.json"), 1, (1024, 1024)) == graph("h3-i2v.json")
