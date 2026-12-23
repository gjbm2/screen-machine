"""What the service tells an engine, and tells it again after the link breaks."""
import asyncio

from aquarium.service import config
from aquarium.service.__main__ import Service


class Engine:
    """A control link that answers yes, and remembers."""

    def __init__(self, during=None, built=None):
        self.asked, self.during, self.built = [], during, built or {}

    async def request(self, op, timeout=10.0, **fields):
        if op == "get":
            path = fields["path"]
            return {"ok": True, "value": self.built[path]} if path in self.built else {"ok": False, "error": "unknown op"}
        self.asked.append((op, fields.get("path"), fields.get("value")))
        await asyncio.sleep(0)
        if self.during:
            during, self.during = self.during, None
            during()
        return {"ok": True}


def service():
    return Service(config.parse(["--port", "1", "--link-port", "1", "--engine", "fake"]))


def test_a_setting_changed_while_the_engine_is_set_up_still_reaches_it():
    async def go():
        svc = service()
        svc.sets = {"exposure.bias": (1.0, 0.0)}
        svc.link.control = e = Engine(lambda: svc.sets.update({"exposure.bias": (2.0, 0.0), "fog.g": (0.5, 0.0)}))
        await svc._set_up()
        assert svc.set_up and ("set", "exposure.bias", 2.0) in e.asked and ("set", "fog.g", 0.5) in e.asked
    asyncio.run(go())


def test_a_new_link_is_told_everything_again():
    async def go():
        svc = service()
        svc.sets = {"fog.g": (0.5, 0.0)}
        svc.link.control = Engine()
        await svc._set_up()
        svc.open = {"vj"}
        svc.link.control = None
        svc.control_down()
        assert not svc.set_up and not svc.open
        svc.link.control = e = Engine()
        await svc._set_up()
        assert svc.set_up and [a[:2] for a in e.asked if a[0] != "cvar"] == [("species", None), ("set", "fog.g"), ("set", "sun.dir")]
        assert ("cvar", None, "2") in e.asked
    asyncio.run(go())


def test_a_link_that_breaks_during_set_up_leaves_it_to_the_next():
    async def go():
        svc = service()

        def swap():
            svc.link.control = Engine()
        svc.link.control = Engine(swap)
        await svc._set_up()
        assert not svc.set_up
    asyncio.run(go())


def test_the_day_reaches_the_engine_in_proportion_to_its_level(monkeypatch):
    async def go():
        svc, clock = service(), [100.0]
        monkeypatch.setattr("aquarium.service.__main__.time.monotonic", lambda: clock[0])
        level = {**svc.day.spec["built"], "sun.intensity": 40.0, "sky.intensity": 2.0}

        async def seconds(n):
            for _ in range(4 * n):
                clock[0] += 0.25
                svc._follow_day()
                await asyncio.sleep(0)
            await asyncio.gather(*svc.tasks)
        svc.link.run, svc.link.control = "one", (e := Engine(built=level))
        await svc._set_up()
        await seconds(5)
        assert [a[1] for a in e.asked if a[0] == "set"] == ["sun.dir"]        # noon: the rest of the picture is left alone
        svc._viewer_says(None, '{"op": "params", "daylight": 0.0}')
        await seconds(12)
        told = {p: v for op, p, v in e.asked if op == "set"}
        assert told["sun.intensity"] == round(40.0 * svc.day.spec["keys"][0]["sun"], 4) and told["sky.intensity"] == round(2.0 * svc.day.spec["keys"][0]["sky"], 4)
        assert len([a for a in e.asked if a[0] == "set"]) <= 9 * 4 and svc.status()["day"]["night"] == 1

        svc.sets["fog.g"] = (0.5, 0.0)
        svc.control_down()                                      # the same engine calls again: its level is no longer as built
        svc.link.control = e = Engine(built={p: 0 for p in level})
        await svc._set_up()
        assert ("set", "sky.intensity", told["sky.intensity"]) in e.asked and svc.day.built == level

        svc.control_down()                                      # another engine, its sky twice as bright, still at night
        svc.link.run, svc.link.control = "two", (e := Engine(built={**level, "sky.intensity": 4.0}))
        await svc._set_up()
        assert ("set", "sky.intensity", 2 * told["sky.intensity"]) in e.asked and ("set", "fog.g", 0.5) in e.asked
        svc._viewer_says(None, '{"op": "params", "daylight": "auto"}')
        assert svc.day.follows == "auto"
        svc._viewer_says(None, '{"op": "params", "daylight": "late"}')
        assert svc.day.follows == "auto"
    asyncio.run(go())
