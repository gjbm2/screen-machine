// For a view's own materials: where a thing under the waterline is drawn. Everything behind the front glass and under the water is nearer
// the glass by 1 / K, as a real tank looks through its front (the eye stays the room's, because air is in the picture too). Add the answer
// to the material's world position offset; a thing that crosses the waterline shows the break a real one shows.
// Inputs: P (the point in Unreal's world, cm, before any movement by the material), Moved (the material's own movement of it: the answer
// has it in, and the squash is taken where the thing has moved to), TankA, TankB: an enclosure each, as
// (the inside of its front glass x, its water level z, its middle y, half its width with glass): cm. One enclosure: give it twice.
P += Moved;
float4 t = abs(P.y - TankA.z) <= abs(P.y - TankB.z) ? TankA : TankB;
if (P.z >= t.y || P.x <= t.x || abs(P.y - t.z) > t.w) return Moved;
return Moved + float3((P.x - t.x) * (1.0 / @TS_K@ - 1.0), 0.0, 0.0);
