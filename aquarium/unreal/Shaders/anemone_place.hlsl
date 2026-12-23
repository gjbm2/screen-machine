// From the mesh and the instance to anemone_move, and back to the world. UV0: ring, turn / 2 pi; UV1: along, round / 2 pi; VC: the dice.
// Ex Ey Ez: the instance's axes in the world. Phase .. NestS: docs/AQUARIUM.md section 3, the anemones' reading of the animal record.
ANEMONE a;
a.shape = Shape; a.shut = Shut; a.kind = Kind; a.ball = Ball; a.knob = Knob; a.rest = Rest;
a.open = saturate(Phase * 2.0); a.clock = Pect; a.seed = Seed;
float scale2 = max(dot(Ez, Ez), 1e-6);
float3 flow = float3(S0.xy, 0), tide = float3(Current * 0.04, 0);
a.dir = float2(dot(flow, Ex), dot(flow, Ey)) / sqrt(scale2);
a.drift = float2(dot(tide, Ex), dot(tide, Ey)) / sqrt(scale2);
a.amp = saturate(S0.z / 27.0);
a.angle = PhaseNow - S0.w * dot(WP.xy, S0.xy) + 3.14159265;     // it grows with time, and the water's speed goes as its sine
a.touch = float3(cos(Bend * 3.14159265) * Pamp, sin(Bend * 3.14159265) * Pamp, Amp);
a.nest = float3(NestX, NestY, saturate(NestS));
a.up = float3(Ex.z, Ey.z, Ez.z) / sqrt(scale2);
float3 n1; float4 tell;
float3 at = a.point_(UV0.x, UV0.y * 6.2831853, UV1.x, UV1.y * 6.2831853, VC, n1, tell);
Nrm = normalize(Ex * n1.x + Ey * n1.y + Ez * n1.z);
Tell = tell;
float3 off = at - LP;
return Ex * off.x + Ey * off.y + Ez * off.z;
