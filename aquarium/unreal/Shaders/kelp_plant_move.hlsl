// A kelp plant's movement, for one vertex: the world's own rule for a plant's bundle of stems (aquarium/service/world/kelp.py, Stems), drawn.
// The bundle goes with the water as one body, a third of a second late: at each share f of the plant's height by kelp.json set.column.sway (the lines below) of how far the swell has carried
// the water at the plant's top (ow.carried, the world's own trains), side to side only. A blade follows its stem later the further out along it a point
// is (@TRAIL@ s a metre: the film's blades stream behind the stem and go slack at the turn). The plant stands in the mesh as the tide leans it, calm.
// aquarium/tools/kelp_move_check.py runs this very text beside the Python, in millimetres. `ow` (open_water.hlsl) stands in front of it.
// Inputs: CP (the vertex where nothing moves it, world, cm), Own (the plant: its foot's height, its top's height, the top's x and y, metres in Unreal's
// axes), S (UV1.y: metres from where the blade is tied to its stem, 0 on a stem), T (the water's clock: this frame's, or the last one's).
// Returns the offset in the world, cm.
float3 p = CP * 0.01;
float f = saturate((p.z - Own.x) / max(Own.y - Own.x, 0.001));
float g = 0.0;
@SWAY@
float3 m = ow.carried(float3(Own.z, Own.w, Own.y), T - @LATE@ - @TRAIL@ * S);
return float3(m.xy, 0.0) * (100.0 * g);
