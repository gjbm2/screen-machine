"""A mode's scenes taking turns by themselves (room_service/scene_cycle.py): when, which, on which screens, and the panel's settings."""
from __future__ import annotations

import asyncio
import copy
import json

import pytest
import pytest_asyncio

from room_service.roomstate.model import RoomConfig, validate
from room_service.scene_cycle import SceneCycle, family

from .conftest import Harness
from .test_scene_settings import MODES as BARE, SCREENS, TAGS, Renderer, change, live

FIRES = {"log-fire", "log-fire-stove", "log-fire-grate"}
MODES = {"default": "gallery", "modes": {
    "gallery": {"state": {}},
    "fireside": {"cycle": {"on": True, "every_min": 30}, "state": {}}},
    "transitions": [{"from": "*", "to": "*", "steps": ["rest"]}]}


@pytest_asyncio.fixture
async def h(tmp_path):
    (tmp_path / "modes.yaml").write_text(json.dumps(MODES))
    (tmp_path / "rooms.json").write_text(json.dumps({"den": {"name": "Den", "screens": list(SCREENS)}}))
    hz = Harness(tmp_path)
    hz.stream = Renderer(hz.stream.token)
    scenes = hz.stream.cat["presets"]["scenes"]
    scenes["log-fire-grate"] = {**copy.deepcopy(scenes["log-fire-stove"]), "label": "Grate"}
    hz.overrides = {"screens": SCREENS}
    await hz.start()
    try:
        yield hz
    finally:
        await hz.stop()


class Clock:
    t = 1000.0

    def __call__(self) -> float:
        return self.t


async def fireside(h: Harness, *screens: str) -> tuple[SceneCycle, Clock]:
    """The mode on, these screens on its fire; its timer looked at by hand, on a clock of the test's own."""
    cy, clock = h.svc.scene_cycle, Clock()
    await cy.stop()
    cy.now = clock
    st, _ = await h.api("PUT", "/api/v1/mode", {"mode": "fireside"})
    assert st == 202
    await h.wait(lambda: h.svc.coordinator.s["mode"]["current"] == "fireside"
                 and h.svc.coordinator.s["mode"]["target"] is None, 5, "the mode")
    for s in screens:
        await live(h, screen=s)
    await cy.look()
    return cy, clock


async def after(h: Harness, cy: SceneCycle, clock: Clock, minutes: float) -> list[str]:
    """What the screens show, that long later."""
    clock.t += minutes * 60
    was = len(cues(h))
    await cy.look()
    if len(cues(h)) > was:
        want = cues(h)[-1]["to"]
        want = want if isinstance(want, str) else want["preset"]
        await h.wait(lambda: want in shown(h), 5, "the new scene recorded")
        await asyncio.sleep(0.05)
        await cy.look()
    return shown(h)


def shown(h: Harness) -> list[str]:
    return [cy for s in SCREENS if (cy := SceneCycle._shows(h.screen(s)))]


def cues(h: Harness) -> list[dict]:
    return [c[2] for c in h.stream.calls_of("POST") if c[1].endswith("/cue")]


async def test_another_scene_every_so_often_the_same_on_every_screen_of_the_room(h):
    cy, clock = await fireside(h, "devtest", "north-screen")
    assert await after(h, cy, clock, 29) == ["log-fire"] * 2 and not cues(h)
    seen = {"log-fire"}
    for _ in range(2):                                   # each has its turn before one comes round again
        a, b = await after(h, cy, clock, 30)
        assert a == b and a not in seen
        seen.add(a)
    assert seen == FIRES
    last = a
    a, b = await after(h, cy, clock, 30)
    assert a == b != last and a in FIRES


async def test_a_scene_picked_by_hand_gets_its_full_time(h):
    cy, clock = await fireside(h, "devtest")
    clock.t += 25 * 60
    st, _ = await h.api("POST", "/api/v1/screens/devtest/cue", {"to": "log-fire-stove", "at": "now"})
    assert st == 202
    await cy.look()
    assert await after(h, cy, clock, 29) == ["log-fire-stove"]
    assert await after(h, cy, clock, 1) != ["log-fire-stove"]


async def test_a_scene_comes_on_with_its_kept_settings(h):
    cy, clock = await fireside(h, "devtest")
    for s in FIRES:
        assert (await change(h, s, {"set": {"fire_size": 0.9}}))[0] == 200
    await after(h, cy, clock, 30)
    assert cues(h)[-1]["to"]["params"] == {"fire_size": 0.9}


async def test_the_panel_turns_it_off_and_sets_how_often_and_a_restart_keeps_it(h):
    cy, clock = await fireside(h, "devtest")
    url = "/api/v1/modes/fireside/settings"
    st, m = await h.api("GET", "/api/v1/modes")
    s = m["modes"]["fireside"]["settings"]
    assert (s["cycle"]["default"], s["every_min"]["default"]) == (True, 30) and m["modes"]["gallery"]["settings"] == {}
    assert (await h.api("GET", "/api/v1/status"))[1]["mode_settings"] == {}
    st, r = await h.api("PATCH", url, {"set": {"cycle": False}})
    assert (st, r["values"]) == (200, {"cycle": False})
    await after(h, cy, clock, 500)
    assert not cues(h)
    assert (await h.api("PATCH", url, {"set": {"cycle": True, "every_min": 10}}))[1]["values"] == {"every_min": 10}
    await after(h, cy, clock, 9)                          # (from the change, not from when the fire was lit)
    assert not cues(h)
    await after(h, cy, clock, 1)
    assert len(cues(h)) == 1
    await h.restart_room()
    assert (await h.api("GET", "/api/v1/status"))[1]["mode_settings"] == {"fireside": {"every_min": 10}}
    assert (await h.api("PATCH", url, {"reset": True}))[1]["values"] == {}
    for bad, code in (({"set": {"every_min": 1}}, 400), ({"set": {"nope": 1}}, 400), ({"set": {"cycle": 1}}, 400), ({}, 400)):
        assert (await h.api("PATCH", url, bad))[0] == code, bad
    assert (await h.api("PATCH", "/api/v1/modes/gallery/settings", {"set": {}}))[0] == 404


async def test_only_in_its_mode_and_only_its_scenes(h):
    cy, clock = await fireside(h, "devtest")
    await live(h, scene="fractal-zoom", screen="north-screen")      # put on something else by hand: left on it
    await cy.look()
    a, b = await after(h, cy, clock, 30)
    assert a in FIRES - {"log-fire"} and b == "fractal-zoom"
    assert len(cues(h)) == 1


async def test_a_refused_scene_is_followed_by_another_in_a_minute(h):
    cy, clock = await fireside(h, "devtest")
    cue, tried = h.svc.stream.cue, []

    async def refuse(sid, body):
        from room_service.stream_client import StreamError
        tried.append(body["to"])
        raise StreamError("boom", "no", 500)
    h.svc.stream.cue = refuse
    await after(h, cy, clock, 30)
    await after(h, cy, clock, 0.5)
    assert len(tried) == 1
    h.svc.stream.cue = cue
    assert (await after(h, cy, clock, 0.5))[0] not in ("log-fire", tried[0])


def test_the_family_and_the_config():
    cat = {"presets": {"scenes": {"a": {"tags": TAGS}, "b": {"tags": TAGS}, "c": {"tags": {"modes": ["fireside"]}}, "d": {}}}}
    assert family("a", cat) == ["a", "b"] and family("c", cat) == [] and family(None, cat) == [] and family("a", None) == []

    def raw(cycle):
        out = copy.deepcopy(BARE)
        out["modes"]["a"]["cycle"] = cycle
        return out
    assert RoomConfig(raw({"every_min": 10}), []).modes["a"].cycle == {"on": True, "every_min": 10}
    assert RoomConfig(BARE, []).modes["a"].cycle is None
    for bad in (True, {"every_min": 1}, {"on": 1}, {"often": 5}):
        assert [i["code"] for i in validate(raw(bad), [])] == ["bad_cycle"], bad
