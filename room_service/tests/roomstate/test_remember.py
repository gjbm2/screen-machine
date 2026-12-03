"""remember (owner, 3 Dec: "I change sonos levels during a given mode (e.g. event). what happens? do we hard reset on
mode change, or retain sometimes?"): a row's value is the mode's starting point; a person's change while in it is the
mode's value next time, within model.REMEMBER_S."""

import pytest

from room_service.roomstate.model import REMEMBER_S
from room_service.tests.roomstate.harness import boot, example, go, make_room, sent


def _patch(raw):
    raw["modes"]["ambient"].setdefault("state", {})["sonos.lounge.volume"] = {"set": 30, "remember": True,
                                                                              "policy": "ignore"}


@pytest.mark.asyncio
async def test_a_change_by_hand_is_the_mode_s_value_next_time(tmp_path):
    clock = [1_000_000.0]
    r = make_room(tmp_path, example(_patch), now=lambda: clock[0])
    await boot(r)
    await go(r, "ambient")
    assert r.sonos.value["lounge.volume"] == 30
    r.sonos.value["lounge.volume"] = 42                  # turned up by hand (the Sonos app, the Room page)
    await go(r, "normal")
    r.sonos.value["lounge.volume"] = 10
    await go(r, "ambient")                                # back: where the person left it, not 30
    assert r.sonos.value["lounge.volume"] == 42
    r.sonos.value["lounge.volume"] = 30                  # put back to the mode's own value by hand: forgotten
    await go(r, "normal")
    r.sonos.value["lounge.volume"] = 10
    await go(r, "ambient")
    assert r.sonos.value["lounge.volume"] == 30


@pytest.mark.asyncio
async def test_a_remembered_value_is_forgotten_after_an_evening(tmp_path):
    clock = [1_000_000.0]
    r = make_room(tmp_path, example(_patch), now=lambda: clock[0])
    await boot(r)
    await go(r, "ambient")
    r.sonos.value["lounge.volume"] = 42
    await go(r, "normal")
    clock[0] += REMEMBER_S + 60                          # tomorrow
    await go(r, "ambient")
    assert r.sonos.value["lounge.volume"] == 30
    assert any(d.get("lounge.volume") == 30 for d in sent(r, "sonos"))


def test_remember_needs_a_value_to_start_from():
    from room_service.roomstate.model import ConfigError, RoomConfig
    from room_service.tests.roomstate.harness import fake_adapters

    def bad(raw):
        raw["modes"]["ambient"].setdefault("state", {})["sonos.lounge.volume"] = {"retrieve": "pre_live",
                                                                                  "remember": True}
    with pytest.raises(ConfigError, match="remember"):
        RoomConfig(example(bad), list(vars(fake_adapters()).values()))
