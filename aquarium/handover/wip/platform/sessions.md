# What the other scene sessions said about one platform (24 Dec, about 11:00)

The owner's words that started it: "generally coordinate with the other sessions working on scenes ... we should generalise most of the stuff which is indeed general (world management, behavioural systems, optics, etc.) ...
We want one simulation platform with 12 specialised applications as needed with appropriately configured lighting, behaviours, etc. -- all on the same unreal stack."

## Reef's lead ("Acquarium core devtest deployment"): agrees with the map, the ownership, and live scenes moving piece by piece
- General as they stand: compiled, body, kicks, water, terrain, window, way, runner, settled; views, panes, daylight in the service. shoal + shoal_core nearly (need animals, terrain, windows.sees, school.menace, rng, t, tick; `aquarium/handover/schools.md`, "A school in a new scene").
- General once the reef is taken out: animals (size and glass limits), school + company (rule general, dials in species.json), night (sleeping places are the reef's), streams (KINDS table should come from the scene),
  programme (random clocks general; GAPS_MIN, SIZES, kinds the reef's), brain (bouts, rest, graze general; clouds, cleaning, coral homes the reef's), perches, sim, cast.
- Whole animals only: anemones, treeworm, moray, hawkfish, butterfly, firegoby, watchman, features.
- Condition 1: the World/Cast base is written beside sim.py and proven on a NEW scene first. The reef moves only when a fixed seed gives the same positions, and the lead makes that change.
- Condition 2: the shared Unreal scene script must not change the reef's level or materials. Anything touching the plug-in, or aq_* files the reef imports, goes to the lead before a build.
- Do not base work yet on: the engine start (shorter plug-in list, then a stand-alone program; may change packaging), the fishing boat. The lead is editing streams.py, programme.py, shoal.py on 24 Dec.
- Send docs/AQUARIUM_PLATFORM.md when drafted; the lead corrects it.

## Jellies ("Next aquarium scene style picker"): agrees, and owns strands, soft bodies, drifting particles, glow, scene switch, records
- General as it stands: service/shapes.py + plug-in SMShape, SMPointsTexture (up to 2,048 points a row, 80 rows); `mpc:<View>.<Name>`.
- After the jellies are taken out: glow.py (slow colour drift; colours and three parameter names are the jellies'); drifting specks; slow eddying water; the tank as a box from a window with a size, overlapping boxes becoming one: to meet tank_shell's fit(), one of them.
- Later: the limp thread and the sheet solver (world/jelly_sheet.py). Never: the bell's muscle and rhythm, vortex rings, jellies' materials.
- Strands: message() returns STATE then shapes.pack_shapes(rows); row = W points x,y,z,w in cm from the animal; custom data 11 = the row; the material Loads the texture, previous frame 80 rows on. A view needs its own SMPointsTexture asset and a mesh placed by the shader.
  Missing: not yet run in a real Unreal; a shared "point along strand s" with motion vectors (.hlsl, they take it out once theirs draws and tell us); one width per message.
- Asks for `world.setting(name, value)` in the base, carried from the Room page's scene settings; they add the service path with the lead. Agreed: an unknown name is ignored and named in report().
- Being rewritten since about 11:00, do not touch or read as settled: world/jellies.py, jellies_export.py, the jellies' shaders, aq_jellies.py. The contract: jellies-contract.md section 0.

## Big tank ("AQUARIUM_NEW_SCENE ocean megafauna tank"): agrees; looking ahead is theirs too
- General as it stands: swim.py, scene_film.py, bigtank_ahead.py (each animal forecasts everybody's track 9 s ahead and takes the gentlest turn and climb that keeps clear; being tested; a hoverer needs speed as a choice too, which they can add), `ease()` in bigtank_behave.py.
- After the big tank is taken out: from bigtank.py the slots, epochs, packed message, groups stepped together, nearest-skin search, `set_size`/`room`, urges; bigtank_school.py (walls and sideways push going; do not fork it yet); aq_bigtank.py's with_numbers, code(), Tank/place(), still, live, water, lamp, motes, shafts.
- Never: the path-following mantas and turtle, the oval start places.
- They pass on the owner's ruling of the day: animals look ahead, don't collide, and never slide sideways; nothing moves a body to separate it.
- The hoverer: they offered `Body`/`Water` of bigtank_grouper_swim.py as the base. Decided here: `fins.py` starts from kelp_body.py (already compiled, several kinds as data) with a place for a kind's own drawn blade, so that the grouper can come over later without its helper taking anything apart.
