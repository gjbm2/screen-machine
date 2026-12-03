"""sonos: Sonos zones through SoCo (S2, UPnP on; plain HTTP to :1400, which works from WSL; no SSDP or events needed).

Device config: the deployment's room/sonos.json {"zones": {"drawing-room": {"room": "Drawing Room", "ip": "192.168.1.17"}}}.
Members per zone `<zone>`:
  <zone>.volume       level, 0..100 (tolerance 1); opts {"over_s": n} ramps it
  <zone>.playback     level: "paused" | "stopped" | "playing" | {"favourite": "<Sonos favourite title>"} |
                      {"sonos_playlist": "<Sonos playlist title>"} | {"spotify_link": "<share link>"} | {"uri": uri},
                      the object forms optionally with shuffle (bool), volume (0..100: the fade target), only_if_idle
                      (bool: leave music that is already playing alone) and fade_s (seconds >= 0: this change's fade
                      out and in instead of ramp_s / opts over_s; 0 = no fade: the volume is set first, then it plays);
                      {"uri": ...} also takes title (the name the Sonos app shows: play_uri(uri, title=...)).
                      "playing" (the Room page's Play, owner 2 Dec: the pianist has the app, not the Sonos app)
                      carries on with what is queued, faded up to its volume; it reads back as whatever plays, never
                      as "playing", and a player with nothing to carry on with says "choose a playlist".
                      read() gives the playback *context*, never the track: what we started reads back as we said it
                      (same context URI), a playing favourite as {"favourite": ...}, anything else as {"uri": ...}; so a
                      store captures the station or playlist and a retrieve brings it back
                      **Where it was** (owner, 12 Nov: Normal → Disco → Normal "resumes broadly from where it was"):
                      when a mode change replaces or pauses music playing from the local queue, the zone keeps the
                      queue, the track and the position under the value that music reads as. Putting that value back
                      (a retrieve: opts put_back) rebuilds the queue and carries on from that track and position (a
                      pause that nothing else followed still simply resumes); a mode's own music starts afresh. Kept
                      for MARK_MAX_S, the last MARKS of them.
  <zone>.now_playing  read-only: {state, source, title, artist, album, track_id, duration, position, mute, group}
  <zone>.group        "alone" | {"with": "<another Sonos room of the household, by its name>"} (owner, 3 Dec: Event's
                      music "through all three as a group", but in Party the drawing room on its own while the snug
                      and library carry on). Reads "alone" or {"with": [the other rooms in its group]}; a mode that
                      wants {"with": "Library"} is there while Library is among them. Joining another room's group
                      plays its music; leaving keeps the others playing: a zone that leads its group hands the lead to
                      another member first (AVTransport DelegateGroupCoordinationTo), so they never stop. Changed
                      before volume and playback in the same apply, so a mode's music goes to the group it means.
SoCo is blocking, so every call runs in a thread with a timeout. Topology (the group coordinator), favourites and Sonos
playlists are cached for 60 s; transport state and the track are read on every poll (poll_s 2).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import smconfig

from ..roomstate.contract import Adapter, Outcome, Placeholder, Reading
from ..roomstate.schema import range_schema

log = logging.getLogger("room_service.sonos")

PLAYBACK_WORDS = ("paused", "stopped", "playing")
CONTEXTS = ("favourite", "sonos_playlist", "spotify_link", "uri")    # what a playback object plays (exactly one)
SPOTIFY_LINK = r"^(https://open.spotify.com/|spotify:)"
CACHE_S = 60.0
MARKS = 4                                             # where music was: the last few a mode change replaced
MARK_MAX_S = 12 * 3600.0                              # ... and for how long one is worth putting back
QUEUE_MAX = 1000                                      # tracks of a queue kept (get_queue reads QUEUE_BATCH at a time)
QUEUE_BATCH = 100
PLAYING = ("PLAYING", "TRANSITIONING")
EXTRAS = ("shuffle", "volume", "only_if_idle", "fade_s", "title")    # options a playback object may carry
URI_ONLY = ("title",)                                 # ... only a {"uri": ...} one
START_ONLY = ("fade_s", "title")                      # how it was started, not what plays: ignored when comparing
FIELD_WORDS = {"volume": "volume", "playback": "music", "now_playing": "now playing", "group": "grouping"}
FIELDS = ("volume", "playback", "now_playing", "group")
SOURCE_WORDS = {"tv": "TV sound", "line-in": "Line-in", "radio": "A radio stream", "queue": "The Sonos queue",
                "spotify": "Spotify", "group": "Grouped with another room"}
# a favourite's kind, from the DIDL class of what it points at (SoCo: favourite.reference.item_class)
KINDS = (("audioBroadcast", "radio"), ("radioShow", "radio show"), ("playlistContainer", "playlist"),
         ("musicAlbum", "album"), ("musicTrack", "track"))


class _KeptAlive:
    """SoCo's ``requests``, with its calls on connections that stay open (one session); a call that finds its
    connection gone is made once more on a new one."""

    def __init__(self, requests, session=None) -> None:
        self._requests, self._session = requests, session or requests.Session()

    def _send(self, verb: str, *args, **kw):
        errors = self._requests.exceptions
        try:
            return getattr(self._session, verb)(*args, **kw)
        except errors.ConnectTimeout:                     # not there at all: as before, no second wait
            raise
        except errors.ConnectionError:
            return getattr(self._session, verb)(*args, **kw)

    def post(self, *args, **kw):
        return self._send("post", *args, **kw)

    def get(self, *args, **kw):
        return self._send("get", *args, **kw)

    def __getattr__(self, name: str):
        return getattr(self._requests, name)


def _keep_alive() -> None:
    """SoCo opens a new connection for every call. A player that is busy playing is slow to take one (the Drawing
    Room Amp, on Wi-Fi, in karaoke on 28 Nov: about 1 s a call, against 50 ms on a connection it already has), and a
    read here is five calls every poll. So this process's SoCo calls share kept-open connections."""
    import soco.services
    if not isinstance(soco.services.requests, _KeptAlive):
        soco.services.requests = _KeptAlive(soco.services.requests)


def _ctx(uri: str | None) -> str:
    """A context URI without its query string, unquoted, so favourites and live media compare equal."""
    return unquote((uri or "").split("?", 1)[0])


def _source(uri: str) -> str:
    for prefix, name in (("x-sonos-htastream", "tv"), ("x-rincon-stream", "line-in"), ("x-rincon-queue", "queue"),
                         ("x-sonosapi-hls", "radio"), ("x-sonosapi-stream", "radio"), ("x-rincon-mp3radio", "radio"),
                         ("aac:", "radio"), ("x-sonosapi-radio", "radio"), ("x-sonos-spotify", "spotify"),
                         ("x-rincon:", "group")):
        if uri.startswith(prefix):
            return name
    return "other" if uri else "none"


def _kind(fav) -> str | None:
    cls = str(getattr(getattr(fav, "reference", None), "item_class", "") or "")
    return next((word for key, word in KINDS if cls.endswith(key)), None)


def _add_share_link(co, link: str) -> None:
    """A Spotify share link into the (cleared) queue via SoCo's ShareLinkPlugin. Not yet tried against the player."""
    from soco.plugins.sharelink import ShareLinkPlugin
    ShareLinkPlugin(co).add_share_link_to_queue(link)


class _Zone:
    def __init__(self, key: str, room: str, ip: str, factory) -> None:
        self.key, self.room, self.ip, self.factory = key, room, ip, factory
        self.lock = threading.Lock()                      # SoCo isn't safe to drive from two threads at once
        self._dev = self._co = None
        self._co_at = 0.0
        self._favs: list = []
        self._favs_at = 0.0
        self._pls: list = []
        self._pls_at = 0.0
        self.played: tuple[str, dict] | None = None      # (context URI, the value we started it with)
        self.marks: dict[str, dict] = {}                 # the value music read as -> where it was (queue, track, position)
        self._hh: list = []                              # the household's players (group choices), cached
        self._hh_at = 0.0
        self.gen = 0                                      # bumped by each change: a running ramp sees it and stops

    def dev(self):
        if self._dev is None:
            self._dev = self.factory(self.ip)
        return self._dev

    def coordinator(self):
        if self._co is None or time.monotonic() - self._co_at > CACHE_S:
            self._co, self._co_at = self.dev().group.coordinator, time.monotonic()
        return self._co

    def household(self) -> list:
        """The household's players (SoCo all_zones), by name, cached for CACHE_S."""
        if not self._hh_at or time.monotonic() - self._hh_at > CACHE_S:
            self._hh, self._hh_at = sorted(self.dev().all_zones, key=lambda z: z.player_name), time.monotonic()
        return self._hh

    @staticmethod
    def group_of(dev) -> Any:
        others = sorted({m.player_name for m in dev.group.members if m.uid != dev.uid})
        return {"with": others} if others else "alone"

    def set_group(self, v: Any) -> None:
        """"alone", or {"with": a room's name (or a list: the first of them the household has)}."""
        with self.lock:
            dev = self.dev()
            grp = dev.group
            others = [m for m in grp.members if m.uid != dev.uid]
            if v == "alone":
                if others:
                    self._leave(dev, grp, others)
            else:
                names = v["with"] if isinstance(v["with"], list) else [v["with"]]
                if any(m.player_name in names for m in others):
                    return                                # together already
                rooms = {z.player_name: z for z in self.household()}
                target = next((rooms[n] for n in names if n in rooms and n != dev.player_name), None)
                if target is None:
                    raise ValueError(f"no Sonos room {names[0]!r} in the household")
                if others:
                    self._leave(dev, grp, others)
                dev.join(target.group.coordinator)
            self._co = None                               # the coordinator changed: read again

    def _leave(self, dev, grp, others: list) -> None:
        """Out of its group, the others playing on: the lead handed over first when this zone has it."""
        if grp.coordinator.uid == dev.uid:
            try:
                dev.avTransport.DelegateGroupCoordinationTo([("InstanceID", 0), ("NewCoordinator", others[0].uid),
                                                            ("RejoinGroup", "0")])
                return
            except Exception as e:                        # an older player: unjoin (the others may stop)
                log.warning("%s: couldn't hand the group's lead to %s (%s): leaving it", self.key,
                            others[0].player_name, e)
        dev.unjoin()

    def favourites(self) -> list:
        if not self._favs_at or time.monotonic() - self._favs_at > CACHE_S:
            self._favs, self._favs_at = list(self.coordinator().music_library.get_sonos_favorites()), time.monotonic()
        return self._favs

    def playlists(self) -> list:
        if not self._pls_at or time.monotonic() - self._pls_at > CACHE_S:
            self._pls, self._pls_at = list(self.coordinator().get_sonos_playlists()), time.monotonic()
        return self._pls

    @staticmethod
    def fav_uri(f) -> str:
        res = getattr(f, "resources", None) or []
        return res[0].uri if res else ""

    def read(self) -> dict[str, Any]:
        with self.lock:
            dev, co = self.dev(), self.coordinator()
            state = co.get_current_transport_info()["current_transport_state"]
            uri = co.avTransport.GetMediaInfo([("InstanceID", 0)]).get("CurrentURI", "") or ""
            track = co.get_current_track_info()
            favs = self.favourites()                      # refreshed every 60 s: also feed the editor's pickers
            try:
                self.playlists()
            except Exception as e:                        # a picker list: never worth making the zone unavailable
                log.debug("%s: Sonos playlists not read: %s", self.key, e)
            playback = self._playback_of(state, uri, favs)
            try:
                self.household()
            except Exception as e:                        # a picker list only
                log.debug("%s: household not read: %s", self.key, e)
            return {
                "group": self.group_of(dev),
                "volume": int(dev.volume),
                "playback": playback,
                "now_playing": {"state": state.lower(), "source": _source(uri), "title": track.get("title") or "",
                                "artist": track.get("artist") or "", "album": track.get("album") or "",
                                "track_id": track.get("uri") or "", "duration": track.get("duration") or "",
                                "position": track.get("position") or "", "mute": bool(dev.mute),
                                "group": [m.player_name for m in dev.group.members]},
            }

    def _playback_of(self, state: str, uri: str, favs: list) -> Any:
        if state not in PLAYING:
            return "paused" if state == "PAUSED_PLAYBACK" else "stopped"
        if self.played and uri and self.played[0] == _ctx(uri):
            return dict(self.played[1])                   # ours: reads back as we said it (shuffle, volume ...)
        fav = next((f.title for f in favs if _ctx(self.fav_uri(f)) == _ctx(uri) and uri), None)
        return {"favourite": fav} if fav else {"uri": uri}

    @staticmethod
    def _key(v: dict) -> str:
        return json.dumps({k: x for k, x in v.items() if k not in START_ONLY}, sort_keys=True)

    def mark(self) -> None:
        """Music playing from the local queue is about to be replaced or paused by a mode: keep where it was, under
        the value it reads as (what the coordinator stores), so putting that back carries on from there."""
        with self.lock:
            co = self.coordinator()
            state = co.get_current_transport_info()["current_transport_state"]
            uri = co.avTransport.GetMediaInfo([("InstanceID", 0)]).get("CurrentURI", "") or ""
            if state not in PLAYING or not (uri.startswith("x-rincon-queue:") and uri.endswith("#0")):
                return                                    # a stream has no place to lose; a cloud queue can't return
            v = self._playback_of(state, uri, self.favourites())
            track = co.get_current_track_info()
            items: list = []
            while len(items) < QUEUE_MAX:
                batch = list(co.get_queue(len(items), QUEUE_BATCH))
                items += batch
                if len(batch) < QUEUE_BATCH:
                    break
            if not items:
                return
            pos = str(track.get("playlist_position") or "")
            try:
                play_mode = co.play_mode
            except Exception:
                play_mode = None
            self.marks.pop(self._key(v), None)
            self.marks[self._key(v)] = {"at": time.monotonic(), "queue": items[:QUEUE_MAX], "play_mode": play_mode,
                                        "index": int(pos) - 1 if pos.isdigit() and int(pos) > 0 else 0,
                                        "position": track.get("position") or ""}
            while len(self.marks) > MARKS:
                self.marks.pop(next(iter(self.marks)))
            log.info("%s: kept where %s was (track %s at %s, %d in the queue)", self.key, v, pos or "?",
                     track.get("position") or "?", len(items))

    def _resume(self, v: dict) -> bool:
        """Put `v` back where it was (mark): the queue, the track, the position. False: nothing kept for it (or it
        is simply paused there: _play resumes it)."""
        with self.lock:
            m = self.marks.pop(self._key(v), None)
            if m is None or time.monotonic() - m["at"] > MARK_MAX_S:
                return False
            co = self.coordinator()
            if self._paused_on(co, v):
                return False
            co.clear_queue()
            try:
                co.add_multiple_to_queue(m["queue"])
            except Exception as e:                        # an item it won't take in a batch: one at a time
                log.info("%s: queue back one track at a time (%s)", self.key, e)
                co.clear_queue()
                for it in m["queue"]:
                    try:
                        co.add_uri_to_queue(it.get_uri())
                    except Exception:
                        pass
            if m["play_mode"] is not None:
                try:
                    co.play_mode = m["play_mode"]
                except Exception as e:
                    log.info("%s: play mode not put back (%s)", self.key, e)
            co.play_from_queue(m["index"], start=False)
            if m["position"]:
                try:
                    co.seek(m["position"])
                except Exception as e:
                    log.info("%s: position not put back (%s)", self.key, e)
            co.play()
            uri = co.avTransport.GetMediaInfo([("InstanceID", 0)]).get("CurrentURI", "") or ""
            self.played = (_ctx(uri), dict(v))
            log.info("%s: put %s back at track %d, %s", self.key, v, m["index"] + 1, m["position"] or "the start")
            return True

    STEP_S = 0.2                                          # ramp step (owner, 16 Oct: smooth, never a jump)

    def _vol(self) -> int:
        with self.lock:
            return int(self.dev().volume)

    def _set_vol(self, v: int) -> None:
        with self.lock:
            self.dev().volume = int(v)

    def _state(self) -> str:
        with self.lock:
            return self.coordinator().get_current_transport_info()["current_transport_state"]

    def ramp(self, target: int, over_s: float, gen: int) -> bool:
        """From the current volume to `target` in ~STEP_S steps. False if a newer change took over (the latest wins,
        and it carries on from wherever this one stopped)."""
        start = self._vol()
        steps = max(1, round(over_s / self.STEP_S)) if over_s > 0 else 1
        for i in range(1, steps + 1):
            if self.gen != gen:
                return False
            self._set_vol(round(start + (target - start) * i / steps))
            if i < steps:
                time.sleep(over_s / steps)
        return self.gen == gen

    @staticmethod
    def _queue(co, item) -> None:
        co.clear_queue()
        co.add_to_queue(item)
        co.play_from_queue(0)

    def _paused_on(self, co, v: dict) -> bool:
        """Sonos is paused on what `v` plays (a mode paused it and now puts it back): it carries on from there instead
        of starting the playlist or album again (owner, 29 Oct: Normal → Piano → Normal puts back what was playing)."""
        if co.get_current_transport_info()["current_transport_state"] != "PAUSED_PLAYBACK":
            return False
        uri = _ctx(co.avTransport.GetMediaInfo([("InstanceID", 0)]).get("CurrentURI", ""))
        if not uri:
            return False
        if "uri" in v:
            return _ctx(v["uri"]) == uri
        if "favourite" in v and any(f.title == v["favourite"] and _ctx(self.fav_uri(f)) == uri
                                    for f in self.favourites()):
            return True
        bare = lambda d: {k: x for k, x in d.items() if k not in START_ONLY}
        return bool(self.played) and self.played[0] == uri and bare(self.played[1]) == bare(v)

    def _play(self, v: dict) -> None:
        with self.lock:
            co = self.coordinator()
            if self._paused_on(co, v):
                co.play()
                return
            if "favourite" in v:
                f = next((f for f in self.favourites() if f.title == v["favourite"]), None)
                if f is None:
                    raise ValueError(f"no Sonos favourite {v['favourite']!r}")
                try:
                    co.play_uri(self.fav_uri(f), getattr(f, "resource_meta_data", "") or "")
                except Exception:                         # a playlist or album: through the queue
                    self._queue(co, f.reference)
            elif "sonos_playlist" in v:
                p = next((p for p in self.playlists() if p.title == v["sonos_playlist"]), None)
                if p is None:
                    raise ValueError(f"no Sonos playlist {v['sonos_playlist']!r}")
                self._queue(co, p)
            elif "spotify_link" in v:
                co.clear_queue()
                _add_share_link(co, v["spotify_link"])
                co.play_from_queue(0)
            elif v.get("title"):
                co.play_uri(v["uri"], title=v["title"])   # SoCo makes minimal metadata: the Sonos app shows the name
            else:
                co.play_uri(v["uri"])
            if "shuffle" in v:
                try:
                    co.shuffle = bool(v["shuffle"])       # the play mode: only a queue shuffles (a stream refuses)
                except Exception as e:
                    log.info("%s: shuffle not set (%s)", self.key, e)
            uri = co.avTransport.GetMediaInfo([("InstanceID", 0)]).get("CurrentURI", "") or ""
            self.played = (_ctx(uri), dict(v))

    def change(self, volume: int | None, playback: Any, over_s: float, gen: int, put_back: bool = False) -> str:
        """One mode-driven change, smoothly. Pause or stop: fade out, pause, then put the volume back silently so the
        next play isn't at zero. Play: fade out what's playing, switch, fade up from 0 to the target (the volume
        member, else the playback's own volume, else where the volume was). Volume alone: a ramp while playing, a
        silent set while not. A playback's fade_s replaces over_s for the whole change; fade_s 0 plays at once: no
        fade-out, the volume set first, then play, no ramp. put_back: the playback is music a mode change took
        away, so it carries on from where it was (mark) when that was kept. Returns a note when only_if_idle left playing music alone
        ("" otherwise)."""
        playing = self._state() in PLAYING
        before = self._vol()
        note = ""
        fade = playback.get("fade_s") if isinstance(playback, dict) else None
        if fade is not None:
            over_s = float(fade)
        if isinstance(playback, dict) and playback.get("only_if_idle") and playing:
            playback, note = None, "music already playing: left alone (only_if_idle)"
        if playing and playback is not None:
            try:
                self.mark()
            except Exception as e:                        # never worth holding up the change
                log.info("%s: where the music was not kept (%s)", self.key, e)
        if playback == "playing":                         # carry on with what is queued (the Room page's Play)
            if not playing:
                target = before if volume is None else volume
                self._set_vol(0)
                try:
                    with self.lock:
                        self.coordinator().play()
                except Exception as e:
                    self._set_vol(before)
                    raise ValueError(f"nothing to carry on with: choose a playlist ({type(e).__name__})") from e
                self.ramp(target, over_s, gen)
            elif volume is not None:
                self.ramp(volume, over_s, gen)
            return note
        if playback in ("paused", "stopped"):
            if playing:
                if not self.ramp(0, over_s, gen):
                    return note
                with self.lock:
                    co = self.coordinator()
                    co.pause() if playback == "paused" else co.stop()
            self._set_vol(before if volume is None else volume)
        elif playback is not None:
            target = volume if volume is not None else playback.get("volume", before)
            if fade is not None and over_s <= 0:          # no fade: at the volume from the first note
                self._set_vol(target)
                (put_back and self._resume(playback)) or self._play(playback)
                return note
            if playing and not self.ramp(0, over_s, gen):
                return note
            self._set_vol(0)
            (put_back and self._resume(playback)) or self._play(playback)
            self.ramp(target, over_s, gen)
        elif volume is not None:
            if playing:
                self.ramp(volume, over_s, gen)
            else:
                self._set_vol(volume)
        return note


class SonosAdapter(Adapter):
    subsystem = "sonos"
    subsystem_label = "Music"
    category = "device"
    kind = "level"
    change_time_s = 10.0
    poll_s = 2.0
    read_timeout_s = 4.0
    tolerance = 1
    poll_all = True                                       # now_playing is read even though no mode sets it

    def __init__(self, zones: dict[str, dict], factory=None, ramp_s: float = 4.0) -> None:
        """ramp_s: how long every mode-driven volume change fades (sonos.json "ramp_s"); a mode's opts.over_s wins."""
        self.ramp_s = ramp_s
        if factory is None:
            import soco
            factory = soco.SoCo
            _keep_alive()
        self.zones = {k: _Zone(k, z.get("room", k), z["ip"], factory) for k, z in zones.items()}
        self.members = [f"{k}.{m}" for k in self.zones for m in FIELDS]

    def _split(self, member: str) -> tuple[_Zone, str]:
        zone, field = member.rsplit(".", 1)
        return self.zones[zone], field

    def equivalent(self, x, y):
        """Paused and stopped both mean "no music": a mode that wants one is already there with the other. Two
        playbacks that differ only in how they were started (fade_s, title) play the same thing. A grouping with a
        room is the same as a group that has that room in it."""
        if isinstance(x, dict) and isinstance(y, dict) and "with" in x and "with" in y:
            def names(v):
                return set(v["with"] if isinstance(v["with"], list) else [v["with"]])
            return bool(names(x) & names(y))
        if isinstance(x, dict) and isinstance(y, dict):
            return ({k: v for k, v in x.items() if k not in START_ONLY}
                    == {k: v for k, v in y.items() if k not in START_ONLY})
        if "playing" in (x, y):                           # Play: whatever plays is it
            other = y if x == "playing" else x
            return other == "playing" or isinstance(other, dict)
        return isinstance(x, str) and isinstance(y, str) and {x, y} == {"paused", "stopped"}

    def label(self, member: str) -> str:
        z, field = self._split(member)
        return f"{z.room} {FIELD_WORDS[field]}"

    def value_schema(self, member: str) -> dict:
        z, field = self._split(member)
        if field == "volume":
            return range_schema(0, 100, "Volume", unit="%", ends=("Silent", "Loud"))
        if field == "playback":
            return self._playback_schema(z)
        if field == "group":
            rooms = sorted({p.player_name for p in z._hh} - {z.room})
            return {"oneOf": [
                {"const": "alone", "title": "On its own"},
                {"type": "object", "title": "Grouped with", "required": ["with"], "additionalProperties": False,
                 "properties": {"with": {"type": "string", "enum": rooms, "x-ui": {"label": "Room"}}}},
            ], "default": "alone", "x-ui": {"label": "Grouping", "default_policy": "ignore"}}
        return {"type": "object", "readOnly": True, "x-ui": {"label": "Now playing", "widget": "readonly"}}

    @staticmethod
    def _playback_schema(z: _Zone) -> dict:
        """Pause, stop, or play one thing: the household's real favourites and Sonos playlists from the poll's cache
        (no I/O here; empty until the first poll), or a Spotify link. {"uri": ...} (and its title) is accepted but
        not offered."""
        extras = {"shuffle": {"type": "boolean", "x-ui": {"label": "Shuffle"}},
                  "volume": range_schema(0, 100, "Volume", unit="%", ends=("Silent", "Loud")),
                  "only_if_idle": {"type": "boolean", "x-ui": {"label": "Don't interrupt music that's already playing"}},
                  "fade_s": {"type": "number", "minimum": 0, "x-ui": {
                      "label": "Fade", "unit": "s", "advanced": True, "unset_label": "The usual fade",
                      "description": "How long the music fades out and back in; 0 starts it at once, at its volume"}}}
        for x in extras.values():
            x.pop("default", None)

        def play(key: str, title: str, value: dict) -> dict:
            return {"type": "object", "title": title, "required": [key], "additionalProperties": False,
                    "properties": {key: value, **extras}}
        favs = [f.title for f in z._favs]
        kinds = {f.title: k for f in z._favs if (k := _kind(f))}
        pls = [p.title for p in z._pls]
        return {"oneOf": [
            {"const": "paused", "title": "Pause"},
            {"const": "stopped", "title": "Stop"},
            play("favourite", "A favourite", {"type": "string", "enum": favs, "x-ui": {
                "label": "Favourite", "kinds": kinds, "description": "Edit favourites in the Sonos app"}}),
            play("sonos_playlist", "A Sonos playlist", {"type": "string", "enum": pls, "x-ui": {"label": "Playlist"}}),
            play("spotify_link", "A Spotify link", {"type": "string", "pattern": SPOTIFY_LINK, "x-ui": {
                "label": "Spotify link", "description": "Share > Copy link in Spotify"}}),
            {"const": "playing", "title": "Play (carry on with what's queued)"},
        ], "default": "paused", "x-ui": {
            "label": "Music", "default_policy": "ignore",            # people change the music: never fought
            "store_if_labels": [{"value": list(CONTEXTS), "label": "Only if music was playing"}]}}

    def normalize(self, member: str, value: Any) -> Any:
        z, field = self._split(member)
        if field == "volume":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
                raise ValueError("volume is 0..100")
            return int(round(value))
        if field == "playback":
            if value in PLAYBACK_WORDS:
                return value
            if isinstance(value, dict):
                return self._normalize_play(value)
            raise ValueError('playback is "paused", "stopped" or an object: {"favourite": name}, '
                             '{"sonos_playlist": name}, {"spotify_link": link} or {"uri": uri}')
        if field == "group":
            if value == "alone":
                return value
            w = value.get("with") if isinstance(value, dict) and set(value) == {"with"} else None
            if isinstance(w, str) and w.strip():
                return {"with": w.strip()}
            if isinstance(w, list) and w and all(isinstance(n, str) and n.strip() for n in w):
                return {"with": [n.strip() for n in w]}
            raise ValueError('group is "alone" or {"with": "<a Sonos room\'s name>"}')
        raise ValueError(f"{member} is read-only")

    def _normalize_play(self, value: dict) -> dict:
        ctx = [k for k in CONTEXTS if k in value]
        if len(ctx) != 1 or not isinstance(value[ctx[0]], str) or not value[ctx[0]]:
            raise ValueError(f"playback plays exactly one of {list(CONTEXTS)}")
        if extra := sorted(set(value) - set(CONTEXTS) - set(EXTRAS)):
            raise ValueError(f"playback has unknown keys {extra}; it takes {list(EXTRAS)}")
        if ctx[0] == "spotify_link" and not re.match(SPOTIFY_LINK, value["spotify_link"]):
            raise ValueError("a Spotify link starts https://open.spotify.com/ or spotify:")
        if ctx[0] != "uri" and (only := sorted(set(value) & set(URI_ONLY))):
            raise ValueError(f"{', '.join(only)} is only for a {{\"uri\": ...}} playback")
        out = dict(value)
        for k in ("shuffle", "only_if_idle"):
            if k in out and not isinstance(out[k], bool):
                raise ValueError(f"{k} is true or false")
        if "fade_s" in out:
            f = out["fade_s"]
            if isinstance(f, bool) or not isinstance(f, (int, float)) or not 0 <= f < float("inf"):
                raise ValueError("fade_s is a number of seconds, 0 or more")
        if "title" in out and not (isinstance(out["title"], str) and out["title"].strip()):
            raise ValueError("title is the name to show")
        if "volume" in out:
            v = out["volume"]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 100:
                raise ValueError("volume is 0..100")
            out["volume"] = int(round(v))
        return out

    def show(self, member: str, value: Any) -> str:
        if member.endswith(".group"):
            return self.words(member, value)
        if isinstance(value, dict) and (k := next((k for k in CONTEXTS[:2] if k in value), None)):
            return f"play {value[k]}"
        if isinstance(value, dict) and "uri" in value and value.get("title"):
            return f"play {value['title']}"
        return value if isinstance(value, str) else json.dumps(value, separators=(",", ":"))

    def words(self, member: str, value: Any) -> str:
        if member.endswith(".group"):
            if isinstance(value, dict) and value.get("with"):
                w = value["with"]
                return "With " + (" and ".join(w) if isinstance(w, list) else w)
            return "On its own"
        if not isinstance(value, dict):
            return {"paused": "Paused", "stopped": "Stopped", "playing": "Playing"}.get(value, super().words(member, value))
        what = (value.get("favourite") or value.get("sonos_playlist")
                or ("a Spotify link" if "spotify_link" in value else value.get("title") or "a stream"))
        fade = value.get("fade_s")
        bits = [f"Play {what}"] + (["shuffled"] if value.get("shuffle") else []) \
            + ([f"at {value['volume']}%"] if "volume" in value else []) \
            + (["unless music is already playing"] if value.get("only_if_idle") else []) \
            + ([] if fade is None else ["without a fade"] if fade == 0 else [f"fading over {fade:g} s"])
        return ", ".join(bits)

    async def _call(self, fn, *args):
        return await asyncio.wait_for(asyncio.to_thread(fn, *args), self.read_timeout_s + 6)

    async def read(self, members: list[str]) -> dict[str, Reading]:
        out = {}
        for zk in dict.fromkeys(m.rsplit(".", 1)[0] for m in members):
            vals = await self._call(self.zones[zk].read)          # raises when the player can't be reached
            for m in members:
                if m.startswith(zk + "."):
                    out[m] = Reading(vals[m.rsplit(".", 1)[1]])
        return out

    async def apply(self, desired: dict[str, Any], opts: dict | None = None) -> Outcome:
        over = float((opts or {}).get("over_s", self.ramp_s))
        put_back = set((opts or {}).get("put_back") or ())
        results: dict[str, Outcome] = {}
        by_zone: dict[str, dict[str, Any]] = {}
        for m, v in desired.items():
            z, field = self._split(m)
            if field not in ("volume", "playback", "group"):
                results[m] = Outcome("failed", "read-only", retry=False)
            else:
                by_zone.setdefault(z.key, {})[field] = v
        for zk, fields in by_zone.items():
            z = self.zones[zk]
            if "group" in fields:                         # first: the music below goes to the group it means
                g, gm = fields.pop("group"), f"{zk}.group"
                try:
                    await self._call(z.set_group, g)
                    results[gm] = await self._confirm(gm, g)
                except ValueError as e:
                    results[gm] = Outcome("failed", str(e), retry=False)
                except Exception as e:
                    results[gm] = Outcome("failed", f"{type(e).__name__}: {e}")
                if not fields:
                    continue
            members = [f"{zk}.{f}" for f in fields]
            z.gen += 1
            pb = fields.get("playback")
            span = float(pb["fade_s"]) if isinstance(pb, dict) and "fade_s" in pb else over   # the fade it will use
            try:
                note = await asyncio.wait_for(asyncio.to_thread(z.change, fields.get("volume"), pb, over, z.gen,
                                                                f"{zk}.playback" in put_back), span * 3 + 15)
            except asyncio.CancelledError:                # contract rule 6: the wait stops, the device carries on.
                raise                                     # A fade to pause cut off here left the music playing
                                                          # (e2e test, 3 Dec); a newer change still stops the ramp
            except ValueError as e:                       # e.g. no such favourite: retrying won't help
                results.update({m: Outcome("failed", str(e), retry=False) for m in members})
                continue
            except Exception as e:
                z.gen += 1
                results.update({m: Outcome("failed", f"{type(e).__name__}: {e}") for m in members})
                continue
            for m in members:
                if note and m.endswith(".playback"):      # only_if_idle: the music already playing was left alone
                    results[m] = Outcome("ok", note)
                else:
                    results[m] = await self._confirm(m, desired[m])
        rank = {"ok": 0, "unconfirmed": 1, "failed": 2}
        worst = max((o.status for o in results.values()), key=rank.get, default="ok")
        return Outcome(worst, "; ".join(f"{m}: {o.detail}" for m, o in results.items() if o.status != "ok"),
                       results, retry=all(o.retry for o in results.values()))

    async def _confirm(self, member: str, v: Any) -> Outcome:
        deadline = time.monotonic() + self.change_time_s
        got = None
        while time.monotonic() < deadline:
            try:
                got = (await self.read([member]))[member].value
            except Exception:
                got = None
            if got == v or (isinstance(v, int) and isinstance(got, int) and abs(got - v) <= self.tolerance) \
                    or (v == "paused" and got == "stopped") or (v == "playing" and isinstance(got, dict)) \
                    or (isinstance(v, dict) and self.equivalent(got, v)):   # paused/stopped: no music either way;
                return Outcome("ok")                      # a playback differing only in fade_s / title: the same
            await asyncio.sleep(0.5)
        return Outcome("unconfirmed", f"reads {self.show(member, got)}")


def from_config(path: str | Path | None = None) -> Adapter | None:
    """SonosAdapter for the deployment's room/sonos.json; a Placeholder (same members) without SoCo; None without the
    file (this site has no Sonos)."""
    p = Path(path) if path else smconfig.path("room", "sonos.json")
    try:
        raw = json.loads(p.read_text())
        zones = raw["zones"]
    except (OSError, ValueError, KeyError):
        return None
    try:
        return SonosAdapter(zones, ramp_s=float(raw.get("ramp_s", 4.0)))
    except ImportError:
        return Placeholder("sonos", [f"{k}.{m}" for k in zones for m in FIELDS])
