"""Small helpers shared by the aquarium's build scripts inside Unreal: assets, and material graphs made mostly of one
Custom node with its HLSL in aquarium/unreal/Shaders."""
import json
import os
import time

import unreal

import aq_ray

ROOT = "/Game/Aquarium"
MAT = ROOT + "/Mat"
TEX = ROOT + "/Tex"
MPC = ROOT + "/MPC_Aquarium"

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
P = unreal.MaterialProperty
PROJECT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
WORK = os.path.abspath(os.path.join(PROJECT, ".."))


def log(*a):
    unreal.log("AQ: " + " ".join(str(x) for x in a))


def scene():
    with open(os.path.join(WORK, "scene.json")) as f:
        return json.load(f)


def setp(obj, **props):
    for k, v in props.items():
        obj.set_editor_property(k, v)
    return obj


def ensure(name, path, cls, factory):
    full = path + "/" + name
    return eal.load_asset(full) if eal.does_asset_exist(full) else tools.create_asset(name, path, cls, factory)


def save(asset):
    """True once it is on disk: another engine running from this project can hold a file for a moment."""
    for _ in range(6):
        if eal.save_loaded_asset(asset, False):
            return True
        time.sleep(1.5)
    log("FAILED to save", asset.get_path_name())
    return False


class Graph:
    """One material, rebuilt in place so that everything using it keeps its reference."""

    FLOAT = {1: unreal.CustomMaterialOutputType.CMOT_FLOAT1, 2: unreal.CustomMaterialOutputType.CMOT_FLOAT2,
             3: unreal.CustomMaterialOutputType.CMOT_FLOAT3, 4: unreal.CustomMaterialOutputType.CMOT_FLOAT4}

    def __init__(self, name, **props):
        self.m = ensure(name, MAT, unreal.Material, unreal.MaterialFactoryNew())
        mel.delete_all_material_expressions(self.m)
        setp(self.m, **props)
        self.n = 0
        self.shared = {}

    def node(self, cls, **props):
        self.n += 1
        e = mel.create_material_expression(self.m, getattr(unreal, "MaterialExpression" + cls), -400 * (1 + self.n // 12), 130 * (self.n % 12))
        return setp(e, **props)

    def once(self, cls, **props):
        key = cls + repr(sorted(props.items(), key=str))
        if key not in self.shared:
            self.shared[key] = self.node(cls, **props)
        return self.shared[key]

    def scalar(self, name, v):
        return self.node("ScalarParameter", parameter_name=name, default_value=float(v))

    def vector(self, name, v):
        v = list(v) + [0.0] * (4 - len(v))
        return self.node("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*v)), "RGBA"

    def vertex_colour(self):
        """All four channels."""
        vc, a = self.once("VertexColor"), self.node("AppendVector")
        self.wire(vc, "RGB", a, "A")
        self.wire(vc, "A", a, "B")
        return a

    def mpc(self, name):
        return self.once("CollectionParameter", collection=eal.load_asset(MPC), parameter_name=name)

    def texture(self, name, default, kind="COLOR"):
        return self.node("TextureObjectParameter", parameter_name=name, texture=eal.load_asset(default),
                         sampler_type=getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))

    def vertex(self, e, out=""):
        """Computed per vertex, read per pixel."""
        v = self.node("VertexInterpolator")
        self.wire(e, out, v, "")
        return v

    def wire(self, a, out, b, inp):
        if not mel.connect_material_expressions(a, out, b, inp):
            log("FAILED wire", type(a).__name__, repr(out), "->", type(b).__name__, repr(inp))

    def custom(self, name, code, inputs, ret=3, outs=()):
        """inputs: {name: node or (node, output)}; outs: (name, width) pairs written by the code."""
        c = self.node("Custom", code=aq_ray.safe(code), description=name, output_type=self.FLOAT[ret])
        ins = []
        for n in inputs:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", n)
            ins.append(ci)
        c.set_editor_property("inputs", ins)
        extra = []
        for n, w in outs:
            co = unreal.CustomOutput()
            setp(co, output_name=n, output_type=self.FLOAT[w])
            extra.append(co)
        c.set_editor_property("additional_outputs", extra)
        for n, src in inputs.items():
            e, out = src if isinstance(src, tuple) else (src, "")
            self.wire(e, out, c, n)
        return c

    def to(self, e, out, prop):
        if not mel.connect_material_property(e, out, getattr(P, "MP_" + prop)):
            log("FAILED output", type(e).__name__, repr(out), "->", prop)

    def done(self):
        mel.layout_material_expressions(self.m)
        mel.recompile_material(self.m)
        save(self.m)
        return self.m


def instance(name, parent, scalars=None, vectors=None, textures=None, path=None):
    mi = ensure(name, path or MAT + "/Inst", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in (vectors or {}).items():
        v = list(v) + [0.0] * (4 - len(v))
        mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    for k, v in (textures or {}).items():
        t = eal.load_asset(v)
        if t is None:
            log("FAILED no texture", v)
            continue
        mel.set_material_instance_texture_parameter_value(mi, k, t)
    mel.update_material_instance(mi)
    save(mi)
    return mi
