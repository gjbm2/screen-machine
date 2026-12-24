# Big tank: the sharks (state at 24 Dec 2026, 00:30; not committed)

A sand tiger (2.3 m) and a blacktip reef shark (1.4 m). The models are finished and exported for Unreal; nothing has been run in Unreal.

## What exists
In `aquarium/tools/`:
- `bigtank_shark.py`: `KINDS` (all measurements), `shape(kind)` (mesh), `swim(P, phase, amp, bend, wave)` (the closed form), `SharkSkin(kind)` (for `bigtank_film`).
- `bigtank_shark_skin.py`: three maps per kind (flanks, belly, back) with relief; `fin_colour`.
- `bigtank_shark_behave.py`: `Shark`, `cast()`, `glass_pass()`. The parent session's file.
- `bigtank_export_shark.py`: writes the meshes, textures and `bigtank_sharks.json`. `python -m aquarium.tools.bigtank_export_shark [sandtiger] [blacktip] [mesh] [maps] [spec]`.
- `bigtank_shark_check.py`: the move shader's maths against `swim()`, and the offline compile of both shaders. `python -m aquarium.tools.bigtank_shark_check [move] [compile]`.

In `aquarium/unreal/Shaders/`:
- `bigtank_shark_move.hlsl`: vertex shader, the same closed form as `swim()`. Both kinds use it; `Wave` differs.
- `bigtank_shark_skin.hlsl`: pixel shader. Needs `bigtank.hlsl` in front of it, as the manta's does.

In `/mnt/c/Users/Greg/sm-aquarium/assets/big-tank/` (beside the manta's):
- `SM_BigTankSandtiger.glb` (173,812 points, 337,308 faces), `SM_BigTankBlacktip.glb` (170,032 points, 331,908 faces).
- `bigtank_<kind>_colour.png`, `_normal.png`, `_surf.png` for `sandtiger` and `blacktip`, each 2048 square: a texel is 1.1 mm on the sand tiger, 0.7 mm on the blacktip.
- `bigtank_sharks.json`: `numbers` (the shaders' tokens), `textures`, `meshes`, and per kind `metres`, `wave`, `wpo_cm`, `mesh`, `material`, and two `poses` (`side`, `turn`) in the form of the manta's.

The manta's `bigtank.json` is untouched.

## The mesh's data
- Axes as the manta's: glb nose -Z, back +Y, right +X. One unit long (100 cm in Unreal), origin where the animal turns (0.38 of its length from the snout). Instance scale = its length in metres.
- UV0: the sheet. The body runs along u; three bands down v (flanks, belly, back) with gutters.
- UV1: x = 0 skin from the sheet, 1 a plain part (fins, teeth, mouth), 2 an eyeball. y = 1 where the map runs up the flank, 0 where it runs across the body.
- Vertex colour: the plain parts' colour, as its square root.

## Checked (24 Dec)
- Teeth and jaw, from `sandtiger-4.png` and `blacktip-3.png` in scratch: the sand tiger's teeth read as a ragged row in profile and from the front quarter, no whiskers; the blacktip's softened jaw is a clean closed line. Nothing changed.
- Move shader against `swim()`, 72 poses per kind:

| | sand tiger (2.3 m) | blacktip (1.4 m) |
|---|---|---|
| worst error from `swim()` | 0.59 mm | 0.32 mm |
| worst error from `swim()` with a finer line | 0.004 mm | 0.001 mm |
| normals within, for 99 % | 0.90° | 0.82° |
| worst normal | 2.4° | 2.3° |

  The 0.59 mm is `swim()`'s own 65-sample line, not the shader.
- Both shaders compile with dxc (the same check as the manta's).
- The mesh's UVs land on the right texels: the sheet read at the UVs against the film's own lookup on the maps, 19,200 points per kind, median difference 0, worst 0.03 (colours run 0 to 0.8). Scratch `uvcheck.py`.
- How far a point moves from rest:

| | sand tiger | blacktip |
|---|---|---|
| swimming straight | 21.5 cm | 13.1 cm |
| the hardest turn the behaviour makes (1.04 rad) | 65.9 cm | 40.3 cm |
| the hardest turn the record can send (1.3 rad) | 76.4 cm | 46.7 cm |

  **`aquarium/scene/big-tank.json` says 60 and 40 cm: too small.** `bigtank_sharks.json` gives `wpo_cm` from the record's hardest turn plus 2 cm (79 and 49).

## The record
`Shark.record()` sends phase, amp 1, bend / 1.3. The material reads the plug-in's floats 0-1 phase, 2-3 amp, 4-5 bend (now and last frame). Bend 1 = 1.3 rad from snout to tail tip, to the right.

## For the Unreal helper: add to `aq_bigtank.py`
```python
def sharks():
    with open(os.path.join(WORK, "..", "assets", "big-tank", "bigtank_sharks.json")) as f:
        return json.load(f)
```
In `bring()`, after the manta: `sk = sharks()`, `aq_import.run({"textures": sk["textures"], "meshes": sk["meshes"]})`, and set `use_full_precision_u_vs` on both shark meshes as is done for the manta.

```python
def shark(sp, sk, kind):
    """Instance floats: 0-1 phase, 2-3 amp, 4-5 bend (1 = sk["bend"] rad, to the right)."""
    k = sk["kinds"][kind]
    both = {**sp, "numbers": {**sp["numbers"], **sk["numbers"]}}
    g = Tank(k["material"], shading_model=SM.MSM_DEFAULT_LIT, tangent_space_normal=False,
             used_with_instanced_static_meshes=True, used_with_nanite=True)
    kind_uv = g.node("TextureCoordinate", coordinate_index=1)
    move = g.custom("shark stroke", code(both, "bigtank_shark_move"),
                    {"LP": g.node("LocalPosition"), "Nl": g.node("VertexNormalWS"), "Kind": kind_uv,
                     "Ex": g.axis(1, 0, 0), "Ey": g.axis(0, 1, 0), "Ez": g.axis(0, 0, 1),
                     "Phase": g.pair(0), "Amp": g.pair(2, 1.0), "Bend": g.pair(4), "Wave": g.scalar("Wave", k["wave"])},
                    3, [("V0", 3), ("V1", 3), ("V2", 3)])
    g.to(move, "return", "WORLD_POSITION_OFFSET")
    t = TEX + "/T_BigTank" + k["name"]
    skin = g.custom("shark skin", code(both, "bigtank", "bigtank_shark_skin"),
                    {**g.place(), "UV": g.node("TextureCoordinate", coordinate_index=0), "Kind": kind_uv, "VC": g.vertex_colour(),
                     "ColourTex": g.texture("ColourTex", t + "Colour"), "NormalTex": g.texture("NormalTex", t + "Normal", "NORMAL"),
                     "SurfTex": g.texture("SurfTex", t + "Surf", "LINEAR_COLOR"), "GrainTex": g.texture("GrainTex", TEX + "/T_BigTankGrain", "NORMAL"),
                     **{v: g.vertex(move, v) for v in ("V0", "V1", "V2")}, "Skin": g.vector("Skin", (1.0, 0.35, 0.5, 1.0))},
                    3, [("Nrm", 3), ("Rough", 1), ("Spec", 1), ("Ao", 1)])
    for out, prop in (("return", "BASE_COLOR"), ("Nrm", "NORMAL"), ("Rough", "ROUGHNESS"), ("Spec", "SPECULAR"), ("Ao", "AMBIENT_OCCLUSION")):
        g.to(skin, out, prop)
    setp(g.m, max_world_position_offset_displacement=float(k["wpo_cm"]))
    return g.done()
```
- `Skin` = relief, grain, the plain parts' roughness, gain. The values above are a first guess.
- In `materials()`: `"sandtiger": lambda: shark(sp, sk, "sandtiger")`, the same for `"blacktip"`.
- In `level()`: `row = sk["kinds"][kind]["poses"]["side"]` (or `"turn"`), `st.instanced("tank " + kind, eal.load_asset(MESH + k["mesh"]), [row], len(row) - 7, mobility=MOVABLE)`, then `set_material(0, ...)` with `k["material"]`.
- The same `Kind` node may feed both the vertex and the pixel Custom node; if the graph helper objects, make two.

## Not checked
- Nothing in Unreal: the import, the two materials, the face winding as Unreal sees it, the relief's sign, the look.
- Winding: the exporter turned round 6 of 16 fin faces and 59 of 90 teeth so that every face looks outward (worked out per part, not seen). If a part shows black or missing in Unreal, set `two_sided=True` on the material first, then tell the sharks' owner which part.
- The record's bend is 8 bits: steps of about 4.5 mm at the sand tiger's tail tip. Not seen moving.
- No film of the sharks has been watched; motion is judged from numbers only.

## The sand tiger's sheet is 2048, not 4096
At 1:1 on a TV a pixel is about 0.4 mm, so the sand tiger's 1.1 mm texels are soft at the glass; the grain map covers some of it. 4096 is one number (`SHEET` in `bigtank_export_shark.py`), but its maps were cut off at 100 s on the builders' cores, twice. To make it: change the number, run `sandtiger maps` with a longer allowance when the cores are free, then `sandtiger mesh spec`.

## Not made
Claspers; the blacktip's teeth (its mouth is shut). Both flanks share one map, so the spots are mirrored.

## Known, not the sharks' to fix
Pale dots on lower outlines and gill edges in the processor films: `bigtank_film.shade` flips a normal that faces away. Read from the code, not proved.

## Guesses
Body widths (read off front views), fin droop and bend, colours (by eye), distance from the glass, amount of bend in a turn, the blacktip's speed and beat (.85 m/s, .86 Hz), giving-way distances. Sources of the outlines are named at the top of `bigtank_shark.py`.
