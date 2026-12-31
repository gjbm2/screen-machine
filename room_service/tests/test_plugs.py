"""Smart plugs (adapters/plugs.py, plug_drivers.py, plugs_api.py): plug.<id> on/off through a driver, the file and the
secret kept apart, and adding/removing one live (its entry, its secret, its card in rooms.json, its target). Only the
virtual driver runs here: no plug on the LAN is reached, and no scan is run."""

from __future__ import annotations

import json

import pytest

import smconfig
from room_service.adapters import plug_drivers
from room_service.adapters import plugs as plugs_mod
from room_service.adapters.plug_drivers import Driver, PlugError
from room_service.roomstate.contract import Placeholder

from .conftest import Harness


@pytest.fixture(autouse=True)
def _own_secrets(tmp_path, monkeypatch):
    """No test here asks for a real plug's key, nor the house's Tapo account."""
    monkeypatch.setattr(plug_drivers, "secret_path", lambda pid: tmp_path / "secrets" / f"{pid}.json")


@pytest.fixture
def plug_files(tmp_path, monkeypatch):
    f = tmp_path / "plugs.json"
    f.write_text(json.dumps({"_note": "test", "plugs": {}}))
    monkeypatch.setattr(plugs_mod, "plugs_file", lambda: f)
    rooms = tmp_path / "rooms.json"
    rooms.write_text(json.dumps({"drawing-room": {"name": "Drawing room", "screens": ["devtest"]}}))
    return f, rooms, tmp_path


async def test_virtual_plugs_switch_and_read_back(tmp_path):
    a = plugs_mod.PlugAdapter({"tree": {"label": "Tree", "driver": "virtual"},
                               "garland": {"label": "Garland", "driver": "virtual"}}, tmp_path)
    assert a.members == ["tree", "garland"] and a.label("tree") == "Tree"
    assert a.normalize("tree", True) == "on" and a.normalize("tree", "off") == "off"
    with pytest.raises(ValueError):
        a.normalize("tree", "dim")
    assert {m: r.value for m, r in (await a.read(a.members)).items()} == {"tree": "off", "garland": "off"}
    out = await a.apply({"tree": "on"}, {})
    assert out.status == "ok" and out.members["tree"].status == "ok"
    assert (await a.read(["tree", "garland"]))["tree"].value == "on"
    # a fresh adapter (a restart) reads the same state back
    b = plugs_mod.PlugAdapter({"tree": {"label": "Tree", "driver": "virtual"}}, tmp_path)
    assert (await b.read(["tree"]))["tree"].value == "on"


class Dead(Driver):
    id = "dead"

    async def get(self) -> bool:
        raise PlugError("no answer")

    async def set(self, on: bool) -> None:
        raise PlugError("no answer")


async def test_one_plug_down_leaves_only_it_unknown(tmp_path, monkeypatch):
    monkeypatch.setitem(plug_drivers.DRIVERS, "dead", Dead)
    a = plugs_mod.PlugAdapter({"ok": {"driver": "virtual"}, "down": {"driver": "dead"}}, tmp_path)
    got = await a.read(["ok", "down"])
    assert got["ok"].value == "off" and got["down"].value is None and a.errors["down"] == "no answer"
    with pytest.raises(PlugError):
        await a.read(["down"])                       # none answers: the read raises (the belief goes stale)
    out = await a.apply({"ok": "on", "down": "on"}, {})
    assert out.status == "failed" and out.members["ok"].status == "ok" and out.members["down"].status == "failed"


async def test_a_driver_this_machine_cant_run_refuses_without_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(plug_drivers, "in_the_house", lambda state_dir: True)          # homekit: contacts nothing
    a = plugs_mod.PlugAdapter({"hk": {"driver": "homekit"}, "typo": {"driver": "nope"}}, tmp_path)
    assert (await a.apply({"hk": "on"}, {})).members["hk"].retry is False
    assert "no driver" in a.errors["typo"] and (await a.apply({"typo": "on"}, {})).status == "failed"


def test_from_config(plug_files, monkeypatch):
    f, _, tmp = plug_files
    f.write_text(json.dumps({"plugs": {"tree": {"driver": "virtual"}, "Bad Id": {"driver": "virtual"}}}))
    a = plugs_mod.from_config(f, tmp)
    assert isinstance(a, plugs_mod.PlugAdapter) and a.members == ["tree"]
    monkeypatch.setattr(smconfig, "enabled", lambda cap: cap != "plugs")
    assert isinstance(plugs_mod.from_config(f, tmp), Placeholder)
    assert plugs_mod.from_config(tmp / "none.json", tmp) is None


def test_drivers_catalog_and_fields():
    cat = {d["id"]: d for d in plug_drivers.catalog()}
    assert set(cat) == {"virtual", "tuya", "tapo", "homekit"} and cat["virtual"]["unavailable"] is None
    assert cat["homekit"]["unavailable"]
    assert any(x.get("secret") for x in cat["tuya"]["fields"])
    assert plug_drivers.TuyaDriver.check({"host": "1.2.3.4"}) == "Device id is needed"
    assert plug_drivers.TuyaDriver.check({"host": "1.2.3.4", "device_id": "x", "local_key": "k"}) is None
    assert plugs_mod.new_id("Christmas tree!", {"christmas-tree"}) == "christmas-tree-2"


async def test_add_switch_and_remove_a_plug_live(plug_files, make_harness):
    f, rooms, tmp = plug_files
    h: Harness = await make_harness(service={"rooms_file": str(rooms)})
    st, v = await h.api("GET", "/api/v1/plugs")
    assert st == 200 and v["plugs"] == [] and {d["id"] for d in v["drivers"]} == {"virtual", "tuya", "tapo", "homekit"}
    st, _ = await h.api("POST", "/api/v1/plugs", {"label": "Tree", "room": "drawing-room", "driver": "tuya",
                                                   "fields": {"host": "192.0.2.9"}})
    assert st == 400                                 # Tuya needs its device id and key
    st, p = await h.api("POST", "/api/v1/plugs", {"label": "Xmas tree", "room": "drawing-room", "driver": "virtual"})
    assert st == 201 and p == {"id": "xmas-tree", "target": "plug.xmas-tree"}
    assert json.loads(f.read_text())["plugs"]["xmas-tree"] == {"label": "Xmas tree", "driver": "virtual"}
    assert {"power": "plug.xmas-tree", "settings": []} in json.loads(rooms.read_text())["drawing-room"]["effects"]
    st, desc = await h.api("GET", "/api/v1/room/describe")
    assert "plug.xmas-tree" in desc["targets"]
    st, _ = await h.api("POST", "/api/v1/plugs", {"label": "Lamp", "room": "drawing-room", "driver": "tuya",
                                                   "fields": {"host": "192.0.2.9", "device_id": "abc", "local_key": "s3"}})
    assert st == 201
    assert json.loads(f.read_text())["plugs"]["lamp"] == {"label": "Lamp", "driver": "tuya", "host": "192.0.2.9",
                                                          "device_id": "abc"}           # the key is not in the file
    assert json.loads((tmp / "secrets" / "lamp.json").read_text()) == {"local_key": "s3"}
    st, _ = await h.api("DELETE", "/api/v1/plugs/lamp")
    assert st == 200 and not (tmp / "secrets" / "lamp.json").exists()
    st, _ = await h.api("DELETE", "/api/v1/plugs/xmas-tree")
    assert st == 200 and json.loads(f.read_text())["plugs"] == {}
    assert json.loads(rooms.read_text())["drawing-room"]["effects"] == []
    st, desc = await h.api("GET", "/api/v1/room/describe")
    assert "plug.xmas-tree" not in desc["targets"]


def test_shared_secrets_tapo_account_and_tuya_keys(plug_files):
    f, rooms, tmp = plug_files
    T = plug_drivers.TapoDriver
    assert not T.account_saved() and T.check({"host": "1.2.3.4"}) == "Tapo account email is needed"
    T.keep_secrets("tree", {"host": "1.2.3.4", "username": "a@b.c", "password": "pw"})
    assert plug_drivers.read_shared("tapo") == {"username": "a@b.c", "password": "pw"}
    assert not (tmp / "secrets" / "tree.json").exists()          # the account isn't the plug's own secret
    assert T.account_saved() and T.check({"host": "5.6.7.8"}) is None
    T.keep_secrets("lamp", {"host": "5.6.7.8"})                   # blank keeps the saved account
    assert plug_drivers.read_shared("tapo")["password"] == "pw"
    Y = plug_drivers.TuyaDriver
    assert Y.check({"host": "1.2.3.4", "device_id": "dev1"}).startswith("Local key is needed")
    plug_drivers.write_shared("tuya_keys", {"dev1": {"local_key": "fresh"}})
    assert Y.check({"host": "1.2.3.4", "device_id": "dev1"}) is None
    assert Y("x", {"device_id": "dev1"}, {"local_key": "old"})._key() == "fresh"   # Smart Life's latest wins
    assert Y("x", {"device_id": "dev2"}, {"local_key": "old"})._key() == "old"


# -- Tapo plugs: a stale session, and a plug that speaks only TPAP (5 Dec) ----------------------------------------------
class FakeTapoPlug:
    """One Tapo plug as both libraries see it: ``speaks`` is what it announces (KLAP or TPAP). python-kasa's kept
    session dies when the plug restarts or changes protocol (``epoch`` moves on)."""

    def __init__(self, speaks="KLAP"):
        self.speaks, self.on, self.epoch = speaks, False, 0
        self.kasa_connects = self.tapo_connects = 0

    def restart(self, speaks=None):
        self.epoch += 1
        self.speaks = speaks or self.speaks


def _fake_libs(monkeypatch, plug: FakeTapoPlug, tapo_installed=True):
    import importlib.machinery
    import sys
    import types

    class KasaDevice:
        def __init__(self):
            self.epoch, self.is_on, self.alias, self.model = plug.epoch, plug.on, "Bar", "P100"

        def _check(self):
            if self.epoch != plug.epoch or plug.speaks != "KLAP":
                raise RuntimeError("Unable to query the device: session gone")

        async def update(self):
            self._check()
            self.is_on = plug.on

        async def turn_on(self):
            self._check()
            plug.on = True

        async def turn_off(self):
            self._check()
            plug.on = False

        async def disconnect(self):
            pass

    class Discover:
        @staticmethod
        async def discover_single(host, **kw):
            if plug.speaks != "KLAP":
                raise RuntimeError(f"Device {host} (SMART.TAPOPLUG) uses unsupported encryption type TPAP, enabling "
                                   "third-party compatibility in the official app may help")
            plug.kasa_connects += 1
            return KasaDevice()

    kasa = types.ModuleType("kasa")
    kasa.Discover, kasa.Credentials = Discover, lambda u, p: (u, p)
    monkeypatch.setitem(sys.modules, "kasa", kasa)

    class Handler:
        def __init__(self):
            self.epoch = plug.epoch

        def _check(self):
            if self.epoch != plug.epoch:
                raise RuntimeError("session gone")

        async def on(self):
            self._check()
            plug.on = True

        async def off(self):
            self._check()
            plug.on = False

        async def get_device_info(self):
            self._check()
            return types.SimpleNamespace(device_on=plug.on, nickname="Bar", model="P100")

    class ApiClient:
        def __init__(self, user, password, timeout_s=None):
            assert (user, password) == ("a@b.c", "pw") and timeout_s == plug_drivers.TapoDriver.TPAP_TIMEOUT_S

        async def p100(self, host):
            plug.tapo_connects += 1
            return Handler()

    tapo = types.ModuleType("tapo")
    tapo.ApiClient = ApiClient
    tapo.__spec__ = importlib.machinery.ModuleSpec("tapo", None)
    monkeypatch.setitem(sys.modules, "tapo", tapo)
    real = plug_drivers.importlib.util.find_spec
    monkeypatch.setattr(plug_drivers.importlib.util, "find_spec",
                        lambda name, *a: (tapo.__spec__ if tapo_installed else None) if name == "tapo" else
                        kasa if name == "kasa" else real(name, *a))
    monkeypatch.setattr(plug_drivers, "read_shared", lambda name: {"username": "a@b.c", "password": "pw"})
    monkeypatch.setattr(plug_drivers, "in_the_house", lambda state_dir: True)          # the libraries are fakes


async def test_tapo_a_stale_session_is_reconnected_inside_the_same_call(tmp_path, monkeypatch):
    plug = FakeTapoPlug()
    _fake_libs(monkeypatch, plug)
    a = plugs_mod.PlugAdapter({"bar": {"label": "Bar", "driver": "tapo", "host": "127.0.0.9"}}, tmp_path)
    assert (await a.read(["bar"]))["bar"].value == "off" and plug.kasa_connects == 1
    plug.restart()                                                 # the kept session is dead now
    out = await a.apply({"bar": "on"}, {})                         # ... and the mode switch still lands
    assert out.status == "ok" and plug.on and plug.kasa_connects == 2 and plug.tapo_connects == 0


async def test_tapo_a_plug_that_went_back_to_tpap_is_still_switched(tmp_path, monkeypatch, caplog):
    plug = FakeTapoPlug()
    _fake_libs(monkeypatch, plug)
    a = plugs_mod.PlugAdapter({"bar": {"label": "Bar", "driver": "tapo", "host": "127.0.0.9"}}, tmp_path)
    assert (await a.read(["bar"]))["bar"].value == "off"
    plug.restart("TPAP")                                           # Third-Party Compatibility left it
    with caplog.at_level("WARNING", logger="room_service.plugs"):
        out = await a.apply({"bar": "on"}, {})
    assert out.status == "ok" and plug.on and plug.tapo_connects == 1 and a.errors["bar"] == ""
    assert any("speaks only TPAP" in r.message for r in caplog.records)
    assert (await a.read(["bar"]))["bar"].value == "on" and plug.tapo_connects == 1   # the handler is kept
    plug.restart("KLAP")                                           # the setting reached it again: the same read
    assert (await a.read(["bar"]))["bar"].value == "on" and plug.kasa_connects == 2   # goes back to python-kasa
    plug.restart("TPAP")
    assert (await a.read(["bar"]))["bar"].value == "on" and plug.tapo_connects == 2
    plug.restart()                                                 # still TPAP, the tapo session gone
    assert (await a.apply({"bar": "off"}, {})).status == "ok" and not plug.on and plug.tapo_connects == 3


async def test_tapo_tpap_without_the_tapo_library_says_what_to_do_and_logs_each_change_once(tmp_path, monkeypatch,
                                                                                            caplog):
    plug = FakeTapoPlug("TPAP")
    _fake_libs(monkeypatch, plug, tapo_installed=False)
    a = plugs_mod.PlugAdapter({"bar": {"label": "Bar", "driver": "tapo", "host": "127.0.0.9"}}, tmp_path)
    with caplog.at_level("INFO", logger="room_service.plugs"):
        out = await a.apply({"bar": "on"}, {})
        assert out.status == "failed" and "Third-Party Compatibility" in out.detail and not plug.on
        await a._get("bar")
        await a._get("bar")
        plug.restart("KLAP")
        assert await a._get("bar") == "off"
    said = [r.message for r in caplog.records]
    assert sum("Third-Party Compatibility" in m for m in said) == 1 and sum("answering again" in m for m in said) == 1


@pytest.mark.parametrize("driver", [k for k, d in plug_drivers.DRIVERS.items() if d.REAL])
def test_only_the_houses_own_room_service_gets_a_real_plug(tmp_path, driver):
    """23 Dec: a test that went through every mode switched the owner's real plugs, a monitor's among them."""
    raw = {"label": "Bar", "driver": driver, "host": "127.0.0.9", "device_id": "x"}
    for elsewhere in (tmp_path, tmp_path / "room", None):
        assert type(plug_drivers.make("bar", raw, elsewhere)) is plug_drivers.VirtualDriver
        assert type(plugs_mod.PlugAdapter({"bar": raw}, elsewhere).drivers["bar"]) is plug_drivers.VirtualDriver
    assert type(plug_drivers.make("bar", raw, smconfig.state("room"))) is plug_drivers.DRIVERS[driver]


def test_every_driver_but_the_virtual_one_is_marked_real():
    assert [k for k, d in plug_drivers.DRIVERS.items() if not d.REAL] == ["virtual"]
