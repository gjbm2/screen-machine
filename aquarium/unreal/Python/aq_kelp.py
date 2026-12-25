"""The kelp forest in Unreal (/Game/Aquarium/Kelp/Kelp): the window of the house under the sea, its plants, its rock, its water and its eight animals.
On the platform: aq_scene.Scene, aq_open_water.Water (the water, the surface from below, sun, shafts, specks, the shared post through aq_level.post),
aq_scene_fish (one material for every fish and the seal). What is its own: the plants' and the rock's materials.

    bring(only)  materials(only)  level(screen, animals)  still(out, w, h, ...)  live()  leave()       aq_scene.Scene's own; animals: "none", "hero"

What it reads in <workspace>/assets/kelp/: kelp.json (aquarium/tools/kelp_engine.py spec: every mesh and map, the plants' rule and the boulders' places),
view.json (scene_still.py); the meshes and maps beside them (kelp_engine.py export, kelp_plant.py export, kelp_fish.py write).

The plants move in their vertex shader by the world's own rule for a plant's stems (Shaders/kelp_plant_move.hlsl, aquarium/service/world/kelp.py Stems): the
water's travel at each plant's top, from the same trains the world steps (ow.carried), so a fish that hangs by a plant goes to and fro with it. The plants' blade
material lets light through by the thickness map (kelp_blade.hlsl), as the shapes stage drew it: one blade gold, a stack brown, a column's heart black."""
import unreal
import aq_open_water
import aq_scene
import aq_scene_fish

SM = unreal.MaterialShadingModel
S = aq_scene.Scene("Kelp")
W = aq_open_water.Water(S)
TINT = 1.25                     # kelp_engine.TINT: a blade's tint is kept as a share of this in 8 bits
PLANT_CM = 25.0                 # the furthest the plants' rule moves a point: both trains at their full travel at the surface, 1.05 of it, and room
FISH_CM = 80.0                  # the furthest any animal's own movement goes (the seal's row: 73.5)
BLADE = dict(RELIEF=1.0, ROUGH=0.42)
PLAIN = dict(ROUGH=0.55)
ROCK = dict(TILE=1.6, RELIEF=0.8, ROUGH=0.8)


def _absorb():
    return tuple(float(v) for v in S.spec["numbers"]["absorb"])


def _move(g):
    """The plants' movement: kelp_plant_move.hlsl with `ow` in front of it, from the vertex's own plant numbers (UV1 to UV3) and the water's clock."""
    uv = [g.node("TextureCoordinate", coordinate_index=i) for i in range(4)]
    own = g.custom("plant", "return float4(A.xy, B.xy);", {"A": uv[2], "B": uv[3]}, 4)
    trail = g.custom("trail", "return A.x;", {"A": uv[1]}, 1)
    n = S.spec["numbers"]["plants"]
    m = W.custom(g, "plant move", "kelp_plant_move", {"CP": g.calm(), "Own": own, "S": trail, "T": W.clock(g)}, 3, LATE=n["LATE"], TRAIL=n["TRAIL"], SWAY=n["SWAY"])
    g.moved(m, PLANT_CM)
    return uv


# ---------------------------------------------------------------- materials

def blade():
    g = S.graph("Blade", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, blend_mode=unreal.BlendMode.BLEND_MASKED, tangent_space_normal=True,
                used_with_nanite=False, used_with_instanced_static_meshes=False)
    uv = _move(g)
    c = g.custom("blade", S.code("kelp_blade", ABSORB=_absorb(), TINT=TINT, **BLADE),
                 {"UV": uv[0], "VC": g.vertex_colour(), "ColTex": g.texture("ColTex", "T_KelpBlade_C"), "ThickTex": g.texture("ThickTex", "T_KelpBlade_T", "LINEAR_COLOR"),
                  "NrmTex": g.texture("NrmTex", "T_KelpBlade_N", "NORMAL")}, 3, [("Sss", 3), ("Nrm", 3), ("Rough", 1), ("Mask", 1)])
    W.wet(g, BASE_COLOR=(c, "return"), SUBSURFACE_COLOR=(c, "Sss"))
    g.outputs(c, NORMAL="Nrm", ROUGHNESS="Rough", OPACITY_MASK="Mask")
    return g.done()


def plain():
    g = S.graph("Plain", shading_model=SM.MSM_TWO_SIDED_FOLIAGE, two_sided=True, used_with_nanite=False, used_with_instanced_static_meshes=False)
    _move(g)
    c = g.custom("plain", S.code("kelp_plain", ABSORB=_absorb(), **PLAIN), {"VC": g.vertex_colour()}, 3, [("Sss", 3), ("Rough", 1)])
    W.wet(g, BASE_COLOR=(c, "return"), SUBSURFACE_COLOR=(c, "Sss"))
    g.outputs(c, ROUGHNESS="Rough")
    return g.done()


def rock():
    g = S.graph("Rock", used_with_nanite=False)
    c = g.custom("rock", S.code("kelp_rock", **ROCK),
                 {"WP": g.once("WorldPosition"), "N": g.node("VertexNormalWS"), "VC": g.vertex_colour(), "ColTex": g.texture("ColTex", "T_KelpRock_C"),
                  "NrmTex": g.texture("NrmTex", "T_KelpRock_N", "NORMAL")}, 3, [("Nrm", 3), ("Rough", 1)])
    W.wet(g, BASE_COLOR=(c, "return"))
    g.outputs(c, NORMAL="Nrm", ROUGHNESS="Rough")
    g.moved(None, 0)
    return g.done()


def fish():
    aq_scene_fish.fish(S, "Fish", water=W.fish, cm=FISH_CM)
    aq_scene_fish.fish(S, "FishClear", water=W.fish, cm=FISH_CM, clear=True)
    aq_scene_fish.instances(S)


# ---------------------------------------------------------------- the level: both TVs see one place, so the set is the same for each

def dress(st, screen):
    W.dress(st)
    for label, mesh, mat in (("near blades", "SM_Kelp_NearBlades", "M_Kelp_Blade"), ("near stems", "SM_Kelp_NearStems", "M_Kelp_Plain"),
                             ("far forest", "SM_Kelp_Far", "M_Kelp_Plain"), ("ledge", "SM_KelpLedge", "M_Kelp_Rock")):
        st.mesh(label, mesh, mat, **aq_scene.LIT)
    rows = {}
    for b in S.spec["numbers"]["boulders"]:
        rows.setdefault(b["mesh"], []).append(S.row(b["at"], b["size"], yaw=b["turn"]))
    for mesh, r in sorted(rows.items()):
        st.instanced(mesh, mesh, r, material="M_Kelp_Rock", **aq_scene.LIT)


bring, materials, level, _still, live, leave = S.steps(dress, {**W.materials, "blade": blade, "plain": plain, "rock": rock, "fish": fish})


def still(out_dir, width=1280, height=720, cvars=None, exr=False, **more):
    """One picture, with the water's own settings for a still (W.cvars: the plug-in's sea and the sheet the beams are drawn on; live, the breeze says
    them). exr: a scene-linear EXR with no tone curve beside the PNG, for the HDR headroom (docs/AQUARIUM_PLATFORM.md, "Light and tone"), as
    aq_penguins.still makes it: aq_scene.still has no such switch, so the job's configuration is given the EXR output as aq_scene sets the job up."""
    if not exr:
        return _still(out_dir, width, height, cvars={**W.cvars, **(cvars or {})}, **more)
    plain_setp = aq_scene.setp

    def setp(obj, **kw):
        plain_setp(obj, **kw)
        if isinstance(obj, unreal.MoviePipelineExecutorJob):
            cfg = obj.get_configuration()
            plain_setp(cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_EXR), compression=unreal.EXRCompressionFormat.ZIP, multilayer=False)
            cfg.find_or_add_setting_by_class(unreal.MoviePipelineColorSetting).set_editor_property("disable_tone_curve", True)
    aq_scene.setp = setp
    try:
        _still(out_dir, width, height, cvars={**W.cvars, **(cvars or {})}, **more)
    finally:
        aq_scene.setp = plain_setp
