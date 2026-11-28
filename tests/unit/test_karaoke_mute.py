"""Karaoke's mute (the Now playing panel's speaker): the sound silent, the song and its clock running on."""
from flask import Flask

from routes.karaoke import api
from routes.karaoke.store import Store


def _ready(st, title, secs):
    s = st.add_song({"kind": "text", "q": title})
    st.update_song(s["id"], status="ready", audio_s=secs)
    return s["id"]


def test_muted_is_a_setting_off_by_default_and_the_song_runs_on(tmp_path):
    st = Store(tmp_path / "state.json")
    assert st.settings_view()["muted"] is False
    sid = _ready(st, "a", 100.0)
    st.queue_add(sid)
    st.control("play")
    rev = st.s["player"]["rev"]
    assert st.settings(muted=True)["muted"] is True
    assert st.s["player"]["state"] == "playing" and st.s["player"]["rev"] == rev   # the player isn't touched
    assert Store(tmp_path / "state.json").settings_view()["muted"] is True             # kept
    assert st.settings(muted=False)["muted"] is False


def test_the_api_takes_muted(tmp_path, monkeypatch):
    st = Store(tmp_path / "state.json")
    monkeypatch.setattr(api, "store", lambda: st)
    monkeypatch.setattr(api.smconfig, "enabled", lambda cap: True)
    app = Flask(__name__)
    app.register_blueprint(api.karaoke_api, url_prefix="/api")
    c = app.test_client()
    r = c.post("/api/karaoke/settings", json={"muted": True})
    assert r.status_code == 200 and r.get_json()["settings"]["muted"] is True
    assert c.post("/api/karaoke/settings", json={"muted": False}).get_json()["settings"]["muted"] is False
