# Drawing small fish

**Ready** 24 Dec 2026, 11:48

Usable now: mesh, maps, rows, movement in Python and in the shader (checked in millimetres), the material in a tank, with clear fins, and in open water (dry run clean, every node through Microsoft's compiler).
Not yet drawn by Unreal: every picture so far is the processor's, with the real skin shader's text under a stand-in lamp.

One mesh recipe, one material, one movement shader for every fish that swims by a wave down its spine (`swim.Spine`) and, if it has them, rows with its two side fins (`fins.py`).
Kelp, home-reef, cichlid, planted, goldfish (side fins and body; its double tail's own movement is its own function), the deep sea's lanternfish. Not the reef's fish: their record means something else.

| File | What |
|---|---|
| `aquarium/tools/scene_fish.py` | a kind's outline and paint to mesh (three levels), three maps, material numbers, import rows; the same movement in Python for films; the checks |
| `aquarium/unreal/Python/aq_scene_fish.py` | the one material, and an instance for each kind and look |
| `aquarium/unreal/Shaders/fins_move.hlsl` | the movement: spine, side fins, true normals, last frame's place |
| `aquarium/unreal/Shaders/fins_tank_water.hlsl` | what silver mirrors inside a lamp-lit tank. The skin itself is the reef's `fish_skin.hlsl`, unchanged |
| `aquarium/handover/wip/platform/fish/kinds.py` | four kinds to copy from: clownfish, yellow lab, cardinal tetra, fantail goldfish |

## A scene using it

In the scene's own tools file:

    from aquarium.tools import scene_fish as F, scene_glb as G

    def lab():                                      # outline, paint, iris: assets_fish_shape's words. Copy the nearest of kinds.py
        return Shape(...), colour, iris(...)        # colour(part, flank) -> Skin

    fish = F.build(lab, stroke={"swing": (.018, -.045, .115), "wave": 1.05, "pivot": .38, "bend_full": 1.3},      # the scene row's own numbers
                   row={"swing": .6, "back": .66}, clear={"pectoral": .45}, length=.10)
    rows = F.write("Cichlid", "Lab", fish, looks={1: F.build(dark_lab, ...)}, material="FishClear")
    G.write_spec("cichlid", meshes={**rows["meshes"], ...}, maps={**rows["maps"], ...}, numbers=rows["numbers"])
    print(fish.side(), fish.wpo_cm(.12))            # `at up long area` of the fin as drawn, for the row's "side": one fin, not two; and the row's wpo_cm

In its Unreal script:

    import aq_scene_fish

    def fish():
        aq_scene_fish.fish(S)                                         # M_Cichlid_Fish. Open water: fish(S, water=W.fish), W = aq_open_water.Water(S)
        aq_scene_fish.fish(S, "FishClear", clear=True)                # only if a kind has see-through fins
        aq_scene_fish.instances(S)                                    # MI_Cichlid_Fish_<kind>, for every row that write() made
    ... = S.steps(dress, {"fish": fish})

Several kinds: join their `rows["meshes"]`, `rows["maps"]`, `rows["numbers"]["fish"]` (`wip/platform/fish/bring.py` does it).
A tank's collection must be built once in the project (`aq_tank_shell.materials()`); in a dry run call `aq_tank_shell.collection()` before `materials()`.

## The mesh (settled; build yours to it even if you do not use the tool)

One body length long, snout to tail tip. glTF frame: nose -Z, back +Y, the fish's right +X; **the origin lies at `pivot`** of the length from the snout, so a vertex's `z` is `s - pivot`.
(In Unreal after import: nose +X, right +Y, back +Z, 100 cm long. An instance is scaled by the fish's length in metres.)

| Data | Means |
|---|---|
| UV0 | its place on the maps |
| UV1 (first extra) | x: its place along the spine from the snout, 0..1; y: its part: 0 body, 1 eye, 2 dorsal, 3 anal, 4 tail, 5 side fin, 6 belly fin |
| **UV2 (second extra)** | **x: how far along a side fin, 0 root .. 1 tip; y: which side, -1 the fish's left, 1 its right, 0 not on a side fin** |
| Colour | the reef's: r how far out a side fin, g how free a fin's membrane is (0 at its root), b 1 on the eye, a 1 |
| Maps | `T_<View>_<Kind>_BC` (colour; fourth channel: how solid, for a clear kind), `_N` (glTF normal, green up), `_ORM` (occlusion, roughness, silver). A look: `T_<View>_<Kind>_v1_BC` ... |

A side fin may lie in the mesh as the photograph has it: the tool measures its root, its arm and its chord (`Root`, `Arm`, `Chord`), and the shader carries it from there to where the blade is.

## The record (settled in docs/AQUARIUM_PLATFORM.md), and what the shader makes of it

`phase`, `amp`: the tail's beat, swim.Spine's own. `amp` is 0..1 on the wire: a kind whose `amp` goes to 1.4 sends `amp / 1.4` and says `"amp_full": 1.4`.
`bend` -1..1 of `bend_full` radians snout to tail, + to its right. `pect`: the fins' stroke, turns. `pamp`: how hard they work, the idle fanning in it.
`k` = left forward, right forward, both up. `x[0]`: **half** of (left up less right up). `x[1]`: brake, or the tail's lean when the kind has `"lean"` in radians.
A fin that is held still (`pamp` 0) lies flat against the body, its rays closed. The drawn blade is the plate that pushes: `fins.py`'s own `blade`, its numbers in `row` under the same names.
The drawing adds two softnesses that no physics has: the tip follows the plate late (`late`, 0.035 turns), and the fin's foot stays with the flank (`foot`, the first 0.35 of it). At the plate's own place, 0.6 out, both are nothing.

## Python

- `F.build(recipe, stroke={}, row=None, size=1024, detail=(1, .5, .22), more=None, seed=1, clear={}, without=(), scales=0, sheen=(1, .22, .6, 1), length=.1) -> Fish`; or `F.build(F.Kind(...))`. `row=None`: it does not row; `{}`: `fins.py`'s defaults.
  `more(shape, colour) -> [Part]`: parts of the scene's own; `without`: the generator's to leave out; `F.pair(part, hinge, degrees)`: a middle fin made into two, for a goldfish's tail.
  **`F.build(lab, **F.from_row(row["body"]), ...)`** takes stroke, bend, amp and the side fin's numbers from the scene's own `fins.py` row: the drawn fish then swims by the numbers that push it.
  `clear`: {part: how solid the skin between its rays is, 0 glass .. 1, or a function of how far out (0 root .. 1 edge)}. `scales`: 0, and the scales are the painted ones; 40 or so turns on the skin shader's own glitter lattice, for a silver shoal painted without scales (near by it looks like bricks over the painted ones).
- `Fish.level[i]`: `points n x 3, faces m x 3, normals, uv0, uv1, uv2, colours n x 4`. `Fish.maps`: `base` (h x w x 4 bytes, sRGB and how solid), `normal`, `orm` (3). `Fish.numbers`: the material's vectors.
- `Fish.wpo_cm(metres)`: the row's `wpo_cm`, for the longest fish; the tank's squash is not in it. `Fish.side()`: the drawn fin's `at up out long area`. `Fish.outline()`: the `outline` of `fins.py`'s row, measured on the drawn fish. (Both ways round: what pushes the water is what is seen.)
- `F.write(view, kind, fish, looks={}, nanite=True, material="Fish") -> {"meshes", "maps", "numbers"}`: `write_spec`'s own words. `nanite=False`: the three levels are named as `lods`.
- For films: `P = fish.posed(metres, phase, amp, bend, pect, pamp, k, x=(0, 0), level=0)` in the body frame (n x 3, metres; `R @ p + X` puts it in the tank), `fish.skin()` for `scene_film.py`. The shader's rule in numpy; level 1 or 2 for many fish.
- `python -m aquarium.tools.scene_fish check FILE.py:NAME`: the shader's own text beside `swim.Spine` and `fins.py`, in millimetres; seconds. `... look OUT.jpg FILE.py:NAME`: the kind from five sides with the real skin shader's text under a lamp. `F.picture(...)`: one such picture.

## The material

- `fish(S, name="Fish", water=None, own_move=None, own_skin=None, cm=60, clear=False)`. `cm`: the furthest that any of its fish moves by itself; the tank's squash is added.
- **`water`**, the exchangeable part: `{"code": HLSL text or a file's name, "inputs": {name: node}}`, or a function of the graph that gives it. Left out: a tank. The text ends with a `struct` instance called `aq` that has:
  `float4 sun, sky` (w: their strength), `float3 to_sun()`, `float3 veil(float3 dir)` (the light that comes from a direction: what silver shows), `float water_path(float3 wp_cm, float3 cam_cm, float3 fwd, float near_cm)`,
  `float3 tint(float path)` (what the water takes of a thing's own colour; 1 in a tank, where the shell's sheet does it after), `float hash(float2)`, `float3 lum3(float3)`.
- **`own_move`**, the same shape: the scene's own movement in the straight fish, before the spine bends it (a discus's ripples, a double tail). It may change `p` (body lengths: x right, y back, z tailward) and `bx by bz` (what the body's axes have become there), and reads `s, Part, Fin, VC` and its own inputs.
- **`own_skin`**: the scene's own paint: changes `base` (bars that darken with rank); reads `UV, VC, LP` and its own inputs. An input that is an instance's number goes through `g.vertex(...)`. `aq_fish_proof.py` in `wip/platform/fish/` has one of each.
- An extra number of the record: `g.extra(i)`, this frame and the last already joined; `x[0]`, `x[1]` are taken.
- Silver: `sheen` = (how silver, how rainbow, light through fins, gain) for each kind; the map's blue channel (`Skin(metal=...)`) says where. In a tank it mirrors the lamps, the bright surface, the walls and the bed. `LampA`, `LampB` (the bar of each TV's tank) come from the tank's record by themselves;
  `instances(S, Room=(surface, walls, bed, lamp), Warm=(r, g, b, 1))` sets how bright each shows. The service's lamp level dims them.
- **Clear fins are dots**, not glass: each pixel is there or not, by the map's fourth channel, and the engine's own smoothing over time makes a veil of them. It costs more than a solid fish (Nanite draws it through the masked path): give it to the kinds that need it.

## Two things the record cannot say

`fins.py` also arches the body and leans the tail fin to steer its nose; a rowing fish has no number for either in the record (`x` is taken), so the drawing leaves them out: at most `arch_most` 0.12 rad and `lean_most` 0.35 rad on the tail fin.
And the pushing fin hangs at the body's half width, the drawn one at the flank where it is rooted, a little lower and closer in: 1 to 2 mm on a 10 cm fish. `check` prints it.

For a job in Unreal: `fish_skin.hlsl` is the reef's own, so `scene_still` does not copy it; it is in the project already.

## How close

The TVs are 1.65 m wide with 3840 pixels: a pixel is 0.43 mm. A 10 cm fish 10 cm behind the glass is about 220 pixels long, a 4.5 cm tetra 100.
At `size=1024` a 10 cm fish has some 11 texels a millimetre, about 5 a pixel: maps are not what gives out. 512 is enough for a shoal. If a scene draws animals larger than life, 1024 lasts to five times life size.
**Where it stops being good enough is the paint, not the maps.** At the TV's own pixels, life size at the glass, the four proof fish hold beside their photographs. Drawn about 500 pixels long
(a 10 cm fish at more than twice life size) they read as painted: scales too even, the cardinal's red flat, its stripe a pale blue where the photograph has sparks, the goldfish less metallic than the real one. A scene that goes that near needs another round on its paint.

## Mistakes to miss when you paint a kind

- **The snout is open** if the outline's first row has height and width: you look into the body from in front. End it at about .002 high and .0015 wide, with a fuller row at .006 (`cardinal`, `goldfish`).
- Look at it head on and from below as well: a stripe that is right from the side can be a helmet from in front.
- `line(...)` wants a distance: give it `np.abs(...)`, or it fills everything on one side.
- Fins you do not name in `clear` are solid.

**24 Dec, 21:35 (keeper):** `tank_water` and the see-through fins asked a node for an output the engine refuses (`"return"` where a node has only its one answer). Mended in `aq_scene.Look`, for every scene: `"return"` now always means the node's own answer. A scene needs no work-round (`Look` in `aq_cichlid.py` may go). Dry run of the cichlids' fish on the shared `Look`: clean; with the mend switched off, three faults.
