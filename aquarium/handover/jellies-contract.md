# Jellies: how the pieces fit (23 Dec 2026; the builders' contract)

Everything is computed in the world (Python, numba, 60 Hz) and drawn in Unreal by meshes whose every vertex is placed in the shader from a texture of points. Change this file only by telling the session that leads the
jellies ("Next aquarium scene style picker"); everybody builds against it at once. The look, the motion and why: `aquarium/handover/jellies.md` and the four `research_notes/Aquarium views/jellies-*.md` notes.
The picture to match: soft clear dome, four bright horseshoes, thin bright rim, hair-fine fringe, gauzy frilled arms, near-black water, small specks (`prototypes/jelly-glow/glow.py` draws it on the processor).

## 0 The scene as it is being built now (24 Dec, 11:00). Where this section and the ones below differ, this one holds
The owner, 24 Dec: stop testing in a page, build the scene on what the other aquariums share. The live page is finished as a tool: `v24.html` (its simulation script) is the animal, and
`jelly_sheet_libm.py` its port as of live 11. Both, with the page's checks: `~/.local/share/screen-machine-jellies/` (`page/`, `port/`). First version: moon jellies only; the crystal jelly waits.

**Points (W = 1,232 a row).** Rows 0-63 one animal each, centimetres from the animal's centre, Unreal's axes (`protocol.unreal_pos`): bell 0-319 (meridian m of 32 x ring q of 10: `m*10 + q`, q 0 = crown), four arms
320-879 (`320 + (a*28 + i)*5 + j`, i along 0 = mouth, j across), rim threads 880-1231 (strand m of 32, point k of 11, 0 = nearest the rim: `880 + m*11 + k`). `w` of texels 0-7: 0 the open bell's radius (cm); 1-3 the axis,
crown-ward, x 100; 4 light 0..1 x 100; 5 how far closed 0..1 x 100; 6 the animal's own number 0..1 x 100 (lobes, brightness, lock lengths differ by it); 7 the lamp's light at its middle x 40 (0..2;
0: an older world, the shader takes 0.8); 8-10 how that light grows, d ln(light) / d metre x 10, in Unreal's axes (its direction is the way to the lamp). All other `w` 0 (27 Dec). Rows 64-65: specks, 1,232 a row, absolute places in cm, `w` = brightness x 25
(the lamp's light and the glint already in it, up to about 24), 0 while one jumps from side to side. The instance's custom data 11 (`Variant`) is the row, as before.

**Nothing staged** (owner, 23 Dec). No programme, no turns, no animal sent to the glass: the old `_programme`, `_near` and the events `near` and `gather` are gone, and the record lists no events. An animal comes close because it swam there. `event()` raises ValueError for any name.

**Mesh.** One, `SM_JellyMoon`, open sheets, levels of detail; UV sets as section 3's table, parts 0 (dome), 1 (under sheet), 2 (thread), 3 (arm), 4 (rim line), 5 (fringe curtain, since 1 Jan). The fringe: a curtain sheet on the 32 strands that
carries 240 hairs as a drawn pattern, and 48 real threads (until 1 Jan: about 1,300 threads gathered into locks); `jellies.md`, "The look, beside the owner's picture". An arm also carries two **second lips** (2 Jan, the realism pass's stage 6): strips of part 3 with UV1.y = arm + 4 and arm + 8, placed by the shader from the arm's own 140 points (no new points, nothing new from the world); `SM_JellyMoon` and its material must be published together. `SM_JellySpecks`: one quad a speck, UV1 = (texel, row).

**World.** `aquarium.service.world.jellies:World` / `:Cast`, the interface of section 5. One bell radius of the page is 0.13 m x the animal's size. Scene axes: x right, y up, glass at z = 0, water z < 0.
**The tank is a box and the screen is its front glass** (owner, 24 Dec: "they should explore the available tank ... we may configure that enclosure to be the size of the screen OR to be larger than the screen"). `scene/jellies.json`
`tank: {"size": 1.0, "depth": 1.2}`: size x the pane's width and height, centred on it. One box for each TV; boxes that would overlap become one tank round both, seen through two windows. Animals need not be in view: judged by how much of the tank they use, never by
time in the picture. No wall is drawn: dark water. The eye: in front of each screen (`eye_back: 1.5`, `eye_drop: 0.065`, `eye_strength: 0.0`), with the "Where you stand" slider.

**Settings while it runs.** The Room page's scene settings `tank_size` (1 to 3) and `how_many` (1 to 24 a tank the size of the screen) reach the world as `world.setting(name, value)` through the service (the leading session does the service's part). A change is swum into, never jumped.

**Time.** Animals step at 45 Hz or less and are blended up to the feed's 60; a tick (step and message) of 24 animals fits 6 ms at the median and 12 ms at the 99th percentile on a busy PC, with worker threads or processes if it must (say how many cores it takes).

## 1 Points: the texture `T_JellyPoints`
**24 Dec: the texture is now 2,048 wide, and a row holds as many points as its message says (section 2).** The layout below is the first
animal's (576 points). The soft-sheet animal of the live page replaces it when it is carried over: 1,232 points a row, in the page's own
order: bell 0-319 (meridian m of 32 x ring q of 10: m*10 + q, 0 = crown), four arms 320-879 (arm a, along i of 28, across j of 5:
320 + (a*28 + i)*5 + j), rim threads 880-1231 (strand m of 32, point k of 11 from the rim: 880 + m*11 + k). An angle is never sent in
`w`: send its sine and cosine (the plug-in blends every value straight across).

RGBA32F, **576 wide, 160 high** (the first animal), no filtering, read with `.Load(int3(x, y, 0))`. Rows 0-79: this frame. Rows 80-159: the same rows as they were in the frame drawn before (`PreviousFrameSwitch` adds 80).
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
W x 4 int16 little-endian, value = i / 32767 * R. **W, the points in every row of the message, is the header's `flags`** (1 to 2,048; 24 Dec:
any scene's soft things can use the message with their own width: a tail, a frond, a batch of specks). A row costs 8 + 8 W bytes a tick:
4.6 kB at 576, 9.9 kB at 1,232. Rows not sent are zero. An engine that gets no SHAPE behaves exactly as today. The plug-in uploads only
the rows in use and only W points of each; when W changes (another scene) nothing is blended across the change.
Python: `aquarium/service/shapes.py`, `pack_shapes(rows, *, seq, time, epoch, width=None) -> bytes`, `unpack_shapes(header, body)`; rows = list of (row, flags, range_cm, float array [W, 4] in cm).
C++: `SMShape.h/.cpp` and `USMPointsTexture` (like `USMSeaTexture`), smallest possible hooks in `SMProtocol.h`, `SMStateLink`, `SMSubsystem`.

## 3 The meshes (`/Game/Aquarium/Jellies/`): `SM_JellyMoon`, `SM_JellyCrystal`, `SM_JellySpecks`
Open sheets, no closed bodies, one material each (`M_JellyMoon`, `M_JellyCrystal`, `M_JellySpecks`). Rest positions only give bounds: the shader ignores them. Two full-precision UV sets:
| part (UV1.x) | UV0.x | UV0.y | UV1.y |
|---|---|---|---|
| 0 dome (outer skin) | u 0..1 | angle / 2 pi, 0..1 with the seam doubled | 0 |
| 1 under sheet (carries the drawing) | u | angle / 2 pi | 0 |
| 2 strand (fringe or tentacle), a ribbon turned to the eye | along 0..1 | side 0 or 1 | strand position 0..1 round the rim |
| 3 mouth arm, a ruffled sheet | along 0..1 | across 0..1 (the moon jelly: its columns stand where the sheet bends, and the shader takes them as they are) | arm 0-3 |
| 3 an arm's second lip (moon jelly, 2 Jan) | along 0..1 | 0 its root on the blade .. 1 its hem | arm + 4 (the one side), arm + 8 (the other) |
| 4 rim line, a ribbon turned to the eye | side 0 or 1 | angle / 2 pi | 0 |
| 5 mouth skirt (crystal) | along 0..1 | angle / 2 pi | 0 |

Specks: one quad each; UV0 = corner (0/1, 0/1), UV1 = (texel x, row). Three levels of detail for the animals (about 15,000 / 5,000 / 1,600 triangles; the moon jelly may use 25,000 near; since 2 Jan it has 39,616 / 8,480 / 1,288: `jellies_export.py`, `LEVELS`).
Texture `T_JellyMoonDrawing` (angle across, u down; linear): R canals and ring canal, G horseshoes, B fine muscle streaks. `T_JellyCrystalDrawing`: R spokes, G rim dashes, B gonads along the canals.

## 4 Light and colour
Only added light: additive, unlit, no tonemap surprises, no lights, no fog, no tank. `MPC_Jellies`: vector `Tint` (the lamp's colour, linear), scalars `Body` (skin and arms), `Glow` (all), `Specks`, `Water` (the near-black gradient), `Green` (the crystal jelly's rim).
The lamp's colour drifts through blue, violet and blue-green over 20 minutes or more, too slowly to be seen happening. It is worked out in the service (`aquarium/service/glow.py`) and sent as parameter sets, as the day is.

## 5 The world: `aquarium.service.world.jellies:World` and `:Cast`
The scene switch's interface (`bigtank.py` is the pattern): `World(scene_dir, seed, views, night=)`, `step()`, `message(seq, time, epoch)` (STATE + SHAPE), `event(name)`, `set_night`, `report()`, `species()`, `status()`. Species 0 `moon`, 1 `crystal`. Scene file `aquarium/scene/jellies.json`.
Scale 1.0, room metres: glass at z = 0, water z < 0, y = 0 the TVs' middle, windows from `views.windows()`. 48 animals at most 64 rows. A step takes 6 ms at the very most on a niced busy core, target 4.
