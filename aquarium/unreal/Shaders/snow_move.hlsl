// Marine snow: one mesh of quads, each vertex at its speck's place in a box; drift wraps it round the box in front of the
// glass and the surge carries it. Always at least a pixel and a bit wide: the light, not the size, falls with distance.
// Inputs: UV (corner), VC (random), Time, S0, PhaseNow, Drift, Cam, Right, Up, Near, Px (tan of half a pixel). Out: Light.
float3 box = float3(@SNOW_BOX@);
// each speck sinks and wanders at its own speed: a whole number of boxes, and of turns, in the clock's 3000 s
float3 own = round(float3((VC.rg - 0.5) * 2.0, -0.6 - 1.2 * VC.b) * 3000.0 / box) * box / 3000.0;
float3 drift = own * Time + float3(Drift.xy, 0);
float3 swirl = 1.6 * sin(Time * round((0.35 + 0.4 * VC.gbr) * 477.46) / 477.46 + 40.0 * VC.rgb);
// its place comes from its random numbers, not from its corners: those could wrap round the box one by one
float4 v = round(VC * 255.0);
float3 c = frac(float3(dot(v, float4(0.6180, 0.0137, 0.3719, 0.1071)), dot(v, float4(0.2361, 0.7549, 0.0291, 0.4142)),
	dot(v, float4(0.0443, 0.3247, 0.8191, 0.7321)))) * box + drift + swirl;
c = (frac(c / box + 0.5) - 0.5) * box + float3(@SNOW_AT@);
c.xy += S0.xy * aq.surge(c, S0, PhaseNow, 0);
float dist = length(c - Cam);
float size = 0.022 + 0.045 * VC.a * VC.a * VC.a;               // radius, cm
float seen = max(size, dist * Px * 0.9);
Light = (size * size) / (seen * seen) * smoothstep(1.02, 1.12, dist / max(Near, 1.0));
return c + (Right * (UV.x * 2 - 1) + Up * (UV.y * 2 - 1)) * seen;
