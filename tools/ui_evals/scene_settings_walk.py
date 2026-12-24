"""scene_settings_walk: a mode's panel and the scenes' own settings, walked through on the built Room page against a real
room_service, at a phone's size and a desktop's (docs/PC22_SCENE_SETTINGS.md §7; room_service/README.md "Scene settings").

  .venv/bin/python tools/ui_evals/scene_settings_walk.py [--dist=DIR] [--only=phone|desktop] [out dir]

Nothing real is in it: it cuts itself off from the house first (smconfig/isolate.py). In that empty network it runs
  * a real RoomService (in process) on a made-up site: Front room (two screens, the site's modes) and Lab (one screen,
    its own modes), with the test suite's fake renderer, Flask and blinds (room_service/tests);
  * the renderer's own catalogue, as stream_service makes it from the presets files, so a preset's settings are walked as
    they are written now (no GPU);
  * the built page (dist/, or --dist: a build put elsewhere) on room_service's own address, with a made-up karaoke.
Prints ok / FAIL lines and says where its pictures are; exits 1 when anything failed.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from smconfig import isolate  # noqa: E402

isolate.isolate()                        # before anything else: nothing it runs can reach the house

import asyncio
import json
import logging
import os
import tempfile
import time
from typing import Any, Callable

os.environ.setdefault("SM_DEPLOYMENT", "example")       # the site below is made up; the code only wants one named

from aiohttp import web
from aiohttp.test_utils import TestServer
from playwright.async_api import Browser, Error, Locator, Page, async_playwright

from room_service.roomstate.fakes import FakeLevel
from room_service.service import RoomService
from room_service.tests.conftest import FAST_TIMEOUTS, ROOM_TOKEN, Harness
from room_service.tests.test_scene_settings import Renderer
from stream_service.plugins import default_registry
from stream_service.presets import Presets
from stream_service.scene_settings import is_held

DIST = Path(next((a[7:] for a in sys.argv[1:] if a.startswith("--dist=")), REPO / "dist")).resolve()
ONLY = next((a[7:] for a in sys.argv[1:] if a.startswith("--only=")), None)
SIZES = {"phone": {"width": 390, "height": 844}, "desktop": {"width": 1280, "height": 900}}

HEARTH, VICTORIAN, REEF = "log-fire", "log-fire-victorian", "aquarium-reef"
FRONT, LAB = ("left", "right"), "bench"
ROOMS = {"front": {"name": "Front room", "screens": list(FRONT)},
         "lab": {"name": "Lab", "screens": [LAB], "own_modes": True}}
SCREENS = {s: {"gpu": 0, "live_enabled": True, "mask_push": False} for s in (*FRONT, LAB)}


def _live(**live: Any) -> dict:
    return {"screens": {"live": {**live, "transitions": {"in": "crossfade-3s", "out": "crossfade-3s"}}}}


def _modes(**modes: dict) -> dict:
    return {"default": "normal", "modes": {"normal": {"label": "Normal", "state": {"screens": "art"}}, **modes},
            "transitions": [{"from": "*", "to": "*", "steps": ["screens", "rest"]}]}


AQUARIUM = {"label": "Aquarium", "icon": "fish", "state": _live(scene=REEF, auto=False)}
SITE_MODES = _modes(
    fireside={"label": "Fireside", "icon": "flame", "panel": ["ambience.fire"], "state": _live(scene=HEARTH, auto=False)},
    aquarium=AQUARIUM,
    karaoke={"label": "Karaoke", "icon": "music", "panel": [{"block": "karaoke"}], "state": _live(auto=True)})
LAB_MODES = _modes(aquarium={**AQUARIUM, "cycle": {"on": True, "every_min": 30}})


def catalogue() -> dict:
    """The renderer's catalogue (stream_service/server.py), with the scenes a mode is held on and a few others."""
    registry = default_registry()
    presets = Presets(REPO / "config/live", registry)
    cat, sets = registry.catalog(), presets.catalog()
    held = {n for n, s in sets["scenes"].items() if is_held(s)}
    sets["scenes"] = {n: s for n, s in sets["scenes"].items() if n in held or n in list(sets["scenes"])[:12]}
    return json.loads(json.dumps({**cat, "profiles": {}, "presets": sets, "errors": presets.catalog_errors()}))


class Stream(Renderer):
    """The suite's renderer, with this catalogue, open to the page as the real one is, a room for each session, and a
    scene of its own picking for a mode that names none."""

    def _auth(self, request: web.Request) -> None:
        return None

    def _look(self, s: dict) -> dict:
        if s.get("scene") in (None, "auto"):
            s["scene"] = "fractal-zoom"
        return super()._look(s)

    async def _patch(self, request: web.Request) -> web.Response:
        """Picking turned on: the director takes the scene it was held on off, once the switch is over (the real one when
        the scene's time is up; a pick inside the switch's own 0.6 s holds room_service's switch up for 40 s)."""
        out = await super()._patch(request)
        body, sid = await request.json(), request.match_info["id"]

        def picks() -> None:
            if s := self.sessions.get(sid):
                s["scene"] = "auto"
                s.pop("scene_params", None)
                self._evt(sid, "session.transition", kind="scene", phase="started", cause="auto",
                          scene=self._look(s)["current_scene"])
        if (body.get("auto") or {}).get("enabled") and body.get("scene") is None:
            self._later(1.5, picks)
        return out

    def _summary(self, s: dict) -> dict:
        room = next(r for r, d in ROOMS.items() if s["screen"] in d["screens"])
        screens = ROOMS[room]["screens"]
        return {**super()._summary(s), "current_scene": self._look(s)["current_scene"], "auto": s["body"].get("auto"),
                "room": {"id": room, "leader": screens[0], "screens": screens,
                         "role": "leader" if s["screen"] == screens[0] else "follower"}}


def song(n: int, title: str, artist: str) -> dict:
    return {"id": f"s{n}", "status": "ready", "detail": "", "error": None, "title": title, "artist": artist,
            "duration": 200, "audio_s": 200.0, "video_id": None, "source_url": None, "offset_ms": 0, "user_offset_ms": 0,
            "created_at": n, "ready_at": n, "lyrics": {"kind": "synced", "lines": 30}, "request_kind": None}


SONGS = [song(1, "Dancing Queen", "ABBA"), song(2, "Jolene", "Dolly Parton"),
         song(3, "Total Eclipse of the Heart", "Bonnie Tyler")]


async def karaoke_state(_: web.Request) -> web.Response:
    now = time.time()
    return web.json_response({
        "songs": SONGS, "sung": 0, "now": now, "singers": ["Ann", "Bob"],
        "queue": [{"qid": "q1", "song_id": "s1", "singers": ["Ann"]}, {"qid": "q2", "song_id": "s2", "singers": ["Bob"]},
                  {"qid": "q3", "song_id": "s3"}],
        "player": {"rev": 1, "state": "playing", "song_id": "s1", "qid": "q1", "pos_s": 42.0, "position_s": 42.0,
                   "at": now},
        "settings": {"guide": 0.25, "autoplay": True, "audio_delay_ms": 0, "output": "none", "muted": False}})


async def built_page(request: web.Request) -> web.StreamResponse:
    path = request.match_info["path"]
    if path.startswith("api/"):
        return web.json_response({"error": "not_found"}, status=404)
    f = (DIST / path).resolve()
    return web.FileResponse(f if f.is_file() and DIST in f.parents else DIST / "index.html")


class Site(Harness):
    def __init__(self, tmp: Path, cat: dict) -> None:
        super().__init__(tmp)
        self.stream = Stream(self.stream.token)
        self.stream.cat = cat
        (tmp / "site-rooms.json").write_text(json.dumps(ROOMS))
        (tmp / "modes.yaml").write_text(json.dumps(SITE_MODES))         # JSON is YAML
        (tmp / "modes.lab.json").write_text(json.dumps(LAB_MODES))
        # nothing here waits a timeout out: long enough for a busy PC
        self.overrides = {"screens": SCREENS, "service": {"rooms_file": str(tmp / "site-rooms.json")}, "timeouts": {
            k: 15.0 for k, v in FAST_TIMEOUTS.items() if isinstance(v, float) and k.endswith("_s") and v >= 0.3
            and k != "page_hb_idle_s"}}

    async def start_room(self) -> None:
        self.svc = RoomService(self.config(), snapshotter=self.snap, token=ROOM_TOKEN,
                               blinds=FakeLevel("blinds", {"ch02": 0}), remotes=[], show=False)
        self.svc.app.router.add_get("/api/karaoke/state", karaoke_state)
        self.svc.app.router.add_get("/{path:.*}", built_page)
        self.server = TestServer(self.svc.app, host="127.0.0.1")
        await self.server.start_server()
        await self.wait(lambda: self.svc.stream.reachable, 10.0, "stream events connected")

    # what the renderer has been told
    def on(self, screen: str) -> dict | None:
        """The screen's live session, as the renderer holds it."""
        c = self.screen(screen)
        s = self.stream.sessions.get((c.session or {}).get("id")) if c.phase == "live" else None
        return self.stream._look(s) if s else None

    def showing(self, scene: str, *screens: str) -> bool:
        return all((self.on(s) or {}).get("current_scene") == scene for s in screens)

    def holds(self, name: str, value: Any, *screens: str) -> bool:
        return all(near((self.on(s) or {"scene_params": {}})["scene_params"].get(name), value) for s in screens)

    def presses(self) -> list[str]:
        """The session of each press of a button sent."""
        return [p.rsplit("/", 1)[1] for _, p, b in self.stream.calls_of("PATCH") if (b.get("params") or {}).get("add_log")]

    def scenes_sent(self) -> int:
        """Every time a scene was asked for: a session made, a change of scene, a cue."""
        return sum(1 for m, p, b in self.stream.calls if (m == "POST" and p == "/api/sessions") or p.endswith("/cue")
                   or (m == "PATCH" and (b or {}).get("scene") is not None))


# the words in an element with less than 4.5:1 against what is behind them (WCAG AA), a button at rest aside
FAINT = """(root) => {
    const rgba = (c) => { const m = (c.match(/[\\d.]+/g) ?? []).map(Number); return [m[0], m[1], m[2], m[3] ?? 1]; };
    const over = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
    const light = (c) => { const [r, g, b] = c.map((v) => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
                           return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
    const behind = (e) => e ? over(rgba(getComputedStyle(e).backgroundColor), behind(e.parentElement)) : [255, 255, 255, 1];
    return [...root.querySelectorAll('*')].filter((e) => !e.closest(':disabled') && e.checkVisibility()
        && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())).flatMap((e) => {
            const back = behind(e), [a, b] = [light(over(rgba(getComputedStyle(e).color), back)), light(back)];
            const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
            return ratio < 4.5 ? [`${e.textContent.trim().slice(0, 24)} ${ratio.toFixed(1)}`] : [];
        });
}"""


def near(a: Any, b: Any) -> bool:
    return abs(a - b) < 1e-6 if isinstance(a, (int, float)) and isinstance(b, (int, float)) else a == b


class Walk:
    def __init__(self, size: str, site: Site, out: Path) -> None:
        self.size, self.site, self.out = size, site, out
        self.failed = 0
        self.shots = 0
        self.errors: list[str] = []

    def say(self, ok: bool, what: str) -> bool:
        self.failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {self.size}: {what}", flush=True)
        return ok

    async def check(self, what: str, pred: Callable[[], Any], timeout: float = 20.0) -> bool:
        """It comes true: pred is a plain question, or one asked of the page (a coroutine)."""
        end = time.monotonic() + timeout
        while True:
            got = pred()
            if asyncio.iscoroutine(got):
                try:
                    got = await got
                except Error:                       # gone or not drawn yet
                    got = False
            if got or time.monotonic() > end:
                return self.say(bool(got), what)
            await asyncio.sleep(0.05)

    async def open(self, browser: Browser) -> Page:
        ctx = await browser.new_context(viewport=SIZES[self.size], device_scale_factor=2 if self.size == "phone" else 1,
                                        has_touch=self.size == "phone", reduced_motion="reduce")
        pg = await ctx.new_page()
        pg.set_default_timeout(40_000)          # a busy PC
        pg.on("pageerror", lambda e: self.errors.append(str(e)))

        async def elsewhere(route: Any) -> None:     # the app's API address is baked into the build: nothing is there
            await route.fulfill(status=404, content_type="application/json", body='{"error": "not_found"}',
                                headers={"access-control-allow-origin": "*"})
        await ctx.route(lambda u: not u.startswith(self.site.url) and u.startswith("http"), elsewhere)
        await pg.goto(f"{self.site.url}/room?room={self.site.url}", wait_until="domcontentloaded")
        await self.switcher(pg).locator("[data-mode]").first.wait_for()
        return pg

    async def picture(self, pg: Page, name: str, el: Locator | None = None) -> None:
        self.shots += 1
        path = self.out / f"{self.size}-{self.shots:02d}-{name}.png"
        await (el.screenshot(path=path) if el else pg.screenshot(path=path, full_page=True))

    async def fits(self, pg: Page, where: str) -> None:
        """Nothing hangs over the side of the page; what does, by name."""
        wide = await pg.evaluate("""() => {
            const w = document.documentElement.clientWidth;
            if (document.documentElement.scrollWidth <= w) return [];
            return [...document.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > w + 1)
                .slice(0, 4).map((e) => (e.closest('[data-testid]')?.dataset.testid ?? '') + ' ' + e.tagName + ' '
                                        + (e.textContent ?? '').trim().slice(0, 30));
        }""")
        self.say(not wide, f"nothing hangs over the side of the page {where}{f': {wide}' if wide else ''}")

    async def dark(self, pg: Page) -> None:
        """The phone in dark mode: the page turns, and the panel's words still read on it."""
        paper = "() => getComputedStyle(document.querySelector('.bg-background')).backgroundColor"
        light = await pg.evaluate(paper)
        await pg.emulate_media(color_scheme="dark")
        await self.check("dark mode: the page turns", lambda: differs(pg.evaluate(paper), light))
        faint = await pg.get_by_test_id("mode-panel").evaluate(FAINT)
        self.say(not faint, f"and the panel's words read on it{f': faint: {faint}' if faint else ''}")
        await self.picture(pg, "dark")
        await pg.emulate_media(color_scheme="light")

    # the page's parts
    async def pick(self, pg: Page, room: str | None) -> None:
        """The page on this room (the drop-down in its top line)."""
        if ROOMS[room or "front"]["name"] not in await pg.get_by_test_id("room-select").first.inner_text():
            await pg.get_by_test_id("room-select").first.click()
            await pg.locator(f'[role=menuitem][data-room="{room or "_site"}"]').click()

    @staticmethod
    def switcher(pg: Page, room: str | None = None) -> Locator:
        return pg.locator(f'[data-testid=mode-switcher]{f"[data-room={room}]" if room else ":not([data-room])"}')

    async def mode(self, pg: Page, mode: str, room: str | None = None) -> None:
        await self.pick(pg, room)
        await self.switcher(pg, room).locator(f"[data-mode={mode}]").click()

    @staticmethod
    def panel(pg: Page, room: str = "front") -> Locator:
        return pg.get_by_test_id(f"modepanel-{room}")

    @staticmethod
    async def value(panel: Locator, name: str) -> float:
        return float(await panel.locator(f"[data-param={name}] [role=slider]").get_attribute("aria-valuenow", timeout=500))

    async def slide(self, panel: Locator, name: str, share: float) -> float:
        """A finger on the slider's track; -> the value it left."""
        track = panel.locator(f"[data-param={name}] [role=slider]").locator("xpath=ancestor::*[@data-orientation][last()]")
        box = await track.bounding_box()
        await track.click(position={"x": box["width"] * share, "y": box["height"] / 2})
        return await self.value(panel, name)

    @staticmethod
    async def scene(panel: Locator, name: str) -> None:
        await panel.get_by_test_id("scene-select").click()
        await panel.page.locator(f'[role=menuitem][data-scene="{name}"]').click()

    @staticmethod
    async def chosen(panel: Locator) -> str | None:
        return await panel.get_by_test_id("scene-select").get_attribute("data-scene-on", timeout=500)

    # -- the walk ---------------------------------------------------------------------------------------------------
    async def run(self, browser: Browser) -> None:
        site = self.site
        cat = site.stream.cat["presets"]["scenes"]
        fires = [n for n, s in cat.items() if "fireside" in ((s.get("tags") or {}).get("modes") or [])]
        size0 = cat[HEARTH]["settings"]["fire_size"]["default"]
        a, b = await asyncio.gather(self.open(browser), self.open(browser))
        pa, pb = self.panel(a), self.panel(b)

        # Fireside, in one room
        self.say(await pa.count() == 0, "no panel in Normal")
        await self.mode(a, "fireside")
        await self.check("Fireside: the fire is on both of the room's screens", lambda: site.showing(HEARTH, *FRONT))
        self.say(site.on(LAB) is None, "the other room is left on art")
        await self.check("the panel comes, on the page that tapped and on the other", lambda: both(pa, pb))
        await pa.get_by_test_id("scene-select").click()
        there = await a.locator("[role=menuitem][data-scene]").evaluate_all("(es) => es.map((e) => e.dataset.scene)")
        self.say(sorted(there) == sorted(fires), f"every fireplace is there to choose ({len(fires)})")
        await self.picture(a, "fireplaces")
        await a.keyboard.press("Escape")
        self.say(await params(pa) == list(cat[HEARTH]["settings"]), f"the fire's settings, in order: {', '.join(await params(pa))}")
        self.say(await a.locator("[data-target='ambience.fire']").is_visible(), "the mode's own row: where the fire is heard")
        await self.fits(a, "in Fireside")
        await self.picture(a, "fireside")

        # a setting: every screen showing the scene, and every page
        big = await self.slide(pa, "fire_size", 0.85)
        self.say(big > size0 + 0.2, f"Fire size turned up, {size0:g} to {big:g}")
        await self.check("both screens get it", lambda: site.holds("fire_size", big, *FRONT))
        await self.check("the other page follows", lambda: is_(self.value(pb, "fire_size"), big))
        self.say(await pa.get_by_role("button", name="Reset").count() == 1, "Reset is offered")

        # one press of a button
        log_on = pa.get_by_role("button", name="Put a log on")
        await log_on.click()
        want = sorted(site.screen(s).session["id"] for s in FRONT)
        await self.check("Put a log on: one log for one press on each screen", lambda: sorted(site.presses()) == want)
        await self.picture(a, "changed", pa)
        await self.dark(a)

        # the frame rate on the screens, one by one, on each one's card
        for p in (a, b):
            fold = p.get_by_test_id("fold-screens").locator("[aria-expanded]").first
            if await fold.get_attribute("aria-expanded") == "false":
                await fold.click()
        fps = [a.get_by_test_id(f"fps-{s}") for s in FRONT]
        await fps[0].click()
        await self.check("Show FPS: on that screen", lambda: site.screen(FRONT[0]).hud == "fps" and any(
            m == "PATCH" and p.endswith(site.screen(FRONT[0]).session["id"]) and (b or {}).get("hud") == "fps" for m, p, b in site.stream.calls))
        self.say(site.screen(FRONT[1]).hud is False and not await fps[1].is_checked(), "and not on the other")
        await self.check("the other page shows it", lambda: b.get_by_test_id(f"fps-{FRONT[0]}").is_checked())
        await self.picture(a, "fps", a.locator(f"[data-screen={FRONT[0]}]"))
        await fps[0].click()
        await self.check("and off again", lambda: site.screen(FRONT[0]).hud is False)

        # a sibling and back
        await self.scene(pa, VICTORIAN)
        await self.check("another fireplace: on both screens", lambda: site.showing(VICTORIAN, *FRONT))
        await self.check("it is the one chosen, on both pages", lambda: is_(self.chosen(pa), VICTORIAN, self.chosen(pb)))
        await self.check("it has its own Fire size", lambda: is_(self.value(pa, "fire_size"),
                                                               cat[VICTORIAN]["settings"]["fire_size"]["default"]))
        sparks = await self.slide(pb, "crackle", 0.9)
        await self.check("Sparks turned up on the other page: this one follows", lambda: is_(self.value(pa, "crackle"), sparks))
        await self.check("both screens get that too", lambda: site.holds("crackle", sparks, *FRONT))
        await self.scene(pa, HEARTH)
        await self.check("back to the first fire", lambda: site.showing(HEARTH, *FRONT))
        await self.check("its Fire size was kept, on the page", lambda: is_(self.value(pa, "fire_size"), big))
        self.say(site.holds("fire_size", big, *FRONT) and not site.holds("crackle", sparks, *FRONT),
                 "and on the screens, without the other fire's Sparks")

        # the mode tapped again
        await self.check("nothing is on its way", lambda: is_(a.locator("[aria-busy=true]").count(), 0))
        sent, sessions = site.scenes_sent(), set(site.stream.sessions)
        await self.mode(a, "fireside")
        await asyncio.sleep(1.5)
        self.say(site.scenes_sent() == sent and set(site.stream.sessions) == sessions, "Fireside tapped again: the fire isn't laid again")

        # art and back
        await self.mode(a, "normal")
        await self.check("Normal: art on both screens", lambda: all(site.screen(s).layer == "art" and not site.on(s) for s in FRONT))
        await self.check("the panel goes", lambda: is_(pa.count(), 0))
        await self.mode(a, "fireside")
        await self.check("Fireside again: the fire comes back as it was set",
                         lambda: site.showing(HEARTH, *FRONT) and site.holds("fire_size", big, *FRONT))
        await self.check("and the panel shows it", lambda: is_(self.value(pa, "fire_size"), big))
        self.say(len(site.presses()) == len(FRONT), "no log was put on by any of that")

        # Reset
        await pa.get_by_role("button", name="Reset").click()
        await self.check("Reset: both screens are back to the fire's own size", lambda: site.holds("fire_size", size0, *FRONT))
        await self.check("both pages too, and Reset goes", lambda: reset_done(self, pa, pb, size0))
        self.say(site.svc.screens.settings.view() == {VICTORIAN: {"crackle": sparks}}, "the other fireplace keeps its own")

        # the other room, with modes of its own
        fire, sent = {s: site.screen(s).session["id"] for s in FRONT}, len(site.stream.calls_of("PATCH"))
        await self.mode(a, "aquarium", "lab")
        await self.check("the Lab's Aquarium: on its screen", lambda: site.showing(REEF, LAB))
        tank = self.panel(a, "lab")
        await self.check("the Lab has its own panel", lambda: tank.is_visible())
        self.say(site.showing(HEARTH, *FRONT) and fire == {s: site.screen(s).session["id"] for s in FRONT}
                 and len(site.stream.calls_of("PATCH")) == sent and site.svc.coordinator.s["mode"]["current"] == "fireside",
                 "the front room's fire is left alone")
        day = tank.get_by_role("button", name="Daylight: Changes by time of day")      # its Auto, on its row
        switch = cat[REEF]["settings"]["time"]["x-ui"]["switch"]
        own = cat[REEF]["settings"]["time"]["default"] == switch["on"]
        pressed = lambda: day.get_attribute("aria-pressed")
        self.say(await pressed() == str(own).lower(), f"Daylight's Auto is there, {'on' if own else 'off'} as the reef has it")
        await self.fits(a, "with the Lab's Aquarium")
        await self.picture(a, "lab-aquarium")
        for on in (not own, own, False):
            if await pressed() != str(on).lower():
                await day.click()
                await self.check(f"turned {'on' if on else 'off'}: Daylight and Wind keep their rows",
                                 lambda: is_(params(tank), ["cycle", "every_min", "daylight", "breeze", "viewpoint"]))
                await self.check("the reef is told", lambda: site.holds("time", switch["on" if on else "off"], LAB))
        if await pressed() == "false":
            await day.click()
            await self.check("back on Auto", lambda: site.holds("time", switch["on"], LAB))
        dusk = await self.slide(tank, "daylight", 0.2)
        await self.check("moving Daylight turns its Auto off", lambda: site.holds("time", switch["off"], LAB))
        await self.check("Daylight turned down reaches it", lambda: site.holds("daylight", dusk, LAB))
        await self.picture(a, "lab-daylight", tank)

        # its scenes taking turns by themselves (scene_cycle.py): the mode's own settings, under the scene
        turns = tank.get_by_role("switch", name="Change scene by itself")
        cycle, lab = site.svc.scene_cycle, site.svc.zones.for_room("lab")
        self.say(await turns.is_checked() and await self.value(tank, "every_min") == 30, "Change scene by itself: on, every 30 min, as the mode has it")
        await turns.click()
        await self.check("turned off: the room is told, and how often goes", lambda: cycle.values(lab, "aquarium")["cycle"] is False)
        await self.check("its row has gone", lambda: is_(tank.locator("[data-param=every_min]").count(), 0))
        await turns.click()
        await self.check("on again", lambda: cycle.values(lab, "aquarium")["cycle"] is True)
        often = await self.slide(tank, "every_min", 0.1)
        await self.check(f"every {often:g} min", lambda: cycle.values(lab, "aquarium")["every_min"] == often < 30)
        await self.picture(a, "lab-turns", tank)
        await self.check("the timer has seen the reef come on", lambda: cycle._seen.get("lab") == ("aquarium", None, (REEF,)))
        cycle._since["lab"] -= often * 60
        await self.check("its time is up: another aquarium comes on", lambda: not site.showing(REEF, LAB))
        await self.check("the panel says which", lambda: is_(self.chosen(tank), site.on(LAB)["current_scene"]))
        self.say(site.showing(HEARTH, *FRONT) or "aquarium" not in str(site.on(FRONT[0])["current_scene"]), "the front room is left alone")

        # Karaoke's own block
        await self.mode(b, "karaoke")
        block = b.get_by_test_id("karaoke-block")
        await self.check("Karaoke: its block, with the song on and the next", lambda: says(block, "Dancing Queen", "Jolene"))
        await self.check("no fire's settings left behind", lambda: is_(pb.count(), 0))
        await self.fits(b, "in Karaoke")
        self.say(await b.get_by_test_id(f"fps-{FRONT[0]}").is_visible(), "the FPS button is there in a mode with no scene of its own too")
        await self.picture(b, "karaoke")

        self.say(not self.errors, f"no errors in the page{f': {self.errors[:3]}' if self.errors else ''}")


async def params(panel: Locator) -> list[str]:
    return await panel.locator("[data-param]").evaluate_all("(es) => es.map((e) => e.dataset.param)")


async def is_(got: Any, want: Any, *more: Any) -> bool:
    return all(near(g, want) for g in await asyncio.gather(got, *more))


async def differs(got: Any, was: Any) -> bool:
    return await got != was


async def both(*panels: Locator) -> bool:
    return all([await p.is_visible() for p in panels])


async def says(el: Locator, *words: str) -> bool:
    text = await el.inner_text(timeout=500)
    return all(w in text for w in words)


async def reset_done(walk: Walk, pa: Locator, pb: Locator, size: float) -> bool:
    gone = [await p.get_by_role("button", name="Reset").count() == 0 for p in (pa, pb)]
    return all(gone) and await is_(walk.value(pa, "fire_size"), size, walk.value(pb, "fire_size"))


async def main() -> int:
    out = Path(next((a for a in sys.argv[1:] if not a.startswith("--")), None) or tempfile.mkdtemp(prefix="scene-settings-"))
    out.mkdir(parents=True, exist_ok=True)
    cat, failed = catalogue(), 0
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(args=["--disable-gpu"])
        for size in [ONLY] if ONLY else SIZES:
            with tempfile.TemporaryDirectory(prefix="walk-") as tmp:
                site = Site(Path(tmp), cat)
                walk = Walk(size, site, out)
                try:
                    await site.start()
                    await walk.run(browser)
                except (Error, AssertionError) as e:            # a step it could not go on from
                    walk.say(False, f"stopped: {str(e).splitlines()[0]}")
                    for pg in [p for c in browser.contexts for p in c.pages]:
                        await walk.picture(pg, "stopped")
                finally:
                    for c in browser.contexts:
                        await c.close()
                    await site.stop()
                failed += walk.failed
        await browser.close()
    print(f"{f'{failed} FAILED' if failed else 'all ok'}; pictures in {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.CRITICAL)
    sys.exit(asyncio.run(main()))
