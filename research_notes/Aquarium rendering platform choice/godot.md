# Godot 4 (Forward+) as the renderer for a programmatically driven, near-photoreal virtual aquarium

Research date: 23 December 2026. Current stable is **Godot 4.8** (released 10 December 2026); 4.7 shipped around 23 June 2026 (4.7.1 on 14 July 2026); 4.6 on 26 January 2026. The "stable" docs at docs.godotengine.org are the 4.8 docs. Every claim below carries the Godot version it was checked against.

How to read the evidence labels used below:
- **[official]** = Godot documentation, release notes, or the engine's own source/class docs at the `4.8-stable` tag (read directly for these notes).
- **[PR/issue]** = the godotengine GitHub tracker.
- **[practitioner]** = a named person or studio reporting first-hand work; credibility noted per item.
- **[forum]** = an unverified community opinion.
- **(snippet)** = taken from a search-result excerpt; the page itself was not read in full. Treat as a lead, not a fact.

---

## 1. Underwater rendering capability (what Forward+ gives out of the box, and its limits)

### Takeaway
Godot 4.8 Forward+ has the right *kinds* of building blocks (froxel volumetric fog with shadowed lights, screen-space SSS with transmittance, light projectors, custom spatial shaders, compositor effects with compute shaders, AgX, HDR output) but several are low-resolution or officially incomplete: fog froxels default to 64x64x64, TAA is documented as "not complete yet" with ghosting on skinned meshes and particles, there is no order-independent transparency, refraction and SSR ignore transparent objects, and the only built-in temporal upscaler is FSR 2.2. DLSS, FSR 3/4 and XeSS are not in mainline as of 4.8, and hardware ray tracing exists only as an experimental low-level API that the renderer itself does not use.

### Cited Findings

**Volumetric fog and light shafts**
- Volumetric fog is Forward+ only; it uses a froxel buffer, single scattering, all light types contribute and "shadows from lights appear in the fog"; each light has a Volumetric Fog Energy. Fog has a finite range (Environment "Length") (Godot 4.8) [official] — [Volumetric fog docs](https://docs.godotengine.org/en/stable/tutorials/3d/volumetric_fog.html)
- Froxel defaults: `volume_size` 64 (X/Y base size, scaled by aspect), `volume_depth` 64 slices, filter on. "Set a larger size for more detailed fog"; the filter "substantially blurs the fog which reduces fine details" (Godot 4.8) [official] — [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml)
- Documented artefacts: thin fog volumes "may appear to flicker when the camera moves or rotates"; temporal reprojection causes ghosting/trails behind moving lights and FogVolumes; banding at higher densities (Godot 4.8) [official] — [Volumetric fog docs](https://docs.godotengine.org/en/stable/tutorials/3d/volumetric_fog.html)
- FogVolume shapes (ellipsoid, cone, cylinder, box, world), FogMaterial with 3D density texture, and custom fog shaders for animated effects (Godot 4.8) [official] — [Volumetric fog docs](https://docs.godotengine.org/en/stable/tutorials/3d/volumetric_fog.html)
- Independent view: volumetric fog "lacks fine detail up close" and its voxel resolution limits light-shaft sharpness (Godot 4.6) [practitioner: StraySpark, a studio selling tools for Unreal and Godot; 31 Mar 2026; methodology not disclosed] — [StraySpark 4.6 rendering deep dive](https://www.strayspark.studio/blog/godot-46-rendering-deep-dive-ssr-lightmapper-performance)

**Subsurface scattering, transmittance, refraction**
- SSS is Forward+ only (Godot 4.8) [official] — [Standard Material 3D docs](https://docs.godotengine.org/en/stable/tutorials/3d/standard_material_3d.html)
- `subsurf_scatter_enabled`, `subsurf_scatter_strength`, skin mode, and `subsurf_scatter_transmittance_enabled` / `_depth` exist on BaseMaterial3D; ShaderMaterials drive it with `SSS_STRENGTH`; quality is a global project setting (default 1); the depth-scale description ("close in screen space but far in depth") shows it is a screen-space effect; SSS "is not supported on viewports that have a transparent background" (Godot 4.8) [official] — [BaseMaterial3D.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/BaseMaterial3D.xml), [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml)
- Refraction is a screen-space effect: "Only opaque materials will appear in the refraction"; it forces the material into the transparent pipeline; cannot refract itself, other transparent materials, or off-screen content (Godot 4.8) [official] — [Standard Material 3D docs](https://docs.godotengine.org/en/stable/tutorials/3d/standard_material_3d.html), [BaseMaterial3D.xml](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/BaseMaterial3D.xml)

**Caustics via light projectors**
- `Light3D.light_projector`: a Texture2D projected by the light; `shadow_enabled` must be on; Forward+ and Mobile only; filter mode is global (Godot 4.8) [official] — [Light3D.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/Light3D.xml)
- 4.8: decal and light-projector atlases now update when individual textures change (works with the DrawableTexture introduced in 4.7), so an animated projector texture is supported "in a transparent manner" (Godot 4.8) [official] — [Godot 4.8 release page](https://godotengine.org/releases/4.8/)
- 4.7 added AreaLight3D (real-time rectangular lights) and clearcoat energy conservation (Godot 4.7) [official] — [Godot 4.7 release page](https://godotengine.org/releases/4.7/)

**Compositor effects and compute**
- Compositor / CompositorEffect let user code run at five callback stages (PRE_OPAQUE, POST_OPAQUE, POST_SKY, PRE_TRANSPARENT, POST_TRANSPARENT) with flags to request motion vectors, normal-roughness, separate specular and resolved colour/depth; both classes are marked **experimental** ("The implementation may change as more of the rendering internals are exposed") (Godot 4.8) [official] — [CompositorEffect.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/CompositorEffect.xml), [Compositor.xml](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/Compositor.xml)
- Effects run RenderingDevice compute shaders against the scene buffers; Forward+ and Mobile only; code runs on the render thread; can be set per Camera3D or on the WorldEnvironment (Godot 4.8) [official] — [Compositor tutorial](https://docs.godotengine.org/en/stable/tutorials/rendering/compositor.html)

**Transparency**
- Transparent objects are sorted back-to-front "by the Node3D's position, not by vertex position"; Godot does not provide OIT (the page notes other engines' OIT is "costly on the GPU"); transparent objects are not written to the normal-roughness buffer. Workarounds: render priority, sorting offset, alpha scissor, alpha hash, depth pre-pass (Godot 4.8) [official] — [3D rendering limitations](https://docs.godotengine.org/en/stable/tutorials/3d/3d_rendering_limitations.html)
- Alpha-blended materials cannot cast shadows and do not appear in SSR (Godot 4.8) [official] — [Standard Material 3D docs](https://docs.godotengine.org/en/stable/tutorials/3d/standard_material_3d.html)
- Independent view: "Godot's transparency sorting remains a pain point" (Godot 4.6) [practitioner: StraySpark] — [StraySpark](https://www.strayspark.studio/blog/godot-46-rendering-deep-dive-ssr-lightmapper-performance)
- OIT is not on the published rendering priorities list (checked Dec 2026) [official] — [Godot priorities](https://godotengine.org/priorities/index.html)

**Screen-space effects and GI**
- SSR (Forward+ only) was "completely overhauled" in 4.6 with half/full-resolution modes; it reflects only opaque geometry (Godot 4.6/4.8) [official] — [Godot 4.6 release page](https://godotengine.org/releases/4.6/), [Environment and post-processing](https://docs.godotengine.org/en/stable/tutorials/3d/environment_and_post_processing.html)
- SSAO, SSIL (Forward+ only; "not a full GI solution"), SDFGI (Forward+ only) are available; 4.8 adds multi-bounce AO approximation (default on in new projects) and screen-space contact shadows for directional lights (Godot 4.8) [official] — [Environment and post-processing](https://docs.godotengine.org/en/stable/tutorials/3d/environment_and_post_processing.html), [Godot 4.8 release page](https://godotengine.org/releases/4.8/)
- Dynamic objects receive SDFGI lighting but do not contribute bounce light (Godot 4.6) [practitioner: StraySpark] — [StraySpark](https://www.strayspark.studio/blog/godot-46-rendering-deep-dive-ssr-lightmapper-performance)
- Forward+ clustered limit: 512 clustered elements (omni + spot + decal + reflection probe) in view by default (Godot 4.8) [official] — [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml)
- 4.8 adds mip-level texture streaming with a memory budget (Forward+ and Mobile) (Godot 4.8) [official] — [Godot 4.8 release page](https://godotengine.org/releases/4.8/)

**Tonemapping and HDR**
- Tonemappers: Linear, Reinhard, Filmic, ACES, AgX. AgX "best preserves hue as colors brighten"; 4.6 exposed AgX white and contrast; glow now composites before tonemapping (Godot 4.6/4.8) [official] — [Environment and post-processing](https://docs.godotengine.org/en/stable/tutorials/3d/environment_and_post_processing.html), [Godot 4.6 release page](https://godotengine.org/releases/4.6/)
- HDR output shipped in 4.7 for Windows, macOS, iOS, visionOS and Linux (Wayland); it is requested per window (`display/window/hdr/request_hdr_output`), and some of the luminance APIs are still marked experimental (Godot 4.7/4.8) [official] — [Godot 4.7 release page](https://godotengine.org/releases/4.7/), [ProjectSettings.xml](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml), [DisplayServer.xml](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/DisplayServer.xml)
- Colour grading: brightness/contrast/saturation plus 1D gradient or 3D LUT, applied after tonemapping; depth of field and auto exposure via CameraAttributes (Godot 4.8) [official] — [Environment and post-processing](https://docs.godotengine.org/en/stable/tutorials/3d/environment_and_post_processing.html)

**Anti-aliasing and upscaling**
- TAA is Forward+ only, the recommended choice for photorealistic projects, but shows ghosting behind moving objects and blurs more under camera motion (Godot 4.8) [official] — [3D antialiasing](https://docs.godotengine.org/en/stable/tutorials/3d/3d_antialiasing.html)
- The TAA project setting itself says: "The implementation is not complete yet. Some visual instances such as particles and skinned meshes may show ghosting artifacts in motion." (Godot 4.8) [official] — [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml)
- Built-in 3D scaling modes in 4.8: Bilinear, FSR 1.0, FSR 2.2, MetalFX spatial/temporal (Apple only), Nearest. No DLSS, XeSS, FSR 3 or FSR 4 enum exists (Godot 4.8) [official] — [RenderingServer.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/RenderingServer.xml), [Resolution scaling docs](https://docs.godotengine.org/en/stable/tutorials/3d/resolution_scaling.html)
- FSR 2.2 (since 4.2, Forward+ only) at native resolution gives "better antialiasing coverage with less blurriness compared to TAA, especially in motion" but is rated high cost and still ghosts (Godot 4.8) [official] — [3D antialiasing](https://docs.godotengine.org/en/stable/tutorials/3d/3d_antialiasing.html)
- FSR 3.1.4 upscaler PR #111631 is open and "won't be adopted in the current form" (rendering meeting, reported 26 Mar 2026); it also notes that transparency/composition masks are not provided to the upscaler, "which causes artifacts where transparent and opaque areas meet" [PR/issue] — [PR #111631](https://github.com/godotengine/godot/pull/111631)
- Custom upscaler API PR #114670 (BastiaanOlij) is open, milestone moved from 4.7 to 4.x on 19 Jun 2026; a related PR #125699 by clayjohn was closed in Nov 2026. The PR references a third-party fork (bekaIva/godot) that adds XeSS and DLSS as scaling modes [PR/issue] — [PR #114670](https://github.com/godotengine/godot/pull/114670)
- The priorities page lists "a rendering compositor" enabling custom upscalers and names DLSS, FSR4 and XeSS as examples of what it would allow, not as shipped features [official] — [Godot priorities](https://godotengine.org/priorities/index.html)
- MSAA is available in all renderers, does not address specular aliasing; SMAA 1x and FXAA also available; SSAA via scale 2.0 is "mainly useful for offline rendering" (Godot 4.8) [official] — [3D antialiasing](https://docs.godotengine.org/en/stable/tutorials/3d/3d_antialiasing.html)

**Hardware ray tracing**
- RenderingDevice exposes acceleration-structure and ray-tracing-pipeline methods (`blas_create`, `tlas_create`, `raytracing_pipeline_create`, ...) marked "Experimental: This method may be changed or removed in future versions" (Godot 4.8) [official] — [RenderingDevice class docs](https://docs.godotengine.org/en/stable/classes/class_renderingdevice.html)
- The plumbing landed in 4.7 dev 1; the stated plan is "to expose an API for hardware ray tracing through our RenderingDevice first, and eventually use that API ... in the Forward+ renderer" (snippet) — [Phoronix on 4.7 dev 1](https://phoronix.com/news/godot-4.7-dev-1-vulkan-rt), [Godot priorities](https://godotengine.org/priorities/index.html)
- NVIDIA published an MIT-licensed Godot fork with real-time path tracing at GDC (13 Mar 2026); it is a fork because it "required low level changes to the rendering system and materials", is described as "very much a work in progress", and the active branch is named `nvidia-pt-dlss` [practitioner press: GameFromScratch; repo metadata] — [GameFromScratch](https://gamefromscratch.com/nvidia-release-rtx-powered-godot-fork/), [NVIDIA-RTX/godot](https://github.com/NVIDIA-RTX/godot)

### Inferences
- Light shafts at the "is it video?" bar are unlikely from the stock fog at default settings: a 64x64x64 froxel grid stretched over a 3840x2160 view gives ~60-pixel-wide froxels. Raising `volume_size`/`volume_depth` helps but cost grows cubically; a custom ray-marched shaft pass (compositor effect sampling the shadow map, or projected-texture shafts) is the more probable route. This is my reasoning from the documented defaults plus StraySpark's remark, not something a source states for underwater use.
- Jellyfish are the worst case for this renderer: alpha-blended, overlapping, refractive, moving. Per-object sorting, no OIT, refraction that cannot see other transparent objects, and upscalers without transparency masks all bite at once. Alpha hash + TAA, or additive/premultiplied blending (order-independent by nature), are the practical workarounds.
- The official statement that TAA ghosts on skinned meshes is directly relevant to the ~20 hero animals, and FSR 2.2 inherits the same motion-vector inputs.
- With an NVIDIA-only hardware set, the absence of DLSS in mainline is a real loss for thin geometry (fins, seagrass, coral branches) at 4K; getting it means building a fork (bekaIva or NVIDIA's) and maintaining it.

### Gaps
- No source describes how FSR 2.2 or TAA in Godot behaves specifically on thin geometry at 4K; the docs are silent on thin geometry. Needs a local test.
- The 4.8 release page mentions an experimental "multi-layer projection camera ... custom camera projections" feature (as summarised by the fetch tool), but I found no corresponding method in the 4.8 `Camera3D` or `RenderingServer` class docs (`camera_set_frustum`, `camera_set_xr_projections` are the only projection setters). The exact API is unverified.
- The NVIDIA fork's README details (base version, whether transparency, volumetric fog, MultiMesh and skinning are supported under path tracing, GPU requirements) could not be retrieved.
- HDR: no source found on whether HDR output is usable for offscreen/SubViewport capture into an HEVC Main10 stream; the 4.7 feature is described as window output.

---

## 2. Crowds: 5,000-10,000 fish and ~20 skinned hero animals driven from external data

### Takeaway
One MultiMesh with per-instance custom data and a vertex-shader swim animation is the documented Godot answer and is designed for exactly this count; the whole instance buffer can be replaced in a single `multimesh_set_buffer` call per frame, which suits snapshot data from Python. The 4.8 shader source shows MultiMesh instances and time-based vertex animation do get motion vectors. No measured numbers exist in the docs for 10,000 per-frame updates, and nothing was found on per-frame bone-pose driving cost.

### Cited Findings
- The official tutorial animates "thousands" of fish with one MultiMeshInstance3D plus vertex-shader motion (side-to-side, pivot, wave, twist) and per-instance phase/speed from `INSTANCE_CUSTOM`; it argues against skeletons for crowds because bones "are animated on the CPU". It gives no frame rates or instance counts, and is flagged work-in-progress/possibly outdated (Godot 4.8 docs) [official] — [Animating thousands of fish](https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- The same page warns that updating every instance transform each frame from script "will be faster than moving thousands of MeshInstance3Ds per frame, it'll still likely be slow", and points to GPUParticles3D for per-fish movement on the GPU [official] — [Animating thousands of fish](https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- `RenderingServer.multimesh_set_buffer()` sets "the entire data ... at once" (transforms, colours, custom data) from one float array; "the array can be created with multiple threads, then set in one call"; "for a few thousands, GDScript should be fine"; other languages "may be more efficient for millions of objects" (Godot 4.8) [official] — [Optimization using MultiMeshes](https://docs.godotengine.org/en/stable/tutorials/performance/using_multimesh.html), [RenderingServer.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/RenderingServer.xml)
- Per-instance custom data is 4 floats, 32-bit each in Forward+; `custom_aabb` "prevents costly runtime AABB recalculations"; `visible_instance_count` draws a subset without resizing; `multimesh_set_buffer_interpolated` takes current and previous data (Godot 4.8) [official] — [MultiMesh.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/MultiMesh.xml), [RenderingServer.xml](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/RenderingServer.xml)
- Motion vectors: in the 4.8 Forward+ scene shader the motion-vector path re-runs the vertex function with the previous frame's time (`global_time = scene_data_block.prev_data.time`), the instance's `prev_transform`, and a `multimesh_motion_vectors_previous_offset` into the previous MultiMesh buffer (Godot 4.8) [official source] — [scene_forward_clustered.glsl @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/servers/rendering/renderer_rd/shaders/forward_clustered/scene_forward_clustered.glsl)
- History: an old bug (4.0 beta / 4.1 dev era) had TAA erroring with duplicated MultiMeshes [PR/issue] — [Issue #67287](https://github.com/godotengine/godot/issues/67287); Godot "didn't properly calculate motion vectors for moving objects until Godot 4.2" (snippet) — [Rendering priorities, Sept 2024](https://godotengine.org/article/rendering-priorities-september-2024/)
- A case where motion vectors are wrong: vertex positions derived from world position in a shader "will not write to the motion vector buffer" (Terrain3D, a widely used extension) [practitioner] (snippet) — [Terrain3D issue #302](https://github.com/TokisanGames/Terrain3D/issues/302)
- Forum complaint (Oct 2024, Godot 4.3 era) that "GPU instancing lacks frustum culling" i.e. a MultiMesh is culled as one object [forum: Armynator, shows Unity HDRP familiarity] — [Photorealism thread](https://forum.godotengine.org/t/does-godot-really-have-the-power-to-create-photorealistic-games/85467)
- 4.8: C# now requires .NET 10 and "C++/C# interop overhead is reduced"; new `BoneSpaceAdjuster3D` and `skin_scale` on Skeleton3D bones (Godot 4.8) [official] — [Godot 4.8 release page](https://godotengine.org/releases/4.8/)
- GDExtension interface is defined in JSON since 4.6; LibGodot lets 4.6+ be compiled as an embeddable library on desktop (Godot 4.6) [official] — [Godot 4.6 release page](https://godotengine.org/releases/4.6/), [Godot priorities](https://godotengine.org/priorities/index.html)

### Inferences
- The architecture in the brief (Python sends position, orientation, speed, swim phase per animal) maps directly onto `multimesh_set_buffer`: 12 floats of transform + 4 floats of custom data per fish = 16 floats, so 10,000 fish is a 160,000-float (640 KB) array per frame. Receiving a socket buffer and handing it to the RenderingServer is a memcpy-scale job; GDScript can pass a `PackedFloat32Array` without a per-instance loop, so the language choice should not matter for the school. This is my arithmetic; no source benchmarks it.
- Because the motion-vector pass uses the previous MultiMesh buffer and previous time, a swim phase carried in custom data should yield correct velocities as long as the shader computes deformation from instance data and time only (not from world position, per the Terrain3D caveat). Needs a visual test with TAA/FSR2 on.
- One MultiMesh per species per view-independent world is fine, but since a MultiMesh is culled as a unit, 10,000 fish spread through the tank will all be submitted to both views regardless of visibility; LOD per instance must be done by hand (several MultiMeshes by distance band) or in the vertex shader.
- Vertex animation textures are not a built-in feature; they would be a custom shader sampling a float texture (the MultiMesh docs mention "floating-point textures" as an option) plus an offline bake step in Blender or similar.
- Hero animals: 20 Skeleton3D rigs is a small count; the documented concern about CPU bones is about thousands. The official TAA note about skinned-mesh ghosting is the bigger risk than pose-setting cost.

### Gaps
- No benchmark found for 5,000-10,000 MultiMesh instances with full-buffer updates at 60 Hz in Godot 4.6-4.8, in any language.
- Nothing found on the cost of setting bone poses from external data each frame (`Skeleton3D.set_bone_pose_*`) or on GDScript vs C# vs GDExtension for that; untested.
- Whether MultiMesh shadows for 10,000 animated instances in two 4K views are affordable is unmeasured.

---

## 3. Editor-free workflow in practice

### Takeaway
Godot is the most text-and-CLI-friendly of the mainstream engines: scenes, resources, shaders and project settings are plain text, and import/export run from the command line. But the editor binary is still required as a CLI tool for `--import`, headless runs can report success when they failed, runtime-loaded assets skip the import pipeline's optimisations, and there is no documented hot-reload path in a running game without the editor. First-hand agent-driven reports from 2026 say the loop works for logic and UI and that visual verification needs screenshots.

### Cited Findings
- `--import`: "Starts the editor, waits for resources to import, then quits" (implies `--editor --quit`); `--export-release <preset> <path>`, `--export-debug`, `--export-pack` (PCK or ZIP); `--script` runs a SceneTree/MainLoop script; `--headless` "prevents a window from spawning while the project is exporting" (Godot 4.8) [official] — [Command line tutorial](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html)
- "Reliable headless command line export" is still listed as a core priority: there are "some issues that prevent it from working flawlessly" [official] — [Godot priorities](https://godotengine.org/priorities/index.html)
- Runtime loading without import: `Image.load_from_file` and `load_*_from_buffer` (JPG, KTX, PNG, SVG, TGA, WebP, EXR) then `ImageTexture.create_from_image`; glTF via `GLTFDocument.append_from_file` + `generate_scene`; FBX via `FBXDocument` (load-only, since 4.3). You must call `Image.generate_mipmaps()` yourself. The docs warn runtime loading is "less efficient and doesn't allow benefiting from Godot's resource handling functionality" (Godot 4.8) [official] — [Runtime file loading and saving](https://docs.godotengine.org/en/stable/tutorials/io/runtime_file_loading_and_saving.html)
- Import-time features with no runtime equivalent mentioned: the roughness limiter that reduces specular aliasing "runs on import"; 4.8's alpha-test-coverage-preserving mipmaps is an Import dock option (Godot 4.8) [official] — [3D antialiasing](https://docs.godotengine.org/en/stable/tutorials/3d/3d_antialiasing.html), [Godot 4.8 release page](https://godotengine.org/releases/4.8/)
- Shader determinism: 4.8 makes shader float formatting deterministic so shader cache hashes match across platforms (Godot 4.8) [official] — [Godot 4.8 release page](https://godotengine.org/releases/4.8/)
- Hot reload: as of Godot 4.6 the *editor* "needs to get focus before reloading gdshader" after an external edit [forum] (snippet) — [Forum: auto reload gdshader](https://forum.godotengine.org/t/can-auto-reload-gdshader-on-external-change-without-focus/138368). `load()` of a changed file returned the cached copy for one user [forum] (snippet) — [Forum: reload files at runtime](https://forum.godotengine.org/t/how-to-reload-update-files-at-runtime/82673)
- Compositor effects compile their shaders at run time (the tutorial's example does so), so compute passes can be rebuilt in a live process (Godot 4.8) [official] — [Compositor tutorial](https://docs.godotengine.org/en/stable/tutorials/rendering/compositor.html)

**First-hand reports of no-GUI and agent-driven use (see also section 9)**
- ABA Games (well-known indie developer; 1 Mar 2026; Godot 4.6.1 on Linux/WSL2 with Codex CLI): `.tscn` and `project.godot` are plain text and editable by an agent; `--headless` and `--export-release` cover build/export with no MCP server needed; problems were unwritable default user-data directories in a sandbox (fixed by redirecting XDG paths), text feedback being insufficient for a spatial bug until a debug-draw screenshot was supplied, and "Fully reproducing complex engine behavior in a headless environment is hard" [practitioner, credible, small 2D project] — [dev.to: Godot is well suited for AI coding agents](https://dev.to/abagames/godot-is-well-suited-for-game-development-with-ai-coding-agents-2lcm)
- Isaac Dedini (developer blog; 4 Mar 2026; version not stated): built a full UI through Claude Code "editing scene files and scripts in the terminal"; what made it work was a step-based test runner, screenshots the agent inspects, a grid overlay as a shared coordinate system, and a file-based command queue to the running game; weaknesses were that "runtime errors only surface when you navigate to the affected scene", long scripted chains were unreliable, and reload was manual [practitioner, credible, UI-only scope] — [Claude Code as a Godot Editor](https://vivecuervo7.github.io/dev-blog/p/claude-code-godot)
- Jakub_Hubner (Godot forum; 26 Oct 2026; measured on 4.4.1, 4.5.2, 4.6.3, 4.7.2, Windows and Linux; corroborated by a second poster): a reproducible list of headless runs that exit 0 despite failing, e.g. `--import` with a hard syntax error prints nothing on 4.5+; a scene whose script fails to parse runs "as a bare node"; a fresh clone run before `--import` gives false "Could not find type" errors; `--check-only --script` gives false failures when scripts reference autoloads; a non-existent flag is silently ignored. Advice: judge runs by log content plus exit code, import once before any check [practitioner, high credibility for the specific cases since reproducible; author also promotes his own tool kit] — [Forum: things that exit 0 in headless](https://forum.godotengine.org/t/things-that-exit-0-in-godot-4-headless-even-though-they-failed-measured-reproducible/145990)
- Lasse Edsvik (Swell water system; Nov 2026; Godot 4.7.2/4.8 betas): says Claude wrote much of the code under his direction, with a large automated test suite [practitioner, self-report] — [Forum: Swell](https://forum.godotengine.org/t/swell-a-free-water-system-for-godot-4-7-2-some-4-8-features/146916)
- MCP/agent tooling exists in quantity (live-editor bridges and file-based headless servers) but the listings are project READMEs, not evaluations — [hybridindie/godot-mcp](https://github.com/hybridindie/godot-mcp), [hi-godot/godot-ai](https://github.com/hi-godot/godot-ai), [godot-mcp-runtime](https://mcpservers.org/servers/erodenn/godot-mcp-runtime)

### Inferences
- For this project the cleanest reproducible setup avoids most of the import system: build the scene tree from a script at start-up, load glTF and textures at run time, write materials as `.gdshader` text. The cost is doing by hand what import does (mipmaps, VRAM compression via pre-compressed KTX, roughness limiting, LODs), and that list is not fully documented.
- No export step is strictly needed: the ~70 MB editor binary can run a project directory directly (`--path`), which avoids the 1.35 GB export-templates download. The editor build has debugging enabled, so a release export template would run faster; I did not find a number for the difference.
- Live tuning without the editor has to be built: a socket or file-watch command channel that reassigns shader text and material parameters in the running process. The Compositor tutorial's run-time shader compilation and Dedini's command-queue pattern show this is ordinary practice, but no source documents it as a supported hot-reload feature.
- Every agent-run headless check needs log scraping, per the Jakub_Hubner findings; otherwise agents will report false passes.

### Gaps
- No source lists exactly what is lost by loading glTF at run time versus importing (LOD generation, shadow meshes, tangent generation, lightmap UV2, VRAM compression). The docs page is silent.
- No first-hand report found of an agent-built *high-fidelity 3D* Godot project with no editor use; all the reports found are 2D, UI, or tool/addon work. A forum post titled "Post-mortem of my failed attempt to vibe-code a metroidvania game" exists but was not read.
- Typical iteration times (cold start, shader recompile at 4K scenes) were not found as measurements; "quick load times" appears only as forum opinion.

---

## 4. Offscreen multi-view, GPU selection, and getting frames to NVENC

### Takeaway
Two 4K SubViewports with asymmetric-frustum cameras in one process is standard Godot. True headless rendering is not: `--headless` disables rendering entirely, so a real (non-minimised) window or a registered "additional output" is required. GPU choice is `--gpu-index`, implemented in driver-agnostic code. The weak point is frame egress: the documented readback path is officially described as potentially prohibitive for real time at large sizes, and the zero-copy path (native D3D12/Vulkan texture handle into NVENC) is possible through the API but means writing and maintaining a native extension; one third-party addon does in-process NVENC but only for the root viewport and is marked unstable.

### Cited Findings

**Off-axis projection**
- `Camera3D` has `PROJECTION_FRUSTUM` with `frustum_offset` and `set_frustum(size, offset, near, far)`: "This mode allows adjusting frustum_offset to create 'tilted frustum' effects" (Godot 4.8) [official] — [Camera3D class docs](https://docs.godotengine.org/en/stable/classes/class_camera3d.html)
- A forum user wanting a custom principal point was told the only way is `Camera3D.set_frustum()` [forum] (snippet) — [Forum: custom principal point](https://forum.godotengine.org/t/godot-4-is-it-possible-to-set-a-custom-principal-point-off-center-projection-for-camera3d/131725)
- 4.8 release notes describe experimental custom camera projections aimed at portals and mirrors (Godot 4.8) [official, API not located, see Gaps in section 1] — [Godot 4.8 release page](https://godotengine.org/releases/4.8/)
- TAA, MSAA, screen-space AA and 3D scaling are per-Viewport properties (`use_taa`, `msaa_3d`, `screen_space_aa`, `scaling_3d_mode`, `scaling_3d_scale`, `fsr_sharpness`), so each SubViewport carries its own settings; the project setting applies only to the root viewport (Godot 4.8) [official] — [Viewport.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/Viewport.xml), [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml)

**Headless and hidden windows**
- `--headless` is `--display-driver headless --audio-driver Dummy`; the source comment reads "enable headless mode (no audio, no rendering)" (Godot 4.8) [official source] — [main.cpp @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/main/main.cpp), [Command line tutorial](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html)
- User confirmation: "with --headless, the rendering server is now 'Dummy', so I don't have any image" [forum] — [Q&A: Godot 4 --headless is not Godot 3 --no-window](https://ask.godotengine.org/150510/godot-headless-not-same-godot-window-cant-render-the-backend)
- The main loop only draws when `DisplayServer.can_any_window_draw() || DisplayServer.has_additional_outputs()`; on Windows `can_any_window_draw()` returns true if any window is not minimised (Godot 4.8) [official source] — [main.cpp @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/main/main.cpp), [display_server_windows.cpp @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/platform/windows/display_server_windows.cpp)
- `DisplayServer.register_additional_output(object)`: "This can be used to prevent Godot from skipping rendering when no normal windows are visible" (added for XR in 4.3 via PR #94412) (Godot 4.8) [official] — [DisplayServer.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/DisplayServer.xml), [PR #94412](https://github.com/godotengine/godot/pull/94412)
- Conflicting report: a commenter on that PR said registering an additional output with a plain Object "still froze in OBS when the window was minimized" in a non-XR scene; a proposal for a project setting to keep drawing while minimised (#1931) is still open [PR/issue] — [PR #94412](https://github.com/godotengine/godot/pull/94412), [Proposal #1931](https://github.com/godotengine/godot-proposals/issues/1931)
- A user reported that minimising or switching workspaces froze viewport output until restore [forum] (snippet) — [Q&A: rendering without game window](https://ask.godotengine.org/t/normal-rendering-without-game-window-for-ai-training/4980)

**GPU selection**
- Flag: `--gpu-index <device_index>`: "Use a specific GPU (only available on the Forward+/Mobile renderers; run with --verbose to get a list of available devices)" (Godot 4.8) [official] — [main.cpp @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/main/main.cpp)
- Implementation is in the shared `RenderingDevice::initialize`, which enumerates devices from whichever context driver is active (Vulkan or D3D12), honours the index if in range (otherwise warns and auto-selects by device type, preferring devices that can present to the main window) (Godot 4.8) [official source] — [rendering_device.cpp @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/servers/rendering/rendering_device.cpp)
- Conflicting/qualifying: a forum answer says to use `--gpu-index N` "if using Vulkan"; another (Godot 4.7) notes the renderer must be initialised at start so switching GPU needs a restart; on Linux one user's index selected llvmpipe (software) [forum] (snippets) — [Forum: force correct GPU](https://forum.godotengine.org/t/how-can-i-force-editor-to-use-correct-gpu/26409), [Forum: GPU selector](https://forum.godotengine.org/t/try-to-make-a-gpu-selector-in-godot/142387)
- Windows driver choice: `rendering/rendering_device/driver.windows` = `vulkan` or `d3d12`; new projects default to D3D12 since 4.6; `--rendering-driver` overrides (Godot 4.8) [official] — [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml)

**Frame export**
- `RenderingDevice.texture_get_data`: "This method will block the GPU from working until the data is retrieved." `texture_get_data_async`: the callback fires after a delay equal to the frame queue size (default 2 frames), and "Downloading large textures can have a prohibitive cost for real-time" even when asynchronous; staging-buffer settings trade memory for transfer speed (Godot 4.8) [official] — [RenderingDevice class docs](https://docs.godotengine.org/en/stable/classes/class_renderingdevice.html), [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml)
- Native handles: `get_driver_resource(DRIVER_RESOURCE_TEXTURE, rid, 0)` returns `ID3D12Resource` on D3D12 or `VkImage` on Vulkan; `DRIVER_RESOURCE_LOGICAL_DEVICE` gives `ID3D12Device`/`VkDevice`; `DRIVER_RESOURCE_COMMAND_QUEUE` gives `ID3D12CommandQueue`/`VkQueue`. The older `texture_get_native_handle` is deprecated; it was "meant for third-party APIs, mostly through GDExtension" (Godot 4.8) [official] — [RenderingDevice class docs](https://docs.godotengine.org/en/stable/classes/class_renderingdevice.html)
- `texture_create_from_extension` wraps an existing Vulkan image so "Godot [can] render onto foreign images" (documented for Vulkan) (Godot 4.8) [official] — [RenderingDevice class docs](https://docs.godotengine.org/en/stable/classes/class_renderingdevice.html)
- Movie Maker mode is non-real-time (forces fixed FPS, "Not intended for capturing real-time gameplay"), writes OGV/AVI/PNG files; a custom `MovieWriter` (GDExtension recommended) can "pipe a stream through third-party software" (Godot 4.8) [official] — [Creating movies](https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html)
- Godot Game Stream (yearsyan; v0.1.0; updated 7 Sep 2026; LGPL-2.1+): in-process GPU capture and hardware encoding (NVENC/AMF/QSV, H.264 default, HEVC/AV1 optional) via a Rust GDExtension and FFmpeg; tested baseline Godot 4.6.2 Forward+; root viewport only, one stream, no audio; publisher marks it unstable; headless rendering is out of scope [third-party addon listing, not independently verified] — [Godot Asset Store: Godot Game Stream](https://store.godotengine.org/asset/yearsyan/godot-game-stream/)
- Godot Pixel Streaming (.NET GDExtension): WebRTC to browsers with hardware encoding, Windows x64 binaries (snippet) — [Asset Library #5242](https://godotengine.org/asset-library/asset/5242)
- spout-gd (you-win): Godot 4.5 Spout bindings with `SpoutViewport`; MPL-2.0; Windows only; the README example sends a Godot `Image` (which suggests a CPU-side copy); graphics-API support not stated [third-party repo] — [you-win/spout-gd](https://github.com/you-win/spout-gd)
- FFmpeg side: a July 2025 libav-user thread reports the `hevc_nvenc` wrapper did not accept D3D12 frames directly, while a reply says the NVENC SDK itself supports D3D texture surfaces (snippet) — [libav-user thread](https://ffmpeg.org/pipermail/libav-user/2025-July/013602.html)

### Inferences
- A generalised off-axis ("window into a world") projection needs only an asymmetric frustum with the camera oriented perpendicular to the screen plane, which `set_frustum` provides; arbitrary projection matrices are not required for the fixed-window use here.
- From the source, a small ordinary window that is never minimised keeps the render loop alive; `register_additional_output` is the intended API if no window should be visible, but the one negative report means it needs testing. Whether a D3D12/Vulkan swapchain can be created at all on a GPU with no monitor attached (and whether the device auto-selection's "present supported" test is bypassed by an explicit `--gpu-index`) is untested here; a dummy HDMI plug or virtual display is the usual fallback.
- Because `--gpu-index` is honoured in code shared by both drivers, it should work under D3D12 as well as Vulkan despite the forum wording; the index order may differ between drivers (enumeration order comes from the driver), so the launcher should resolve the index from `--verbose` output by adapter name.
- Raw readback for two 3840x2160 RGBA8 views at 60 fps is about 33 MB x 2 x 60 = 4 GB/s of GPU-to-CPU transfer plus the same again over a socket into WSL2. Given the official "prohibitive cost" warning, this path should be assumed non-viable at full rate until measured.
- The realistic zero-copy designs are: (a) a native GDExtension that takes the SubViewport colour texture's `ID3D12Resource` and feeds the NVENC SDK directly (NVENC D3D12 input) on the Windows side, emitting HEVC over loopback; or (b) rendering with the Vulkan driver and exporting the `VkImage` memory to CUDA on the Windows side. Either is custom native code against an API whose surroundings (Compositor, upscaler hooks) are still labelled experimental. Godot Game Stream is evidence the approach works in practice, but it would need extending to two SubViewports and hardening.
- Any path that captures a window (ffmpeg `ddagrab`, OBS) requires a real or virtual display at 7680x2160 or two 4K outputs and is subject to the minimise/occlusion behaviour above.

### Gaps
- No measurement found of `texture_get_data_async` throughput at 4K in Godot 4.6-4.8.
- No documentation found for running Forward+ with no display attached on Windows; no first-hand report of Godot rendering on a monitor-less GPU.
- Whether Godot Game Stream uses native texture handles (zero-copy) or readback is not stated on its listing; its source was not read.
- Shared-texture (DXGI shared handle / keyed mutex) support inside Godot's D3D12 driver for cross-process sharing: nothing found.

---

## 5. Footprint, toolchain and licence

### Takeaway
The footprint is small: a ~70 MB editor download that also serves as the CLI and runtime, against the tens of gigabytes that prompted this research. Export templates are a 1.35 GB download only if exporting, and are avoidable. Native extension work needs a C++ (or Rust) toolchain; cross-compiling godot-cpp from Linux to Windows with MinGW is possible but not covered by the current docs page and has a history of user trouble.

### Cited Findings
- Godot 4.8-stable release assets (published 10 Dec 2026): Windows x86_64 editor zip 70.0 MB; Windows .NET editor zip 101.3 MB; Linux x86_64 editor zip 67.0 MB; all-platform export templates TPZ 1,351 MB (.NET: 1,184 MB). For comparison 4.7.1: 84.2 MB / 114.8 MB / 76.1 MB / 1,280 MB; 4.6: 79.4 MB / 109.2 MB / 71.4 MB / 1,252 MB [official release assets, sizes read from the GitHub API] — [Godot 4.8-stable release](https://github.com/godotengine/godot/releases/tag/4.8-stable), [4.7.1-stable](https://github.com/godotengine/godot/releases/tag/4.7.1-stable), [4.6-stable](https://github.com/godotengine/godot/releases/tag/4.6-stable)
- 4.7 added an export-template downloader that fetches templates for individual platforms/architectures instead of all (Godot 4.7) [official] — [Godot 4.7 release page](https://godotengine.org/releases/4.7/)
- Editor binaries "include editor-only functionality and are compiled with debugging enabled, which makes them larger compared to export template binaries" (snippet) — [Godot binary size history](https://godot-size-history.github.io)
- Licence: MIT for the engine (also for NVIDIA's fork) [official/third-party] — [NVIDIA-RTX/godot](https://github.com/NVIDIA-RTX/godot), [GameFromScratch](https://gamefromscratch.com/nvidia-release-rtx-powered-godot-fork/)
- godot-cpp build: "it is generally sufficient to install SCons, and simply run it in the project directory"; the docs recommend CI (godot-cpp-template's GitHub workflow) for multi-platform binaries and do not document Linux-to-Windows cross-compilation (Godot 4.8) [official] — [godot-cpp SCons docs](https://docs.godotengine.org/en/stable/tutorials/scripting/cpp/build_system/scons.html)
- Engine docs say Linux/macOS users cross-compiling for Windows need MinGW-w64, and only x86_64/x86_32 are supported for MinGW cross-compiling (snippet; older doc versions) — [Compiling for Windows](https://docs.godotengine.org/en/4.2/contributing/development/compiling/compiling_for_windows.html)
- Users have reported godot-cpp MinGW cross-builds producing a `.so` instead of a `.dll` [forum] (snippet) — [Q&A: mingw-w64 cross compile a plugin](https://godotengine.org/qa/146463/mingw-cross-compile-plugin-linux-environment-windows-running)
- VRAM: a Godot project "with full rendering" uses 200-500 MB of VRAM versus 2-6 GB for an equivalent Unreal project (Godot 4.6) [practitioner: StraySpark; figure given without method] — [StraySpark](https://www.strayspark.studio/blog/godot-46-rendering-deep-dive-ssr-lightmapper-performance)
- Grové's same-game-twice comparison (May 2026) found Godot "smaller, faster, and quicker to load than Unity" [practitioner via PC Gamer; a small horror game, workflow not rendering] — [PC Gamer](https://www.pcgamer.com/gaming-industry/game-development/a-game-developer-compared-godot-and-unity-by-making-the-same-game-in-both-engines-and-hes-found-a-clear-winner/)

### Inferences
- Engine plus project tooling fits comfortably in the repo workspace on both machines (well under 200 MB without export templates), which directly answers the 100 GB objection.
- A frame-export GDExtension that touches D3D12 and the NVENC SDK is most safely built with MSVC on the Windows side of each machine (both are Windows hosts with WSL); MinGW cross-builds from WSL are plausible for plain godot-cpp code but unproven for D3D12/NVENC interop. Rust (as Godot Game Stream uses) is an alternative toolchain.
- Needing a fork for DLSS or path tracing would change the footprint story: building the engine from source means the full C++ toolchain and a multi-gigabyte build tree on both machines.

### Gaps
- Size of the single Windows release export template inside the TPZ was not extracted.
- No authoritative current statement found that godot-cpp 4.8 cross-compiles cleanly from Linux to Windows.

---

## 6. Evidence of achieved realism

### Takeaway
There is good-looking realistic work in Godot 4 (Road to Vostok, PVKK, the Bistro demo, individual forest and interior scenes) but I found no photorealistic underwater or aquarium piece in Godot at all, only stylised water systems and caustics demos. No evidence was found of anyone running a near-photoreal Godot scene at 4K60 on RTX 4060 / 5070 Ti class hardware; the few numbers that exist are 1080p or from an RTX 5090.

### Cited Findings
- Road to Vostok: solo developer ported from Unity to Godot (615 hours); PC Gamer: "looking really good after switching engines" [press + developer self-report] — [PC Gamer](https://pcgamer.com/hardcore-survival-shooter-road-to-vostok-is-looking-really-good-after-switching-engines-from-unity-to-godot), [Developer's Patreon](https://www.patreon.com/posts/90960806)
- PVKK (Bippinbits): forum users said it "did look like Unreal" at Gamescom 2024 [forum] — [Photorealism thread](https://forum.godotengine.org/t/does-godot-really-have-the-power-to-create-photorealistic-games/85467)
- Bistro Demo Tweaked (Jamsers): "showcasing lighting and high quality assets"; also used by NVIDIA as a test scene for its path-tracing fork [third-party repo] (snippet) — [Bistro-Demo-Tweaked](https://github.com/Jamsers/Bistro-Demo-Tweaked), [GameFromScratch](https://gamefromscratch.com/nvidia-release-rtx-powered-godot-fork/)
- Forest scene by ToniMacaroniy: steady 60 fps, about 170 fps uncapped on an RTX 3080 (resolution and Godot version not given in the excerpt) [press] (snippet) — [80.lv](https://80.lv/articles/godot-developer-showcased-impressive-forest-scene-demo)
- Other cited showcases: a bodycam-style FPS map — [YouTube](https://www.youtube.com/watch?v=IKYUA_SvCFk); passivestar's realistic interiors — [X profile](https://x.com/passivestar_); "Decay" by cybereality — [itch.io](https://cybereality.itch.io/decay-a-real-time-experience/comments); Godot 2026 showreel with a record 422 submissions — [Forum](https://forum.godotengine.org/t/godot-2026-showreel/147522) [forum-cited; not reviewed frame by frame]
- Underwater specifically: Swell (in development, release expected Q1 2027, Godot 4.7.2+, Forward+ desktop only) offers underwater fog, caustics, god rays and the surface from below; it is a surface simulation; on a GTX 1070 Ti at 1440p High with 67% scale + FSR 1 the median was 45 fps in a debug build [practitioner self-report] — [Forum: Swell](https://forum.godotengine.org/t/swell-a-free-water-system-for-godot-4-7-2-some-4-8-features/146916)
- Underwater specifically: a caustics demo with an underwater camera mode — [paddy-exe/godot-realtimecaustics](https://github.com/paddy-exe/godot-realtimecaustics); a stylised water tool with underwater fog, tint and sun rays — [80.lv](https://80.lv/articles/create-beautiful-stylized-water-easily-with-this-godot-tool/) (snippets)
- Performance data points: StraySpark (1080p, Godot 4.6): city street with 200 dynamic lights, volumetric fog and SSR at 74 fps on RTX 4070 and 49 fps on RTX 3060; interior archviz with baked lightmaps, SSR, volumetric fog at 102 fps on RTX 3060; forest with 3,000 trees and 50,000 grass instances at 89 fps on RTX 4070 [practitioner; scenes and method not published] — [StraySpark](https://www.strayspark.studio/blog/godot-46-rendering-deep-dive-ssr-lightmapper-performance)
- Performance data point: an RTS project on Godot 4.7 Forward+ at 4K max settings (VoxelGI, SSIL, volumetric fog, FSR2) averaged 11.8 ms (84.6 fps) on an RTX 5090 [forum self-report] (snippet) — [Forum: 2.5D Europe](https://forum.godotengine.org/t/2-5d-europe-working-title-medieval-england-rts-from-2-5d-sprites-to-full-3d-in-godot-4-c/145737)

### Inferences
- Scaling StraySpark's 1080p figures by pixel count (4K is 4x, two views is 8x) puts an RTX 4070 at roughly 9-11 fps-equivalent for their heavier scenes across two native 4K views. That is a crude pixel-rate extrapolation, but it says two native 4K60 views with volumetrics on an RTX 4060 is out of reach, and a 5070 Ti/5080 would need upscaling from roughly 1440p per view. With only FSR 2.2 available in mainline, the upscaled image quality on thin geometry is the open question.
- The absence of any photoreal underwater Godot reference means this project would be setting the precedent rather than following one; the look would be built from custom shaders and passes rather than assembled from proven parts.

### Gaps
- No 4K60 measurement on RTX 4060 or 5070 Ti/5080 for any realistic Godot scene.
- No photoreal aquarium/underwater work in Godot 4 found; cannot cite a best-in-class example because none surfaced.
- Showcase videos were not viewed; quality judgements above are those of the cited sources.

---

## 7. Long-run stability and relevant renderer bugs

### Takeaway
I found no first-hand report of a Godot 4 installation running unattended for days (kiosk, museum, exhibit), in either direction. The relevant known risks are specific and documentable: D3D12 only became the Windows default in January 2026, the TAA implementation is officially incomplete, volumetric fog has documented temporal artefacts, and rendering stops if every window is minimised.

### Cited Findings
- D3D12 became the default for new Windows projects in 4.6 "for more stable driver support"; Vulkan remains selectable and each can fall back to the other (Godot 4.6/4.8) [official] — [Godot 4.6 release page](https://godotengine.org/releases/4.6/), [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml)
- Rationale given in the proposal: Godot "runs into many driver bugs when using Vulkan on Windows" [PR/issue] (snippet) — [Proposal #12234](https://github.com/godotengine/godot-proposals/issues/12234)
- NVIDIA driver 572.16+ caused graphical glitches under Vulkan that Godot could not work around; advice was to roll back or switch to D3D12 (early 2025) [forum] (snippet) — [Forum: graphical glitches](https://forum.godotengine.org/t/graphical-glitches-issue-102219/101727)
- A June 2026 forum question asking whether D3D12 fixes Vulkan device-lost errors and flicker received no replies [forum] — [Forum: D3D12 vs Vulkan stability](https://forum.godotengine.org/t/godot-4-6-3-pure-2d-windows-d3d12-vs-vulkan-stability-hardware-compatibility/140257)
- 4.7.1 rendering fixes include "a previous transform being remembered for two frames after an instance stops moving" and flickering lighting on non-uniformly scaled meshes (Godot 4.7.1, 14 Jul 2026) [official] — [4.7.1 maintenance release](https://godotengine.org/article/maintenance-release-godot-4-7-1/)
- 4.8 RC fixes include "shaders not getting recompiled when the cache fails to load" (snippet) — [4.8 RC 3](https://godotengine.org/article/release-candidate-godot-4-8-rc-3)
- TAA: "implementation is not complete yet"; fog: flicker, ghosting, banding (see section 1) (Godot 4.8) [official] — [ProjectSettings.xml @4.8-stable](https://github.com/godotengine/godot/blob/4.8-stable/doc/classes/ProjectSettings.xml), [Volumetric fog docs](https://docs.godotengine.org/en/stable/tutorials/3d/volumetric_fog.html)
- Memory growth reports are usually traced to project code or specific nodes, e.g. dynamically resizing fonts in RichTextLabel growing from ~100 MB past 1 GB [forum] (snippet) — [Forum: RichTextLabel leak](https://forum.godotengine.org/t/how-to-debug-a-memory-leak-caused-by-dynamically-resizing-font-in-richtextlabel/84562)
- The engine's own assessment of its diagnostics: "Right now Godot's debugging and profiling tools are relatively basic and unpolished"; `--accurate-breadcrumbs` (for locating GPU resets) is Vulkan only [official] — [Godot priorities](https://godotengine.org/priorities/index.html), [Command line tutorial](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html)
- Road to Vostok is said by one Steam user to suffer "rendering glitches that would already have been sorted by the Unity engine long time ago" [forum: single unverified user opinion, low credibility] — [Steam discussion](https://steamcommunity.com/app/1963610/discussions/0/4629233756626052446)

### Inferences
- The simulation living outside the renderer helps: a watchdog can restart the Godot process and it rejoins from the next snapshot, so renderer uptime need not be perfect. Start-up being quick (footprint and load-time reports in section 5) makes that cheap.
- With no kiosk evidence either way, a multi-day soak on the target GPU is the only way to know; the project should treat D3D12 vs Vulkan as a switchable setting during that soak.

### Gaps
- No kiosk/exhibit/unattended-installation reports for Godot 4 found (searched for kiosk, museum, exhibit, installation, long uptime).
- A forum thread about an idle game closing when left overnight surfaced in search results but I could not tie the quote to a specific URL or a confirmed cause.
- No D3D12-specific long-run bug list (device removed, VRAM growth) found for 4.6-4.8.

---

## 8. Rendering roadmap for 2027

### Takeaway
Releases arrive roughly every five to six months, so 4.9 is plausible around mid-2027, but none of the items that matter most here has a committed date. Custom upscalers (the route to DLSS), the SDFGI replacement, and use of hardware ray tracing by the renderer are all open or stalled; OIT is not on the list.

### Cited Findings
- Release cadence: 4.6 on 26 Jan 2026, 4.7 by 23 Jun 2026, 4.8 on 10 Dec 2026 [official] — [4.6-stable](https://github.com/godotengine/godot/releases/tag/4.6-stable), [Digital Production on 4.7](https://digitalproduction.com/2026/06/23/godot-4-7-turns-up-hdr/), [4.8-stable archive](https://godotengine.org/download/archive/4.8-stable/)
- Published rendering priorities: (1) overhaul SDFGI (PR "Upgrade SDFGI to HDDAGI"); (2) "Some post-processing effects are currently a weak spot in Godot's renderer", with motion blur and SSR overhaul and contact shadows as the linked work; (3) a rendering compositor for pass order and custom upscalers; (4) better graphics debugging; (5) shader templates to override built-in shaders; (6) a deferred renderer; (7) LightmapGI overhaul ("Baking times are slower than we want"); (8) WebGPU [official] — [Godot priorities](https://godotengine.org/priorities/index.html)
- HDDAGI PR #86267 is an open draft; maintainers called the timeline "uncertain at best"; it was locked in Dec 2024; known problems included device-lost on Intel and broken volumetric-fog GI injection [PR/issue] — [PR #86267](https://github.com/godotengine/godot/pull/86267). A LinkedIn post claims another contributor has picked the branch up [low credibility] (snippet) — [LinkedIn](https://bd.linkedin.com/in/shoaibibnaomar)
- Custom upscaler PR #114670 and FSR 3.1 PR #111631: both open, milestone 4.x (see section 1) [PR/issue] — [PR #114670](https://github.com/godotengine/godot/pull/114670), [PR #111631](https://github.com/godotengine/godot/pull/111631)
- Direction from Godot's co-founder (July 2024): a future "cinematic renderer" would be ray/path tracing only on a raster base, because "Hybrids like Unreal or Unity HDRP are far too much complexity"; no Nanite-like system is planned; no timeline given; Godot does not have Epic's ~150 graphics engineers [official person via press; dated] — [Wccftech](https://wccftech.com/godot-engine-creator-will-go-with-full-path-tracing-instead-of-a-lumen-like-hybrid-nanite-like-system-not-planned/)
- A GodotCon Amsterdam 2026 talk covered native hardware ray tracing exposed through RenderingDevice; a May 2026 interview stated "Godot doesn't use hardware ray tracing yet" (snippets) — [GodotCon talk](https://talks.godotengine.org/godotcon-ams-2026/talk/JDYVQ3/), [Imagination interview](https://blog.imaginationtech.com/designing-gpus-for-developers-a-conversation-with-godot)
- NVIDIA's path-tracing fork: no confirmed merge date into mainline (snippet) — [ziva.sh analysis](https://ziva.sh/blogs/godot-ray-tracing), [GameFromScratch](https://gamefromscratch.com/nvidia-release-rtx-powered-godot-fork/)
- Already landed in 4.8 and relevant: texture streaming, contact shadows, multi-bounce AO, animated projector atlases (Godot 4.8) [official] — [Godot 4.8 release page](https://godotengine.org/releases/4.8/)

### Inferences
- Planning should assume the 4.8 feature set. A mainline DLSS path depends on the upscaler API merging and then someone shipping a DLSS extension; that has slipped one release already (4.7 to 4.x).
- NVIDIA's fork is the wild card: for a fixed-window scene with a handful of lights, a path-traced Godot on a 5070 Ti/5080 could in principle leapfrog the raster renderer's GI and caustics limits, but it is an experimental fork with unknown support for transparency, volumetrics and instancing.

### Gaps
- No 4.9 dev snapshot or dated 2027 roadmap found (4.8 is two weeks old).
- No statement found on OIT, per-pixel transparency sorting, or volumetric fog resolution improvements being planned.

---

## 9. What independent third parties say (added at the coordinator's request)

### Takeaway
People who work in both Godot and Unreal/Unity HDRP consistently place Godot's raster renderer below Unreal's for realism (GI, shadows, volumetrics, geometry density, upscalers), while crediting it with being light, fast to iterate, hackable and cheap in VRAM; the dissenting view is that art direction and custom shaders matter more than the engine. I found no independent like-for-like benchmark of image quality or performance against another engine. First-hand no-GUI reports are positive about text formats and CLI and negative about silent failures and the need for visual checks.

### Cited Findings

**(1) Verdicts from practitioners with experience in Godot and another engine**
- StraySpark (studio that builds and sells tools for Unreal, Godot, Unity, Blender; 31 Mar 2026; Godot 4.6). Credibility: medium; cross-engine practitioners, but a vendor blog with a commercial interest in both ecosystems and no published test scenes. Worse than Unreal: "Lumen produces noticeably better lighting in most scenarios"; Nanite "is Unreal's biggest advantage and there is no equivalent in Godot"; Virtual Shadow Maps "outperform cascaded shadows"; volumetric fog "lacks fine detail up close"; transparency sorting "remains a pain point"; the shader language "has a lower complexity ceiling than Unreal's material editor"; no hardware ray tracing in 4.6. Better: one developer can understand the whole pipeline; 200-500 MB VRAM versus 2-6 GB; fast iteration "with no shader compilation stutter or PSO cache waits"; predictable per-feature cost. Overall: "Godot 4.6's rendering is more than sufficient. It is good." and Godot "does not need to match Unreal's rendering to be the right choice" — [StraySpark 4.6 deep dive](https://www.strayspark.studio/blog/godot-46-rendering-deep-dive-ssr-lightmapper-performance)
- StraySpark's 4.7 lighting guide: SDFGI and VoxelGI are usable "but neither matches what Unreal ships"; volumetrics "do not have the depth of Unreal's volumetric system" (snippet; same credibility caveats) — [StraySpark 4.7 lighting guide](https://www.strayspark.studio/blog/godot-4-7-3d-lighting-arealight3d-hdr-guide)
- Armynator (Godot forum, 3 Oct 2024, Godot 4.3 era; cites Unity HDRP features in detail). Credibility: low-medium; anonymous but technically specific; partly out of date. Photorealism: "In the current state absolutely not"; AAA only "if you add rendering features yourself in C++"; listed broken TAA, SDFGI breaking when the scene changes, missing compute features, instancing without frustum culling, no stencil buffer. Rebutted in the same thread by jesusemora (tessellation "obsolete", decals do work with PBR), and since then stencil support (4.5) and the SSR overhaul (4.6) have shipped; the TAA caveat is still in the 4.8 docs — [Photorealism thread](https://forum.godotengine.org/t/does-godot-really-have-the-power-to-create-photorealistic-games/85467)
- jesusemora (same thread, 7 Oct 2024; refers to own Unreal and Blender workflows). Credibility: low-medium. Godot lacks Unreal's ray/path-traced GI "(yet)"; VoxelGI suits small closed levels, SDFGI open areas; "realistic and 'cool' are not the same"; most weak-looking Godot scenes are set up badly (non-PBR materials, wrong ambient, no AA) — [Photorealism thread](https://forum.godotengine.org/t/does-godot-really-have-the-power-to-create-photorealistic-games/85467)
- Road to Vostok's developer (shipped the game in Unity, then ported to Godot). Credibility: high as a practitioner, but his own words on rendering quality versus Unity were not located; what is on record is "only minor painpoints" in the port and that he built rendering/optics/lighting test scenes to judge Godot for realistic FPS work — [Developer's Patreon](https://www.patreon.com/posts/90960806), [PC Gamer](https://pcgamer.com/hardcore-survival-shooter-road-to-vostok-is-looking-really-good-after-switching-engines-from-unity-to-godot)
- Thomas Grové (designer; built the same horror game in Unity and Godot; May 2026). Credibility: medium-high for workflow; does not address rendering quality. Godot was "smaller, faster, and quicker to load" — [PC Gamer](https://www.pcgamer.com/gaming-industry/game-development/a-game-developer-compared-godot-and-unity-by-making-the-same-game-in-both-engines-and-hes-found-a-clear-winner/)
- 2026 forum thread "Can Godot handle AAA fidelity in 2026 and future?" (June 2026). Credibility: low (opinions; one poster says they have worked on AAA games and that "no one here has worked on a AAA game with Godot"). Views: "you can make any shader you see on shadertoy in godot, and its very performant" and the built-in PBR is "pretty good" (hkv); the engine is unlikely to lead next-gen techniques, with DLSS and ray tracing named as future improvements (anon11910899); another thread says Unreal handles dense geometry and foliage "much better" (snippet) — [AAA fidelity thread](https://forum.godotengine.org/t/can-godot-handle-aaa-fidelity-in-2026-and-future/139635)
- The engine's own leadership agrees about the resourcing gap: Juan Linietsky said Godot does not have ~150 veteran graphics engineers and that hybrid renderers like Unreal's and HDRP's are too complex for the project to maintain (July 2024) [interested party, candid] — [Wccftech](https://wccftech.com/godot-engine-creator-will-go-with-full-path-tracing-instead-of-a-lumen-like-hybrid-nanite-like-system-not-planned/)
- Third-party investment signal: NVIDIA ported its path-tracing code to a Godot fork with help from two Godot rendering contributors (March 2026) [vendor action, not a verdict] — [GameFromScratch](https://gamefromscratch.com/nvidia-release-rtx-powered-godot-fork/)

**(2) Independent benchmarks or technical comparisons**
- None found that render a comparable scene in Godot and Unreal/Unity and compare image quality or frame rate. Forum users themselves note that "the best would be to have the exact same scene with same setup" and that Unity or Unreal "would likely win" a Bistro-style static lighting test [forum opinion] (snippet) — [Forum: Godot 4 vs Unity 2023](https://forum.godotengine.org/t/godot-4-vs-unity-2023-graphical-performance/74109)
- The official benchmark site tracks Godot against itself over time (including Sponza), not against other engines [official] (snippet) — [Godot Benchmarks](https://benchmarks.godotengine.org/)
- StraySpark's 4.5-vs-4.6 tables (section 6) are Godot-only, 1080p, and not like-for-like on SSR by their own admission [practitioner] — [StraySpark](https://www.strayspark.studio/blog/godot-46-rendering-deep-dive-ssr-lightmapper-performance)

**(3) First-hand reports of driving Godot with no GUI**
- Worked: plain-text scenes and settings, CLI export, script-run tests (ABA Games, 4.6.1); a whole UI built through an agent with a test runner, screenshots and a command queue (Dedini); a large addon largely written by an agent with an automated test suite (Edsvik) — [dev.to](https://dev.to/abagames/godot-is-well-suited-for-game-development-with-ai-coding-agents-2lcm), [Dedini blog](https://vivecuervo7.github.io/dev-blog/p/claude-code-godot), [Swell thread](https://forum.godotengine.org/t/swell-a-free-water-system-for-godot-4-7-2-some-4-8-features/146916)
- Did not work or needed guarding: exit code 0 on failed imports, unparsed scripts, unknown flags and un-awaited tests across 4.4-4.7 (Jakub_Hubner, corroborated by onpont); errors that only surface when a scene is visited (Dedini); headless tests passing while behaviour was visibly wrong, fixed only with a screenshot (ABA Games); official acknowledgement that headless export has "some issues" — [Forum: exit 0 list](https://forum.godotengine.org/t/things-that-exit-0-in-godot-4-headless-even-though-they-failed-measured-reproducible/145990), [Godot priorities](https://godotengine.org/priorities/index.html)
- One tool author argues against hand-editing `.tscn` because of "the fragility of hand-editing Godot's serialization format" and generates scenes through headless scripts instead [tool README, interested party] (snippet) — [godot-agent README](https://cdn.jsdelivr.net/gh/aigengame/godot-agent@main/README.md)
- Headless/kiosk installations: no first-hand reports found.

### Inferences
- Opinion divides on a consistent line. Those who compare feature lists against Unreal or HDRP say Godot's ceiling is lower today; those who emphasise authorship say a small, comprehensible renderer plus custom shaders gets further than the feature list suggests. For an aquarium, which is a bounded, art-directed scene with fixed cameras rather than an open world, the second argument has more force than usual: the commonly cited gaps of world streaming, Nanite-class geometry and large-scale dynamic GI matter little here. The gaps that do matter here are the less-discussed ones: transparency, volumetric light-shaft resolution, temporal stability on animated instances, and the lack of DLSS.
- Every "Godot is enough" verdict found is about games viewed in motion by players, not about fooling a viewer into thinking a fixed window is video. No third party has tested Godot against that bar.
- The no-GUI evidence base is real but shallow for this use: several credible 2026 reports, none for high-fidelity 3D scene building. The transferable lessons are concrete (log-based gating, screenshot verification, a command channel into the running process).

### Gaps
- No practitioner found who has shipped high-fidelity 3D in both Godot and Unreal and written a direct rendering comparison with images; the closest are StraySpark (vendor) and forum posters.
- The Road to Vostok developer's own statements comparing Godot and Unity rendering were not found.
- No independent cross-engine benchmark exists in the sources searched; this would have to be run locally.
- The body of Grové's comparison (beyond the PC Gamer lead) could not be read; whether it says anything on 3D rendering is unknown.
