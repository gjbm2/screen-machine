# GET /api/v1/rig/fixtures/{id}/aim and POST /api/v1/rig/circle (the Lights page's Aim the spots) on test_api.py's
# fakes, with space.py's real guess_pose, aim and circle_at: nothing under config/ or deployments/ is written.
from __future__ import annotations

import asyncio
import math

from show_service import space as spacemod
from show_service.tests.test_api import (FakeLightsRig, _config_stamp, body, brain, lights_api,  # noqa: F401 (fixture)
                                         run, served)

RANGES = ((-270.0, 270.0), (-135.0, 135.0))
AT = (2.0, 3.0, 2.9)                                    # dmx.mover's place in the fake room
CORNERS = [(0.5, 0.5, 0.0), (5.5, 7.5, 0.0), (0.5, 7.5, 2.5), (5.5, 0.5, 2.5)]


def _truth() -> dict:
    from scipy.spatial.transform import Rotation
    rot = (Rotation.from_euler("z", math.radians(120)) * Rotation.from_euler("x", math.pi)).as_rotvec()
    return {"at": list(AT), "rot": [float(x) for x in rot], "tilt_offset_deg": 0.0, "pan_sign": 1, "tilt_sign": 1,
            "rms_deg": 0.0, "worst_deg": 0.0, "samples": 0, "solved_at": ""}


def _real_maths(sp) -> None:
    for k in ("guess_pose", "aim", "taught_near", "circle_at", "GUESS_MIN_SAMPLES"):
        setattr(sp, k, getattr(spacemod, k))


def _teach(sp, truth, pts) -> None:
    for i, q in enumerate(pts):
        a = spacemod.aim(truth, q, current=(0.0, 0.0), pan_range=RANGES[0], tilt_range=RANGES[1])
        sp.store.add_sample("dmx.mover", {"pan": a["pan"], "tilt": a["tilt"], "point": f"c{i}", "at": list(q),
                                          "t": ""})


def test_aim_saved_then_a_guess_from_three_places(brain, tmp_path):
    before = _config_stamp()
    rig = FakeLightsRig()
    brain.components["rig"] = rig
    api, setup, sp = lights_api(brain, tmp_path)
    _real_maths(sp)
    truth = _truth()
    aim = "/api/v1/rig/fixtures/dmx.mover/aim"

    async def go():
        async with served(api) as cl:
            r = await cl.get(aim + "?point=piano")
            b = await body(r)
            assert r.status == 409 and b["error"] == "not_taught" and b["samples"] == 0
            assert (await cl.get(aim)).status == 400
            r = await cl.get(aim + "?point=nowhere")
            assert r.status == 400 and (await body(r))["error"] == "unknown_point"
            assert (await cl.get("/api/v1/rig/fixtures/dmx.nope/aim?point=piano")).status == 404
            _teach(sp, truth, CORNERS[:2])
            r = await cl.get(aim + "?point=piano")                     # two places: never a guess
            assert r.status == 409 and (await body(r))["samples"] == 2
            _teach(sp, truth, CORNERS[2:])
            b = await body(await cl.get(aim + "?point=piano"))
            assert b["from"] == "guess" and b["reachable"] and b["point"] == "piano"
            assert b["fit"]["samples"] == 4 and b["fit"]["rms_deg"] < 0.1
            d = spacemod.beam_dir(truth, b["pan"], b["tilt"])
            assert spacemod._angle_deg(d, spacemod._sub((3.0, 2.0, 0.8), AT)) < 0.5
            again = await body(await cl.get(aim + "?point=piano"))     # the solve is kept
            assert again == b and len(api._guesses) == 1
            setup.patch("dmx.mover", {"positions": {"piano": {"pan": 12.5, "tilt": -40.0}}})
            b = await body(await cl.get(aim + "?point=piano"))
            assert b == {"pan": 12.5, "tilt": -40.0, "reachable": True, "from": "saved", "point": "piano"}
            # nothing moved and nothing kept
            assert rig.jogs == [] and "pose" not in sp.store.doc["appliances"]["dmx.mover"]
    run(go())
    assert _config_stamp() == before


def test_aim_three_places_in_a_line_with_it_give_no_guess(brain, tmp_path):
    rig = FakeLightsRig()
    brain.components["rig"] = rig
    api, _, sp = lights_api(brain, tmp_path)
    _real_maths(sp)
    truth = _truth()
    # three places in one vertical plane through the light: its mirror image fits them as well
    _teach(sp, truth, [(2.0, 0.5, 0.0), (2.0, 7.5, 0.0), (2.0, 7.5, 2.5)])

    async def go():
        async with served(api) as cl:
            r = await cl.get("/api/v1/rig/fixtures/dmx.mover/aim?point=piano")
            b = await body(r)
            assert r.status == 409 and b["error"] == "no_guess" and "one more" in b["detail"]
    run(go())


def test_circle_runs_the_calibrated_lights_and_hands_them_back(brain, tmp_path):
    before = _config_stamp()
    rig = FakeLightsRig()
    brain.components["rig"] = rig
    api, _, sp = lights_api(brain, tmp_path)
    _real_maths(sp)
    truth = _truth()

    async def go():
        async with served(api) as cl:
            r = await cl.post("/api/v1/rig/circle", json={})
            assert r.status == 409 and (await body(r))["error"] == "none_calibrated"
            _teach(sp, truth, CORNERS[:3])
            sp.store.set_pose("dmx.mover", truth)
            for bad in ({"radius_m": 0}, {"lap_s": "x"}, {"centre": "nowhere"}):
                assert (await cl.post("/api/v1/rig/circle", json=bad)).status == 400, bad
            b = await body(await cl.post("/api/v1/rig/circle", json={"radius_m": 1.0, "lap_s": 4, "seconds": 30}))
            assert b["running"] and b["heads"] == ["dmx.mover"] and b["centre"] == [3.0, 5.0, 0.0]   # the dance floor
            await asyncio.sleep(0.35)
            assert (await body(await cl.get("/api/v1/rig/circle")))["running"]
            b = await body(await cl.post("/api/v1/rig/circle", json={"stop": True}))
            assert b == {"running": False, "heads": [], "left_s": 0.0}
            moves = [j for j in rig.jogs if not j[2]]
            assert len(moves) >= 2 and rig.jogs[-1][:3] == ("dmx.mover", {}, True)
            for _, v, _, _, _ in moves:                                   # every move lands on the circle
                d = spacemod.beam_dir(truth, v["pan"], v["tilt"])
                k = -AT[2] / d[2]                                         # where the beam meets the floor
                q = (AT[0] + k * d[0], AT[1] + k * d[1])
                assert abs(math.dist(q, (3.0, 5.0)) - 1.0) < 0.02 and v["intensity"] == 1.0
    run(go())
    assert _config_stamp() == before


def test_calculate_leaves_the_saved_aim_and_the_place_itself_out(brain, tmp_path):
    rig = FakeLightsRig()
    brain.components["rig"] = rig
    api, setup, sp = lights_api(brain, tmp_path)
    _real_maths(sp)
    truth = _truth()
    aim = "/api/v1/rig/fixtures/dmx.mover/aim"

    async def go():
        async with served(api) as cl:
            # no places of its own: where the room has it (the pose it has now), labelled "room"
            sp.store.set_pose("dmx.mover", truth)
            b = await body(await cl.get(aim + "?point=piano&calc=1"))
            assert b["from"] == "room" and b["fit"]["samples"] == 0
            _teach(sp, truth, CORNERS)                                   # c0..c3
            sp.store.add_sample("dmx.mover", {"pan": 99.0, "tilt": 99.0, "point": "piano", "at": [3.0, 2.0, 0.8],
                                              "t": ""})                  # a bad aim at the piano itself
            setup.patch("dmx.mover", {"positions": {"piano": {"pan": 99.0, "tilt": 99.0}}})
            assert (await body(await cl.get(aim + "?point=piano")))["from"] == "saved"
            b = await body(await cl.get(aim + "?point=piano&calc=1"))    # from c0..c3 only: never the 99/99
            assert b["from"] == "guess" and b["fit"]["samples"] == 4
            d = spacemod.beam_dir(truth, b["pan"], b["tilt"])
            assert spacemod._angle_deg(d, spacemod._sub((3.0, 2.0, 0.8), AT)) < 1.0
    run(go())


def test_forget_one_place_drops_its_samples_and_its_saved_aim(brain, tmp_path):
    rig = FakeLightsRig()
    brain.components["rig"] = rig
    api, setup, sp = lights_api(brain, tmp_path)
    _real_maths(sp)
    truth = _truth()

    async def go():
        async with served(api) as cl:
            _teach(sp, truth, CORNERS)
            sp.store.add_sample("dmx.mover", dict(sp.store.doc["appliances"]["dmx.mover"]["teach"][1]))   # c1 twice
            setup.patch("dmx.mover", {"positions": {"c1": {"pan": 1.0, "tilt": 2.0}, "c2": {"pan": 3.0, "tilt": 4.0}}})
            b = await body(await cl.delete("/api/v1/rig/fixtures/dmx.mover/teach?point=c1"))
            assert [x["point"] for x in b["samples"]] == ["c0", "c2", "c3"]
            assert list(setup.read()["dmx.mover"]["positions"]) == ["c2"]
    run(go())
