"""batch.py: batch GPU jobs run one at a time per listed GPU, beside what is live there, giving way by degrees."""
import asyncio

import pytest

from stream_service.batch import Batch, known_kind


async def until(cond, timeout=8.0):
    end = asyncio.get_running_loop().time() + timeout
    while not cond():
        assert asyncio.get_running_loop().time() < end, "timed out"
        await asyncio.sleep(0.02)


@pytest.fixture
async def batch():
    live, free = {}, {}                         # session -> (frames, late); gpu -> free MB
    b = Batch([1], lambda gpu: live, free_mb=free.get, tick_s=0.02, pace_s=0.05)
    b.screens, b.free = live, free
    task = asyncio.create_task(b.run())
    yield b
    task.cancel()
    await b.close()


def test_a_kind_is_a_module_of_batch_jobs():
    assert known_kind("sleep")
    assert not known_kind("nope") and not known_kind("../sleep") and not known_kind("__init__") and not known_kind(3)


async def test_a_job_runs_to_done_on_the_listed_gpu(batch, tmp_path):
    job = batch.submit("sleep", {"s": 0.2, "touch": str(tmp_path / "made")})
    await until(lambda: job.state == "done")
    assert job.gpu == 1 and job.progress == 1.0 and job.error is None and (tmp_path / "made").exists()


async def test_jobs_run_one_at_a_time_in_order(batch):
    a, b = batch.submit("sleep", {"s": 0.4}), batch.submit("sleep", {"s": 0.1})
    await until(lambda: a.state == "running")
    await asyncio.sleep(0.1)
    assert b.state == "queued" and b.waiting == "another job is running"
    await until(lambda: b.state == "done")
    assert a.state == "done" and a.finished <= b.started


async def test_a_job_runs_beside_a_live_screen(batch):
    batch.screens["north"] = (1000, 10)
    job = batch.submit("sleep", {"s": 0.2})
    await until(lambda: job.state == "done")


async def test_a_job_slows_as_live_frames_run_late_never_stops_and_comes_back(batch):
    batch.screens["north"] = (0, 0)
    job = batch.submit("sleep", {"s": 1.5})
    await until(lambda: job.state == "running")
    late = True

    async def play():
        while True:
            f, l = batch.screens["north"]
            batch.screens["north"] = (f + 10, l + (3 if late else 0))
            await asyncio.sleep(0.01)
    t = asyncio.create_task(play())
    await until(lambda: job.share <= 0.1)
    at = job.progress
    await until(lambda: job.progress > at)      # slower, and still going
    late = False
    await until(lambda: job.share == 1.0 or job.state == "done")
    await until(lambda: job.state == "done", timeout=20)
    t.cancel()


async def test_a_job_waits_for_room_in_the_gpus_memory(batch):
    batch.free[1] = 300
    job = batch.submit("sleep", {"s": 0.1})
    await asyncio.sleep(0.2)
    assert job.state == "queued" and job.waiting == "the GPU's memory is full"
    batch.free[1] = 4000
    await until(lambda: job.state == "done")


async def test_a_failed_job_says_why_and_the_next_one_still_runs(batch):
    bad, good = batch.submit("sleep", {"s": 0.1, "fail": "the clip is not a video"}), batch.submit("sleep", {"s": 0.1})
    await until(lambda: good.state == "done")
    assert bad.state == "failed" and "the clip is not a video" in bad.error


async def test_cancel_a_running_and_a_queued_job(batch):
    a, b = batch.submit("sleep", {"s": 5}), batch.submit("sleep", {"s": 5})
    await until(lambda: a.state == "running")
    assert batch.cancel(b.id).state == "cancelled"
    batch.cancel(a.id)
    await until(lambda: a.state == "cancelled")
    assert batch.cancel("nope") is None


async def test_finished_jobs_are_forgotten_after_a_while(batch):
    batch.keep_s = 0.1
    job = batch.submit("sleep", {"s": 0.05})
    await until(lambda: job.id not in batch.jobs)


# ------------------------------------------------------------------ the API

async def _client(batch_gpus):
    import pathlib

    from aiohttp.test_utils import TestClient, TestServer

    from stream_service.server import make_app

    config = pathlib.Path(__file__).resolve().parents[2] / "config" / "live"
    return TestClient(TestServer(make_app(config_dir=config, batch_gpus=batch_gpus)))


async def test_api_with_no_batch_gpu_listed_says_so():
    async with await _client([]) as c:
        r = await c.post("/api/batch", json={"kind": "sleep", "args": {}})
        assert r.status == 503 and (await r.json())["error"] == "no_batch_gpu"
        assert (await (await c.get("/api/batch")).json()) == {"gpus": [], "jobs": []}


async def test_api_queue_read_and_cancel():
    async with await _client([1]) as c:
        assert (await c.post("/api/batch", json={"kind": "nope", "args": {}})).status == 400
        assert (await c.post("/api/batch", json={"kind": "sleep", "args": "x"})).status == 400
        r = await c.post("/api/batch", json={"kind": "sleep", "args": {"s": 0.2}})
        job = await r.json()
        assert r.status == 202 and job["state"] == "running" and job["gpu"] == 1    # a free GPU takes it at once

        async def state():
            return (await (await c.get(f"/api/batch/{job['id']}")).json())["state"]
        for _ in range(100):
            if await state() == "done":
                break
            await asyncio.sleep(0.05)
        assert await state() == "done"
        slow = await (await c.post("/api/batch", json={"kind": "sleep", "args": {"s": 30}})).json()
        gone = await c.delete(f"/api/batch/{slow['id']}")
        assert gone.status == 200
        assert [j["id"] for j in (await (await c.get("/api/batch")).json())["jobs"]] == [job["id"], slow["id"]]
        assert (await c.get("/api/batch/nope")).status == 404 and (await c.delete("/api/batch/nope")).status == 404
