# Unity 6 + HDRP as renderer for a programmatically driven, near-photoreal virtual aquarium

Research date: 23 Dec 2026. Version map used below (inference from the docs' package numbering; the HDRP pages do not print the editor version): HDRP 17.0 = Unity 6.0 LTS, 17.2 = 6.2, 17.3 = 6.3 LTS (Dec 2025), 17.4 = 6.4 (Mar 2026). Unity 6.5 and 6.6 exist as documented releases; 6.7 LTS was in beta in late Sept 2026 and I did not confirm its GA date.

Source labels used throughout: **[official]** Unity docs or a Unity staff post; **[vendor marketing]** Unity case studies / asset-store pages; **[forum]** individual user reports; **[blog]** third-party write-ups (credibility noted per item).

---

## 0. Headline findings (read first)

### Takeaway
Three facts dominate the evaluation: (1) Unity has put HDRP into maintenance (Feb 2026) and announced it as deprecated in Unity 7.0, with removal after the first Unity 7 LTS; (2) HDRP's own Water System documentation says side views "such as an aquarium view" are not supported; (3) Unity Personal has no officially documented headless licence activation and every asset must pass through the editor's import pipeline, so "editor-free" really means "editor installed on both machines and driven in batch mode".

### Cited Findings
- [official] Unity staff (oliverschnabel, 23 Feb 2026): "no new features are planned for HDRP"; maintenance covers "stability, regressions and critical issues of widely used functionalities". The only HDRP feature still in progress was Nintendo Switch 2 support — [Render Pipelines strategy for 2026](https://discussions.unity.com/t/render-pipelines-strategy-for-2026/1710004/print)
- [official] Unity (29 Sept 2026): "we are marking the High Definition Render Pipeline (HDRP) as deprecated in Unity 7.0"; HDRP "will be supported through the first Unity 7 LTS" (estimated end of 2027), so supported "at least until the end of 2029", Extended Support to end of 2030; "After the first 7 LTS, HDRP will be obsolete and removed." "URP is the single Render Pipeline going forward in Unity." — [The path to a single Render Pipeline in Unity 7](https://unity.com/topics/the-path-to-a-single-render-pipeline-in-unity-7); [Discussions post](https://discussions.unity.com/t/the-path-to-a-single-render-pipeline-in-unity-7/1737908)
- [official] The same announcement lists what URP gains (6.7 LTS: GTAO, SSR, AgX, DLSS 4.5 SR, Surface Cache GI, UnifiedRayTracing API; 7.0: physical light units, auto-exposure, dynamic sky; 7.x in 2027: volumetric fog, ray-traced lighting/shadows). It does **not** name the water system, subsurface scattering, iridescence, path tracing or volumetric clouds; users asked for several of these in replies and staff did not confirm them — [Discussions post](https://discussions.unity.com/t/the-path-to-a-single-render-pipeline-in-unity-7/1737908)
- [official] HDRP 17.4 water limitations: side views such as an aquarium view are not supported; spherical or vertical bodies of water are not supported; foam and caustics are monochrome — [Capabilities of the water system, HDRP 17.4](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.4/manual/water-capabilities-of-the-water-system.html)
- [official] Unity 6.6 docs: for Unity Personal "the Unity Hub is the only method for activating and returning licences"; manual activation is not supported under a Personal plan — [Manage your license through the command line (6000.6)](https://docs.unity.com/en-us/engine/6000.6/manual/get-started/install-and-upgrade/licenses-and-activation/managing-your-unity-license)

### Inferences
- A build started now on HDRP can stay on Unity 6.3 LTS / 6.7 LTS and keep working for years (the installation does not need engine upgrades), but it is building on a pipeline that will get only fixes, and the features this project leans on most (SSS, iridescence, volumetrics, water/caustics) have no confirmed successor in URP yet.
- Starting on URP instead means doing without volumetric fog (2027 at the earliest), SSS and iridescence material types today, i.e. building more of the underwater look by hand.

### Gaps
- Whether Unity 6.7 LTS has shipped as GA by Dec 2026 and its exact HDRP package version: not confirmed.
- No Unity statement found on whether HDRP's water/SSS/iridescence will be ported to URP at all.

---

## 1. Underwater rendering capability

### Takeaway
HDRP supplies strong general-purpose ingredients (volumetric fog with light shafts, SSS, translucency, iridescence material type, ray tracing, path tracing, DLSS 4.5), but its packaged Water System is designed for looking at or crossing a horizontal surface, is documented as not supporting aquarium-style side views, and its underwater mode is a post-process with an analytic absorption model. For an always-submerged, glass-fronted tank most of the "water" look must be assembled from fog volumes, cookies/projected caustics and custom shaders.

### Cited Findings
**Water System (official docs)**
- Underwater view "is a full-screen post-processing effect" using "a simple analytic formula to estimate light absorption by the water volume"; if volumetric fog is enabled it becomes part of the volumetric buffer and gains volumetric lighting, light shafts and shadowed shafts (HDRP 17.2) — [Underwater view](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.2/manual/water-underwater-view.html)
- Underwater + volumetric fog god rays were added in HDRP 17 (Unity 6.0), plus a Shader Graph node for camera height relative to the surface — [What's new in HDRP 17](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/whats-new-17.html)
- A non-infinite surface needs a collider as Volume Bounds for the underwater region; with a custom mesh "underwater doesn't behave as expected if the mesh's Y position isn't at 0" or the mesh is not flat; "The Receive Fog option on transparent materials also disables underwater" — [Underwater view](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.2/manual/water-underwater-view.html)
- Limitations (17.4): no side/aquarium views; no vertical or spherical water; caustics and foam monochrome; water does not write motion vectors, so DLSS and TAA "produce blurry results with heavy ghosting" on water and MSAA is "entirely incompatible"; water receives but does not contribute to ray-traced reflections; water does not render correctly behind another refractive transparent; a Transparent Depth Prepass object makes water behind it disappear; SSR does not fall back to reflection probes underwater — [Capabilities of the water system](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.4/manual/water-capabilities-of-the-water-system.html)
- Caustics are generated from a simulation band and projected with a "Virtual Plane Distance"; "With the camera underwater, HDRP doesn't apply caustics to transparent GameObjects"; caustics ignore current maps and water masks; `GetCausticsBuffer` exposes the texture to scripts (the documented use is a decal projector for above-water caustics) — [Caustics in the water system, HDRP 17.0](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/water-caustics-in-the-water-system.html)
- Water Excluder, deformation, foam, CPU-mirrored simulation and Shader Graph customisation are listed features — [HDRP Features 17.3](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- [forum, with a developer reply] Unity 6.0 underwater near-clip/waterline artefacts; the response was that a cheaper waterline algorithm was chosen for performance, so niche cases have limitations — [Unity 6 HDRP water underwater clipping problem](https://discussions.unity.com/t/unity-6-hdrp-water-ocean-underwater-clipping-problem/1581221)

**Other HDRP rendering features (official docs, HDRP 17.3 unless noted)**
- Volumetric fog set in a Volume; Local Volumetric Fog with a 3D mask texture or a Shader Graph controlling colour and density; VFX Graph volumetric outputs can inject particles into the fog — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- Lit shader material types: Standard, Iridescence, Subsurface Scattering, Translucent; translucent transmits light without blurring it, unlike SSS; iridescence is also in StackLit; Compute Thickness supplies thickness for SSS and refraction — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- Ray tracing: RTGI, RT reflections, RT shadows, recursive rendering (recursive reflection/refraction rays), ray-traced SSS; Mixed mode falls back from ray marching to tracing — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- Path tracing: random-walk SSS, anisotropic fog absorption, decals, OptiX and Intel OIDN denoisers, a recording API for converged frames (i.e. an offline/reference mode, not a 60 fps mode) — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- Transparency: refraction and distortion, several blend modes; the features page does not list order-independent transparency — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- HDR display output: tonemapping adjustable to display capability, wide-gamut grading, customisable ACES — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- Light cookies: coloured cookies on Directional, Spot, Point and Rectangle lights (the usual route for animated projected caustics) — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- Custom Pass: inject shaders/C# into the pipeline, fullscreen passes, read depth/colour/normal/motion buffers, render from another viewpoint into an RTHandle — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)

**Upscalers**
- [official] HDRP 17.3 "natively supports DLSS 4.5 Super Resolution": transformer presets J, K (default for Quality/Balanced/Performance/DLAA), L and M (2nd-gen transformer, recommended for RTX 40 and above); DLAA at 100% scale; DX11, DX12 and Vulkan on Win64; presets are project-wide and cannot be overridden per camera, quality mode can. Ray reconstruction and frame generation are not mentioned — [DLSS in HDRP 17.3](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/deep-learning-super-sampling-in-hdrp.html)
- [official] Preset J "less ghosting at the cost of increased flickering", K recommended instead — [DLSSPreset.Preset_K](https://docs.unity3d.com/ScriptReference/NVIDIA.DLSSPreset.Preset_K.html); Preset L "sharper, more stable image with less ghosting" at lower performance (6.6) — [DLSSPreset.Preset_L](https://docs.unity3d.com/6000.6/Documentation/ScriptReference/NVIDIA.DLSSPreset.Preset_L.html)
- [official] The HDRP features page lists Catmull-Rom, FSR 1.0, DLSS and TAA Upscaling as dynamic-resolution methods (STP not mentioned there) — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- [official] Unity staff (ElaineK, 24 Feb 2026): the new cross-pipeline upscaling framework covers URP and HDRP, moved from 6.5 to 6.6 — [Render Pipelines strategy for 2026](https://discussions.unity.com/t/render-pipelines-strategy-for-2026/1710004/print). The Unity 7000.0 docs describe FSR 4 via an AMD built-in package and an Upscaler Priority list — [Resolution scale introduction (7000.0)](https://docs.unity.com/en-us/engine/7000.0/manual/cameras/resolution-scale/introduction)
- [forum, dated] Earlier complaint that Unity 6.0 shipped DLSS 3.7.10 and lagged on upscalers — [A question about DLSS future in Unity 6](https://discussions.unity.com/t/a-question-about-dlss-future-in-unity-6/1541623) (superseded by the 17.3 docs above)

### Inferences
- With the camera permanently inside the water and no surface seen from above, the Water System contributes little: its two useful outputs are the fog-integrated absorption and the caustics buffer. A project like this would more likely use (a) global + local volumetric fog for absorption/scattering and shafts, (b) a caustics texture (HDRP's buffer via `GetCausticsBuffer`, or a generated animated texture) applied as a directional-light cookie or in the lit shaders, (c) a custom surface mesh seen from below with a hand-written or Shader Graph shader for Snell's window. That is custom work, not out-of-the-box.
- The motion-vector limitation is specific to the Water System surface. Fish, coral and plants are ordinary meshes and can write motion vectors, but vertex-animated fish need their shader to output correct per-vertex motion vectors or DLSS/TAA will smear them; this is the project's responsibility.
- Monochrome caustics and "no caustics on transparents underwater" matter for jellyfish and glass: jellies (transparent) will not receive Water System caustics.
- Because DLSS presets are project-wide and settings are per HDRP Asset, two views with different quality needs would share one preset.

### Gaps
- I found no documentation or report on DLSS 4/4.5 behaviour on thin geometry (fins, plant leaves, particles) specifically in HDRP; needs a test.
- OIT: I found no evidence HDRP has order-independent transparency; my recollection is that it sorts transparents per object (with per-material sort priority and optional depth pre/post-pass), but I did not source that in this session.
- STP in HDRP (I recall it being added in Unity 6.0) was not confirmed from the pages I read.
- Exact HDR output requirements (DX11 vs DX12, offscreen HDR to a render texture) not researched; for an offscreen pipeline HDR means rendering to a float/10-bit target and encoding HEVC Main10 yourself.

---

## 2. Crowds: 5,000-10,000 fish plus skinned hero animals driven by external data

### Takeaway
The well-trodden Unity answer is instanced meshes with shader-side animation (vertex animation textures or procedural swim deformation) drawn through BatchRendererGroup, either directly, via Entities Graphics, or via the GPU Resident Drawer; published evidence shows thousands of fish at 60 fps on mid-range GPUs. None of the published cases takes positions from an external process, so the snapshot ingest path is custom.

### Cited Findings
- [official] GPU Resident Drawer "automatically uses the BatchRendererGroup API to draw GameObjects with GPU instancing"; requires Forward+ (URP), compute-shader support and Mesh Renderer components only — [GPU Resident Drawer (URP 17.0)](https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.0/manual/gpu-resident-drawer.html); HDRP has the same feature and notes longer builds because all BRG shader variants are compiled in — [GPU Resident Drawer (HDRP 17.0)](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/gpu-resident-drawer.html)
- [official] "GPU Resident Drawer improves CPU performance, but it slightly increases GPU workload"; if GPU-bound, frame time may rise (6.6) — [GPU Resident Drawer performance](https://docs.unity3d.com/Manual/urp/gpu-resident-drawer-performance.html)
- [official] Every shader used with BRG must support DOTS Instancing; per-instance data is read by the shader from the instance buffer — [DOTS Instancing shaders (6.4)](https://docs.unity3d.com/Manual/dots-instancing-shaders.html); [BatchRendererGroup](https://docs.unity3d.com/Manual/batch-renderer-group)
- [forum] Entities Graphics and the GPU Resident Drawer are front ends on the same BRG backend — [Instancing vs Resident Drawer](https://discussions.unity.com/t/instancing-vs-resident-drawer/1524032)
- [vendor marketing, but with numbers] Megapop's *Life Below* (Unity 6, upgraded to 6.3; pipeline not stated, links point to URP docs): Vertex Animation Textures for complex swimmers, procedural animation for small schooling fish, boids in Jobs + Burst, custom GPU instancing later migrated to Entities Graphics; early stress tests of 250,000 fish of one type; "thousands of active creatures at 60 fps on an RTX 3060"; 7,000 crabs or 5,500 clownfish at 50 fps on a high-end laptop; whole ecosystem simulation about 0.5 ms CPU per frame — [How Megapop built Life Below's living ocean](https://unity.com/resources/megapop-life-below)
- [vendor marketing] Toca Boca built on BRG with skinning done in the vertex shader and throttled skinning-matrix updates — [Toca Boca rendering backend](https://unity.com/en/blog/how-toca-boca-built-a-high-performance-scalable-rendering-backend)
- [official] VFX Graph: "millions of particles" class effects are its stated use, and its volumetric outputs can feed fog — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html); [I Am Fish landing page](https://create.unity.com/i-am-fish-case-study)
- [official] QUT's The Living Reef runs "about 10,000" animals of 20 species with an AI behaviour system (engine not named publicly) — [QUT news](https://qut.edu.au/news?id=157128); [The Cube: Living Reef](https://www.thecube.qut.edu.au/whats-on/projects/the-living-reef)

### Inferences
- For this project the natural design is: a C# socket receiver fills a NativeArray of per-fish structs (position, orientation, speed, swim phase, species/variant) each frame; a direct BRG integration (or `Graphics.RenderMeshIndirect` with a GPU buffer) uploads it; a hand-written HLSL lit shader bends the mesh by swim phase and outputs matching motion vectors. Entities/Burst add little when simulation is external; BRG direct is the leaner path. 10,000 instances x ~64 bytes is under 1 MB per frame, trivially cheap to upload.
- Interpolation/extrapolation between Python snapshots must happen in Unity if the snapshot rate is below 60 Hz or jitters; that logic is custom.
- About 20 hero animals can be ordinary SkinnedMeshRenderers with bones set from external data or driven by Animator parameters (speed/phase); no scaling concern at that count.
- HDRP Lit with SSS/iridescence in a hand-written HLSL shader that is also DOTS-instancing compatible is non-trivial: HDRP shaders are large multi-pass files normally generated by Shader Graph. Agents can either write `.shadergraph` JSON (verbose, fragile) or copy and modify generated HLSL. I found no first-hand report of either being done by agents.

### Gaps
- No published benchmark of 5,000-10,000 animated, lit, shadow-casting fish in HDRP at 4K found. Megapop's numbers are for a stylised game and unstated pipeline.
- No source found on HDRP cost of 10k instances in the shadow and motion-vector passes specifically.
- No documented example of BRG instance data fed from an external process.

---

## 3. Editor-free workflow in practice

### Takeaway
"No GUI" is achievable; "no editor" is not. Scenes, prefabs, materials and meta files are text and agents do edit them, but practitioner guidance in 2026 mostly warns against direct YAML edits and routes changes through the editor API (batch-mode C# or MCP). The dependable pattern is: agents write C# editor scripts and runtime code, run `Unity.exe -batchmode -executeMethod` to import/assemble/build, and keep as much content as possible loaded at runtime from plain files.

### Cited Findings
**Batch mode**
- [blog, first-hand, credible: detailed commands and versions] Unity 6000.3.26f1 in a GPU-less Linux container: a C# editor script run via `-batchmode -nographics -executeMethod` built and saved a scene with no GUI; `BuildPipeline.BuildPlayer` succeeded in 1 m 15.83 s for a small Linux player; the built binary ran headless. One-time browser OAuth was required; Personal activation used a beta Hub CLI (`unity license activate --personal --accept-eula`); the manual `.alf/.ulf` route failed; the entitlement stopped working after about 24 h in the container (cause unknown). "First run after clearing Library is slow." HDRP and shader compilation were not tested — [Running Unity 6000.x headless builds in a Linux container](https://dev.to/nydjustin/running-unity-6000x-headless-builds-in-a-linux-container-a-field-report-including-licensing-519b)
- [blog, first-hand, older: Unity 2019.2] Studio Drydock ran builds and automated play-throughs with `-batchmode -nographics -quit -logFile - -executeMethod`; "Running Unity headless is many times faster than running with a graphics device"; no framebuffer read-back without a graphics device; only one Unity instance per project at a time — [Headless automation in Unity](https://partiallydisassembled.net/posts/unity-headless.html)
- [official] `-nographics` in batch mode: "Unity doesn't initialize a graphics device... Note: Output logs are turned off in this mode" (player docs, 6.6) — [Player command line arguments](https://docs.unity.com/en-us/engine/6000.6/manual/unity-editor/command-line-arguments/player)

**Direct YAML authoring**
- [blog/tooling docs, advisory rather than measured] Scenes and prefabs are YAML "often thousands of lines long... editing them by hand is fragile, and they burn through the context window"; never change a `.meta` GUID ("breaks every reference"); raw-file edits are invisible to a running editor until reimport; renaming a serialized field without `FormerlySerializedAs` silently resets values — [The Prompt Shelf: Claude Code for Unity (2026)](https://thepromptshelf.dev/blog/claude-code-unity-guide-2026/); [unity-claude-kit](https://github.com/Alhnzgrr/unity-claude-kit); [unity-cli skill](https://aiagentskills.net/skill/unity-technologies-skills-unity-cli); [unity-ctx](https://github.com/Kubonsang/unity-ctx)
- [blog, first-hand setup, Oct 2026, Unity 6000.3.14f1] Recommends a CLAUDE.md rule "Never edit .unity, .prefab or .asset files by hand" with deny rules, and routing scene work through MCP; Claude cannot see compile errors without a console-reading tool; batch-mode test runs need the project closed in the editor — [Claude Code in Unity (Avache)](https://avache.uk/blog/claude-code-in-unity)
- [blog, vendor with declared interest: sells a Unity MCP server; Oct 2026] Claude Code "writes and refactors C# well"; serialized values and prefab instances are "Often wrong"; runtime bugs are weak spots without Play Mode. Quotes a Reddit user: "I skipped the live editor connection entirely and it's been fine for an AI-heavy workflow" (batch mode from the command line), and reports that prefab wiring "doesn't need editor access" with forced text serialization — [Claude Code and Unity in 2026: what works and what doesn't](https://www.strayspark.studio/blog/claude-code-unity-what-works-2026)
- [academic survey, 2026] Project construction "requires agreement between code, scenes, assets, and engine configuration"; identifiers, asset paths, hierarchy and lifecycle conventions decide whether a generated change takes effect — [AI for Games in the Foundation Model Era](https://arxiv.org/pdf/2609.16679)

**Runtime loading without the editor**
- [official] glTFast imports glTF at runtime (KTX/Basis textures, Draco, meshopt) using its own shader graphs per pipeline, with HDRP-specific material types in a separate folder; PBR metallic-roughness and spec-gloss supported on HDRP — [glTFast features](https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.8/manual/features.html)
- [official] In a build "you have to make sure all shader variants that you're going to need are included"; most "works in Editor, broken in player" cases are a missing shader asset or stripped keyword variant; recommends Strict Shader Variant Matching so missing variants show magenta and log an error — [glTFast Project Setup](https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.19/manual/ProjectSetup.html)

**AI-agent tooling (2026)**
- [official] Unity AI open beta (announced 11 May 2026) includes an MCP server connecting agents such as Claude Code and Cursor "to the Unity Editor"; needs Unity 6+, the `com.unity.ai.assistant` package, a Unity Cloud connection and an active trial/subscription to the AI tools beta — [Unity AI MCP: how to get started](https://unity.com/blog/unity-ai-mcp-how-to-get-started)
- [official] Architecture: a bridge inside the running editor opens a named pipe; a relay binary in `~/.unity/relay/` is launched by the AI client; direct connections need approval in Project Settings (a GUI step) — [Unity MCP overview (AI Assistant 2.4)](https://docs.unity3d.com/Packages/com.unity.ai.assistant@2.4/manual/integration/unity-mcp-overview.html)
- [blog] In AI Assistant 2.20.0-pre.2 the docs marked that MCP server as deprecated though still working; 7 of 54 tools were enough for the author — [Claude Code in Unity (Avache)](https://avache.uk/blog/claude-code-in-unity)
- Community MCP servers and agent harnesses exist in number (not evaluated): [UnityUse](https://github.com/Barbarbarbarian/UnityUse), [IvanMurzak/unity-mcp listing](https://docsearch.algolia.com/mcp/docs/repo/ivanmurzak/unity-mcp), [nantas/mcp-unity](https://github.com/nantas/mcp-unity)

### Inferences
- What must still pass through the editor: every imported asset (meshes, textures, shaders, Shader Graphs get a `Library/` artefact), script compilation, shader variant compilation, and the player build. The editor does not need its GUI for any of these, but it must be installed and licensed on both machines.
- The lowest-friction split for this project: a thin, rarely rebuilt Unity "player shell" (HDRP settings, shaders, a snapshot receiver, a runtime scene builder) and everything else (which animals, meshes as glTF/KTX2, material parameters, lighting and fog parameters, camera frusta) as JSON/glTF files read at runtime. Then most iteration is "edit a file, the running player reloads it" with no editor and no build. Only shader or C# changes need a batch-mode rebuild.
- Shaders: hand-written HLSL `.shader` files are text and agent-friendly, but HDRP's lit shaders are not designed to be hand-written; Shader Graph files are JSON, technically authorable but I found no report of agents doing it reliably. Expect this to be the hardest part of the editor-free constraint.
- Official Unity MCP assumes a running interactive editor, a cloud account and an approval click; it does not fit a strictly GUI-free, two-machine reproducible workflow as well as plain batch mode does.
- Hot reload of C# in a built player does not exist in stock Unity; runtime-tunable parameters must be designed in (file watch or the same socket that carries snapshots).

### Gaps
- No first-hand write-up found of a Unity HDRP project built with the editor GUI never opened. The closest are the Linux container field report (non-HDRP template) and a one-line Reddit anecdote.
- Batch-mode timings for an HDRP project (first import, shader variant compile, player build) were not found from a controlled source; forum reports under "complaints" suggest minutes to tens of minutes.
- Whether HDRP shader compilation in editor batch mode needs a graphics device (`-nographics` vs not) for all steps was not confirmed.

---

## 4. Offscreen multi-view rendering and frame export

### Takeaway
Rendering two cameras with custom projection matrices into two 4K render textures from one process is ordinary Unity; the uncertain parts are doing it with no window at all and getting frames out at 2 x 4K60 without readback cost. Reports on `-batchmode` rendering are mixed and old; the safest export path is a native D3D11 plugin that hands the render texture to NVENC on the Windows side, for which small open-source examples exist but no proven 2 x 4K60 HEVC case.

### Cited Findings
- [official] `-batchmode`: "Run the application in headless mode. In this mode, the application doesn't display anything or accept user input." `-nographics`: no graphics device is initialised. `-force-device-index`: "Make the Standalone Player use a specific GPU device by passing it the index of that GPU. This option is supported for D3D11, D3D12, Metal, and Vulkan". Also `-force-d3d11`, `-force-d3d12`, `-force-vulkan`, `-monitor N`, `-popupwindow`, `-parentHWND` (6.6) — [Player command line arguments](https://docs.unity.com/en-us/engine/6000.6/manual/unity-editor/command-line-arguments/player)
- [official] "Desktop headless mode" is defined as `-batchmode` plus `-nographics` — [Desktop headless mode (6000.6)](https://docs.unity3d.com/6000.6/Documentation/Manual/desktop-headless-mode.html)
- [forum, mixed] 2019: black images in batch mode on a server with a GPU but no desktop session, even with `Camera.Render()`; 2023 reply: "Batch mode doesn't fully disable graphics" — render a camera to a target texture and save it. No staff reply — [Capture screenshots in batchmode](https://discussions.unity.com/t/capture-screenshots-in-batchmode/754535)
- [forum] A native-plugin user got all-black read-outs under `-batchmode` that worked without it — [How to use -batchmode for standalone player](https://discussions.unity.com/t/how-to-use-batchmode-command-line-argument-for-standalone-player/858372); another user reports batch mode without `-nographics` works after `RenderTexture.Create` failed under `-nographics` — [RenderTexture.Create failed during -nographics](https://discussions.unity.com/t/rendertexture-create-failed-during-nographics/724306)
- [official, old] A 2016 issue was closed with the note that batch mode does no rendering on purpose — [Issue tracker: batchmode ReadPixels](https://issuetracker.unity3d.com/issues/batchmode-if-project-is-run-in-batchmode-unity-doesnt-render-to-texture2d-dot-readpixels)
- [blog, first-hand, Mar 2026, but Unity 2019.4 on Linux/Vulkan] "Unity needs a GPU to render camera output — even in headless mode"; `-batchmode` without `-nographics` plus Xvfb; frames via async GPU readback to bundled ffmpeg (software H.264, RTSP); "Vulkan segfaults under heavy GPU async readback load. Stable at 720p25"; 1080p30 target not reached; about 20 hours of debugging — [Headless Unity 2019.4 in Docker with GPU rendering](https://pavelguzenfeld.com/posts/headless-unity-docker-simulation/)
- [vendor support thread] AVPro Movie Capture says headless desktop mode "is not something that our assets are designed or tested for" — [AVPro Movie Capture issue 447](https://github.com/renderheads/unityplugin-avpromoviecapture/issues/447)
- [official] ML-Agents: "If you enable Headless mode [a.k.a. Server builds], you will not be able to collect visual observations"; suggested workarounds are a virtual display or a build run without `-nographics`; users report crashes or blank frames — [ML-Agent server build with visual observations](https://discussions.unity.com/t/ml-agent-server-build-headless-with-visual-observations-and-multiple-gpus/825237); [ml-agents issue 296](https://github.com/Unity-Technologies/ml-agents/issues/296)
- [open source, unverified at 4K60] NVENC from Unity D3D11 textures: hecomi's uNvEncoder ("a simple wrapper of NVENC for Unity") — [uNvEncoder](https://github.com/hecomi/uNvEncoder); Direct3DVideoEncoder ("encodes Direct3D 11 textures into H.264 or HEVC video using NVIDIA NVENC", HEVC Main 8-bit 4:2:0 entry point) — [Direct3DVideoEncoder](https://github.com/UnityRuntimeCameraRecorder/Direct3DVideoEncoder)
- [forum] AsyncGPUReadback was found slower than hoped even for a 1024x1024 image by one user — [ReadPixels bottleneck / AsyncGPUReadback thread](https://discussions.unity.com/t/how-best-to-save-a-frag-shader-into-a-png-readpixels-is-a-bottleneck-asyncgpureadback-is-slower/926016)
- [official] HDRP Custom Pass API can render from another viewpoint into an RTHandle; the Graphics Compositor stacks cameras — [HDRP Features](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/HDRP-Features.html)
- [official] DLSS quality can be overridden per camera; each camera needs "Allow Dynamic Resolution" and "Allow DLSS" — [DLSS in HDRP 17.3](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/deep-learning-super-sampling-in-hdrp.html)

### Inferences
- On a Windows 11 PC with a logged-in desktop session (PC22's situation), a Unity player without `-nographics` creates a D3D device on the selected adapter regardless of whether a window is shown; the black-frame reports are mostly Linux/no-session cases or old versions. I would still treat "true `-batchmode` + HDRP + render textures" as unproven and plan a fallback: a normal player with a tiny borderless or off-screen window, cameras targeting render textures only. This needs a one-day spike, not trust.
- Custom off-axis frusta: set `Camera.projectionMatrix` per camera from the room geometry. HDRP keeps per-camera history (TAA/DLSS, volumetric reprojection, exposure), so two cameras means two full HDRP pipelines per frame: fog, shadows culling and post all roughly double. One process sees one GPU; splitting the two views across the 4060 and the 16 GB card would mean two player processes each receiving the same snapshot stream (straightforward since simulation is external).
- Export options ranked by fit: (1) native plugin, D3D11 texture straight into NVENC, HEVC bitstream over loopback TCP to WSL2 — zero copy, no window, but custom C++ to maintain; (2) D3D11 shared-handle texture consumed by a separate Windows encoder process; (3) AsyncGPUReadback to raw frames over a socket — 2 x 4K60 RGBA is about 4 GB/s of copies, likely too heavy and the 2026 Linux report above saw instability under readback load; (4) ffmpeg window capture — needs a visible window per view and adds a compositor dependency. Unity Recorder is an editor tool and not relevant to a built player.
- NVENC session and throughput limits for two simultaneous 4K60 HEVC encodes on an RTX 4060 while it also renders were not researched here.

### Gaps
- KlakSpout/Spout with Unity 6 HDRP on DX12 and in batch mode: my search returned nothing usable; unverified.
- No first-hand report found of Unity 6 HDRP rendering to render textures in a Windows `-batchmode` player.
- No evidence found of anyone shipping 2 x 4K60 NVENC HEVC directly out of Unity.
- Whether HDRP supports true multi-GPU from one process: nothing found (I believe not).

---

## 5. Footprint and licence

### Takeaway
The editor is roughly 8 GB installed per machine before the project's Library cache and build output, far below 100 GB, but it is mandatory on every development machine. Unity Personal is free for this use and the splash screen is optional on Unity 6, but Personal requires a Unity account and Hub-based activation, with only unofficial/beta routes for headless activation.

### Cited Findings
- [blog, first-hand] Unity 6000.3.26f1 Linux editor: about 4.2 GB download, about 8.2 GB extracted; prerequisites call for about 15 GB free; the tarball included Linux support, IL2CPP and Mono — [Linux container field report](https://dev.to/nydjustin/running-unity-6000x-headless-builds-in-a-linux-container-a-field-report-including-licensing-519b)
- [forum, anecdotal] Unity 6.2 Hub install needed about 30 GB free at peak although the finished editor was 8.49 GB (macOS) — [Hub feature request: optimise installation](https://discussions.unity.com/t/unity-hub-feature-request-optimise-installation-of-editor/1690858)
- [forum, anecdotal] A new empty Unity 6 project takes about 1.7 GB versus about 300 MB on 2022 — [Unity 6 performance thread](https://discussions.unity.com/t/unity-6-performance/1542870)
- [official] HDRP with GPU Resident Drawer: "build times are longer because Unity compiles all the BatchRendererGroup shader variants into your build" — [GPU Resident Drawer (HDRP 17.0)](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/gpu-resident-drawer.html)
- [official] Unity Personal is "for individuals and small organizations with less than $200K USD of revenue and funds raised in the last 12 months" — [Unity Personal](https://unity.com/products/unity-personal); the cap applies to Total Finances and above it Personal may not be used "even for internal projects or prototyping" — [Unity Editor Software Terms](https://unity.com/cn/legal/editor-terms-of-service/software)
- [official] "Splash screen optional with Unity 6" for Personal; the previous limit of 3 free Personal seats changes to unlimited in 2026 — [Unity pricing updates](https://unity.com/products/pricing-updates)
- [official] Personal activation: Hub only; command-line `-serial` activation applies to paid licences; manual activation not supported for Personal — [Manage your license (6000.6)](https://docs.unity.com/en-us/engine/6000.6/manual/get-started/install-and-upgrade/licenses-and-activation/managing-your-unity-license); [License activation methods](https://docs.unity3d.com/6000.6/Documentation/Manual/LicenseActivationMethods.html)
- [community, unofficial] Headless Personal activation by calling the licensing client directly (`Unity.Licensing.Client --activate-all --include-personal`) — [game-ci/cli PR 246](https://github.com/game-ci/cli/pull/246); fallback noted in [RageAgainstThePixel/unity-cli](https://github.com/RageAgainstThePixel/unity-cli)

### Inferences
- Realistic disk budget per machine: about 8-10 GB editor with Windows build support, a few GB of global package cache, plus the project `Library/` (HDRP shader cache and imported textures, plausibly 5-20 GB for a content-rich project), plus the built player. Call it 20-40 GB, with the Library being regenerable and excluded from git. The display PC needs only the built player (hundreds of MB to a few GB) if it never builds; but the owner's set-up uses both machines for development, so both carry the editor.
- Licence in practice: a one-time interactive sign-in through Unity Hub on each machine (a human GUI step, once), after which batch mode runs unattended. Built players do not need a licence at run time, so the unattended installation itself has no activation dependency. The 24-hour entitlement expiry seen in a container suggests periodic online re-validation of the editor licence; on a normal desktop with Hub signed in this is usually invisible, but it is an unsourced expectation.
- The owner's eligibility under the $200K cap is a personal-finances/"Total Finances" question the terms define; I have not interpreted how the cap applies to an individual with employment income versus an organisation. Worth reading the definition directly before committing.
- Toolchain: with the Mono scripting backend no Visual Studio/C++ toolchain is needed; IL2CPP on Windows needs MSVC and the Windows SDK. A native NVENC plugin needs MSVC once to build the DLL.

### Gaps
- An official figure for the Windows editor + Windows build support install size: not found on Unity's system-requirements page. A third-party figure of 3.59 GB download / 8.34 GB installed for 6000.6.7f1 surfaced in search but I could not attribute it to a reliable page.
- HDRP project Library size and first-import time: no measured source found.
- Definition of "Total Finances" for a private individual: not read.

---

## 6. Evidence of achieved realism, and performance evidence

### Takeaway
I found no publicly documented Unity HDRP underwater or aquarium work that reaches "is that video?" and comes with a technical breakdown. The best-known large reef installation does not disclose its engine, one of the suggested examples (Under the Waves) appears to be Unreal Engine 4 rather than Unity, and I found no 4K60 HDRP benchmark on RTX 4060 / 5070 Ti class hardware.

### Cited Findings
- [official, institution] The Living Reef at QUT's The Cube: about 10,000 animals of 20 species on 10-metre screens, 11 coral species, AI behaviours (foraging, evading, schooling), coral grown procedurally with a space-colonisation algorithm adapted by technical artist Lucas Milner. Neither page names the engine or render pipeline — [The Cube: Living Reef](https://www.thecube.qut.edu.au/whats-on/projects/the-living-reef); [QUT news, Jan 2020](https://qut.edu.au/news?id=157128)
- [weak: single user-uploaded video description] Under the Waves (Parallel Studio / Quantic Dream) is described as "made on Unreal Engine 4" — [YouTube longplay listing](https://www.youtube.com/watch?v=3_gcPJ1u28I); Wikipedia confirms developer and publisher but not the engine — [Under the Waves](https://en.wikipedia.org/wiki/Under_the_Waves)
- [vendor store page] Behind Glass: Aquarium Simulator advertises a "realistic 3D aquarium engine", Very Positive from about 370 reviews; the page does not name the engine — [Steam](https://store.steampowered.com/app/1611580)
- [vendor marketing] Megapop *Life Below* (Unity 6.3, ECS, VAT fish) — stylised, not photoreal — [Megapop case study](https://unity.com/resources/megapop-life-below)
- [vendor marketing] Bossa's *I Am Fish* used HDRP "to refract and reflect light in a world of water" with VFX Graph; details are behind a registration wall — [I Am Fish case study](https://create.unity.com/i-am-fish-case-study). Slow Bros' *Harold Halibut* (stop-motion look, underwater setting) renders with HDRP — [Harold Halibut case study](https://unity.com/resources/slow-bros-harold-halibut)
- [vendor store page] KWS Water System (HDRP) advertises underwater sun shafts, volumetric lighting with caustics and an "Aquarium mode" — [KWS Water System (HDRP)](https://assetstore-fallback.unity.com/packages/tools/particles-effects/kws-water-system-hdrp-rendering-205007); Crest also has an HDRP underwater renderer — [Crest underwater docs](https://crest.readthedocs.io/en/stable/user/underwater.html?rp=hdrp)
- [blog, unverified which page] HDRP volumetric fog measured at about 1.3 ms (Medium) and 3.6 ms (High), hardware/resolution not captured — [Omer Faruk Kara: URP vs HDRP](https://omerfarukara.com/en/blog/unity-urp-vs-hdrp-secim)
- [forum] A developer who moved a high-fidelity project from HDRP to URP reported 30-40% better GPU performance and about 20% less GPU memory, at the cost of custom water, eye/hair/skin shaders and shadows (Qleenie) — [Render Pipelines strategy for 2026](https://discussions.unity.com/t/render-pipelines-strategy-for-2026/1710004/print)

### Inferences
- The absence of a documented photoreal HDRP aquarium does not show it is impossible; aquarium content is helped by fog hiding distance, simple lighting (one sun through a surface) and small hero counts. But it means there is no recipe to copy: the look would be this project's own R&D.
- Third-party water assets (KWS "Aquarium mode", Crest) exist precisely because the built-in system does not cover this case; they are paid, editor-oriented assets and add an import/licence dependency, which sits awkwardly with the agent-only constraint.
- Performance expectation (my estimate, not sourced): native 4K HDRP with volumetric fog, SSS and shadows at 60 fps for two views is not plausible on an RTX 4060 8 GB; DLSS Performance/Balanced (internal 1080p-1250p) per view is the realistic operating point, and two views on one 4060 would be tight on both frame time and 8 GB VRAM. A 16 GB 5070 Ti/5080 class card is the sensible host for both views. This needs measurement.

### Gaps
- Engine and pipeline of The Living Reef: not public in the sources found. (The earlier Virtual Reef dates from 2013.)
- Behind Glass's engine: unconfirmed.
- No HDRP 4K60 benchmarks on RTX 4060 / 5070 Ti found; no Unity HDRP water sample timings found.
- I did not locate Unity's HDRP Water sample scenes' visual quality assessments by third parties.
- No aquarium screensaver or installation with a disclosed Unity HDRP breakdown found.

---

## 7. Long-run stability and roadmap risk

### Takeaway
I found no first-hand report on Unity HDRP players running unattended for days, only general evidence that native memory can creep and that leaks must be profiled in the built player; plan a watchdog and scheduled restarts. Roadmap risk is high for HDRP specifically (deprecation), moderate for the runtime (CoreCLR migration arriving across 6.7-6.8 and Unity 7), and manageable if the project pins one LTS.

### Cited Findings
- [official, staff quoted in forum] Native allocators are "generally greedy" and keep memory reserved; fragmentation can leave blocks "underutilized and ever growing"; mitigations: empty scene between loads, `Resources.UnloadUnusedAssets`, allocator customisation (Unity 6.6-era thread) — [NetCode for Entities memory leak thread](https://discussions.unity.com/t/severe-persistent-memory-leak-after-entering-netcode-for-entities-game-scene-client-server-worlds/1706296)
- [forum] Memory growth seen after about 12 hours on an IL2CPP Windows build (2022.3), author suspected engine-side — [Strange memory leak on 2022.3.x](https://discussions.unity.com/t/strange-memory-leak-on-2022-3-x/923311); leak detection differs between editor and player, so profile the built player — [Standalone leak detection](https://discussions.unity.com/t/standalone-leak-detection/851438)
- [blog, first-hand, Unity 2019.4/Vulkan/Linux] "Stable operation for extended periods at 720p25"; Vulkan segfaults under heavy readback load — [Headless Unity in Docker](https://pavelguzenfeld.com/posts/headless-unity-docker-simulation/)
- [vendor with interest] A two-hour editor soak of 139,370 MCP calls through 119 domain reloads with 0 errors on Unity 6.5 (editor automation stability, not player uptime) — [StraySpark](https://www.strayspark.studio/blog/claude-code-unity-what-works-2026)
- [official] Unity 6.3 LTS (Dec 2025): two years of support; URP and HDRP share the same Render Graph compiler and API — [Unity 6.3 LTS is now available](https://unity.com/blog/unity-6-3-lts-is-now-available); [CG Channel summary](https://www.cgchannel.com/2025/12/unity-6-3-lts-is-out-see-5-key-features-for-cg-artists/)
- [blog, secondary, consistent across sources] CoreCLR phases: 6.5 lifecycle API; 6.6 fast enter-play-mode default; 6.7 experimental CoreCLR desktop player; 6.8 full editor integration/ecosystem readiness. Unity 6.4 shipped 19 Mar 2026; 6.3 LTS supported into late 2027 — [StraySpark roadmap summary](https://www.strayspark.studio/blog/unity-6-4-to-6-8-roadmap-indie-developers-2026); [Digital Production on the 2026 roadmap](https://digitalproduction.com/2025/11/26/unitys-2026-roadmap-coreclr-verified-packages-fewer-surprises/)
- [official] HDRP deprecation and removal timeline as in section 0; Built-In pipeline removed in 7.0 — [Path to a single render pipeline](https://unity.com/topics/the-path-to-a-single-render-pipeline-in-unity-7)
- [forum] Upgrade regressions: an HDRP scene's render-thread time rose from about 3.3 ms to 6.0 ms going 6.2 to 6.3 (Jakub, Oct 2025); several others report drops through Mar 2026; no staff root cause or fix on the page — [HDRP performance regression 6.2 to 6.3](https://discussions.unity.com/t/hdrp-performance-regression-after-upgrading-from-unity-6-2-to-6-3/1691742)

### Inferences
- For an installation, version churn is avoidable: pin 6.3 LTS or 6.7 LTS and never upgrade. The deprecation then matters as (a) no new HDRP features or upscaler generations beyond what the pinned LTS has, (b) shrinking community knowledge and third-party asset support for HDRP over 2027-2029, (c) a forced rewrite of the rendering layer if the project ever wants Unity 7+ features.
- Because the renderer is stateless (world state lives in Python), crash recovery is cheap: a supervisor restarts the player and it resumes from the next snapshot. That design neutralises most long-run stability risk regardless of engine.
- A nightly scheduled restart is a cheap hedge against slow native/GPU memory growth.

### Gaps
- No uptime data for Unity 6 HDRP players over days; no reports on GPU memory creep with volumetrics/DLSS history buffers over long runs.
- Unity 7 release date: one secondary source claims a preview in December and release in Q1 2027; not confirmed officially.

---

## 8. Practitioners' main complaints relevant here

### Takeaway
The recurring complaints are HDRP's GPU cost, shader variant compile and build times, regressions between minor versions, set-up complexity, and now loss of trust after the maintenance and deprecation announcements.

### Cited Findings
- [forum] After upgrading to 6.4 one user's Windows/HDRP build went "from under a minute to over half an hour"; others report "Compiling shader variants" taking tens of minutes — [Shader compile time / caching in 6.4](https://discussions.unity.com/t/shader-compile-time-caching-in-6-4/1720095); about 50 s editor lock-ups when switching HDRP asset settings — [The state of shader compilation in HDRP](https://discussions.unity.com/t/the-state-of-shader-compilation-in-hdrp/934361)
- [official roadmap, secondary report] Unity lists PSO caching and a new shader compiler for 6.6 with "up to 50% faster builds" — [StraySpark roadmap summary](https://www.strayspark.studio/blog/unity-6-4-to-6-8-roadmap-indie-developers-2026)
- [forum] HDRP "was never a viable option" for one developer's clients (PanthenEye); HDRP is hard to set up, "visually behind Unreal", and prone to shader-variant stutter (YusufTree) — [Render Pipelines strategy for 2026](https://discussions.unity.com/t/render-pipelines-strategy-for-2026/1710004/print)
- [forum] Reactions to the maintenance news from HDRP users: "If HDRP gets dropped, I am leaving Unity" (themeowrphy); URP "3-5 years" from high-end parity (TheOtherMonarch); will switch engines if shadow caching, SSS and volumetric fog are dropped without equivalents (Genebris); future projects go to Unreal if the roadmap stays unclear (Romul44) — [same thread](https://discussions.unity.com/t/render-pipelines-strategy-for-2026/1710004/print)
- [official] Water: no motion vectors (ghosting with DLSS/TAA), refractive-transparent ordering problems — [Water capabilities 17.4](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.4/manual/water-capabilities-of-the-water-system.html)
- [forum] Advice in the regression thread to prefer DX11 on Windows for stability, with DX12 stutter reports — [HDRP performance regression thread](https://discussions.unity.com/t/hdrp-performance-regression-after-upgrading-from-unity-6-2-to-6-3/1691742)
- [tooling docs] Agents: silent failures from serialized-field renames, GUID changes and edits to the wrong scene file — [unity-claude-kit](https://github.com/Alhnzgrr/unity-claude-kit); [unity-cli skill](https://aiagentskills.net/skill/unity-technologies-skills-unity-cli)

### Inferences
- Shader variant compile time is the complaint most likely to hurt this project's "fast iteration" value, because agent-driven shader work means frequent rebuilds; keeping a small fixed set of shaders and stripping variants aggressively is the mitigation.
- Shader-variant stutter in a player matters for an unattended display: prewarm all variants at start-up.

### Gaps
- No quantified, reproducible HDRP build-time data found for Unity 6.3/6.7.

---

## 9. What independent third parties say

### Takeaway
Independent evidence is thin and mostly low quality: I found no practitioner who shipped photoreal underwater work in both Unity HDRP and another engine and wrote it up, and no controlled same-scene benchmark. The consistent qualitative verdict from mixed-quality sources is that HDRP can reach comparable image quality with more manual work, while Unreal is ahead out of the box; first-hand headless-Unity reports say builds and logic automate well, but GPU rendering without a display is fragile.

### Cited Findings
**(1) Practitioner verdicts across engines**
- [forum, individual developers, moderate credibility: named accounts with specifics] Qleenie (moved HDRP to URP): 30-40% better GPU performance and about 20% less GPU memory, with water, eye/hair/skin shaders and shadows rebuilt by hand. TheCelt ported HDRP SSR and volumetric lights to URP with no measurable cost but "an annoying amount of work". YusufTree: HDRP hard to set up and visually behind Unreal. Opposing side: TheOtherMonarch, Redrag0n and Genebris argue HDRP is Unity's only credible high-end path and URP is years from parity — [Render Pipelines strategy for 2026](https://discussions.unity.com/t/render-pipelines-strategy-for-2026/1710004/print)
- [secondary/SEO blogs, low credibility] Unity HDRP "can achieve comparable visual quality but requires significantly more manual setup and optimization"; Unreal 5 "produces better out-of-the-box results for photorealistic 3D game art" — [RetroStyle Games on ArtStation](https://www.artstation.com/blogs/retrostyle-games1/DVB2m/unreal-engine-vs-unity-for-game-art-full-guide); Unity "closed the gap meaningfully in Unity 6" with HDRP, path tracing, Adaptive Probe Volumes and the GPU Resident Drawer — [tech-insider](https://tech-insider.org/unity-vs-unreal-engine-2026/)
- [circumstantial] Unknown Worlds made Subnautica and Below Zero in Unity and Subnautica 2 in Unreal Engine 5 — [Subnautica 2 (Wikipedia)](https://en.wikipedia.org/wiki/Subnautica_2). Reported reasons are second-hand: improved lighting and particle effects (press), co-op networking (blogs/fan wikis); I found no on-record developer explanation — [Galaxus](https://www.galaxus.be/en/page/subnautica-2-developers-we-arent-a-killing-game-42591)
- [weak] Under the Waves, a well-regarded realistic underwater game, appears to be Unreal Engine 4, not Unity — [YouTube listing](https://www.youtube.com/watch?v=3_gcPJ1u28I)

**(2) Independent benchmarks and technical comparisons**
- [artist projects, moderate credibility on image quality, not fetched in full: site blocked] ArtStation "true 1 to 1" comparisons using the same models, textures, material nodes and post effects in Unreal Lumen vs Unity HDRP vs URP — [Medieval Gothic Chapel](https://www.artstation.com/artwork/kQqEB0); [Hotel Lobby Archviz](https://www.artstation.com/artwork/JvLa8Z). No frame rates in the search snippets; both are interiors, not underwater.
- [blogs, low credibility: no methodology, figures conflict] Claims such as Unreal out-framing HDRP "by 15-30% at 1440p on a photoreal interior", or 58 vs 52 fps and 60 vs 55 fps at 4K — [tech-insider](https://tech-insider.org/unity-vs-unreal-engine-2026/); [generalistprogrammer](https://generalistprogrammer.com/tutorials/unity-vs-unreal-engine-complete-comparison-guide-2025); [nastyrodent (rate-limited, not read)](https://nastyrodent.com/unity-hdrp-vs-unreal-engine-5/)
- [review of an academic paper] A published VR engine comparison was judged not reproducible because scenes, hardware, sample size and protocol were unspecified — [Pith review](https://pith.science/paper/2508.13116)
- [hobbyist, self-described as unfair] Mac mini M4: the HDRP sample ran about 90-110 fps, but the Unreal scene compared was heavier — [rambod.net](https://rambod.net/blog/mac-mini-m4-game-dev-benchmark-unity-vs-unreal)

**(3) First-hand reports of driving Unity with no GUI**
- [high credibility for what it covers: exact versions and commands, 2026] Full headless editor pipeline on Unity 6000.3.26f1 (install, project creation, scripted scene assembly, build, run) works after a one-time browser login; obstacles were licensing, the CLI extractor and container permissions "not Unity itself"; Personal entitlement lapsed after about 24 h — [Linux container field report](https://dev.to/nydjustin/running-unity-6000x-headless-builds-in-a-linux-container-a-field-report-including-licensing-519b)
- [high credibility, older: studio engineer, 2019] Headless CI builds and AI-bot play-throughs work well and run "many times faster" without a graphics device; no read-back without one; one instance per project — [Studio Drydock: headless automation](https://partiallydisassembled.net/posts/unity-headless.html)
- [high credibility for a negative data point: detailed, 2026, but an old Unity] GPU rendering + streaming from a headless Unity 2019.4 player took about 20 hours of debugging, reached 720p25 not 1080p30, with Vulkan segfaults under async-readback load and a "difficult Unity licensing path" — [Headless Unity in Docker](https://pavelguzenfeld.com/posts/headless-unity-docker-simulation/)
- [official limitation + user reports] ML-Agents: headless server builds cannot collect visual observations; users report crashes on `Camera.Render()` and blank images without a display; a 2019 maintainer PR said it had not been shown that the camera sensor works on a headless machine; a Unity 6 / ML-Agents 4.1.0 issue reports a black CameraSensor ("No cameras rendering") — [forum thread](https://discussions.unity.com/t/ml-agent-server-build-headless-with-visual-observations-and-multiple-gpus/825237); [older forum thread](https://forum.unity.com/threads/problem-with-getting-visual-observation-using-server-build.831283/); [ml-agents issue 6320](https://github.com/Unity-Technologies/ml-agents/issues/6320)
- [low-moderate: recent agent-tooling issue] A batch-mode Vulkan Play Mode test drew only the background and one small object into an offscreen target until `RenderParams.camera` was left unset — [unity-cli-skill issue 6](https://github.com/IAFahim/unity-cli-skill/issues/6)
- [moderate, vendor with declared interest] AI-agent workflows: C# authoring works well; serialized data and prefab overrides "Often wrong"; one Reddit user runs fully in batch mode with no live editor connection and reports "it's been fine" — [StraySpark](https://www.strayspark.studio/blog/claude-code-unity-what-works-2026)
- [moderate, individual practitioner] Recommends forbidding agents from hand-editing `.unity/.prefab/.asset` and using the editor API instead — [Avache](https://avache.uk/blog/claude-code-in-unity)

### Inferences
- Opinion is divided on HDRP's value, but along a clear line: people who needed its high-end features (SSS, volumetrics, shadows) defend it and fear its loss; people who measured cost or set-up effort were glad to leave. Both groups agree the high-end features are what distinguish it, which is exactly the feature set this project wants.
- The headless evidence splits the same way every time: editor automation (import, assemble, build, test) is solid; real-time GPU rendering with no display is where people lose days. On Windows with a logged-in session the risk is lower than in the Linux/container cases reported, but nobody has published the exact configuration this project needs.
- No source I found gives a trustworthy quantitative performance comparison between HDRP and any other engine; any number quoted in comparison blogs should be discarded.

### Gaps
- No write-up found from a team that shipped photoreal underwater content in both HDRP and another engine. No on-record Unknown Worlds statement on rendering reasons for leaving Unity.
- The two ArtStation 1:1 comparisons could not be read (HTTP 403), so their authors' conclusions are not captured.
- No reports found from Unity Perception / synthetic-data teams on HDRP headless rendering on Windows.
- I read only the first quarter of the long "Render Pipelines strategy for 2026" thread; later staff clarifications may exist.
