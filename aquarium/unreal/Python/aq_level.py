"""The level /Game/Aquarium/Reef: the reef as instanced meshes, the water volume, the surface, the light, the snow and one
camera (a still's or a bench's: live, the plug-in brings its own)."""
import math

import unreal
import aq_quality
import aq_sea
from aq_lib import MAT, ROOT, TEX, eal, log, setp

LEVEL = ROOT + "/Reef"
SUN_LUX = math.pi          # a white card facing the sun at the reef's crest is 1.0 in the picture's light
# Light from above, dark undersides (docs/AQUARIUM_PLATFORM.md, "Light and tone"; aquarium/handover/platform/look/light.md). Shared: open water and the tank shell use them too
FILL = 0.30                # the reef's light from all round (was 0.65): with it, shaded coral 0.011 -> 0.0056 linear (p5), open water 0.32 -> 0.26 (25 Dec, measured)
FILL_BELOW = (0.045, 0.042, 0.035)     # the sky light's lower half: sand-coloured, about 3% of what comes from above
SUN_BOUNCE = 0.5           # the sun's light back off the sand (Lumen): wet sand gives back about half of what the dry albedo of the material says
# The reef's own exposure, not the shared aq_quality.EXPOSURE (-0.75): at -0.75 with FILL and SUN_BOUNCE above the coral's undersides went black, and
# any exposure below 0 takes the sand's sun patches off HDR (2.88x SDR white today, 2.70x at -0.25). So the reef keeps 0 and gets its deeper water
# from its own light instead: aq_materials.LOOK's veil and SKY at 0.6 (middle sRGB 37,151,195 -> 0,124,171; 6.53 -> 8.11 stops; sun patches 2.95x)
# (aquarium/handover/platform/look/README.md and hdr-reef.md, 25 Dec, measured)
REEF_EXPOSURE = 0.0


def below(sc, colour=FILL_BELOW):
    """A sky light's lower half: nothing of the map's own, only `colour` (sand at a few percent; black in open sea)."""
    setp(sc, lower_hemisphere_is_black=True, lower_hemisphere_color=unreal.LinearColor(*colour, 1.0))


def rot(r):
    return unreal.Rotator(pitch=r[0], yaw=r[1], roll=r[2])


class Stage:
    def __init__(self):
        self.acts = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)

    def actor(self, cls, label, loc=(0, 0, 0), r=(0, 0, 0)):
        a = self.acts.spawn_actor_from_class(cls, unreal.Vector(*loc), rot(r))
        a.set_actor_label(label)
        return a

    def instanced(self, label, mesh, rows, floats=0, **props):
        """An actor with one instanced mesh; rows are [x y z, pitch yaw roll, scale, custom floats...]."""
        a = self.actor(unreal.Actor, label)
        root = self.sub.k2_gather_subobject_data_for_instance(a)[0]
        h, why = self.sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.InstancedStaticMeshComponent))
        c = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(self.sub.k2_find_subobject_data_from_handle(h))
        setp(c, **{"static_mesh": mesh, "mobility": unreal.ComponentMobility.STATIC, **props})
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        c.set_num_custom_data_floats(floats)
        c.add_instances([unreal.Transform(unreal.Vector(*r[:3]), rot(r[3:6]), unreal.Vector(r[6], r[6], r[6])) for r in rows], False, True)
        for i, r in enumerate(rows):
            for k in range(floats):
                c.set_custom_data_value(i, k, r[7 + k], False)
        return c

    def mesh(self, label, mesh, material, loc=(0, 0, 0), scale=(1, 1, 1), r=(0, 0, 0)):
        a = self.actor(unreal.StaticMeshActor, label, loc, r)
        a.set_actor_scale3d(unreal.Vector(*scale))
        c = a.static_mesh_component
        c.set_static_mesh(eal.load_asset(mesh))
        c.set_material(0, eal.load_asset(MAT + "/" + material))
        setp(c, cast_shadow=False, affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False,
             mobility=unreal.ComponentMobility.MOVABLE)
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        return c


def build(sc):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if eal.does_asset_exist(LEVEL):                          # emptied, not replaced: the open level cannot be deleted
        les.load_level(LEVEL)
    else:
        les.new_level(LEVEL)
    open_now = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_path_name()
    if not open_now.startswith(LEVEL):                       # or everything below would land in, and be saved as, the engine's own map
        raise RuntimeError("the reef's level did not open; %s is open" % open_now)
    st = Stage()
    st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
    n = 0
    for name, rows in sc["groups"].items():
        m = sc["meshes"][name]
        mesh = eal.load_asset("%s/%s/%s" % (ROOT, m["folder"], name))
        if mesh is None:
            log("FAILED no mesh", name)
            continue
        # what sways has to be movable to report its motion (or it smears); its shadow need not be drawn again for it
        sways = "Bend" in m["material"].get("vectors", {})
        st.instanced("reef " + name, mesh, rows, len(rows[0]) - 7, **({"mobility": unreal.ComponentMobility.MOVABLE, "world_position_offset_disable_distance": 1400,
                     "shadow_cache_invalidation_behavior": unreal.ShadowCacheInvalidationBehavior.STATIC} if sways else {}))
        n += len(rows)
    log("placed", n, "instances of", len(sc["groups"]), "meshes")
    water(st, sc["surface_y"])
    light(st, sc["sun"])
    post(st, REEF_EXPOSURE)
    camera(st, sc["camera"])
    if not les.save_current_level():
        log("FAILED to save the level: is another engine holding it open?")


def water(st, height):
    st.mesh("water volume", "/Engine/BasicShapes/Cube", "M_WaterVolume", (3000, 0, 40), (66, 90, 5.24))
    st.mesh("endless water", "/Engine/BasicShapes/Sphere", "M_Backdrop", (0, 0, 0), (110, 110, 110))
    sea = st.mesh("surface", ROOT + "/Mesh/SM_Sea", "M_Surface", (*aq_sea.HUB[:2], 100 * height))
    setp(sea, bounds_scale=1.05)                              # the mesh is flat; its waves are not
    # a boat's: the close-meshed sea about it, and the sheet its wash is drawn on. The materials put them where the boat is, or nowhere
    near = st.mesh("sea by the boat", ROOT + "/Mesh/SM_BoatSea", "M_SurfaceNear", (0, 0, 100 * height))
    trail = st.mesh("wash", "/Engine/BasicShapes/Plane", "M_Wash", (0, 0, 100 * height))
    for c in (near, trail):
        setp(c, bounds_scale=12.0)
    snow = st.mesh("snow", ROOT + "/Mesh/SM_Snow", "M_Snow", (205, 0, 60))
    setp(snow, bounds_scale=3.0)
    f = st.actor(unreal.ExponentialHeightFog, "fog").get_component_by_class(unreal.ExponentialHeightFogComponent)
    # the engine's fog carries the water volume; its own haze is next to nothing
    setp(f, fog_density=0.00001, fog_height_falloff=0.001, start_distance=0.0, enable_volumetric_fog=True,
         volumetric_fog_scattering_distribution=0.55, volumetric_fog_distance=4500.0, volumetric_fog_start_distance=0.0,
         volumetric_fog_near_fade_in_distance=0.0, fog_inscattering_luminance=unreal.LinearColor(0, 0, 0, 1),
         directional_inscattering_luminance=unreal.LinearColor(0, 0, 0, 1))


def light(st, sun):
    d = [-v for v in sun["to_sun"]]
    r = (math.degrees(math.asin(d[2])), math.degrees(math.atan2(d[1], d[0])), 0)
    lc = st.actor(unreal.DirectionalLight, "sun", (0, 0, 1000), r).get_component_by_class(unreal.DirectionalLightComponent)
    # the light function is carried at a quarter, so the light is four times as strong
    setp(lc, intensity=SUN_LUX * 2.3 * 4.0, mobility=unreal.ComponentMobility.MOVABLE, light_source_angle=1.2,
         light_function_material=eal.load_asset(MAT + "/L_Sun"), light_function_scale=unreal.Vector(1, 1, 1),
         light_function_fade_distance=1e7, atmosphere_sun_light=False, volumetric_scattering_intensity=3.4, cast_volumetric_shadow=True,
         indirect_lighting_intensity=SUN_BOUNCE)
    lc.set_light_color(unreal.LinearColor(*sun["colour"], 1), False)
    sc = st.actor(unreal.SkyLight, "ambient", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
    setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP,
         cubemap=eal.load_asset(TEX + "/T_Sky"), intensity=FILL, volumetric_scattering_intensity=0.0, real_time_capture=False)     # scene/day.yaml built.sky.intensity is the same number
    below(sc)
    sc.recapture_sky()


# Local contrast for every scene (look-real, 25 Dec; aquarium/handover/platform/look/local.md): the engine's own local exposure with its contrast
# scales left at 1, so only detail is lifted: in the tonemap pass, on scene-linear light before the film curve, so the HDR picture has it too.
# Blend 0: the base is the bilateral grid alone; the engine's blurred luminance (about 111 px at 2560) is a plain Gaussian and leaves halos.
LOCAL = dict(local_exposure_method=unreal.LocalExposureMethod.BILATERAL, local_exposure_detail_strength=1.5, local_exposure_blurred_luminance_blend=0.0)


def post(st, exposure=None):
    """The shared post volume. exposure: this level's own bias, if not the shared aq_quality.EXPOSURE."""
    pp = st.actor(unreal.PostProcessVolume, "grade")
    pp.set_editor_property("unbound", True)
    s = pp.get_editor_property("settings")
    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=aq_quality.EXPOSURE if exposure is None else float(exposure),
                     auto_exposure_apply_physical_camera_exposure=False, bloom_intensity=0.25, vignette_intensity=0.0,
                     motion_blur_amount=0.0, expand_gamut=0.0, blue_correction=0.0, film_grain_intensity=0.0, scene_fringe_intensity=0.0,
                     dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.LUMEN,
                     reflection_method=unreal.ReflectionMethod.NONE, **aq_quality.TONE, **LOCAL).items():
        s.set_editor_property("override_" + k, True)
        s.set_editor_property(k, v)
    pp.set_editor_property("settings", s)


def camera(st, cam):
    a = st.actor(unreal.CineCameraActor, "pane", cam["loc"], cam["rot"])
    c = a.get_cine_camera_component()
    fb = c.get_editor_property("filmback")
    setp(fb, sensor_width=cam["sensor"][0], sensor_height=cam["sensor"][1],
         sensor_horizontal_offset=cam["shift"][0] * cam["sensor"][0] / 2, sensor_vertical_offset=cam["shift"][1] * cam["sensor"][1] / 2)
    fs = c.get_editor_property("focus_settings")
    fs.set_editor_property("focus_method", unreal.CameraFocusMethod.DISABLE)
    setp(c, filmback=fb, focus_settings=fs, current_focal_length=cam["focal"], current_aperture=22.0,
         override_custom_near_clipping_plane=True, custom_near_clipping_plane=cam["near"])
    setp(a, auto_activate_for_player=unreal.AutoReceiveInput.PLAYER0)
