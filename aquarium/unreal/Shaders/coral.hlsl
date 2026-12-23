// Living coral, after coral_scan or coral_model has given `skin` and `tsn`. Vertex colour: r sway, g growing tip or rim, b cavity (1 open).
// Inputs: Own (this colony's tissue, share of it dead), Accent (its tips, rims and open polyps), Polyp (tiles 1/m, relief, pit darkness,
// how fleshy the open polyps are), Look (pale tips, light through the flesh, -, glow).
float2 q = p.xy + p.z * float2(0.61, 0.79);                     // cloudy things need no projection from three sides
float4 noise = NoiseTex.Sample(NoiseTexSampler, q * 1.7), fine = NoiseTex.Sample(NoiseTexSampler, q * 9.0);
float4 dx = DetailTex.Sample(DetailTexSampler, p.yz * Polyp.x), dy = DetailTex.Sample(DetailTexSampler, p.xz * Polyp.x), dz = DetailTex.Sample(DetailTexSampler, p.xy * Polyp.x);
float4 det = dx * bw.x + dy * bw.y + dz * bw.z;
// the lumps the corallites sit on, a centimetre or three across
float4 lx = DetailTex.Sample(DetailTexSampler, p.yz * Polyp.x * 0.23), ly = DetailTex.Sample(DetailTexSampler, p.xz * Polyp.x * 0.23), lz = DetailTex.Sample(DetailTexSampler, p.xy * Polyp.x * 0.23);
float3 nrm = normalize(mul(tsn, tb));
float amt = Polyp.y * near01 * (1 - 0.6 * VC.g);
nrm = aq.bump((lx.xy * 2 - 1) * Polyp.y * 0.9, (ly.xy * 2 - 1) * Polyp.y * 0.9, (lz.xy * 2 - 1) * Polyp.y * 0.9, bw, nrm);
nrm = aq.bump((dx.xy * 2 - 1) * amt, (dy.xy * 2 - 1) * amt, (dz.xy * 2 - 1) * amt, bw, nrm);
float cav = saturate(VC.b);
skin *= lerp(float3(0.84, 0.97, 1.08), float3(1.14, 1.03, 0.90), noise.r) * (0.94 + 0.12 * frac(Rand * 7.13));      // no colony is one colour
float grow = saturate(pow(saturate(VC.g), 1.4) * (0.75 + 0.5 * fine.r)) * Look.x;
float3 base = lerp(skin, Accent.rgb, grow);
base *= lerp(0.80, 1.20, noise.g * 0.4 + noise.r * 0.6);
base *= lerp(1.0, lerp(1.0 - Polyp.z, 1.14, det.b), 0.35 + 0.65 * near01);
base *= lerp(0.78, 1.14, lx.b * bw.x + ly.b * bw.y + lz.b * bw.z);
// the animals themselves: a ring of soft tentacles round every cup, in the colony's second colour
float flesh = smoothstep(0.58, 0.86, det.b) * Polyp.w * near01 * (1 - 0.7 * grow);
base = lerp(base, lerp(skin, Accent.rgb, 0.50) * 1.25, flesh);
base *= lerp(0.30, 1.0, cav) * lerp(0.82, 1.08, saturate(vn.z * 0.5 + 0.5));
// old parts, dead and overgrown with turf
float dead = smoothstep(1.0 - Own.a, 1.05 - Own.a, noise.b * (1.0 - 0.06 * vn.z)) * (1 - grow) * step(0.001, Own.a);
base = lerp(base, float3(0.17, 0.125, 0.066) * (0.55 + 0.9 * fine.a) * lerp(0.35, 1.0, cav), dead);
// flesh lets light round its edges where stone would not: a soft bloom towards grazing angles
float graze = 1 - saturate(dot(nrm, normalize(Cam - WP)));
base += lerp(skin, Accent.rgb, 0.30) * (graze * graze * graze * 0.55 * (1 - dead) * cav);
float rough = lerp(0.55, 0.92, max(dead, 0.35 * det.a));
float spec = lerp(0.24, 0.05, dead);
float ao = cav;
float3 sss = lerp(skin, Accent.rgb, 0.20 + 0.6 * grow) * Look.y * lerp(0.45, 1.0, grow) * (1 - dead) * lerp(0.35, 1.0, cav);
Glow = skin * Look.w * cav * (1 - dead) * aq.tint(path);
