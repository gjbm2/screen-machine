# Aquarium assets: where photoreal reef models can come from

Researched 23 Dec 2026 from the laptop, for the Unreal reef scene (4K, aquarium-window view, scripted import only).
Requests to outside services used a generic client name and no account.

Each claim is marked:

- **[verified]** I made the request today and saw the result (API reply, HEAD or a small ranged GET, or a thumbnail I looked at).
- **[read]** taken from a page or search result, not tested.
- **[unchecked]** not looked at.

No large file was downloaded. Nothing here needed a login.

## Shortlist

### A. A script can fetch these today with no account

1. **Fab free listings, including the whole Quixel Megascans library** (free again since Nov 2026). Fab's own web
   endpoints hand out a time-limited CDN URL for any free listing with no login **[verified]**. This covers
   Megascans beach coral, coral stone, coral sand, seashells, starfish and about 100 seaweed materials, in GLB, glTF,
   FBX and USDZ. See "Fab" below for the three calls. Caveat: these are undocumented endpoints, and the Fab licence
   is normally accepted through an Epic account; see the note there.
2. **Smithsonian 3D API** (`3d-api.si.edu`): 239 coral, 6 sponge and 14 other reef invertebrate scans, CC0, GLB and
   OBJ, direct URLs work from curl **[verified]**. Superb shapes, but they are dry museum skeletons (white, grey,
   brown), not live colours. Manifest: `smithsonian_reef_manifest.json` beside this note.
3. **Poly Haven** (CC0, already in use): more coast rocks, `coral_gravel`, `coral_ground_02`, `coral_mud_01`,
   `coast_sand_01..05`, `shell_floor_01`, `lambis_shell` **[verified]**.
4. **Zenodo record 7487349** (CC-BY 4.0): 48 scanned patches of live Caribbean reef surface, each a textured
   `*_mesh.ply` + `*_mesh.jpg`, direct URLs **[verified]**. Small (quarter of a square metre) but real,
   live-coloured reef skin for close foreground.

Group A has no live-coloured coral colony and no realistic reef fish. I searched Fab's free listings for the
Sketchfab scan accounts' subjects (Acropora, brain coral, barrel sponge, snapper, trevally, angelfish and 30
more) and found none there **[verified]**. Those need the token in B.

### B. The one token that unlocks most: a Sketchfab API token

A free Sketchfab account's API token (Settings, "Password & API") is the single most valuable thing. With it, one
GET per model returns a temporary glTF/GLB/USDZ link. It unlocks:

1. **ffishAsia-and-floraZia**: 2,733 CC0 photogrammetry scans of fresh specimens, life colours, fins spread, body
   straight. Reef species include bannerfish, angelfish, snappers, fusiliers, trevallies, parrotfish, wrasse,
   groupers, sweetlips, goatfish, lionfish, moray, hammerheads, eagle ray, loggerhead turtle. Not rigged; about
   500k faces and 4K-8K textures each, so they need decimating.
2. **Live-coloured in-situ coral scans, CC-BY**: `qqman` (27), `patric_ocean` (18), `therlab` (20), `YYouzhen` (3),
   `CaptainObvious`, `MarcoKHC`, `jordanmakesmaps`, `cheeseandjamsandwich` (whole bommies and reef patches).
3. **Digital Life 3D**: rigged, animated sea turtles, sharks, manta ray, whale shark. CC BY-NC (fine at home).
4. **Jellyfish**: user `n-`, about 15 animated scientific jellyfish, CC-BY.
5. **Gap fillers**: `ernielo18` animated blue tang, sailfin tang and clownfish (BY-NC, hand-modelled);
   `denvr_3d` French angelfish, parrotfish, trumpetfish (CC-BY); `futuremaorereefs` 73 Mo'orea coral colonies
   (BY-NC-SA).

The one action for the owner: create or sign in to a Sketchfab account, copy the API token, and put it in
`.env` (`SKETCHFAB_API_TOKEN`).

## Licence reading for a private home installation

- **CC0, CC-BY, CC-BY-SA**: fine. CC-BY needs a credit somewhere (a SOURCES file is enough for a private screen).
- **NC (non-commercial)**: fine for a private home display. Flagged in the tables because it would stop any later
  commercial use.
- **ND (no derivatives)**: you may use and adapt privately, but not share adapted copies. Decimating or recolouring
  for our own screen is not distribution. Flagged; avoid if the scene or its assets might ever be published.
- **Fab Standard licence ("Personal" tier)**: covers personal projects **[read]**.
- **Smithsonian Open Access**: CC0 per object; check each (see below).

## 1. Smithsonian 3D (`3d-api.si.edu`)

The API works properly from curl; the earlier WAF block was from scraping the web pages.

- **Search [verified]**: `GET https://3d-api.si.edu/api/v1.0/content/file/search?owning_unit=NMNHINV&rows=1000&start=0`
  returns JSON, no key. `rowCount` 12,450 file rows for invertebrate zoology (787 titles). Other parameters:
  `q`, `model_url`, `file_type` (glb, ply, zip, jpg), `file_quality`, `model_type` (glb, obj, gltf, stl),
  `draco_compressed`, `rows` (max 1000), `start`. Docs: <https://3d-api.si.edu/api-docs/>.
  The `q=` text search is loose (`q=coral` returned a cabinet door first); filtering by `owning_unit` and then by
  genus in the title is reliable.
- **Direct files [verified]**: `https://3d-api.si.edu/content/document/3d_package:<uuid>/...` answers HEAD and
  ranged GET with 200/206, `Accept-Ranges: bytes`, no cookie or key needed, default curl user agent accepted.
  Example: `.../3d_package:6fd30c79-3345-4d06-b27c-99d5b320ce5f/resources/usnm_3968-100k-2048_std.glb`
  (Acropora palmata, 5.2 MB, starts with the `glTF` magic bytes).
- **Per model**: `document.json` in the package lists every derivative with face count and texture size.
  Typical set: web GLBs at 20k (thumb) and 150k faces with 512/1024/2048 textures (Draco);
  download GLB at 100k faces with a 2048 texture (plain and Draco); glTF and OBJ zips at 100k;
  full-resolution OBJ zip (median 0.55 GB, the elkhorn is 0.92 GB); USDZ; some have a watertight STL.
- **Licence [verified for one]**: Acropora palmata USNM 3968 is `"access": "CC0"` for the 3D package, from
  `https://api.si.edu/openaccess/api/v1.0/content/edanmdm:nmnhinvertebratezoology_18131?api_key=DEMO_KEY`
  (the EDAN id is in the package's `document.json`). **[read]** most Open Access 3D is CC0; **[unchecked]** the
  other 258 packages one by one. `DEMO_KEY` is rate-limited; a free api.data.gov key lifts that.
- **What is there**: 239 coral packages (Acropora incl. palmata, cervicornis, prolifera; Diploria, Pseudodiploria,
  Meandrina, Orbicella; Pocillopora; about 45 Porites; Montipora; Madrepora (old name for many Acropora, incl.
  table forms such as hyacinthus and cytherea); Fungia; Goniopora; Seriatopora; Millepora; Tubipora; Heliopora;
  Stylaster and Distichopora lace corals; deep-water Lophelia, Paragorgia, Primnoa, Corallium), 6 sponges
  (Xestospongia rosariensis, Spongia), plus Tridacna squamosa, Linckia, Culcita, Acanthaster, Panulirus.
  Fishes unit has only 4 (a shark jaw, dried porcupinefish, trunkfish, seadragon): no use.
- **Colour [verified by looking at 19 preview images]**: dry skeletons, photographed colour of bleached specimens:
  white, grey, tan. Naturally coloured skeletons keep their colour (Tubipora dark red, Stylaster pink, Distichopora
  orange, Heliopora slate blue). Several sit on a museum base or plinth that would need cutting off (Acropora
  palmata, Millepora, Tubipora, Madrepora hyacinthus).
- **Static**, no rig.
- **Use**: the best free source of true colony shapes. Needs a live-tissue material (tint, subsurface, polyp
  normal detail) to stop them reading as bleached.

## 2. Sketchfab

- **Search API [verified]**: `https://api.sketchfab.com/v3/search?type=models&downloadable=true&q=...` works with
  no token and returns licence, face count, texture size, archive sizes and animation count. Useful filters:
  `user=`, `license=cc0|by`, `animated=true`, `sort_by=-likeCount`, `count=24`, follow `next`.
- **Download API**: `GET https://api.sketchfab.com/v3/models/<uid>/download`.
  - Without credentials: 401 "Authentication credentials were not provided" **[verified]**.
  - With `Authorization: Token <dummy>`: 401 "Invalid API token" **[verified]**, so the personal API token scheme
    is recognised on this endpoint (a dummy `Bearer` was treated as no credentials).
  - **[read]** The docs describe OAuth and a reply holding `gltf` and `usdz` temporary URLs that expire in 300 s.
    Search results also list a `glb` archive for most models.
  - **[unchecked]** a real download with a real token, and any daily cap for free accounts.
  - **[read, 2024-25 posts]** Sketchfab said free downloads would stay until Fab has an equivalent public API.
    Models published in 2026 are still marked downloadable **[verified]**.
- No account-free route found for Sketchfab itself.

### 2a. Fish: ffishAsia-and-floraZia (the best fish find)

<https://sketchfab.com/ffishAsia-and-floraZia> : 2,880 downloadable models, 2,733 CC0 **[verified by API]**.
Photogrammetry of fresh specimens by a Kyushu University group **[read]**. Looked at 28 thumbnails **[verified]**:
life colours, fins spread, straight body, black background, no stand. Median 494k faces; textures 4096 (1,918
models) or 8192 (772); GLB 20-110 MB. Static, not rigged. A straight-bodied static fish is what a vertex-shader
swim (spine bend by world position offset) wants, so no rig is needed for schooling fish.
Their own site <https://ffish.asia> shows no other download route **[read]**.

Reef-relevant picks (all CC0; uid goes in `https://sketchfab.com/3d-models/<uid>`):

| Fish | Faces | Tex | uid |
|---|---|---|---|
| Pennant coralfish (bannerfish) Heniochus acuminatus | 815k | 8192 | 27f435f82a0443ef8980b42e4bd9105e |
| Blue-striped angelfish | 586k | 8192 | a5c0bb6877184e698c1992e5ce1a69d0 |
| Blacktail snapper Lutjanus fulvus | 387k | 4096 | fcd035d681c74e1ea597cefb5caec202 |
| Spotstripe snapper | 1183k | 4096 | d253b4e2651644e0aadc7a17b955c051 |
| Marr's fusilier (schooling) | 583k | 8192 | e7a0627d230d48a587d45a359f61e96f |
| Bigeye trevally Caranx sexfasciatus (schooling jack) | 539k | 8192 | cad0abfc668e4e3486e930491ac0d840 |
| Giant trevally Caranx ignobilis | 483k | 4096 | e6446df50ba746ed8ce8a3dd66b3b8e8 |
| Snubnose pompano | 395k | 4096 | f7de82231a4d4f7abc8ba64adb50b1f3 |
| Steephead parrotfish | 1351k | 4096 | 9026105871bd49069936b6ac569e5c85 |
| Knobsnout parrotfish | 1426k | 4096 | dac672386dd741af8485fcab811b9db4 |
| Snooty wrasse Bodianus oxycephalus | 1191k | 4096 | a1fa2be4f363454baadf35fafa403e6b |
| Scarbreast tuskfin (wrasse) | 1286k | 4096 | 63bcff6965654674a6c75ec811459f84 |
| Neptune grouper (orange and yellow bars) | 1547k | 8192 | 777d773273f343c6b11e647474fb1c0e |
| Blacktip grouper Epinephelus fasciatus | 1155k | 4096 | afefbdad11ae4f5da06c6943f7bbf573 |
| Painted sweetlips | 1298k | 8192 | 98f93c21cd194234bf95c82974f6dd77 |
| Whitesaddle goatfish | 1267k | 4096 | 3839d1880e0349c39af74b523b4c8f8c |
| Blue emperor Lethrinus nebulosus | 562k | 4096 | 7b56a35063684ca8baf8432d6d84df9f |
| Luna lionfish Pterois lunulata | 546k | 4096 | 701f33ba0db84058900232bf7ee91fec |
| Moray Gymnothorax kidako | 1987k | 4096 | f7b2e7e06e454392bf7d7ab739658d57 |
| Valentin's sharpnose puffer | 649k | 4096 | 125c85e8e99d4d199e770f26816638c2 |
| Balloonfish (inflated) | 1209k | 4096 | 6e73c83cf10f4c6f8189dff3b4936ff6 |
| Red cornetfish | 315k | 4096 | d5e4f0721891415fb3f6f28aa981a8b2 |
| Sea chub Kyphosus bigibbus | 1771k | 8192 | b7d47543ea564207950c2611657895cc |
| Smooth hammerhead shark | 1811k | 4096 | 3d1e1898e87c4187bbf3e6a264a9f933 |
| Scalloped hammerhead shark | 897k | 4096 | b68fdc989ba74bec9495ac907995739e |
| Indonesian whaler shark | 1970k | 4096 | c8c0853a047e4fefa0ce98be353bcf6a |
| Japanese eagle ray | 707k | 4096 | 9c71e0342a454334b6dce9e33ed1e31b |
| Loggerhead sea turtle (lying on sand, needs cleanup) | 1976k | 8192 | 162c2c1391424d91b6c770614bd8f7ff |

Gaps in this collection **[verified by tag and name search]**: no surgeonfish or tangs, no clownfish or
damselfish, no triggerfish, no Moorish idol, one butterflyfish-family fish, one angelfish. It is a Japanese
market and coast collection. The family counts are from the first 15 tags per model, so a few may be hidden.

### 2b. Corals, sponges and reef pieces, live-coloured, CC-BY

All looked at as thumbnails **[verified]**; faces, texture size and GLB size from the API **[verified]**.
Underwater scans carry the water's blue-green cast and baked lighting; they will need colour correction.

**qqman** <https://sketchfab.com/qqman> (Koh Phangan, Thailand; 27 models, all CC-BY, mostly 8K)

| Model | Faces | Tex | GLB MB | uid |
|---|---|---|---|---|
| Acropora formosa (staghorn thicket) | 700k | 8192 | 171 | 0187c5d4ab7f491d821725f7a7511c6b |
| Acropora (branching/table) | 500k | 8192 | 58 | afca6f9fa7844c8da8f00c5ad654c626 |
| Xestospongia testudinaria (barrel sponge) | 166k | 8192 | 128 | c85e123a06df48f58b58cf1fd718dea4 |
| Brain Coral (platygyra) | 40k | 8192 | 58 | 4ea44ce7563b4407a630e3cc65187a90 |
| Brain Coral Reef fast scan | 200k | 8192 | 116 | a0aadc33530c434fb01b99483536cc2d |
| brain coral on a rock | 250k | 4096 | 106 | 342f5df22b934a47a0e4326d5815c636 |
| Porites Coral Reef fast scan | 200k | 8192 | 120 | 37d6b19672ee4c1680bb6f373783a1f3 |
| Porites lutea | 292k | 4096 | 53 | 179015ba8987426dbc4cd0224baacb18 |
| Porites and others | 300k | 4096 | 102 | 5633646ddb2e46d992b6acd67d3dec02 |
| Diploastrea heliopora, large surface | 454k | 8192 | 144 | 3073249d16dd4d5f994eacb4b8bc2b25 |
| Leptoria phrygia surface fragment | 299k | 8192 | 123 | 894e8e4f3e29406db0c82f81ce8aa61b |
| Fungia (mushroom corals) | 400k | 4096 | 58 | 77d7daebe2294f05ae6f7a132dd58f69 |
| Goniastrea | 99k | 4096 | 69 | d5c81e0a913a4b50948138a1d0990d3d |
| Urchins and fungias | 463k | 8192 | 350 | 42941da3882b4d249959879f40d31923 |
| Cushion star Culcita novaeguineae | 152k | 8192 | 158 | 8a8dae2adc164a8cad34a2af55a47d83 |
| Reef Condo Ko Phangan (reef block) | 501k | 8192 | 179 | 2c33a8d8962646e4afd17bb9566d22b6 |
| bigarea reef low q (large patch) | 400k | 4096 | 300 | b719e073658b43b79ff6ed0510aeee7f |
| Reef floor fragment | 99k | 8192 | 70 | 2c143425bc764a28a762aee554c4b737 |
| Beachsand Koh Phangan | 40k | 4096 | 125 | 9eca6592307f4e4d9d757a33d8838e37 |

**patric_ocean** <https://sketchfab.com/patric_ocean> (Roatan, Caribbean; 18 models, all CC-BY, 2K textures)

| Model | Faces | GLB MB | uid |
|---|---|---|---|
| Elkhorn Coral / Acropora palmata | 895k | 31 | ce0fdf05ab8c4a0e94015cf3798cbc45 |
| Photorealistic Brain Coral | 273k | 11 | b474815522af41cdb609899d6e520fac |
| Boulder Brain Coral / Colpophyllia natans | 2434k | 80 | 04fd73b333734ab880c29f87e8ef276d |
| Lobed Star Coral / Orbicella annularis | 824k | 27 | c0cd7232d2d94ffe994fdc2850625fc2 |
| Boulder Star Coral / Orbicella franksi | 1318k | 44 | 2487c41810fa418595d1331c13aeda85 |
| Great Star Coral / Montastrea cavernosa | 1714k | 57 | 4df3355143f8471189c8856daccaffc2 |
| Pillar Coral / Dendrogyra cylindricus | 1491k | 50 | 9bffdf5527ef44efbc388aff747de9b2 |
| Thin Leaf Lettuce Coral / Agaricia tenuifolia | 961k | 34 | bb8f65f9b13d4070b173f813b7dbe6bc |
| Lettuce coral / Agaricia agaricites | 431k | 16 | 52202eac97e341b68ce3bb0933bc59fd |
| Giant Barrel Sponge | 2241k | 73 | 14302a1d886d415c926476185dc64c85 |
| Stove-pipe Sponge / Aplysina archeri | 2183k | 71 | 749021f080cf4ee78adb5374584e0689 |
| Barrel Sponges on a ledge | 999k | 35 | da9dc6e1baee4e759439f5007f05c6c4 |
| Sponges on ledges | 999k | 35 | a209e75ac3224b6fbdea473225564930 |
| Scorpionfish / Scorpaena plumieri (on rock) | 484k | 27 | f835d1d0100b4ea7b6764a5c418c3451 |

**therlab** <https://sketchfab.com/therlab> (20 models, CC-BY; pairs of live colony, fresh sample and skeleton)

| Model | Faces | Tex | uid |
|---|---|---|---|
| Pocillopora verrucosa fresh sample (live colour) | 896k | 8192 | 2c193de29f7f4f88baf4d9075c07403f |
| Pocillopora verrucosa underwater colony | 513k | 4096 | 3361084479224e1e9c98516c80f657f3 |
| Porites lutea fresh sample | 842k | 8192 | c68ad1a0a150487db1207627fc2deceb |
| Porites lobata underwater colony | 579k | 8192 | 408891242fd647309393f80949210278 |
| Gardineroseris planulata fresh sample | 799k | 8192 | 6efe3af517cf48b88d9c2b7697dc310c |
| Gardineroseris planulata underwater colony | 472k | 8192 | 2fa2dcffadf94afd8b7e6f141ddecda0 |
| Echinopora lamellosa underwater colony (plates) | 659k | 8192 | 017cd4a911154518b693666bb485a2fa |
| Platygyra daedalea underwater colony (brain) | 776k | 4096 | 3dc4acf118214326b6530343679dc5e4 |
| Skeletons: Acropora, Turbinaria, Goniopora, Fungia, Oculina, Platygyra, Echinopora | 0.3-1.3M | 1-4K | see account |

**Others, CC-BY, live-coloured**

| Model | Account | Faces | Tex | uid |
|---|---|---|---|---|
| Starfish & Sarcophyton (soft coral, leather coral) | YYouzhen | 802k | 8192 | 4fa1e45a5e7446908bb85d363e3ac5ad |
| Coral, Okinawa | YYouzhen | 997k | 8192 | e170488423964924b6bf344c00332cf0 |
| Underwater Terrain (reef slope with table Acropora) | YYouzhen | 1000k | 8192 | 56296264dad244eab43874fe8f419f99 |
| Soft Coral Patch (Whitsundays) | MarcoKHC | 750k | 8192 | 7e31a58d8ac941e7a162d4791f62ef85 |
| Compact Coral Community (Whitsundays) | MarcoKHC | 749k | 8192 | 7a1ec7e990f54c028b10ef1fe714c0c6 |
| Coral (yellow branching) | CaptainObvious | 208k | 2048 | 716e5d77c18148b5b92afec420f62bd8 |
| Pavona Coral | CaptainObvious | 314k | 4096 | 56651863b1a34eaa9f9255716ca7a2df |
| Coral head | CaptainObvious | 411k | 4096 | 7a80dada59d7469bba210e635ac620a1 |
| Reef bottom | CaptainObvious | 347k | 4096 | 82d3024f466e421080381ea644edafaf |
| Barrel Sponge Xestospongia testudinaria | jordanmakesmaps | 327k | 1024 | 6e42a8bd6a5245a3a3fe6a1248045e4d |
| Brain Coral Platygyra daedalea | jordanmakesmaps | 246k | 1024 | 0e9aa3ac05034dba8ebd3d0b8f24357a |
| Brain Coral Platygyra lamellina | jordanmakesmaps | 148k | 1024 | 457501fb2b3547238a65c9f033fa49fa |
| Barrel sponge | vizstudio | 723k | 8192 | dbb98b0f68db4d5da0ddaa5986ede0d9 |
| Devils Point corals | vizstudio | 215k | 8192 | f58250d78f8b42179400f542013c472a |
| Pocillopora meandrina | thehydro.us | 148k | 2048 | 3bacf518167b46d78fef48ef9e0b7019 |
| Crystal Bay's Mushroom Bommie, Bali (whole bommie) | cheeseandjamsandwich | 3900k | 8192 | a18718caaaf0419d9c09e05bc7dca05d |
| Sental Coral Restoration Site Frame | cheeseandjamsandwich | 3229k | 4096 | 8a213b966bb6445e983de414a157aa24 |
| Coral Reef Outcrop | BenMRitt | 1165k | 4096 | 8bc72c9e4575470ea30d1313e48b730c |
| Underwater Coral Reef Photogrammetry 3D Scan | vividrealitysolutions | 3513k | 4096 | ef94bf857d2a4af5b3691d19d57baaaa |
| Rainbow Reef | noellehelder | 6949k | ? | search "Rainbow Reef" user noellehelder |
| Sea fan corals | blueyerobotics | 495k | ? | search "Sea fan corals" user blueyerobotics |
| Soft Coral | Ringga-Febrian | 2822k | ? | search "Soft Coral" user Ringga-Febrian |
| Diploastria - Coral Bommie | tribe3d | 209k | ? | search user tribe3d |
| Staghorn Coral | pixforge.id | 1945k | ? | search user pixforge.id |
| Elkhorn Coral | RubaQewar | 349k | ? | search user RubaQewar |

**Live-coloured but NC or ND** (usable at home; flagged)

- **The Hydrous** <https://sketchfab.com/thehydro.us>: 25 downloadable. Only 2 are CC-BY (Pocillopora meandrina,
  a plane wreck). 7 BY-NC, 15 BY-NC-SA, 1 BY-NC-ND. Good table Acropora hyacinthus (BY-NC-SA,
  `3b2227217de7468ea1ae67440505ce49`), Acropora gemmifera, Pocillopora eydouxi, Porites lobata, Favites,
  Goniastrea, Fungia, giant clam. 150-550k faces, textures mostly 1024-2048.
- **vizstudio** (California Academy of Sciences): Curacao pillar coral, three Acropora palmata scans (2.4-6.4M
  faces, 8K), Hydnophora, Echinophyllia, Heliopora: all BY-NC-ND.
- **l.olinger**: Caribbean transects and giant barrel sponges, BY-NC (a few CC-BY flats).
- **futuremaorereefs** <https://sketchfab.com/futuremaorereefs>: 73 colony scans from Mo'orea (Isopora palifera,
  Acropora, Porites lutea, Pocillopora damicornis), all BY-NC-SA **[verified by API; 4 thumbnails seen, some
  carry survey markers]**.
- **renataferrari**: Acropora plots with markers, CC-BY.
- **johnturnbull** (CC-BY, 7): One Tree Island reef, single colonies, a Dendronephthya soft-coral platform
  **[verified by API; thumbnails not viewed]**.
- **advanced-navigation** (CC-BY, 4): Florida Keys reef transects from an AUV **[verified by API; not viewed]**.

**Skeletons on Sketchfab** (not live): RISDNaturelab (CC-BY, 0.4-1M faces: brain, rose brain, staghorn, organ
pipe), NHMWien (BY-NC, on wooden plinths), Smithsonian's own account (CC0, same scans as section 1).

**Skip**: `CMBC` "... Reef - coral" models look modelled or generated, not scanned. `mbari` is deep sea
(Monterey), not tropical.

### 2c. Rigged and animated animals

| Model | Account | Licence | Faces | Tex | Anim | uid |
|---|---|---|---|---|---|---|
| Loggerhead Sea Turtle (47A) | DigitalLife3D | BY-NC | 12k | 4096 | 1 | c438e81e796d41d9a6ae4cc147ef8d4f |
| Hawksbill Sea Turtle (50A) | DigitalLife3D | BY-NC | 7k | 4096 | 1 | e69458ef8176402d919df421e444da86 |
| Subadult Green Sea Turtle (46A) | DigitalLife3D | BY-NC | 7k | 4096 | 1 | 79d10dc4aa45412ca40f7cf6f099230c |
| Juvenile Green Sea Turtle (72B) | DigitalLife3D | BY-NC | 27k | 8192 | 1 | c90a930f8b2a4cc8bc516742a0df01d9 |
| Flatback Sea Turtle (53A) | DigitalLife3D | **BY** | 34k | 8192 | 1 | 442372b7f02b4730882d41d959726156 |
| Caribbean Reef Shark (54A) | DigitalLife3D | BY-NC | 21k | 4096 | 1 | 210302e0e0e74c36834fb00aaa14c7c2 |
| Blacktip Shark (9A) | DigitalLife3D | BY-NC | 22k | 4096 | 1 | 3bdfcf9c47134d4b9dc9888963622be9 |
| Great Hammerhead Shark (73A) | DigitalLife3D | BY-NC | 14k | 4096 | 1 | 77d52f2b0e084fe7bcefbc86b920f080 |
| Manta Ray Swimming (84B) | DigitalLife3D | BY-NC | 17k | 8192 | 1 | 73e539c7ac5940e5aad4c58257df9725 |
| Manta Ray Feeding (84A) | DigitalLife3D | BY-NC | 17k | 8192 | 1 | 7dfe925693d24f7395ea8166c3de042c |
| Whale Shark (99A) | DigitalLife3D | BY-NC | 157k | 8192 | 1 | 8893d07e44964a8a934521e06cf51854 |
| Zebra / Epaulette / Tiger shark | DigitalLife3D | BY-NC | 90-150k | mesh only | 0 | see account |
| Crystal Jellyfish | n- | BY | 10k | 2048 | 1 | 38ac0d91213d447eb3366f615298ce8f |
| Simple Moon Jellyfish (baked animation) | n- | BY | 5k | 2048 | 1 | 3d911c511f2744ec9bfb99d46d2d6e14 |
| Simple Spotted Jellyfish (baked animation) | n- | BY | 10k | 2048 | 1 | d5006697ad3c4bc1ac814110cde19af2 |
| Crown Jellyfish (Rhizostomeae) | n- | BY | 29k | 2048 | 1 | 8dead434ed4e4211a76585dd2280744d |
| Flower Hat Jellyfish | n- | BY | 15k | 2048 | 1 | 412cb3ad7b51430aa479b5bbae372fdc |
| Blue tang Paracanthurus hepatus | ernielo18 | BY-NC | 12k | 2048 | 1 | ef814548c85c4c0e962dc326abcbeca0 |
| Clownfish | ernielo18 | BY-NC | 5k | 2048 | 1 | fd393e0b695842629bc8e861d6499c09 |
| Sailfin tang Zebrasoma desjardinii | ernielo18 | BY-NC | 4k | 2048 | 1 | 61ead32801064cf583711dbfcf88af88 |
| French Angelfish (static) | denvr_3d | BY | 1500k | ? | 0 | search user denvr_3d |
| Parrot Fish Curacao (static) | denvr_3d | BY | 50k | ? | 0 | search user denvr_3d |
| Trumpet Fish (static) | denvr_3d | BY | 1117k | ? | 0 | search user denvr_3d |
| Scrawled filefish (static) | Paddlefish_MSM | BY | 26k | 2048 | 0 | 5616d14461154c53a0f106a2144900bc |
| Longnose hawkfish (static) | Paddlefish_MSM | BY | 31k | ? | 0 | search user Paddlefish_MSM |
| Hawksbill Sea Turtle (museum scan, static) | aucklandmuseum | BY | 220k | 8192 | 0 | b7294b6b1ad64cc6b624f1185be8523e |

Digital Life (<https://digitallife3d.org>, UMass) says its models are open for non-profit scientific,
educational and artistic use and are distributed only through Sketchfab **[read]**. Whether the Sketchfab glTF
export keeps each rig and animation in a form Unreal imports cleanly is **[unchecked]**.

Artist-made reef fish under free licences on Sketchfab are mostly cartoonish or low-poly; I looked at about 300
thumbnails **[verified]** and found nothing photoreal beyond the rows above. The `ernielo18` tang and clownfish
are clean hand-made models that read as real at school distance, not scans. Searches by scientific name
(Zebrasoma, Acanthurus, Amphiprion, Chaetodon, Pomacanthus, Zanclus, Balistoides, Rhinecanthus, Chromis,
Dascyllus, Centropyge, Pseudanthias) found no scans. Museum fish scans (`MTSUichthyology`, 114 CC-BY;
`OSU.Multimedia`) are preserved specimens, brown and colourless. So for tangs, clownfish, butterflyfish,
damselfish, anthias, triggerfish and Moorish idol there is **no free photoreal scan**; the options are the
hand-made ones above, retexturing an ffishAsia body, or a paid pack (section 3).

## 3. Fab (Epic)

- **Megascans is free again [read]**: Quixel announced on 5 Nov 2026 that the whole Megascans library is free on
  Fab, listings updated by 12 Nov (CG Channel, Digital Production, 80.lv). The listings show two tiers, Personal
  and Professional, both at 0.00 **[verified]**.
- **Search without login [verified]**: `GET https://www.fab.com/i/listings/search?q=coral&is_free=1` returns JSON
  (title, seller, licences, formats, category, thumbnails), 24 per page, follow `next`.
- **Download without login [verified]** for free listings, three calls:
  1. `GET https://www.fab.com/i/listings/<listing-uid>` (title, licences).
  2. `GET https://www.fab.com/i/listings/<listing-uid>/asset-formats` (every file: name, size, file uid).
  3. `GET https://www.fab.com/i/listings/<listing-uid>/asset-formats/<format-code>/files/<file-uid>/download-info`
     returns `downloadUrl` on `content-download-emp.distro.on.epicgames.com` or
     `emp-fastly-stitched.epicgamescdn.com` with a `cf_token`, valid about 5 minutes.
  A ranged GET on that URL returned 206 and the zip's first bytes. Tested on a Megascans model, a CC-BY listing
  and two free third-party listings: all 200. A paid listing returns 403 "Must be logged in to download a paid
  listing". A browser-like user agent and `Accept: application/json` were sent.
- **Caveat**: these are Fab's internal web endpoints, not a published API; they may change or start asking for a
  login. Fab's terms expect an Epic account to acquire a listing, so for a clean licence the owner could sign in
  once and add the items to the library; the files are the same.
- **Formats** for a Megascans 3D asset (example "Thai Beach Coral", listing `4e8b8102-4185-4f61-bd9c-dfef033070e6`)
  **[verified]**: FBX zips at raw/high/mid/low (3.6-138 MB), GLB and USDZ at each tier (low GLB 4 MB, raw GLB
  87 MB), glTF zips, a "ue" zip per tier, ZBrush source, EXR textures. Maps: base colour, normal, roughness,
  AO, cavity, displacement.
- **Relevant Megascans, all free [verified by search; 44 thumbnails viewed]**:
  - **Coral Stone** (7): porous reef-rock boulders, grey-white. The best base "live rock" found anywhere.
  - **Thai Beach Coral** (10 single pieces) and **Thai Beach Corals Pack** (2): dead coral heads and branch
    fragments, several overgrown with green algae. Good reef framework and rubble.
  - Coast African Coral Set 01 and 02, Coast Japanese Coral Porous Stone: small dead coral pieces.
  - Thai Beach Rocks and pack, Beach Rock Formation / Shelf; Coast African Seashell Set, Japanese shells.
  - **Starfish** (3): orange knobbly sea star, a true scan with life colour.
  - Materials: Coral Beach Sand (4), Beach Coral, Broken Shells Ground, Scattered Seashells, Shell Pile.
  - **Seaweed**: about 100 atlas listings (brown and red algae fronds on cards), useful as macroalgae.
  - These are **dead beach coral and rubble**, not live colonies: right for rock, seabed and rubble zones.
  - Find them with `q=coral`, `q=seaweed`, `q=starfish`, `q=shell` plus `is_free=1`, keeping
    `user.sellerName == "Quixel Megascans"`. Fab's text search is loose; filter by title.
- **Other free Fab listings [verified they download; thumbnails viewed]**: none worth using.
  "Free Sample Fish 3D Model - MEA AQUA" (`eec75faa-2938-41fc-b6a3-21f9944a38e8`) is a photoreal trevally but
  has "Sample" written across the texture. "Free Sea Animals" by Vuena and "Coral Reef" by libblekibble are
  cartoon. "Coral Collection - 6 Reef Models" by SEJUSTUDIO is modelled, UE format only.
- **Paid, for reference [read]**: "Ocean Fish Pack" by TricksUp (50 animated species, about 20 GBP),
  "Underwater Ocean Environment: Coral Reef, Shipwreck & Fish". Paid or UE-format items need the Epic login;
  `github.com/Fobal/fab-downloader` (GPL-3, CLI `fabdl`) claims to fetch owned Fab items without the launcher
  after one browser sign-in **[read]**.

## 4. Poly Haven (CC0, direct, already used)

**[verified]** `https://api.polyhaven.com/assets?t=models|textures`, `/files/<id>`, `/info/<id>`; files on
`dl.polyhaven.org`, glTF/FBX/USD/blend at 1k-8k.

- Models not yet used: `coast_rocks_02`, `coast_rocks_05` (1.45M faces, 8K, has LODs, tagged reef and seaweed),
  `coast_land_rocks_02/03/04`, `sand_rocks_small_01`, `coastal_cliff_01/02/04`, `lambis_shell`.
- Textures: `coral_gravel`, `coral_ground_02`, `coral_mud_01`, `coast_sand_02..05`, `coast_sand_rocks_02`,
  `shell_floor_01`, `low_tide_rocks`, `seaside_rock`, `aerial_beach_01..03`.
- No corals, no fish.

## 5. Open science data

- **Zenodo 7487349 [verified]** <https://zenodo.org/records/7487349>, CC-BY 4.0: "Three-dimensional species
  distribution modeling ... Caribbean reefs". 48 zips (250 MB to 1 GB), one per 0.25 m2 quadrat. Each holds
  `<id>_mesh.ply` (about 9 MB) and `<id>_mesh.jpg` (about 3 MB texture) plus a LAS cloud, DEM and large text
  files. File list from `https://zenodo.org/api/records/7487349`; files at
  `https://zenodo.org/api/records/7487349/files/<name>/content`, ranged GET works (I read one zip's directory
  from its last 64 KB). A script can pull just the two mesh members by byte range instead of the whole zip.
  Texture quality and whether the PLY carries UVs for the JPG are **[unchecked]**.
- **USGS Honoli'i, Hawai'i 3D reconstructions [verified it exists, contents unchecked]**, DOI 10.5066/P13GFBFS,
  <https://www.sciencebase.gov/catalog/item/6aea10a71ba49b388a9caa93>: three zips of 20.5, 33.6 and 33.6 GB
  (spur and groove, shelf, boulders). ScienceBase timed out when I asked for the metadata, so the formats
  inside are unknown. Too big to try blind.
- **Other USGS releases [read]** (Looe Key, Big Pine Ledge, Eastern Dry Rocks, SQUID-5): point clouds, DEMs and
  orthomosaics, not textured meshes.
- **Hugging Face `wildflow/soneva-corals` [verified by API]**, CC-BY 4.0, not gated: Maldives reef plots,
  2025-26. 22,422 raw photos, COLMAP data, point clouds and Gaussian splats (138 `.ply`), orthomosaics. No
  meshes. Useful only if we render splats or run our own photogrammetry.
- **NOAA [read]**: only a technical memo on large-area imaging; no mesh release found.
- **Seanoe 99108 [verified page]**: textured OBJ scenes, but deep-sea (Ifremer), not tropical.
- **St Andrews Lizard Island colony meshes [read]**: PLY, embargoed until 2030.

## 6. Checked and not useful

- **ambientCG [verified]**: no coral, reef or seabed assets and no relevant 3D models; sand and rock materials
  only (CC0, direct).
- **MorphoSource [verified API, read terms]**: `https://www.morphosource.org/api/media?q=coral` works without a
  key, but the coral media are CT scans of skeletons (no colour texture), marked non-commercial, and downloads
  need an account plus a per-item use agreement.
- **NIH 3D [read]**: biomedical; fish entries are zebrafish lab moulds in STL. No reef material found. My guess
  at its search API returned 404 **[verified]**.
- **BlenderKit [verified search]**: nothing realistic for coral (11 free hits, stylised or unrelated); download
  needs an account key and Blender.
- **GitHub, itch.io, OpenGameArt [read, one search]**: nothing photoreal. OpenGameArt has a generic CC0 animated
  fish from 2015. No GitHub or itch.io reef fish pack surfaced.
- **Smithsonian fishes** (see section 1): 4 dried specimens.

## 7. Paid, if the free route leaves gaps [read, not tested]

- Fab: "Ocean Fish Pack" by TricksUp, 50 animated species, about 20 GBP Personal tier (price **[verified]**
  from the listing API); MEA AQUA sells the realistic fish its free sample comes from.
- CGTrader "Global Reef Fish 24" (24 realistic animated fish, about 99 USD); TurboSquid ocellaris clownfish
  (about 30 USD). Both need an account and a manual purchase.

## 8. Not checked

- A real Sketchfab download with a real token; whether free accounts have a daily cap; whether the glTF export
  of the Digital Life and `n-` models keeps rig and animation in a form Unreal imports.
- Smithsonian licence for each of the 259 packages (one checked: CC0).
- Contents of the USGS Honoli'i zips; UVs in the Zenodo PLY meshes.
- Sketchfab accounts found late and not viewed: `johnturnbull`, `advanced-navigation`, `TritoniaScientific`.
- Polycam, CGTrader and TurboSquid free sections, Blend Swap, Thingiverse/Printables (untextured STL).
- Whether Fab's no-login download keeps working, and the exact Fab Standard licence wording.

## Notes for whoever scripts this

- Sketchfab: `curl -H "Authorization: Token $TOKEN" https://api.sketchfab.com/v3/models/<uid>/download`, then
  fetch the returned `gltf.url` (or `glb.url` if present) within 5 minutes.
- Scans are 0.2-2M faces with 4K-8K textures and baked underwater light. Plan a decimate (or Nanite), a colour
  correction to remove the blue-green cast, and cutting away the surrounding seabed where only the colony is
  wanted.
- Smithsonian `*_std.glb` files are not Draco-compressed; the web derivatives are.
- Fish scans are single static meshes: drive them with a vertex-shader swim rather than a skeleton.
- Keep a SOURCES file with author, licence and URL for every CC-BY and NC item.
