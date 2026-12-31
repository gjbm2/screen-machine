"""A shader's own text run on numpy arrays, to lay it beside the Python it was written from. No Unreal, no graphics card: the HLSL of a Custom node is
compiled here as C++ in single precision, with HLSL's words standing in (vectors with every swizzle, the intrinsics, textures).

    from aquarium.tools.shader_run import compiled, far, turned, text
    code = text("fins_move", BEND=1.3)                                          # Shaders/fins_move.hlsl with @BEND@ filled in, as aq_scene's S.code does
    f = compiled(code, inputs={"LP": 3, "Phase": 1}, outputs={"Turn": 1})       # the node's inputs and extra outputs, with their widths
    got = f(LP=points, Phase=0.25)                                              # {"return": n x 3, "Turn": n x 1}; one number, or one row, stands for all points
    far(got["return"], from_python)                                             # {"typical": ..., "worst": ...}, in the units given
    turned(got["Nrm"], normals)                                                 # the same in degrees, between directions

    f = compiled(code, {...}, {...}, textures=["MapTex"], words={"ResolvedView.ViewForward": (1, 0, 0)}, before=open(ush).read())
    f(..., MapTex=image)                                                        # h x w (x 1 to 4) floats, bilinear, repeating; MapTex=(image, "clamp")

ret: how wide the node's own answer is (3). words: what the engine would supply, as a number or a tuple. before: text that stands outside the node (an include).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.shader_run            # the self-test

What counts as close, and which poses to try, is the scene's own. Not here: ddx, ddy and fwidth are 0; a swizzle of a plain number (x.xxx) and
`c ? a.xy : b.yx` are HLSL only, and stop the C++ compiler with a message that names the line. That a shader runs here does not say that it compiles for the card:
unreal_dry.py --compile does.
"""
from __future__ import annotations

import ctypes
import hashlib
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

SHADERS = Path(__file__).resolve().parents[1] / "unreal" / "Shaders"
FOLDER = Path(tempfile.gettempdir()) / "aquarium-shader-run"
_ONE = {"sin": "sinf", "cos": "cosf", "tan": "tanf", "asin": "asinf", "acos": "acosf", "atan": "atanf", "sinh": "sinhf", "cosh": "coshf", "tanh": "tanhf", "exp": "expf",
        "exp2": "exp2f", "log": "logf", "log2": "log2f", "sqrt": "sqrtf", "floor": "floorf", "ceil": "ceilf", "round": "rintf", "trunc": "truncf", "abs": "fabsf"}
_TWO = {"min": "fminf", "max": "fmaxf", "atan2": "atan2f", "fmod": "fmodf", "pow": "powf"}
_OWN = """
static float saturate(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }
static float frac(float a) { return a - ::floorf(a); }
static float sign(float a) { return a > 0 ? 1 : a < 0 ? -1 : 0; }
static float rcp(float a) { return 1 / a; }
static float rsqrt(float a) { return 1 / ::sqrtf(a); }
static float radians(float a) { return a * 0.017453292519943295f; }
static float degrees(float a) { return a * 57.29577951308232f; }
static float ddx(float) { return 0; }
static float ddy(float) { return 0; }
static float fwidth(float) { return 0; }
static float step(float e, float x) { return x >= e ? 1 : 0; }
static float lerp(float a, float b, float t) { return a + (b - a) * t; }
static float clamp(float a, float lo, float hi) { return ::fminf(::fmaxf(a, lo), hi); }
static float mad(float a, float b, float c) { return a * b + c; }
static float smoothstep(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3 - 2 * t); }
static void sincos(float a, float &s, float &c) { s = ::sinf(a); c = ::cosf(a); }
"""


def text(*files: str, **numbers) -> str:
    """Shader files joined with @NAME@ filled in: what aq_scene's S.code() makes."""
    def number(v):
        if isinstance(v, str):
            return v
        if isinstance(v, (tuple, list)):
            return ", ".join(number(x) for x in v)
        s = "%.8g" % v
        return s if isinstance(v, int) or "." in s or "e" in s else s + ".0"
    s = "\n".join((SHADERS / f"{n}.hlsl").read_text(encoding="utf-8") for n in files)
    for k, v in numbers.items():
        s = s.replace(f"@{k}@", number(v))
    if left := sorted(set(re.findall(r"@\w*@?", s))):
        raise ValueError(f"{files}: not filled in: {left}")
    return s


def _vectors(code: str) -> str:
    """float2, float3 and float4 with the swizzles that this code uses, and every intrinsic on them."""
    used = set(re.findall(r"\.([xyzw]{2,4}|[rgba]{2,4})\b", code))
    out = ["template <class V, int N, int... I> struct Sw {", "    float d[N];",
           "    operator V() const { return V(d[I]...); }",
           "    void put(const V &o) { int at[] = {I...}; V t = o; for (int k = 0; k < int(sizeof...(I)); k++) d[at[k]] = t[k]; }",
           "    Sw &operator=(const V &o) { put(o); return *this; }", "    Sw &operator=(const Sw &o) { put(V(o)); return *this; }"]
    out += [f"    Sw &operator{o}=(const V &b) {{ put(V(*this) {o} b); return *this; }}" for o in "+-*/"] + ["};"]
    out += ["struct float2; struct float3; struct float4;"]
    names = ("xyzw", "rgba")
    for n in (2, 3, 4):
        t = f"float{n}"
        sw = "".join(f" Sw<float{len(u)}, {n}, {', '.join(str(s.index(c)) for c in u)}> {u};" for s in names for u in sorted(used) if set(u) <= set(s[:n]))
        plain = " ".join(f"struct {{ float {', '.join(s[:n])}; }};" for s in names)
        arg, to = ", ".join(f"float a{i}" for i in range(n)), " ".join(f"d[{i}] = a{i};" for i in range(n))
        out += [f"struct {t} {{", f"    union {{ float d[{n}]; {plain}{sw} }};", f"    {t}() {{ for (float &q : d) q = 0; }}", f"    {t}(float a) {{ for (float &q : d) q = a; }}",
                f"    {t}({arg}) {{ {to} }}", f"    {t}(const {t} &o) {{ for (int i = 0; i < {n}; i++) d[i] = o.d[i]; }}",
                f"    {t} &operator=(const {t} &o) {{ for (int i = 0; i < {n}; i++) d[i] = o.d[i]; return *this; }}",
                "    float &operator[](int i) { return d[i]; } float operator[](int i) const { return d[i]; }"]
        if n > 2:
            out += [f"    {t}(const float{n - 1} &a, float b); {t}(float a, const float{n - 1} &b);"]
        if n == 3:
            out += ["    explicit float3(const float4 &a);"]
        if n == 4:
            out += ["    float4(const float2 &a, const float2 &b); float4(const float2 &a, float b, float c); float4(float a, const float2 &b, float c); float4(float a, float b, const float2 &c);"]
        out += [f"    {t} &operator{o}=(const {t} &b) {{ for (int i = 0; i < {n}; i++) d[i] {o}= b.d[i]; return *this; }}" for o in "+-*/"] + ["};"]
    out += ["inline float3::float3(const float2 &a, float b) : float3(a.d[0], a.d[1], b) {}", "inline float3::float3(float a, const float2 &b) : float3(a, b.d[0], b.d[1]) {}",
            "inline float3::float3(const float4 &a) : float3(a.d[0], a.d[1], a.d[2]) {}",
            "inline float4::float4(const float3 &a, float b) : float4(a.d[0], a.d[1], a.d[2], b) {}", "inline float4::float4(float a, const float3 &b) : float4(a, b.d[0], b.d[1], b.d[2]) {}",
            "inline float4::float4(const float2 &a, const float2 &b) : float4(a.d[0], a.d[1], b.d[0], b.d[1]) {}",
            "inline float4::float4(const float2 &a, float b, float c) : float4(a.d[0], a.d[1], b, c) {}",
            "inline float4::float4(float a, const float2 &b, float c) : float4(a, b.d[0], b.d[1], c) {}",
            "inline float4::float4(float a, float b, const float2 &c) : float4(a, b, c.d[0], c.d[1]) {}"]
    out += [f"static float {h}(float a) {{ return ::{c}(a); }}" for h, c in _ONE.items()] + [f"static float {h}(float a, float b) {{ return ::{c}(a, b); }}" for h, c in _TWO.items()]
    out.append(_OWN)
    ones = [*_ONE, "saturate", "frac", "sign", "rcp", "rsqrt", "radians", "degrees", "ddx", "ddy", "fwidth"]
    for n in (2, 3, 4):
        t = f"float{n}"
        each = lambda e: f"{t} r; for (int i = 0; i < {n}; i++) r.d[i] = {e}; return r;"      # noqa: E731, B023
        for o in "+-*/":
            out += [f"static {t} operator{o}(const {t} &a, const {t} &b) {{ {each(f'a.d[i] {o} b.d[i]')} }}", f"static {t} operator{o}(const {t} &a, float b) {{ {each(f'a.d[i] {o} b')} }}",
                    f"static {t} operator{o}(float a, const {t} &b) {{ {each(f'a {o} b.d[i]')} }}"]
        out += [f"static {t} operator-(const {t} &a) {{ {each('-a.d[i]')} }}", f"static float dot(const {t} &a, const {t} &b) {{ float s = 0; for (int i = 0; i < {n}; i++) s += a.d[i] * b.d[i]; return s; }}",
                f"static float length(const {t} &a) {{ return ::sqrtf(dot(a, a)); }}", f"static {t} normalize(const {t} &a) {{ return a / length(a); }}",
                f"static float distance(const {t} &a, const {t} &b) {{ return length(a - b); }}",
                f"static {t} reflect(const {t} &i, const {t} &n) {{ return i - n * (2 * dot(i, n)); }}",
                f"static {t} refract(const {t} &i, const {t} &n, float e) {{ float c = dot(i, n), k = 1 - e * e * (1 - c * c); return k < 0 ? {t}() : i * e - n * (e * c + ::sqrtf(k)); }}",
                f"static bool any(const {t} &a) {{ for (float q : a.d) if (q != 0) return true; return false; }}", f"static bool all(const {t} &a) {{ for (float q : a.d) if (q == 0) return false; return true; }}"]
        out += [f"static {t} {h}(const {t} &a) {{ {each(f'{h}(a.d[i])')} }}" for h in ones]
        out += [f"static {t} {h}(const {t} &a, const {t} &b) {{ {each(f'{h}(a.d[i], b.d[i])')} }}" for h in (*_TWO, "step")]
        out += [f"static {t} lerp(const {t} &a, const {t} &b, const {t} &c) {{ {each('lerp(a.d[i], b.d[i], c.d[i])')} }}", f"static {t} lerp(const {t} &a, const {t} &b, float c) {{ {each('lerp(a.d[i], b.d[i], c)')} }}",
                f"static {t} clamp(const {t} &a, const {t} &b, const {t} &c) {{ {each('clamp(a.d[i], b.d[i], c.d[i])')} }}",
                f"static {t} smoothstep(const {t} &a, const {t} &b, const {t} &c) {{ {each('smoothstep(a.d[i], b.d[i], c.d[i])')} }}"]
    out.append("static float3 cross(const float3 &a, const float3 &b) { return float3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }")
    for n in (2, 3, 4):
        m, t = f"float{n}x{n}", f"float{n}"
        out += [f"struct {m} {{ {t} r[{n}]; {m}() {{}} {m}({', '.join(f'const {t} &a{i}' for i in range(n))}) {{ {' '.join(f'r[{i}] = a{i};' for i in range(n))} }}",
                f"    {m}({', '.join(f'float a{i}{j}' for i in range(n) for j in range(n))}) {{ {' '.join(f'r[{i}].d[{j}] = a{i}{j};' for i in range(n) for j in range(n))} }}",
                f"    {t} &operator[](int i) {{ return r[i]; }} const {t} &operator[](int i) const {{ return r[i]; }} }};",
                f"static {t} mul(const {m} &M, const {t} &v) {{ {t} o; for (int i = 0; i < {n}; i++) o.d[i] = dot(M.r[i], v); return o; }}",
                f"static {t} mul(const {t} &v, const {m} &M) {{ {t} o; for (int i = 0; i < {n}; i++) o += M.r[i] * v.d[i]; return o; }}",
                f"static {m} mul(const {m} &A, const {m} &B) {{ {m} o; for (int i = 0; i < {n}; i++) o.r[i] = mul(A.r[i], B); return o; }}",
                f"static {m} transpose(const {m} &A) {{ {m} o; for (int i = 0; i < {n}; i++) for (int j = 0; j < {n}; j++) o.r[i].d[j] = A.r[j].d[i]; return o; }}"]
    return "\n".join(out)


_TEXTURES = """
typedef unsigned int uint;
struct int2 { int x, y; int2(int a = 0, int b = 0) : x(a), y(b) {} int2(const float2 &a) : x(int(a.x)), y(int(a.y)) {} };
struct int3 { int x, y, z; int3(int a = 0, int b = 0, int c = 0) : x(a), y(b), z(c) {} int3(const int2 &a, int c) : x(a.x), y(a.y), z(c) {} };
struct SamplerState {};
struct Texture2D {
    const float *d; int w, h, c, clamps;
    float4 at(int x, int y) const {
        if (clamps) { x = x < 0 ? 0 : x >= w ? w - 1 : x; y = y < 0 ? 0 : y >= h ? h - 1 : y; } else { x = ((x % w) + w) % w; y = ((y % h) + h) % h; }
        float4 o(0, 0, 0, 1); for (int i = 0; i < c; i++) o.d[i] = d[(y * w + x) * c + i]; return o;
    }
    float4 Sample(SamplerState, const float2 &uv) const {
        float x = uv.x * w - 0.5f, y = uv.y * h - 0.5f; int i = int(::floorf(x)), j = int(::floorf(y)); float a = x - i, b = y - j;
        return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b;
    }
    float4 SampleLevel(SamplerState s, const float2 &uv, float) const { return Sample(s, uv); }
    float4 SampleBias(SamplerState s, const float2 &uv, float) const { return Sample(s, uv); }
    float4 SampleGrad(SamplerState s, const float2 &uv, const float2 &, const float2 &) const { return Sample(s, uv); }
    float4 Load(const int3 &p) const { return at(p.x, p.y); }
    void GetDimensions(float &a, float &b) const { a = w; b = h; }
    void GetDimensions(uint &a, uint &b) const { a = w; b = h; }
};
#define PI 3.14159265358979f
#define MaterialFloat float
#define MaterialFloat2 float2
#define MaterialFloat3 float3
#define MaterialFloat4 float4
static float4 UnpackNormalMap(const float4 &t) { float a = t.x * 2 - 1, b = t.y * 2 - 1; return float4(a, b, ::sqrtf(saturate(1 - a * a - b * b)), 1); }
static float4 ProcessMaterialColorTextureLookup(const float4 &c) { return c; }
static float4 ProcessMaterialLinearColorTextureLookup(const float4 &c) { return c; }
"""


class _Tex(ctypes.Structure):
    _fields_ = [("d", ctypes.POINTER(ctypes.c_float)), ("w", ctypes.c_int), ("h", ctypes.c_int), ("c", ctypes.c_int), ("clamps", ctypes.c_int)]


def _plain(code: str) -> str:
    """The few things that C++ spells otherwise."""
    code = re.sub(r"\[(unroll|loop|branch|flatten|fastopt)(\([^)]*\))?\]", "", code)
    code = re.sub(r"\b(?:inout|out)\s+(\w+)\s+(\w+)", r"\1 &\2", code)
    code = re.sub(r"\bin\s+(?=(?:const\s+)?(?:float|half|int|uint|bool)\w*\s)", "", code)
    code = re.sub(r"\bhalf([234](?:x[234])?)?\b", lambda m: "float" + (m[1] or ""), code)
    return re.sub(r"\b(\d+\.\d*|\.\d+|\d+)[hH]\b", r"\1", code)


def compiled(code: str, inputs: dict[str, int], outputs: dict[str, int] | None = None, textures=(), ret: int = 3, words: dict | None = None, before: str = ""):
    """The body of a Custom node as a function of numpy arrays. See the top of this file."""
    outputs = dict(outputs or {})
    said = lambda v: str(float(v)) if np.ndim(v) == 0 else f"float{len(v)}({', '.join(str(float(x)) for x in v)})"      # noqa: E731
    for w, v in (words or {}).items():
        code, before = (re.sub(rf"\b{re.escape(w)}\b", said(v), t) for t in (code, before))
    code, before = _plain(code), _plain(before.replace("#pragma once", ""))
    if "return" not in re.sub(r"//.*|/\*[\s\S]*?\*/", "", code):
        code = f"return {code};"
    kind = lambda w: "float" if w == 1 else "float3x3" if w == 9 else f"float{w}"      # noqa: E731
    head = [f"{kind(w)} {n}" for n, w in inputs.items()] + [f"Texture2D {n}, SamplerState {n}Sampler" for n in textures] + [f"{kind(w)} &{n}" for n, w in outputs.items()]
    at, take = 0, []
    for n, w in inputs.items():
        take.append(f"{kind(w)}({', '.join(f'a[{at + i}]' for i in range(w))})")
        at += w
    take += [f"tex[{i}], SamplerState()" for i in range(len(textures))] + [f"o_{n}" for n in outputs]
    put, to = [f"for (int k = 0; k < {ret}; k++) b[k] = ((const float *)&r)[k];"], ret
    for n, w in outputs.items():
        put.append(f"for (int k = 0; k < {w}; k++) b[{to} + k] = ((const float *)&o_{n})[k];")
        to += w
    cpp = ("#include <cmath>\nnamespace hl {\n" + _vectors(code + before) + _TEXTURES + before + f"\nstatic {kind(ret)} node({', '.join(head)}) {{\n#line 1 \"the shader\"\n{code}\n}}\n}}\n"
           + f"using namespace hl;\nextern \"C\" void run(int n, const float *in, const hl::Texture2D *tex, float *out) {{\n  for (int i = 0; i < n; i++) {{ const float *a = in + {max(at, 1)} * i; float *b = out + {to} * i;\n"
           + "".join(f"    hl::{kind(w)} o_{n} = hl::{kind(w)}();\n" if w > 1 else f"    float o_{n} = 0;\n" for n, w in outputs.items())
           + f"    {'float' if ret == 1 else 'hl::' + kind(ret)} r = hl::node({', '.join(t if t.startswith(('tex', 'o_', 'float(')) else 'hl::' + t for t in take)});\n    {' '.join(put)}\n  }}\n}}\n").replace(", SamplerState()", ", hl::SamplerState()")
    FOLDER.mkdir(parents=True, exist_ok=True)
    so = FOLDER / f"{hashlib.sha1(cpp.encode()).hexdigest()[:16]}.so"
    if not so.is_file():
        src, part = so.with_suffix(".cpp"), so.with_suffix(".part")
        src.write_text(cpp)
        p = subprocess.run(["g++", "-std=c++17", "-O1", "-fsingle-precision-constant", "-ffp-contract=off", "-shared", "-fPIC", "-w", "-o", str(part), str(src)], capture_output=True, text=True)
        if p.returncode:
            errors = [e for e in p.stderr.splitlines() if "error" in e]
            raise ValueError("the shader does not compile as C++ (lines are the node's own):\n" + "\n".join(errors[:12]))
        part.replace(so)
    run = ctypes.CDLL(str(so)).run
    floats = ctypes.POINTER(ctypes.c_float)

    def call(**given):
        if odd := set(given) ^ {*inputs, *textures}:
            raise TypeError(f"the shader's inputs are {[*inputs, *textures]}; wrong or missing: {sorted(odd)}")
        got = {n: np.asarray(given[n], np.float32) for n in inputs}
        for n, w in inputs.items():
            a = got[n]
            got[n] = a.reshape(-1, 9) if w == 9 else a.reshape(-1, 1) if w == 1 else a.reshape(-1, w)
        n = max([len(a) for a in got.values()] or [1])
        X = np.concatenate([np.broadcast_to(a, (n, a.shape[1])) for a in got.values()] or [np.zeros((n, 1), np.float32)], 1).astype(np.float32)
        X, Y = np.ascontiguousarray(X), np.empty((n, to), np.float32)
        kept, tex = [], (_Tex * max(len(textures), 1))()
        for i, t in enumerate(textures):
            im, edge = given[t] if isinstance(given[t], tuple) else (given[t], "wrap")
            im = np.ascontiguousarray(np.atleast_3d(im), np.float32)
            kept.append(im)
            tex[i] = _Tex(im.ctypes.data_as(floats), im.shape[1], im.shape[0], im.shape[2], edge == "clamp")
        run(ctypes.c_int(n), X.ctypes.data_as(floats), tex, Y.ctypes.data_as(floats))
        out, k = {"return": Y[:, :ret]}, ret
        for name, w in outputs.items():
            out[name] = Y[:, k:k + w]
            k += w
        return out
    return call


def _summary(d) -> dict:
    return {"typical": float(np.mean(d)), "most": float(np.percentile(d, 99)), "worst": float(np.max(d)), "at": int(np.argmax(d))}


def far(a, b, scale: float = 1.0) -> dict:
    """How far two sets of points lie apart: typical, 99 in 100, worst, and which one that is."""
    return _summary(np.linalg.norm(np.asarray(a, float) - np.asarray(b, float), axis=-1) * scale)


def turned(a, b) -> dict:
    """The same between directions, in degrees."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    c = (a * b).sum(-1) / np.linalg.norm(a, axis=-1) / np.linalg.norm(b, axis=-1)
    return _summary(np.degrees(np.arccos(np.clip(c, -1, 1))))


def _self_test() -> None:
    rng = np.random.default_rng(1)
    P, q = rng.normal(size=(500, 3)), rng.uniform(0, 1, 500)
    f = compiled("""
        struct T { float3 bend(float3 p, float a) { float s, c; sincos(a, s, c); p.xz = float2(p.x * c - p.z * s, p.x * s + p.z * c); return p; } void half_of(inout float3 p, out float w) { w = p.y; p *= 0.5; } } t;
        float3 b = t.bend(P, 2.0 * PI * Q);  float w;  t.half_of(b, w);
        [unroll] for (int i = 0; i < 2; i++) b.zy += K.wx * i;
        float3x3 M = float3x3(float3(0, 1, 0), float3(0, 0, 1), float3(1, 0, 0));
        Two = max(b.xy, 0) + saturate(w) * 0;
        return mul(M, b) + (Q > 0.5 ? 1 : 0) * MapTex.SampleLevel(MapTexSampler, float2(0.25, 0.5), 0).rgb;""", {"P": 3, "Q": 1, "K": 4}, {"Two": 2}, ["MapTex"])
    got = f(P=P, Q=q, K=(1, 2, 3, 4), MapTex=np.full((4, 4, 3), .5))
    s, c = np.sin(2 * np.pi * q), np.cos(2 * np.pi * q)
    b = np.stack([P[:, 0] * c - P[:, 2] * s, P[:, 1], P[:, 0] * s + P[:, 2] * c], 1) / 2 + [0, 1, 4]
    want = b[:, [1, 2, 0]] + .5 * (q > .5)[:, None]
    d = far(got["return"], want)
    assert d["worst"] < 5e-6 and np.allclose(got["Two"], np.maximum(b[:, :2], 0), atol=5e-6), d
    print("shader_run ok:", d)


if __name__ == "__main__":
    _self_test()
