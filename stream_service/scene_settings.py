"""A scene preset's own settings: the ``settings`` key, resolved into the ordered JSON-Schema mapping the catalogue
serves (``presets.scenes.<name>.settings``) and the Room page draws.  Pure: no files, no registry.

  settings:
    fire_size: {}                                         the plug-in's own param as it is
    draught: {label: Wind, max: 0.6}                      ... patched (never its type; min / max only inwards)
    squid_visits: {label: Giant squid, min: 0, max: 10, default: 2, unit: /h}     new: a number
    light: {choices: [day, night], labels: {day: Daylight}}                       new: a choice
    bubbles: {default: true}                                                      new: on / off
    feed: {label: Feed them, widget: button}                                      new: one press (base.is_button)

Any entry may also carry ``ends`` ([lo, hi] words), ``step``, ``when`` ({other setting: value}: shown only then),
``switch`` ({on: v, off: v}: drawn as a switch) and ``widget``.  A new setting's value reaches the plug-in in
``params`` like any other, for that scene only.  An entry that makes no sense is left out and reported.
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any, Optional

from .plugins.base import ParamError, coerce_value, is_button

KEYS = frozenset(("label", "choices", "labels", "min", "max", "step", "unit", "ends", "default", "when", "switch",
                  "widget"))
UI_KEYS = ("label", "labels", "unit", "ends", "step", "when", "switch", "widget")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def is_held(entry: dict) -> bool:
    """A scene a mode is held on (tags ``auto: false`` and a ``modes`` word): it always serves settings."""
    tags = entry.get("tags") or {}
    return tags.get("auto") is False and bool(tags.get("modes"))


def basics(props: dict) -> dict:
    """The settings of a held scene that names none: the plug-in's basic params, in order."""
    return {k: {} for k, p in props.items()
            if (p.get("x-ui") or {}).get("basic") and not (p.get("x-ui") or {}).get("hidden")}


def scene_props(props: dict, settings: Optional[dict]) -> dict:
    """The params this scene takes: the plug-in's, with its settings' ranges and defaults, and its own new ones."""
    if not settings:
        return props
    out = dict(props)
    for k, s in settings.items():
        p = props.get(k)
        out[k] = s if p is None else {**p, **s, "x-ui": {**(p.get("x-ui") or {}), **s["x-ui"]}}
    return out


def resolve(props: dict, base: dict, declared: Any, own: Optional[dict] = None) -> tuple[dict, list[str]]:
    """-> (ordered name -> schema property, the problems).  ``props``: the plug-in's params; ``base``: the preset's
    full validated values of them; ``own``: the values the preset gives to settings the plug-in lacks."""
    if not isinstance(declared, dict):
        return {}, ["settings must be a mapping of name -> entry"]
    out: dict[str, dict] = {}
    errs: list[str] = []
    for name, entry in declared.items():
        try:
            if not isinstance(name, str) or not NAME_RE.match(name):
                raise ParamError("bad_param", "not a setting name")
            out[name] = _entry(name, props.get(name), base.get(name), {} if entry is None else entry, own or {})
        except ParamError as e:
            errs.append(f"setting {name}: skipped: {e.detail}")
    while True:                      # a `when` on a setting that is not here (or was just left out) goes with it
        gone = None
        for name, p in out.items():
            try:
                _when(name, p, out)
            except ParamError as e:
                gone = name
                errs.append(f"setting {name}: skipped: {e.detail}")
                break
        if gone is None:
            return out, errs
        del out[gone]


def _bad(detail: str) -> ParamError:
    return ParamError("bad_param", detail)


def _num(entry: dict, key: str) -> Optional[float]:
    v = entry.get(key)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise _bad(f"{key} must be a number, not {v!r}")
    return v


def _within(what: str, prop: dict, v: Any) -> Any:
    """``v`` as a value of ``prop``; a number out of range is a mistake here, not something to clamp."""
    got = coerce_value(what, prop, v)
    if prop["type"] in ("number", "integer") and got != v:
        raise _bad(f"{what} {v!r} is not a value of it")
    return got


def _entry(name: str, param: Optional[dict], value: Any, entry: Any, own: dict) -> dict:
    if not isinstance(entry, dict):
        raise _bad("must be a mapping")
    extra = set(entry) - KEYS
    if extra:
        raise _bad(f"unknown keys {sorted(map(str, extra))}")
    prop = _new(name, entry, own) if param is None else _patch(param, value, entry)
    prop["x-ui"] = _ui(name, prop, (param or {}).get("x-ui") or {}, entry)
    if is_button(prop):
        if prop["type"] != "boolean":
            raise _bad("only an on / off setting can be a button")
        prop["default"] = False
    elif param is not None and is_button(param):
        raise _bad("a button stays a button")
    return prop


def _patch(param: dict, value: Any, entry: dict) -> dict:
    for k in ("choices", "default"):
        if k in entry:
            raise _bad(f"{k} is the plug-in's own (a scene's value goes in its params)")
    prop = {k: copy.deepcopy(param[k]) for k in ("type", "format", "minimum", "maximum", "enum") if k in param}
    lo, hi = _num(entry, "min"), _num(entry, "max")
    if lo is not None or hi is not None:
        if prop["type"] not in ("number", "integer"):
            raise _bad("min and max are for numbers")
        was = (prop.get("minimum", -math.inf), prop.get("maximum", math.inf))
        lo, hi = was[0] if lo is None else lo, was[1] if hi is None else hi
        if lo < was[0] or hi > was[1] or lo >= hi:
            raise _bad(f"{lo}..{hi} is not inside the plug-in's {was[0]}..{was[1]}")
        prop.update({k: v for k, v in (("minimum", lo), ("maximum", hi)) if math.isfinite(v)})
    prop["default"] = _within("the scene's value", prop, value)
    return prop


def _new(name: str, entry: dict, own: dict) -> dict:
    lo, hi, choices, default = _num(entry, "min"), _num(entry, "max"), entry.get("choices"), entry.get("default")
    if choices is not None:
        if lo is not None or hi is not None:
            raise _bad("either choices or min and max")
        if not (isinstance(choices, list) and choices and all(isinstance(c, str) for c in choices)
                and len(set(choices)) == len(choices)):
            raise _bad("choices must be a list of different words (quote on / off / yes / no)")
        prop: dict = {"type": "string", "enum": list(choices)}
        default = choices[0] if default is None else default
    elif lo is not None and hi is not None:
        if lo >= hi:
            raise _bad("min must be below max")
        prop = {"type": "number", "minimum": lo, "maximum": hi}
    elif lo is None and hi is None and (isinstance(default, bool) or entry.get("widget") == "button"):
        prop = {"type": "boolean"}
        default = False if default is None else default
    else:
        raise _bad("the plug-in has no such param, and a new setting needs choices, min and max, or a true / false "
                   "default")
    default = own.get(name, default)
    if default is None:
        raise _bad("a new number needs a default")
    prop["default"] = _within("default", prop, default)
    return prop


def _ui(name: str, prop: dict, ui: dict, entry: dict) -> dict:
    out = {k: copy.deepcopy(ui[k]) for k in UI_KEYS if k in ui}
    for k in ("label", "unit", "widget"):
        if entry.get(k) is not None:
            if not isinstance(entry[k], str) or not entry[k]:
                raise _bad(f"{k} must be words")
            out[k] = entry[k]
    out.setdefault("label", name.replace("_", " ").capitalize())
    if "widget" not in out and prop["type"] != "boolean":
        out["widget"] = "select" if "enum" in prop else "slider"
    step = _num(entry, "step")
    if step is not None:
        if step <= 0 or prop["type"] not in ("number", "integer"):
            raise _bad("step must be above 0, on a number")
        out["step"] = step
    if entry.get("ends") is not None:
        e = entry["ends"]
        if not (isinstance(e, list) and len(e) == 2 and all(isinstance(x, str) for x in e)):
            raise _bad("ends must be two words, [low, high]")
        out["ends"] = list(e)
    if entry.get("labels") is not None:
        out["labels"] = _labels(prop, entry["labels"])
    if entry.get("switch") is not None:
        sw = entry["switch"]                 # (YAML reads the bare keys on / off as true / false)
        sw = {{True: "on", False: "off"}.get(k, k): v for k, v in sw.items()} if isinstance(sw, dict) else {}
        if set(sw) != {"on", "off"}:
            raise _bad("switch must be {on: value, off: value}")
        out["switch"] = {k: _within(f"switch {k}", prop, sw[k]) for k in ("on", "off")}
        if out["switch"]["on"] == out["switch"]["off"]:
            raise _bad("switch on and off must differ")
    if entry.get("when") is not None:
        if not isinstance(entry["when"], dict) or len(entry["when"]) != 1:
            raise _bad("when must be {other setting: value}")
        out["when"] = dict(entry["when"])
    return out


def _labels(prop: dict, labels: Any) -> dict:
    if not isinstance(labels, dict) or not all(isinstance(v, str) for v in labels.values()):
        raise _bad("labels must map a value to its words")
    out = {str(k).lower() if isinstance(k, bool) else str(k): v for k, v in labels.items()}
    known = prop.get("enum") if "enum" in prop else ("true", "false") if prop["type"] == "boolean" else None
    if known is not None and set(out) - {str(x) for x in known}:
        raise _bad(f"labels for values it does not have: {sorted(set(out) - {str(x) for x in known})}")
    return out


def _when(name: str, prop: dict, settings: dict) -> None:
    for other, v in (prop["x-ui"].get("when") or {}).items():
        o = settings.get(other)
        if o is None or other == name or is_button(o):
            raise _bad(f"when names {other!r}, which is not another setting of this scene")
        _within(f"when {other}", o, v)
