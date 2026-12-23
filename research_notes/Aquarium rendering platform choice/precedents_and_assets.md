# Precedents and assets: what realistic real-time virtual aquariums are built on, and where engine-neutral assets come from

Research date: 23 December 2026. Claim labels used throughout: **[official]** vendor or institution page; **[press]** trade or news coverage; **[dev]** developer statement or interview; **[user]** forum or review comment; **[unverified]** not confirmed by a source I could read.

Method limits that apply to every section:
- I could not watch footage. Every visual-quality note below is taken from reviews, vendor text or developer statements, not from my own viewing. Footage links are given so someone can look.
- Several pages returned HTTP 403 to my fetches (QUT Cube project page, Epic's Fab launch blog, LiveDesign's Pixomondo article, ArtStation). Where I rely on a search-result summary of such a page, I say so.
- No source I found reports any of these products running at 4K 60 fps per view on RTX 4060 / 5070 Ti / 5080 class cards. That hardware question is unanswered by the precedent record.

## 1. Installations and commercial products: engine, real time or pre-rendered, quality

### Takeaway
The commercial "virtual aquarium" installations that claim photorealism (Vertigo Systems Living Ocean, QUT's Living Reef) do not disclose their engine; the one large installation with a named real-time engine is National Geographic Encounter: Ocean Odyssey (Unity, 2017). Most public-aquarium "digital walls", cruise-ship virtual windows and framed "digital aquarium" products that I could trace are video, live camera feeds or touch-screen image browsers, not rendered worlds.

### Cited Findings

| Product / installation | Year | Engine / renderer | Real time? | Hardware / display | What was custom | Quality note (source type) | Sources |
|---|---|---|---|---|---|---|---|
| Vertigo Systems "Living Ocean" (Germany) | Montauk install reported 26 Jan 2024; product page undated | Not named anywhere I could find | Yes: "photorealistic real-time simulation through physics-based light calculation" [official] | "ultra-high resolution up to 18 megapixels (9 x Full HD)"; "available for 4K displays, LED walls, multi-display walls or projectors"; Montauk runs 4 x 2 screens. PC spec not stated | Time-of-day system (fish population and light change with sun position); sensor-driven reactions (pufferfish inflates, scallop closes, shark flips); standard version is a fixed side view, premium adds dynamic camera and "Follow Fish" | Vendor calls it photorealistic [official]; I found no independent review. Only vendor footage found is a 720p web video. 18 species at Montauk [press] | [Vertigo product page](https://www.vertigo-systems.de/en/products/living-ocean); [EAP magazine](https://www.eap-magazin.de/Article/Virtual-Aquarium-at-the-Montauk-Oceans-Institute.html); video (URL built from the page's relative link, not opened): https://www.vertigo-systems.de/fileadmin/living_ocean/VertigoSystems_livingOcean_web_720.mp4 |
| Vertigo Systems "Living Aquarium" | undated | Not named | Implied (creatures react to movement) | "supports multiprojector setups with edge blending"; floor, wall, table, bar installs; LED walls | "realistic 3D fish, cartoon fish and special creatures"; "learn & play" touch-to-identify | An interactive effects product, sold to waiting rooms, restaurants, hotels; no realism evidence beyond vendor wording [official] | [Vertigo Living Aquarium page](https://www.vertigo-systems.de/en/products/interactive-aquarium/living-aquarium) |
| QUT The Cube "The Living Reef" (Brisbane), successor to "Virtual Reef" (2013) | Launched Jan 2020 | Not named in any source found (QUT news, ABC, QUT pages) | Yes (interactive, touch) | Touch screens about 10 m tall; resolution and PC spec not stated | About 20 species, about 10,000 creatures, 11 coral species; each fish runs its own AI (schooling, fleeing bigger fish, seeking invisible food) with rules set with reef researchers; coral grown procedurally with the space colonisation algorithm; the 2013 version used predetermined paths and shared swim animations | Framed by QUT and ABC as scientifically faithful behaviour, not as photoreal; no "mistaken for video" claim [official/press] | [QUT news](https://www.qut.edu.au/science-engineering/about/news?id=157130); [ABC News](https://www.abc.net.au/news/2020-01-17/3d-great-barrier-reef-mirrors-nature-in-brisbane/11862940); [Cube project page (403 to me, summarised by search)](https://www.thecube.qut.edu.au/whats-on/projects/the-living-reef) |
| National Geographic Encounter: Ocean Odyssey (Times Square, New York) | Opened 6 Oct 2017 | Unity "for realtime programming" (Pixomondo) [press, via search summary; article itself 403] | Mixed: 8K 60 fps "photo-real" media plus "interactive real-time audience tracking"; which rooms were live-rendered versus pre-rendered is not stated in what I could read | Large projection screens, video mapping | "dozens of photo-real underwater species" by Pixomondo (a film VFX house) | Described as photo-real by its VFX supervisor [dev] and press; the realism claim attaches to VFX-studio media at 8K, not clearly to the Unity real-time layer | [LiveDesign](https://www.livedesignonline.com/installations/pixomondo-ensures-ocean-odyssey-picture-perfect); [Blooloop](https://blooloop.com/news/nat-geo-encounter-ocean-odyssey/) |
| teamLab "Sketch Aquarium" and related | First shown 2013 | Not confirmed; teamLab's careers page advertises interactive engineers for "Unity / real-time CG / Unreal Engine" [official] | Yes | Wall projection | Visitors' hand-drawn fish scanned into the tank | Deliberately stylised; not a realism precedent | [Hypebeast](https://hypebeast.com/2022/8/teamlab-animal-kingdom-exhibition-the-newark-museum-of-art); [teamLab careers](https://www.team-lab.com/en/recruit/tsunen/) |
| Monterey Bay Aquarium "Into the Deep" | current | Not a rendered aquarium | No | Four Ideum touch towers, each an 86-inch stretch monitor plus a 33-inch square monitor | Staff-written app browsing MBARI images; live animal cams | Digital layer is images and live video, not CG [official] | [Ideum](https://ideum.com/portfolio/monterey-bay-into-the-deep-exhibit-fabrication); [Monterey Bay Aquarium](https://www.montereybayaquarium.org/visit/exhibits/into-the-deep/on-the-horizon); [live cams](https://www.montereybayaquarium.org/cams-videos/live-cams) |
| Sky Factory "eSea Digital Virtual Aquarium" | current | None named; product family is called "eSea Digital Cinema" | Appears to be video playback (see Inferences) | "wall-recessed, professional grade 4K monitor embedded in a full-size, custom window frame" | Framing as an architectural window | Commercial precedent for the "TV as a window" idea using footage [official] | [Sky Factory](https://skyfactory.com/product/esea-digital-virtual-aquarium/) |
| Royal Caribbean "virtual balcony" | First on Navigator of the Seas (2014 era coverage) | None: live video | Live camera feed | 80-inch floor-to-ceiling LED screen; RED Epic cameras fore and aft | Feed matched to cabin orientation | Real footage, so not a rendering precedent [press] | [Ship Technology](https://www.ship-technology.com/features/featurecruise-control-the-most-innovative-and-entertaining-cruise-ship-technologies-4256466/); [IBTimes](https://www.ibtimes.com/cruise-ship-debuts-virtual-balconies-windowless-interior-cabins-1553619) |
| Disney Cruise Line "Magical Porthole" | 2011 era | Live video with animated character overlays | Live feed plus overlay | Round 42-inch monitor | Occasional animated Disney characters composited over the live view | Real footage [press] | [TouringPlans](https://touringplans.com/blog/disney-cruise-line-magical-porthole-dcl-in-a-jiffy/) |
| "Digital Fishes: An Interactive Virtual Aquarium" (academic) | paper undated in my results | Unity ("a widely used solution in the video games industry") [dev] | Yes | not extracted | Lists Vertigo's Living Aquarium among prior virtual aquariums | Research prototype | [CORE PDF](https://core.ac.uk/download/568227115.pdf) |

- A freelance brief for a cube-shaped "Immersive Digital Aquarium" asks for "a single application in Unreal Engine 5 or Unity that delivers synchronized camera views", which shows the two engines commissioning clients name by default for multi-view aquarium walls [unverified commercial listing] — [Freelancer](https://www.freelancer.co.uk/projects/unity-3d/Immersive-Digital-Aquarium-Cube.html)
- An installation-industry blog lists the usual real-time tools for museum installations as TouchDesigner, Unity, Unreal Engine, or WebGPU with Three.js [press/vendor blog] — [Utsubo](https://www.utsubo.com/blog/interactive-installation-ideas-museums)

### Inferences
- The two products closest to this project's brief (Vertigo Living Ocean: multi-display, real-time, day/night, "photorealistic"; QUT Living Reef: about 10,000 creatures with per-fish AI) both hide their engine, so they give evidence about what is achievable but not about which platform achieved it.
- Vertigo's ceiling of "18 megapixels (9 x Full HD)" is slightly above two 4K views (2 x 8.3 = 16.6 megapixels). So a commercial product claims real-time output at roughly this project's total pixel count, at an unstated frame rate on unstated hardware.
- Sky Factory's product name ("Digital Cinema") and the absence of any simulation claim suggest it plays filmed footage. I did not confirm this on the page.
- Where an installation's realism is praised in the press (Ocean Odyssey), the assets came from a film VFX house. The engine is mentioned only as the interactivity layer.

### Gaps
- **8 Widget Industries Virtual Aquarium**: no results at all in two searches. Unverified that the product exists under that name.
- **Dingle Oceanworld virtual exhibits**: nothing found.
- **Georgia Aquarium, Aquarium of the Pacific digital walls**: not researched to a usable source.
- **LG / Samsung ambient aquarium apps**: not researched to a usable source. Ashampoo "Live Aquarium 4K" surfaced in search ([Ashampoo](https://www.ashampoo.com/en-ca/live-aquarium-4k)) but I did not read it, so I cannot say whether it is rendered or video.
- **Engine of Vertigo Living Ocean and of QUT Living Reef**: not public in anything I read. Leads not read: an artist's ArtStation page for the Living Reef ([ArtStation](https://www.artstation.com/artwork/k48vK0)) and a developer write-up, "Growing Virtual Coral" ([Lucas Milner](https://www.lucasmilner.com/growing-virtual-coral)); either may name the engine.
- **Ocean Odyssey**: the split between Unity real-time rooms and pre-rendered 8K media, and whether the attraction still operates, are not established here.
- Other leads surfaced but not read: Schmidt Ocean Institute's 2022 "virtual aquarium" ([Science Times](https://www.sciencetimes.com/articles/36930/20220401/groundbreaking-virtual-aquarium-brings-deep-sea-surface.htm)), the Lisbon "Virtual Oceanarium" research system ([CACM](https://cacm.acm.org/research/the-virtual-oceanarium)), UMaine's World Ocean Explorer deep-sea exhibit ([UMaine](https://umaine.edu/news/?p=89916)).

## 2. Games and consumer software with praised underwater visuals or aquarium simulation

### Takeaway
The best-documented technical precedent is Abzu (Unreal Engine 4, 2016): 10,000 to 20,000 individually animated fish on a PS4 using instanced static meshes with vertex and morph-target animation and custom engine work. Praised underwater games are spread across Unreal (Abzu, Subnautica 2, Fishkeeper), Unity (Behind Glass) and proprietary engines (Snowdrop, SereneScreen's own), and reviewers praise atmosphere and lighting; none is described as photoreal fish.

### Cited Findings

| Title | Year | Engine | Hardware | Custom work | Quality note (source type) | Sources |
|---|---|---|---|---|---|---|
| Abzu (Giant Squid) | 2016 | Unreal Engine 4 | PS4 | "ten to twenty thousand individually animating fish running on the PS4" via "custom tech"; small fish are instanced static meshes, "a single draw call per mesh" per species; mouths use morph targets, because skeletal animation would need a skeleton per fish; fish spatially sorted in memory to fix the n-squared neighbour lookup, giving "an order of magnitude more fish"; subsurface scattering on kelp, light shafts, red light fading with distance | Stylised by design; water made clearer than real water so players can see [dev] | [Game Developer interview](https://www.gamedeveloper.com/design/-i-abzu-i-and-the-challenge-of-conveying-emotions-through-game-design); [GDC Vault, "Creating the Art of ABZU", GDC 2017](https://www.gdcvault.com/play/1024409/Creating-the-Art-of-ABZU); [Game Anim](https://www.gameanim.com/2018/05/19/animating-thousands-of-fish-in-abzu/) |
| Subnautica 2 (Unknown Worlds) | Early Access, May 2026 | Unreal Engine 5 | PC / current consoles | Lumen lighting; fog-limited "Bloom zones" | "big visual upgrade" that keeps "the same stylized underwater identity"; better lighting, draw distance and density; ocean "incredibly dynamic and atmospheric"; some rough edges in Early Access [press] | [Creative Bloq](https://creativebloq.com/3d/video-game-design/subnautica-2-uses-unreal-engine-5-to-make-the-ocean-feel-psychologically-hostile); [TechRadar](https://www.techradar.com/uk/gaming/i-plunged-into-subnautica-2-early-access-and-cant-wait-to-go-deeper); [GamingBolt](https://gamingbolt.com/subnautica-2-early-access-review-waterworld); [Corrosion Hour](https://www.corrosionhour.com/subnautica-2-review-early-access/) |
| Under the Waves (Parallel Studio) | 2023 | Unreal Engine [unverified: I did not read a source naming it] | PC / consoles | not established | "some of the most beautiful underwater visuals that the medium has ever seen"; but close-up visuals "marred by technical issues" and occasional judder [press] | [GameRant](https://gamerant.com/under-the-waves-review/); [GamesRadar](https://www.gamesradar.com/under-the-waves-review/); [TheSixthAxis](https://www.thesixthaxis.com/2023/09/19/under-the-waves-review/); [Wikipedia](https://en.wikipedia.org/wiki/Under_the_Waves) |
| Endless Ocean Luminous (Arika / Nintendo) | 2024 | Not found | Nintendo Switch | not established | Mixed: "pleasant" or "gorgeous" to some; VGC says little beyond a resolution jump over its predecessors; scores from 4/10 to 7/10 [press] | [VGC](https://www.videogameschronicle.com/review/endless-ocean-luminous/); [Digital Trends](https://digitaltrends.com/gaming/endless-ocean-luminous-review-nintendo-switch); [Game8](https://game8.co/articles/reviews/endless-ocean-luminous-review) |
| Avatar: Frontiers of Pandora (Massive) | 2023 | Snowdrop (Ubisoft proprietary) | PC / current consoles | Ray-traced global illumination | Praised for vegetation and lighting; I found no analysis specific to its underwater scenes [press] | [GamesRadar](https://gamesradar.com/avatar-frontiers-of-pandora-tech-showcase-explains-how-it-looks-so-darn-good); [GameSpot](https://Gamespot.com/articles/avatar-frontiers-of-pandora-looks-beautifully-alien-in-new-snowdrop-engine-tech-showcase/1100-6493242/) |
| Behind Glass: Aquarium Simulator (BitBros) | Early Access 2021; 1.0 on 8 Jan 2025 | Unity (SteamDB "Technologies") | PC | Own "3D aquarium engine" wording on store page; designer and water-chemistry modes | About 95% positive of about 400 Steam reviews; a curator calls it among the most realistic fish-keeping visuals; a top critical review says fish motion and behaviour fall short of real aquariums [user] | [Steam](https://store.steampowered.com/app/1611580/Behind_Glass_Aquarium_Simulator/); [SteamDB](https://steamdb.info/app/1611580/); [negative reviews](https://steamcommunity.com/app/1611580/negativereviews/?browsefilter=toprated) |
| Fishkeeper (Blinkclick Games) | announced 2020-21 | Unreal Engine 4 | PC | "extensive artificial intelligence" framework for fish; water chemistry | No realism verdict found; sources are announcement-era [press/dev] | [ModDB](https://www.moddb.com/games/fishkeeper/news/check-out-the-trailer-for-the-game-fishkeeper-an-aquarium-sims-game); [PCGamesN](https://www.pcgamesn.com/fishkeeper/interview) |
| Biotope (2tainment / MBL Development) | not established | Not found | PC / Mac | not established | Marketed as "the first and only photorealistic aquarium simulator" [official marketing]; a fishkeeping-forum user reports "poor fish movement simulation, poor collision mechanics" [user] | [MacGameStore](https://www.macgamestore.com/product/10897/Biotope-Aquarium-Simulator/); [FishLore forum](https://www.fishlore.com/aquariumfishforum/threads/anyone-know-of-a-good-aquarium-simulator-game-online.480575/) |
| SereneScreen Marine Aquarium (Jim Sachs) | 2000; later v3 rewrite | Own code; fish as Direct3D models [press blog]; v3 "re-written from the ground up as a full 3D environment" [official] | PC, later Roku / Android / iOS / macOS | One artist's hand-built fish | Long-standing reputation; calls itself the number one selling aquarium simulator [official]; no current realism review found | [SereneScreen about](https://serenescreen.com/about.html); [TechEBlog](https://www.techeblog.com/?p=200143) |
| theBlu: Whale Encounter (Wevr) | 2015 | Conflicting: a case study lists Unreal Engine; a YouTube commenter implies otherwise [unverified] | HTC Vive VR | not established | Called "mesmerizing" by GamesBeat [press] | [Case study](https://eelvrstorytelling.wordpress.com/case-studies/theblu-vr/); [GamesBeat](https://gamesbeat.com/wevrs-theblu-delivers-a-mesmerizing-deep-sea-experience-in-vr/); [footage](https://www.youtube.com/watch?v=A4L_pFSn0xY) |

- Abzu's technique has been reproduced outside Unreal: Godot's official documentation has a tutorial that "explains a method used in the game ABZU" using vertex animation in the shader (cosine waves in model space, per-instance phase) with MultiMesh instancing [official Godot docs] — [Godot docs](https://docs.godotengine.org/en/3.6/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- A forum reading of the GDC talk is that Giant Squid modified Unreal's source to push morph-target data into static meshes [user, unverified] — [Unreal forum](https://forums.unrealengine.com/t/modifying-static-mesh-to-use-morph-targets-like-abzu/130680)
- An Unreal user replicating Abzu with a swim cycle baked to a vertex animation reported that it "looked rigid when turning" [user] — [ArtStation](https://cremuss.artstation.com/projects/4Xe4v1)

### Inferences
- Abzu's fish count (10,000 to 20,000 on 2013 console hardware) matches this project's open-ocean school target, and the technique that achieved it is engine-independent in principle (instancing plus shader vertex animation), as the Godot tutorial shows. In Abzu's own case it needed custom engine work, not stock Unreal features.
- Reviewers' praise for underwater games is about lighting, fog and atmosphere. The complaints, where they are specific, are about close-ups and animal motion.
- Every game here uses a free-swimming player camera and stylised or mood-driven art direction. None is a fixed "window" view meant to pass as footage, so none tests this project's quality bar directly.

### Gaps
- **Aquarist** (engine, reception) and **Dream Aquarium**: nothing usable found. The engines of **Biotope** and **Endless Ocean Luminous** were not found either.
- I did not access the Abzu GDC video or slides, so details beyond the Game Developer interview are second-hand.
- **Under the Waves'** engine is from memory and a search heading, not from a source I read.
- No 2025-2026 aquarium or diving title other than Behind Glass 1.0 and Subnautica 2 was established.
- No frame-rate or GPU data at 4K for any of these.

## 3. Tech demos and open-source projects

### Takeaway
Real-time underwater demos exist on every stack (Unreal 5 hobby and marketplace scenes, Unity flocking samples, Godot's Abzu-style tutorial, WebGPU jellyfish), but I found no engine-vendor or NVIDIA flagship underwater showcase. The demos are individual artists' scenes whose quality I could not judge from text.

### Cited Findings
- **Aurelia (holtsetio)**, March 2025: "completely procedural" jellyfish in WebGPU via three.js Three Shading Language; the bell is "a half sphere that is sinusoidally contracting"; shadows are faked with dark billboard quads plus bloom; needs a WebGPU browser [dev] — [live demo](https://holtsetio.com/lab/aurelia/); [creator's Reddit thread (mirror)](https://red.127.pp.ua/r/proceduralgeneration/comments/1jlbar3/i_built_some_completely_procedural_jellyfish_in)
- **rand-monster/jellyfish**: "real-time 3D soft-body jellyfish coupled to a live 3D fluid simulation, running entirely in WebGPU compute shaders (three.js + TSL)" [dev] — [GitHub](https://github.com/rand-monster/jellyfish)
- **Aquarius**: a three.js aquarium game "where every fish, plant and rock is made in code" [dev] — [three.js forum](https://discourse.threejs.org/t/aquarius-a-3d-aquarium-game-where-every-fish-plant-and-rock-is-made-in-code/95698)
- **Godot**: official tutorial for thousands of fish with MultiMesh and vertex animation, credited to Abzu's method [official] — [Godot docs](https://docs.godotengine.org/en/3.6/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- **Unreal 5, "Underwater_Blueprint V3"** by Karim Abou Shousha (senior lighting artist, Ubisoft Montreal): adds interactive sand, bubbles, corals, animated sea animals and a fish school; article about three years old [press] — [80.lv](https://80.lv/articles/photorealistic-water-blueprint-for-unreal-engine-5)
- **Unreal 5, "Azurean Depths"**: a two-person coral reef scene; the authors researched boids in Niagara for schools but cut some of it as the project grew [dev] — [80.lv](https://80.lv/articles/look-how-you-can-set-up-underwater-lighting-in-unreal-engine-5)
- **Unreal 5, Niagara fish**: a tutorial titled "1 Million Fish?" simulates a school with Niagara particles and pixel depth offset [dev] — [YouTube](https://www.youtube.com/watch?v=D9nFhs4Bd9g)
- **Unreal marketplace**: "Fully Functional Fish School System in Underwater Scene" (obstacle avoidance, attractors, Lumen support) [official listing] — [Unreal Marketplace](https://www.unrealengine.com/marketplace/en-US/product/fully-functional-fish-school-system-in-underwater-scene)
- **Unreal 5.3.2 forum showcase**: a coral reef the author describes as "very realistic", with many animated fish [user] — [Unreal forum](https://forums.unrealengine.com/t/underwater-world-coral-reef/2634531)
- **Unreal 5.6.1, "Forest in a (Water) Bottle" virtual aquarium**: a hobbyist glass tank using Lumen; the author says the newer ray-traced translucency made the tank possible without path tracing, had to model the glass as separate meshes, and saw odd Niagara behaviour with fish behind glass [dev] — [Unreal forum](https://forums.unrealengine.com/t/forest-in-a-water-bottle-virtual-aquarium/2650585); [ArtStation](https://www.artstation.com/artwork/wrYl3g)
- **Unreal 5, "The Diver"**: a cinematic using Lumen and Nanite for corals and caustics; described as a cinematic, so not necessarily run in real time [user] — [Unreal forum](https://forums.unrealengine.com/t/the-diver-a-cinematic-made-with-unreal-engine-5-underwater-scene/728980)
- **Unity**: Intel's fish-flocking case study and an 80.lv feature on a "massive school of fish simulation" in Unity [press] — [Intel](https://intel.com/content/www/us/en/developer/articles/case-study/fish-flocking-with-unitysimulating-the-behavior-of-object-moving-with-ai.html); [80.lv](https://80.lv/articles/a-massive-school-of-fish-simulation-set-up-in-unity-for-a-game)
- Epic states that Lumen at its highest setting can look "almost indistinguishable" from its path tracer at a fraction of the render time [official vendor claim, made about architecture, not water] — [Unreal Engine blog](https://www.unrealengine.com/blog/unreal-engine-5-opens-new-doors-for-architectural-visualization?lang=en-US)

### Inferences
- The count of findable hobby underwater scenes is highest for Unreal 5. That is a statement about where artists post, not a measured quality ranking.
- A glass-fronted tank (the planted freshwater scene) stresses refraction and translucency. The one Unreal precedent found needed ray-traced translucency and workarounds for glass and particles.
- Jellyfish are the one animal class with convincing fully procedural real-time precedents in the browser. I did not view them.

### Gaps
- No NVIDIA, Epic, Unity or Godot official underwater showcase was found.
- Unity HDRP water system underwater demos and the Crest ocean system returned nothing in my searches; this is a search failure, not evidence of absence.
- I could not establish for the ArtStation and YouTube scenes whether they run in real time at 4K 60 or are offline captures.

## 4. Has anything reached "mistaken for video" for fish or reef content in real time?

### Takeaway
I found no documented case of real-time fish or reef content being mistaken for video. The only "photorealistic" claims are vendor marketing (Vertigo Living Ocean, Biotope) or attach to VFX-studio media (Ocean Odyssey), and the recurring criticism of the best-looking examples is animal motion and close-up detail, not water or lighting.

### Cited Findings
- Vertigo describes Living Ocean as a "photorealistic real-time simulation through physics-based light calculation" [official, marketing] — [Vertigo](https://www.vertigo-systems.de/en/products/living-ocean)
- Biotope is sold as "the first and only photorealistic aquarium simulator" [official, marketing], while a fishkeeper who tried it reports "poor fish movement simulation, poor collision mechanics" [user] — [MacGameStore](https://www.macgamestore.com/product/10897/Biotope-Aquarium-Simulator/); [FishLore](https://www.fishlore.com/aquariumfishforum/threads/anyone-know-of-a-good-aquarium-simulator-game-online.480575/)
- Behind Glass, the best-reviewed current aquarium simulator, is criticised in a top negative review because fish motion and behaviour fall short of real aquariums [user] — [Steam reviews](https://steamcommunity.com/app/1611580/negativereviews/?browsefilter=toprated)
- Under the Waves: praised underwater vistas, but "close-up visuals ... marred by technical issues" [press] — [TheSixthAxis](https://www.thesixthaxis.com/2023/09/19/under-the-waves-review/)
- Abzu's team made the water clearer than real water on purpose [dev] — [Game Developer](https://www.gamedeveloper.com/design/-i-abzu-i-and-the-challenge-of-conveying-emotions-through-game-design)
- Subnautica 2 keeps a "stylized underwater identity" [press] — [GamingBolt](https://gamingbolt.com/subnautica-2-early-access-review-waterworld)
- A baked vertex-animation swim cycle "looked rigid when turning" [user] — [ArtStation](https://cremuss.artstation.com/projects/4Xe4v1)
- Ocean Odyssey's "photo-real" species were 8K 60 fps media from a film VFX studio [dev/press] — [LiveDesign](https://www.livedesignonline.com/installations/pixomondo-ensures-ocean-odyssey-picture-perfect)

### Inferences
- On this evidence the answer is "not demonstrated". That is weaker than "not possible": the closest candidates (Vertigo, QUT) have no independent reviews, and I could not watch footage.
- The give-aways that sources name are, in order of frequency: fish locomotion and turning, behaviour, and close-up surface detail. Water, fog and light shafts are what reviewers praise. This points at animation and behaviour as the limiting factor in existing work.
- A fixed window view at 75 inches is closer to the "close-up" case that reviewers fault than to the wide vistas they praise.

### Gaps
- No blind test, viewer study or press claim of real-time aquarium content being taken for footage was found.
- I found nothing on anti-aliasing or temporal artefacts as a tell for underwater scenes; the assignment's question on that point is unanswered.
- Someone needs to watch the Vertigo video and the Unreal 5 showcase scenes to grade them; text sources cannot settle this.

## 5. Which platform the highest-realism examples cluster on, and whether that reflects capability or market share

### Takeaway
Named-engine examples split between Unreal (the most praised underwater games and most hobby scenes) and Unity (the one named installation and the best-reviewed aquarium simulator), with the two most relevant installations undisclosed. The record is too thin and too confounded by studio budget and art direction to attribute the clustering to engine capability.

### Cited Findings
- Unreal: Abzu (UE4) — [Game Developer](https://www.gamedeveloper.com/design/-i-abzu-i-and-the-challenge-of-conveying-emotions-through-game-design); Subnautica 2 (UE5) — [Creative Bloq](https://creativebloq.com/3d/video-game-design/subnautica-2-uses-unreal-engine-5-to-make-the-ocean-feel-psychologically-hostile); Fishkeeper (UE4) — [ModDB](https://www.moddb.com/games/fishkeeper/news/check-out-the-trailer-for-the-game-fishkeeper-an-aquarium-sims-game); hobby scenes on UE 5.3 to 5.6 — [Unreal forum](https://forums.unrealengine.com/t/forest-in-a-water-bottle-virtual-aquarium/2650585)
- Unity: National Geographic Encounter's real-time layer — [LiveDesign](https://www.livedesignonline.com/installations/pixomondo-ensures-ocean-odyssey-picture-perfect); Behind Glass — [SteamDB](https://steamdb.info/app/1611580/); "Digital Fishes" research aquarium — [CORE](https://core.ac.uk/download/568227115.pdf)
- Proprietary or undisclosed: Vertigo Living Ocean — [Vertigo](https://www.vertigo-systems.de/en/products/living-ocean); QUT Living Reef — [QUT](https://www.qut.edu.au/science-engineering/about/news?id=157130); Avatar (Snowdrop) — [GamesRadar](https://gamesradar.com/avatar-frontiers-of-pandora-tech-showcase-explains-how-it-looks-so-darn-good); SereneScreen — [SereneScreen](https://serenescreen.com/about.html)
- Web stack: Aurelia and rand-monster jellyfish (three.js WebGPU) — [Aurelia](https://holtsetio.com/lab/aurelia/); [GitHub](https://github.com/rand-monster/jellyfish)
- Abzu's fish count came from "custom tech", and its method is taught in Godot's own docs — [Game Developer](https://www.gamedeveloper.com/design/-i-abzu-i-and-the-challenge-of-conveying-emotions-through-game-design); [Godot docs](https://docs.godotengine.org/en/3.6/tutorials/performance/vertex_animation/animating_thousands_of_fish.html)
- Clients commissioning multi-view aquarium walls ask for "Unreal Engine 5 or Unity" — [Freelancer](https://www.freelancer.co.uk/projects/unity-3d/Immersive-Digital-Aquarium-Cube.html)

### Inferences
- The sample with a named engine is about ten items. Unreal has the most praised underwater games; Unity has the installation and simulator entries. Neither shows a realism result the other lacks.
- The strongest single technical result (Abzu's 10,000 to 20,000 fish) was achieved by modifying the engine and has been reproduced in a different engine. That is evidence the result came from the technique.
- The Unreal clustering among hobby scenes is at least partly a market effect: artists building portfolio environments post on Epic's forums and 80.lv. I found no comparison that holds assets and artist constant across engines.
- None of the precedents was built without an editor by scripted agents. The record says nothing about how any platform performs under this project's no-GUI constraint.

### Gaps
- No like-for-like comparison of the same underwater scene in two engines was found.
- The engine behind the two most relevant installations is unknown, which is the largest hole in the clustering evidence.

## 6. Asset supply: realistic animals, corals, plants and rocks in engine-neutral formats

### Takeaway
Scientifically grounded, downloadable animal models exist for sharks, rays and sea turtles (Digital Life 3D on Sketchfab, mostly CC BY-NC, which suits a private non-commercial installation), and CC0 or CC BY scans exist for corals and reef patches (Smithsonian, Sketchfab photogrammetry) and rocks (Poly Haven). I found no comparable open source for realistic rigged reef fish, jellyfish or aquatic plants; those come from paid marketplaces whose licences generally permit use in any engine but whose formats and rigs must be checked per listing.

### Cited Findings

**Digital Life 3D (UMass Amherst, Duncan Irschick)**
- A non-profit that builds 3D models of living animals with its "Beastcam" multi-camera rigs; it describes open-access models for education, science and creative use [official] — [UMass Beastcam page](https://websites.umass.edu/irschick/beastcam-technology-and-digital-life-project)
- Whale shark, Model 99A: CC BY-NC 4.0; downloadable; described as animated; 157.3k triangles, 78.6k vertices; reconstructed in Blender from GoPro dive footage (Mafia Island, Nov 2022); published 18 Sep 2023; "Downloads are freely available for creative and non-profit use" [official listing] — [Sketchfab](https://sketchfab.com/3d-models/model-99a-whale-shark-8893d07e44964a8a934521e06cf51854)
- Sea turtles: loggerhead Model 47A is CC BY-NC and carries a premium tag; flatback 53A is CC BY; flatback 53B is CC BY-NC; green turtle models exist; licences differ per model [official listings, via search summary] — [47A](https://sketchfab.com/3d-models/model-47a-loggerhead-sea-turtle-c438e81e796d41d9a6ae4cc147ef8d4f); [53A](https://sketchfab.com/3d-models/model-53-flatback-sea-turtle-442372b7f02b4730882d41d959726156); [72B](https://sketchfab.com/3d-models/model-72b-juvenile-green-sea-turtle-c90a930f8b2a4cc8bc516742a0df01d9)
- Animated loggerhead and green turtle models were released in 2018, made from live animals with Capturing Reality and Blender [official] — [UMass news](https://www.umass.edu/news/article/digital-life-team-creates-animated-3d)
- Sharks and rays: blacktip (9A), shortfin mako (62A), broadnose sevengill (88); white shark and manta ray made with the Save Our Seas Foundation; a set of shark models released July 2023. The mako page cautions "we make no claim that it perfectly reflects an actual shark" [official] — [mako](https://sketchfab.com/3d-models/model-62a-shortfin-mako-d5727703d975454893724ea58d195ddf); [blacktip](https://sketchfab.com/3d-models/model-9a-blacktip-shark-3bdfcf9c47134d4b9dc9888963622be9); [UMass / Save Our Seas](https://www.umass.edu/news/article/explore-most-realistic-3d-interactive-sharks-ever-created-save-our-seas-foundation-and)

**Museum and scan collections**
- Smithsonian NMNH released 100 3D scans of corals and reef-dwelling animals as CC0 in 2020, with The Hydrous; its Coral Collection on Sketchfab is downloadable and CC0 (for example Acropora cervicornis, Goniastrea favulus) [official] — [NMNH announcement](https://twitter.com/NMNH/status/1303742359478235137); [Sketchfab collection](https://sketchfab.com/Smithsonian/collections/coral-collection-916e2f4fe95f4bc995729415b0a07cfe); [Acropora cervicornis](https://sketchfab.com/3d-models/acropora-cervicornis-9753e14450564b558c95eaa1a6a461bc)
- MorphoSource / oVert fish CT scans: free account needed; "open download" and "restricted download" tiers; licences vary per record (one University of Washington fish scan is CC BY-NC-SA 4.0; an ANSP ichthyology project is restricted download) [official] — [Florida Museum guide](https://www.floridamuseum.ufl.edu/digital-lab/resources/access-ct-scans-online/); [MorphoSource record](https://www.morphosource.org/concern/media/000029128?locale=en); [oVert](https://www.floridamuseum.ufl.edu/overt)

**Coral reef photogrammetry on Sketchfab**
- "Underwater Coral Reef Photogrammetry 3D Scan" (VIVID REALITY): CC BY, about 3.5M triangles from 99 photos, a "50% quality version" [listing] — [Sketchfab](https://sketchfab.com/3d-models/underwater-coral-reef-photogrametry-3d-scan-ef94bf857d2a4af5b3691d19d57baaaa)
- "Coral environment" (Gianpaolo Coro), CC BY; "Brain Coral Reef fast scan" (QQman), CC BY, phone capture in Thailand [listings] — [Coro](https://sketchfab.com/3d-models/coral-environment-c1a4a327768c4a41b710559e13161696); [QQman](https://sketchfab.com/3d-models/brain-coral-reef-fast-scan-a0aadc33530c434fb01b99483536cc2d)
- Collections with licences not checked: Treibitz Marine Imaging Lab (136 models, including colour-corrected reef), Tom Bentkowski's coral collection (46 models, Philippine reef), Sea(e)scape's Guadeloupe reef [listings] — [Marine Imaging Lab](https://sketchfab.com/Marine_Imaging_Lab/collections/photogrammetry-12fab268e3de4097b8f370f720ab5cea); [Bentkowski](https://sketchfab.com/TBentkowski/collections/coral); [Sea(e)scape](https://sketchfab.com/3d-models/coral-reef-8bbfe22f29094e009fb0133f95c4b7f5)

**Rocks and seabed**
- Poly Haven models and textures are CC0, including coastal rock scans (Coast Rocks 01, 05; Coast Land Rocks 02) and the Namaqualand scan library released Oct 2024 [official/press] — [Coast Rocks 05](https://polyhaven.com/a/coast_rocks_05); [CG Channel](https://www.cgchannel.com/2024/10/download-poly-havens-free-namaqualand-3d-scan-library/)

**Marketplace licences (use outside the vendor's engine)**
- Fab licence types are CC BY, Standard (Personal tier for buyers at or under US$100,000 gross revenue in the last 12 months; Professional above that), and a legacy "UE Marketplace License" that Epic is phasing out and that some migrated products still carry [official] — [Fab documentation](https://dev.epicgames.com/documentation/fab/licenses-and-pricing-in-fab)
- Epic's Fab launch post says the Standard licence covers use of assets, Megascans included, in any engine or tool [official, via search summary; page 403 to me] — [Unreal Engine blog](https://www.unrealengine.com/en-US/blog/fab-epics-new-unified-content-marketplace-launches-today)
- Epic's March 2025 Megascans update: claimed Megascans assets get a Fab Standard licence, usable in any engine or tool "if the file formats are compatible"; the older Epic Content License limited UE-plan assets to Unreal [official forum post, via search summary] — [Megascans update](https://forums.unrealengine.com/t/megascans-update-march-2025/2419561)
- Users report confusion about assets acquired under the older Unreal-only plan and whether they must be re-downloaded [user] — [Unreal forum](https://forums.unrealengine.com/t/megascans-license/2081542)
- A November 2026 article is titled "Quixel Megascans free again" and reports the Fab Standard licence applying to Fab acquisitions [press, title and search summary only; article not read] — [Digital Production](https://digitalproduction.com/2026/11/13/quixel-megascans-free-again.md)
- Fab price increments run from US$0 to US$1,500 per product [official] — [Fab documentation](https://dev.epicgames.com/documentation/fab/licenses-and-pricing-in-fab)
- Unity Asset Store standard EULA licenses assets "only as incorporated and embedded components of electronic games and interactive media"; the text does not say the product must be made in Unity; forum users read it as engine-neutral; individual assets can carry custom or "restricted" terms (Unity's own content in particular) [official text plus user interpretation] — [Unity Asset Store terms](https://unity.com/legal/as-terms); [Unity forum](https://discussions.unity.com/t/can-i-use-assets-from-the-asset-store-i-purchased-in-another-game-engine/929171)
- Sketchfab's free downloads carry the Creative Commons licence each creator picks (CC0, CC BY, CC BY-NC and so on); paid royalty-free sales have moved to Fab [secondary guide] — [Artivoxa](https://www.artivoxa.com/sketchfab-vs-cgtrader-vs-turbosquid-where-to-buy-3d-models-in-2025/)
- CGTrader sells under a Royalty Free licence (incorporated use in games allowed) or an Editorial licence (personal, educational, newsworthy use); TurboSquid's 3D Model License is royalty-free with an "Editorial Use Only" class for some models [secondary guides, not the licence text] — [Pixlnexs](https://blog.pixlnexs.com/3d-model-licensing-royalty-free-editorial/); [Artivoxa](https://www.artivoxa.com/sketchfab-vs-cgtrader-vs-turbosquid-where-to-buy-3d-models-in-2025/)
- Marketplace reef and plant packs exist in neutral formats, for example a "Reef and Shore Pack - Corals Seashells Sea Urchins PBR" on TurboSquid and an "Underwater Coral and Plant Pack" on CGTrader [listings, not opened] — [TurboSquid](https://www.turbosquid.com/3d-models/3d-reef-and-shore-pack-corals-seashells-sea-urchins-pbr-model-2633562); [CGTrader](https://cgtrader.com/3d-models/plant/other/underwater-coral-and-plant-pack-3d-models)

### Inferences
- For a private, non-commercial installation, CC BY-NC is acceptable, so the Digital Life shark, ray and turtle models are usable with attribution. Sketchfab normally offers glTF downloads of downloadable models; I did not confirm the available formats on these pages.
- The Smithsonian coral scans are museum specimens and the oVert data is CT, so both give accurate shape without living colour, polyps or skin. They are geometry references or bases for re-texturing, not finished assets. This is my inference from what the collections are; no source I read states it.
- The underwater photogrammetry reef patches are the only source found with real reef appearance baked in. Their lighting and water colour cast are baked in too, and triangle counts are in the millions.
- Poly Haven's rocks are coastal and terrestrial scans, usable as seabed rock with re-texturing.
- Fab Standard permits use in any engine, but many Fab listings were built for Unreal. The "if the file formats are compatible" wording means the practical question per listing is whether it ships FBX, glTF or USD.
- Realistic rigged small reef fish in quantity (dozens of species) is the clear supply gap in the open sources; the Digital Life catalogue is megafauna.

### Gaps
- **Prices, rig quality, animation sets and texture resolution** for professional fish, shark, ray and jellyfish rigs on TurboSquid, CGTrader and Fab: not obtained. No listing page was opened.
- **Licence texts**: I read Fab's licence documentation page and a summary of Unity's terms. I did not read the Fab EULA, the TurboSquid or CGTrader licence texts, or Sketchfab's licence page; the notes on those rest on secondary guides.
- **Rigging of the Digital Life models**: the whale shark is "animated" but the page does not mention a skeleton; whether the animation is skeletal and survives glTF export is unknown.
- **Jellyfish models and aquatic plant libraries** (freshwater planted-tank species): no dedicated, quality source found.
- **Megascans in late 2026**: the precise free or paid status and whether any coral or seabed scans exist in the library were not confirmed.
- **Unity Asset Store and Fab fish packs**: no specific pack was evaluated for format or licence.

## 7. Procedural creature and coral generators usable from scripts

### Takeaway
Infinigen (Princeton, BSD-3-Clause, Blender plus Python) generates fish, coral and underwater scenes procedurally, but its exporter is aimed at static geometry: glTF is not a listed format, and export of animated, articulated creatures is "generally untested and not officially supported". The other scripted precedent is QUT's in-house coral growth by the space colonisation algorithm; I found no off-the-shelf coral or aquatic-plant generator.

### Cited Findings
- Infinigen's code is BSD-3-Clause [official] — [GitHub](https://github.com/princeton-vl/infinigen)
- Its generators include plants and "plant-like underwater objects like coral", and creatures including fish; data "should be exportable in any format Blender supports, including FBX, Alembic and USD" [press, July 2023] — [CG Channel](https://www.cgchannel.com/?p=148613)
- The exporter's documented formats are OBJ, FBX, STL, PLY and USDC; glTF/GLB is not listed [official docs] — [Infinigen export docs](https://infinigen.cs.princeton.edu/docs/latest/ExportingToExternalFileFormats.html)
- Procedural materials are baked to texture maps at a chosen resolution (for example `-r 1024`); only albedo, roughness, normal and metallic are handled; other parameters are dropped [official docs] — [Infinigen export docs](https://infinigen.cs.princeton.edu/docs/latest/ExportingToExternalFileFormats.html)
- "Exporting animated 3D files is generally untested and not officially supported", covering particles, articulated creatures and deforming plants [official docs] — [Infinigen export docs](https://infinigen.cs.princeton.edu/docs/latest/ExportingToExternalFileFormats.html)
- Materials often do not reproduce outside Blender (skin, translucent leaves); transparent materials such as water may export with incorrect textures; instancing survives only in .blend and .usdc; large exports can crash Blender or be unusably large; FBX can fail on invalid UVs [official docs] — [Infinigen export docs](https://infinigen.cs.princeton.edu/docs/latest/ExportingToExternalFileFormats.html)
- An open issue (#475) reports exported USDC files looking significantly lower quality than Infinigen's own renders [user] — [Infinigen issues](https://github.com/princeton-vl/infinigen/issues)
- QUT's Living Reef team "created a system where we could grow coral mathematically", using the space colonisation algorithm with parameters set by coral researchers, for 11 coral species [dev/press] — [ABC News](https://www.abc.net.au/news/2020-01-17/3d-great-barrier-reef-mirrors-nature-in-brisbane/11862940); [QUT](https://www.qut.edu.au/science-engineering/about/news?id=157130)
- Fully procedural real-time jellyfish exist as shader code (Aurelia) [dev] — [Aurelia](https://holtsetio.com/lab/aurelia/)

### Inferences
- Infinigen is a plausible scripted source of static coral, rock and seabed geometry with baked PBR textures. As a source of rigged, animated fish for a real-time engine it is unproven by its own documentation.
- Because Infinigen runs inside Blender, Blender's own glTF exporter is a possible route to glTF. That is my inference; the Infinigen docs do not describe it.
- Infinigen was designed for offline-rendered training data. Its fish realism against the "is it video" bar is not addressed by any source I read.
- Space-colonisation coral is a known, reproducible technique that a team has shipped in a public installation, and it is implementable in code without an editor.

### Gaps
- **Infinigen fish and coral quality**: I saw no images and found no review; the specific generator list (fish, jellyfish, kelp, seaweed, coral types) was not confirmed from the repository, only from 2023 press coverage.
- **Infinigen version and Blender version** as of December 2026: not established.
- **Coralize**: nothing found. No other procedural coral, kelp or aquatic-plant tool with scripted use was identified (Blender geometry-nodes or Houdini tools were searched for but returned nothing relevant).

## 8. How much of perceived realism comes from assets and animation versus the renderer

### Takeaway
The evidence points mostly at assets, animation and behaviour: where sources are specific, praise goes to lighting and atmosphere (which every modern renderer in the sample delivers) and criticism goes to fish motion, behaviour and close-up detail. No source quantifies the split.

### Cited Findings
- Abzu's team attributes its schools to custom instancing, morph-target animation and a spatially sorted simulation in which each fish rotates slightly differently so the school does not tilt as one [dev] — [Game Developer](https://www.gamedeveloper.com/design/-i-abzu-i-and-the-challenge-of-conveying-emotions-through-game-design)
- QUT rebuilt its reef specifically to replace predetermined paths and shared swim animations with per-fish AI whose rules were checked with researchers: "We spoke with the researchers to make sure we have each of the creatures behaving in a correct way" [dev] — [ABC News](https://www.abc.net.au/news/2020-01-17/3d-great-barrier-reef-mirrors-nature-in-brisbane/11862940)
- User criticism of aquarium simulators targets fish motion and behaviour (Behind Glass, Biotope) [user] — [Steam reviews](https://steamcommunity.com/app/1611580/negativereviews/?browsefilter=toprated); [FishLore](https://www.fishlore.com/aquariumfishforum/threads/anyone-know-of-a-good-aquarium-simulator-game-online.480575/)
- Reviewer praise for Subnautica 2 and Under the Waves is about lighting, draw distance, fog and atmosphere [press] — [TechRadar](https://www.techradar.com/uk/gaming/i-plunged-into-subnautica-2-early-access-and-cant-wait-to-go-deeper); [GameRant](https://gamerant.com/under-the-waves-review/)
- Ocean Odyssey's photoreal species came from a film VFX studio's asset pipeline, with the engine used for interaction [press] — [LiveDesign](https://www.livedesignonline.com/installations/pixomondo-ensures-ocean-odyssey-picture-perfect)
- Digital Life's models are built from captures of live animals to be scientifically accurate [official] — [UMass news](https://www.umass.edu/news/article/digital-life-team-creates-animated-3d)
- Vertigo credits its look to "physics-based light calculation" and high resolution [official] — [Vertigo](https://www.vertigo-systems.de/en/products/living-ocean)

### Inferences
- In the sample, underwater light and atmosphere are praised on Unreal 4, Unreal 5, Unity-era VFX media and a proprietary engine alike, while animal motion is faulted on Unity and on unnamed engines. The renderer looks like a threshold requirement; animal models, locomotion and behaviour look like the differentiator.
- The glass-tank case is an exception where the renderer matters more: the one precedent needed ray-traced translucency.
- This is a reading of a small, text-only sample. It should be tested by viewing the footage linked above.

### Gaps
- No source measures or ranks the contribution of renderer versus assets.
- No evidence on how renderer-side features (caustics, volumetric scattering, temporal anti-aliasing quality on thin fins and dense schools) affect the "is it video" judgement.
