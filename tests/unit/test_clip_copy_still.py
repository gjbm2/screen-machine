"""A clip copied into another bucket names its still's copy there, not the original's name (routes/bucketer.py)."""
import json


def test_copied_clip_names_the_still_copy(monkeypatch, tmp_path):
    import routes.bucketer as bk
    src, dst = tmp_path / "north-screen", tmp_path / "south-screen"
    src.mkdir()
    dst.mkdir()
    clip = src / "20261221-032023-aaaa.mp4"
    clip.write_bytes(b"x")
    (src / (clip.name + ".json")).write_text(json.dumps({"still": "20261221-030617-orig.jpg", "clip": {"eased": True}}))
    monkeypatch.setattr(bk, "bucket_path", lambda s: tmp_path / s)
    monkeypatch.setattr(bk, "extract_metadata", lambda p: None, raising=False)
    out = bk._append_to_bucket("south-screen", clip, metadata={"still": "20261221-030617-copy.jpg"})
    meta = json.loads((out.parent / (out.name + ".json")).read_text())
    assert meta["still"] == "20261221-030617-copy.jpg"
    assert meta["clip"] == {"eased": True}
