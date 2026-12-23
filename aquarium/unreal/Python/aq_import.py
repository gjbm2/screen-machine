"""Import what the scene file names: meshes as /Game/Aquarium/{Fish,Coral,Mesh}/<name>, their textures beside the shared
ones in /Game/Aquarium/Tex. A file is imported again only when it has changed."""
import json
import os

import unreal
from aq_lib import ROOT, TEX, WORK, eal, log, save, setp, tools

STAMPS = os.path.join(WORK, "imported.json")
TURN = (0, 0, 90)           # roll pitch yaw: the importer swaps y and z; ours is X = -z, Y = x, Z = y (docs/AQUARIUM.md)


def pipeline(nanite, turn):
    p = unreal.InterchangeGenericAssetsPipeline()
    setp(p, import_offset_rotation=unreal.Rotator(roll=turn[0], pitch=turn[1], yaw=turn[2]))
    setp(p.get_editor_property("common_meshes_properties"), force_all_mesh_as_type=unreal.InterchangeForceMeshType.IFMT_STATIC_MESH,
         vertex_color_import_option=unreal.InterchangeVertexColorImportOption.IVCIO_REPLACE, recompute_normals=False,
         recompute_tangents=True, bake_meshes=True)
    setp(p.get_editor_property("mesh_pipeline"), import_static_meshes=True, import_skeletal_meshes=False,
         combine_static_meshes_behavior=unreal.InterchangeCombineStaticMeshesBehavior.ALL,
         build_nanite=nanite, generate_lightmap_u_vs=False, collision=False)
    setp(p.get_editor_property("material_pipeline"), import_materials=False)
    setp(p.get_editor_property("material_pipeline").get_editor_property("texture_pipeline"), import_textures=False)
    return p


def import_mesh(name, folder, file, nanite, turn, fresh=False):
    """In place, so that a level already using the mesh keeps it. True when it is on disk."""
    t = setp(unreal.AssetImportTask(), filename=file, destination_path="%s/%s" % (ROOT, folder), automated=True, replace_existing=True, save=False)
    over = unreal.InterchangePipelineStackOverride()
    over.add_pipeline(pipeline(nanite, turn))
    t.set_editor_property("options", over)
    tools.import_asset_tasks([t])
    full = "%s/%s/%s" % (ROOT, folder, name)
    sm = eal.load_asset(full) if eal.does_asset_exist(full) else None
    if not isinstance(sm, unreal.StaticMesh):
        log("FAILED", name, "gave", list(t.get_editor_property("imported_object_paths")))
        return False
    if nanite and not sm.get_num_nanite_triangles():
        # an asset can lose its Nanite data in a re-import and never build it again; it then costs the whole frame time
        if fresh:
            log("FAILED", name, "has no Nanite data")
            return False
        log("no Nanite data in", name, ": deleted and imported afresh; place the level again")
        eal.delete_asset(full)
        return import_mesh(name, folder, file, nanite, turn, True)
    sm.set_editor_property("light_map_resolution", 4)
    b = sm.get_bounding_box()
    log("mesh", full, "min", [round(v, 1) for v in (b.min.x, b.min.y, b.min.z)], "max", [round(v, 1) for v in (b.max.x, b.max.y, b.max.z)],
        "tris", sm.get_num_triangles(0), "vertex colours", unreal.EditorStaticMeshLibrary.has_vertex_colors(sm))
    return save(sm)


def import_texture(name, file, kind):
    t = setp(unreal.AssetImportTask(), filename=file, destination_path=TEX, destination_name=name, automated=True,
             replace_existing=True, save=False)
    tools.import_asset_tasks([t])
    tx = eal.load_asset(TEX + "/" + name)
    if tx is None:
        log("FAILED texture", name)
        return False
    if kind != "hdr":
        c = unreal.TextureCompressionSettings
        setp(tx, srgb=kind == "color", compression_settings={"color": c.TC_DEFAULT, "linear": c.TC_DEFAULT,
             "mask": c.TC_BC7, "normal": c.TC_NORMALMAP}[kind])
    if kind == "normal":
        setp(tx, flip_green_channel=True)                    # glTF normal maps point up the picture, Unreal's down
    return save(tx)


def run(sc):
    old = json.load(open(STAMPS)) if os.path.exists(STAMPS) else {}
    want = [(TEX + "/" + n, t["stamp"], lambda n=n, t=t: import_texture(n, t["file"], t["kind"])) for n, t in sc["textures"].items()]
    want += [("%s/%s/%s" % (ROOT, m["folder"], n), m["stamp"], lambda n=n, m=m: import_mesh(n, m["folder"], m["file"], m["nanite"], TURN))
             for n, m in sc["meshes"].items()]
    for full, stamp, bring in want:
        if (old.get(full) != stamp or not eal.does_asset_exist(full)) and bring():
            old[full] = stamp
            with open(STAMPS, "w") as f:
                json.dump(old, f)
