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

    $DRY aq_kelp "bring()" "materials()" "level('south-screen', 'first')" "still(TMP)" "live()" "leave()" --compile

--compile: every Custom node that the calls made, inside a function of the shape the engine gives it, through Microsoft's HLSL compiler: as a pixel shader,
or, where it feeds the material's movement or a vertex interpolator, as a vertex shader. No table: the width of each input is followed back through the graph.
A node whose width cannot be followed is listed as NOT CHECKED. The engine's own words stand in (ENGINE below), so a word that is missing there is a fault of
that list: add it. A scene on aq_scene.py reads its scene file from the repo and its other files from the workspace, and the file-copying list of
scene_still.py is compared with the shaders that were really read.

With no `open=` the stand-in follows the script: the level it loads or makes is open from then on. `open=PATH` holds it at PATH until the end.

From Python, for a check with more of its own: `u, rec = unreal_dry.stand_in(); m = unreal_dry.load("aq_kelp", rec)`, then call m's
functions and read rec.nodes, rec.bad, rec.logs; `unreal_dry.report(rec)` prints the faults and counts them.

Not here: whether HLSL compiles unless --compile is given, whether Unreal has an asset or accepts a property, what
anything looks like. The stand-in says yes to everything it is not told about. A clean dry run is not a build.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import importlib
import io
import json
import os
import re
import subprocess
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
        self.pins, self.assets, self.shaders, self.held = [], {}, set(), False          # what feeds a material's pins; assets by path; shader files read; open= given
        self.made = set()                                                                # material instances made in this run
        self.numbers = {}                                                                # a collection's parameters: name -> 1 or 4 floats
        self.tmp = Path(tempfile.mkdtemp(prefix="unreal-dry-"))

    def customs(self):
        return [n for n in self.nodes if n.cls == "Custom"]


def _outs(n):
    """The names a wire may leave it by. "return" is there only beside other outputs: alone the engine calls it "" and refuses the word."""
    more = [o.p["output_name"] for o in n.p.get("additional_outputs") or []]
    return ["", "return", *more] if more else [""]


def _node(rec, material, cls):
    n = _Bag(cls if isinstance(cls, str) else "other", rec)
    n.material = material
    return n


def _asset(rec, path):
    """One stand-in an asset, which keeps what it is told: a material its furthest movement, a mesh what it wears."""
    path = str(path)
    if path not in rec.assets:
        a, told, name = MagicMock(name=path), {}, path.rsplit("/", 1)[-1]
        a.set_editor_property.side_effect = told.__setitem__
        a.get_editor_property.side_effect = lambda k: told[k] if k in told else MagicMock(name=k)
        a.get_path_name.return_value, a.get_name.return_value = f"{path}.{name}", name
        a.get_base_material.return_value = a
        worn = {}
        a.set_material.side_effect = worn.__setitem__
        a.get_material.side_effect = lambda i: worn.get(i, a)
        rec.assets[path] = a
    return rec.assets[path]


def stand_in(python=PYTHON, opened="") -> tuple[MagicMock, Record]:
    """Put the stand-in where `import unreal` finds it. `opened`: the path of the level that is open."""
    rec = Record()
    u = _Unreal(name="unreal")
    u.CustomInput = u.CustomOutput = _Bag

    def parameter(wide):
        class Parameter(_Bag):
            def set_editor_property(self, k, v):
                super().set_editor_property(k, v)
                if k == "parameter_name":
                    rec.numbers[str(v)] = wide
        return Parameter
    u.CollectionScalarParameter, u.CollectionVectorParameter = parameter(1), parameter(4)
    u.log = u.log_warning = u.log_error = lambda s: rec.logs.append(str(s))
    mel = u.MaterialEditingLibrary
    mel.create_material_expression.side_effect = lambda m, cls, x, y: _node(rec, m, cls)

    def connect(a, out, b, inp):
        if getattr(a, "cls", None) == "Custom" and out not in _outs(a):
            rec.bad.append(f"a wire leaves {a.p.get('description')!r} by {out!r}: it has {_outs(a)}")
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
            rec.bad.append(f"the material's output is fed from {a.p.get('description')!r} by {out!r}: it has {_outs(a)}")
        rec.pins.append((a, out, str(prop).rsplit("MP_", 1)[-1].split("'")[0]))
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
    world = editor.get_editor_world.return_value
    world.get_path_name.return_value = opened

    def goes(path):
        if not rec.held:
            world.get_path_name.return_value = f"{path}.{str(path).rsplit('/', 1)[-1]}"
        return True
    editor.load_level.side_effect = editor.new_level.side_effect = goes
    editor.get_num_uv_channels.return_value = 8
    editor.set_lod_from_static_mesh.side_effect = lambda mesh, level, *a: level
    eal = u.EditorAssetLibrary
    eal.load_asset.side_effect = lambda path: _asset(rec, path)

    def there(path):                                                # yes to everything, but for a mesh's other looks once something has been imported: those are known;
        path = str(path)                                            # and for the M_X of an MI_X made in this run
        if "/M_" in path and path not in rec.made and path.replace("/M_", "/MI_") in rec.made:
            return False
        return not (re.search(r"/SM_\w+_v\d$", path) and rec.imports) or any(path.rsplit("/", 1)[-1] in r for r in rec.imports)
    eal.does_asset_exist.side_effect = there
    u.AssetToolsHelpers.get_asset_tools.return_value.create_asset.side_effect = lambda name, folder, cls, factory: _asset(rec, f"{folder}/{name}")

    def parent(mi, of):
        rec.made.add(mi.get_path_name().split(".")[0])
        mi.get_base_material.return_value = of.get_base_material()
    mel.set_material_instance_parent.side_effect = parent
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
        elif isinstance(file, (str, os.PathLike)) and str(file).endswith(".hlsl"):
            rec.shaders.add(Path(file).name)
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
    if "aq_scene" in _imports(module, python):
        import aq_scene
        from aquarium.tools import scene_glb

        def read(view, file):
            if file == "view.json":
                return scene_glb.view_doc(view)
            p = Path(work).parent / "assets" / view / file
            if not p.is_file():
                raise RuntimeError(f"no {p}")
            return json.loads(p.read_text(encoding="utf-8"))
        aq_scene.FROM_HERE = read
    return importlib.import_module(module)


def _imports(module: str, python=PYTHON) -> list[str]:
    """The aq_* modules that a script imports, theirs too, each after those it needs; the script itself last."""
    out: list[str] = []

    def visit(name, way):
        f = next((d for d in (Path(python) / f"{name}.py", PYTHON / f"{name}.py") if d.is_file()), None)
        if f is None or name in out or name in way:
            return
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            for m in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []):
                if m.startswith("aq_"):
                    visit(m, (*way, name))
        out.append(name)
    visit(module, ())
    return out


# ---------------------------------------------------------------- --compile: each Custom node through dxc

# What the engine supplies to a material's code, as far as our shaders use it (names and shapes: the installed engine's MaterialTemplate.ush and Common.ush)
ENGINE = """#define PI 3.14159265358979
#define MaterialFloat float
#define MaterialFloat2 float2
#define MaterialFloat3 float3
#define MaterialFloat4 float4
#define MaterialFloat3x3 float3x3
struct VIEWS { float4x4 TranslatedWorldToClip, ViewToClip, ClipToView; float4 ScreenPositionScaleBias, BufferBilinearUVMinMax, ViewSizeAndInvSize, ViewRectMin;
	float3 TranslatedWorldCameraOrigin, ViewForward, ViewRight, ViewUp; float NearPlane, GameTime, RealTime, PrevFrameGameTime, DeltaTime; uint StateFrameIndexMod8, StateFrameIndex, FrameNumber; };
cbuffer Views { VIEWS ResolvedView; VIEWS View; };
struct PARAMS { float3x3 TangentToWorld; float3 WorldNormal, CameraVector; float4 SvPosition, ScreenPosition, VertexColor; float TwoSidedSign; };
static PARAMS Parameters;
Texture2D gDepth; Texture2D gSceneColour; SamplerState gSceneSampler;
float Square(float x) { return x * x; }
float2 Square(float2 x) { return x * x; }
float3 Square(float3 x) { return x * x; }
float Pow2(float x) { return x * x; }
float Pow4(float x) { return x * x * x * x; }
float Pow5(float x) { return x * x * x * x * x; }
float Luminance(float3 c) { return dot(c, float3(0.3, 0.59, 0.11)); }
float4 ProcessMaterialColorTextureLookup(float4 c) { return c; }
float4 ProcessMaterialLinearColorTextureLookup(float4 c) { return c; }
float4 UnpackNormalMap(float4 t) { float2 n = t.xy * 2 - 1; return float4(n, sqrt(saturate(1 - dot(n, n))), 1); }
float CalcSceneDepth(float2 uv) { return gDepth.SampleLevel(gSceneSampler, uv, 0).r; }
float3 DecodeSceneColorForMaterialNode(float2 uv) { return gSceneColour.SampleLevel(gSceneSampler, uv, 0).rgb; }
"""
# how many floats leave a node; {"": n, output: n}. AppendVector, PreviousFrameSwitch, VertexInterpolator, Custom and plain sums are worked out
_RGB = {"": 3, "RGB": 3, "RGBA": 4, "R": 1, "G": 1, "B": 1, "A": 1}
WIDE = {"VertexColor": _RGB, "VectorParameter": _RGB, "TextureSample": _RGB, "TextureSampleParameter2D": _RGB, "SceneColor": _RGB, "Constant3Vector": _RGB, "Constant4Vector": {**_RGB, "": 4},
        **dict.fromkeys(("LocalPosition", "WorldPosition", "CameraPositionWS", "VertexNormalWS", "PixelNormalWS", "VertexTangentWS", "CameraVectorWS", "ReflectionVectorWS",
                         "ActorPositionWS", "ObjectPositionWS", "ObjectOrientation", "Transform", "TransformPosition", "PreSkinnedPosition", "PreSkinnedNormal"), {"": 3}),
        **dict.fromkeys(("TextureCoordinate", "Constant2Vector", "ScreenPosition", "Panner"), {"": 2}),
        **dict.fromkeys(("PerInstanceCustomData", "PerInstanceRandom", "Time", "DeltaTime", "Constant", "ScalarParameter", "SceneDepth", "PixelDepth", "TwoSidedSign", "ObjectRadius",
                         "Fresnel", "DotProduct", "Distance", "Length"), {"": 1})}
SAME = ("Add", "Subtract", "Multiply", "Divide", "Max", "Min", "Power", "LinearInterpolate", "Clamp", "Saturate", "OneMinus", "Abs", "Frac", "Floor", "Sine", "Cosine", "SquareRoot",
        "Normalize", "Reroute", "If")


class _Unknown(Exception):
    pass


class Shapes:
    """How wide each value of the recorded graphs is, and which nodes work for vertices."""

    def __init__(self, rec: Record):
        import aq_lib
        self.rec, self.into = rec, {}
        self.kinds = {id(v): k for k, v in aq_lib.Graph.FLOAT.items()}
        for a, out, b, inp in rec.links:
            self.into.setdefault(id(b), {})[inp] = (a, out)
        self.vertex, todo = set(), [a for a, _, pin in rec.pins if pin == "WORLD_POSITION_OFFSET"]
        todo += [a for a, _, b, _ in rec.links if b.cls == "VertexInterpolator"]
        while todo:
            n = todo.pop()
            if id(n) not in self.vertex:
                self.vertex.add(id(n))
                todo += [a for a, _ in self.into.get(id(n), {}).values()]

    def of(self, n, out="", way=()):
        if n in way:
            raise _Unknown("a wire goes round in a circle")
        ins, on = self.into.get(id(n), {}), (*way, n)
        if n.cls == "Custom":
            if out in ("", "return"):
                return self.kinds[id(n.p["output_type"])]
            return next(self.kinds[id(o.p["output_type"])] for o in n.p["additional_outputs"] if o.p["output_name"] == out)
        if n.cls in ("TextureObjectParameter", "TextureObject"):
            return "Texture2DArray" if str(n.p.get("parameter_name", "")).startswith("Sea") else "Texture2D"
        if n.cls == "CollectionParameter":
            if (name := str(n.p.get("parameter_name"))) not in self.rec.numbers:
                raise _Unknown(f"the collection's {name!r}: call what makes the collection in the same run")
            return self.rec.numbers[name]
        if n.cls == "AppendVector":
            return sum(self.of(*ins[k], on) for k in "AB")
        if n.cls == "ComponentMask":
            return sum(bool(n.p.get(c)) for c in "rgba")
        if n.cls == "PreviousFrameSwitch":
            a, b = (self.of(*ins[k], on) for k in ("Current Frame", "Previous Frame"))
            if a != b:
                self.rec.bad.append(f"a value has {a} numbers this frame and {b} the frame before")
            return a
        if n.cls in ("VertexInterpolator", *SAME):
            if not ins:
                raise _Unknown(f"nothing enters a {n.cls}")
            return max(self.of(a, o, on) for a, o in ins.values())
        if n.cls in WIDE and out in WIDE[n.cls]:
            return WIDE[n.cls][out]
        raise _Unknown(f"a {n.cls}'s output {out!r}")


def _node_text(n, shapes: Shapes, project) -> str:
    """A whole shader around one Custom node."""
    kind = lambda w: w if isinstance(w, str) else "float" + ("" if w == 1 else str(w))      # noqa: E731
    vertex, ins = id(n) in shapes.vertex, shapes.into.get(id(n), {})
    names = [i.p["input_name"] for i in n.p.get("inputs") or []]
    wide = {q: shapes.of(*ins[q], (n,)) for q in names}
    outs = [(o.p["output_name"], shapes.of(n, o.p["output_name"])) for o in n.p.get("additional_outputs") or []]
    ret, head, args, decl, sig = shapes.of(n), [], [], "", []
    for i, (q, w) in enumerate(wide.items()):
        head.append(f"{kind(w)} {q}")
        if isinstance(w, str):
            head.append(f"SamplerState {q}Sampler")
            decl += f"{kind(w)} g{q}; SamplerState g{q}Sampler;\n"
            args += [f"g{q}", f"g{q}Sampler"]
        else:
            sig.append(f"{kind(w)} i{q} : A{i}")
            args.append("i" + q)
    head += [f"inout {kind(w)} {q}" for q, w in outs]
    extra = "".join((Path(project) / "Plugins" / f.split("/")[2] / "Shaders" / "/".join(f.split("/")[3:])).read_text(encoding="utf-8").replace("#pragma once", "") + "\n"
                    for f in n.p.get("include_file_paths") or [] if f.startswith("/Plugin/"))
    total = " + ".join(["dot(r, r)" if ret > 1 else "r", *(f"dot(o{q}, o{q})" if w > 1 else f"o{q}" for q, w in outs)])
    body = n.p.get("code") or ""
    if "return" not in re.sub(r"//.*|/\*[\s\S]*?\*/", "", body):
        body = f"return {body};"                                    # the engine does the same with a bare expression
    engine = ENGINE.replace("float4 SvPosition, ScreenPosition, VertexColor; float TwoSidedSign;", "float4 VertexColor;") if vertex else ENGINE      # what a vertex has
    return (engine + extra + decl + f"{kind(ret)} Node({', '.join(head)})\n{{\n#line 1 \"{re.sub(r'[^A-Za-z0-9 _-]', '', str(n.p.get('description')))}\"\n{body}\n}}\n"
            + f"float4 main({', '.join(sig)}) : {'SV_Position' if vertex else 'SV_Target'}\n{{\n" + "".join(f"{kind(w)} o{q} = 0;\n" for q, w in outs)
            + f"{kind(ret)} r = Node({', '.join(args + ['o' + q for q, _ in outs])});\nreturn {total};\n}}\n")


def compile_nodes(rec: Record, project=PROJECT) -> int:
    """Every Custom node through dxc; how many do not compile."""
    dxc = str(sorted(Path("/mnt/c/Program Files (x86)/Windows Kits/10/bin").glob("*/x64/dxc.exe"))[-1])
    here = subprocess.run(["wslpath", "-w", str(rec.tmp)], capture_output=True, text=True, check=True).stdout.strip()
    shapes, wrong, done, unknown = Shapes(rec), 0, {}, 0
    before = len(rec.bad)
    for a, out, pin in rec.pins:
        try:
            if getattr(a, "cls", None) and shapes.of(a, out) not in (1, 3):
                rec.bad.append(f"{pin} is given {shapes.of(a, out)} numbers by {a.p.get('description') or a.cls!r}")
        except (_Unknown, KeyError, StopIteration):
            pass
    for f in rec.bad[before:]:
        print("  FAULT", f)
        wrong += 1
    for n in rec.customs():
        who = f"{n.material.get_name() if isinstance(n.material.get_name(), str) else '?':28s} {n.p.get('description')!s:24s}"
        try:
            text = _node_text(n, shapes, project)
        except (_Unknown, KeyError, StopIteration) as e:
            print(f"  {who} NOT CHECKED: {e if isinstance(e, _Unknown) else 'an input has no wire'}")
            unknown += 1
            continue
        stage = "vs_6_6" if id(n) in shapes.vertex else "ps_6_6"
        if (stage, text) not in done:
            k = len(done)
            (rec.tmp / f"n{k}.hlsl").write_text(text)
            try:
                p = subprocess.run([dxc, "-T", stage, "-E", "main", "-HV", "2021", "-Fo", f"{here}\\n{k}.dxil", f"{here}\\n{k}.hlsl"], capture_output=True, text=True, errors="replace",
                                   timeout=120, stdin=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                sys.exit(f"NOTHING PROVED: Windows did not start its compiler within two minutes ({k} of the nodes were done). It happens while the machine is full: run it again")
            done[stage, text] = p.returncode, (p.stdout + p.stderr).strip()
            print(f"  {who} {stage[:2]} {'compiles' if p.returncode == 0 else 'DOES NOT COMPILE'}" + (f"\n{done[stage, text][1][:2500]}" if done[stage, text][1] else ""), flush=True)
        wrong += done[stage, text][0] != 0
    print(f"  {len(rec.customs())} Custom nodes, {len(done)} different, {wrong} wrong, {unknown} not checked")
    return wrong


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
        if arrays := re.findall(r"\bconst\s+\w+\s+(\w+)\s*\[\w*\]\s*=", re.sub(r"//.*", "", n.p.get("code") or "")):
            faults.append(f"{name!r}: the constant array {', '.join(arrays)} is all zeros in a Custom node (seen in the engine, 24 Dec): write it out")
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
    ap.add_argument("--compile", action="store_true", help="every Custom node through Microsoft's HLSL compiler")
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
            world.get_path_name.return_value, rec.held = call[5:], True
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
    if a.compile:
        wrong += compile_nodes(rec, a.project)
    if "aq_scene" in sys.modules and rec.shaders:
        from aquarium.tools import scene_still
        if left := sorted(rec.shaders - {f.name for f in scene_still.shaders_of(a.module, a.python)}):
            print("  read, and scene_still would not copy them (another scene's or the reef's own; else name them with --shaders):", ", ".join(left))
    print("dry run:", "clean" if not wrong else f"{wrong} wrong", f"({len(rec.customs())} Custom nodes, {len(rec.links)} wires)")
    raise SystemExit(1 if wrong else 0)


if __name__ == "__main__":
    main()
