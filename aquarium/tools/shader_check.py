"""Do the animals' materials hold together, and do their shaders compile in the shape the engine gives a Custom node? Microsoft's compiler, from
the Windows SDK; no Unreal, no graphics card.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.shader_check [fish moray treeworm watchman anemone]

Runs aq_materials' own functions on a graph that only keeps count of how wide each value is, and compiles every Custom node they make.
"""
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "aquarium" / "unreal" / "Python"))
sys.modules["unreal"] = MagicMock()
import aq_materials as M  # noqa: E402

M.PROJECT = str(ROOT / "aquarium" / "unreal")
SEA = (ROOT / "aquarium/unreal/Plugins/SMAquarium/Shaders/Private/SMSeaSample.ush").read_text().replace("#pragma once", "")
ENGINE = """#define PI 3.14159265358979
#define MaterialFloat float
#define MaterialFloat2 float2
#define MaterialFloat3 float3
#define MaterialFloat4 float4
float Square(float x) { return x * x; }
float4 ProcessMaterialColorTextureLookup(float4 c) { return c; }
float4 ProcessMaterialLinearColorTextureLookup(float4 c) { return c; }
float3 UnpackNormalMap(float4 c) { return float3(c.xy * 2 - 1, sqrt(saturate(1 - dot(c.xy * 2 - 1, c.xy * 2 - 1)))); }
struct FP { float3x3 TangentToWorld; float TwoSidedSign; }; static FP Parameters;
struct FV { float3 ViewForward; float NearPlane; }; static FV ResolvedView;
"""
WIDE = {"LocalPosition": 3, "WorldPosition": 3, "CameraPositionWS": 3, "VertexColor": 3, "TextureCoordinate": 2, "PerInstanceCustomData": 1, "PerInstanceRandom": 1,
        "Time": 1, "Constant3Vector": 3, "Transform": 3, "ScalarParameter": 1, "VectorParameter": 4, "CollectionParameter": 4}
nodes: list = []


class Node:
    def __init__(self, cls, props):
        self.cls, self.props, self.inputs, self.outs = cls, props, {}, {}
        self.wide = WIDE.get(cls, 0)

    def set_editor_property(self, name, value):
        self.props[name] = value

    def width(self, out=""):
        if self.cls in ("TextureObjectParameter",):
            return "Texture2DArray" if str(self.props.get("parameter_name", "")).startswith("Sea") else "Texture2D"
        if self.cls == "AppendVector":
            return self.inputs["A"] + self.inputs["B"]
        if self.cls == "PreviousFrameSwitch":
            assert self.inputs["Current Frame"] == self.inputs["Previous Frame"], "this frame's and the last one's differ in width"
            return self.inputs["Current Frame"]
        if self.cls == "VertexInterpolator":
            return self.inputs[""]
        if self.cls == "VertexColor" and out == "A":
            return 1
        return self.outs[out] if out in self.outs else self.wide


class Checked(M.Aq):
    def __init__(self, name, **props):
        self.name, self.m, self.n, self.shared = name, MagicMock(), 0, {}

    def node(self, cls, **props):
        self.n += 1
        return Node(cls, props)

    def wire(self, a, out, b, inp):
        a, out = a if isinstance(a, tuple) else (a, out)
        b.inputs[inp] = a.width(out)
        assert b.inputs[inp], f"{self.name}: nothing comes out of {a.cls} at {out!r}"

    def custom(self, name, code, inputs, ret=3, outs=()):
        c = Node("Custom", {})
        c.wide, c.outs = ret, {"return": ret, **dict(outs)}
        for n, src in inputs.items():
            self.wire(*(src if isinstance(src, tuple) else (src, "")), c, n)
        nodes.append((self.name, name, code, dict(c.inputs), ret, outs))
        return c

    def to(self, e, out, prop):
        e, out = e if isinstance(e, tuple) else (e, out)
        assert e.width(out) in (1, 3), f"{self.name}: {prop} is given {e.width(out)} numbers"

    def done(self):
        return self.m


def compile_node(folder: Path, dxc: str, k: int, node) -> bool:
    material, name, code, ins, ret, outs = node
    kind = lambda w: w if isinstance(w, str) else "float" + ("" if w == 1 else str(w))      # noqa: E731
    head, args, decl, sig = [], [], "", []
    for i, (n, w) in enumerate(ins.items()):
        head.append(f"{kind(w)} {n}")
        if isinstance(w, str):
            head.append(f"SamplerState {n}Sampler")
            decl += f"{kind(w)} g{n}; SamplerState g{n}Sampler;\n"
            args += [f"g{n}", f"g{n}Sampler"]
        else:
            sig.append(f"{kind(w)} i{n} : A{i}")
            args.append("i" + n)
    head += [f"inout {kind(w)} {n}" for n, w in outs]
    total = " + ".join(["dot(r, r)" if ret > 1 else "r", *(f"dot(o{n}, o{n})" if w > 1 else f"o{n}" for n, w in outs)])
    text = (ENGINE + SEA + decl + f"{kind(ret)} Node({', '.join(head)})\n{{\n{code}\n}}\n" + f"float4 main({', '.join(sig)}) : SV_Target\n{{\n"
            + "".join(f"{kind(w)} o{n} = 0;\n" for n, w in outs) + f"{kind(ret)} r = Node({', '.join(args + ['o' + n for n, _ in outs])});\nreturn {total};\n}}\n")
    f = folder / f"n{k}.hlsl"
    f.write_text(text)
    win = lambda p: subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True).stdout.strip()      # noqa: E731
    p = subprocess.run([dxc, "-T", "ps_6_6", "-E", "main", "-HV", "2021", "-Fo", win(folder) + f"\\n{k}.dxil", win(f)], capture_output=True, text=True, errors="replace")
    print(f"  {material:10s} {name:18s} {'compiles' if p.returncode == 0 else 'DOES NOT COMPILE'} {(p.stdout + p.stderr).strip()[:2500]}", flush=True)
    return p.returncode == 0


def main() -> None:
    M.Aq = Checked
    look = {**M.LOOK, "SURFACE_M": 2.0}
    make = {"fish": lambda: M.fish(look), "moray": lambda: M.aq_moray.moray(M.Aq, look), "treeworm": lambda: M.aq_treeworm.worm(M.Aq, look),
            "watchman": lambda: M.aq_watchman.watchman(M.Aq, look), "anemone": lambda: M.aq_anemone.anemone(M.Aq, look)}
    for n in sys.argv[1:] or make:
        make[n]()
    dxc = str(sorted(Path("/mnt/c/Program Files (x86)/Windows Kits/10/bin").glob("*/x64/dxc.exe"))[-1])
    with tempfile.TemporaryDirectory() as d:
        ok = [compile_node(Path(d), dxc, k, n) for k, n in enumerate(nodes)]
    print(f"{sum(ok)} of {len(ok)} nodes compile")
    sys.exit(not all(ok))


if __name__ == "__main__":
    main()
