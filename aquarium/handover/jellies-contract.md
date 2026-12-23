# Jellies: how the pieces fit (24 Dec 2026 build; the builders' contract)

Everything is computed in the world (Python, numba, 60 Hz) and drawn in Unreal by meshes whose every vertex is placed in the shader from a texture of points. Change this file only by telling the session that leads the
jellies ("Next aquarium scene style picker"); everybody builds against it at once. The look, the motion and why: `aquarium/handover/jellies.md` and the four `research_notes/Aquarium views/jellies-*.md` notes.
The picture to match: soft clear dome, four bright horseshoes, thin bright rim, hair-fine fringe, gauzy frilled arms, near-black water, small specks (`prototypes/jelly-glow/glow.py` draws it on the processor).

## 1 Points: the texture `T_JellyPoints`
RGBA32F, **576 wide, 160 high**, no filtering, read with `.Load(int3(x, y, 0))`. Rows 0-79: this frame. Rows 80-159: the same rows as they were in the frame drawn before (`PreviousFrameSwitch` adds 80).
Values are **centimetres in Unreal's axes** (`protocol.unreal_pos`: X = -z, Y = x, Z = y). The plug-in blends the two world ticks round the picture's time before it writes them, so the shader only reads.

**Rows 0-63: one animal each, relative to that animal's centre** (the instance's position, `REC.p`; the instance's rotation is identity and its scale 1). The row is the instance's float `Variant` (custom data 11).
| texels | what |
|---|---|
| 0-175 | bell, outer skin: meridian m (0-15, angle 2 pi m / 16) x ring j (0-10, u = j/10; 0 = crown, 10 = rim): texel m*11 + j. Already smoothed; the shader fits Catmull-Rom both ways, mirrored over the crown (m+8) |
| 176-511 | 24 rim strands x 14 points: texel 176 + s*14 + k, k = 0 at the rim, strand s at angle 2 pi s / 24. Moon jelly: the fringe (more are drawn between them). Crystal jelly: its long tentacles |
| 512-575 | 4 mouth arms x 16 points, arm a at angle 2 pi (a + 0.5) / 4 |

`w` of texels 0-7: 0 the open bell's radius (cm); 1-3 the body's axis, crown-ward, x 100; 4 light 0..1 x 100 (fades an animal in and out, never pops); 5 spare rim length 0..1 x 100 (how far it has closed: folds grow with it);
6 the arms' ruffle phase, radians; 7 free. All other `w` are 0.
**Rows 64-79: specks**, 576 a row, absolute positions in the scene; `w` = brightness 0..1 x 100, and 0 while a speck jumps from one side of the water to the other.

## 2 The message `SHAPE` (type 4), right after STATE in the same bytes
The common 32-byte header (`time`, `epoch` as the STATE before it; `index` = number of rows sent). Then for each row `<HHf`: row number, flags (1 = do not blend: it jumped), range R in cm. Then the rows' data in the same order:
576 x 4 int16 little-endian, value = i / 32767 * R. About 0.3 MB a tick. Rows not sent are zero. An engine that gets no SHAPE behaves exactly as today.
Python: `aquarium/service/shapes.py`, `pack_shapes(rows, *, seq, time, epoch) -> bytes`, `unpack_shapes(header, body)`; rows = list of (row, flags, range_cm, float array [576, 4] in cm).
C++: `SMShape.h/.cpp` and `USMPointsTexture` (like `USMSeaTexture`), smallest possible hooks in `SMProtocol.h`, `SMStateLink`, `SMSubsystem`.

## 3 The meshes (`/Game/Aquarium/Jellies/`): `SM_JellyMoon`, `SM_JellyCrystal`, `SM_JellySpecks`
Open sheets, no closed bodies, one material each (`M_JellyMoon`, `M_JellyCrystal`, `M_JellySpecks`). Rest positions only give bounds: the shader ignores them. Two full-precision UV sets:
| part (UV1.x) | UV0.x | UV0.y | UV1.y |
|---|---|---|---|
| 0 dome (outer skin) | u 0..1 | angle / 2 pi, 0..1 with the seam doubled | 0 |
| 1 under sheet (carries the drawing) | u | angle / 2 pi | 0 |
| 2 strand (fringe or tentacle), a ribbon turned to the eye | along 0..1 | side 0 or 1 | strand position 0..1 round the rim |
| 3 mouth arm, a ruffled sheet | along 0..1 | across 0..1 | arm 0-3 |
| 4 rim line, a ribbon turned to the eye | side 0 or 1 | angle / 2 pi | 0 |
| 5 mouth skirt (crystal) | along 0..1 | angle / 2 pi | 0 |

Specks: one quad each; UV0 = corner (0/1, 0/1), UV1 = (texel x, row). Three levels of detail for the animals (about 15,000 / 5,000 / 1,600 triangles; the moon jelly may use 25,000 near).
Texture `T_JellyMoonDrawing` (angle across, u down; linear): R canals and ring canal, G horseshoes, B fine muscle streaks. `T_JellyCrystalDrawing`: R spokes, G rim dashes, B gonads along the canals.

## 4 Light and colour
Only added light: additive, unlit, no tonemap surprises, no lights, no fog, no tank. `MPC_Jellies`: vector `Tint` (the lamp's colour, linear), scalars `Body` (skin and arms), `Glow` (all), `Specks`, `Water` (the near-black gradient), `Green` (the crystal jelly's rim).
The lamp's colour drifts through blue, violet and blue-green over 20 minutes or more, too slowly to be seen happening. It is worked out in the service (`aquarium/service/glow.py`) and sent as parameter sets, as the day is.

## 5 The world: `aquarium.service.world.jellies:World` and `:Cast`
The scene switch's interface (`bigtank.py` is the pattern): `World(scene_dir, seed, views, night=)`, `step()`, `message(seq, time, epoch)` (STATE + SHAPE), `event(name)`, `set_night`, `report()`, `species()`, `status()`. Species 0 `moon`, 1 `crystal`. Scene file `aquarium/scene/jellies.json`.
Scale 1.0, room metres: glass at z = 0, water z < 0, y = 0 the TVs' middle, windows from `views.windows()`. 48 animals at most 64 rows. A step takes 6 ms at the very most on a niced busy core, target 4.
