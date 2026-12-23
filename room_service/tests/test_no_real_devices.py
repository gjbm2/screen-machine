"""A room_service built in a test on the shipped deployment has no way to a real device, whatever kind it is (owner,
23 Dec: "it should NEVER be possible for testing to control real devices"). Every adapter is named here with what it
is, so a new kind of device fails these tests until someone has said what a test gets instead of it.

Two rooms: the one the suite's harness builds, and the production build with nothing replaced but its state dir."""

from __future__ import annotations

import json
import sys

import pytest
from aiohttp.test_utils import TestServer
from yarl import URL

import smconfig
from room_service import config as rc
from room_service.adapters import plug_drivers, plugs
from room_service.roomstate.contract import Placeholder
from room_service.roomstate.fakes import FakeLevel
from room_service.service import RoomService
from smconfig import isolate

from .conftest import STREAM_TOKEN, Harness
from .fakes import FakeSnapshotter

pytestmark = pytest.mark.skipif(smconfig.deployment().id != "finsbury", reason="finsbury's devices")

# the room's own: files in the state dir, and what it asks of the pages, the renderer and the adapters below
OWN = {"screens", "page", "diag", "sensor_mask", "brightness", "director", "log", "autopilot", "ambience"}
DEVICES = {"plug", "mirror_ball", "mirror_ball_motor", "pinspots", "blinds", "hue", "sonos", "tv", "light", "show"}

_tried: list | None = None               # the addresses this process connects or sends to, while a test listens


def _hook(event: str, args) -> None:
    if _tried is not None and event in ("socket.connect", "socket.sendto") and isinstance(args[1], tuple):
        _tried.append(args[1][:2])


@pytest.fixture
def tried():
    global _tried
    if not getattr(_hook, "on", False):
        sys.addaudithook(_hook)
        _hook.on = True
    _tried = []
    yield _tried
    _tried = None


@pytest.fixture
def shipped(tmp_path, monkeypatch):
    """finsbury's own room.yaml, screens, rooms, modes and patch; what it writes goes to tmp_path."""
    assert isolate.isolated()
    monkeypatch.setattr(rc, "DEFAULT_DESTINATIONS", smconfig.path("publish-destinations.json"))
    cfg = rc.load_config(smconfig.path("room", "room.yaml"))
    cfg.state_dir, cfg.output_dir = tmp_path / "state", tmp_path / "output"
    cfg.token_file, cfg.page_keys_file = tmp_path / "room.token", tmp_path / "page_keys.json"
    cfg.ingest.sensors_file = tmp_path / "room_sensors.json"
    return cfg


def by_kind(svc: RoomService) -> dict:
    got = {a.subsystem: a for a in svc.adapters}
    assert set(got) <= OWN | DEVICES, f"what does a test get for {sorted(set(got) - OWN - DEVICES)}? Say it here"
    return got


def assert_virtual(a) -> None:
    assert type(a) is plugs.PlugAdapter
    assert set(a.drivers) == set(json.loads(smconfig.path("room", "plugs.json").read_text())["plugs"])
    assert all(type(d) is plug_drivers.VirtualDriver for d in a.drivers.values())


async def test_the_harness_room_on_the_shipped_files_has_no_driver_at_all(tmp_path, shipped, tried):
    h = Harness(tmp_path)

    def config():
        (tmp_path / "stream.token").write_text(STREAM_TOKEN + "\n")
        (tmp_path / "stream.token").chmod(0o600)
        shipped.stream_url, shipped.stream_token_file = h.stream.url, tmp_path / "stream.token"
        shipped.flask_url, shipped.flask_ws, shipped.art_page_base = h.flask.url, h.flask.ws_url, "http://127.0.0.1:1"
        shipped.sonos_enabled = False
        return shipped
    h.config = config
    try:
        await h.start()
        got = by_kind(h.svc)
        for kind in (DEVICES & set(got)) - {"plug", "blinds"}:
            assert isinstance(got[kind], Placeholder), (kind, type(got[kind]))
        assert type(got["blinds"]) is FakeLevel
        assert_virtual(got["plug"])
        assert h.svc.dmx.hue is None and h.svc.dmx.hue_adapter is None      # Art-Net comes in; no Hue stream goes out
        ours = {URL(u).port for u in (h.url, h.stream.url, h.flask.url, h.flask.ws_url)}
        assert tried and all(host == "127.0.0.1" and port in ours for host, port in tried), (set(tried), ours)
    finally:
        await h.stop()


async def test_the_production_build_outside_the_house_has_no_real_driver(shipped, tried):
    """Every device its default, and only the state dir isn't the machine's own: not one real driver, whatever the
    files say (adapters.build_adapters, plug_drivers.in_the_house). The network being cut is a second wall, not the
    first."""
    svc = RoomService(shipped, snapshotter=FakeSnapshotter(), token="r" * 64)
    server = TestServer(svc.app, host="127.0.0.1")
    await server.start_server()
    try:
        got = by_kind(svc)
        assert set(got) == OWN | DEVICES
        assert_virtual(got["plug"])
        assert svc.dmx.hue is None
        for kind in DEVICES - {"plug"}:
            assert isinstance(got[kind], Placeholder), (kind, type(got[kind]))
        houses = {t for t in tried if not str(t[0]).startswith("127.")}
        assert not houses and ("127.0.0.1", smconfig.port("show")) not in tried, tried
    finally:
        await server.close()
