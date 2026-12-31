// The example's skins: a colour map, a little darker below, wet. Inputs: UV, Map, VN (the normal as moved, in the world), Dark (0..1: how much darker its underside is).
float3 n = normalize(VN) * Parameters.TwoSidedSign;
Nrm = n;
Rough = 0.42;
return Map.Sample(MapSampler, UV).rgb * lerp(1.0, 0.5 + 0.5 * n.z, Dark);
