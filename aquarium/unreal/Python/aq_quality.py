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
QUALITY = {
    "laptop": {"sg.ShadowQuality": 2, "sg.GlobalIlluminationQuality": 2, "sg.ReflectionQuality": 1, **COMMON,
               "r.VolumetricFog.GridPixelSize": 12, "r.VolumetricFog.GridSizeZ": 96},
    "beauty": {"sg.ShadowQuality": 3, "sg.GlobalIlluminationQuality": 3, "sg.ReflectionQuality": 1, **COMMON,
               "r.VolumetricFog.GridPixelSize": 8, "r.VolumetricFog.GridSizeZ": 128},
}
