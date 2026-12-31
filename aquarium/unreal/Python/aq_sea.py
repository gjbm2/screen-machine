"""The sea's maps as assets, for materials to read. The plug-in draws them (SMSea.h); an asset only names one.

In a material: ``g.custom(name, code, {**aq_sea.inputs(g, "Move", "Slope"), ...})`` then ``aq_sea.include(node)``, and the code can call the
functions of Plugins/SMAquarium/Shaders/Private/SMSeaSample.ush, e.g. ``SMSeaMove(SeaMove, SeaMoveSampler, P, 0.1)``.
"""
import unreal
from aq_lib import TEX, eal, ensure, save, setp

MAPS = {"Move": "MOVE", "MoveBefore": "MOVE_BEFORE", "Slope": "SLOPE", "Caustic": "CAUSTIC",
        "Wake": "WAKE", "WakeBefore": "WAKE_BEFORE", "Wash": "WASH"}            # a boat's (SMWake.h)
HUB = (-150.0, 0.0, 0.0)            # cm: the middle of the fan that the surface's mesh is; its height is the scene's surface_y
INCLUDE = "/Plugin/SMAquarium/Private/SMSeaSample.ush"
BOAT = "/Plugin/SMAquarium/Private/SMWakeSample.ush"          # only for those that read a boat's maps


def assets():
    """T_SeaMove, T_SeaMoveBefore, T_SeaSlope and T_SeaCaustic. Call it before a material that names one is built."""
    if not hasattr(unreal, "SMSeaTexture"):
        raise RuntimeError("this session's plug-in has no sea: build it (aquarium.tools.unreal_build) and start the session again")
    for name, which in MAPS.items():
        new = not eal.does_asset_exist("%s/T_Sea%s" % (TEX, name))
        t = ensure("T_Sea" + name, TEX, unreal.SMSeaTexture, None)
        if new or t.get_editor_property("map") != getattr(unreal.SMSeaMap, which):
            setp(t, map=getattr(unreal.SMSeaMap, which))
            save(t)


def inputs(g, *names):
    """{"SeaMove": node, ...} for a Custom node of the graph g."""
    return {"Sea" + n: g.once("TextureObjectParameter", parameter_name="Sea" + n, texture=eal.load_asset(TEX + "/T_Sea" + n),
                              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR) for n in names}


def include(node, boat=False):
    return setp(node, include_file_paths=[INCLUDE, BOAT] if boat else [INCLUDE])
