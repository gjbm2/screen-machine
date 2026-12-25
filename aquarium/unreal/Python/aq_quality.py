"""The render settings, by machine. Plain data: read by the clips made in the editor, by aquarium/tools/bench.py, and by
whoever starts the engine. Set them at start, in this order (the sg.* groups first; each later line overrides one)."""

# What the engine has by itself (Config/DefaultEngine.ini) for the other settings that a scene's record may change (aquarium/exhibits/README.md, render).
# Sent only after such a scene.
PUT_BACK = {"r.AntiAliasingMethod": 4, "r.Tonemapper.Sharpen": 0}

COMMON = {
    "sg.AntiAliasingQuality": 1, "sg.PostProcessQuality": 2, "sg.TextureQuality": 2, "sg.EffectsQuality": 2, "sg.ShadingQuality": 2,
    "r.VolumetricFog": 1, "r.VolumetricFog.HistoryWeight": 0.8, "r.VolumetricFog.Filtering.Quality": 1,
    "r.VolumetricFog.LightFunction.DirectionalLightSupersampleScale": 4,
    "r.TSR.History.ScreenPercentage": 100, "r.MotionBlurQuality": 0, "r.DepthOfFieldQuality": 0,
    "r.Lumen.Reflections.Allow": 0,                    # water on wet flesh hardly reflects, and the surface makes its own mirror
}
# The tone every level's shared post volume starts with (aq_level.post); a scene's own grade goes over it (aquarium/handover/platform/look/tone.md).
# Post-process values, not console variables: they live in the level, so they never leak to the next scene and need no PUT_BACK. HDR (wip/hdr/PLAN.md)
# takes its picture after them and before the film curve, so they carry into it. Not here, on purpose: the film curve (the engine's own; a change must
# reach the lead's grade.py), local exposure (off by default: no pass runs), film grain (0: the plug-in dithers before NV12; banding not measured).
TONE = {
    "bloom_threshold": 1.0,             # only light over 1 blooms (lamp shards in the surface, glints); at -1 every pixel did, a veil over the darks
}
# Exposure bias that puts the middle water near 0.12 linear on the shared sun and sky (open ocean and big tank measured, 25 Dec); a scene with its own light sets its own
# (the reef: aq_level.REEF_EXPOSURE 0). It also lowers HDR's highlights, so a sunlit scene at it gets its bright parts back from light over white, not exposure
# (open water's above.window, the big tank's surface): sun patches about 2.5-3x SDR white (aquarium/handover/platform/look/README.md, "HDR headroom")
EXPOSURE = -0.75
QUALITY = {
    "laptop": {"sg.ShadowQuality": 2, "sg.GlobalIlluminationQuality": 2, "sg.ReflectionQuality": 1, **COMMON,
               "r.VolumetricFog.GridPixelSize": 12, "r.VolumetricFog.GridSizeZ": 96},
    "beauty": {"sg.ShadowQuality": 3, "sg.GlobalIlluminationQuality": 3, "sg.ReflectionQuality": 1, **COMMON,
               "r.VolumetricFog.GridPixelSize": 8, "r.VolumetricFog.GridSizeZ": 128},
}
