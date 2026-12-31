// From the mesh and the instance to moray_move. The record's reading for a moray (aquarium/service/world/moray.py): Phase how far out
// (Reach.x + 2 Phase Reach.y), Pect the breath's beat, Pamp how far the jaws hang open besides, K the neck's S, the head's
// turn and nod (Range, rad), Bend and Amp how the body turns inside the hole, aside and up (0.5 = not). All of them through a PreviousFrameSwitch.
MORAY m;
m.hinge = Hinge; m.skull = Skull;
m.tip = Reach.x + 2.0 * Phase * Reach.y;
m.bend = float3(K.x * Range.x, K.y * Range.y, K.z * Range.z);
m.lean = float2(Bend, Amp * 2.0 - 1.00392157) * Range.w;
m.breath = sin(6.2831853 * Pect);
m.gape = Jaw.x + Jaw.y * (0.5 + 0.5 * m.breath) + Jaw.z * Pamp;
float3 spin; float hole;
float3 at = m.point_(LP, VC.r, spin, hole);
Spin = float4(spin, hole);
return at - LP;
