"""Each screen's window into the world, from the room as recorded on the Lights page (docs/AQUARIUM.md section 2).

The room (docs/LIGHTS.md section 3) is in metres, x east, y north, z up; a screen is a place, a normal and a size. The world's
frame is laid on the wall of screens: origin at their mean centre, x to the viewer's right, y up, the water behind the glass
at z < 0; ``SCALE`` room metres to world metres. A screen the room does not place, but whose ``live.fixture`` is a screen that it does
(a Lab screen standing in for a TV), looks through that one's window. Any other gets a window straight on; when a room
(rooms.json) has several such, the first keeps that window and each next one stands to the right of the last, on the same wall.
"""
from __future__ import annotations

import logging

import numpy as np

import smconfig

log = logging.getLogger("aquarium.views")

SCALE = 1.6
ASPECT = 9 / 16                     # the recorded heights are not reliable; every screen is 16:9
WIDTH_M = 2.0                       # of a screen the room does not place
BEZEL_M = 0.05                      # between two of those
EYE_BACK = 2.9 / 3.2                # eye to glass, in pane widths: a horizontal field of 58 degrees
EYE_DROP = 0.3 / 3.2                # and this far below the centre, so that the surface comes into frame
VIEWPOINT = "room-centre"           # the room's own named point (lights/space*.yaml, the Room map) that its screens are seen from
NEAREST_M = 0.3                     # an eye in or behind the glass is moved out to here (room metres)


def _room(dep: smconfig.Deployment) -> tuple[dict, dict[str, dict], dict[str, str]]:
    """(the points, screen id -> its appliance entry, fixture id -> screen id). The hand-written file wins over the page's."""
    def read(name: str) -> dict:
        p = dep.path("lights", name)
        return (smconfig.read_data(p) or {}) if p.is_file() else {}
    space = smconfig.deep_merge(read("space.added.yaml"), read("space.yaml"))
    fixtures = smconfig.deep_merge(read("fixtures.added.yaml"), read("fixtures.yaml")).get("fixtures") or {}
    places = space.get("appliances") or {}
    of = {fid: f["screen"] for fid, f in fixtures.items()
          if isinstance(f, dict) and f.get("screen") and f.get("type") == "sm-screen" and "plane" in (places.get(fid) or {})
          and "at" in places[fid]}
    return space.get("points") or {}, {s: places[fid] for fid, s in of.items()}, of


def _axes(normal, up) -> np.ndarray:
    """Rows: the viewer's right, up, out of the screen."""
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    r = np.cross(np.asarray(up, float), n)
    r /= np.linalg.norm(r)
    return np.stack([r, np.cross(n, r), n])


def _window(centre: np.ndarray, axes: np.ndarray, width: float, eye: np.ndarray, scale: float = SCALE) -> dict:
    right, up = axes[0] * width / 2, axes[1] * width * ASPECT / 2
    corners = {"eye": eye, "ll": centre - right - up, "lr": centre + right - up, "ul": centre - right + up}
    return {k: [round(float(x) * scale, 5) for x in v] for k, v in corners.items()}


def windows(dep: smconfig.Deployment | None = None, strength: float = 0.5, scale: float = SCALE,
            eye_back: float | None = None, eye_drop: float | None = None, around: dict | None = None) -> dict[str, dict]:
    """Every live screen -> {"eye", "ll", "lr", "ul"} in world metres.

    ``eye_back``, ``eye_drop`` (room metres): the eye is exactly this far from the glass and below the pane's middle, and only
    its place from side to side follows the room.

    ``around``: the screens of one room look at one place from several sides, not on along the wall (`_around`)."""
    def fixed(eye, c, ax, w):
        if eye_back is None:
            return eye
        drop = w * EYE_DROP if eye_drop is None else eye_drop
        return c + ax[0] * float((eye - c) @ ax[0]) + ax[2] * eye_back - ax[1] * drop
    dep = dep or smconfig.deployment()
    ids = smconfig.live_screens(dep)
    try:
        points, placed, of = _room(dep)
    except (OSError, ValueError) as e:
        log.warning("the room's files don't read (%s): every screen gets a window straight on", e)
        points, placed, of = {}, {}, {}
    panes = {}
    for s in ids:
        if s in placed:
            pl = placed[s]["plane"]
            panes[s] = np.asarray(placed[s]["at"], float), _axes(pl["normal"], pl["up"]), float(pl["size"][0])
    out = {}
    if panes:
        origin = np.mean([c for c, _, _ in panes.values()], 0)
        frame = next(iter(panes.values()))[1]
        local = {s: (frame @ (c - origin), ax @ frame.T, w) for s, (c, ax, w) in panes.items()}
        shared = _shared_eye(local, points.get(VIEWPOINT), frame, origin)
        for s, (c, ax, w) in local.items():
            own = c + ax[2] * w * EYE_BACK - ax[1] * w * EYE_DROP
            eye = own + strength * (shared - own)
            eye = eye + ax[2] * max(0.0, NEAREST_M - float((eye - c) @ ax[2]))
            out[s] = _window(c, ax, w, fixed(eye, c, ax, w), scale)
        for d in smconfig.destinations(dep):
            if d["id"] in ids and d["id"] not in out and (tv := of.get(d["live"].get("fixture"))) in out:
                out[d["id"]] = dict(out[tv])
    straight = np.array([0.0, -EYE_DROP, EYE_BACK]) * WIDTH_M
    for s, k in _side_by_side(dep, [s for s in ids if s not in out]).items():
        c = np.array([k * (WIDTH_M + BEZEL_M), 0.0, 0.0])
        out[s] = _window(c, np.eye(3), WIDTH_M, fixed(c * (1 - strength) + straight, c, np.eye(3), WIDTH_M), scale)
    return _around(dep, out, **around) if around else out


def _around(dep: smconfig.Deployment, windows: dict[str, dict], at: list[float], turn: float) -> dict[str, dict]:
    """The finished windows, each moved as one stiff piece, eye and glass together: along the wall until its middle faces ``at`` (world metres, behind
    the glass), then about the upright through ``at``. A room's screens, from the viewer's left to right, stand ``turn`` degrees apart, evenly
    about straight on; one that is alone in its room looks straight on."""
    at, out = np.asarray(at, float), {}
    mid = {s: (np.array(w["lr"]) + w["ul"]) / 2 for s, w in windows.items()}
    try:
        rooms = [[s for s in r.get("screens") or [] if s in windows] for r in smconfig.rooms(dep).values()]
    except (OSError, ValueError):
        rooms = []
    for row in [*rooms, *([s] for s in windows)]:                      # those that no room has come last, each by itself
        row = sorted((s for s in dict.fromkeys(row) if s not in out), key=lambda s: mid[s][0])
        for k, s in enumerate(row):
            a = np.radians((k - (len(row) - 1) / 2) * turn)
            about = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
            slide = np.array([at[0] - mid[s][0], at[1] - mid[s][1], 0.0])
            out[s] = {p: [round(float(x), 5) for x in at + about @ (np.array(v) + slide - at)] for p, v in windows[s].items()}
    return {s: out[s] for s in windows}


def _side_by_side(dep: smconfig.Deployment, ids: list[str]) -> dict[str, int]:
    """Each screen's place, 0 the first, in the row of its room's unplaced screens."""
    out = dict.fromkeys(ids, 0)
    try:
        rooms = smconfig.rooms(dep)
    except (OSError, ValueError):
        rooms = {}
    for room in rooms.values():
        out.update({s: k for k, s in enumerate(s for s in room.get("screens") or [] if s in ids)})
    return out


def _shared_eye(local: dict, point: dict | None, frame: np.ndarray, origin: np.ndarray) -> np.ndarray:
    if point and point.get("at"):
        return frame @ (np.asarray(point["at"], float) - origin)
    ends = [c[0] + side * w / 2 for c, _, w in local.values() for side in (-1, 1)]
    width = max(w for _, _, w in local.values())
    return np.array([0.0, -EYE_DROP * width, max(EYE_BACK * width, (max(ends) - min(ends)) / 2)])
