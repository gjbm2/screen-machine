# THE UNREAL SCENE SCRIPT, THE ASSETS AND THE TOOLS. Read only: nothing was run, compiled or changed. Paths are under /home/gjbm2/dev/screen-machine/aquarium.

WHERE THE EIGHT STAND: none has a script in unreal/Python. Kelp and home-reef have an export function; I saw no exported meshes in the workspace for them, cichlid, goldfish or penguins (did not list planted, deep-sea, terrarium). The tank shell that five of them need has never drawn a picture in Unreal (handover/tank-shell.md).

THE WAY FROM 'WORLD RUNS' TO 'LIVE', with the parts below made. A scene writes:
(1) mesh recipes, plus one list saying which map and material each mesh wears;
(2) aq_<view>.py: its look numbers, dress(st, screen) for set and lights, and only the materials nobody else has;
(3) scene JSON rows with full mesh paths and true wpo_cm;
(4) a still made from its own world, not hand-made poses;
(5) live(), then a record in exhibits/<view>.yaml; the lead publishes with --only.
About 100 to 250 lines of script, plus shapes and special shaders.

WHAT EACH WOULD OTHERWISE WRITE AGAIN. My arithmetic from the size of the big tank's files, not a count: scene script about 330 lines; exporter about 210 an animal; material about 33 an animal; shader check 130 to 235 a scene; import rows about 60.
- kelp about 2,500 (6 fish, a shark, a seal)
- home-reef about 1,200 (its clownfish exporter is written)
- planted about 1,100
- terrarium about 900
- goldfish about 860
- deep-sea about 800
- cichlid about 780
- penguins about 770
Together about 9,000 lines, most of it copies.

24 Dec, about 11:00. One reader's side-by-side comparison of every scene's code. Line numbers move: the builders are editing. Where `docs/AQUARIUM_PLATFORM.md` differs, that rules.


## One base scene script: the scene's names and folders, its spec file, shader text, graph helpers, import with checks, opening and saving its own level, one still or clip, the live step, entering and leaving
**make one**, medium. The same 320 to 370 lines exist three to four times and eight more scenes are about to copy them. still() alone is 45 to 50 lines each time; the copies differ in names, warm-up, percent, cvars, frames and cost, which are arguments. Two scenes rewriting shared globals in one Unreal session is also a real hazard: a run that dies before leave() leaves the next caller in the wrong folder unless the modules are reloaded.

Written in:
- reef, `unreal/Python/aq_level.py:54 (build), aq_render.py:13-65, aq_materials.py:32-116`: The original. Fixed names Reef and Seq_Reef. Numbers compiled in with %.6g. Its graph class reads MPC_Aquarium. The render also plays recorded animals.
- big-tank, `unreal/Python/aq_bigtank.py:29, 42-201, 201-228, 602-708, 711-825`: The fullest. Points the shared globals aq_lib.MAT, aq_level.MAT and aq_import.TEX at its own folder on import and puts them back in leave(). Checks that UV sets and vertex colours survived the import, stops textures streaming, checks movement limits in live(), makes clips and a cost profile. leave() always opens the reef's level.
- jellies, `unreal/Python/aq_jellies.py:27, 63-190, 281-387`: Same globals trick. Look numbers are parameters in its own collection, not compiled in. LODs, texture address modes and bounds in bring(). A separate still level and no live(). leave() opens the reef only if the reef was open before. The still runs at 100 per cent with 16-bit colour.
- tank shell, `unreal/Python/aq_tank_shell.py:58-108, 202-216, 270-363`: Swaps aq_lib.MAT only while a material is being made (77-88), the cleanest way round the global. Its own instanced() takes three scale numbers and a material. Its still adds Lumen settings for a tank's size.

**Start from:** aq_bigtank.py: bring 109, kept 88, stay 156, code 188, Tank 201, live 711, still 776. From aq_tank_shell.py: the graph's own-folder trick (77-88) and instanced (202). From aq_jellies.py: collection (132), address modes and LODs in bring (68). From aq_materials.py: Aq.was, clock and raw_from (68-116). live() and bring() become loops over the spec's rows in place of one block an animal.

**Interface:** S = aq_scene.Scene('Cichlid', numbers=..., screens=...). DATA: folder /Game/Aquarium/<Name>, spec file(s) under <workspace>/assets/<view>/, collection values, quality numbers.
S.bring(only=()), S.graph(name, **props) with place, raw, own(i), pair(i), axis, was, clock and outputs({pin: property}), S.code(*files), S.collection(vectors, scalars), S.level(screen, dress, animals=None), S.live(need), S.still(out, w, h, warmup, percent, cvars, frames, fps, cost), S.enter(), S.leave().
CODE from the scene: dress(st, screen) and its own material functions. A tank view's dress starts with aq_tank_shell.shell(rec, tv, st) for each TV. The module exposes bring, materials, level, still, live and leave, which scene_still already calls. One rule for leave(): the reef's level.

**Risk and check:** Little for live scenes if big-tank and jellies stay as they are until the new scenes have used it. If big-tank moves over: a changed default (percent 60, warm-up 60) or a texture that streams again. Check: unreal_dry.py on the module with --nodes, then the same still before and after, compared pixel by pixel.

For: kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins, tank shell, big-tank and jellies later, if ever. Home proposed: aquarium/unreal/Python/aq_scene.py (new). It imports aq_lib, aq_level and aq_import and does not edit them; the reef stays on its own scripts. One small ask of the lead: aq_import.run(sc, tex=...) so textures need no global.

## The still driver and the session's file list
**already one**, small. One driver is right, but it has a gap that would hit every new scene. A view importing aq_tank_shell or aq_scene gets whatever copy is in the project, or the old one already loaded. tank_shell_squash.hlsl is also missing unless the caller remembers to name it. This must be fixed before the first job. The header says it has only been tried without the session so far.

Written in:
- all (common), `tools/scene_still.py:39 (own_files), 75-78`: Works for any aq_<view> module, but copies only that ONE module and the named shaders, and reloads only that module.
- big-tank, `tools/bigtank_still.py:38-42, 107-108`: Adds --only, --pose, --cost, and reads wpo_cm from the scene file for live().
- jellies, `tools/jellies_still.py:37-75`: Reads the world's own message back into the still, writes the points texture, checks 16-bit pictures.
- reef, `tools/unreal_server.py:106-132`: session() reloads a fixed list of nine reef modules and always loads the reef's scene.json. aq_tank_shell is not in the list.

**Start from:** tools/scene_still.py:main. Take asked() (movement limits from the scene file) and --cost from bigtank_still.py.

**Interface:** As now, plus: own_files() also takes every aq_*.py the module imports, except the reef's own files, and reloads them in order before the module; --shaders gains tank_shell*.hlsl by itself when aq_tank_shell is imported; live's need defaults to the species rows of scene/<view>.json. Extra steps go through --call.

**Risk and check:** Copying a shared module that somebody is halfway through editing. Check: run unreal_dry.py on the module right before the job, and print the files copied.

For: kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins, tank shell. Home proposed: aquarium/tools/scene_still.py

## The tank shell inside Unreal
**already one**, small. Five scenes stand on it, and it is only checked offline: lamp strengths are worked out, not seen, and the mirror and haze have never drawn. Until jobs 1 to 7 of handover/wip/tank-shell/build.md section 6 have run, cichlid, goldfish, planted, home-reef and terrarium cannot make a meaningful still.
A fault waiting in the views: squash() moves a point towards the glass by 0.265 of its depth, up to 16 cm in a 60 cm tank and 25 cm in a 95 cm one. The renderer clamps to the material's limit. scene/home-reef.json gives wpo_cm 3 for the clownfish and 2 for the seahorse, which counts only the body's own movement.

Written in:
- tank shell, `unreal/Python/aq_tank_shell.py:123-257 (materials, squash 183, shell 219); tools/tank_shell_export.py:194-220`: The only one. big-tank has its own room, surface, lamps and shafts (aq_bigtank.py:419-478) because it is a different container.

**Start from:** aq_tank_shell.py:shell and squash, unchanged

**Interface:** As documented: shell(rec, tv, st), squash(g, rec, moved). Add one number to the record, squash_cm = 100 * depth * (1 - 1/1.36), which aq_scene.live() adds to every species' limit.

**Risk and check:** Wrong lamp strength makes all five wrong alike. Check: job 7's still beside the tracer's picture at the same second, before any view builds on it.

For: cichlid, goldfish, planted, home-reef, terrarium. Home proposed: aquarium/unreal/Python/aq_tank_shell.py

## Import rows: from 'meshes and maps written' to what the importer, the materials and live() read
**make one**, small. aq_import.run (unreal/Python/aq_import.py:71) is already one importer for all. What is missing is the writer of its rows; two of the eight have already written two different files that it cannot read. Names already disagree too: home-reef exports SM_HomeReef_AnemoneFootA and B, while its scene row asks for SM_HomeReef_AnemoneFoot, and the plug-in finds variants only as <mesh>_v1.

Written in:
- big-tank, `tools/bigtank_export.py:370-448, bigtank_export_shark.py:192, _jack.py:155, _fusilier.py:164-229, _grouper.py, _turtle.py`: Six hand-written spec() functions giving one form: textures {file, kind, stamp}, meshes {folder, file, stamp, nanite}, kinds {metres, wpo_cm, material, looks, poses}. through() is copied four times.
- home-reef, `tools/home_reef_shapes.py:474-571`: Writes good meshes (vertex data described, winding checked) and home-reef-shapes.json, but no stamp, kind, folder or nanite, so aq_import.run cannot read it. Maps end in _BC, _N, _ORM, _H.
- kelp, `tools/kelp_plant.py:667-755`: Another JSON form, also without those rows. Maps end in _C, _T, _N. LODs are separate _L0, _L1, _L2 meshes.
- reef, `tools/unreal_run.py:279-382 (prepare)`: Builds the same rows from reef.json, tied to corals and scans.

**Start from:** bigtank_export_fusilier.py:spec for the form; home_reef_shapes.py:report (inside export) for checking each mesh and describing its vertex data; unreal_run.stamp and placed.

**Interface:** write_spec(view, meshes={name: dict(material=, lods=[], nanite=, uv_sets=, wpo_cm=, looks={v: {...}})}, maps={texture name: (file, kind)}, numbers={}, poses={}) -> assets/<view>/<view>.json. File, stamp and folder are filled in. It refuses a mesh whose check() fails, a species row in scene/<view>.json with no such mesh, or a mesh path that is not /Game/Aquarium/<View>/... poses are optional.

**Risk and check:** None for live scenes: they keep their files. Check: unreal_dry.py bring() lists what would be imported; compare it with the scene file's species rows.

For: kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins. Home proposed: aquarium/tools/scene_glb.py (it already has glb, smooth, read and check)

## Making a small fish: outline and fins to mesh, eyes, scales and three maps
**already one**, small. This generator already makes what the kelp's six fish, the cichlids, tangs, mandarins, tetras, discus and lanternfish need. handover/cichlid.md names it and home-reef has proved it from outside. Without saying so, each view will copy the big tank's 210-line exporter. The only change needed is that mesh() keeps the vertex data home-reef had to rebuild.

Written in:
- reef, `tools/assets_fish_shape.py:26-60 (Fin, Paired, Shape), 421 (parts); assets_surface.py:65-163 (pack, bake, mesh); assets_fish_cast.py:720 (CAST); assets_fish.py:26 (build)`: A species is an outline, fins, a paint function and an iris. Sixteen recipes in 725 lines, about 45 a species. One packed atlas: colour, normal, ORM.
- home-reef, `tools/home_reef_clownfish.py:50-130`: Uses the reef's generator with its own recipe. Repeats assets_surface.mesh by hand so each vertex also knows its place on the spine, its part, its ray and its side.
- big-tank, `tools/bigtank_export_fusilier.py:62-229, _jack.py:55-180, _shark.py:62-190, _grouper.py:46-200`: Own shape modules and a sheet of three bands (flanks, belly, back) at 1024 to 4096, for animals seen at a hand's breadth on a 4K picture. More faithful, about 210 lines an animal plus shape and skin modules.
- cichlid, `tools/cichlid_draw.py:46-128 (fish_mesh)`: Grey only, for judging movement. Not a mesh for Unreal.

**Start from:** assets_fish.py:build, with the extra vertex data of home_reef_clownfish.py:_build

**Interface:** build(name, recipe, out, size=2048, spine=True). recipe() returns (Shape, colour(part, flank), iris): the scene's data and its paint code. spine=True adds UV1 (place along the spine, part), UV2 (a side fin's ray, how far out) and UV3 (side, half thickness), and writes three PNGs.

**Risk and check:** At 10 to 15 cm from the glass an atlas of 1024 to 2048 may look soft beside the big tank's fish. Check: one cichlid at the glass in Unreal at 4K beside its photograph. If it fails, raise size and detail for that kind before writing an exporter.

For: kelp, home-reef, cichlid, planted, deep-sea, terrarium, reef (already). Home proposed: aquarium/tools/assets_fish_shape.py and assets_surface.py as they are; build() takes a recipe and an output folder

## One fish material: the swim.py stroke, the fish's side fins, one skin, looks as instances
**make one**, medium. All new views swim by swim.py, so one shader can draw all of their fish. The reef's move shader cannot: it reads k as spine curvature, which home-reef uses for its fins. The big tank's shark stroke is the right rule and is already checked against Python. But the record's meanings have drifted between views before any shader exists; settle them once, now, or each view needs its own shader. One material with instances also costs far less build time in the single shared Unreal session than one an animal.

Written in:
- reef, `unreal/Python/aq_materials.py:157 (fish); Shaders/fish_move.hlsl, fish_skin.hlsl`: One material for every reef fish, with Wave, Fin, Crest and Sheen as instance vectors. The spine bends by curvature at three places (k1 to k3), the reef's older movement model. The skin reads the reef's water, sky and sun.
- big-tank, `aq_bigtank.py:260 (shark), 291 (jack), 323 (fusilier and sardine); Shaders/bigtank_shark_move.hlsl`: One master material an animal. Its stroke is the angle rule atan(slope) + bend * (s - pivot), which is the same rule as the shared swimming module (service/world/swim.py:181, 409). Envelope and pivot are compiled in. Skins are long and specific (125 to 183 lines).
- home-reef, `service/world/home_reef.py:1318-1365 (records)`: No shader yet, but its wire meanings are fixed: k is left row, right row and flare; bend is divided by 1.5 and amp by 1.4; two extra numbers for tilt and lean.
- kelp, `service/world/kelp.py:765-781 (message)`: No shader yet. bend is divided by 1.3, amp is sent as it is, k comes from the bodies' state, and control_list (105) sends no extra.

**Start from:** Movement: Shaders/bigtank_shark_move.hlsl, with @BT_SK_A0@ to A2, PIVOT and BEND turned into material vectors, plus the side-fin fan of home_reef_clownfish.py:Fish.posed. It puts out the slice's turn as fish_move.hlsl does. Skin: fish_skin.hlsl unchanged. Graph: aq_materials.py:fish.

**Interface:** S.fish('M_CichlidFish', rows, water='tank' or 'reef', squash=rec or None). Each row is DATA: mesh, three maps, Env (a0, a1, a2, wave), Body (pivot, bend scale), Fin (root, spread, reach), Sheen, looks. fish_skin's few calls (water_path, tint, veil, sky, sun, to_sun, hash, lum3) come from a small include: the reef's aq.hlsl, or a tank version with no water loss, because the shell adds the water after.
Wire: phase, amp, bend/1.5, pect, pamp; k = left row, right row, flare; anything else (bars dark, fins up, mouth) in the extra floats, which the plug-in already gives as pairs from float 18 on (SMSchool.cpp:24, 153).

**Risk and check:** Neither live scene moves over: the reef's fish and the big tank's keep their shaders and their look. For the new ones: a fish that swims well in grey and wrongly in Unreal. Check: the shader compiled as C++ beside swim.Spine in millimetres, as bigtank_shark_check.move does, then a clip from the world's own records.

For: kelp, home-reef, cichlid, planted, deep-sea (lanternfish), terrarium (tetras). Home proposed: unreal/Python/aq_scene.py: S.fish(...), with a new Shaders/fish_line_move.hlsl; fish_skin.hlsl shared

## The mesh-and-skin tool for large animals seen close: body in three bands on one sheet, fins, relief to normal and surface maps, movement limit
**make one**, medium. The leopard shark, seal, penguin and anglerfish are large, near and the point of their scenes, so they deserve sheets like these. bands, sheet_uv, sheet, outward, maps and reach are the same code four times. It serves fewer scenes than the small-fish generator, so it can wait until the first of those four reaches its mesh.

Written in:
- big-tank shark, `tools/bigtank_export_shark.py:62-190`: Finds fins and eyes itself when winding faces. Adds scars and wear.
- big-tank jack, `tools/bigtank_export_jack.py:55-150`: The same bands, sheet and sheet_uv; the shape's own hint says which way a face looks.
- big-tank fusilier, sardine, `tools/bigtank_export_fusilier.py:62-161; bigtank_export_sardine.py (23 lines)`: Driven by module globals. The sardine only sets them and calls run(): proof that one exporter with a recipe serves another animal.
- big-tank grouper, `tools/bigtank_export_grouper.py:46-130`: Adds a third UV set for each side fin and the jaw in the colour's alpha.
- big-tank manta, turtle, `tools/bigtank_export.py:86-142; bigtank_export_turtle.py:98-150`: Different unwraps: belly and back; four quarters. They stay their own.

**Start from:** bigtank_export_fusilier.py, with its globals made into a recipe object. From the grouper: the third UV set and the jaw. From the shark: wear.

**Interface:** Animal(name, shape, skin, kinds, sheet=2048, rows=, round=, looks={}, extra_uv=None, pose=function that moves the rest points). Methods: mesh(), maps(), reach() -> wpo_cm, rows() -> for write_spec. CODE from the scene: shape(kind, rows, round, look) giving points, faces, flat, skin, colours, hint; skin.maps(look, px).

**Risk and check:** Moving the big tank's animals onto it could shift a texel or flip a face. Leave their files alone; they are being edited now. If one ever moves: the .glb and PNG files must come out byte for byte the same.

For: kelp (leopard shark, seal), penguins, deep-sea (anglerfish), terrarium (boa, turtle body), goldfish (body). Home proposed: aquarium/tools/scene_animal.py (new), on top of scene_glb.py

## A still or clip in Unreal with the world's own animals in it
**make one**, medium. The owner judges movement by moving clips. Today only the reef can film moving animals in Unreal without going live, and live is off for builders. Hand-made poses also cost each exporter about 40 lines and prove nothing about the world's records reaching the shader.

Written in:
- reef, `tools/unreal_run.py:385 (record_fish); unreal/Python/aq_fish.py:16-101 (Play)`: Steps the reef's World and writes swim.json and swim.bin; Play moves one component an animal during the render. Tied to the reef's World, ROOT/Fish and the reef's surge.
- big-tank, `unreal/Python/aq_bigtank.py:551-581 (posed)`: Hand-made poses written by each exporter, one branch an animal. The animals stand still in a clip.
- jellies, `tools/jellies_still.py:37-56 (moment)`: Takes one real message of the world and places the animals from it. One moment, no movement.
- home-reef, kelp, `none`: Only grey films so far.

**Start from:** unreal_run.py:record_fish and aq_fish.py:Play. From jellies_still.moment: reading any world's own message.

**Interface:** record(view, frames, start, seed, night) gets World and Cast from exhibits/<view>.yaml, steps it, and writes each record with its extras and full mesh path. Play(folder) spawns from those paths. S.still(..., play=True). No code from a scene. Points textures (jellies, anemone fingers, siphonophores) stay the scene's own step.

**Risk and check:** The reef's own clips change. Check: record the reef with the same seed before and after; swim.bin must be identical while no species has extras.

For: kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins, reef, big-tank. Home proposed: tools/unreal_run.py (record) and unreal/Python/aq_fish.py (Play); both are the lead's files, so by agreement

## Compiling every shader a scene's materials make, offline
**make one**, small. A shader that fails costs minutes of the one shared Unreal session. The reef's way needs no tables, and unreal_dry already runs any scene's materials() and keeps every Custom node, so joining them gives each new scene the check for nothing. Otherwise each writes 130 to 235 lines.

Written in:
- reef, `tools/shader_check.py:58-128`: Runs the real material functions on a counting graph and compiles each Custom node with dxc. No tables. Tied to aq_materials.Aq.
- big-tank, `tools/bigtank_move_check.py:143-191; shark 247; turtle 195-238; grouper 26, 124; jack 78; fusilier 19`: Hand-kept tables of every node's inputs, one an animal, compiled by copies of compile_all.
- tank shell, `tools/tank_shell_check.py:34-98`: Its own table and compile_all; adds engine names for depth and scene colour.
- jellies, `tools/jellies_shader_check.py:108, 408`: Its own table and compile_all; adds points textures.
- all (common), `tools/unreal_dry.py:87-267`: Checks wiring against a stand-in Unreal and can compare nodes with those tables. Does not compile.

**Start from:** shader_check.py:compile_node and its width rules, run on the nodes that unreal_dry.py records

**Interface:** $DRY aq_kelp 'materials()' --compile. No table and no code from the scene. Prints material, node, compiles or the compiler's error.

**Risk and check:** A node type whose width is not known gives a false alarm. Check: run it on aq_bigtank, aq_jellies and aq_tank_shell, whose nodes are known to compile.

For: kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins, tank shell. Home proposed: aquarium/tools/unreal_dry.py: a --compile switch

## The move shader beside the Python movement, point by point
**make one**, small. Only the harness is general: SHIM, fill in the tokens, compile, call. The poses and what counts as close stay each animal's. Views that use the shared fish material need no check of their own, only its one check.

Written in:
- big-tank, `tools/bigtank_move_check.py:28-141 (SHIM, library, move)`: HLSL compiled as C++ and called with the manta's poses; millimetres and degrees.
- big-tank turtle, grouper, shark, `bigtank_turtle_check.py:27-190; bigtank_grouper_check.py:34-122; bigtank_shark_check.py:33-245`: Same method, own copies of filled and library, own poses.
- tank shell, `tools/tank_shell_check.py:99-230`: Checks water, light and squash, not an animal.
- jellies, `tools/jellies_shader_check.py:32-405`: A larger shim with textures, for sheets and points.

**Start from:** bigtank_move_check.py:SHIM and library; the texture stand-ins of jellies_shader_check.py

**Interface:** f = compiled(text, inputs, outputs, textures={}) gives a callable on numpy arrays; far(f(...), python points) gives millimetres and degrees. CODE from the scene: its poses.

**Risk and check:** None for live scenes; existing checks stay. Check: the manta's figures come out the same through it.

For: penguins, goldfish, terrarium, deep-sea, kelp (fronds), home-reef (anemone, seahorse). Home proposed: aquarium/tools/shader_run.py (new, small)

## Drawing in grey, and the sheets that lay our frames beside the film's
**make one**, small. The drawing is already one. The sheet is not, and every later stage needs it again: the still beside the photograph, the Unreal clip beside the film. Small, and it saves a little in each scene rather than much in one. Nobody should go back and rewrite finished motion tools for it.

Written in:
- all (common), `tools/scene_film.py:185-280 (frame, picture, Film, film, kept)`: The rasteriser and film writer. Has no way to fetch film frames, label, lay out or compare.
- big-tank, `tools/bigtank_film.py:30-277`: The older copy scene_film was made from.
- cichlid, `tools/cichlid_draw.py:241-360 (_font, grid, film, compare)`: The cleanest set: frames of the film at a time, step and crop, laid out like ours.
- tank shell, `tools/tank_shell_motion.py:688-780 (label, stack, grab, cut, sheet)`: Rows of film over ours, with close-ups of parts. Own ray tracer, which stays its own.
- planted, goldfish, home-reef, penguins, terrarium, deep-sea, kelp, `planted_motion.py:1225-1300; goldfish_motion.py:1197-1260; home_reef_film.py:405-475 and home_reef_motion.py:815; penguins_motion.py:960-1016; terrarium_motion_film.py:328-345; deep_sea_motion.py:1298-1356; kelp_motion.py:833; kelp_look.py:421-455`: The same font, label, grid, film grab and compare again, 40 to 100 lines each. home-reef has them twice. Layouts differ; the operations do not.

**Start from:** cichlid_draw.py:film, grid and compare; from tank_shell_motion.py: grab with several frames in one ffmpeg call, and cut

**Interface:** grab(file, start, step, n, crop=None, width=640), grid(pictures, labels, cols, title), beside(film pictures, our pictures, path), card(view, n, stage, clip, sheet), which shrinks to the review limits and leaves card.json alone (from deep_sea_motion.py:1460).

**Risk and check:** None for live scenes. Check: cichlid's own sheet made both ways.

For: kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins. Home proposed: aquarium/tools/scene_film.py

## The importer, the stage and camera helpers, the job queue, the dry run, publishing, exhibit records
**already one**, small. They serve a new scene as they are. imported.json is one file for all, but its keys are full asset paths and only one job runs at a time, so it is not a blocker. A new view adds one record file; publish and the switch read it.

Written in:
- all (common), `unreal/Python/aq_import.py:13-80; aq_level.py:17-51, 116-140; tools/unreal_jobs.py; tools/unreal_dry.py; tools/publish.py:28-60; exhibits/big-tank.yaml`: One of each, used by big-tank and the shell; jellies uses Stage and camera but its own post, since it wants no Lumen.

**Start from:** as they are

**Interface:** Unchanged. Two small asks of the lead: aq_import.run(sc, tex=folder), and Stage.instanced taking three scale numbers and a material, so that aq_tank_shell.py:202 can go.

**Risk and check:** Both asks touch files the live reef uses. Defaults must leave the reef's calls as they are; check with the dry run of the reef's level.

For: all. Home proposed: where they are

## Grey layout sketches of each view (which rock stands where, shares of the picture)
**leave apart**, small. Their stage is over. The windows come from one place already, and the layouts are the scenes. Merging them now would cost work and save none.

Written in:
- kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins, reef, `tools/*_sketch.py, 126 to 522 lines each`: Each draws its own solids and container by its own means; the eight new ones take their windows from panes.py.

**Start from:** none

**Interface:** none

**Risk and check:** The layout numbers inside them get copied again into the Unreal script. Each view should read its set from scene/<view>.json.

For: . Home proposed: where they are

## Looks general and is not
- big-tank: aq_bigtank.py:419-478 and 481-501 (ground, water, surface, lamp, shafts, motes; the CARDS, BALLS and PLATES look checks). It is a room of water with its own lamps, not a tank behind glass. The shell does this job for the five tank views.
- big-tank: the skins of shark, jack, fusilier, grouper, turtle and manta (Shaders/bigtank_*_skin.hlsl). They share a layout and call bt.path and bt.tint, but each was tuned by eye against photographs. Merging them would need a switch an animal and would change a live scene.
- big-tank: the turtle's four-quarter sheet, eye_frame and facing (bigtank_export_turtle.py) and the manta's belly-and-back sheet (bigtank_export.py:113-142): other body plans.
- jellies: aq_jellies.py:108-130 (points texture), 200-236 (animals that only add light, the grade), 260 (post without Lumen or tone curve), LODs and widened bounds in bring. deep-sea's siphonophores and home-reef's anemone fingers may borrow the points idea; the scene script itself is not general.
- reef: unreal_run.prepare (279), make_common (100), the CORAL table (225), aq_level.build, water and light, aq_materials.reef, water and collection, aq_sea: corals, scans and open sea. kelp may take the sea and sun; that belongs to optics, not to the scene script.
- reef: fish_move.hlsl looks like the general fish shader and is not. It bends the spine by three curvatures (k1 to k3), the reef's own movement model. Views on swim.py bend by one angle rule, and home-reef's k holds its fins.
- reef: aq_moray.py, aq_treeworm.py, aq_watchman.py and aq_anemone.py: each hangs its own move shader on the reef's graph. Only their repeated axis, pair and output-list lines are general, and those are in the base script.
- kelp: kelp_look.py:145 and 210 (own drawing with cut-out blades and light through them) and kelp_plant.py (blades, floats, holdfasts). scene_film draws solid bodies only; giving it cut-outs for one user would slow it for all.
- home-reef: the anemone's crown (home_reef_shapes.py:474 onwards, fingers laid along nine points) and the seahorse and shrimp: no other scene has them.
- penguins, terrarium turtle, goldfish: their move shaders. Two separate wings, folding neck and legs, sculling fins with a lagging fan tail: each needs its own numbers and rule.
- tank shell: tank_shell_motion.py's ray tracer. It looks like a second scene_film but draws mirrors and light in water, and it is the reference for the Unreal shaders.

## Order
- 1. scene_still.py copies and reloads the shared modules a view imports, and the shell's shaders with them (small). Without it the first job of every tank view runs on an old or missing aq_tank_shell.
- 2. The tank shell's own first pictures: jobs 1 to 7 in handover/wip/tank-shell/build.md section 6. No code; it unblocks five of the eight scenes and is the only item that needs the Unreal session.
- 3. aq_scene.py, the base scene script (medium). Saves about 330 lines in each of eight scenes and stops the rewriting of shared folders. The dry run is enough to finish it, so it can be done while item 2 runs.
- 4. write_spec in scene_glb.py (small), with kelp's and home-reef's exporters calling it. In the same pass: full /Game/Aquarium/<View>/ mesh paths in kelp.json and home-reef.json, mesh names that match the exports, and wpo_cm that includes the shell's squash.
- 5. Settle what the fish record's numbers mean (bend scale, amp scale, k, extras) for every view on swim.py. A decision, half an hour, before anybody writes a fish shader: home-reef and kelp already differ.
- 6. The one fish material, and assets_fish build() with a recipe and an output folder (small and medium). Saves the most lines after item 3: about 240 a fish kind, for some 12 to 15 kinds in six scenes.
- 7. unreal_dry.py --compile (small). Saves a check file a scene and failed jobs in the shared session.
- 8. Recording any exhibit's world for an Unreal clip (medium). Needed before anyone can judge movement in Unreal without going live; the lead's files, so ask early.
- 9. Sheets beside film in scene_film.py, then shader_run.py, then the large-animal sheet tool, when the first seal, penguin or anglerfish reaches its mesh.

## Not settled
- Whether the plug-in would load a bare mesh name such as SM_HomeReef_Clown. SMSubsystem.cpp:552 calls LoadObject with the row's text; live scenes send full /Game paths, kelp.json and home-reef.json do not, and their control_list passes the text on as it is. I believe it would answer 'no mesh'; not tried.
- The 16 cm squash against wpo_cm 2 to 4 comes from reading tank_shell_squash.hlsl and home-reef.json, not from a picture.
- Whether the reef's fish generator is sharp enough for a fish 10 cm from the glass at 4K. Only a still will tell.
- Whether fish_skin.hlsl looks right in a lamp-lit tank with a stand-in for the reef's sky and sun. Its silver was tuned for open water; tetras and lanternfish are the hard cases.
- What kelp's three k values mean. I read the message, not kelp_body.state().
- How jellies is in the scene switch: exhibits/ held only reef.yaml and big-tank.yaml when I looked.
- Who may write aq_scene.py and change aq_import, aq_fish and unreal_run. docs/AQUARIUM_DAY.md calls the scene object in aq_lib, aq_level and aq_import the reef lead's.
- I read some tools only in part or by their list of functions: the sketches, the motion tools, home_reef_film.py, kelp_world_film.py, terrarium_motion_film.py and the older reef films (butterfly, hawkfish, watchman, moray, tree worm). The three *_encounters.py tools (big-tank, home-reef, kelp) look like three versions of one count of what each TV sees; I did not read their bodies.
- The line estimates are arithmetic from the size of existing files. The builders are editing now, so line numbers may have moved.
