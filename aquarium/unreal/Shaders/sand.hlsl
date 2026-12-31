// Coral sand; its ripples are in the mesh. Vertex colour: r ripple crest, g rubble and shell grit, b open to the light.
// Inputs: BaseTex, NormalTex (reef_sand: coral sand with drifts of gravel, 2 m a tile, mean .565 .448 .327); Tissue (tint).
float2 q = p.xy;
float4 broad = NoiseTex.Sample(NoiseTexSampler, q * 0.16);
float4 mid = NoiseTex.Sample(NoiseTexSampler, q * 0.9 + 0.21);
float4 grain = NoiseTex.Sample(NoiseTexSampler, q * 6.0);
float3 tex = BaseTex.Sample(BaseTexSampler, q * 0.5).rgb;
float3 tsn = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, q * 0.5)).xyz;
float crest = VC.r, grit = VC.g;
float3 nrm = normalize(vn + float3(tsn.xy * 1.3 * near01, 0) + float3((mid.rg - 0.5) * 0.25, 0));
float3 base = tex / float3(0.565, 0.448, 0.327) * float3(0.74, 0.625, 0.47) * Tissue.rgb;
base *= lerp(0.66, 1.06, crest) * lerp(1.0, 0.72, grit * mid.b);
base *= (0.80 + 0.40 * broad.b) * lerp(1.0, 0.72 + 0.56 * grain.g, near01);
base = lerp(base, float3(0.20, 0.16, 0.10), smoothstep(0.62, 0.80, mid.b) * 0.45);          // a film of algae
float shell = smoothstep(0.84 - 0.25 * grit, 0.90 - 0.25 * grit, grain.g) * near01;
base = lerp(base, lerp(float3(0.62, 0.55, 0.44), float3(0.13, 0.09, 0.07), step(0.5, frac(grain.b * 9.0))), shell * 0.7);
float cav = saturate(VC.b);
base *= lerp(0.45, 1.0, cav);
float rough = 0.95, spec = 0.10, ao = cav;
float3 sss = 0;
Glow = 0;
