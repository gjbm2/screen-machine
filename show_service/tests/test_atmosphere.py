"""atmosphere.py: the haze model fills, holds, rests after a long burst, caps at max, and sends nothing when off."""
from show_service import atmosphere as a

TYPES = {"z-350": {"output": {"channel": "Haze", "range": [5, 255]}, "fan": {"channel": "Fan", "range": [5, 255]},
                   "fluid_ml_min": 3.0}}
ROOM = {"size": [5.0, 10.0, 4.0], "haze_half_life_s": 150.0}
HAZER = [("hazer", "z-350")]


def _air(**more):
    probs: list[str] = []
    air = a.Air()
    more.setdefault("levels", {"off": 0.0, "light": 0.005, "medium": 0.01, "thick": 0.02})   # the tests' own sizes
    air.configure(a.parse({"types": TYPES, **more}, probs))
    assert probs == []
    return air


def test_fills_then_holds_near_the_target():
    air = _air()
    for t in range(600):
        v = air.step(float(t), "medium", HAZER, ROOM)
    assert v["phase"] == "holding" and 0.97 < v["share"] < 1.03
    assert v["volume_m3"] == 200.0 and v["half_life_s"] == 150.0
    # holding medium in 200 m³ at a 150 s half-life: 0.01 x 200 x ln2 / 150 ml/s of a 0.05 ml/s machine
    assert 0.17 < v["output"] < 0.2
    assert v["channels"]["hazer"]["Haze"] == a.to_byte(v["output"], {"range": [5, 255], "off": 0})


def test_off_sends_nothing_and_clears():
    air = _air()
    for t in range(200):
        air.step(float(t), "thick", HAZER, ROOM)
    v = air.step(200.0, "off", HAZER, ROOM)
    assert v["channels"] == {} and v["output"] == 0.0 and v["phase"] == "clearing"
    d0 = v["estimate_ml_m3"]
    v = air.step(350.0, None, HAZER, ROOM)                # a stalled tick counts as DT_MAX_S, never more
    assert 0 < v["estimate_ml_m3"] < d0


def test_a_long_fill_rests_at_the_hold_rate():
    air = _air(gain=50.0, burst_s=10, rest_s=5)            # runs flat out until the burst limit
    phases = [air.step(float(t), "thick", HAZER, {"size": [20.0, 20.0, 5.0]})["phase"] for t in range(40)]
    assert "resting" in phases
    i = phases.index("resting")
    assert all(p != "resting" for p in phases[:10]) and phases[i:i + 5] == ["resting"] * 5


def test_max_caps_the_level_and_no_known_type_says_why():
    air = _air(max="light")
    v = air.step(0.0, "thick", HAZER, ROOM)
    assert v["want"] == "light"
    v = air.step(1.0, "thick", [("smoke", "other")], ROOM)
    assert v["channels"] == {} and "type" in v["why"]


def test_bad_config_lines():
    probs: list[str] = []
    cfg = a.parse({"types": {"x": {"output": {"channel": ""}}}, "max": "huge", "gain": -1, "nope": 1}, probs)
    assert cfg["types"] == {} and cfg["max"] == "thick" and cfg["gain"] == a.FALLBACK["gain"]
    assert len(probs) == 4


def test_a_person_sets_what_the_room_is_and_the_model_carries_on():
    air = _air()
    air.set_now(air.level_density("thick"))                 # by eye: already thick; the feel wants light
    v = air.step(0.0, "light", HAZER, ROOM)
    assert v["estimate_ml_m3"] == 0.02 and v["output"] == 0.0 and v["want"] == "light"   # nothing added: it clears
    air.set_now(0.0)                                        # by eye: clear after all
    v = air.step(1.0, "light", HAZER, ROOM)
    assert v["phase"] == "filling" and v["output"] > 0.3
    assert air.level_density(False) == 0.0 and air.level_density("fog") is None


def test_a_cold_hazer_counts_nothing_until_it_is_warm():
    air = _air(warmup_s=60)
    air.set_warming(air.cfg["warmup_s"])
    for t in range(60):
        v = air.step(float(t), "medium", HAZER, ROOM)
    assert v["estimate_ml_m3"] == 0.0 and v["phase"] == "warming" and v["output"] > 0.5   # it still asks for haze
    for t in range(60, 120):
        v = air.step(float(t), "medium", HAZER, ROOM)
    assert v["estimate_ml_m3"] > 0.0 and v["phase"] != "warming" and v["warming_s"] == 0


def test_the_estimate_survives_a_restart_with_the_time_away_decayed():
    air = _air()
    air.set_now(0.02)
    air.step(0.0, "off", HAZER, ROOM)
    saved = air.dump(1000.0)
    back = _air()
    assert back.load(saved, 1150.0) and abs(back.density - 0.01) < 1e-4        # one half-life (150 s) away
    assert not _air().load({"density": "x"}, 0.0) and not _air().load(None, 0.0)


def test_socket_power_off_holds_nothing_and_on_starts_the_warmup():
    probs: list[str] = []
    cfg = a.parse({"power": "plug.hazer", "warmup_s": 270}, probs)
    assert not probs and cfg["power"] == "plug.hazer"
    air = a.Air()
    air.configure(cfg)
    assert air.set_power(None) is True and air.warm_left == 0          # not read yet: as before
    assert air.set_power(True) is True and air.warm_left == 0          # on at start: no warm-up assumed
    assert air.set_power(False) is False                             # switched off at the wall
    assert air.set_power(True) is True and air.warm_left == 270        # back on: it heats first
    assert air.view()["power"] == {"target": "plug.hazer", "on": True}
    a.parse({"power": 3}, probs)
    assert probs and "power" in probs[0]


def test_a_feel_that_follows_the_music_hazes_by_the_held_drive():
    """Owner, 2 Dec: haze "not generating in event, but yes in party. should be a function of how exciting things
    are": up to the feel's haze, from each level's mark of the drive held over minutes, let go a little below it."""
    from show_service import atmosphere as a
    c = a.parse({"follow_drive": {"light": 0.55, "medium": 0.7}, "follow_hysteresis": 0.05}, [])
    assert a.follow_level(None, "medium", c) == "off"             # no drive yet
    assert a.follow_level(0.4, "medium", c, "off") == "off"       # a lull
    assert a.follow_level(0.56, "medium", c, "off") == "light"
    assert a.follow_level(0.52, "light", c, "light") == "light"   # held a little below its mark
    assert a.follow_level(0.49, "medium", c, "light") == "off"
    assert a.follow_level(0.72, "medium", c, "light") == "medium"
    assert a.follow_level(0.95, "light", c, "light") == "light"   # never past the feel's own
    assert a.follow_level(0.95, "off", c) == "off"
    probs: list[str] = []
    a.parse({"follow_drive": {"loud": 2}}, probs)
    assert probs and "follow_drive" in probs[0]


def test_party_and_disco_follow_the_music_and_the_calm_feels_stay_clear():
    import pathlib

    import yaml
    raw = yaml.safe_load((pathlib.Path(__file__).parents[2] / "config" / "room" / "vibes.yaml").read_text())
    feels = raw.get("vibes", raw)
    for name in ("party", "disco"):
        assert feels[name]["haze"] == "medium" and feels[name]["haze_follows"] is True
    for name in ("dinner", "notes", "chill", "home"):
        assert feels[name].get("haze", "off") in ("off", False) and not feels[name].get("haze_follows")


def test_a_calibration_scales_the_levels_and_sets_the_half_life():
    """Owner, 3 Dec: "we need a calibration logic for hazer levels": a measured light scales every level by the
    config's ratios; a measured half-life wins over the room's; None goes back to the starting guesses."""
    air = _air()
    v = air.step(0.0, "light", HAZER, ROOM)
    assert v["calibration"]["light_from"] == "guess" and v["calibration"]["half_life_from"] == "room"
    assert v["calibration"]["guess"] == {"light_ml_m3": 0.005, "half_life_s": 150.0}
    air.calibrate({"light_ml_m3": 0.01, "half_life_s": 300})
    v = air.step(1.0, "medium", HAZER, ROOM)
    assert v["levels"] == {"off": 0.0, "light": 0.01, "medium": 0.02, "thick": 0.04}     # the tests' 1 : 2 : 4
    assert v["target_ml_m3"] == 0.02 and v["half_life_s"] == 300.0 and air.level_density("light") == 0.01
    assert v["calibration"]["light_from"] == "calibrated" and v["calibration"]["half_life_from"] == "calibrated"
    air.calibrate({"light_ml_m3": None, "half_life_s": None})
    v = air.step(2.0, "medium", HAZER, ROOM)
    assert v["target_ml_m3"] == 0.01 and v["half_life_s"] == 150.0
    assert air.step(3.0, "off", HAZER, None)["calibration"]["half_life_from"] == "guess"   # no room: the config's


def test_a_bad_calibration_is_the_starting_guess():
    probs: list[str] = []
    got = a.parse_calibration({"light_ml_m3": -1, "half_life_s": "x", "thick": 2}, probs)
    assert got == {"light_ml_m3": None, "half_life_s": None} and len(probs) == 3
    assert a.parse_calibration({"light_ml_m3": 0.02, "half_life_s": 90}, []) == {"light_ml_m3": 0.02,
                                                                                 "half_life_s": 90.0}
    assert a.parse_calibration("nope", probs) == {"light_ml_m3": None, "half_life_s": None}


def test_by_hand_is_the_output_itself_whatever_the_level():
    air = _air()
    v = air.step(0.0, "off", HAZER, ROOM, by_hand=0.4)              # the mode asks for none: a person's 40 %
    assert v["by_hand"] == 0.4 and v["output"] == 0.4 and v["phase"] == "holding" and v["share"] is None
    assert v["channels"]["hazer"] == {"Haze": a.to_byte(0.4, {"range": [5, 255], "off": 0}),
                                      "Fan": a.to_byte(0.4, {"range": [5, 255], "off": 0})}
    for t in range(1, 120):
        v = air.step(float(t), "off", HAZER, ROOM, by_hand=0.4)
    assert v["estimate_ml_m3"] > 0 and v["output"] == 0.4           # the estimate carries on; no rest under burst_above
    v = air.step(120.0, "thick", HAZER, ROOM, by_hand=0.0)          # 0 by hand: clear air whatever the mode asks
    assert v["channels"] == {} and v["output"] == 0.0 and v["phase"] == "clearing"
    v = air.step(121.0, "light", HAZER, ROOM)                       # let go: the level's again
    assert v["by_hand"] is None and v["want"] == "light" and v["target_ml_m3"] == 0.005
    seen = set()
    for t in range(122, 222):                                       # full by hand: a burst, then a rest at burst_above
        v = air.step(float(t), "off", HAZER, ROOM, by_hand=1.0)
        seen.add((v["phase"], v["output"]))
    assert ("holding", 1.0) in seen and ("resting", 0.6) in seen
    assert air.step(222.0, "off", [], ROOM, by_hand=0.5)["channels"] == {}     # the socket off: nothing sent
