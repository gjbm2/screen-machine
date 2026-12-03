"""Appliances in the art director's light groups (appliances.py; owner, 28 Oct): their config, what a scene asks of
them, the paced sends, the scenes that fit them, a mode's light scene tags, and the director driving them end to end."""
import asyncio
import json

from show_service import appliances as ap
from show_service import light_scenes as ls
from show_service.tests import test_light_scenes as tls

APPS_RAW = {
    "ball": {"label": "Ball", "controls": {"pan_spin": {
        "power": {"target": "ball.main", "on": "spin", "off": "stop"},
        "speed": {"target": "ball_motor.speed", "words": [[0.0, "slow"], [0.5, "fast"]]},
        "direction": {"target": "ball_motor.dir", "cw": "right", "ccw": "left", "min_gap_s": 100}}}},
    "spots": {"controls": {"intensity": {"power": {"target": "spots.main", "on": "on", "off": "off"},
                                         "level": {"target": "spots.level", "steps": 8}},
                           "colour_slot": {"target": "spots.colour"},
                           "shutter": {"target": "spots.flash", "strobe": "on", "open": "off"}}},
    "junk": {"controls": {"zoom": {"target": "x"}}}}


def apps() -> dict:
    probs: list[str] = []
    out = ap.parse(APPS_RAW, probs)
    assert "junk" not in out and any("junk" in p for p in probs)
    return out


def room(**vals) -> dict:
    return {"current": "m", "transition": None,
            "members": {k.replace("__", "."): {"believed": v} for k, v in vals.items()}}


def test_targets_power_speed_direction_and_level():
    a = apps()
    assert a["ball"]["caps"] == ["pan_spin"] and a["spots"]["caps"] == ["intensity", "colour_slot", "shutter"]
    t = ap.targets(a["ball"], {"pan_spin": {"speed": 0.6, "dir": "flow"}}, "ccw")
    assert {k: v for k, (v, _) in t.items()} == {"ball.main": "spin", "ball_motor.speed": "fast",
                                                "ball_motor.dir": "left"}
    assert t["ball_motor.dir"][1] == 100
    assert {k: v for k, (v, _) in ap.targets(a["ball"], {"pan_spin": 0}, "cw").items()} == {"ball.main": "stop"}
    t = ap.targets(a["spots"], {"intensity": 0.75, "colour_slot": "white", "shutter": "strobe"}, None)
    assert {k: v for k, (v, _) in t.items()} == {"spots.main": "on", "spots.level": 6, "spots.colour": "white",
                                                "spots.flash": "on"}
    off = ap.targets(a["spots"], {"intensity": 0.0, "colour_slot": "red"}, None)
    assert {k: v for k, (v, _) in off.items()} == {"spots.main": "off"}      # off: the rest left alone


def test_states_parse_and_problems():
    probs: list[str] = []
    st = ap.parse_states({"pan_spin": {"speed": 2, "dir": "flow"}, "intensity": 0.5, "shutter": "blink", "x": 1},
                         "s", probs)
    assert st == {"pan_spin": {"speed": 1.0, "dir": "flow"}, "intensity": 0.5} and len(probs) == 2


def test_executor_sends_changes_once_paced_and_never_while_the_room_changes_mode():
    a = apps()
    ex = ap.Executor()
    want = {"ball": (a["ball"], {"pan_spin": {"speed": 0.2, "dir": "flow"}})}
    r = room(ball__main="stop", ball_motor__speed="slow", ball_motor__dir="right")
    busy_room = {**r, "transition": {"id": "t1"}}
    assert ex.step(0.0, want, "cw", busy_room, False) == {}
    assert ex.step(0.1, want, "cw", r, True) == {}                          # a send in flight
    assert ex.step(0.2, want, "cw", r, False) == {"ball.main": "spin"}      # speed and way already right
    assert ex.step(0.3, want, "cw", r, False) == {}                         # asked once
    r["members"]["ball.main"]["believed"] = "spin"
    assert ex.step(5.0, want, "ccw", r, False) == {"ball_motor.dir": "left"}
    assert ex.step(10.0, want, "cw", r, False) == {}                        # the way back: within its 100 s gap
    assert ex.step(106.0, want, "cw", r, False) == {"ball_motor.dir": "right"}


def cat(tmp_path) -> ls.Catalogue:
    scenes = {"version": 1, "scenes": {
        **tls.MOVERS["scenes"],
        "rest": {"appliances": {"pan_spin": 0, "intensity": 0}, "tags": {"modes": ["party"]}},
        "classic": {"appliances": {"pan_spin": {"speed": 0.5, "dir": "flow"}, "intensity": 1.0,
                                   "colour_slot": "white"}, "tags": {"modes": ["disco", "party"]}},
        "wild": {"appliances": {"pan_spin": 1.0, "intensity": 1.0}, "tags": {"modes": ["disco"]}},
        "both": {"layers": [], "appliances": {"intensity": 0.5}, "tags": {"modes": ["other"]}}}}
    effects = {"version": 1, "effects": {
        **tls.EFFECTS["effects"],
        "strobe": {"on": ["drop"], "length": {"bars": 1}, "needs": ["shutter"], "appliances": {"shutter": "strobe"}}}}
    return tls.full_cat(tmp_path, scenes=scenes, effects=effects)


def groups(tmp_path) -> dict:
    a = apps()
    cfg = {"lamps": {"select": "kind:lamp"}, "remote": {"appliances": ["ball", "spots"], "repeat_weight": 0.5}}
    return ls.group_members(cfg, tls.rig_of(tmp_path, movers=0), appliances=a)


def test_scenes_fit_by_what_they_drive_and_mode_tags_narrow_with_a_fallback(tmp_path):
    c, g = cat(tmp_path), groups(tmp_path)
    assert g["remote"]["members"] == [] and g["remote"]["appliances"] == ["ball", "spots"]
    assert sorted(c.pool_for(g["remote"])) == ["both", "classic", "rest", "wild"]
    assert "rest" not in c.pool_for(g["lamps"]) and "both" in c.pool_for(g["lamps"])
    assert sorted(c.pool_for(g["remote"], ("modes:disco",))) == ["classic", "wild"]
    assert sorted(c.pool_for(g["remote"], ("modes:party",))) == ["classic", "rest"]
    assert sorted(c.pool_for(g["lamps"], ("modes:disco",))) == sorted(c.pool_for(g["lamps"]))   # none tagged: all
    assert c.fits(c.effects["strobe"], g["remote"]) and not c.fits(c.effects["strobe"], g["lamps"])


def test_a_group_with_repeat_weight_may_stay_and_a_person_next_never_does(tmp_path):
    import random
    c, g = cat(tmp_path), groups(tmp_path)
    rng = random.Random(4)
    stays = sum(c.pick_for(g["remote"], {}, None, rng, avoid="rest", tags=("modes:party",))[0] == "rest"
                for _ in range(400))
    assert 60 < stays < 200                                               # 0.5 / 1.5 of the draws
    assert all(c.pick_for(g["remote"], {}, None, rng, avoid="rest", tags=("modes:party",), hard_avoid=True)[0]
               == "classic" for _ in range(50))
    assert all(c.pick_for(g["lamps"], {}, None, rng, avoid="hush")[0] != "hush" for _ in range(50))


def test_the_director_drives_allowed_appliances_with_their_groups_scene(tmp_path):
    lights = json.loads(json.dumps(tls.LIGHTS))
    lights["groups"]["remote"] = {"label": "Remote", "appliances": ["ball", "spots"], "repeat_weight": 0.5}
    lights["appliances"] = APPS_RAW
    r = tls.prig(tmp_path, lights=lights, cat=cat(tmp_path))
    puts: list[dict] = []

    async def room_put(path, body, timeout=5.0):
        puts.append(body["values"])
        return 200, {}

    async def main():
        r.ctx.loop = asyncio.get_running_loop()
        r.ctx.room_put = room_put

        async def run(seconds):
            for _ in range(int(round(seconds * 10))):
                r.t = round(r.t + 0.1, 6)
                r.d.tick(r.t)
                await asyncio.sleep(0)

        r.room = room(ball__main="stop", spots__main="off", director__ball=False, director__spots=False)
        r.d.set_target("alpha")
        await run(2.0)
        assert "remote" not in r.d._lp and puts == []                    # not allowed: no program, hands off
        await run(10.0)                                                  # settled: no look change pending
        d = r.d                                                          # a scene-less pick already tried at this
        d._lp_tried = (d.light_scenes.revision, d._groups_key, d.look_n, d._ls_reason)   # look (as in the room)
        r.room["members"].update({"director.ball": {"believed": True}, "director.spots": {"believed": True},
                                  "director.light_scenes": {"believed": {"scene_tags": ["modes:disco"]}}})
        await run(0.3)
        assert r.d._lp["remote"]["scene"] in ("classic", "wild")         # at once, not at the next look
        await run(2.0)
        scene = r.d._lp["remote"]["scene"]
        assert scene in ("classic", "wild")
        sent = {k: v for p in puts for k, v in p.items()}
        assert sent["ball.main"] == "spin" and sent["spots.main"] == "on" and sent["spots.level"] == 8
        view = r.d.snapshot()["lights"]["appliances"]
        assert view["allowed"] == ["ball", "spots"] and view["scene_tags"] == ["modes:disco"]
        n = len(puts)
        r.room["members"]["director.ball"]["believed"] = False            # the mode takes the ball back
        r.room["members"]["director.spots"]["believed"] = False
        await run(2.0)
        assert len(puts) == n                                             # hands off

    asyncio.run(main())


# -- a mains relay (owner, 3 Dec: the Christmas lights' plug "off at chorus or at verse ... and still hit the beat") ---

RELAY_RAW = {"xmas": {"label": "Christmas lights",
                      "controls": {"intensity": {"power": {"target": "plug.xmas", "on": "on", "off": "off"}}},
                      "relay": {"latency": "plug:xmas", "min_hold_s": 12, "max_per_hour": 3}}}
LEADS = {"on": 600.0, "off": 200.0, "measured_at": "2026-12-04T02:46:00+00:00", "runs": 1}


def relay_app() -> dict:
    probs: list[str] = []
    a = ap.parse(RELAY_RAW, probs)["xmas"]
    assert not probs and a["relay"]["reasons"] == ap.RELAY_REASONS
    return a


def prog(key, on, at_s, reason="section") -> dict:
    return {"key": key, "state": {"intensity": 1.0 if on else 0.0}, "at_s": at_s, "reason": reason}


def line(t):                                              # bar lines every 2 s
    return -(-t // 2.0) * 2.0


def test_relay_config_needs_power_only():
    probs: list[str] = []
    out = ap.parse({"bad": {**RELAY_RAW["xmas"], "controls": APPS_RAW["spots"]["controls"]},
                    "odd": {**RELAY_RAW["xmas"], "relay": {"max_per_hour": 0, "reasons": "drop"}}}, probs)
    assert "relay" not in out["bad"] and any("on or off only" in p for p in probs)
    assert out["odd"]["relay"]["max_per_hour"] == 20 and out["odd"]["relay"]["reasons"] == ap.RELAY_REASONS


def test_relay_leads_read_latency_json_with_trim():
    lat = {"outputs": {"plug:xmas": {"power": {"on_ms": 610.0, "off_ms": 190.0, "trim_ms": -10.0, "runs": 2}}}}
    assert ap.relay_leads(lat, "plug:xmas") == {"on": 600.0, "off": 180.0, "measured_at": None, "runs": 2}
    assert ap.relay_leads(lat, "plug:other") is None and ap.relay_leads(None, "plug:xmas") is None


def test_relay_sends_each_edge_early_by_its_own_latency():
    a, r = relay_app(), ap.RelayTimer()
    # off now; a chorus is announced to land at t=20: on goes 600 ms early
    assert r.step(10.0, a, prog("c1", True, 20.0), "off", LEADS, line, False, False) == {}
    assert r.step(19.3, a, prog("c1", True, 20.0), "off", LEADS, line, False, False) == {}
    assert r.step(19.4, a, prog("c1", True, 20.0), "off", LEADS, line, False, False) == {"plug.xmas": "on"}
    assert "600 ms ahead" in r.why
    # the verse at t=40: off 200 ms early
    assert r.step(39.75, a, prog("v1", False, 40.0), "on", LEADS, line, False, False) == {}
    assert r.step(39.8, a, prog("v1", False, 40.0), "on", LEADS, line, False, False) == {"plug.xmas": "off"}
    v = r.view(40.0, LEADS)
    assert v["switches_last_hour"] == 2 and "on 600 ms, off 200 ms" in v["lead"]


def test_relay_without_calibration_lands_on_the_line_and_says_so():
    a, r = relay_app(), ap.RelayTimer()
    assert r.step(10.0, a, prog("c1", True, 12.0), "off", None, line, False, False) == {}
    assert r.step(12.0, a, prog("c1", True, 12.0), "off", None, line, False, False) == {"plug.xmas": "on"}
    assert "no lead" in r.why and "no calibration" in r.view(12.0, None)["lead"]


def test_relay_too_late_for_its_line_takes_the_next_bar_line():
    a, r = relay_app(), ap.RelayTimer()
    r.step(10.0, a, prog("c1", True, 10.2, reason="first"), "off", LEADS, line, False, False)
    assert r.plan["land_s"] == 12.0 and r.plan["send_s"] == 11.4


def test_relay_ignores_phrase_changes_holds_and_caps():
    a, r = relay_app(), ap.RelayTimer()
    assert r.step(0.0, a, prog("c1", True, 1.0), "off", None, line, False, False) == {}
    assert r.step(1.0, a, prog("c1", True, 1.0), "off", None, line, False, False) == {"plug.xmas": "on"}
    # a phrase-level change never switches it
    r.step(4.0, a, prog("p1", False, 6.0, reason="phrase"), "on", None, line, False, False)
    assert r.plan is None and "section-level" in r.why
    # a section 5 s after the last switch: held (12 s)
    r.step(5.0, a, prog("v1", False, 6.0), "on", None, line, False, False)
    assert r.plan is None and "held" in r.why
    # later sections switch, until 3 in the hour
    assert r.step(30.0, a, prog("v2", False, 30.0), "on", None, line, False, False) == {"plug.xmas": "off"}
    assert r.step(60.0, a, prog("c2", True, 60.0), "off", None, line, False, False) == {"plug.xmas": "on"}
    r.step(90.0, a, prog("v3", False, 90.0), "on", None, line, False, False)
    assert r.plan is None and "3 switches in the last hour" in r.why
    # an hour on, it may again
    assert r.step(3700.0, a, prog("v4", False, 3700.0), "on", None, line, False, False) == {"plug.xmas": "off"}


def test_relay_waits_out_a_send_and_a_mode_change_then_gives_up_past_its_line():
    a, r = relay_app(), ap.RelayTimer()
    r.step(0.0, a, prog("c1", True, 2.0), "off", None, line, False, False)
    assert r.step(2.0, a, prog("c1", True, 2.0), "off", None, line, True, False) == {}
    assert r.step(2.3, a, prog("c1", True, 2.0), "off", None, line, False, True) == {}
    assert r.step(2.6, a, prog("c1", True, 2.0), "off", None, line, False, False) == {}
    assert "missed its line" in r.why
    # a cancelled look (its program goes back to the one showing): an unsent switch is dropped
    r2 = ap.RelayTimer()
    r2.step(0.0, a, prog("show", False, -5.0, reason="first"), "off", None, line, False, False)
    r2.step(1.0, a, prog("next", True, 4.0), "off", None, line, False, False)
    assert r2.plan is not None
    r2.step(2.0, a, prog("show", False, -5.0, reason="first"), "off", None, line, False, False)
    assert r2.plan is None


def test_the_director_switches_a_relay_on_the_line_with_its_lead(tmp_path):
    lights = json.loads(json.dumps(tls.LIGHTS))
    lights["groups"]["xmas"] = {"label": "Xmas", "appliances": ["xmas"], "scenes_for": ["switched"],
                                "repeat_weight": 1.0}
    lights["appliances"] = RELAY_RAW
    scenes = {"version": 1, "scenes": {
        **tls.MOVERS["scenes"],
        "sw-on": {"appliances": {"intensity": 1}, "tags": {"parts": ["switched"]}},
        "sw-off": {"appliances": {"intensity": 0}, "tags": {"parts": ["switched"]}}}}
    r = tls.prig(tmp_path, lights=lights, cat=tls.full_cat(tmp_path, scenes=scenes, effects=tls.EFFECTS))
    r.d._latency_doc = lambda now_s: {"outputs": {"plug:xmas": {"power": {"on_ms": 600.0, "off_ms": 200.0}}}}
    puts: list[tuple[float, dict]] = []

    async def room_put(path, body, timeout=5.0):
        puts.append((r.t, body["values"]))
        return 200, {}

    async def main():
        r.ctx.loop = asyncio.get_running_loop()
        r.ctx.room_put = room_put

        async def run(seconds):
            for _ in range(int(round(seconds * 10))):
                r.t = round(r.t + 0.1, 6)
                r.d.tick(r.t)
                await asyncio.sleep(0)

        r.room = room(plug__xmas="off", director__xmas=False)
        r.d.set_target("alpha")
        await run(12.0)
        assert puts == [] and "xmas" not in r.d._lp                       # not allowed: hands off
        d = r.d
        d._lp_tried = (d.light_scenes.revision, d._groups_key, d.look_n, d._ls_reason)
        r.room["members"]["director.xmas"] = {"believed": True}
        await run(4.0)
        assert d._lp["xmas"]["scene"] in ("sw-on", "sw-off")
        view = d.snapshot()["lights"]["appliances"]["relays"]["xmas"]
        assert "on 600 ms, off 200 ms" in view["lead"]
        if d._lp["xmas"]["scene"] == "sw-on":                           # off already: it goes on, 600 ms early
            assert [v for _, v in puts] == [{"plug.xmas": "on"}]
            assert abs(puts[0][0] - (d._lp["xmas"]["at_ms"] / 1000.0 - 0.6)) <= 0.15
        else:
            assert puts == [] and view["sent"] == "off"
        r.room["members"]["director.xmas"]["believed"] = False           # the mode takes it back
        await run(1.0)
        assert d.snapshot()["lights"]["appliances"]["relays"]["xmas"]["why"] == "not this mode's"

    asyncio.run(main())
