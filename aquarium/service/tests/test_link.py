import asyncio
import json

from aquarium.service import protocol as P
from aquarium.service.link import Door, Link


class Handler:
    def __init__(self):
        self.log = []

    def __getattr__(self, name):
        return lambda *a: self.log.append((name, *a))


def run(scenario):
    async def go():
        on = Handler()
        door = Door()
        link = Link(on, door)
        await door.start("127.0.0.1", 0)
        port = door.server.sockets[0].getsockname()[1]
        link.run = "ours"

        async def dial(role, **more):
            r, w = await asyncio.open_connection("127.0.0.1", port)
            w.write(json.dumps({"v": 1, "role": role, "pid": 1, "run": "ours", **more}).encode() + b"\n")
            return r, w
        try:
            await asyncio.wait_for(scenario(link, on, dial), 10)
        finally:
            await door.close()
    asyncio.run(go())


async def until(cond):
    while not cond():
        await asyncio.sleep(0.005)


VIDEO = {"view": 0, "codec": "hevc", "pixfmt": "nv12", "w": 4, "h": 2, "fps": 60}


def test_control_replies_find_their_request():
    async def scenario(link, on, dial):
        r, w = await dial("control")
        await until(lambda: link.control)
        a, b = (asyncio.create_task(link.control.request("idr", view=v)) for v in (0, 1))
        asked = [json.loads(await r.readline()) for _ in range(2)]
        assert [q["op"] for q in asked] == ["idr", "idr"] and asked[0]["id"] != asked[1]["id"]
        for q in reversed(asked):
            w.write(json.dumps({"id": q["id"], "ok": q["view"] == 0, "error": "no view 1"}).encode() + b"\n")
        w.write(b'{"event":"error","error":"view 0 closed","view":0}\n')
        assert (await a)["ok"] and (await b)["error"] == "no view 1"
        c = asyncio.create_task(link.control.request("stats"))
        await r.readline()
        w.close()
        assert (await c) == {"ok": False, "error": "the link was lost"}
        await until(lambda: ("control_down",) in on.log)
        assert ("told", {"event": "error", "error": "view 0 closed", "view": 0}) in on.log
    run(scenario)


def test_a_leftover_engine_is_told_to_quit_and_never_served():
    async def scenario(link, on, dial):
        for run_id in ("last", "", None):
            r, _ = await dial("control", run=run_id)
            assert json.loads(await r.readline())["op"] == "quit"
            assert await r.read() == b""
            r, _ = await dial("state", run=run_id)
            assert await r.read() == b""
        link.run = ""                               # nothing started yet: an engine without a run id is not ours either
        r, _ = await dial("state", run="")
        assert await r.read() == b"" and not on.log and link.door.stranger_at > 0
    run(scenario)


def test_video_and_a_second_connection_replacing_the_first():
    async def scenario(link, on, dial):
        _, old = await dial("video", **VIDEO)
        old.write(P.pack_header(P.VIDEO, 3, flags=P.KEY) + b"abc")
        await until(lambda: any(x[0] == "video" for x in on.log))
        assert on.log[0] == ("video_up", 0, {"w": 4, "h": 2, "fps": 60}) and on.log[1][3] == b"abc"
        _, new = await dial("video", **VIDEO)
        await until(lambda: len(on.log) == 3)
        old.write(P.pack_header(P.VIDEO, 3) + b"old")
        old.close()
        new.write(P.pack_header(P.VIDEO, 3, flags=P.KEY) + b"new")
        await until(lambda: len(on.log) == 4)
        await asyncio.sleep(0.05)
        assert on.log[3][3] == b"new" and len(on.log) == 4          # nothing from the old one, no video_down for it
        new.close()
        await until(lambda: on.log[-1] == ("video_down", 0))
    run(scenario)


def test_rubbish_is_dropped():
    async def scenario(link, on, dial):
        for hello in (b"GET / HTTP/1.1\r\n", b"[1]\n", b'{"v":2,"role":"state","run":"ours"}\n', b'{"v":1,"role":"x","run":"ours"}\n'):
            r, w = await asyncio.open_connection("127.0.0.1", link.door.server.sockets[0].getsockname()[1])
            w.write(hello)
            assert await r.read() == b""
        r, w = await dial("video", **{**VIDEO, "codec": "av1"})
        assert await r.read() == b""
        r, w = await dial("video", **VIDEO)
        w.write(b"\0" * 64)
        assert await r.read() == b"" and [x[0] for x in on.log] == ["video_up", "video_down"]
    run(scenario)


def test_state_is_skipped_not_queued():
    async def scenario(link, on, dial):
        r, w = await dial("state")
        await until(lambda: link.state)
        r._transport.pause_reading()
        for _ in range(400):
            link.send_state(b"x" * 64000)
            await asyncio.sleep(0)
        assert link.states_skipped > 0 and link.state.transport.get_write_buffer_size() < 400_000
    run(scenario)


def test_hdr_video_is_let_through_and_says_so():
    async def scenario(link, on, dial):
        _, w = await dial("video", **{**VIDEO, "pixfmt": "p010", "matrix": "bt2020-pq"})
        await until(lambda: on.log)
        assert on.log[0] == ("video_up", 0, {"w": 4, "h": 2, "fps": 60, "pixfmt": "p010", "matrix": "bt2020-pq"})
        for odd in ({"pixfmt": "p010"}, {"pixfmt": "p010", "matrix": "bt709"}, {"pixfmt": "rgba"}):
            r, _ = await dial("video", **{**VIDEO, "view": 1, **odd})
            assert await r.read() == b""
        assert len(on.log) == 1
    run(scenario)
