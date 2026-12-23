"""dot_service: the e-ink tags (MindReset Dot. Quote/0) that show a room's state at a glance.

Every POLL_S it reads room_service (:8700: mode, screens, Sonos), show_service (:8703: Auto, mic, AI listening, the
music player, what the room hears, palette, feel, tempo, key), the renderer (:8702: the live scene) and the room's
scheduler variables (Flask :5000: today's art), draws each tag's card (render.py) and sends it through Dot.'s cloud
Image API (the device has no LAN API).

When it draws (owner, 20 Dec: the battery ran flat in a week. Every draw costs a Wi-Fi wake; be smart about when.
It used to send 96 cards a day, one every 15 min to move the clock, and wake the tag every 15 min (1 min live)):
- Draws cost; uploads don't. A card sent with refreshNow is drawn at once (the tag wakes for it, even on battery);
  one sent without is only saved by the cloud and drawn at the tag's next wake.
- The service keeps what the glass shows (Tag.shown, kept across restarts in SHOWN_FILE) as the parts that matter:
  shown_of(): mode, Auto, Mic, AI, live, the piece playing, today's art. It draws only when that differs from the
  room now, the difference has held HOLD_S (a mode switch passing through, a mic flicked on and off: nothing), and
  the last draw is MIN_GAP_S old (changes meanwhile go together in one draw). Time left, progress, what the room
  hears, the scene, the feel and the clock never cause a draw; time left and progress are left off the card, since
  they would always be stale.
- In the sleep window a change is uploaded without refreshNow: the glass draws it as it wakes.
- The tag's own wake interval is wake_s (default and most the Dot. allows: 12 h, so 08:00 and 20:00 with sleep
  00:00-08:00); the current card is uploaded without refreshNow LEAD_S before each, so that wake shows the room as is.
- POST /api/v1/push draws at once, for a hand-pressed refresh.
The cloud's renderInfo says when the glass last drew: if that falls two wake intervals behind what we sent while the
tag is awake, the settings and card go again (check_drawn) and status shows stuck_since_s.

Config: the deployment's dot.json (deployments/<id>/dot.json, hot-reloaded). API key: ~/.config/screen-machine/dot.json
{"api_key"}.
HTTP on 127.0.0.1 (DOT_PORT): /healthz, /api/v1/status, /preview/<device>.png, POST /api/v1/push (send now),
/dev/type (the type lab, typelab.py).
Run by scripts/ctl (screen session sm-dot, the deployment's services/sm-dot.env).

Mode zones: a tag whose room has its own modes (rooms.json "own_modes"; room_service status "zones") shows that
room's mode, labelled from its own modes file (GET /api/v1/modes?room=), and no Auto (Auto switches the site's modes).
Every other tag shows the site's mode, as before.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import dataclasses
import io
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

import aiohttp
from aiohttp import web

import smconfig

from . import typelab
from .render import Card, render

REPO = Path(__file__).resolve().parent.parent
CONFIG = smconfig.path("dot.json")
KEY_FILE = smconfig.secret("dot.json")
BATTERY_LOG = smconfig.state("logs", "dot_battery.jsonl")   # every DEVICE_STATUS_S
DOT_API = "https://dot.mindreset.tech/api/authV2/open"
ROOM = os.environ.get("DOT_ROOM_URL") or smconfig.url("room")
SHOW = os.environ.get("DOT_SHOW_URL") or smconfig.url("show")
STREAM = os.environ.get("DOT_STREAM_URL") or smconfig.url("stream")


def show_on() -> bool:
    """The deployment runs show_service (capability "show"); off, the tags never ask it."""
    try:
        return smconfig.enabled("show")
    except Exception:  # an unreadable manifest: ask show as before
        return True
APP = os.environ.get("DOT_APP_URL") or smconfig.url("flask")
OWN_STREAM = "/show/api/v1/piano/stream/"   # Sonos playing the music player's own stream: the player names it

POLL_S = 2.0
LEAD_S = 180.0          # the card is uploaded this long before the tag's next wake
HOLD_S = 120.0          # a change must last this long to be worth a draw
MIN_GAP_S = 600.0       # draws at least this far apart
SHOWN_FILE = smconfig.state("dot_shown.json")   # {device: what the glass shows (shown_of)}
RETRY_S = 30.0
DEVICE_STATUS_S = 300.0
SLOW_S = 60.0           # scheduler variables, mode labels
CATALOG_S = 600.0       # scene labels
CONFIDENT = 0.4         # tempo and key shown only above this confidence
DEFAULT_WAKE_S = 43200   # 12 h, the Dot. maximum (1 min - 12 h)

log = logging.getLogger("dot_service")


_OPEN, _CLOSE = "'\"‘“", "'\"’”"


def first_quoted(text: str) -> str:
    """The first 'quoted' phrase in text ("" if none), without trailing punctuation inside the quotes. A quote
    mark between letters is an apostrophe ("Today's", "Luke’s"), not a quote."""
    def letter(i: int) -> bool:
        return 0 <= i < len(text) and text[i].isalnum()
    for i, c in enumerate(text):
        if c in _OPEN and not letter(i - 1) and letter(i + 1):
            for j in range(i + 2, min(len(text), i + 100)):
                if text[j] in _CLOSE and not (letter(j - 1) and letter(j + 1)):
                    phrase = text[i + 1:j].rstrip(" ,.;:")
                    if len(phrase) >= 3:
                        return phrase
                    break
    return ""


def mmss(s: float) -> str:
    s = max(0, int(round(s)))
    return f"{s // 60}:{s % 60:02d}"


def hms_s(v: str) -> Optional[float]:
    """Sonos "0:03:12" -> 192.0."""
    try:
        h, m, s = (int(x) for x in str(v).split(":"))
        return float(h * 3600 + m * 60 + s)
    except ValueError:
        return None


class Tag:
    def __init__(self, spec: dict) -> None:
        self.spec = spec
        self.card: Optional[Card] = None
        self.card_since = 0.0
        self.sent: Optional[Card] = None
        self.sent_at = 0.0
        self.png = b""
        self.last_error = ""
        self.last_error_at = 0.0
        self.device_status: Any = None
        self.render: dict = {}                  # the cloud's renderInfo: when the glass last drew, when it next wakes
        self.stuck_since = 0.0                  # the glass stopped drawing what we send (owner, 17 Nov: blank for days)
        self.nudged_at = 0.0
        self.settings_sent: Optional[dict] = None
        self.shown: Optional[list] = None       # what the glass shows (shown_of), or will at its next wake
        self.drawn_at = 0.0                     # our last refreshNow send

    @property
    def device(self) -> str:
        return self.spec["device"]

    def wake_s(self) -> float:
        return float(min(43200, max(60, int(self.spec.get("wake_s") or DEFAULT_WAKE_S))))


def shown_of(c: Card) -> list:
    """The part of a card worth a draw when it changes: the mode, the switches, live, the piece playing, today's art."""
    return [c.mode, c.auto, c.mic, c.ai, c.live, c.title, c.by, c.theme, c.style]


def load_shown() -> dict:
    try:
        return json.loads(SHOWN_FILE.read_text())
    except (OSError, ValueError):
        return {}


def save_shown(tags: dict) -> None:
    try:
        SHOWN_FILE.parent.mkdir(parents=True, exist_ok=True)
        SHOWN_FILE.write_text(json.dumps({d: t.shown for d, t in tags.items() if t.shown is not None}))
    except OSError as e:
        log.debug("shown cache: %s", e)


def zone_of(status: dict, room_id: str) -> Optional[dict]:
    """The room's own mode zone in room_service's status ("zones", only on a deployment where a room has
    "own_modes"), or None: the room follows the site's mode (status.mode), as every room did before zones."""
    return next((z for z in status.get("zones") or [] if z.get("room") == room_id), None)


def mode_words(mode: dict, modes: dict) -> tuple[str, str]:
    """(the mode shown, the mode it is changing from or "") from a mode block (status.mode or a zone's) and that
    mode file's GET /api/v1/modes."""
    labels = {k: (v.get("label") or k) for k, v in (modes or {}).get("modes", {}).items()}
    current, target = mode.get("current") or "", mode.get("target")
    shown = labels.get(target or current, target or current)
    changing_from = labels.get(current, current) if target and target != current else ""
    return shown, changing_from


class DotService:
    def __init__(self) -> None:
        self.cfg_mtime = 0.0
        self.tags: dict[str, Tag] = {}
        self.http: Optional[aiohttp.ClientSession] = None
        self.modes: dict = {}
        self.modes_at = 0.0
        self.zone_modes: dict[str, tuple[float, dict]] = {}   # an own_modes room's GET /api/v1/modes?room=
        self.catalog: dict = {}
        self.catalog_at = 0.0
        self.sched: dict[str, tuple[float, dict]] = {}
        self.source_error = ""
        self.started = time.time()
        self.types: Optional[dict] = None       # config "types" (the type lab's choice); None = render's default

    # ---- config
    def load_config(self) -> None:
        try:
            m = CONFIG.stat().st_mtime
        except OSError as e:
            log.warning("no config: %s", e)
            return
        if m == self.cfg_mtime:
            return
        self.cfg_mtime = m
        cfg = json.loads(CONFIG.read_text())
        specs = cfg.get("tags", [])
        if cfg.get("types") != self.types:
            self.types = cfg.get("types")
            for t in self.tags.values():
                t.shown = None                   # new type: draw again
        old, saved = self.tags, (load_shown() if not self.tags else {})
        self.tags = {}
        for s in specs:
            t = old.get(s["device"])
            if t is None:
                t = Tag(s)
                t.shown = saved.get(s["device"])         # what the glass showed before a restart: no redraw for it
            elif t.spec != s:
                t.spec, t.shown, t.settings_sent = s, None, None   # changed spec: draw again
            self.tags[s["device"]] = t
        log.info("config: %d tag(s)", len(self.tags))

    def headers(self) -> dict:
        return {"Authorization": f"Bearer {json.loads(KEY_FILE.read_text())['api_key']}"}

    # ---- sources
    async def get(self, url: str) -> Any:
        assert self.http
        async with self.http.get(url, timeout=aiohttp.ClientTimeout(total=5)) as r:
            r.raise_for_status()
            return await r.json()

    async def soft(self, url: str, default: Any = None) -> Any:
        """A source the card can do without (the renderer is on-demand, Flask may restart)."""
        try:
            return await self.get(url)
        except Exception as e:
            log.debug("%s: %s", url, e)
            return default

    async def sched_vars(self, room: str) -> dict:
        at, values = self.sched.get(room, (0.0, {}))
        if time.time() - at > SLOW_S:
            sched = await self.soft(f"{APP}/api/rooms/{room}/schedule")
            if sched:
                values = {v["name"]: v.get("value") for v in sched.get("variables", [])}
            self.sched[room] = (time.time(), values)
        return values

    async def modes_of(self, room: str) -> dict:
        """A mode zone's modes (its own modes file), re-read every SLOW_S like the site's; the last good on a miss."""
        at, modes = self.zone_modes.get(room, (0.0, {}))
        if time.time() - at > SLOW_S:
            got = await self.soft(f"{ROOM}/api/v1/modes?room={quote(room)}")
            if got:
                modes = got
            self.zone_modes[room] = (time.time(), modes)
        return modes

    async def scene_labels(self) -> dict:
        if time.time() - self.catalog_at > CATALOG_S:
            cat = await self.soft(f"{STREAM}/api/catalog")
            if cat:
                self.catalog = {k: (v.get("label") or k) for k, v in (cat.get("presets", {}).get("scenes") or {}).items()}
            self.catalog_at = time.time()
        return self.catalog

    async def card_for(self, tag: Tag, src: dict) -> Card:
        status, auto, player, show, card, look, listening = (
            src[k] for k in ("status", "auto", "player", "show", "card", "look", "listening"))
        room_id = tag.spec["room"]
        room = next((r for r in status.get("rooms", []) if r.get("id") == room_id), {})
        screens = room.get("screens", [])

        # A room with its own modes shows its zone's mode (its own file's labels), and no Auto: Auto switches the
        # site's modes. Every other room shows the site's, as before.
        zone = zone_of(status, room_id)
        if zone is None:
            shown, changing_from = mode_words(status.get("mode", {}), self.modes)
        else:
            shown, changing_from = mode_words(zone.get("mode") or {}, await self.modes_of(room_id))
        live = any(((status.get("screens", {}).get(s) or {}).get("observed") or {}).get("layer") == "live"
                   for s in screens)

        mic = (show or {}).get("mic") or {}
        mic_on = bool(mic.get("on"))
        ai_on = bool((listening or {}).get("on"))

        # What is playing: the music player, else the room's Sonos (unless it plays the player's own stream).
        title = by = left = ""
        progress: Optional[float] = None
        paused = False
        cur = player.get("current") or {}
        if player.get("state") in ("playing", "paused", "preparing") and cur.get("title"):
            title, by, paused = cur["title"], cur.get("composer") or "", player["state"] == "paused"
            el, du = player.get("elapsed_s"), player.get("duration_s") or cur.get("duration_s")
            if el is not None and du:
                left, progress = f"{mmss(du - el)} left", el / du
        else:
            np = ((status.get("subsystems", {}).get("sonos", {}).get("believed") or {})
                  .get(f"{room_id}.now_playing") or {})
            if np.get("state") in ("playing", "paused") and np.get("title") \
                    and OWN_STREAM not in (np.get("track_id") or ""):
                title, by, paused = np["title"], np.get("artist") or "", np["state"] == "paused"
                el, du = hms_s(np.get("position", "")), hms_s(np.get("duration", ""))
                if el is not None and du:
                    left, progress = f"{mmss(du - el)} left", el / du

        # Live: the scene on the room's screens and the room's feel.
        scene = feel = hearing = ai_heard = ""
        if live:
            names = await self.scene_labels()
            sessions = ((await self.soft(f"{STREAM}/api/sessions", {})) or {}).get("sessions", [])
            on = []
            for s in sessions:
                if s.get("screen") in screens and s.get("state") != "ended":
                    n = s.get("current_scene") or s.get("scene")
                    if n and names.get(n, n) not in on:
                        on.append(names.get(n, n))
            scene = " / ".join(on)
            bits = []
            vibe = ((card or {}).get("vibe") or {}).get("label")
            pal = (card or {}).get("palette") or {}
            pal_label = next((c.get("label") for c in pal.get("choices", []) if c.get("name") == pal.get("current")),
                             pal.get("current"))
            moods = ", ".join((((look or {}).get("direction") or {}).get("moods") or [])[:2])
            clock = ((show or {}).get("clock") or {}).get("clock") or {}
            harmony = (show or {}).get("harmony") or {}
            for b in (vibe, pal_label, moods,
                      f"{round(clock['bpm'])} bpm" if clock.get("bpm") and (clock.get("conf") or 0) >= CONFIDENT else "",
                      f"{harmony['key']} {harmony.get('mode', '')}".strip()
                      if harmony.get("key") and (harmony.get("conf") or 0) >= CONFIDENT else ""):
                if b:
                    bits.append(str(b))
            feel = " · ".join(bits)
            hearing = (((card or {}).get("hearing") or {}).get("text")) or ""
            ai_heard = str((listening or {}).get("character") or "") if ai_on else ""

        # Today's art, from the room's scheduler variables.
        theme = style = ""
        art = tag.spec.get("art") or {}
        if art:
            values = await self.sched_vars(room_id)
            # theme and style may each be a list, tried in order: the first that gives text wins (owner, 14 Dec: the
            # day's own title and card first, the inspiration's quoted title and the style when there is none)
            t = art.get("theme") or {}
            for spec in (t if isinstance(t, list) else [t]):
                got = str(values.get(spec.get("variable")) or "")
                if got and spec.get("quoted"):
                    # the quoted title, else a short inspiration is its own title, else the fallback variable
                    got = first_quoted(got) or (got.strip(" \"'") if len(got) <= 60 else
                                                str(values.get(spec.get("else")) or ""))
                if got.strip():
                    theme = got
                    break
            s = art.get("style") or ""
            for name in (s if isinstance(s, list) else [s]):
                got = str(values.get(name) or "")
                if got.strip():
                    style = got
                    break

        qr = tag.spec.get("qr") or {}
        return Card(room=room.get("name") or room_id, mode=shown, auto=bool(auto.get("on")) and zone is None,
                    mic=mic_on, ai=ai_on,
                    live=live, changing_from=changing_from, title=title, by=by, left=left, progress=progress,
                    paused=paused, hearing=hearing, scene=scene, feel=feel, ai_heard=ai_heard, theme=theme.strip(),
                    style=style.strip(), hint=tag.spec.get("hint") or "",
                    qr=qr.get("url", ""), qr_px=int(qr.get("module_px", 2)))

    # ---- send
    async def send(self, tag: Tag, card: Card, now_draw: bool = False) -> None:
        assert self.http
        card = dataclasses.replace(card, stamp=time.strftime("%H:%M"), left="", progress=None)
        buf = io.BytesIO()
        render(card, self.types).save(buf, "PNG")
        png = buf.getvalue()
        body = {"refreshNow": now_draw, "image": base64.b64encode(png).decode(), "border": 0,
                "ditherType": "NONE", "taskAlias": card.room}
        if tag.spec.get("link"):
            body["link"] = tag.spec["link"]
        async with self.http.post(f"{DOT_API}/device/{tag.device}/image", json=body, headers=self.headers(),
                                  timeout=aiohttp.ClientTimeout(total=20)) as r:
            text = await r.text()
            if r.status != 200:
                raise RuntimeError(f"HTTP {r.status}: {text[:200]}")
        tag.png, tag.sent, tag.sent_at, tag.last_error = png, card, time.time(), ""
        tag.shown = shown_of(card)
        if now_draw:
            tag.drawn_at = tag.sent_at
        save_shown(self.tags)
        log.info("%s sent (%s): %s", tag.device, "drawn now" if now_draw else "for its next wake", card)

    async def apply_settings(self, tag: Tag) -> None:
        """The tag's wake interval is wake_s; its sleep window is the config's."""
        assert self.http
        ms = int(tag.wake_s() * 1000)
        want: dict = {"interval": {"powerMs": ms, "batteryMs": ms}}
        sl = tag.spec.get("sleep")
        if sl:
            want["sleep"] = {"enabled": True, "start": sl["start"], "end": sl["end"]}
        if want == tag.settings_sent:
            return
        async with self.http.post(f"{DOT_API}/device/{tag.device}/settings", json=want, headers=self.headers(),
                                  timeout=aiohttp.ClientTimeout(total=20)) as r:
            text = await r.text()
            if r.status != 200:
                raise RuntimeError(f"settings HTTP {r.status}: {text[:200]}")
        tag.settings_sent = want
        log.info("%s settings: %s", tag.device, want)

    async def device_status(self, tag: Tag) -> None:
        assert self.http
        try:
            async with self.http.get(f"{DOT_API}/device/{tag.device}/status", headers=self.headers(),
                                     timeout=aiohttp.ClientTimeout(total=20)) as r:
                body = await r.json()
                tag.device_status, tag.render = body.get("status"), body.get("renderInfo") or {}
            self.check_drawn(tag)
        except Exception as e:
            log.debug("device status %s: %s", tag.device, e)
            return
        st = tag.device_status or {}
        row = {"t": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "device": tag.device, "battery": st.get("battery"),
               "state": st.get("current"), "wifi": st.get("wifi"), "fw": st.get("version"),
               "interval_ms": ((tag.settings_sent or {}).get("interval") or {}).get("batteryMs"),
               "live": bool(tag.card and tag.card.live), "sent_age_s": round(time.time() - tag.sent_at) if tag.sent_at else None,
               "drawn": tag.render.get("last"), "next": (tag.render.get("next") or {}).get("battery")}
        try:   # a quiet side log: how fast the battery runs down at these settings (owner, 27 Oct)
            BATTERY_LOG.parent.mkdir(parents=True, exist_ok=True)
            with BATTERY_LOG.open("a") as fh:
                fh.write(json.dumps(row) + "\n")
        except OSError as e:
            log.debug("battery log: %s", e)

    def check_drawn(self, tag: Tag) -> None:
        """The glass hasn't drawn for two wake intervals while awake, though we sent since (owner, 17 Nov: the tag went
        blank on entering Disco and stayed blank after it for two days, every push accepted by the cloud): say so in
        the log and status, and send the settings and the card again, at most once per two intervals."""
        try:
            drawn = time.mktime(time.strptime(str(tag.render.get("last")), "%m/%d/%Y %H:%M"))
        except (TypeError, ValueError, OverflowError):
            return
        now = time.time()
        quiet = 2 * tag.wake_s() + 300
        since = max(drawn, self.sleep_ended(tag, now))
        if tag.sent_at <= drawn + 60 or now - since < quiet or self.asleep(tag, now):
            if tag.stuck_since:
                log.info("%s drawing again (last %s)", tag.device, tag.render.get("last"))
            tag.stuck_since = 0.0
            return
        if not tag.stuck_since:
            tag.stuck_since = now
            log.warning("%s hasn't drawn since %s though sent %d s ago: sending again", tag.device,
                        tag.render.get("last"), round(now - tag.sent_at))
        if now - tag.nudged_at >= quiet:
            tag.nudged_at = now
            tag.settings_sent, tag.shown = None, None      # the next tick posts both again

    @staticmethod
    def _window(tag: Tag, now: float) -> Optional[tuple[float, float]]:
        sl = tag.spec.get("sleep")
        if not sl:
            return None
        lt = time.localtime(now)
        def at(hm: str, day: int = 0) -> float:
            h, m = (int(x) for x in hm.split(":"))
            return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + day, h, m, 0, 0, 0, -1))
        start, end = at(sl["start"]), at(sl["end"])
        if end <= start:                                    # crosses midnight
            return (at(sl["start"], -1), end) if now < end else (start, at(sl["end"], 1))
        return start, end

    def asleep(self, tag: Tag, now: float) -> bool:
        w = self._window(tag, now)
        return bool(w and w[0] <= now < w[1])

    def sleep_ended(self, tag: Tag, now: float) -> float:
        """When the tag's sleep window last ended (0 without one)."""
        w = self._window(tag, now)
        if not w:
            return 0.0
        end = w[1]
        return end if end <= now else end - 86400

    @staticmethod
    def next_wake(tag: Tag) -> Optional[float]:
        """When the cloud says the tag next wakes on battery (renderInfo next), or None."""
        try:
            return time.mktime(time.strptime(str((tag.render.get("next") or {}).get("battery")), "%m/%d/%Y %H:%M"))
        except (TypeError, ValueError, OverflowError):
            return None

    def due(self, tag: Tag, card: Card, now: float) -> Optional[bool]:
        """None: nothing to send. True: draw now (refreshNow). False: upload only (drawn at the tag's next wake)."""
        asleep = self.asleep(tag, now)
        if shown_of(card) != tag.shown and now - tag.card_since >= HOLD_S:
            if asleep:
                return False
            if now - tag.drawn_at >= MIN_GAP_S:
                return True
        nxt = self.next_wake(tag)
        if nxt is not None and nxt > now:     # free: the coming wake draws the room as it is then
            return False if nxt - now <= LEAD_S and tag.sent_at < nxt - LEAD_S - 60 else None
        return False if now - tag.sent_at >= tag.wake_s() else None

    # ---- loop
    async def tick(self) -> None:
        self.load_config()
        if time.time() - self.modes_at > SLOW_S:
            self.modes = await self.get(f"{ROOM}/api/v1/modes")
            self.modes_at = time.time()
        keys = ("status", "auto", "player", "show", "card", "look", "listening")
        if show_on():
            # autopilot and player are hard: while show_service restarts, the tags keep the card they have
            vals = await asyncio.gather(
                self.get(f"{ROOM}/api/v1/status"), self.get(f"{SHOW}/api/v1/autopilot"),
                self.get(f"{SHOW}/api/v1/player"), self.soft(f"{SHOW}/api/v1/state", {}),
                self.soft(f"{SHOW}/api/v1/card", {}), self.soft(f"{SHOW}/api/v1/look", {}),
                self.soft(f"{SHOW}/api/v1/listening", {}))
        else:   # no show_service in this deployment: the room's status alone fills the card, show is never asked
            vals = [await self.get(f"{ROOM}/api/v1/status"), {}, {}, {}, {}, {}, {}]
        src = dict(zip(keys, vals))
        now = time.time()
        for tag in list(self.tags.values()):
            card = await self.card_for(tag, src)
            if tag.card is None or shown_of(card) != shown_of(tag.card):
                tag.card_since = now
            tag.card = card
            if not tag.png:
                buf = io.BytesIO()
                render(card, self.types).save(buf, "PNG")
                tag.png = buf.getvalue()
            try:
                await self.apply_settings(tag)
            except Exception as e:
                log.warning("%s %s", tag.device, e)
            draw = self.due(tag, card, now) if now - tag.last_error_at >= RETRY_S else None
            if draw is not None:
                try:
                    await self.send(tag, card, now_draw=draw)
                except Exception as e:
                    tag.last_error, tag.last_error_at = str(e), now
                    log.warning("%s send failed: %s", tag.device, e)

    async def run(self) -> None:
        self.http = aiohttp.ClientSession()
        last_dev = 0.0
        while True:
            try:
                await self.tick()
                self.source_error = ""
            except Exception as e:  # a source is down: keep what the tag shows
                if str(e) != self.source_error:
                    log.warning("sources: %s", e)
                self.source_error = str(e)
            if time.time() - last_dev > DEVICE_STATUS_S:
                last_dev = time.time()
                for tag in list(self.tags.values()):
                    await self.device_status(tag)
            await asyncio.sleep(POLL_S)

    def status(self) -> dict:
        now = time.time()
        return {
            "service": "dot_service", "uptime_s": round(now - self.started),
            "source_error": self.source_error or None,
            "tags": [{
                "device": t.device, "room": t.spec.get("room"), "link": t.spec.get("link"),
                "card": dataclasses.asdict(t.card) if t.card else None,
                "sent_age_s": round(now - t.sent_at) if t.sent_at else None,
                "wake_s": t.wake_s(),
                "shown": t.shown,
                "drawn_age_s": round(now - t.drawn_at) if t.drawn_at else None,
                "settings": t.settings_sent,
                "last_error": t.last_error or None,
                "device_status": t.device_status,
                "drawn": t.render.get("last"),            # what the glass last drew (the tag's clock), vs sent_age_s
                "next_wake": (t.render.get("next") or {}).get("battery"),
                "stuck_since_s": round(now - t.stuck_since) if t.stuck_since else None,
            } for t in self.tags.values()],
        }


def make_app(svc: DotService) -> web.Application:
    async def healthz(_: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    async def status(_: web.Request) -> web.Response:
        return web.json_response(svc.status())

    async def preview(request: web.Request) -> web.Response:
        tag = svc.tags.get(request.match_info["device"])
        if not tag or not tag.png:
            raise web.HTTPNotFound()
        return web.Response(body=tag.png, content_type="image/png")

    async def push(_: web.Request) -> web.Response:
        out = {}
        for tag in svc.tags.values():
            if tag.card:
                try:
                    await svc.send(tag, tag.card, now_draw=True)
                    out[tag.device] = "sent"
                except Exception as e:
                    out[tag.device] = str(e)
        return web.json_response(out)

    app = web.Application()
    app.router.add_get("/healthz", healthz)
    app.router.add_get("/api/v1/status", status)
    app.router.add_get("/preview/{device}.png", preview)
    app.router.add_post("/api/v1/push", push)
    typelab.routes(app, svc, CONFIG)
    return app


async def main(port: int, host: str) -> None:
    svc = DotService()
    runner = web.AppRunner(make_app(svc))
    await runner.setup()
    await web.TCPSite(runner, host, port).start()
    log.info("dot_service on %s:%d", host, port)
    await svc.run()


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("dot_service")          # it may reach the house (smconfig/devices.py)
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--log-level", default="INFO")
    a = ap.parse_args()
    logging.basicConfig(level=a.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main(a.port, a.host))
