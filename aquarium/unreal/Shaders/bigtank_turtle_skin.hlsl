// The green turtle's skin. Inputs: WP, Cam, Fwd, Near; UV (the one sheet, in quarters: shell above, shell below, flippers, head); VC (rgb the
// colour of a plain part, as its square root; a the point's KIND / 7, as bigtank_turtle_move reads it: 5 lids, 6 claw, 7 eyeball are plain);
// ColourTex, NormalTex (the relief's slopes), SurfTex (r roughness, g cavity, b how thin: the front flippers' blades only); GrainTex (tileable,
// slopes); V0 V1 V2 from bigtank_turtle_move (the normal, and the surface's directions along the sheet's u and v, in the world);
// Skin (relief, grain, light through the blades, gain).
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float kind = VC.a * 7.0;
float plain = step(4.5, kind), eye = step(6.5, kind);
float3 base = lerp(ColourTex.Sample(ColourTexSampler, UV).rgb, VC.rgb * VC.rgb, plain) * Skin.w;
float3 surf = SurfTex.Sample(SurfTexSampler, UV).rgb;
float3 ts = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
float3 gr = UnpackNormalMap(GrainTex.Sample(GrainTexSampler, UV * float2(@BT_GRAIN@))).xyz;
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - plain;
// between the mesh's points the three are blended: stood square to the normal again before the relief leans on them
float3 n0 = normalize(V0);
float3 t1 = V1 - n0 * dot(V1, n0), t2 = V2 - n0 * dot(V2, n0);
t1 /= max(length(t1), 1e-4);
t2 /= max(length(t2), 1e-4);
float3 n = normalize(n0 - t1 * slope.x - t2 * slope.y) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
Nrm = n;
Rough = eye > 0.5 ? 0.08 : lerp(surf.r, 0.5, plain);
Spec = (eye > 0.5 ? 0.7 : 0.32) * loss.g;
Ao = lerp(surf.g, 1.0, plain);
Sss = saturate(base * surf.b * (1.0 - plain) * Skin.z * loss);
return saturate(base * loss);
