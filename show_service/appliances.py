"""appliances: the room's remote-worked appliances (a glitterball's motor, pinspots on an RF remote, ...) as members of
the art director's light groups (owner, 28 Oct: "one notion of scenes which can apply to screens OR appliances";
"we need an intermediate structural layer which the a.d. can direct -- and we have one already, which just needs
suitably generalising"). Pure: no I/O, no clock of its own. director.py drives it on show-brain.

**Config** (show.yaml ``lights.appliances``, ``parse``): each appliance names the room targets that work each of its
capabilities (contract.ATTRS words), so nothing here knows a device, a target or a value by name:

  pan_spin      power {target, on, off}: on while the spin isn't 0; speed {target, words: [[from, word], ...]}: the
                spin's size picks the last word whose ``from`` <= it; direction {target, cw, ccw, min_gap_s}: its sign
  intensity     power {target, on, off}: on while above 0; level {target, steps}: round(intensity x steps), at least 1
  colour_slot   {target, words?: {slot: value}}: the slot word (or its mapped value)
  shutter       {target, strobe, open}

Any control may carry ``min_gap_s`` (default MIN_GAP_S): the least time between two changes to its target (a motor that
reverses wants minutes). While an appliance is powered off, its other controls are left alone.

**States** (a light scene's or effect's ``appliances`` block, ``parse_states``): {attr: value}: ``pan_spin`` a number
in -1..1 or {speed: 0..1, dir: flow | cw | ccw} (flow: the room's flow turns it, cw +, ccw -, any other dir keeps the
last sense); ``intensity`` 0..1; ``colour_slot`` a word; ``shutter`` strobe | open.

**Sending** (``Executor.step``): only for appliances the room lets the director use, never while the room is changing
mode; a target is sent when the wanted value differs from what the room believes and from what was last sent, its
gap has passed, and no send is in flight. One PUT carries every target that is due, so the room plans each device's
presses together.

**A mains relay** (an appliance's ``relay`` block; owner, 3 Dec: the Christmas lights on a smart plug "off at chorus or
at verse or whatever as a proper lighting layer and still hit the beat"): an appliance whose only control is
``intensity.power`` and that carries ``relay: {latency, min_hold_s, max_per_hour, reasons}`` is timed by ``RelayTimer``
instead of the Executor. It follows its group's scene only (never the effects), changes only at a program whose
reason is in ``reasons`` (section-level: a section, its return, a drop, a new song; and the first pick, the mode's or
the moment's change), lands on that program's line (a look change's at_ms; too late for that, the next bar line), and
is sent early by the plug's measured latency for that edge (latency.json ``outputs.<latency>.power`` on_ms / off_ms +
trim_ms, tools/room/latency_cal/plug_cal.py); no measurement: no lead, and its view says so. A switch is skipped (the
relay keeps its state) within ``min_hold_s`` of the last, or past ``max_per_hour`` in the last hour.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Optional

ATTRS: tuple[str, ...] = ("pan_spin", "intensity", "colour_slot", "shutter")
SHUTTER_WORDS: tuple[str, ...] = ("strobe", "open")
#: what a capability rests at when neither the scene nor an effect sets it (a strobe ends with its effect)
NEUTRAL: dict[str, Any] = {"shutter": "open"}
SPIN_DIRS: tuple[str, ...] = ("flow", "cw", "ccw")
MIN_GAP_S = 2.0
_CTL_KEYS: dict[str, tuple[str, ...]] = {"pan_spin": ("power", "speed", "direction"),
                                         "intensity": ("power", "level")}


def _num(v: Any) -> Optional[float]:
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
        return float(v)
    return None


def _target(c: Any, where: str, probs: list[str], keys: tuple[str, ...] = ()) -> Optional[dict]:
    if not isinstance(c, Mapping) or not isinstance(c.get("target"), str) or not c["target"]:
        probs.append(f"{where}: needs target: <room target>: ignored")
        return None
    out = {"target": c["target"], "min_gap_s": MIN_GAP_S}
    g = c.get("min_gap_s")
    if g is not None:
        if _num(g) is None or g < 0:
            probs.append(f"{where}.min_gap_s: {g!r} isn't seconds: {MIN_GAP_S:g}")
        else:
            out["min_gap_s"] = float(g)
    for k in keys:
        if k not in c:
            probs.append(f"{where}: needs {k}: ignored")
            return None
        out[k] = c[k]
    return out


def parse(raw: Any, probs: list[str]) -> dict[str, dict]:
    """show.yaml ``lights.appliances`` -> {id: {"label", "controls": {attr: {...}}, "caps": [attr]}}. A bad control is
    left out with a problem line; an appliance with none is left out (degrade, never refuse)."""
    out: dict[str, dict] = {}
    if raw is None:
        return out
    if not isinstance(raw, Mapping):
        probs.append("lights.appliances: not a mapping: none")
        return out
    for aid, a in raw.items():
        w = f"lights.appliances.{aid}"
        if not isinstance(a, Mapping) or not isinstance(a.get("controls"), Mapping):
            probs.append(f"{w}: needs controls: left out")
            continue
        ctl: dict[str, dict] = {}
        for attr, c in a["controls"].items():
            cw = f"{w}.controls.{attr}"
            if attr not in ATTRS:
                probs.append(f"{cw}: not something an appliance can do ({', '.join(ATTRS)}): ignored")
                continue
            if attr in _CTL_KEYS:
                if not isinstance(c, Mapping):
                    probs.append(f"{cw}: not a mapping: ignored")
                    continue
                parts: dict[str, dict] = {}
                for part in _CTL_KEYS[attr]:
                    if part not in c:
                        continue
                    keys = {"power": ("on", "off"), "speed": ("words",), "direction": ("cw", "ccw"),
                            "level": ("steps",)}[part]
                    got = _target(c[part], f"{cw}.{part}", probs, keys)
                    if got is None:
                        continue
                    if part == "speed" and not (isinstance(got["words"], list) and got["words"] and all(
                            isinstance(x, list) and len(x) == 2 and _num(x[0]) is not None for x in got["words"])):
                        probs.append(f"{cw}.speed.words: not [[from, word], ...]: ignored")
                        continue
                    if part == "level" and not (isinstance(got["steps"], int) and got["steps"] > 0):
                        probs.append(f"{cw}.level.steps: not a whole number > 0: ignored")
                        continue
                    parts[part] = got
                if parts:
                    ctl[attr] = parts
            elif attr == "colour_slot":
                got = _target(c, cw, probs)
                if got is not None:
                    words = c.get("words") if isinstance(c, Mapping) else None
                    got["words"] = dict(words) if isinstance(words, Mapping) else {}
                    ctl[attr] = got
            elif attr == "shutter":
                got = _target(c, cw, probs, SHUTTER_WORDS)
                if got is not None:
                    ctl[attr] = got
        if not ctl:
            probs.append(f"{w}: no usable controls: left out")
            continue
        label = a.get("label") if isinstance(a.get("label"), str) and a.get("label") else str(aid)
        out[str(aid)] = {"label": label, "controls": ctl, "caps": [x for x in ATTRS if x in ctl]}
        if a.get("relay") is not None:
            rl = parse_relay(a["relay"], ctl, w, probs)
            if rl is not None:
                out[str(aid)]["relay"] = rl
    return out


#: the program reasons (director LOOK_REASON_WORDS / LIGHT_REASON_WORDS) a relay may switch at: section-level
RELAY_REASONS: tuple[str, ...] = ("section", "repeat", "drop", "track", "first", "room", "moment")
RELAY_FALLBACK: dict[str, Any] = {"min_hold_s": 12.0, "max_per_hour": 20}
RELAY_ATTR = "power"                                      # latency.json outputs.<key>.power (plug_cal.py)
HOUR_S = 3600.0


def parse_relay(raw: Any, ctl: Mapping[str, Any], where: str, probs: list[str]) -> Optional[dict]:
    """An appliance's ``relay`` block -> {"latency", "min_hold_s", "max_per_hour", "reasons"}; None (a problem line,
    the appliance sent as any other) when it isn't usable."""
    w = f"{where}.relay"
    if not isinstance(raw, Mapping):
        probs.append(f"{w}: not a mapping: ignored")
        return None
    if set(ctl) != {"intensity"} or set(ctl["intensity"]) != {"power"}:
        probs.append(f"{w}: a relay is on or off only (controls: intensity: power): ignored")
        return None
    out: dict[str, Any] = {"latency": None, **RELAY_FALLBACK, "reasons": RELAY_REASONS}
    lat = raw.get("latency")
    if lat is not None:
        if isinstance(lat, str) and lat:
            out["latency"] = lat
        else:
            probs.append(f"{w}.latency: {lat!r} isn't a latency.json outputs key: no lead")
    hold = raw.get("min_hold_s", RELAY_FALLBACK["min_hold_s"])
    if _num(hold) is None or hold < 0:
        probs.append(f"{w}.min_hold_s: {hold!r} isn't seconds: {RELAY_FALLBACK['min_hold_s']:g}")
    else:
        out["min_hold_s"] = float(hold)
    cap = raw.get("max_per_hour", RELAY_FALLBACK["max_per_hour"])
    if not isinstance(cap, int) or isinstance(cap, bool) or cap < 1:
        probs.append(f"{w}.max_per_hour: {cap!r} isn't a whole number > 0: {RELAY_FALLBACK['max_per_hour']}")
    else:
        out["max_per_hour"] = cap
    rs = raw.get("reasons")
    if rs is not None:
        if isinstance(rs, list) and rs and all(isinstance(x, str) and x for x in rs):
            out["reasons"] = tuple(rs)
        else:
            probs.append(f"{w}.reasons: {rs!r} isn't a list of reasons: {', '.join(RELAY_REASONS)}")
    return out


def parse_states(raw: Any, where: str, probs: list[str]) -> Optional[dict]:
    """A scene's or effect's ``appliances`` block -> {attr: value}; None when there is none or nothing usable."""
    if raw is None:
        return None
    if not isinstance(raw, Mapping):
        probs.append(f"{where}.appliances: not a mapping of what the appliances do: ignored")
        return None
    out: dict[str, Any] = {}
    for k, v in raw.items():
        w = f"{where}.appliances.{k}"
        if k == "pan_spin":
            n = _num(v)
            if n is not None:
                out[k] = max(-1.0, min(1.0, n))
            elif isinstance(v, Mapping) and _num(v.get("speed")) is not None and v.get("dir", "flow") in SPIN_DIRS:
                out[k] = {"speed": max(0.0, min(1.0, float(v["speed"]))), "dir": v.get("dir", "flow")}
            else:
                probs.append(f"{w}: {v!r} isn't -1..1 or {{speed: 0..1, dir: flow|cw|ccw}}: ignored")
        elif k == "intensity":
            n = _num(v)
            if n is None:
                probs.append(f"{w}: {v!r} isn't 0..1: ignored")
            else:
                out[k] = max(0.0, min(1.0, n))
        elif k == "colour_slot":
            if isinstance(v, str) and v:
                out[k] = v
            else:
                probs.append(f"{w}: {v!r} isn't a slot word: ignored")
        elif k == "shutter":
            if v in SHUTTER_WORDS:
                out[k] = v
            else:
                probs.append(f"{w}: {v!r} isn't {' or '.join(SHUTTER_WORDS)}: ignored")
        else:
            probs.append(f"{w}: not something an appliance can do ({', '.join(ATTRS)}): ignored")
    return out or None


def _spin(v: Any, flow_dir: Optional[str], last_sign: float) -> float:
    if isinstance(v, Mapping):
        d = v["dir"]
        sign = 1.0 if d == "cw" else -1.0 if d == "ccw" else \
            1.0 if flow_dir == "cw" else -1.0 if flow_dir == "ccw" else last_sign
        return sign * float(v["speed"])
    return float(v)


def targets(app: Mapping[str, Any], state: Mapping[str, Any], flow_dir: Optional[str],
            last_sign: float = 1.0) -> dict[str, tuple[Any, float]]:
    """{room target: (value, min_gap_s)} for one appliance doing ``state`` (attrs it lacks or the state leaves out are
    left alone). Powered off: only the power target."""
    ctl = app["controls"]
    out: dict[str, tuple[Any, float]] = {}
    off = False
    if "pan_spin" in state and "pan_spin" in ctl:
        c, s = ctl["pan_spin"], _spin(state["pan_spin"], flow_dir, last_sign)
        on = abs(s) > 1e-6
        if "power" in c:
            out[c["power"]["target"]] = (c["power"]["on"] if on else c["power"]["off"], c["power"]["min_gap_s"])
            off = off or not on
        if on and "speed" in c:
            word = None
            for frm, w in c["speed"]["words"]:
                if abs(s) >= float(frm) - 1e-9:
                    word = w
            if word is not None:
                out[c["speed"]["target"]] = (word, c["speed"]["min_gap_s"])
        if on and "direction" in c:
            d = c["direction"]
            out[d["target"]] = (d["cw"] if s > 0 else d["ccw"], d["min_gap_s"])
    if "intensity" in state and "intensity" in ctl:
        c, i = ctl["intensity"], float(state["intensity"])
        on = i > 1e-6
        if "power" in c:
            out[c["power"]["target"]] = (c["power"]["on"] if on else c["power"]["off"], c["power"]["min_gap_s"])
            off = off or not on
        if on and "level" in c:
            out[c["level"]["target"]] = (max(1, round(i * c["level"]["steps"])), c["level"]["min_gap_s"])
    if off:                                               # the rest of a device that is off is left alone
        power = {c["power"]["target"] for c in (ctl.get("pan_spin"), ctl.get("intensity"))
                 if isinstance(c, Mapping) and "power" in c}
        return {t: v for t, v in out.items() if t in power}
    if "colour_slot" in state and "colour_slot" in ctl:
        c = ctl["colour_slot"]
        out[c["target"]] = (c["words"].get(state["colour_slot"], state["colour_slot"]), c["min_gap_s"])
    if "shutter" in state and "shutter" in ctl:
        c = ctl["shutter"]
        out[c["target"]] = (c[state["shutter"]], c["min_gap_s"])
    return out


def _believed(room: Any, target: str) -> Any:
    m = ((room or {}).get("members") or {}).get(target) if isinstance(room, Mapping) else None
    return m.get("believed") if isinstance(m, Mapping) else None


class Executor:
    """What has been sent, when, and the spin's last sense per appliance; ``step`` says what to send now."""

    def __init__(self) -> None:
        self.sent: dict[str, tuple[Any, float]] = {}      # target -> (value, when)
        self.sign: dict[str, float] = {}                  # appliance -> the spin's last sense (+1 cw, -1 ccw)
        self.wanted: dict[str, dict[str, Any]] = {}       # appliance -> {target: value} (the view)

    def step(self, now_s: float, wants: Mapping[str, tuple[Mapping[str, Any], Mapping[str, Any]]],
             flow_dir: Optional[str], room: Any, busy: bool) -> dict[str, Any]:
        """``wants``: {appliance id: (its config, its state)} for the appliances the director may use now. The
        targets to PUT now ({} for none)."""
        self.wanted = {}
        due: dict[str, Any] = {}
        changing = isinstance(room, Mapping) and room.get("transition") is not None
        for aid, (app, state) in wants.items():
            if isinstance(state.get("pan_spin"), Mapping) and flow_dir in ("cw", "ccw"):
                self.sign[aid] = 1.0 if flow_dir == "cw" else -1.0
            tg = targets(app, state, flow_dir, self.sign.get(aid, 1.0))
            self.wanted[aid] = {t: v for t, (v, _) in tg.items()}
            for t, (v, gap) in tg.items():
                last = self.sent.get(t)
                if _believed(room, t) == v and (last is None or last[0] == v):
                    continue
                if last is not None and last[0] == v:
                    continue                              # asked already: the room is on it
                if last is not None and now_s - last[1] < gap:
                    continue
                due[t] = v
        if busy or changing or not due:
            return {}
        for t, v in due.items():
            self.sent[t] = (v, now_s)
        return due

    def forget(self, targets_: Any = None) -> None:
        """Hands off: what was sent no longer stands (an appliance the director may not use any more)."""
        if targets_ is None:
            self.sent.clear()
        else:
            for t in targets_:
                self.sent.pop(t, None)


def relay_leads(latency: Any, key: Optional[str]) -> Optional[dict]:
    """latency.json's measured leads for a relay: {"on": ms, "off": ms, "measured_at", "runs"} from ``outputs.<key>.power``
    (on_ms / off_ms + trim_ms); None with no key or no usable entry."""
    if not key or not isinstance(latency, Mapping):
        return None
    e = ((latency.get("outputs") or {}).get(key) or {}).get(RELAY_ATTR) if isinstance(latency.get("outputs"), Mapping) \
        else None
    if not isinstance(e, Mapping):
        return None
    on, off, trim = _num(e.get("on_ms")), _num(e.get("off_ms")), _num(e.get("trim_ms")) or 0.0
    if on is None or off is None:
        return None
    return {"on": max(0.0, on + trim), "off": max(0.0, off + trim), "measured_at": e.get("measured_at"),
            "runs": e.get("runs")}


class RelayTimer:
    """One mains relay's switches (module docstring, "A mains relay"). ``step`` once a tick with the group's program
    (the announced look's while one is pending, else the one showing); it returns {target: value} to PUT now."""

    def __init__(self) -> None:
        self.key: Any = None                              # the program last decided on
        self.plan: Optional[dict] = None                  # {value, land_s, send_s, lead_ms, reason}
        self.value: Any = None                            # what was last sent (None: nothing since it was handed over)
        self.switches: list[float] = []                   # land times of the switches sent (the last hour's)
        self.why = "waiting for its first scene"
        self.sends = 0

    def forget(self) -> None:
        """Hands off (the mode no longer lets the director use it): its switch count is kept, for the relay."""
        self.key, self.plan, self.value = None, None, None
        self.why = "not this mode's"

    def step(self, now_s: float, app: Mapping[str, Any], prog: Optional[Mapping[str, Any]], believed: Any,
             leads: Optional[Mapping[str, Any]], next_line: Any, busy: bool, changing: bool) -> dict[str, Any]:
        """``prog``: {"key", "state" (the scene's appliances block), "at_s" (its line), "reason"} or None (no scene).
        ``next_line(t)``: the first bar line at or after t (no beat: t). ``busy``: a send in flight."""
        rl, pw = app["relay"], app["controls"]["intensity"]["power"]
        self.switches = [t for t in self.switches if t > now_s - HOUR_S]
        if prog is not None and prog.get("key") != self.key:
            self.key, self.plan = prog.get("key"), None    # a new decision replaces an unsent one
            self._decide(now_s, rl, pw, prog, believed, leads, next_line)
        p = self.plan
        if p is None or now_s < p["send_s"] - 1e-6:
            return {}
        if now_s > p["land_s"] + 0.5:                     # held up past its line (a send in flight, a mode change)
            self.plan, self.why = None, f"missed its line ({p['reason']}): left {self.value or believed}"
            return {}
        if busy or changing:
            return {}
        self.plan, self.value = None, p["value"]
        self.switches.append(p["land_s"])
        self.sends += 1
        self.why = (f"{p['value']} for {p['reason']}, sent {p['lead_ms']:.0f} ms ahead to land on the line"
                    if p["lead_ms"] else f"{p['value']} for {p['reason']}, on the line (no lead: not calibrated yet)")
        return {pw["target"]: p["value"]}

    def _decide(self, now_s: float, rl: Mapping[str, Any], pw: Mapping[str, Any], prog: Mapping[str, Any],
                believed: Any, leads: Optional[Mapping[str, Any]], next_line: Any) -> None:
        inten = _num((prog.get("state") or {}).get("intensity"))
        if inten is None:
            self.why = "its scene doesn't say on or off: left as it is"
            return
        want = pw["on"] if inten > 1e-6 else pw["off"]
        reason = prog.get("reason")
        if self.value is not None and reason not in rl["reasons"]:
            self.why = f"kept {self.value}: {reason} isn't a section-level change"
            return
        now_v = believed if believed in (pw["on"], pw["off"]) else self.value
        if want == now_v:
            self.value = self.value if self.value is not None else now_v   # taken over as it stands
            self.why = f"{want} already ({reason})"
            return
        lead_s = (float(leads["on" if want == pw["on"] else "off"]) / 1000.0) if leads else 0.0
        at = _num(prog.get("at_s"))
        land = at if at is not None and at - lead_s >= now_s - 0.05 else float(next_line(now_s + lead_s))
        last = max(self.switches) if self.switches else None
        if last is not None and land - last < rl["min_hold_s"]:
            self.why = f"held {now_v}: {land - last:.0f} s since its last switch (at least {rl['min_hold_s']:g} s)"
            return
        if len(self.switches) >= rl["max_per_hour"]:
            self.why = f"held {now_v}: {len(self.switches)} switches in the last hour (at most {rl['max_per_hour']})"
            return
        self.plan = {"value": want, "land_s": land, "send_s": land - lead_s, "lead_ms": round(lead_s * 1000.0, 1),
                     "reason": reason}
        self.why = f"{want} at the line for {reason}"

    def view(self, now_s: float, leads: Optional[Mapping[str, Any]]) -> dict:
        p = self.plan
        return {"sent": self.value, "sends": self.sends, "why": self.why,
                "switches_last_hour": len([t for t in self.switches if t > now_s - HOUR_S]),
                "plan": ({"value": p["value"], "in_s": round(p["land_s"] - now_s, 2), "lead_ms": p["lead_ms"],
                          "reason": p["reason"]} if p else None),
                "lead": (f"on {leads['on']:.0f} ms, off {leads['off']:.0f} ms early (measured {leads.get('measured_at')})"
                         if leads else "no calibration yet: sent on the line, no lead")}
