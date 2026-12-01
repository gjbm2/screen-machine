"""GET /api/generate/jpg_from_mp4: an MP4's first frame as a JPEG (routes/generate_api.py), in-process.

Until 1 Dec 2026 this file called a 2025 public server by address (gone); now it runs the real blueprint on a test app
with a small MP4 made here, and a URL source is served by a stand-in for requests.get (no network).
"""
from io import BytesIO

import cv2
import numpy as np
import pytest
from flask import Flask
from PIL import Image

from routes.generate_api import generate_api


@pytest.fixture
def mp4(tmp_path):
    path = tmp_path / "clip.mp4"
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 36))
    assert w.isOpened()
    for k in range(5):
        w.write(np.full((36, 64, 3), (0, 0, 200 - k), np.uint8))       # red (BGR)
    w.release()
    return path


@pytest.fixture
def client(tmp_path):
    app = Flask(__name__)
    app.config.update(TESTING=True, OUTPUT_DIR=str(tmp_path))
    app.register_blueprint(generate_api, url_prefix="/api")
    return app.test_client()


def is_red_jpeg(data):
    img = Image.open(BytesIO(data))
    r, g, b = img.convert("RGB").getpixel((32, 18))
    return img.format == "JPEG" and img.size == (64, 36) and r > 150 and g < 60 and b < 60


def test_jpg_from_mp4_with_an_output_path(client, mp4):
    r = client.get("/api/generate/jpg_from_mp4", query_string={"file": f"/output/{mp4.name}"})
    assert r.status_code == 200, r.data[:200]
    assert r.headers["Content-Type"].startswith("image/jpeg") and is_red_jpeg(r.data)


def test_jpg_from_mp4_with_a_url(client, mp4, monkeypatch):
    import requests

    class Resp:
        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            data = mp4.read_bytes()
            return (data[i:i + chunk_size] for i in range(0, len(data), chunk_size))

    asked = []
    monkeypatch.setattr(requests, "get", lambda url, **kw: asked.append(url) or Resp())
    url = "http://example.invalid/output/clip.mp4"
    r = client.get("/api/generate/jpg_from_mp4", query_string={"file": url})
    assert r.status_code == 200, r.data[:200]
    assert asked == [url] and is_red_jpeg(r.data)


def test_jpg_from_mp4_missing_file_param(client):
    assert client.get("/api/generate/jpg_from_mp4").status_code == 400


def test_jpg_from_mp4_missing_file(client):
    assert client.get("/api/generate/jpg_from_mp4", query_string={"file": "/output/none.mp4"}).status_code == 404
