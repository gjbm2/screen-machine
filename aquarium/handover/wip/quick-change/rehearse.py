"""The whole service with the stand-in engine as its child and the least of worlds, changed back and forth by
aquarium/tools/change_memory.py. Spare loopback ports, a state folder of its own, cut off from the house: nothing live
is touched, no card is used. Needs both patches of this folder in the tree it runs from, and the stand-in's loop file
(<workspace>/fake_engine/loop_*.smaq; aquarium/tools/fake_engine.py says how to make one).

    aquarium/tools/bigtank_cpu.sh --sim python aquarium/handover/wip/quick-change/rehearse.py            # the quick way
    ... rehearse.py --no-map          # an engine without the op: every change is a stop and a start
    ... rehearse.py --map-fails       # it comes back in the wrong level: stop and start
    ... rehearse.py --map-s 4         # the other level takes 4 s
"""
import argparse
import asyncio
import dataclasses
import os
import pathlib
import signal
import sys
import tempfile

os.environ.setdefault("SM_DEPLOYMENT", "finsbury")
from smconfig import isolate  # noqa: E402

isolate.isolate()
import smconfig  # noqa: E402

smconfig.STATE_DIR = pathlib.Path(tempfile.mkdtemp(prefix="quick-change-"))     # the engine's log is opened for writing
import aiohttp  # noqa: E402

from aquarium.service import __main__ as M  # noqa: E402
from aquarium.service import config  # noqa: E402
from aquarium.tools import change_memory  # noqa: E402

PORT, LINK = 18747, 18748
TINY = "aquarium.service.tests.tiny_world"
for name, e in list(config.EXHIBITS.items()):
    config.EXHIBITS[name] = dataclasses.replace(e, world=f"{TINY}:World", cast=f"{TINY}:Cast")
os.environ["AQ_FAKE"] = " ".join(["--load-s", "1", *sys.argv[1:]])


async def go() -> int:
    opts = config.parse(f"--port {PORT} --link-port {LINK} --engine fake --idle-s 5".split())
    service = asyncio.create_task(M.main(opts))
    await asyncio.sleep(1.0)
    url = f"http://127.0.0.1:{PORT}"
    code = await change_memory.run(argparse.Namespace(url=url, screen=None, scenes=None, rounds=2, settle_s=6.0, wait_s=90.0))
    async with aiohttp.ClientSession() as http, http.get(url + "/api/v1/status") as r:
        e = (await r.json())["engine"]
    print({k: e[k] for k in ("state", "starts", "failures", "quick_changes", "last_change_s", "quick_off", "quick_fault", "problems")})
    os.kill(os.getpid(), signal.SIGTERM)
    await service
    quick = not any(f in sys.argv for f in ("--no-map", "--map-fails", "--map-lost"))
    good = code == 0 and e["failures"] == 0 and (e["quick_changes"] == 4 and e["starts"] == 1 if quick else e["starts"] == 5)
    print("PASS" if good else "FAIL", "(state and logs in", smconfig.STATE_DIR, ")")
    return 0 if good else 1


raise SystemExit(asyncio.run(go()))
