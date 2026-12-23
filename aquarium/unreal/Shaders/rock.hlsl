// The reef's framework: never bare rock. Vertex colour: r turf, g coralline crust, b open to the light, a dust of sand; what
// is left is a dark film of algae and sponge. Inputs: Tissue (tint), Look (share of encrusting growth, bump).
float4 broad = aq.biplanar(NoiseTex, NoiseTexSampler, p * 0.55, vn);
float4 noise = aq.biplanar(NoiseTex, NoiseTexSampler, p * 2.3 + 0.37, vn);
float4 fine = aq.biplanar(NoiseTex, NoiseTexSampler, p * 11.0, vn);
float3 nrm = vn;
float4 dx = DetailTex.Sample(DetailTexSampler, p.yz * 7.0), dy = DetailTex.Sample(DetailTexSampler, p.xz * 7.0), dz = DetailTex.Sample(DetailTexSampler, p.xy * 7.0);
float4 lx = DetailTex.Sample(DetailTexSampler, p.yz * 1.6), ly = DetailTex.Sample(DetailTexSampler, p.xz * 1.6), lz = DetailTex.Sample(DetailTexSampler, p.xy * 1.6);
float4 lump = lx * bw.x + ly * bw.y + lz * bw.z, det = dx * bw.x + dy * bw.y + dz * bw.z;
nrm = aq.bump((lx.xy * 2 - 1) * Look.y * 1.6, (ly.xy * 2 - 1) * Look.y * 1.6, (lz.xy * 2 - 1) * Look.y * 1.6, bw, nrm);
float amt = Look.y * 1.3 * near01;
nrm = aq.bump((dx.xy * 2 - 1) * amt, (dy.xy * 2 - 1) * amt, (dz.xy * 2 - 1) * amt, bw, nrm);
float up = saturate(nrm.z);
float cav = saturate(VC.b) * lerp(0.35, 1.15, lump.b) * lerp(1.0, lerp(0.5, 1.2, det.b), near01);
float3 turf = lerp(float3(0.165, 0.120, 0.058), float3(0.105, 0.098, 0.040), noise.r) * (0.45 + 1.0 * fine.a);
float3 crust = lerp(float3(0.205, 0.078, 0.082), float3(0.150, 0.070, 0.090), fine.r) * (0.75 + 0.5 * noise.g);
float3 pale = float3(0.30, 0.24, 0.155) * (0.6 + 0.6 * fine.g);
float3 film = float3(0.060, 0.045, 0.030) * (0.5 + fine.g);
float3 base = lerp(film, turf, smoothstep(0.25, 0.65, VC.r + 0.5 * (noise.g - 0.5)));
base = lerp(base, crust, smoothstep(0.35, 0.60, VC.g + 0.5 * (noise.r - 0.5)));
// encrusting growth in its own colours, in patches with pale rims
float m = noise.b + 0.25 * broad.g - 0.1;
float patch_ = smoothstep(0.66, 0.74, m + 0.10 * (det.b - 0.5)), rim = smoothstep(0.62, 0.66, m) * (1 - patch_);
float3 growth = broad.r > 0.55 ? float3(0.150, 0.088, 0.036) : (broad.r > 0.42 ? float3(0.085, 0.105, 0.040) : float3(0.16, 0.100, 0.034));
base = lerp(base, growth * (0.6 + 0.8 * fine.g), patch_ * Look.x);
base = lerp(base, float3(0.36, 0.30, 0.20), rim * 0.25 * Look.x);
base = lerp(base, pale, smoothstep(0.3, 0.8, VC.a * (0.6 + 0.8 * fine.g)) * 0.85);
base *= lerp(0.25, 1.0, cav) * Tissue.rgb;
float rough = 0.9, spec = 0.08, ao = cav;
float3 sss = 0;
Glow = 0;
