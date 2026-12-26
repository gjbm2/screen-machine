"""Our materials' own code, made legal where a ray hits a surface.

A program with hardware ray tracing compiles every material once more for rays, and there `Tex.Sample(...)` is not allowed: a ray has no neighbours on
the screen to choose a mip by. So the code of every Custom node of ours stands between HEAD and TAIL: for a ray, a fixed mip is read. For the picture
itself nothing changes. aq_lib.py wraps what it writes; `mend()` does it for materials that were made before (26 Dec: 46 of them failed).
Within Unreal: `-run=pythonscript -script=aq_ray.py` with the project whose materials lack it (tools/slot_program.py), or `aq_ray.mend()`.
"""
HEAD = """#if RAYHITGROUPSHADER
#define Sample(RayS, RayAt) SampleLevel(RayS, RayAt, 2)
#define SampleBias(RayS, RayAt, RayB) SampleLevel(RayS, RayAt, 2 + (RayB))
#endif
"""
TAIL = """
#if RAYHITGROUPSHADER
#undef Sample
#undef SampleBias
#endif
"""


def safe(code):
    if "RAYHITGROUPSHADER" in code or "Sample" not in code:
        return code
    if "return" not in code:                                    # Unreal adds it round a bare expression, and would add it round ours
        code = "return " + code.strip().rstrip(";") + ";"
    return HEAD + code + TAIL


def mend(folder="/Game/Aquarium"):
    import unreal
    lib, done = unreal.EditorAssetLibrary, set()
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    reg.search_all_assets(True)
    kept = [a.get_asset() for kind in ("Material", "MaterialFunction")
            for a in reg.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", kind)) if str(a.package_name).startswith(folder + "/")]
    for c in unreal.ObjectIterator(unreal.MaterialExpressionCustom):
        path = c.get_path_name()
        code = c.get_editor_property("code")
        if path.startswith(folder + "/") and safe(code) != code:
            c.set_editor_property("code", safe(code))           # with its notice: the material gets a new id, and its old shaders are not taken for it
            done.add(path.split(".")[0])
    for p in sorted(done):
        unreal.log("aq_ray: %s %s" % (p, "mended" if lib.save_asset(p, False) else "NOT SAVED"))
    unreal.log("aq_ray: %d of %d materials mended" % (len(done), len(kept)))


if __name__ == "__main__":
    mend()
