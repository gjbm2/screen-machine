// The reef's framework: never bare rock. Vertex colour: r turf, g coralline crust, b open to the light, a dust of sand; what
// is left is a dark film of algae and sponge. Inputs: BaseTex, NormalTex (live_rock: scanned ground under turf and crust, 2 m a tile),
// DetailTex (T_Rough), Tissue (tint), Look (share of encrusting growth, bump).
float2 q = p.xy + p.z * float2(0.61, 0.79);
float4 broad = NoiseTex.Sample(NoiseTexSampler, q * 0.55), noise = NoiseTex.Sample(NoiseTexSampler, q * 2.3 + 0.37), fine = NoiseTex.Sample(NoiseTexSampler, q * 11.0);
float3 live = BaseTex.Sample(BaseTexSampler, p.yz * 0.5).rgb * bw.x + BaseTex.Sample(BaseTexSampler, p.xz * 0.5).rgb * bw.y + BaseTex.Sample(BaseTexSampler, p.xy * 0.5).rgb * bw.z;
float3 nx = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, p.yz * 0.5)).xyz, ny = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, p.xz * 0.5)).xyz, nz = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, p.xy * 0.5)).xyz;
float4 lx = DetailTex.Sample(DetailTexSampler, p.yz * 1.6), ly = DetailTex.Sample(DetailTexSampler, p.xz * 1.6), lz = DetailTex.Sample(DetailTexSampler, p.xy * 1.6);
float4 lump = lx * bw.x + ly * bw.y + lz * bw.z;
float3 nrm = aq.bump((lx.xy * 2 - 1) * Look.y * 1.5, (ly.xy * 2 - 1) * Look.y * 1.5, (lz.xy * 2 - 1) * Look.y * 1.5, bw, vn);
nrm = aq.bump(-nx.xy / max(nx.z, 0.4), -ny.xy / max(ny.z, 0.4), -nz.xy / max(nz.z, 0.4), bw, nrm);
float l = dot(live, float3(0.2126, 0.7152, 0.0722)) / 0.12;             // the scan's own light and dark, about 1
float cav = saturate(VC.b) * lerp(0.45, 1.12, lump.b);
// the scan is turf and crust at random: more turf where the light falls, more crust in the shade, a dark film in the holes
float turf = smoothstep(0.25, 0.65, VC.r + 0.5 * (noise.g - 0.5)), crust = smoothstep(0.35, 0.60, VC.g + 0.5 * (noise.r - 0.5));
float3 base = lerp(live * float3(0.42, 0.40, 0.44), lerp(live, float3(0.150, 0.130, 0.052) * l, 0.45), turf);
base = lerp(base, lerp(float3(0.215, 0.072, 0.098), float3(0.160, 0.062, 0.105), fine.r) * (0.35 + 0.65 * l), crust * 0.75);
// encrusting growth in its own colours, with a broken edge and a pale growing rim
float m = noise.b + 0.25 * broad.g - 0.1 + 0.10 * (saturate(l * 0.5) - 0.5) + 0.05 * (fine.g - 0.5);
float patch_ = smoothstep(0.68, 0.70, m), rim = smoothstep(0.655, 0.675, m) * (1 - patch_);
float3 growth = broad.r > 0.70 ? float3(0.270, 0.085, 0.030) : broad.r > 0.50 ? float3(0.165, 0.092, 0.036) : broad.r > 0.28 ? float3(0.070, 0.115, 0.042) : float3(0.120, 0.060, 0.135);
base = lerp(base, growth * (0.50 + 0.35 * l + 0.4 * fine.g), patch_ * Look.x);
base = lerp(base, growth * 0.5 + 0.12, rim * 0.5 * Look.x);
base = lerp(base, float3(0.36, 0.285, 0.19) * (0.5 + 0.4 * l + 0.3 * fine.g), smoothstep(0.3, 0.8, VC.a * (0.6 + 0.8 * fine.g)) * 0.80);
base *= lerp(0.25, 1.0, cav) * Tissue.rgb;
float rough = 0.9, spec = 0.08, ao = cav;
float3 sss = 0;
Glow = 0;
