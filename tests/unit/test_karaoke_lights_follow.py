"""Karaoke's "Lights follow" setting (owner, 1 Dec: a loopback in the karaoke settings): the room (mic) by default, or
the song itself; kept, and carried to the show's song feed in /now's settings (show_service/song_loop.py reads it)."""
import json

import pytest
from flask import Flask

from routes.karaoke import api
from routes.karaoke.store import LIGHTS_FOLLOW, Store


def test_the_room_is_the_default_and_the_choice_is_kept(tmp_path):
    st = Store(tmp_path / "state.json")
    assert LIGHTS_FOLLOW == ("room", "song")
    assert st.settings_view()["lights_follow"] == "room"                   # as always: the mic
    assert st.now_playing()["settings"]["lights_follow"] == "room"
    rev = st.s["player"]["rev"]
    assert st.settings(lights_follow="song")["lights_follow"] == "song"
    assert st.s["player"]["rev"] == rev                                    # the player isn't touched
    assert st.now_playing()["settings"]["lights_follow"] == "song"         # what the show's feed reads
    assert Store(tmp_path / "state.json").settings_view()["lights_follow"] == "song"   # kept
    with pytest.raises(ValueError):
        st.settings(lights_follow="loud")
    assert st.settings_view()["lights_follow"] == "song"
    assert st.settings(lights_follow="room")["lights_follow"] == "room"


def test_a_state_from_before_the_setting_reads_the_room(tmp_path):
    path = tmp_path / "state.json"
    Store(path).settings(lights_follow="song")
    d = json.loads(path.read_text())
    assert d["settings"].pop("lights_follow") == "song"
    path.write_text(json.dumps(d))
    assert Store(path).settings_view()["lights_follow"] == "room"


def test_the_api_takes_it_and_refuses_another_word(tmp_path, monkeypatch):
    st = Store(tmp_path / "state.json")
    monkeypatch.setattr(api, "store", lambda: st)
    monkeypatch.setattr(api.smconfig, "enabled", lambda cap: True)
    app = Flask(__name__)
    app.register_blueprint(api.karaoke_api, url_prefix="/api")
    c = app.test_client()
    r = c.post("/api/karaoke/settings", json={"lights_follow": "song"})
    assert r.status_code == 200 and r.get_json()["settings"]["lights_follow"] == "song"
    assert c.post("/api/karaoke/settings", json={"lights_follow": "mic"}).status_code == 400
    assert st.settings_view()["lights_follow"] == "song"
    assert c.post("/api/karaoke/settings", json={"lights_follow": "room"}).get_json()["settings"]["lights_follow"] == "room"
