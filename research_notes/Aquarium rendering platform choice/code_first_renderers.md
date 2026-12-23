# Code-first renderers for the aquarium (no GUI editor): Bevy, three.js / Babylon.js on WebGPU, Filament, Omniverse Kit RTX, custom wgpu / Vulkan / D3D12, and CUDA-only inside WSL2

Researched 23 Dec 2026. Unreal, Unity and Godot are out of scope here (other researchers).

**How to read the source marks.** Every finding carries a credibility mark:
- `[official]` the project's or vendor's own documentation or release notes.
- `[insider, candid]` a core contributor writing critically about their own project.
- `[first-hand]` a practitioner reporting their own shipped work or measurements.
- `[community]` a forum or Reddit comment; one person's view, unverified.
- `[vendor]` a company with a commercial stake in the conclusion.
- `[snippet]` I saw this only in a search-result summary and did not open the page. Treat as provisional.

**Research limits.** The web-search budget ran out before I could finish the third-party side. Fetches of several NVIDIA forum threads and one Omniverse page returned 403/404. Where that left a hole it is listed under Gaps, not filled from memory.

---

## 1. Bevy (Rust, wgpu) — current release 0.20

### Takeaway
Bevy is the strongest packaged code-first option: everything is text and code, it has headless and externally-driven rendering examples, volumetric fog with light shafts, DLSS, GPU-driven instancing and device-loss recovery. It is also the option with the worst API stability (a breaking release every 3-5 months) and its own lead rendering contributor would not call it production ready; it must run on the Windows side (Vulkan), so frames still have to cross into WSL2.

### Cited Findings

Versions and cadence
- Bevy 0.20 was released 8 Oct 2026; 0.19 on 19 Jun 2026; 0.18 on 13 Jan 2026. Each has a migration guide. `[official]` — [Bevy 0.20](https://bevy.org/news/bevy-0-20/), [Bevy 0.19](https://bevy.org/news/bevy-0-19/), [Bevy 0.18](https://bevy.org/news/bevy-0-18/)
- 0.20 replaced Bevy's custom WGSL dialect with WESL: "Custom shaders must be translated and renamed to `.wesl`." 0.19 replaced the `RenderGraph` / `Node` API with ECS schedules ("Render passes are now regular systems"). Two consecutive releases each broke custom render code. `[official]` — [Bevy 0.20](https://bevy.org/news/bevy-0-20/), [Bevy 0.19](https://bevy.org/news/bevy-0-19/)

Built-in rendering features relevant to an aquarium
- Official examples exist for: "Volumetric fog — Demonstrates volumetric fog and lighting", "Fog volumes", "Transmission — Showcases light transmission in the PBR material", "Order Independent Transparency", "Anti-aliasing — Compares different anti-aliasing techniques", "Depth of field", "Motion Blur — per-pixel motion blur", "Screen Space Reflections — with water ripples", "Light Textures" (light cookies), "Irradiance Volumes", "Atmosphere", "Meshlet — (experimental)", "Solari". `[official]` — [Bevy examples README](https://raw.githubusercontent.com/bevyengine/bevy/main/examples/README.md)
- The volumetric fog example "demonstrates volumetric fog and lighting (light shafts or god rays)" using `FogVolume`. `[official, snippet]` — [Volumetric fog example](https://bevy.org/examples/3d-rendering/volumetric-fog/)
- Light textures (`DirectionalLightTexture` etc.) "modulate the intensity of light cast upon surfaces" — the standard way to fake projected caustics. `[official]` — [Bevy 0.17](https://bevy.org/news/bevy-0-17/)
- 0.19 added contact shadows, "physically based" screen-space reflections, rectangular area lights (no shadows), parallax-corrected cubemaps, vignette and lens distortion. `[official]` — [Bevy 0.19](https://bevy.org/news/bevy-0-19/)
- Screen-space specular transmission has a per-camera step count for "layers of transparency". `[official, snippet]` — [Bevy PR 8015](https://github.com/bevyengine/bevy/pull/8015)

DLSS and ray tracing
- DLSS arrived in 0.17: "Currently requires running via the Vulkan backend on Windows/Linux (no DirectX, macOS, web, or mobile support)"; "DLSS integration is expected to have some bugs in this release related to certain rendering effects not respecting upscaling settings, and possible issues with transparencies or camera exposure." FSR was "not integrated in this release". `[official]` — [Bevy 0.17](https://bevy.org/news/bevy-0-17/)
- `dlss_wgpu` v7.0.0 pairs with DLSS SDK v310.9.16 and wgpu v31; Super Resolution and Ray Reconstruction; Vulkan only; the DLSS SDK "cannot be redistributed by this crate" and must be cloned separately with `DLSS_SDK` set; needs the Vulkan SDK and clang to build; "Due to a bug in DLSS, you should expect to see Vulkan validation errors." Crate licence Apache-2.0 / MIT; the DLSS SDK licence applies on top. `[official]` — [dlss_wgpu](https://github.com/bevyengine/dlss_wgpu)
- 0.20 `dlss_wgpu` supports DLSS-RR 4.5; users of DLSS in 0.19 "must install the newest DLSS SDK, or they will run into compiler errors." `[official]` — [Bevy 0.20](https://bevy.org/news/bevy-0-20/)
- Solari (real-time path-traced lighting): in 0.17 "not yet production ready", real-time mode "currently supports only diffuse materials", denoising only via DLSS Ray Reconstruction. In 0.20 it is "faster, more accurate", "mostly unbiased", but lights are limited to `DirectionalLight`, emissive meshes, `Atmosphere` and `EnvironmentMapLight`; point, spot and rect lights are planned, not shipped. `[official]` — [Bevy 0.17](https://bevy.org/news/bevy-0-17/), [Bevy 0.20](https://bevy.org/news/bevy-0-20/)
- 0.18 notes say Solari "works seamlessly with volumetric fog". `[official, snippet]` — [Bevy 0.18](https://bevy.org/news/bevy-0-18/)

Instancing, skinning, throughput
- 0.19 GPU-driven numbers: `many_cubes` with 1.6 M entities (116 k in view) went from 49.47 ms to 18.77 ms; `bevy_city` 55 k entities moving 22.1 ms to 16.2 ms; batched morph targets "almost 2x faster"; parallel mesh collection saved about 4 ms with 200,000 moving meshes. `[official]` — [Bevy 0.19](https://bevy.org/news/bevy-0-19/)
- 0.20: "132x speedup in our GPU mesh extraction code" from per-column change ticks; initial mesh-shader support (no `StandardMaterial` integration yet). `[official]` — [Bevy 0.20](https://bevy.org/news/bevy-0-20/)
- Virtual geometry (0.17): 130,000 dragons of about 870,000 triangles each "in about 3.5 ms on an RTX 4070"; still labelled experimental in the examples list. `[official]` — [Bevy 0.17](https://bevy.org/news/bevy-0-17/), [examples README](https://raw.githubusercontent.com/bevyengine/bevy/main/examples/README.md)
- Skinned meshes: glTF skinned mesh and "Many Foxes — spawns lots of them. Good for testing skinned mesh performance" examples; 0.19 computes skinned bounds from joints each frame. `[official]` — [examples README](https://raw.githubusercontent.com/bevyengine/bevy/main/examples/README.md), [Bevy 0.19](https://bevy.org/news/bevy-0-19/)

Fit to the constraints
- Examples that map directly onto the brief: "Headless Renderer — runs with no window, but renders into image file"; "Externally Driven Headless Renderer — Using bevy with manually driven update to render images"; "Render to Texture"; "GPU readback"; "Custom Projection — Shows how to create custom camera projections"; "Hot Reloading of Assets"; "Load glTF". `[official]` — [examples README](https://raw.githubusercontent.com/bevyengine/bevy/main/examples/README.md)
- Unattended running: 0.19 added a `RenderErrorHandler` that maps `DeviceLost`, `OutOfMemory`, `Validation`, `Internal` to `Recover`, `StopRendering` or `Ignore`. `[official]` — [Bevy 0.19](https://bevy.org/news/bevy-0-19/)
- Text scenes: the `bsn!` macro defines scenes in code, but "we aren't yet shipping a first-party .bsn asset loader." `[official]` — [Bevy 0.19](https://bevy.org/news/bevy-0-19/)
- WSL2: Mesa's Vulkan-on-D3D12 driver ("dzn") is the only GPU Vulkan route in WSL2 and Mesa itself labels it "not a conformant Vulkan implementation, testing use only"; reports of it working and failing on NVIDIA both exist. `[community, snippet]` — [Mesa issue 7255](https://gitlab.freedesktop.org/mesa/mesa/-/issues/7255), [NVIDIA forum](https://forums.developer.nvidia.com/t/wsl2-ubuntu-uses-llvmpipe-instead-of-nvidia-gpu-3090/319022)

What third parties say
- JMS55, the contributor behind Bevy's virtual geometry, Solari and DLSS work, 3 Sep 2025: "Hard to say Bevy is production ready when the only texture compressor it has is an outdated version of BasisU"; custom materials are "servicable, but not enjoyable"; animation is "quite clunky"; the missing editor is "a big, big hole"; rendering docs are thin. He also says retained and GPU-driven rendering "drastically" improved performance. `[insider, candid]` — [Bevy's Fifth Birthday, JMS55](https://jms55.github.io/posts/2025-09-03-bevy-fifth-birthday). (0.20 has since replaced the texture compressor with a BCn/ASTC `ctt` backend — [Bevy 0.20](https://bevy.org/news/bevy-0-20/).)
- Tiny Glade (the flagship "made with Bevy" title, BAFTA-nominated) does not use Bevy's renderer. Tomasz Stachowiak, 30 May 2024: "eventually, our needs outscaled what Bevy could provide at the time, as the need for the project was to have prettier graphics and better procedural generation on the GPU"; "we chose Vulkan because we also wanted Tiny Glade to work on Linux"; on Bevy: "If you're not scared of heavy engineering, it might be a good choice for you." Anastasia Opara: "We also needed a lot of compute shaders, and at the time, it was not possible with Bevy." `[first-hand]` — [80.lv interview](https://80.lv/articles/exclusive-tiny-glade-developers-discuss-bevy-proceduralism-publishers-cozy-games/)
- A Reddit commenter (Lord_Zane) argues that even starting today, "when Bevy's renderer is a thousand times better, it would still have made sense for them to build a custom renderer"; another says many of the Vulkan features Tiny Glade uses are not available through wgpu. `[community, snippet]` — [r/rust thread, mirror](https://redlib.ssps.io/r/rust/comments/1jjvxzw/tiny_glade_made_with_rust_and_bevy_is_a_bafta)
- A team that left: Brandon Reinhart (Architect of Ruin), 24 Mar 2025, after about 13 months on Bevy, rewrote the game in Unity in about six weeks. Reasons: "Each update brought with it incredible features, but also a substantial amount of API thrash"; because Bevy and Rust change quickly, "AI knowledge lags behind"; onboarding a new coder was hard. Positive: Bevy's "pure ECS was a joy to work with." `[first-hand]` — [Migrating away from Rust](https://deadmoney.gg/news/articles/migrating-away-from-rust)
- Opinion on churn is divided: in the Reddit discussion of that post one commenter says Bevy has no "guardrails against what they break", another that "migrating with each version had been fairly straightforward". `[community, snippet]` — [r/rust thread, mirror](https://redlib.hbubli.cc/r/rust/comments/1ka4g28/migrating_away_from_rust)
- A 2026 indie guide calls Bevy's HDR and tonemapping "production-quality" and says "Bevy has better performance at scale and wins for simulation-heavy games"; it treats Unreal as the choice for AAA and cinematics. `[vendor/blog, snippet]` — [StraySpark guide](https://www.strayspark.studio/blog/bevy-rust-game-engine-2026-indie-guide)
- I found no independent image-quality comparison or benchmark of Bevy against any big engine; one research wiki notes that even a rigorous Godot-vs-Unreal benchmark does not exist. `[snippet]` — [game engines wiki](https://spokes-wiki.pages.dev/game-engines-wiki/)

### Inferences
- Bevy covers the brief's feature list on paper better than any other option here: volumetric fog and god rays, light cookies for caustics, transmission, OIT, DLSS upscaling (render 1080p-1440p, output 4K), GPU-driven instancing at the 10 k scale, glTF, headless and externally-stepped rendering, custom projection. Nothing in the documentation shows built-in caustics, water-column colour absorption, or true subsurface scattering; those would be custom WESL shaders.
- The "external Python simulation sends snapshots, renderer only draws" constraint suits Bevy: the ECS is a natural sink for a per-frame instance buffer, and the "externally driven headless renderer" example is the right starting shape.
- The single most relevant third-party finding for this project is Reinhart's "AI knowledge lags behind". Constraint (a) says all work is done by AI coding agents. Bevy broke the render graph API in June 2026 and the shader language in October 2026, both after or near the training cut-off of current models. Agents will write stale Bevy code unless pinned to one version with the source and examples vendored into the workspace.
- A pinned version solves churn for an installation that never ships to anyone else; the cost is that fixes and new features (Solari lights, mesh-shader integration) arrive only through a migration.
- DLSS is Vulkan-only in Bevy, and GPU Vulkan in WSL2 is not dependable, so Bevy is a Windows-side renderer. It does not get the zero-copy hand-over.
- The strongest evidence of visual quality made "with Bevy" (Tiny Glade) is evidence for a custom Vulkan renderer, not for Bevy's renderer. I found no shipped, near-photoreal work that uses Bevy's own PBR pipeline.

### Gaps
- No measured frame times for Bevy at two 4K targets with volumetric fog, shadows and 10 k animated instances. No published `many_foxes` numbers found. Vertex-animation-texture support is not in the examples list; whether a third-party crate exists was not checked.
- Bevy's TAA quality and whether DLSS's early transparency/exposure bugs (0.17) are fixed in 0.20: not confirmed.
- GPU selection in a two-card machine: I believe wgpu honours an adapter-name environment variable, but I did not source it.
- Install footprint not measured. Unsourced expectation: Rust toolchain plus a Bevy `target/` directory is several GB to low tens of GB, and clean release builds take minutes; incremental builds are much faster. Needs measuring on both machines.
- Subsurface or "diffuse transmission" support: not confirmed from the examples list.
- JMS55's detailed Solari posts for 0.18-0.20 (performance in ms, skinned-mesh and transparency support) were not retrieved.

---

## 2. three.js WebGPURenderer with TSL, and Babylon.js on WebGPU

### Takeaway
The browser route has the smallest footprint, the fastest iteration and, as of Chrome 158 (Dec 2026), a GPU-resident hardware HEVC/AV1 encode path that would deliver frames to WSL2 without a capture step. Its quality ceiling is contested and its renderer is still unstable release to release; practitioners who have built high-end renderers on three.js say its architecture fights you, and nobody has published two 4K60 hardware-encoded streams from one page.

### Cited Findings

three.js status
- Latest release is r188 (21 Dec 2026); r187 on 30 Oct; r186 on 24 Sep. Recent WebGPU items are mostly fixes and compile-pipeline work ("Rewrite compileAsync()", "Share node builds between batched meshes", "Fix tangents of instanced and batched meshes", "Introduce compileComputeAsync()"). `[official]` — [three.js releases](https://github.com/mrdoob/three.js/releases)
- r183 introduced a formal TSL specification document. `[snippet]` — [Cinevva news](https://app.cinevva.com/news/2026-03-18-threejs-r183-render-pipeline)
- TSL post-processing nodes `ssgi()` and `traa()` exist according to a third-party agent-skill guide, which also labels the renderer "EXPERIMENTAL — The WebGPU renderer and TSL are under active development" and advises pinning the version. `[community, snippet]` — [three.js skill package](https://skills.sh/openaec-foundation/three.js-claude-skill-package/threejs-impl-webgpu)
- r186 notes list a volumetric fog demo built with TSL post-processing (depth reconstruction, joint bilateral upsampling, Gaussian filtering). `[secondary, snippet]` — [CGWorld](https://cgworld.jp/flashnews/01-202610-Threejs-r186.html)
- The official manual says the renderer "is improved with each release so it's recommended to upgrade to the latest version whenever possible". `[official, snippet]` — [three.js manual](https://threejs.org/manual/en/webgpurenderer)

Best existing aquatic demo
- Aurelia by holtsetio: "Realtime procedural jellyfish in the browser using three.js WebGPURenderer"; bell is a sinusoidally contracting hemisphere; seams, oral arms and tentacles use "a verlet particle system that is evaluated on the GPU with compute shaders"; "All textures and the fake volumetric lighting are also procedurally generated in the shaders." MIT; 205 stars; 65 commits. `[first-hand]` — [holtsetio/aurelia](https://github.com/holtsetio/aurelia)
- A separate project couples a soft-body jellyfish to a live 3D fluid simulation entirely in WebGPU compute (three.js + TSL). `[snippet]` — [rand-monster/jellyfish](https://github.com/rand-monster/jellyfish)

Performance and stability reports
- Jan 2026, RTX 4070 Ti, Chrome 144: WebGPU r182 slower than WebGL r170 with a "severe drop in frame rate" under post-processing and harder-looking shadows. Maintainer Mugen87: "We have fixed the performance regressions on `dev` so `r183` should give you a noticeable performance boost." The linked issue reported r171 outperforming r178. `[first-hand + official reply]` — [three.js forum](https://discourse.threejs.org/t/webgpu-significant-performance-drop-and-shadow-quality-regression-in-r182-vs-webgl-r170/89322)
- May 2026, r183, Chrome 148, RTX 4090 Laptop, 4,000 meshes / about 8 M triangles: CPU render 4.5 ms on WebGLRenderer vs 9.7 ms on WebGPURenderer; cold first frame 32 ms vs 167 ms. Cause linked to per-object bind-group management (issue 30560, "still actively being worked on"). The reporter, who was scoping GPU occlusion culling and meshlets: "I think the sensible move is to pause this investigation for now and let WebGPURenderer mature a bit more". `[first-hand]` — [three.js forum](https://discourse.threejs.org/t/webgpurenderer-2x-slower-cpu-and-5-10x-slower-first-frame-than-webglrenderer-on-many-mesh-scenes-r183-same-on-both-backends/91904)
- Don McCurdy (three.js maintainer), Sep 2025: "I would not expect performance improvement simply by swapping WebGPURenderer in for WebGLRenderer today"; the value is in compute and TSL; "the cost of sending 10,000 draw calls to the GPU is significant regardless of the API" — use BatchedMesh or one large geometry with custom shaders. `[insider, candid]` — [three.js forum](https://discourse.threejs.org/t/understanding-about-webgpurenderer/86635)

What practitioners say about the quality ceiling
- Usnul, who built a renderer on three.js for about a decade and then wrote the Shade WebGPU engine from scratch, 26 Dec 2025: "They can't compete on the high-end visuals because of the architecture of the engine itself"; you could build something on three.js that looks as good as Unreal but "You would be fighting the architecture along the way, and you just might be better served writing it from scratch"; "I can say with certainty that Unreal looks better than Shade"; tuning TAA took "collectively over a year". He builds a competing renderer, so he is an interested party, but he is also conceding Unreal's lead over his own work. `[first-hand, interested]` — [Shade thread, post 111](https://discourse.threejs.org/t/shade-webgpu-graphics/66969/111)
- In the same thread another poster notes Unity and Unreal use a Mitchell-Netravali filter for mipmap generation, preserving detail three.js loses. `[community, snippet]` — [Shade thread](https://discourse.threejs.org/t/shade-webgpu-graphics/66969?page=6)
- The other side: Utsubo, a studio that builds installations, says "Our Hokusai installation at Expo 2025 Osaka used Three.js + WebGPU to render 1 million particles in real-time" (updated 24 Sep 2026). No frame rates or hardware given; it is a marketing piece and does not compare against native engines from experience. `[vendor, first-hand]` — [Utsubo](https://www.utsubo.com/blog/threejs-vs-babylonjs-vs-playcanvas-comparison)
- A HackerNoon comparison of Unreal 5.3 Pixel Streaming with Babylon.js WebGPU found the Unreal avatars "highly realistic" and said of WebGPU that "the absence of tools like Unreal Engine prolongs the development time". `[practitioner, snippet; not opened]` — [HackerNoon](https://hackernoon.com/pixel-streaming-vs-webgpu-which-one-is-best-for-your-immersive-experience)
- I found no independent, controlled image-quality or performance benchmark of three.js or Babylon.js against a native engine, nor a current one between the two. `[snippet]` — [Babylon forum, old 5.0 data](https://forum.babylonjs.com/t/babylonjs-vs-threejs-performance-comparison/45704)

Babylon.js
- Babylon.js 9.0 (26 Mar 2026): volumetric lighting with configurable extinction and phase for directional lights that "takes full advantage of WebGPU compute shaders for optimal performance"; Frame Graph v1 ("40% or more" GPU memory saved in some cases); clustered lighting on WebGPU and WebGL 2; textured area lights; Gaussian-splat formats with shadow casting. Point releases 9.20 / 9.21 followed in Aug 2026. `[official]` — [Announcing Babylon.js 9.0](http://blogs.windows.com/windowsdeveloper/2026/03/26/announcing-babylon-js-9-0/); `[snippet]` — [gamedev.net](https://gamedev.net/news/4931-babylonjs-9200-released/)
- The new volumetric lighting effect is "only available with frame graphs". `[official, snippet]` — [Babylon forum](https://forum.babylonjs.com/t/welcome-to-babylon-js-9-0/62940)

Getting frames out: WebCodecs hardware encode
- Chrome 158 (blog dated 11 Dec 2026) moves Windows hardware encoding to Direct3D 12: H.264, HEVC (Main, Main 10, 4:2:2 and 4:4:4 Range Extensions) and AV1; supported on "an NVIDIA GPU up to RTX 5090, with an up-to-date driver"; requires Windows 11 24H2 (build 26100.2033) or later; used by WebCodecs "automatically on supported GPUs, with no code changes"; set `hardwareAcceleration: 'prefer-hardware'` or it may fall back to software silently; per-frame quantizer, CBR and VBR where the GPU supports them. `[official]` — [Chrome: D3D12 video encoding](https://developer.chrome.com/blog/d3d12-video-encoding)
- The same post says the D3D12 path keeps canvas frames on the GPU, avoiding a round trip through system memory. `[official, snippet]` — [Chrome: D3D12 video encoding](https://developer.chrome.com/blog/d3d12-video-encoding)
- HEVC platform encoding has been in WebCodecs since Chrome M130. `[official, snippet]` — [blink-dev intent](https://groups.google.com/a/chromium.org/g/blink-dev/c/YJ1QijNiHeM)
- The Chrome post states no maximum resolution or frame rate; its example is 1080p30. An older unofficial guide cites a 1920x1088 at 30 fps ceiling for Windows HEVC encode before the D3D12 change. `[snippet, dated]` — [enable-chromium-hevc guide](https://fr.github.com/StaZhu/enable-chromium-hevc-hardware-decoding)

Frame pacing and unattended running
- Chrome stops calling `requestAnimationFrame` for background pages and throttles timers after about 10 s; `--disable-background-timer-throttling` exists. `[official, old]` — [Chrome background tabs](https://developer.chrome.com/blog/background_tabs)
- Reports of GPU-process memory that is only freed by closing the tab exist for large, frequently updated canvases (Chromium, 2022) and for WebGPU in Firefox. `[community, dated, snippet]` — [Stack Overflow mirror](https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/74808623/recent-chromium-memory-leak-on-large-html-canvases), [Mozilla bug 1887287](https://bugzilla.mozilla.org/show_bug.cgi?id=1887287)

### Inferences
- For this content the browser stack's real strengths are procedural, shader-driven effects (jellyfish, boids in compute, particles, fake volumetrics): exactly what Aurelia shows. Its weaknesses are what a deferred, TAA-first engine gives for free: stable temporal anti-aliasing, robust shadows at 4K, a tuned post chain. Usnul's year on TAA is the cost to expect if that is hand-built.
- There is no DLSS or other vendor temporal upscaler reachable from WebGPU, so each 4K view is shaded at native resolution or upscaled by hand-written TAAU. Two native 4K60 views with volumetrics on a 16 GB 5070 Ti-class card is plausible only with a light shading budget; this is the main quality limiter, not feature availability. (Inference; no benchmark found.)
- 5-10 k fish as one instanced or batched draw with vertex-shader swim animation avoids the per-draw CPU overhead measured above; the 20 hero animals as individual skinned meshes are well within budget. The measured 2x CPU cost applies to many separate meshes, which this scene need not have.
- WebCodecs with D3D12 NVENC is the neatest transport of any Windows-side option: encode happens in-process from a GPU texture, and the bitstream goes over a WebSocket to NVDEC in WSL2. But the path shipped to stable this month, is gated on Windows 11 24H2 and a driver allow-list, and falls back to software silently unless forced. It needs a known-answer test before it is relied on.
- AI coding agents have far more three.js training material than Bevy material, but TSL and WebGPURenderer changed heavily through 2025-2026 (the forum's own advice is "pin your version"), so the knowledge-lag problem exists here too, in milder form.
- Babylon.js has more of the needed pieces as documented, first-party features (volumetric lighting, frame graph). three.js has the better aquatic prior art and larger community. Neither is clearly ahead for this job; the choice between them is second-order.

### Gaps
- No evidence of anyone running two 3840x2160 60 fps WebGPU canvases with hardware HEVC encode from one Chrome instance for days. Encode session limits, latency and dropped-frame behaviour at 4K60 are untested in any source found.
- How to pin a page to a specific GPU in a two-card Windows machine (Chrome adapter selection flags) was not researched.
- Whether three.js ships a subsurface/thin-translucency material node and the present quality of its `traa()` and SSGI: only secondary sources seen; the manual page returned 404 on direct fetch.
- The "WebGPU aquarium" sample (Dawn/WebGPU port of the WebGL Aquarium) was not examined; its art is dated and it is a throughput test, not a quality reference (from memory, unsourced).
- Babylon.js baked vertex animation, thin instances and subsurface support at 10 k instances: not sourced.
- Footprint not measured. Unsourced expectation: Chrome plus a node project is under 1 GB.

---

## 3. Google Filament

### Takeaway
Filament has an excellent surface material model and is mature and small, but it has only global (non-volumetric) fog, no temporal upscaler beyond FSR 1, no official Python binding, and needs GPU OpenGL or Vulkan — so it offers nothing Bevy does not, and less of what an underwater scene needs. Ruled out as the main renderer.

### Cited Findings
- Version 1.82.0. Backends: "OpenGL 4.1+ for Linux, macOS and Windows", Vulkan 1.0, Metal, WebGPU, WebGL 2.0. "Filament is not an officially supported Google product." `[official]` — [Filament README](https://raw.githubusercontent.com/google/filament/main/README.md)
- Materials: clear coat, cloth/sheen, "Approximated translucent (subsurface) materials", diffuse transmission, anisotropy, retroreflection; screen-space refraction and reflections; cascaded, EVSM/PCSS/PCF, contact and transparent shadows; TAA, FXAA, MSAA; bloom, bokeh depth of field; dynamic resolution "including AMD FidelityFX FSR". Fog is listed only as "Global fog"; volumetric lighting is not listed. `[official]` — [Filament README](https://raw.githubusercontent.com/google/filament/main/README.md)
- glTF 2.0 with skin and morph animation, transmission, volume, sheen, iridescence, dispersion, meshopt and Draco. Bindings: C++, Java/JNI, JavaScript. No Python binding is listed. `[official]` — [Filament README](https://raw.githubusercontent.com/google/filament/main/README.md)
- Fog work in v1.38.0 was about large-scale fog (transform, per-renderable opt-out, colour from a texture), not volumetrics. `[official, snippet]` — [Filament v1.38.0](https://newreleases.io/project/github/google/filament/release/v1.38.0)
- Third-party adoption: MuJoCo (Google DeepMind) now ships a Filament renderer with a Python module (`mujoco.rendering.filament`); 4.2.0 (16 Dec 2026) "Made `mujoco_filament` usable standalone: desktop CMake builds and releases now ship it as a shared library"; 4.1.0 (1 Dec 2026) changed default tone mapping and lighting. The changelog shows a steady stream of Filament fixes and API changes. `[first-hand, independent team]` — [MuJoCo changelog](https://mujoco.readthedocs.io/en/latest/changelog.html)
- Open3D, which renders through Filament, uses Vulkan by default on Linux including Mesa's CPU rasteriser lavapipe; older Filament crashed on lavapipe. `[first-hand, snippet]` — [Open3D CPU rendering](https://www.open3d.org/docs/latest/tutorial/visualization/cpu_rendering.html)
- A third-party write-up on desktop JNI says headless rendering goes through a `NativeSurface` and that the desktop JNI native libraries "are not published as prebuilt artifacts and must be built from source". `[community, snippet]` — [SceneView research note](https://sceneview.github.io/docs/desktop-filament/)
- Third-party view on limits: Filament "does not provide a path-tracing renderer for indirect light transport". `[aggregator, snippet]` — [RenderHub guide](https://www.renderhub.com/guides/3d-render-engines/filament)
- The only user quality verdicts found are 2020 DAZ Studio forum posts (one calling its output not "remotely believeable"); they concern one application's integration and are too old and narrow to weigh. `[community, dated, snippet]` — [DAZ forum](https://www.daz3d.com/forums/discussion/comment/6561176)

### Inferences
- Filament's design target is mobile-first, physically based surfaces (product viewers, AR, robotics visualisation). An aquarium's realism lives in the medium: scattering, light shafts, absorption with depth, caustics. Filament supplies none of that, so those would be custom post passes on a renderer that is less extensible than Bevy's.
- In WSL2 Filament could only run on lavapipe (CPU), which cannot reach 4K60. It would be a Windows-side renderer and would need a custom C++ host application to receive snapshots and ship frames; no gain over Bevy or a custom renderer.
- MuJoCo's adoption shows Filament is a sound choice for clean simulation visualisation driven from Python, and that it is stable enough to embed. It is not evidence for cinematic underwater output.

### Gaps
- Instancing limits and skinning performance in Filament were not sourced (the README does not mention instancing).
- No practitioner comparison of Filament against Unreal or Unity for high-fidelity work was found; the search returned nothing usable.
- Why MuJoCo chose Filament is not stated in the changelog.

---

## 4. NVIDIA Omniverse Kit / RTX Real-Time renderer (and Isaac Sim)

### Takeaway
Omniverse is Python-first, headless, text-scene driven and now free, and its real-time mode is a genuine path tracer — but it is a simulation and digital-twin platform, not a 60 fps show renderer: minimum GPU is an RTX 3070, minimum storage 250 GB, and user reports show frame rates collapsing with tens of animated characters. Ruled out.

### Cited Findings
- Kit 110.0 was released Feb 2026; later 110.x builds exist (110.4.2 appears in the docs navigation). `[official]` — [Kit 110.0 release notes](https://docs.omniverse.nvidia.com/dev-guide/latest/release-notes/110_0.html), [licence page](https://docs.omniverse.nvidia.com/dev-guide/latest/common/NVIDIA_Omniverse_License_Agreement.html)
- RTX Real-Time 2.0 became the default in Kit 108 (Aug 2025): "As a full path-tracing solution, Real-Time 2.0 removes a number of limitations", "matches or exceeds the performance of the old Real-Time mode", fidelity that "approaches that of the reference Interactive mode". No benchmark numbers are given. `[official]` — [Kit 108.0 highlights](https://docs-prod.omniverse.nvidia.com/dev-guide/latest/release-notes/108_0_highlights.html)
- Requirements: minimum Windows 11 or Ubuntu 22.04/24.04/26.04, 16 GB RAM, GeForce RTX 3070, 250 GB storage; recommended RTX Pro 6000 Blackwell, 128-256 GB RAM, 1 TB NVMe. The page says nothing about WSL. `[official]` — [Technical requirements](https://docs.omniverse.nvidia.com/dev-guide/latest/common/technical-requirements.html)
- Licence: "As of May 2026, Omniverse is freely available for both development and production use with no NVIDIA AI Enterprise subscription required." Governed by the NVIDIA Software License Agreement and Product Specific Terms for NVIDIA AI Products. `[official]` — [Omniverse licence page](https://docs.omniverse.nvidia.com/dev-guide/latest/common/NVIDIA_Omniverse_License_Agreement.html)
- Streaming: "Improved streaming performance up to 4K@60fps" (WebRTC live streaming, Kit 108); Kit 110 updated to StreamSDK 04_84 and added TURN. This is a streaming-path claim, not a render-rate claim. `[official]` — [Kit 108.0 highlights](https://docs-prod.omniverse.nvidia.com/dev-guide/latest/release-notes/108_0_highlights.html), [Kit 110.0 release notes](https://docs.omniverse.nvidia.com/dev-guide/latest/release-notes/110_0.html)
- Kit 110 fixes show the maturity level of the real-time path: "Scenes with simple fog appear darker in Path Tracing mode", "NRend scenes with matte objects sparkle and shimmer in RT2 mode", "Refraction rendering incorrect in RT 2.0 with thin glass materials", a VRAM leak on viewport create/destroy, Vulkan device-lost crashes in long multi-GPU runs (all listed as fixed). `[official]` — [Kit 110.0 release notes](https://docs.omniverse.nvidia.com/dev-guide/latest/release-notes/110_0.html)
- Stability notes from the requirements pages: Real-Time 2.0 "occasionally crashes on Windows with R550 drivers"; with IOMMU enabled on Linux "the Kit application will hang during renderer initialization". `[official, snippet]` — [Technical requirements (extensions)](https://docs-prod.omniverse.nvidia.com/extensions/latest/common/technical-requirements.html)

User reports (NVIDIA forums)
- Kit 108: a scene with 20 animated people plays "very slow" where one plays smoothly. `[first-hand, snippet]` — [forum](https://forums.developer.nvidia.com/t/actorcore-characters-walk-very-slow-in-kit-108/352184)
- Isaac Sim 6.0: adding animated actors and a forklift "drops the FPS dramatically to approximately 2 FPS". `[first-hand, snippet]` — [forum](https://forums.developer.nvidia.com/t/isaac-sim-6-0-severe-fps-drop-when-combining-actor-sdg-warehouse-scene-and-forklift-with-ros-2-action-graphs/381999)
- A thread titled "Low fps (less than 10) on rtx pro 5000 on ubuntu 22.04" exists; I could not open it (403). `[first-hand, title only]` — [forum](https://forums.developer.nvidia.com/t/low-fps-less-than-10-on-rtx-pro-5000-on-ubuntu-22-04/365996)
- A vehicle-simulation user got about 120 fps in Real-Time mode but 10-20 fps in Interactive/Accurate modes. `[first-hand, snippet]` — [forum](https://forums.developer.nvidia.com/t/vehicle-simulation-fps/265271)
- The other side: a Dell case study reports a studio reaching 120 fps with a subsurface skin shader in Omniverse on professional NVIDIA cards. `[vendor, snippet]` — [Dell blog](https://www.dell.com/en-us/blog/transforming-character-animation-with-nvidia-omniverse-and-ai-workstations)

Underwater work built on it
- OceanSim (University of Michigan, IROS 2025) is built on Isaac Sim. Its underwater camera is a post-process image-formation model: it simulates "water effects on the in-air image J with user-defined parameters" from Isaac Sim's RGB and depth (per-channel attenuation, backscatter, veiling light), computed on the GPU. It is not participating media in the renderer. Tests ran on an RTX A6000; sonar rendered at 28-32 fps; no camera frame rate or resolution is reported. The authors describe it as "perception-oriented". `[first-hand, peer-reviewed]` — [OceanSim paper](https://arxiv.org/html/2503.01074v2)

### Inferences
- The one underwater simulator built on Omniverse did not use the renderer for the water at all; it applied a depth-based colour model afterwards. That same model (attenuation + backscatter per channel from depth) is cheap to write as a CUDA kernel in the existing compositor, whichever renderer is chosen. That is the useful lesson from OceanSim.
- The planned 16 GB card is above Omniverse's minimum but the present RTX 4060 8 GB and the laptop's 8 GB GPU are below the stated RTX 3070 minimum, so the "reproducible on two machines" constraint fails today.
- 250 GB of minimum storage is larger than the Unreal footprint the owner already objected to.
- Path tracing two 4K views at 60 fps with thousands of per-frame-moving instances on a 5070 Ti-class card is not supported by any evidence found, and the animated-character reports point the other way. Omniverse updates scenes through USD/Fabric, which is built for correctness and interchange, not for pushing 10 k transforms per frame at 60 Hz.
- Python-first scripting and USD text scenes do fit constraint (a) very well; that is the only axis on which Omniverse beats the other options.

### Gaps
- No published frame rate for RTX Real-Time 2.0 at 4K on a 16 GB GeForce card. No data on per-frame update cost for 5-10 k point-instanced meshes or deforming meshes.
- Actual installed size of a minimal Kit app (the 250 GB figure is a system storage requirement, not the SDK size).
- Whether Kit runs in WSL2: not stated in the official requirements; not found elsewhere.
- Caustics, volumetric fog quality and DLSS versions in RT2: the RTX Renderer release notes were not retrieved.
- Details of the free licence (telemetry, account or NGC key requirement, GPU count) are in linked agreements I did not read.

---

## 5. Custom renderer on wgpu, Vulkan or Direct3D 12

### Takeaway
A narrow custom renderer is feasible and can reach the highest quality of any code-first option — the best-looking "Bevy" game is in fact a custom Vulkan renderer — but that result came from one of the industry's top rendering engineers, and experienced builders report that the invisible parts (temporal anti-aliasing, tuning) cost a year or more. It is a contender only if scoped as custom passes on top of an existing framework, not as a from-scratch engine.

### Cited Findings
- Tiny Glade: two developers (Anastasia Opara and Tomasz Stachowiak); started with Bevy "for everything, including rendering"; moved to a custom Vulkan renderer when "our needs outscaled what Bevy could provide at the time"; "we're still using a modified version of Bevy to this day" (for the ECS). `[first-hand]` — [80.lv interview](https://80.lv/articles/exclusive-tiny-glade-developers-discuss-bevy-proceduralism-publishers-cozy-games/)
- kajiya, Stachowiak's earlier Rust + Vulkan real-time GI renderer: "a spare-time experiment by one guy"; "does not currently aim to be a fully-featured renderer used to ship games"; "It's a hobby project, takes a lot of shortcuts, and is perpetually a work in progress"; "There are hard limit on mesh data and instance counts." The repository was archived on 1 Jun 2026: "This project is no longer maintained." Apache-2.0 / MIT. `[first-hand]` — [EmbarkStudios/kajiya](https://github.com/EmbarkStudios/kajiya)
- Usnul on writing the Shade WebGPU renderer from scratch after a decade on three.js: deferred "from the start, with TAA integrated from the start"; TAA took "collectively over a year" to tune; "I can say with certainty that Unreal looks better than Shade." `[first-hand]` — [Shade thread](https://discourse.threejs.org/t/shade-webgpu-graphics/66969/111)
- A Vulkanised 2025 talk by a five-person indie studio with one graphics engineer describes shipping a Vulkan + Rust game on Windows and macOS in about 100 days. `[first-hand, snippet; PDF not opened]` — [Vulkanised 2025 T54](https://vulkan.org/user/pages/09.events/vulkanised-2025/T54-Kane-Rogers-Wong-Adequate-Games.pdf)
- A LunarG talk on designing Vulkan renderers calls synchronisation the hardest part of Vulkan. `[practitioner, snippet]` — [Vulkanised 2025 T41](https://vulkan.org/user/pages/09.events/vulkanised-2025/T41-Charles-Giessen-LunarG.pdf)
- A team going custom, with the cost visible: OnceLost Games (The Wayward Realms) left Unreal Engine 5 for a proprietary engine in Dec 2025 ("This move gives us the control and flexibility needed to deliver the experience you've told us you want") and in the same announcement said they "won't be able to meet the end-of-year goal we previously set". `[first-hand via press]` — [PCGamesN](https://www.pcgamesn.com/the-wayward-realms/new-engine-ditches-unreal-engine-5)
- Teams going the other way: a Substack survey of in-house engines notes the cost of "initial development and any subsequent upkeep and upgrades" and that 343 Industries is believed to be abandoning its engine for Unreal; CD Projekt's move to Unreal is covered in PC Gamer. `[secondary, snippet]` — [Reconnect Recap](https://reconnectrecap.substack.com/p/game-engines-part-2-when-in-house), [PC Gamer](https://www.pcgamer.com/games/the-witcher/cd-projekts-switch-to-unreal-wasnt-motivated-by-cyberpunk-2077s-rough-launch-or-a-this-is-so-bad-we-need-to-switch-situation-says-senior-dev/)
- Reusable parts: `dlss_wgpu` was "open sourced" as a standalone crate for any wgpu renderer (Super Resolution and Ray Reconstruction, Vulkan only). `[official]` — [Bevy 0.17](https://bevy.org/news/bevy-0-17/), [dlss_wgpu](https://github.com/bevyengine/dlss_wgpu)
- DLSS integration needs a graphics API: Streamline lists DirectX 11/12 (Vulkan support arrived later); NGX initialises against D3D11, D3D12 or Vulkan. `[official + secondary, snippet]` — [NVIDIA Streamline](https://developer.nvidia.com/rtx/streamline/get-started), [DeepWiki NGX summary](https://deepwiki.com/NVIDIA/DLSS/4-ngx-sdk-integration)
- Bevy 0.20 exposes mesh shaders through `draw_mesh_tasks` and 0.19 made render passes ordinary ECS systems, i.e. Bevy is itself a base for custom passes. `[official]` — [Bevy 0.20](https://bevy.org/news/bevy-0-20/), [Bevy 0.19](https://bevy.org/news/bevy-0-19/)

### Inferences
- The aquarium's content is unusually friendly to a narrow renderer: one instanced draw of vertex-animated fish, about 20 skinned heroes, a static reef, one sun light with cascaded shadows, a froxel fog volume, a projected caustic texture, particles, TAA. No streaming world, no gameplay, no UI, no physics, fixed cameras. That is perhaps a tenth of what a general engine renderer handles.
- The parts that decide whether a viewer "wonders whether it is video" are exactly the parts that are hard to get right alone: temporal stability at 4K, shadow filtering, tone mapping and exposure, depth of field, motion blur, and the scattering model. Usnul's year on TAA is the honest precedent. DLSS (via `dlss_wgpu` or the NGX SDK) removes most of the anti-aliasing and upscaling risk, and that alone argues for Vulkan or D3D12 on Windows over any path that cannot reach DLSS.
- The realistic form of "custom" for this team is Bevy (or bare wgpu) as the frame, loader, instancing and DLSS host, with the underwater-specific passes written by hand. That keeps the fallback of Bevy's stock features and avoids writing a glTF loader, skinning, shadow atlas and device management.
- The fire precedent cuts both ways. It shows the team can write and tune physically based GPU code against a real reference. It was also a volumetric, mesh-free effect; a triangle pipeline with skinning, shadows and assets is a different and much larger body of work.
- AI agents write Vulkan and wgpu boilerplate competently; the open risk is visual tuning, which needs a reference-video gate like the fire's rather than code review.

### Gaps
- I found no first-hand report from an installation, simulation or visualisation team that chose a custom renderer over an engine and wrote up the outcome (good or bad). The searches for Rerun (wgpu), Foresight (Bevy) and Embark's Rust engine work did not run because the search budget was exhausted.
- No source for the engineering time Tiny Glade's renderer took.
- Availability and quality of open-source TAA / FSR 2-3 implementations for wgpu, and glTF loader and meshoptimizer crates: not researched.
- GPU selection: trivially controllable in a custom renderer (enumerate adapters), but not sourced.

---

## 6. CUDA-only inside WSL2 (OptiX, nvdiffrast, Gaussian-splat rasterisers, Warp, extending the existing CUDA-kernel renderer)

### Takeaway
No CUDA-only path is a credible main renderer in December 2026: OptiX in WSL2 is still an unsupported hack that breaks on every Windows driver update, nvdiffrast's licence allows research or evaluation only and it is not a renderer, fast Gaussian-splat rasterisers are for static captured scenes, and no temporal upscaler is callable from pure CUDA. The zero-copy hand-over is real, but it would be bought by giving up hardware rasterisation and DLSS.

### Cited Findings

OptiX in WSL2
- NVIDIA Developer Forums, 4 Sep 2026, "Running OptiX on WSL (2026 version)": NVIDIA is "still working (slowly) on official OptiX support in the WSL drivers"; the instructions are "unofficial" with "no support and no guarantee they'll even work"; "an experimental, unsupported workaround", with native Windows or Linux recommended for production. The method copies `libnvoptix`, `libnvidia-rtcore`, `libnvidia-gpucomp` and `nvoptix.bin` from a matching Linux driver into `C:/Windows/System32/lxss/lib`, and must be redone "whenever the Windows display driver is updated". It warns of possible WSL instability or a Windows display-driver crash. Current SDK is OptiX 9.1. The post does not state that RTX hardware acceleration was verified and gives no performance numbers. `[official forum, NVIDIA-relayed]` — [NVIDIA forum](https://forums.developer.nvidia.com/t/running-optix-on-wsl-2026-version/382414)
- Independent confirmation and a performance warning from the Mitsuba 3 project: OptiX on WSL 2 "is not yet officially supported" but "it *is* possible to get it to run in practice... Use them at your own risk"; "Using CUDA and OptiX through WSL degrades performance", and profiling there "will not be representative". `[first-hand, independent project]` — [Mitsuba: OptiX on WSL 2](https://mitsuba.readthedocs.io/en/latest/src/optix_setup.html)
- CUDA on WSL User Guide 13.5 (updated 3 Dec 2026): "OpenGL-CUDA interoperability is not yet supported"; "Applications relying on OpenGL will not work"; NVML does not support all queries (GPU utilisation, active compute processes); pinned system memory "availability for applications is limited"; with the container toolkit "it is not possible to filter for specific GPU devices by using specific index numbers". The guide does not mention OptiX, Vulkan or the Video Codec SDK. `[official]` — [CUDA on WSL User Guide](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)

DLSS or other upscalers from CUDA
- A developer reported `NVSDK_NGX_CUDA_Init` returning FeatureNotSupported, and another that the CUDA API for DLSS Ray Reconstruction "was not enabled in public drivers"; the suggested route is NGX's Vulkan functions with CUDA/OptiX buffers shared into Vulkan. `[community, snippet]` — [NVIDIA forum](https://forums.developer.nvidia.com/t/ngx-reports-dlss-rr-as-unavailable-on-linux/353770)
- NVIDIA Image Scaling SDK supports DX11, DX12 and Vulkan. `[official, snippet]` — [NVIDIA Image Scaling](https://developer.nvidia.com/image-scaling)

nvdiffrast
- Licence is the "Nvidia Source Code License (1-Way Commercial)": "The Work and any derivative works thereof only may be used or intended for use non-commercially", where non-commercially means "for research or evaluation purposes only and not for any direct or indirect monetary gain." `[official]` — [nvdiffrast LICENSE](https://raw.githubusercontent.com/NVlabs/nvdiffrast/main/LICENSE.txt)
- It is a PyTorch library of differentiable primitives (rasterise, interpolate, texture, antialias): "nvdiffrast has no built-in camera models, lighting/material models, etc."; no anisotropic filtering; requires PyTorch 2.7+, "Linux or Windows", "a high-end NVIDIA GPU"; has a `RasterizeCudaContext`; no outside contributions accepted. `[official]` — [nvdiffrast docs](https://nvlabs.github.io/nvdiffrast/)

Gaussian-splat rasterisers
- NVIDIA's HiGS renderer (rendering whitepaper May 2026) "is integrated in gsplat". Mean over seven Mip-NeRF 360 scenes: HiGS 1937 fps at 1080p and 1214 fps at 4K; gsplat's reference renderer 541 and 275; original 3DGS 286 and 102. A 75 M-Gaussian capture renders in 10.29 ms at 4K. Measured on an RTX PRO 6000 Blackwell (workstation flagship). The pages say nothing about dynamic or animated Gaussians, depth output or compositing with meshes. `[official, research]` — [HiGS rendering](https://research.nvidia.com/labs/sil/projects/higs/rendering.html), [HiGS](https://research.nvidia.com/labs/sil/projects/higs/)
- A second HiGS page gives different headline figures (1533 fps at 4K, gsplat 657 in a "balanced" view); the two tables are not reconciled. `[official, conflicting]` — [HiGS](https://research.nvidia.com/labs/sil/projects/higs/)
- Dynamic-scene research exists (Hybrid Gaussian Splatting "up to 125 FPS at 4K"; 4DGS-1K; "1000+ FPS 4D Gaussian Splatting"), but these replay captured time-varying scenes; none describes externally driven per-instance animation. `[research, snippet]` — [arXiv 2512.14352](https://arxiv.org/pdf/2512.14352v1), [arXiv 2503.16422](https://arxiv.org/html/2503.16422v1)
- NVIDIA's own real-time splat sample, `vk_gaussian_splatting`, is Vulkan, and in 2026.2 added GGX PBR materials and path-traced lighting — i.e. the vendor's route to mixing splats with meshes is hardware Vulkan, not CUDA. `[official, snippet]` — [NVIDIA blog](https://developer.nvidia.com/blog/real-time-gpu-accelerated-gaussian-splatting-with-nvidia-designworks-sample-vk_gaussian_splatting), [radiancefields.com](https://radiancefields.com/vksplatting-2026.2-replaces-phong-with-ggx-pbr-materials-and-adds-path-traced-lighting)
- Babylon.js 9.0 and Kit 110 both added Gaussian-splat support inside a mesh renderer. `[official]` — [Babylon.js 9.0](http://blogs.windows.com/windowsdeveloper/2026/03/26/announcing-babylon-js-9-0/), [Kit 110.0](https://docs.omniverse.nvidia.com/dev-guide/latest/release-notes/110_0.html)

Warp
- Warp offers `wp.Mesh` with BVH ray queries (`wp.mesh_query_ray`) and example kernels that ray-cast a mesh per pixel and shade from normals or textures (`example_raycast.py`, a differentiable `example_diffray.py`). I found no real-time renderer in Warp and no 2026 release adding one. `[official examples, snippet]` — [NVIDIA Warp](https://github.com/NVIDIA/warp), [warp.Mesh docs](https://nvidia.github.io/warp/latest/api_reference/_generated/warp.Mesh.html)

### Inferences
- The workload is about 1.0 billion shaded pixels per second (2 x 3840 x 2160 x 60) over several million deforming, textured, shadowed triangles. I found no evidence of any CUDA software rasteriser or CUDA ray caster doing that. Hardware rasterisation plus DLSS exists precisely because this is expensive; a pure-CUDA path forgoes both the fixed-function rasteriser and every vendor temporal upscaler.
- OptiX in WSL2 fails constraint (d) on its own terms: an unattended system that stops working after a Windows driver update, with a documented risk of crashing the Windows display driver, on a box that also runs the house AV stack. Rule out.
- nvdiffrast fails twice: a home entertainment installation is neither research nor evaluation under a plain reading of its licence, and it supplies only rasterise/interpolate/texture primitives inside PyTorch, with no shading, shadows or skinning.
- Gaussian splats are the one place CUDA-in-WSL2 is fast enough (hundreds of fps at 4K even discounting the test GPU heavily). They suit a static, captured or pre-baked backdrop (a reef or rockwork scanned or path-traced offline and converted). They do not suit thousands of independently animated fish, and compositing splats with depth-correct animated meshes is not addressed by the fast CUDA rasterisers. Possible as a background layer later; not a main renderer.
- Extending the team's own CUDA-kernel renderer is sensible for what it is already good at: screen-space and volumetric work on frames that have arrived — water-column absorption and backscatter from depth (the OceanSim model), god rays, marine snow, caustic modulation, grain, final grade. That needs the Windows-side renderer to send depth as well as colour, which complicates the transport (a second stream or a packed format).
- So the architecture implied by the evidence is hybrid: hardware-rasterised geometry and lighting on Windows with DLSS, medium and look in the existing CUDA compositor in WSL2. The zero-copy advantage of an all-CUDA renderer is real but small next to what it costs.
- Raw frame transport for scale: BGRA 4K is about 33 MB per frame, so two views at 60 fps is about 4 GB/s over a socket (about 1.5 GB/s as NV12). That is why an encoded hop (NVENC to NVDEC) or the browser's WebCodecs path is the practical transport.

### Gaps
- nvdiffrast's CUDA rasteriser limits: I recall its documentation stating a 2048x2048 maximum output resolution (dimensions in multiples of 8) and a per-batch triangle cap, which would rule out a direct 4K target, but two fetches of the docs page did not surface that passage. Unverified.
- cudaraster (Laine and Karras, 2011) performance relative to hardware rasterisation: not retrieved.
- Whether OptiX in WSL2 actually uses RT cores, and its frame rate: no source states it. Not worth testing given the support status.
- gsplat's licence and Warp's licence: I believe both are Apache-2.0 but did not source it.
- Whether the Video Codec SDK (NVENC/NVDEC) limitations in WSL2 are documented anywhere official: the CUDA WSL guide is silent; the existing pipeline already proves NVENC works there.
- No third-party practitioner account of a production real-time renderer running purely on CUDA in WSL2 was found. Absence of evidence, but a telling one.

---

## 7. Every option: licence, footprint, GPU selection, most realistic work produced

### Takeaway
Licences are not a blocker for anything except nvdiffrast; footprints range from under a gigabyte (browser) to a 250 GB system requirement (Omniverse); and no code-first option has a public example of near-photoreal underwater output — the best "looks real" evidence in this whole group is a custom Vulkan renderer (Tiny Glade), which is stylised.

### Cited Findings

| Option | Licence | Stated footprint / minimums | Where it can run | Best public evidence of quality |
|---|---|---|---|---|
| Bevy 0.20 | Open source; `dlss_wgpu` Apache-2.0/MIT; DLSS SDK under NVIDIA's licence, not redistributable by the crate — [dlss_wgpu](https://github.com/bevyengine/dlss_wgpu) | Not stated officially | Windows/Linux Vulkan for DLSS — [Bevy 0.17](https://bevy.org/news/bevy-0-17/) | Engine examples and stress tests; Tiny Glade uses its ECS, not its renderer — [80.lv](https://80.lv/articles/exclusive-tiny-glade-developers-discuss-bevy-proceduralism-publishers-cozy-games/) |
| three.js r188 | MIT (Aurelia is MIT) — [aurelia](https://github.com/holtsetio/aurelia) | Not stated | Chrome on Windows; hardware encode needs Chrome 158+, Win 11 24H2 — [Chrome](https://developer.chrome.com/blog/d3d12-video-encoding) | Aurelia jellyfish; Utsubo's Expo 2025 Osaka installation (1 M particles) — [Utsubo](https://www.utsubo.com/blog/threejs-vs-babylonjs-vs-playcanvas-comparison) |
| Babylon.js 9.x | Not sourced here | Not stated | As above | First-party demos in the 9.0 announcement — [Babylon 9.0](http://blogs.windows.com/windowsdeveloper/2026/03/26/announcing-babylon-js-9-0/) |
| Filament 1.82.0 | See LICENSE file (not named in README) — [README](https://raw.githubusercontent.com/google/filament/main/README.md) | Not stated | GL 4.1+/Vulkan/Metal/WebGPU; CPU via lavapipe — [Open3D](https://www.open3d.org/docs/latest/tutorial/visualization/cpu_rendering.html) | Adopted by MuJoCo and Open3D for visualisation — [MuJoCo](https://mujoco.readthedocs.io/en/latest/changelog.html) |
| Omniverse Kit 110 | Free for development and production since May 2026 — [licence](https://docs.omniverse.nvidia.com/dev-guide/latest/common/NVIDIA_Omniverse_License_Agreement.html) | Min RTX 3070, 16 GB RAM, 250 GB storage — [requirements](https://docs.omniverse.nvidia.com/dev-guide/latest/common/technical-requirements.html) | Windows 11, Ubuntu 22.04-26.04; WSL not mentioned | Path-traced product and factory visualisation; OceanSim (water done as a post-process) — [OceanSim](https://arxiv.org/html/2503.01074v2) |
| Custom Vulkan/wgpu | Own code; kajiya Apache-2.0/MIT (archived) — [kajiya](https://github.com/EmbarkStudios/kajiya) | Smallest possible | Windows-side for DLSS | Tiny Glade — [80.lv](https://80.lv/articles/exclusive-tiny-glade-developers-discuss-bevy-proceduralism-publishers-cozy-games/) |
| OptiX in WSL2 | NVIDIA SDK licence (not read) | Driver-file surgery per update — [NVIDIA forum](https://forums.developer.nvidia.com/t/running-optix-on-wsl-2026-version/382414) | Unsupported in WSL2 | Offline renderers (e.g. Mitsuba) — [Mitsuba](https://mitsuba.readthedocs.io/en/latest/src/optix_setup.html) |
| nvdiffrast | Research or evaluation only — [LICENSE](https://raw.githubusercontent.com/NVlabs/nvdiffrast/main/LICENSE.txt) | PyTorch 2.7+ | Linux/Windows | Differentiable-rendering research |
| gsplat + HiGS | Not sourced | Not stated | CUDA | Photoreal static captures at 1000+ fps on a flagship card — [HiGS](https://research.nvidia.com/labs/sil/projects/higs/rendering.html) |

- Multi-GPU: the CUDA WSL guide notes containers cannot filter GPUs by index (`--gpus all` only); Kit has `/renderer/multiGpu/` settings. `[official]` — [CUDA on WSL User Guide](https://docs.nvidia.com/cuda/wsl-user-guide/index.html), [Kit 110.0 release notes](https://docs.omniverse.nvidia.com/dev-guide/latest/release-notes/110_0.html)

### Inferences
- None of these options has a public, near-photoreal underwater scene to point at. For every one of them the aquarium would be the most realistic thing yet made with it in this genre. That is a material risk signal compared with the big engines, and the report writer should set it against whatever evidence the other researchers found for those.
- GPU selection is easy in a custom or Bevy renderer (explicit adapter choice), awkward in Chrome, and configuration-driven in Kit. Not a deciding factor.

### Gaps
- Measured install sizes for Bevy toolchain, a three.js project, Filament build, a minimal Kit app: none sourced.
- Babylon.js, Filament, gsplat, Warp and OptiX licence texts were not read.

---

## 8. Verdict: which are serious contenders against the big engines, and which are ruled out

### Takeaway
Two are serious contenders — Bevy on Windows (stock features plus hand-written underwater passes, DLSS for 4K) and three.js/Babylon.js WebGPU in Chrome (fastest to iterate, built-in hardware-encode transport) — with a fully custom renderer as a high-risk variant of the first. Omniverse, Filament and every CUDA-only path are ruled out as the main renderer; CUDA keeps a valuable role as the medium-and-look stage in the existing compositor.

### Cited Findings
- Bevy: DLSS on Vulkan, volumetric fog and lighting, headless and externally driven examples, device-loss recovery, GPU-driven instancing — [Bevy 0.17](https://bevy.org/news/bevy-0-17/), [examples README](https://raw.githubusercontent.com/bevyengine/bevy/main/examples/README.md), [Bevy 0.19](https://bevy.org/news/bevy-0-19/); against: breaking render API in 0.19 and shader language in 0.20 — [Bevy 0.20](https://bevy.org/news/bevy-0-20/); "AI knowledge lags behind" — [Reinhart](https://deadmoney.gg/news/articles/migrating-away-from-rust); not easy to call production ready — [JMS55](https://jms55.github.io/posts/2025-09-03-bevy-fifth-birthday)
- Browser: hardware HEVC/AV1 from GPU-resident canvas frames in Chrome 158 — [Chrome](https://developer.chrome.com/blog/d3d12-video-encoding); Aurelia as aquatic prior art — [aurelia](https://github.com/holtsetio/aurelia); against: "They can't compete on the high-end visuals because of the architecture of the engine itself" — [Usnul](https://discourse.threejs.org/t/shade-webgpu-graphics/66969/111); repeated performance regressions — [forum, r182](https://discourse.threejs.org/t/webgpu-significant-performance-drop-and-shadow-quality-regression-in-r182-vs-webgl-r170/89322), [forum, r183](https://discourse.threejs.org/t/webgpurenderer-2x-slower-cpu-and-5-10x-slower-first-frame-than-webglrenderer-on-many-mesh-scenes-r183-same-on-both-backends/91904)
- Custom: Tiny Glade shows the ceiling — [80.lv](https://80.lv/articles/exclusive-tiny-glade-developers-discuss-bevy-proceduralism-publishers-cozy-games/); a year on TAA and "Unreal looks better" show the cost — [Usnul](https://discourse.threejs.org/t/shade-webgpu-graphics/66969/111); kajiya archived — [kajiya](https://github.com/EmbarkStudios/kajiya)
- Omniverse: 250 GB / RTX 3070 minimums — [requirements](https://docs.omniverse.nvidia.com/dev-guide/latest/common/technical-requirements.html); animated-actor slowdowns — [forum](https://forums.developer.nvidia.com/t/actorcore-characters-walk-very-slow-in-kit-108/352184)
- Filament: "Global fog" only, no volumetrics, no Python — [README](https://raw.githubusercontent.com/google/filament/main/README.md)
- OptiX in WSL2: "experimental, unsupported workaround", redo on each driver update — [NVIDIA forum](https://forums.developer.nvidia.com/t/running-optix-on-wsl-2026-version/382414); nvdiffrast: research or evaluation only — [LICENSE](https://raw.githubusercontent.com/NVlabs/nvdiffrast/main/LICENSE.txt)

### Inferences

Ranking for this project (my judgement from the evidence above):

1. **Bevy on Windows, pinned to one release, with custom underwater passes — serious contender.** Best feature coverage, only code-first option with DLSS, purpose-made headless/externally-driven modes, recoverable device loss. Costs: Rust compile loop, API churn that specifically hurts AI agents, weak animation tooling, no quality precedent in this genre, frames must cross to WSL2. Mitigations: pin the version, vendor its examples and source for agents to read, drive animation in vertex shaders from the Python snapshot rather than through Bevy's animation system.
2. **three.js (or Babylon.js) WebGPU in Chrome — serious contender, lower ceiling, lowest effort.** Hot reload, tiny footprint, strongest agent familiarity, compute-shader effects, and a transport that needs no capture step. Costs: no DLSS (native-resolution shading or hand-rolled upscaling), a renderer that regressed twice in 2026, browser frame pacing and multi-day stability unproven, and an experienced practitioner's view that the architecture caps high-end visuals. Best fit if the look leans on procedural shading and post rather than dense PBR geometry. A cheap first spike: one 4K60 view, `prefer-hardware` HEVC, 24 hours.
3. **Fully custom Vulkan/D3D12 renderer — contender only as an evolution of option 1.** Highest ceiling and full control; the evidence says the hidden cost is temporal stability and tuning, and the one outstanding example was built by a specialist. Start inside Bevy/wgpu and replace passes as needed rather than starting from an empty file.
4. **Ruled out as main renderer:**
   - *Omniverse Kit / RTX*: wrong product class (simulation fidelity, not 60 fps show output), below-minimum hardware on two of three GPUs today, 250 GB storage minimum, no evidence of handling thousands of per-frame-animated instances at 4K60.
   - *Filament*: no volumetric medium, no DLSS, no Python; strictly dominated by Bevy for this brief.
   - *OptiX in WSL2*: unsupported; breaks on driver updates; documented crash risk. Incompatible with unattended running.
   - *nvdiffrast*: licence excludes this use; not a renderer.
   - *Gaussian splats as the renderer*: static content only in the fast CUDA rasterisers. Keep in mind as a possible photoreal static backdrop layer later.
   - *Warp*: a simulation kernel framework with ray-query examples, not a renderer.
   - *Extending the CUDA-kernel renderer into a triangle renderer*: would mean writing a software rasteriser, skinning, shadows and temporal upscaling with no vendor help, to save one encode/decode hop.
5. **Keep CUDA for the medium.** Whatever draws the geometry, the existing compositor is the right home for depth-based absorption and backscatter, light shafts, particles and grade — provided the renderer also delivers depth.

On the wider question the owner is asking (is any of this a match for a big engine?): on documented features Bevy gets close for this narrow content; on demonstrated results nothing here does. Every third-party voice found that has used both sides (Usnul, Reinhart, the HackerNoon comparison) says the engine gives higher fidelity or faster progress out of the box, and the code-first wins are control, footprint and iteration. Opinion is divided only on how much the gap matters for a narrow, fixed-camera scene, and no source found addresses that case directly.

### Gaps
- No head-to-head image comparison of any of these against Unreal/Unity/Godot for underwater content exists in what I found; the ranking is judgement from features, practitioner statements and absence of counter-examples.
- The decisive unknowns are measurable in a few days each and were not found in any source: (1) Bevy 0.20, two 4K targets via DLSS from 1440p, volumetric fog + cascaded shadows + 10 k instanced animated fish, frame time on a 16 GB card; (2) Chrome 158 WebCodecs, two 4K60 hardware HEVC streams from WebGPU canvases, stability over 24 h; (3) cost and quality loss of the Windows-to-WSL2 hop with a depth channel.
- Third-party coverage is thinner than requested: the search budget was exhausted before searches on installation studios (custom vs engine), Embark's Rust engine wind-down, Rerun/Foresight production reports and Bevy animation-instancing benchmarks could run. A follow-up pass could fill these.
