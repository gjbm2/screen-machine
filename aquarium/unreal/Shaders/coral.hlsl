// Living coral. Vertex colour: r sway, g growing tip or rim, b cavity (1 open).
// Inputs: Tissue, Tip, Polyp (scale 1/m, depth, pit darkness, mean to divide the texture by, or 0), Look (pale tip share, flesh, dead share, glow),
// Own (this colony's tint).
float vary = 0.82 + 0.36 * frac(Rand * 7.13);
float4 tex = BaseTex.Sample(BaseTexSampler, UV);
float3 tissue = Tissue.rgb * Own * vary * (Polyp.w > 0 ? tex.rgb / Polyp.w : tex.rgb);
float4 noise = aq.biplanar(NoiseTex, NoiseTexSampler, p * 1.7, vn);
float4 fine = aq.biplanar(NoiseTex, NoiseTexSampler, p * 9.0, vn);
float4 dx = DetailTex.Sample(DetailTexSampler, p.yz * Polyp.x), dy = DetailTex.Sample(DetailTexSampler, p.xz * Polyp.x), dz = DetailTex.Sample(DetailTexSampler, p.xy * Polyp.x);
float4 det = dx * bw.x + dy * bw.y + dz * bw.z;
// the lumps the corallites sit on, a centimetre or three across
float4 lx = DetailTex.Sample(DetailTexSampler, p.yz * Polyp.x * 0.23), ly = DetailTex.Sample(DetailTexSampler, p.xz * Polyp.x * 0.23), lz = DetailTex.Sample(DetailTexSampler, p.xy * Polyp.x * 0.23);
float3 tsn = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
float3 nrm = normalize(mul(tsn, tb));
float amt = Polyp.y * near01 * (1 - 0.6 * VC.g);
nrm = aq.bump((lx.xy * 2 - 1) * Polyp.y * 1.1, (ly.xy * 2 - 1) * Polyp.y * 1.1, (lz.xy * 2 - 1) * Polyp.y * 1.1, bw, nrm);
nrm = aq.bump((dx.xy * 2 - 1) * amt, (dy.xy * 2 - 1) * amt, (dz.xy * 2 - 1) * amt, bw, nrm);
float tip = saturate(pow(VC.g, 1.4) * (0.75 + 0.5 * fine.r)) * Look.x;
float3 base = lerp(tissue, Tip.rgb * (0.9 + 0.2 * vary), tip);
base *= lerp(1.0, 0.62 + 0.76 * noise.r, 0.6);                 // patches of thicker and thinner tissue
base *= lerp(1.0, lerp(1.0 - Polyp.z, 1.18, det.b), 0.35 + 0.65 * near01);
base *= lerp(0.72, 1.15, lx.b * bw.x + ly.b * bw.y + lz.b * bw.z);
float cav = saturate(VC.b);
base *= lerp(0.30, 1.0, cav) * lerp(0.80, 1.08, saturate(vn.z * 0.5 + 0.5));
// old parts, dead and overgrown with turf
float dead = smoothstep(1.0 - Look.z, 1.06 - Look.z, noise.b * (1.0 - 0.06 * vn.z)) * (1 - tip);
base = lerp(base, float3(0.17, 0.125, 0.066) * (0.55 + 0.9 * fine.a) * lerp(0.35, 1.0, cav), dead);
float rough = lerp(0.62, 0.92, max(dead, 0.4 * det.a));
float spec = lerp(0.16, 0.05, dead);
float ao = cav;
float3 sss = lerp(tissue, Tip.rgb, tip * 0.7) * Look.y * (1 - dead) * lerp(0.4, 1.0, cav);
Glow = tissue * Look.w * cav * (1 - dead) * aq.tint(path);
