"""Run a scene's Unreal build script (aquarium/unreal/Python/aq_<scene>.py) here, against a stand-in for `unreal`: no Unreal, no session, no card.
It finds what would otherwise cost a hold of the build session: a line that does not run, a wire to an input the node does not have, an
input left unwired, a shader token left unfilled.

    DRY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.unreal_dry"
    $DRY aq_bigtank "bring()" "materials()" "level('south-screen', 'none')"
    $DRY aq_bigtank "materials()" --nodes aquarium.tools.bigtank_move_check aquarium.tools.bigtank_shark_check      # and beside the shaders' own tables
    $DRY aq_bigtank open=/Game/Aquarium/Reef.Reef "!level()"            # with that level open, level() must refuse (raise)
    $DRY aq_bigtank "still(TMP)" --set get_editor_subsystem.return_value.get_num_uv_channels.return_value=3

Each call is the text after `aq_<scene>.`; they run in order in one stand-in. `!call`: it must raise. `open=PATH`: the level that is open
from then on. TMP: a folder of the run's own. --set PATH=VALUE: what one of the stand-in's calls answers (a scene that reads something
back from Unreal). --nodes MODULE[:NAME]: tables {shader: (files, "type Name, ..." inputs, outputs)} as the scenes' shader checks keep
(NODES): a Custom node whose code holds a table's last file (Shaders/<file>.hlsl) must have exactly that table's inputs and outputs,
so the node that Unreal is given is the one the shader check compiled.

It reads the repo's own scripts and shaders, and the scene's exported files in the workspace (--work, default <workspace>/unreal).
It writes nothing outside TMP: the importer is not run (its calls are listed), its record of what was imported is a file in TMP,
and any other file opened for writing elsewhere stops the run.

From Python, for a check with more of its own: `u, rec = unreal_dry.stand_in(); m = unreal_dry.load("aq_kelp", rec)`, then call m's
functions and read rec.nodes, rec.bad, rec.logs; `unreal_dry.report(rec)` prints the faults and counts them.

Not here: whether HLSL compiles (the scenes' *_check.py tools do that), whether Unreal has an asset or accepts a property, what
anything looks like. The stand-in says yes to everything it is not told about. A clean dry run is not a build.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import importlib
import io
import os
import re
import sys
import tempfile
import traceback
from pathlib import Path
from unittest.mock import MagicMock

REPO = Path(__file__).resolve().parents[2]
PYTHON, PROJECT = REPO / "aquarium" / "unreal" / "Python", REPO / "aquarium" / "unreal"
# outputs that the engine's own nodes have, for the wires that leave them
PINS = {"VertexColor": ("", "RGB", "R", "G", "B", "A"), "VectorParameter": ("", "RGB", "RGBA", "R", "G", "B", "A")}


class _Unreal(MagicMock):
    def __getattr__(self, name):
        if name.startswith("MaterialExpression"):                   # a node's class is known by its name alone
            return name[len("MaterialExpression"):]
        return super().__getattr__(name)


class _Bag:
    """A CustomInput, a CustomOutput or a material node: it keeps what it is told."""
    def __init__(self, cls="", rec=None):
        self.cls, self.p = cls, {}
        if rec is not None:
            rec.nodes.append(self)

    def set_editor_property(self, k, v):
        self.p[k] = v

    def get_editor_property(self, k):
        return self.p.get(k)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return MagicMock(name=name)


class Record:
    def __init__(self):
        self.nodes, self.bad, self.logs, self.imports, self.wired, self.links = [], [], [], [], {}, []
        self.tmp = Path(tempfile.mkdtemp(prefix="unreal-dry-"))

    def customs(self):
        return [n for n in self.nodes if n.cls == "Custom"]


def _outs(n):
    return ["", "return"] + [o.p["output_name"] for o in n.p.get("additional_outputs") or []]


def stand_in(python=PYTHON, opened="") -> tuple[MagicMock, Record]:
    """Put the stand-in where `import unreal` finds it. `opened`: the path of the level that is open."""
    rec = Record()
    u = _Unreal(name="unreal")
    u.CustomInput = u.CustomOutput = _Bag
    u.log = u.log_warning = u.log_error = lambda s: rec.logs.append(str(s))
    mel = u.MaterialEditingLibrary
    mel.create_material_expression.side_effect = lambda m, cls, x, y: _Bag(cls if isinstance(cls, str) else "other", rec)

    def connect(a, out, b, inp):
        if getattr(a, "cls", None) == "Custom" and out not in _outs(a):
            rec.bad.append(f"a wire leaves {a.p.get('description')!r} by {out!r}: it has {_outs(a)[1:]}")
        if getattr(a, "cls", None) in PINS and out not in PINS[a.cls]:
            rec.bad.append(f"a wire leaves a {a.cls} by {out!r}")
        if getattr(b, "cls", None) == "Custom":
            if inp not in [i.p["input_name"] for i in b.p.get("inputs") or []]:
                rec.bad.append(f"a wire enters {b.p.get('description')!r} by {inp!r}, which it does not declare")
            rec.wired.setdefault(id(b), set()).add(inp)
        rec.links.append((a, out, b, inp))
        return True

    def to_output(a, out, prop):
        if getattr(a, "cls", None) == "Custom" and out not in _outs(a):
            rec.bad.append(f"the material's output is fed from {a.p.get('description')!r} by {out!r}: it has {_outs(a)[1:]}")
        return True
    mel.connect_material_expressions.side_effect = connect
    mel.connect_material_property.side_effect = to_output
    # every class that a script tests with isinstance must be a class; the level holds one of each
    names = set()
    for d in dict.fromkeys((Path(python), PYTHON)):
        for f in d.glob("aq_*.py"):
            names |= set(re.findall(r"isinstance\([^,()]+,\s*unreal\.(\w+)\)", f.read_text(encoding="utf-8")))
    for n in names:
        setattr(u, n, type(n, (MagicMock,), {}))
    editor = u.get_editor_subsystem.return_value
    editor.get_all_level_actors.return_value = [getattr(u, n)() for n in sorted(names)]
    editor.get_editor_world.return_value.get_path_name.return_value = opened
    u.get_engine_subsystem.return_value.add_new_subobject.return_value = (MagicMock(), "")      # (handle, why not): the engine answers with a pair
    sys.modules["unreal"] = u
    return u, rec


def _guard(rec):
    """No file is opened for writing outside the run's own folder."""
    real = builtins.open

    def opened(file, mode="r", *a, **k):
        if isinstance(file, (str, os.PathLike)) and set(str(mode)) & set("wax+"):
            p = Path(os.path.abspath(os.fspath(file)))
            if p != rec.tmp and rec.tmp not in p.parents:
                raise PermissionError(f"the dry run does not write outside its own folder: {p}")
        return real(file, mode, *a, **k)
    builtins.open = io.open = opened


def load(module: str, rec: Record, work: Path | None = None, python=PYTHON, project=PROJECT):
    """Import the scene's script as Unreal would, with the shaders read from the repo and the importer stood in for."""
    if work is None:
        from aquarium.tools.common import workspace
        work = workspace() / "unreal"
    for d in (str(REPO), str(PYTHON), str(python)):
        if d in sys.path:
            sys.path.remove(d)
        sys.path.insert(0, d)
    _guard(rec)
    import aq_lib
    aq_lib.PROJECT, aq_lib.WORK = str(project), str(work)
    import aq_import
    aq_import.STAMPS = str(rec.tmp / "imported.json")              # never the real record: a stand-in import must not mark a file as brought
    aq_import.run = lambda sc: rec.imports.append(sorted([*sc.get("meshes", {}), *sc.get("textures", {})]))
    return importlib.import_module(module)


def _names(text):
    return {q.split()[-1] for q in text.split(",") if q.strip() and q.split()[0] != "SamplerState"}


def _table_of(code: str, tables: dict, project) -> str | None:
    """The table whose own shader file this code was made from: most of that file's longer lines are in it (tokens aside)."""
    best, most = None, .8
    for k, t in tables.items():
        f = Path(project) / "Shaders" / f"{t[0][-1]}.hlsl"
        lines = [x.strip() for x in f.read_text(encoding="utf-8").splitlines() if "@" not in x and len(x.strip()) >= 24] if f.is_file() else []
        share = sum(x in code for x in lines) / len(lines) if lines else 0
        if share > most:
            best, most = k, share
    return best


def report(rec: Record, tables: dict | None = None, project=PROJECT) -> int:
    """Print each Custom node and every fault; the number of faults."""
    faults = list(rec.bad)
    for n in rec.customs():
        name = n.p.get("description")
        ins = {i.p["input_name"] for i in n.p.get("inputs") or []}
        outs = set(_outs(n)[2:])
        line = f"  node {name!r}: {len(ins)} inputs, {len(outs)} more outputs"
        if loose := ins - rec.wired.get(id(n), set()):
            faults.append(f"{name!r}: inputs with no wire: {sorted(loose)}")
        if left := sorted(set(re.findall(r"@\w*@?", n.p.get("code") or ""))):
            faults.append(f"{name!r}: unfilled in its code: {left}")
        if tables:
            if k := _table_of(n.p.get("code") or "", tables, project):
                line += f" = {k}"
                want_in, want_out = _names(tables[k][1]), _names(tables[k][2])
                if ins != want_in:
                    faults.append(f"{name!r} is {k}: only the node has {sorted(ins - want_in)}, only the shader's table has {sorted(want_in - ins)}")
                if outs != want_out:
                    faults.append(f"{name!r} is {k}: it writes {sorted(outs)}, the shader's table says {sorted(want_out)}")
            elif len(n.p.get("code") or "") > 200:
                line += " (in no table)"
        print(line)
    faults += [f"logged: {l}" for l in rec.logs if "FAILED" in l]
    for r in rec.imports:
        print("  import asked for:", ", ".join(r) or "nothing")
    for f in faults:
        print("  FAULT", f)
    return len(faults)


def _set(u, text):
    path, value = text.split("=", 1)
    *way, last = path.split(".")
    at = u
    for k in way:
        at = getattr(at, k)
    try:
        value = ast.literal_eval(value)
    except (ValueError, SyntaxError):
        pass
    setattr(at, last, value)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module", help="the scene's script, as aq_bigtank")
    ap.add_argument("calls", nargs="*", help="see above")
    ap.add_argument("--nodes", nargs="*", default=[], metavar="MODULE[:NAME]")
    ap.add_argument("--set", action="append", default=[], metavar="PATH=VALUE")
    ap.add_argument("--work", help="the folder the script reads the scene's exported files from, as Unreal's: default <workspace>/unreal")
    ap.add_argument("--python", default=str(PYTHON), help="where the script is, when it is not in the repo's aquarium/unreal/Python")
    ap.add_argument("--project", default=str(PROJECT), help="the folder that holds Shaders/")
    a = ap.parse_args()
    u, rec = stand_in(a.python)
    for s in a.set:
        _set(u, s)
    tables = {}
    for t in a.nodes:
        mod, _, name = t.partition(":")
        tables.update(getattr(importlib.import_module(mod), name or "NODES"))
    wrong = 0
    try:
        m = load(a.module, rec, Path(a.work) if a.work else None, a.python, a.project)
    except Exception:
        traceback.print_exc()
        raise SystemExit(f"{a.module} does not load")
    world = u.get_editor_subsystem.return_value.get_editor_world.return_value
    for call in a.calls:
        if call.startswith("open="):
            world.get_path_name.return_value = call[5:]
            print("open now:", call[5:])
            continue
        must_raise, text = call.startswith("!"), call.lstrip("!")
        try:
            eval(text, {**vars(m), "TMP": str(rec.tmp)})
            print(("RAN, and should have refused: " if must_raise else "ran: ") + text)
            wrong += must_raise
        except Exception as e:
            if must_raise:
                print(f"refused, as it should: {text}: {e}")
            else:
                traceback.print_exc()
                print("DID NOT RUN:", text)
                wrong += 1
    wrong += report(rec, tables, a.project)
    print("dry run:", "clean" if not wrong else f"{wrong} wrong", f"({len(rec.customs())} Custom nodes, {len(rec.links)} wires)")
    raise SystemExit(1 if wrong else 0)


if __name__ == "__main__":
    main()
