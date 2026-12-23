# Underwater realism from first principles: phenomena, real-time techniques, and what each demands of a rendering platform

Researcher notes, 23 Dec 2026. Scope: technique and requirements only; no engine is evaluated beyond noting which capabilities a technique needs.

How to read the source tags:
- **[PR]** peer-reviewed paper; **[OD]** official documentation or vendor engineering post; **[PRESS]** press or review site; **[FORUM]** forum, blog or tutorial.
- **(read)** I read the page or paper text. **(search summary)** I only saw a search-engine summary of the page, so wording is less certain; where one summary covered several results, the link given is the most likely source among them and should be opened before the claim is quoted.
- **[pre-2022]** older than 2022, so possibly superseded.

Research limits: PDF slide decks (Horizon Forbidden West water, Abzu GDC) could not be opened; no technical breakdown was found for Subnautica 2, Avatar: Frontiers of Pandora or Sea of Thieves underwater rendering. These are listed as gaps, not filled from memory.

---

## 1. Water as a participating medium: absorption, scattering, veiling light, visibility and colour loss

### Takeaway
The "underwater look" is a per-wavelength problem that ordinary engine fog does not solve: fog assumes one extinction for all colours, while water removes red within metres and adds a blue-green veiling light that grows with distance. The accepted real-time answer has two levels: a per-channel post-process on colour plus depth with separate attenuation and backscatter coefficients (robotics simulators), or the 2024 spectral method (8 wavelength bands, froxel single scattering plus an analytic multiple-scattering term), which costs about 5 ms at 1080p on a GTX 1660 Super and was built as a custom deferred shader.

### Cited Findings

**The image formation models**
- The classic model writes the image as a sum of three terms per colour channel: direct signal attenuated by absorption, forward scatter (object light arriving after small-angle scattering), and backscatter (light that never came from the object and washes out colour and contrast). UNav-Sim uses this form, I_c = D_c + F_c + B_c. [PR] (read) — [UNav-Sim, arXiv 2310.11927](https://arxiv.org/pdf/2310.11927)
- Akkaynak and Treibitz (CVPR 2018) showed from oceanographic measurements that the wideband coefficient governing backscatter is different from the one governing the direct signal, and that the old single-coefficient model is therefore wrong. [PR] (search summary of the primary paper) — [A Revised Underwater Image Formation Model](https://openaccess.thecvf.com/content_cvpr_2018/html/Akkaynak_A_Revised_Underwater_CVPR_2018_paper.html)
- In the revised model the direct-signal coefficient depends on range, object reflectance, ambient light, sensor response and water properties; the backscatter coefficient depends on ambient light, sensor response and the water's scattering and absorption. [PR] (search summary) — [CVPR 2018 paper PDF](https://openaccess.thecvf.com/content_cvpr_2018/papers/Akkaynak_A_Revised_Underwater_CVPR_2018_paper.pdf)
- The form used in practice, as implemented in OceanSim: I_c = J·exp(−β_attn,c·d) + B∞,c·(1 − exp(−β_bs,c·d)), with J the in-air render, d the depth image, and separate per-channel attenuation, backscatter and veiling-light values. [PR, IROS 2025] (read) — [OceanSim, arXiv 2503.01074v2](https://arxiv.org/html/2503.01074v2)

**Water types and coefficients**
- Jerlov's classification sorts waters by spectral transmittance of downwelling light, from the clearest open ocean (type I) to the most turbid coastal (9C); the types are defined by the diffuse downwelling attenuation coefficient Kd. [OD/textbook] (search summary) — [UW Ocean 285 text, Absorption](https://uw.pressbooks.pub/ocean285/chapter/absorption/)
- Pure-water absorption is "weak in the blue and strong in the red" and varies with temperature and salinity; the reference spectrum is Pope and Fry (1997). The page gives the curve as a figure, not numbers. [OD] (read) — [Ocean Optics Web Book, absorption by pure water](https://www.oceanopticsbook.info/view/absorption/absorption-by-pure-water)
- Absorption and scattering coefficients for the Jerlov types were back-derived from the Kd values (Solonenko and Mobley 2015), and thousands of modern Kd measurements exist beyond Jerlov's. [PR] (read, as cited in Monzon et al.) — [Monzon et al. 2024](https://graphics.unizar.es/papers/Monzon2024underwater.pdf); primary: [Applied Optics 54, 5392](https://dx.doi.org/10.1364/ao.54.005392)

**State of the art in real time: Monzon, Gutierrez, Akkaynak, Muñoz, "Real-Time Underwater Spectral Rendering", Computer Graphics Forum 43(2), Eurographics 2024** [PR] (read) — [paper PDF](https://graphics.unizar.es/papers/Monzon2024underwater.pdf), [project page with Shadertoy demo](https://graphics.unizar.es/projects/EG24Underwater/)
- On what games do: "The most common approach in real-time engines is just a tinted fog approach, where radiance is attenuated exponentially", with depth-dependent ambient light added "without following physical interactions".
- On why fog is the wrong tool: real-time fog techniques "are only suitable for the atmosphere since they assume monochromatic extinction. In water bodies, however, extinction has a strong wavelength dependency."
- On shipped games: "in Subnautica (2018) the rules of physics are broken to allow for more compelling colors and improved visibility."
- Method: split single scattering from multiple scattering.
  - Single scattering (sharp sun-driven patterns near the surface, volumetric shadows) uses standard froxel lighting, "widely used in game engines", here the one already in Unity HDRP, with a Henyey-Greenstein phase function, g = 0.8.
  - Multiple scattering (the ambient blue field that dominates with depth) uses Kd in a closed-form expression evaluated in constant time per wavelength, including upwelling light reflected off the seafloor.
  - Sunlight is refracted by using a second directional light oriented by Snell's law for everything under water.
- Spectral resolution: 8 wavelength bands is "a good trade-off"; the bands are converted to RGB through a sensor response curve. An RGB-only version of the same method shows a visible colour difference against the path-traced reference.
- Against the previous real-time method (Chen et al. 2022, "USSim", which works with wideband XYZ coefficients and a constant scene depth), the spectral method halves RMSE against path-traced ground truth on average.
- Cost at 1080p on a GTX 1660 Super: single scattering 3.57 ms (256 froxel slices), multiple scattering 1.8 ms for 8 bands (about 0.056 ms per band plus 1.17 ms), rest of the frame 11.07 ms, total 16.44 ms. Over 30 fps on a GTX 1050.
- Implementation: "a deferred shader in Unity's High Definition Render Pipeline", "adding support for spectral data" and "combining it with the volumetric buffer computed by HDRP's implementation of froxel lighting". The authors say it "can be integrated into different rendering pipelines".
- Stated limits: homogeneous water and an isotropic phase function for multiple scattering (real ocean particles are strongly forward scattering, g = 0.924, usually modelled with Fournier-Forand); "multiple scattering does not consider occlusions or local light sources".
- Also noted: veiling light has an angular dependence that earlier real-time methods ignored (they treat ambient as a scene constant).

**What the robotics simulators accept**
- OceanSim (NVIDIA Isaac Sim, IROS 2025): the underwater look is a GPU post-process on the rendered RGB and depth images (NVIDIA Warp), with user-tuned per-channel coefficients. Caustics and light shafts are not mentioned. Coefficients were hand-tuned against real images of one colour board in two views. [PR] (read) — [OceanSim](https://arxiv.org/html/2503.01074v2)
- OceanSim's colour-accuracy test (mean RGB angular error, two views): OceanSim 7.88° and 13.78°; UNav-Sim rebuilt in UE 5.1 9.96° and 12.61°; default Isaac Sim camera 14.97° and 22.39°; HoloOcean 19.01° and 16.72°. [PR] (read) — [OceanSim](https://arxiv.org/html/2503.01074v2)
- OceanSim on its peers: HoloOcean "does not accurately model water column effects in image rendering"; UNav-Sim's image formation model is "difficult to customize and has not been validated against real underwater imagery". [PR] (read) — [OceanSim](https://arxiv.org/html/2503.01074v2)
- UNav-Sim (UE5, 2023) relies on the engine's own water volume shading: scattering "with Schlick Phase Functions", transparency "implicitly handled within the volume shading model", refraction by distorting depth and colour samples beneath the surface, plus Lumen and Temporal Super Resolution. Its own table rates rendering quality: UWSim, UUV Simulator and DAVE (all Gazebo-based) "Low"; MARUS (Unity) "Moderate"; HoloOcean (UE4) "High"; itself "Highest". These are the authors' qualitative labels, not measurements. [PR] (read) — [UNav-Sim](https://arxiv.org/pdf/2310.11927)
- HoloOcean 2.0 (preview, 2025) moves to Unreal Engine 5.3; the preview describes environment and scene upgrades, not a new light-transport model. [PR preprint] (search summary) — [A Preview of HoloOcean 2.0](https://arxiv.org/html/2510.06160v1)
- Stonefish uses its own OpenGL renderer (no external engine); the v1.0 rewrite of the ocean and underwater pipeline needs OpenGL 4.3 compute shaders, and it models wavelength-dependent absorption and scattering based on Jerlov water types. [OD] (search summary) — [Stonefish docs](https://stonefish.readthedocs.io/en/latest/), [changelog](https://github.com/patrykcieslak/stonefish/blob/v1.3/docs/changelog.rst)
- A 2026 paper states that Stonefish's native model suits shallow and coastal water and pairs it with an external deep-sea renderer applied at the image level. [PR preprint] (search summary) — [Beyond Shallow-Water Photorealism, arXiv 2608.26888](https://arxiv.org/pdf/2608.26888)

### Inferences
- Every simulator and the 2024 state-of-the-art paper implemented the water column as custom shader code on top of the host renderer (post-process on colour plus depth, or a deferred shader reading the froxel buffer). None obtained it from an engine setting. The platform requirement is therefore "can I insert a full-screen pass that reads scene depth and the volumetric lighting buffer, and can transparent materials evaluate the same function per fragment", not "does the engine have underwater fog".
- A colour-plus-depth post-process is wrong for anything that does not write depth (jellyfish, fins, particles): the pass fogs them by the distance of whatever is behind them. Transparent materials have to compute attenuation and in-scatter in their own shader. This follows from how the OceanSim-style pass works; I found no source stating it directly.
- For the two kinds of scene in this project the medium matters differently. Open ocean and reef: path lengths of tens of metres, so veiling light and colour loss dominate the picture and conveniently hide the far field. Tank scenes (jellyfish gallery, shark tank, planted tank): path lengths of a few metres, so the medium is a subtle haze and local lamps matter; the Monzon multiple-scattering term does not cover local lights or occlusion, so tanks lean on plain froxel single scattering.
- Spectral (8-band) evaluation is cheap (under 2 ms at 1080p on a 2019 mid-range card) and removes the main colour error of RGB methods. Cost at 4K is not reported; the multiple-scattering term is a per-pixel shader and should scale with pixel count, the froxel pass should not.
- Background knowledge, not verified this session: pure-water absorption is roughly 0.005 to 0.01 per metre in the blue and about 0.3 to 0.6 per metre at 650 to 700 nm (Pope and Fry 1997), which is why red is gone within a few metres of path while blue travels tens of metres. Treat the numbers as approximate until checked.

### Gaps
- Numeric Jerlov coefficient tables were not retrieved (they are in Solonenko and Mobley 2015 and the Monzon supplemental).
- I could not read the Akkaynak-Treibitz primary text or the Sea-thru paper directly; statements rest on search summaries and on papers that implement the model.
- No source was found for how DAVE or HoloOcean 1.x implement water colour beyond the one-line assessments above.
- No game-industry talk on a physically based water column was found; Monzon's summary ("tinted fog") is the best available characterisation.

---

## 2. Sunlight through a wavy surface: caustics, light shafts, Snell's window

### Takeaway
Three families of real-time caustics exist: a scrolling projected texture (cheapest, no link to the actual waves), caustics computed from the wave surface in light space (area-ratio or caustic-map methods, rasterisation only), and photon-style caustic maps traced against scene geometry with hardware ray tracing (0.5 to 2 ms on RTX cards at 1080p to 1440p). No 2024 to 2026 paper or shipped-game breakdown was found that supersedes these, and nothing found shows any engine shipping correct underwater caustics on animals plus matching light shafts as a stock feature.

### Cited Findings

**Wave-derived caustics by rasterisation**
- Evan Wallace's method (WebGL Water demo 2011, article 2016): refract a light-space grid through the water surface and set brightness from the ratio of each triangle's original area to its refracted area; the ratio is obtained in the fragment shader from screen-space derivatives of old and new vertex positions, so only vertex and fragment shaders are needed. It avoids tracing many rays but "only works in certain cases". [FORUM, author's article] [pre-2022] (search summary; page returned 403) — [Rendering Realtime Caustics in WebGL](https://medium.com/@evanwallace/rendering-realtime-caustics-in-webgl-2a99a29a0b2c), [demo](https://madebyevan.com/webgl-water)
- Martin Renou (2020) extends the same idea with a ray-intersection step so the caustics land on arbitrary scene geometry. [FORUM] [pre-2022] (search summary) — [Real-time rendering of water caustics](https://medium.com/@martinRenou/real-time-rendering-of-water-caustics-59cda1d74aa)
- Papadopoulos and Papaioannou (2009) give a real-time approximation of photon mapping for underwater caustics and god rays, designed to fit into a game engine on commodity GPUs. [PR] [pre-2022] (search summary) — [paper](https://graphicon.ru/html/2009/conference/se5/29/29_Paper.pdf)
- Liktor and Dachsbacher render volumetric caustics by projecting caustic light beams into participating media at real-time rates. [PR] [pre-2022] (search summary) — [Volume Caustics preprint](https://cg.ivd.kit.edu/downloads/VolumeCaustics_Preprint.pdf)

**Ray-traced caustic maps (hardware ray tracing)**
- Gruen's GDC 2019 method: render the water surface from the light's view into a caustics map, trace one refracted (or reflected) ray per texel into the scene, and accumulate hits; "water surfaces only require one-bounce reflection or refraction to generate caustics". [OD] [pre-2022] (search summary) — [NVIDIA: Working with ray-traced water caustics in DXR](https://developer.nvidia.com/blog/working-with-ray-traced-water-caustics-in-dxr/)
- NVIDIA's UE4 implementation (Ouyang and Yang, 8 Dec 2020) adds photon difference scattering (each hit drawn as a quad footprint), a procedural caustic mesh (hits form a mesh that is rasterised, sharp at low map resolution) and cascaded caustic maps for large water bodies. Requirements: DXR, compute shaders, light-view and screen-space buffers, a denoise pass. [OD] [pre-2022] (read) — [Generating Ray-Traced Caustic Effects in UE4, Part 2](https://developer.nvidia.com/blog/generating-ray-traced-caustic-effects-in-unreal-engine-4-part-2/)
- Its cost: under 13% of frame time in all tests, roughly 0.5 to 2 ms per caustic-casting light, measured at 1920×1080 and 2560×1440 with a 1024² caustics map; a half-resolution caustics buffer cut the cost 40 to 50%. Ray cost scales with map size, footprint drawing with screen resolution. [OD] [pre-2022] (read) — [same](https://developer.nvidia.com/blog/generating-ray-traced-caustic-effects-in-unreal-engine-4-part-2/)
- It covers refracted caustics under water and reflected ones above, on surfaces only; volumetric caustics are explicitly left to Gruen's Ray Tracing Gems chapter. It shipped only in NVIDIA's NVRTX_Caustics branch (UE 4.25.3), not in mainline Unreal. [OD] [pre-2022] (read) — [same](https://developer.nvidia.com/blog/generating-ray-traced-caustic-effects-in-unreal-engine-4-part-2/)
- A user thread shows the caustics branch was carried to UE 5.1 and was not trivial to get working. [FORUM] (search summary) — [NVIDIA developer forum](https://forums.developer.nvidia.com/t/cant-get-water-caustics-to-work-in-the-5-1-caustics-branch/261303)
- Ray Tracing Gems (2019) chapter 14 covers volumetric water caustics in single-scattering media with DXR; Ray Tracing Gems II (2021) chapter 30 gives two real-time ray-traced caustics techniques. [PR/book] [pre-2022] (search summary) — [RTG ch. 14](https://rd.springer.com/content/pdf/10.1007/978-1-4842-4427-2_14.pdf), [RTG II ch. 30](https://developer.download.nvidia.com/ray-tracing-gems/rtg2-chapter30-preprint.pdf)
- Kougianos and Moustakas (Computers & Graphics 98, 2021) do large-scale ray-traced water caustics with cascaded caustic maps in a hybrid ray-trace and raster pipeline. [PR] [pre-2022] (search summary) — [project page](https://vvr.ece.upatras.gr/?p=3741)

**Light shafts**
- The 2024 spectral paper treats shafts and volumetric shadows as single scattering in the froxel volume, with the sun "procedurally shadow[ed]" to emulate the moving refracted light field ("the usual approach"), and states that single scattering "produces sharp, spatially varying caustic patterns" near the surface while multiple scattering takes over with depth. [PR] (read) — [Monzon et al. 2024](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- A 2022 Zaragoza master's thesis on real-time underwater rendering pairs froxel lighting with caustics projection as its real-time approximation. [thesis] (search summary) — [TAZ-TFM-2022-1369](https://zaguan.unizar.es/record/128657/files/TAZ-TFM-2022-1369.pdf)

**What stock engine water systems document**
- Unity HDRP's water system generates caustics from a simulation band (ripples by default), with intensity and blend-distance controls, and detects an underwater camera. Documented limits: caustics are not applied to transparent objects when the camera is under water, and they ignore current maps and water masks. [OD] (search summary of the docs) — [HDRP 17.2: caustics in the water system](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.2/manual/water-caustics-in-the-water-system.html), [Unity blog on the water system](https://unity.com/blog/engine-platform/new-hdrp-water-system-in-2022-lts-and-2023-1)
- Unreal's Single Layer Water shading model is "a cost-effective translucency method using a single depth layer" with scattering coefficients, absorption coefficients and a phase parameter; it describes the water body as seen through its surface. [OD] (search summary of the docs) — [Single Layer Water shading model](https://dev.epicgames.com/documentation/unreal-engine/single-layer-water-shading-model-in-unreal-engine)
- Forum reports on Unreal: Epic's water plugin has a caustics baker; one user found caustics "only on the surface and not in the Underwater Material"; another states there is no native reflective caustics and points to NVIDIA's branch. [FORUM] (search summary) — [Water plugin and caustics](https://forums.unrealengine.com/t/water-plugin-and-caustics/549922), [Under water visuals, where to get started?](https://forums.unrealengine.com/t/under-water-visuals-where-to-get-started/1229447)

**Shipped titles**
- Subnautica 2 runs on Unreal Engine 5 and appears to use Lumen for lighting and reflections with no toggle; the developers cite Lumen for improved lighting. No breakdown of its caustics or volumetrics was found. [PRESS] (search summary) — [PC Gamer](https://www.pcgamer.com/au/hardware/turn-down-these-five-subnautica-2-settings-from-epic-to-high-for-a-massive-frame-rate-boost/), [GamesBeat](https://gamesbeat.com/subnautica-2-a-deep-dive-into-the-early-access-build-with-dev-leaders-preview-briefing/)
- "Rendering Water in Horizon Forbidden West" (Hugh Malan, Guerrilla) was given in the SIGGRAPH 2022 Advances in Real-Time Rendering course; slides are posted. I could not open them. [OD/course] (search summary) — [Advances 2022 course page](https://advances.realtimerendering.com/s2022/)
- Avatar: Frontiers of Pandora: the public technical material found is about ray tracing and a custom BVH in Snowdrop; none of it addresses water or underwater. [OD] (search summary) — [Massive: Snowdrop's ray tracing](https://massive.se/article/snowdrops-ray-tracing-shines-a-light-on-pandora)
- Abzu (2016): the GDC 2017 talk lists "modeling undersea lighting and atmospherics" among its topics; details were not retrievable. [OD/talk] [pre-2022] (search summary) — [GDC Vault: Creating the Art of ABZU](https://gdcvault.com/play/1024409/Creating-the-Art-of-ABZ)

### Inferences
- Platform demands by method:
  - Projected animated texture: a light function or decal on the sun, and the ability to sample it in opaque, transparent and volumetric shaders. No special hardware. Cost near zero. Not tied to the visible waves, but from below at depth the viewer cannot check that link.
  - Wave-derived caustic map (area-ratio): one extra light-space render target per frame and derivative access in the fragment shader; then the same sampling path as the texture. About one small off-screen pass. Works for a single refraction onto roughly flat receivers; needs the ray-intersection extension for uneven geometry.
  - Ray-traced caustic map: hardware ray tracing, compute shaders, custom passes and a denoiser. 0.5 to 2 ms on 2020 RTX cards at up to 1440p; cost at 4K not reported.
- The caustic pattern is best computed once in light or world space and sampled by both views. Screen-space caustic buffers (as in the NVIDIA UE4 method's final accumulation) are per view, which doubles that part of the cost and risks a visible mismatch where the two windows meet.
- Light shafts need the same caustic pattern fed into the volumetric (froxel) lighting as a light function, so shafts and floor caustics agree. Whether a platform lets a custom texture or function modulate the sun inside its volumetric fog is a concrete capability to check.
- Caustics on animals are a strong realism cue (rippling light on a shark's back). The documented HDRP limit (no caustics on transparent objects under water) shows that stock systems may skip exactly the fins and jellyfish this project cares about; a custom sampling path in every material is the safe assumption.
- Snell's window: from the refractive index of water (1.333) the critical angle is asin(1/1.333) = 48.6°, so the sky is seen only within a cone of about 97° around straight up; outside it the surface is a mirror of the water below (derivation, not sourced). A fixed, roughly horizontal window rarely looks up into that cone. What it does see is the mirror-like underside at grazing angles, which matters most in shallow tank scenes where real aquaria show the fish reflected in the surface. That needs true reflections (planar or ray-traced); screen-space reflection cannot show what is outside the view.
- Background knowledge, not verified this session: a sun seen through a refracting surface and then a diffuse surface is the classic path a plain path tracer cannot sample efficiently, which is why every method above is photon- or map-based. This matters for section 7.

### Gaps
- No 2022 to 2026 peer-reviewed paper on real-time underwater caustics was found; the methods above date from 2009 to 2021 and may have unpublished successors inside studios.
- No verified account of what Subnautica 2, Avatar: Frontiers of Pandora, Sea of Thieves, Abzu or Horizon Forbidden West actually use for underwater caustics and shafts. The Horizon slides exist and should be read by hand.
- No current official statement on whether mainline Unreal 5.x or the current NVIDIA RTX branch includes ray-traced water caustics.
- No measured cost for any caustics method at 3840×2160.

---

## 3. Fish and animal appearance: silver skin, fins, sharks, jellyfish and transparency

### Takeaway
The optics of fish skin and jellyfish are well described in biology, but I found no real-time graphics paper or shipped-game breakdown for either, so these are custom material work on any platform. The one firm engineering finding is about transparency: sorted alpha blending fails on overlapping translucent layers, exact order-independent transparency costs about ten times unsorted blending, and the practical options are weighted or phenomenological blended OIT, stochastic transparency (which depends on temporal accumulation), or additive blending.

### Cited Findings

**Fish skin**
- Silvery fish skin consists of densely packed stacks of guanine crystal platelets that mix colours to give broadband (mirror-like) reflectance; an ideal quarter-wave multilayer explains narrowband iridescence but not the broadband silver; platelet birefringence affects polarisation. [PR] (search summary) — [J. R. Soc. Interface, PMC4345507](https://pmc.ncbi.nlm.nih.gov/articles/PMC4345507)
- Iridescence comes from iridophore cells holding guanine platelets in cytoplasm; the large refractive index contrast gives the reflection, and hue shifts with viewing angle. [PR] (search summary; source page not confirmed) — [Nature Communications 2020](https://www.nature.com/articles/s41467-020-20088-1)
- Neon tetra stripes behave as Bragg reflectors (a 2024 optics study), i.e. narrowband, angle-dependent colour. [PR preprint] (search summary) — [arXiv 2406.07819](https://arxiv.org/html/2406.07819v1)
- The nearest graphics model found is a general pearlescent-material framework (oriented platelets with layered nanostructure and interference), described as spectral, stochastic and intended for Monte Carlo renderers, so offline rather than real time. [PR] [pre-2022] (search summary; source page not confirmed) — [Unizar record](https://zaguan.unizar.es/record/130000/files/texto_completo.pdf)

**Transparency (jellyfish, fins)**
- Sorted transparency needs back-to-front ordering; per-object sorting gives artifacts when objects overlap in depth, and per-fragment sorting is expensive. Many real-time applications therefore sort per object or use order-independent modes such as additive blending. [PR] [pre-2022] (search summary) — [McGuire and Mara, Phenomenological Transparency](https://casual-effects.com/research/McGuire2017Transparency/McGuire2017Transparency.pdf)
- McGuire and Mara's phenomenological model (2016/2017) extends weighted blended OIT to translucent media with a single amalgamated layer per pixel, avoiding sorting and limiting per-pixel storage. [PR] [pre-2022] (search summary) — [NVIDIA Research](https://research.nvidia.com/publication/phenomenological-scattering-model-order-independent-transparency)
- Stochastic transparency uses a random sub-pixel stipple so each transparent fragment covers a subset of samples. [PR] [pre-2022] (search summary) — [Enderton et al., I3D 2010](https://www.cse.chalmers.se/~d00sint/StochasticTransparency_I3D2010.pdf)
- Exact OIT techniques run about an order of magnitude slower than unsorted hardware alpha blending. [PR preprint, 2024] (search summary) — [LucidRaster, arXiv 2405.13364](https://arxiv.org/pdf/2405.13364)
- Meta's VR team reports "bleeding" artifacts from per-object sorting in worst cases and weighs translucent against masked (alpha-tested) rendering. [OD] (search summary) — [Meta: Translucent vs Masked Rendering](https://developers.meta.com/vr/blog/translucent-vs-masked-rendering-in-real-time-applications/)
- Transparent surfaces interact badly with temporal upscalers: Unity users report that transparent-on-transparent still ghosts even with transparent motion vectors; a DLSS user traced a trailing ghost to masked and translucent parts not writing correct velocity. [FORUM] (search summary) — [Unity: Particles vs TAA](https://discussions.unity.com/t/particles-vs-taa/837558), [NVIDIA forum: ghost behind every cat](https://forums.developer.nvidia.com/t/ghost-cat-a-nvidia-cat-appears-behind-every-cat-with-dlss-on/386085)
- HDRP's water caustics are not applied to transparent objects when the camera is under water. [OD] (search summary) — [HDRP caustics docs](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.2/manual/water-caustics-in-the-water-system.html)

### Inferences
All of the following are reasoning from the findings above plus general rendering knowledge; none is taken from a source specific to fish or jellyfish.
- Silver fish are close to vertical mirrors, so their look is mostly a reflection of the surrounding light field (bright above, dark below, blue to the sides). The shading model can be an ordinary rough metallic or layered specular; what decides the result is the quality of the environment lighting the mirror reflects, which must contain the water's veiling-light gradient. Platform demand: reflection probes or ray-traced reflections that include the water volume, not just an above-water sky.
- Narrowband iridescence (neon tetra, reef fish) needs a view-angle-dependent colour term (thin-film or a lookup). Any platform with programmable materials can do it; some engines ship a thin-film lobe.
- Fins are thin, two-sided, partly transmissive surfaces with opaque rays: the usual foliage-style transmission model fits. The choice is between alpha-tested (stable depth and motion vectors, hard edges that the anti-aliaser must resolve) and alpha-blended (soft, but subject to the sorting and upscaler problems above).
- Jellyfish in a real gallery are side- or top-lit against a dark background, so most of what is seen is light scattered toward the viewer by thin tissue. That is nearly an additive effect, and additive blending is order independent. A shader built on view-dependent rim scattering, a thickness term and additive or weighted-blended compositing avoids most sorting failures. Where naive alpha blending fails: a bell seen through itself (front and back walls plus internal organs), overlapping animals in a dense smack, and long tentacles that cross other animals.
- Transparent animals need the water-column function, caustics and froxel in-scatter evaluated inside their own shader (see section 1). Platform demand: custom forward shaders with access to shadow maps, the caustic map and the volumetric buffer.
- Platform demands summarised: programmable materials with custom lighting terms; a subsurface or transmission lobe; an OIT option or at least custom blend states and multiple render targets (weighted blended OIT needs two targets with different blend modes); velocity output from translucent and alpha-tested materials; an optional separate transparency mask for the upscaler.

### Gaps
- No real-time shading model specific to fish scales, shark skin (dermal denticles) or wet skin was found in the graphics literature searched.
- No technical source on jellyfish rendering (games, film or visualisation) was found; the jellyfish guidance above is inference.
- Whether any current engine's built-in OIT is good enough for layered jellyfish was not tested or sourced.
- Subsurface scattering cost and quality for thick animals (sharks, rays) at 4K was not researched.

---

## 4. Motion: what makes swimming read as real, and how thousands of fish are animated

### Takeaway
Real fish couple tail-beat frequency to speed almost linearly while tail amplitude stays near a fifth of body length, so a fish that translates without a matching beat rate reads as sliding. The standard real-time method for large schools, established by Abzu and now in engine tutorials, is static-mesh instancing with the swim cycle computed in the vertex shader; it needs per-instance data and, for temporal anti-aliasing, correct motion vectors for the shader-deformed geometry.

### Cited Findings

**Kinematics**
- Swimming speed is proportional to tail-beat frequency over a wide range of kinematics, body shape and size; fast swimmers keep tail-beat amplitude at roughly 20% of body length. [PR] (search summary) — [Scaling laws for caudal fin swimmers, arXiv 2507.11665](https://arxiv.org/html/2507.11665v2), [PMC2981590](https://pmc.ncbi.nlm.nih.gov/articles/PMC2981590)
- Bainbridge's classic fit for trout, dace and goldfish: U = L(0.75 f − 1), with U speed, L body length, f tail-beat frequency above 5 Hz. [PR] [pre-2022] (search summary; exact source page among those listed not confirmed) — [arXiv 2507.11665](https://arxiv.org/html/2507.11665v2)
- Strouhal number St = f·A/U (A tail amplitude) falls between 0.25 and 0.35 for most carangiform fish and cetaceans (Triantafyllou and colleagues); models suggest about 0.24 at high speed. [PR] (search summary) — [PMC2981590](https://pmc.ncbi.nlm.nih.gov/articles/PMC2981590), [arXiv 1102.0223](https://pdf.arxiv.org/pdf/1102.0223)
- Body-wave amplitude grows toward the tail: values reported for saithe are 0.02 body lengths at the nose, 0.01 at 20% of the body, 0.10 at the tail. [PR] (search summary; exact source page not confirmed) — [Larger wavelengths suit the hydrodynamics of carangiform swimmers, arXiv 2010.04748](https://arxiv.org/pdf/2010.04748)
- Carangiform swimmers (broad tail, narrow peduncle) undulate mainly the tail at high amplitude. [PR] (search summary) — [PMC8634626](https://pmc.ncbi.nlm.nih.gov/articles/PMC8634626)

**Real-time implementation for schools**
- Abzu animated its fish with vertex animation rather than skeletons: side-to-side translation, yaw rotation and panning rotations along the spine. [FORUM summary of the GDC 2017 talk] [pre-2022] (search summary) — [Behance: Tech Tuesday 12](https://www.behance.net/gallery/68554017/Tech-Tuesday-12), [GDC Vault](https://gdcvault.com/play/1024409/Creating-the-Art-of-ABZ)
- Matt Nava says the approach let them "render schools of tens of thousands of fish dynamically". [PRESS interview] [pre-2022] (search summary) — [80.lv interview](https://80.lv/articles/interview-with-the-creative-director-of-abzu/)
- The Godot documentation reproduces the Abzu technique: four cosine-based motions in the vertex shader (side-to-side offset, pivot about the centre, a wave travelling down the spine, a twist about the spine), with wave and twist masked to the rear of the body by a smoothstep along the body axis. [OD tutorial] (read) — [Godot docs: Animating thousands of fish](https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- Per-instance custom data offsets the swim-cycle phase and scales playback speed between 50% and 150% per fish. [OD tutorial] (read) — [same](https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- Reason to avoid skeletons: "bones are animated on the CPU and so you end having to calculate thousands of operations every frame"; the vertex method "can render thousands of animated objects, even on low-end hardware". Updating instance transforms every frame from the CPU is called likely slow; the tutorial moves fish with GPU particles instead. [OD tutorial] (read) — [same](https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- A later practitioner baked curl and twist poses into extra textures to bend the body with turn rate, "kinda similar to the approach used on ABZU". [FORUM] (search summary) — [ArtStation project](https://cremuss.artstation.com/projects/4Xe4v1)
- Animated materials without motion vectors make a temporal upscaler ghost along the axis of motion; AMD's guidance is to write such materials into the reactive mask. [OD] (search summary) — [GPUOpen](https://gpuopen.com/?p=29168)

### Inferences
- Rules a school shader should obey, from the kinematics: drive swim-cycle phase from distance travelled (integrate speed), not from wall-clock time, so beat frequency rises with speed and Strouhal number stays near 0.3; keep amplitude roughly constant and concentrated at the tail; add body curvature in turns; give each fish its own phase and a small speed variation. The Godot tutorial's per-instance speed scale is a start but ties phase to time, which is the "sliding" failure when speed changes.
- Division of labour: schools (5,000 to 10,000) as instanced static meshes with procedural or texture-baked vertex animation; hero animals (sharks, rays, large reef fish seen close) as skinned meshes with authored or procedural bone animation. Rays and jellyfish are also good candidates for procedural vertex animation (travelling wave along the wing; bell pulse).
- Platform demands: GPU instancing with per-instance parameters (phase, speed, turn rate, size, tint); a way to move instances without a per-frame CPU bottleneck (GPU buffers written by a compute shader, or a GPU particle system), or a fast enough bulk-update path from an external simulation at 10,000 transforms per frame; vertex-shader access in materials; previous-frame vertex positions for shader-animated geometry so velocity is correct; instanced shadow casting.
- 10,000 fish is modest for a GPU; the risk is CPU-side per-object overhead and motion-vector correctness, not triangle count. This is my estimate; no benchmark was found.

### Gaps
- The Abzu GDC talk itself (slides and video) was not accessible; counts and frame costs come from second-hand summaries.
- No source was found on perception of fish motion realism in computer graphics (what viewers notice first).
- Schooling simulation (boids variants, predator response) was outside what I could cover; it is a simulation question rather than a rendering one.
- No sourced benchmark for 10,000 vertex-animated instances at 4K on an RTX 4060 or 5070 Ti.

---

## 5. Image-quality issues specific to this content: thin geometry, particles, banding, video encoding

### Takeaway
The failure modes that give away computer graphics here are temporal ones (ghost trails behind translucent or shader-animated things, shimmer on sub-pixel fins and tentacles), and they depend on feeding the upscaler correct motion vectors and masks more than on which upscaler is used. Banding of dark blue gradients is an 8-bit problem that dithering only mitigates and that the encoder can re-introduce; the one piece of direct evidence found says a 10-bit encode removes it for a small size increase.

### Cited Findings

**Temporal anti-aliasing and upscaling**
- DLSS 4's transformer model (2025): straight edges that the older CNN rendered "wobbly or uneven" stay smooth; finer texture detail at high upscaling ratios; "reducing flickering while maintaining responsiveness"; "marked improvements in handling disocclusions" in Ray Reconstruction. The page does not discuss transparency or participating media, and gives no millisecond cost; the model uses four times the computation of the CNN "in a similar frame budget". [OD] (read) — [NVIDIA Research: DLSS 4](https://research.nvidia.com/labs/adlr/DLSS4)
- DLSS 4.5 (early 2026) introduces a second-generation transformer that NVIDIA says reduces ghosting and trailing on fast-moving objects and renders edges more precisely. [OD] (search summary) — [NVIDIA DLSS 4.5 announcement](https://www.nvidia.com/en-us/geforce/news/dlss-4-5-dynamic-multi-frame-gen-6x-2nd-gen-transformer-super-res.md)
- Independent testing: at 4K, DLSS 4.5 Quality runs 13% slower than DLSS 4 Quality; the penalty is larger on RTX 30-series cards (26% in one title). [PRESS] (search summary) — [TechSpot: DLSS 4.5 vs 4](https://www.techspot.com/article/3080-nvidia-dlss-45-vs-40/)
- DLSS accepts an optional transparency mask, the size of the input, that "helps ... with ghosting issues". [OD] (search summary) — [Unity scripting reference: DLSSTextureTable.transparencyMask](https://docs.unity3d.com/ScriptReference/NVIDIA.DLSSTextureTable-transparencyMask.html)
- FSR: materials that animate without motion vectors produce ghosting along the motion axis; writing them to the reactive mask keeps them sharp. [OD] (search summary) — [GPUOpen](https://gpuopen.com/?p=29168)
- Practitioner reports: particles and stacked transparents ghost under TAA even with transparent motion vectors; translucent or masked parts that write wrong velocity leave a trailing copy under DLSS. [FORUM] (search summary) — [Unity: Particles vs TAA](https://discussions.unity.com/t/particles-vs-taa/837558), [NVIDIA forum](https://forums.developer.nvidia.com/t/ghost-cat-a-nvidia-cat-appears-behind-every-cat-with-dlss-on/386085), [NVIDIA forum: DLSS motion vector question](https://forums.developer.nvidia.com/t/dlss-motion-vector-question/266414)

**Banding and bit depth**
- An x265 issue reports heavy banding in an 8-bit encode that disappears with 10-bit and no other change, for a slightly larger file (about 3.66 MiB against 3.04 MiB); adjusting adaptive quantisation in 8-bit did not fix it. One user's test, not a controlled study. [FORUM/bug tracker] (search summary) — [x265 issue 266](https://bitbucket.org/multicoreware/x265_git/issues/266/banding-problem)
- Dithering masks steps by mixing neighbouring values at some cost in fine detail; with good dithering an 8-bit chain "can look very much like higher bit-depth"; for least banding, a 10-bit source on a 10-bit panel. [PRESS] (search summary) — [RTINGS: gradient test](https://rtings.com/tv/tests/picture-quality/gradient)
- Banding can be created at the source or at any conversion; once rounded to 8-bit, later stages cannot restore the steps. [OD, media-server guide] (search summary) — [Emby: precision and banding](https://emby.media/learn/articles/video/color-pixel-formats/precision-banding/Video-Color-Banding.html)
- Noise tuned in mean and deviation masks banding more effectively. [PR preprint] [pre-2022] (search summary) — [arXiv 2001.06983](https://arxiv.org/pdf/2001.06983v1)

**Hardware HEVC encoding**
- NVENC supports the HEVC Main10 profile (10-bit). [OD] (search summary) — [NVENC application note, Video Codec SDK 13.0](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/nvenc-application-note/)
- Users report NVENC HEVC giving "blocky and jumpy" dark regions, with one saying it needed nearly double the bitrate of libx264 to hold dark areas steady, and replies pointing at adaptive quantisation lowering quality in dark parts. Anecdotal and from 2018. [FORUM] [pre-2022] (search summary) — [NVIDIA forum: blocky and jumpy blacks](https://forums.developer.nvidia.com/t/nvenc-quality-blocky-jumpy-blacks/61116)
- Any 8-bit step in a pipeline can produce banding even when the final encode is Main10. [FORUM] (search summary) — [VideoHelp thread](https://forum.videohelp.com/showthread.php?p=2684635)

### Inferences
- Because the viewer is asked "is this video?", artifacts that real video also has (mild compression softness, a little noise) are tolerable, while artifacts only computer graphics has (crawling edges, ghost trails, popping, stair-stepped gradients moving with the camera-fixed frame) are disqualifying. That ordering is my judgement, not a sourced finding.
- For this content the upscaler's inputs decide the outcome. Requirements on the platform: correct velocity for vertex-shader-animated fish and for alpha-tested fins; velocity or a reactive/transparency mask for translucent tissue and particles; access to the upscaler's optional masks; the ability to choose the internal resolution per view.
- Sub-pixel-thin geometry (tentacles, fin rays, whiskers) is best kept at least a pixel wide and faded by opacity as it thins, so it never drops out between frames. This is common practice for wires and hair; I did not source it here.
- No lens effects are wanted, which removes depth of field, motion blur, lens flare, vignette and chromatic aberration from the requirement list, and with them some of the usual places where engines hide aliasing. The anti-aliasing has to stand on its own.
- Banding risk is highest in the open-ocean and jellyfish scenes (large smooth dark gradients). Mitigation order: render in high precision, keep precision through tone mapping, add dither or fine noise as the very last step before quantisation, and prefer handing the encoder a 10-bit frame. A dither applied to an 8-bit frame is high-frequency, low-contrast detail that a 40 Mbit/s encoder is free to smooth away, which can bring the bands back; this is expected encoder behaviour but was not tested or sourced.
- 4:2:0 chroma subsampling halves colour resolution in both directions, so one-pixel-wide saturated details (red fin edges, coloured tentacles against blue) lose colour contrast. Standard property of the format; not sourced this session.
- Marine snow and suspended particles add the parallax and depth cues of real footage and also add high-frequency motion that costs bitrate; particle density is therefore a joint realism and encoding parameter. Reasoned, not sourced.
- Platform demands from this section: a float or 10-bit final target that can be passed to the encoder without an 8-bit hop (or a programmable final pass for dither if 8-bit is fixed); DLSS-class temporal upscaling with mask inputs; soft particles lit by the same volumetric lighting; no dependence on lens post-effects.

### Gaps
- No vendor documentation or test was found on how DLSS 4/4.5 or FSR 3/4 treat thin translucent geometry or dense small particles specifically; NVIDIA's own page is silent on transparency.
- FSR 4 and Unreal's Temporal Super Resolution were not researched beyond one mention; no comparison on this kind of content was found.
- No controlled test of dark blue gradients through 8-bit 4:2:0 HEVC at about 40 Mbit/s, on NVENC or any encoder, was found. A direct test with the project's own footage is the only way to settle it.
- Current NVENC HEVC behaviour in dark scenes on RTX 40/50-series (the forum evidence is from 2018) was not verified.
- No source on rendering marine snow.

---

## 6. Which work is the same in any engine, and which is provided out of the box

### Takeaway
The evidence points one way: the parts that make a scene read as underwater (wavelength-dependent water column, veiling light, caustics on everything including transparent animals, matching light shafts, fish and jellyfish materials, school animation) were custom shader work in every project found, including those built on high-end engines. What high-end engines do supply is the surrounding machinery those custom parts plug into.

### Cited Findings

**Provided by engines (documented)**
- Froxel volumetric lighting is "widely used in game engines" and is built into Unity HDRP; the 2024 spectral method reuses HDRP's volumetric buffer rather than writing its own. [PR] (read) — [Monzon et al. 2024](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- In that implementation the stock passes (G-buffer, cascaded shadow maps, temporal anti-aliasing, post-processing) took 11.07 ms of a 16.44 ms frame. The underwater-specific part was 5.4 ms: 3.57 ms of froxel single scattering (largely the engine's own volumetric pass) and 1.8 ms of custom multiple scattering. [PR] (read) — [same](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- Unreal Engine 5 supplies ray-based global illumination (Lumen), very high polygon throughput and Temporal Super Resolution, which UNav-Sim cites as the reason for its visual quality. [PR] (read) — [UNav-Sim](https://arxiv.org/pdf/2310.11927)
- Unreal's Single Layer Water model supplies absorption, scattering and phase parameters for a water body seen through its surface. [OD] (search summary) — [Epic docs](https://dev.epicgames.com/documentation/unreal-engine/single-layer-water-shading-model-in-unreal-engine)
- Unity HDRP's water system supplies simulated-wave caustics and underwater camera handling, with documented limits (no caustics on transparent objects under water). [OD] (search summary) — [Unity docs](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.2/manual/water-caustics-in-the-water-system.html)
- Isaac Sim supplies GPU ray-traced physically based rendering, on which OceanSim builds. [PR] (read) — [OceanSim](https://arxiv.org/html/2503.01074v2)

**Custom regardless of engine (documented)**
- Water colour and veiling light: OceanSim wrote its own GPU post-process on top of Isaac Sim's ray-traced renderer; the stock Isaac camera scored worst or second worst on colour error. [PR] (read) — [OceanSim](https://arxiv.org/html/2503.01074v2)
- UNav-Sim, which relied on UE5's built-in water volume shading, is criticised as "difficult to customize" and unvalidated against real imagery. [PR] (read) — [OceanSim](https://arxiv.org/html/2503.01074v2)
- Engine fog "assume[s] monochromatic extinction", so it cannot represent water without modification. [PR] (read) — [Monzon et al. 2024](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- Spectral coefficients and sensor response had to be added to the engine by the authors. [PR] (read) — [same](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- Ray-traced water caustics for Unreal existed only in a vendor branch, not in the mainline engine. [OD] [pre-2022] (read) — [NVIDIA blog](https://developer.nvidia.com/blog/generating-ray-traced-caustic-effects-in-unreal-engine-4-part-2/)
- School animation in Abzu was a purpose-built vertex-shader system, not the engine's animation system. [OD/talk, via summaries] [pre-2022] (search summary) — [GDC Vault](https://gdcvault.com/play/1024409/Creating-the-Art-of-ABZ), [Godot docs](https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- Stonefish wrote an entire renderer of its own to get Jerlov-based absorption and scattering. [OD] (search summary) — [Stonefish docs](https://stonefish.readthedocs.io/en/latest/)

### Inferences
Concrete split, combining the findings above with the earlier sections. "Custom" means shader or pass code the project writes itself on any platform.

| Item | Stock in a high-end engine | Custom on any platform |
|---|---|---|
| Physically based surfaces, shadows, tone mapping | Yes | |
| Froxel volumetric lighting with a phase function and volumetric shadows | Yes | Feeding it per-wavelength coefficients and a caustic light function |
| Per-wavelength attenuation, veiling light, depth-dependent ambient | No (fog is single-extinction) | Yes: full-screen or deferred pass, plus per-fragment version for transparents |
| Caustic pattern | Partly (water-system caustics or a baker; limits on transparents) | Yes for caustics on animals, transparents and in the volume |
| Ray-traced caustics | No (vendor branch only, as of the sources found) | Yes if wanted |
| Water surface seen from below, mirror underside | Partly (water plugins target the above-water view) | Likely custom material plus real reflections |
| Global illumination, reflections, ambient occlusion | Yes | |
| Skinned hero animals, subsurface lobe | Yes | Art and tuning |
| School of 10,000 fish | Instancing and vertex shaders are stock mechanisms | The swim shader, per-instance data flow and motion vectors |
| Fish-scale, fin and jellyfish materials | Material editor and standard lobes | The models themselves |
| Order-independent transparency | Varies by engine | Often needed |
| Temporal upscaling (DLSS and similar) | Yes, as integrations | Mask and velocity plumbing for this content |
| Off-axis two-view projection of one world | Mechanism usually exists (custom projection matrix) | Set-up and checking every effect respects it |
| 10-bit or dithered output to a video encoder | Varies | Usually custom |

- So the platform question is not "which engine has underwater rendering" but "which platform makes these custom insertions cheap and keeps them working": custom full-screen and deferred passes, custom forward shaders with access to shadow, caustic and volumetric buffers, compute shaders, per-instance data, custom projection matrices per view, and access to the final frame at high bit depth. A platform that supplies the left column well and does not obstruct the right column scores highest.
- A large stock feature set has a cost for this project: stock systems that assume an above-water camera, a lens, or screen-space shortcuts have to be worked around, and every engine upgrade can break custom passes. This is a general observation, not sourced.
- Off-axis specifics (reasoned, not sourced): each window is an asymmetric frustum from one fixed eye point. Effects computed in world or light space (shadows, caustic maps, simulation) are shared by both views; effects computed in screen space (screen-space reflections, screen-space global illumination, per-view temporal history) are not, and their edge failures land exactly on the seam between the two televisions. Prefer world-space or ray-traced versions of such effects.
- A real aquarium window also refracts: seen from air through flat glass, the water side looks closer and the field of view narrower, and the mapping is not an exact pinhole projection. An off-axis matrix reproduces a dry window. Whether to imitate the wet one (approximately, by moving the virtual eye back, or exactly, by generating rays per pixel) is a design choice with a platform consequence: exact refraction is trivial in a ray-generation shader and awkward in a rasteriser. Background knowledge from underwater-camera calibration; not sourced this session.

### Gaps
- I did not find official statements of what current Unreal (5.5+), Unity 6 HDRP, or other high-end engines provide for an under-water camera specifically (as opposed to water seen from above); the split above relies on the papers' accounts and on limited documentation summaries.
- Built-in OIT, velocity for shader-animated instances, and 10-bit frame export differ per engine and were not checked per engine, in line with the brief not to evaluate engines.

---

## 7. Is real-time path tracing with participating media viable at 4K60 on a 5070 Ti / 5080 class card in 2026?

### Takeaway
No, not as the primary renderer for this project. Path-traced games on an RTX 5080 run well under 60 fps at native 4K and reach high frame rates only with upscaling plus frame generation; no shipped real-time path tracer was found that path-traces a participating medium or sun caustics through a wavy surface; and the sourced evidence is that underwater realism comes from a specialised water-column model and map-based caustics, which run in a few milliseconds on rasterised or hybrid pipelines. Hardware ray tracing is still worth having for specific jobs.

### Cited Findings
- RTX 5080 in Alan Wake 2 with maximum ray tracing: about 28 fps average at native 4K and about 48 fps with DLSS 4 upscaling (figures read from a garbled chart; approximate; which of the RTX 5080 reviews in the results carried the chart is not confirmed). [PRESS] (search summary) — [Wccftech RTX 5080 review](https://wccftech.com/review/msi-geforce-rtx-5080-suprim-soc-16-gb-gpu-review-superior-cooling-stunning-looks/10/)
- The RTX 5090 does not reach 60 fps at native 4K with full path tracing in Alan Wake 2 or Cyberpunk 2077. [PRESS] (search summary) — [Tech4Gamers](https://tech4gamers.com/?p=295226)
- Cyberpunk 2077 with full path tracing exceeds 120 fps at 4K on an RTX 5080 only with DLSS 4 upscaling and multi-frame generation. [PRESS] (search summary) — [TechRadar](https://techradar.com/computing/gaming-pcs/cyberpunk-2077-runs-above-120fps-at-4k-in-full-path-tracing-using-dlss-4-and-frame-generation-on-nvidias-rtx-5080-should-we-be-concerned-about-game-dev-optimization), [Wccftech](https://wccftech.com/cyberpunk-2077-rtx-5080-path-tracing-120-fps/)
- A second analysis reports path tracing with high-quality DLSS and 2x frame generation staying under 60 fps on the 5080, which conflicts with the figure above; scene and settings differ. [PRESS] (search summary) — [NoobFeed](https://www.noobfeed.com/hardware/geforce-rtx5080-cyberpunk-2077-4k-dlss-frame-gen-analysis)
- In PC Games Hardware's eight-game path-tracing index, the RTX 5080, RTX 5070 Ti and RTX 4080 Super are "clearly beaten" by the 4090 and 5090, with the 5070 Ti weakest of the group; upscaling was left on. Per-game numbers were in charts I could not read. [PRESS] (read) — [PCGH RTX 5070 Ti test, path tracing page](https://www.pcgameshardware.de/Geforce-RTX-5070-Ti-Grafikkarte-281031/Tests/Release-Preis-Test-Benchmarks-vs-5080-1466041/5/)
- A 2026 title's path-tracing update cut frame rate on an RTX 5080 by 62% (headline). [PRESS] (search summary) — [TweakTown on 007 First Light](https://www.tweaktown.com/news/113557/007-first-lights-new-path-tracing-update-tanks-performance-on-an-rtx-5080-turning-on-path-tracing-drops-frame-rates-by-62-percent/index.html)
- Capcom's 2026 RE Engine path tracer (Pragmata, Resident Evil Requiem): direct light through the path tracer, their own ReSTIR GI implementation, DLSS Ray Reconstruction for denoising, multi-frame generation; scaled down from their reference path tracer; coexists with existing ray tracing and probe lighting. The write-up does not cover volumetrics, fog or caustics, and gives no performance figures. [OD] (read) — [NVIDIA developer blog Q&A](https://developer.nvidia.com/blog/qa-how-capcom-brought-path-tracing-to-re-engine-across-pragmata-and-resident-evil-requiem/)
- Volumetric ReSTIR (Lin, Wyman, Yuksel; SIGGRAPH Asia 2021) extends reservoir resampling to volumetric path space, shading one path per pixel, with lower variance than earlier real-time sampling and interactive rates on high-resolution volumes. Research code; no shipped use found. [PR] [pre-2022] (search summary) — [project page](https://graphics.cs.utah.edu/research/projects/volumetric-restir/), [NVIDIA Research](https://research.nvidia.com/publication/2021-11_Fast-Volume-Rendering)
- NVIDIA's DLSS 4 research page does not mention volumetrics or participating media for Ray Reconstruction. [OD] (read) — [NVIDIA Research: DLSS 4](https://research.nvidia.com/labs/adlr/DLSS4)
- Newer ReSTIR research reportedly promises two to three times faster path tracing but was described as not ready for commercial games. [FORUM/press thread] (search summary) — [TechSpot thread](https://www.techspot.com/community/topics/nvidia-research-promises-2x-to-3x-faster-path-tracing-with-better-visuals.297210/)
- Reference path tracing of an underwater scene with a volumetric spectral path tracer took about four hours per image, against 16 ms for the real-time spectral approximation that closely matches it. [PR] (read) — [Monzon et al. 2024](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- Offline underwater rendering relies on bidirectional methods such as photon mapping to converge caustics and their volumetric beams. [PR] (read) — [same](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- Ray-traced caustic maps as an add-on to a rasterised frame cost 0.5 to 2 ms. [OD] [pre-2022] (read) — [NVIDIA blog](https://developer.nvidia.com/blog/generating-ray-traced-caustic-effects-in-unreal-engine-4-part-2/)

### Inferences
- The budget does not close. This project needs 3840×2160 at 60 real frames for each of two views. Game path tracers on a 5080 deliver roughly 30 fps at native 4K for one view of scenes without a dense medium, and get to 60 and beyond by rendering at about a quarter of the pixels and generating frames. A second view on the RTX 4060 is out of the question for path tracing.
- Under water the hard parts for a path tracer are exactly the defining ones: every camera ray travels through a scattering medium (so volumetric sampling on every path), and the key light is the sun refracted through a moving surface (caustic paths that forward path tracing samples poorly). Game path tracers found here do not document handling either. Expect noise in the medium and missing or blurred caustics unless photon- or map-based caustics are added anyway, at which point the result is a hybrid.
- Denoisers and upscalers are a risk on this content: thin translucent animals in a noisy medium are the worst case for temporal reconstruction, and NVIDIA's documentation says nothing about participating media. Unproven rather than disproven.
- Frame generation deserves a separate note. Its usual drawback, added latency, does not matter for a non-interactive display. But generated frames are produced at presentation time by the driver and swap chain, so an off-screen render-to-encoder path may not be able to capture them, and interpolation artifacts on fins and particles would be encoded into the video. I did not verify the capture limitation; it should be checked before any design counts on frame generation.
- Where hardware ray tracing earns its place in a hybrid pipeline: tracing caustic photons against real scene geometry; reflections on the underside of the water surface and on tank glass (off-screen content, consistent across both views); ray-traced shadows and ambient occlusion for animals near surfaces; multi-bounce diffuse light in enclosed tank scenes. Each is an optional pass costing a few milliseconds, which fits a 16 GB 5070 Ti / 5080 class card far better than a full path tracer.
- A path tracer remains useful offline as ground truth for tuning the real-time water model, as the 2024 paper did with Mitsuba.

### Gaps
- No benchmark of real-time volumetric path tracing (any engine or research renderer) at 4K on RTX 50-series hardware was found.
- No first-party statement on DLSS Ray Reconstruction quality in dense participating media.
- Reliable per-game native-4K path-tracing numbers for the 5070 Ti and 5080 were not retrieved in readable form; the figures above are approximate or headline-level.
- Whether DLSS frame generation output can be captured for encoding from an off-screen pipeline is unverified.
- Path-traced modes in the Omniverse/Isaac RTX renderer under water (which OceanSim sits on) were not benchmarked in the sources; OceanSim reports no camera frame rates.

---

## 8. Cross-cutting summary for the objective: phenomena ranked for the fixed-window aquarium, with best technique, cost and platform demand

### Takeaway
For two fixed windows into one world, the ranking is led by the water column, animal motion and top-down caustic lighting, followed by clean temporal behaviour, animal materials, particles and shafts; lens effects drop out entirely. Almost every item needs custom shader work and none needs path tracing, so the platform capabilities that matter are programmability and plumbing (custom passes, buffer access from forward shaders, compute, per-instance data, velocity and mask outputs, per-view custom projection, high-bit-depth frame export), with hardware ray tracing as a useful extra.

### Cited Findings
- Engine fog cannot represent water because it assumes one extinction for all wavelengths; the leading real-time method spends 5.4 ms at 1080p on a GTX 1660 Super on the medium: 3.57 ms in the engine's froxel lighting and 1.8 ms in a custom deferred shader. [PR] (read) — [Monzon et al. 2024](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- The robotics simulator with the best measured colour match applied water colour as a custom post-process on colour and depth, on top of a ray-traced renderer. [PR] (read) — [OceanSim](https://arxiv.org/html/2503.01074v2)
- A praised underwater game deliberately broke physical rules for colour and visibility. [PR, citing a developer talk] (read) — [Monzon et al. 2024](https://graphics.unizar.es/papers/Monzon2024underwater.pdf)
- Ray-traced caustic maps cost 0.5 to 2 ms at up to 1440p on RTX hardware. [OD] [pre-2022] (read) — [NVIDIA blog](https://developer.nvidia.com/blog/generating-ray-traced-caustic-effects-in-unreal-engine-4-part-2/)
- Vertex-shader animation with instancing handles thousands to tens of thousands of fish. [OD tutorial; PRESS interview] (read; search summary) — [Godot docs](https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html), [80.lv](https://80.lv/articles/interview-with-the-creative-director-of-abzu/)
- Exact order-independent transparency is about ten times the cost of unsorted blending. [PR preprint] (search summary) — [LucidRaster](https://arxiv.org/pdf/2405.13364)
- A 10-bit encode removed banding that 8-bit settings could not, in one reported case. [FORUM] (search summary) — [x265 issue 266](https://bitbucket.org/multicoreware/x265_git/issues/266/banding-problem)
- Native-4K path tracing is below 60 fps even on an RTX 5090. [PRESS] (search summary) — [Tech4Gamers](https://tech4gamers.com/?p=295226)

### Inferences
The ranking below is my reasoned judgement for this specific case (fixed eye, two windows, hours of unattended viewing, "is it video?" bar). No source ranks these phenomena; the technique and cost columns point back to the sections above.

| Rank | Phenomenon | Why it ranks here | Best known real-time technique | Cost (where sourced) | Platform must provide |
|---|---|---|---|---|---|
| 1 | Water column: colour loss with distance, veiling light, depth-dependent ambient | Defines "underwater"; sets depth perception; hides the far field. Subtle in tanks, dominant in open ocean | Per-wavelength (8-band) attenuation and analytic multiple scattering; minimum is per-channel attenuation with separate backscatter | 1.8 ms at 1080p (2019 mid-range GPU) for the multiple-scattering part | Custom full-screen/deferred pass reading depth; same function callable in forward transparent shaders; high-precision colour buffer |
| 2 | Animal motion: beat rate tied to speed, turning, schooling | The eye follows motion; sliding or looping is noticed within seconds and repeats for hours | Instanced vertex-shader swimming for schools, phase driven by distance travelled; skinned hero animals; simulation outside the renderer | Not sourced; expected small on GPU | Instancing with per-instance data; vertex shaders in materials; compute or fast bulk instance updates; correct velocity for shader-deformed meshes |
| 3 | Moving caustic light on substrate and animals, from above | The strongest "sunlit water" cue; also what makes animals sit in the scene | Wave-derived or projected caustic map in light space, sampled by all materials; ray-traced caustic map where geometry is complex | 0.5 to 2 ms ray traced (1080p to 1440p); less for raster maps | Extra light-space render target; light function hook in opaque, transparent and volumetric shading; optionally hardware ray tracing and compute |
| 4 | Temporal cleanliness: no ghosting, shimmer or popping | The main giveaway of computer graphics as opposed to video | Temporal upscaling/anti-aliasing with correct velocity and transparency masks; minimum-width fading for thin geometry | DLSS 4.5 Quality about 13% slower than DLSS 4 at 4K | DLSS-class upscaler with mask inputs; velocity from translucent and animated materials; per-view internal resolution control |
| 5 | Animal materials: silver reflectance, translucent fins, jellyfish tissue, shark skin | Decide close-up believability; jellyfish gallery depends on them entirely | Rough-mirror reflectance of a correct underwater environment; thin transmission for fins; rim-scatter plus additive or weighted-blended transparency for jellyfish; subsurface lobe for thick animals | Exact OIT about 10x unsorted blending; blended OIT cheap | Programmable materials; reflection capture or ray-traced reflections that include the medium; OIT or custom blend states with multiple render targets; subsurface lobe |
| 6 | Suspended particles and marine snow | Give parallax, scale and the texture of real footage | GPU particles lit by the volumetric lighting, depth-faded | Not sourced | GPU particle system that can sample volumetric and caustic lighting; soft-particle depth fade |
| 7 | Light shafts | Striking in shallow sunny scenes; absent or faint in deep and tank scenes; easily overdone | Froxel single scattering with the caustic pattern as light function and shadow maps for occluders | 3.57 ms at 1080p (2019 mid-range GPU), 256 slices | Froxel volumetric lighting with volumetric shadows, anisotropic phase function and a custom light-function input |
| 8 | Surface underside and tank glass: mirror reflection, Snell's window | Only when the surface or side glass is in view (tank scenes); then a strong cue | Custom surface material with total internal reflection; planar or ray-traced reflections | Not sourced | Planar reflection or hardware ray-traced reflections; custom water-surface material from below |
| 9 | Delivery integrity: banding, chroma loss, compression | Can undo everything above in dark blue scenes | High-precision render, late dither, 10-bit hand-off to the encoder where possible; tune particle density and noise against bitrate | Small size increase for 10-bit in one report | Float/10-bit frame export to the encoder, or a programmable final pass |
| n/a | Lens effects (depth of field, motion blur, flare, vignette) | Excluded: the viewer looks through a window | None | None | Ability to switch them all off |
| n/a | Full path tracing | Not viable at 4K60 per view on this hardware; does not solve the medium or caustics by itself | Use offline as reference only | About 30 fps at native 4K on a 5080 in games without a dense medium | Optional |

Capability checklist derived from the table, for scoring platforms against needs:
1. Custom full-screen and deferred passes with access to depth, G-buffer and the volumetric lighting buffer.
2. Custom forward (transparent) shaders that can read shadow maps, a caustic map and the volumetric buffer.
3. Froxel volumetric lighting with volumetric shadows, anisotropic phase and a custom light function; ideally per-channel or user-defined extinction.
4. Compute shaders and extra off-screen render targets (caustic maps, simulation buffers).
5. GPU instancing with per-instance custom data, and a GPU-side or fast bulk path for 10,000 moving instances.
6. Correct motion vectors for vertex-shader-animated and alpha-tested geometry; velocity or mask output for translucent materials.
7. A current temporal upscaler (DLSS transformer generation) with its optional masks exposed, usable off-screen.
8. Order-independent transparency, or blend-state and multiple-render-target control sufficient to implement weighted blended OIT.
9. Arbitrary off-axis projection per view, two views of one world, with shadow, caustic and simulation passes shared between views.
10. Hardware ray tracing available as optional passes (reflections, caustic photons, shadows), not required as the base renderer.
11. High-bit-depth final frame accessible for video encoding without an 8-bit hop; headless or off-screen operation for hours.
12. All lens post-effects removable.

Notes on hardware fit (reasoned): items 1 to 9 are rasterisation and compute workloads that scale with pixel count, so rendering each view below 4K and upscaling is the main lever; 8 GB on the RTX 4060 constrains texture budget, froxel resolution and upscaler choice for whichever view it carries more than it constrains technique.

### Gaps
- The ranking is not validated by any perceptual study; a short test with real reference footage beside candidate renders is the way to confirm it.
- Costs at 3840×2160 on the actual cards are unknown for every technique; all sourced timings are at 1080p to 1440p on older hardware.
- No evidence was found on running two 4K60 views of one world from two different GPUs in one process versus two processes; that is a platform and architecture question outside this note's sources.
