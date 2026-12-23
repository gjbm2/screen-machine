// How far the waves move a point of the surface's mesh (cm): sideways towards the crests, and up. Inputs: Calm, Hub (the middle of the
// mesh's fan, cm), S0, Phase, SeaMove (of this frame or the last).
float2 p = Calm.xy * 0.01;
float3 m = SMSeaMove(SeaMove, SeaMoveSampler, p, length(Calm.xy - Hub.xy) * 0.01 * 0.022);
m.z += SMSeaSwell(SeaMove, p, S0, Phase).x;
return m * 100.0;
