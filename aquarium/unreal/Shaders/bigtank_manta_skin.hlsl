// The manta's skin. Inputs: WP, Cam, Fwd, Near; UV (belly in the sheet's upper half, back in the lower); VC (r colour of a plain part, as its
// square root; g 1 = plain part; b eye); ColourTex, NormalTex (the relief's slopes), SurfTex (r roughness, g cavity, b how thin the flesh is);
// GrainTex (tileable, slopes); V0 V1 V2 from bigtank_manta_move; Skin (relief, grain, light through the thin wing, gain).
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float plain = step(0.5, VC.g), eye = step(0.5, VC.b);
float3 base = lerp(ColourTex.Sample(ColourTexSampler, UV).rgb, (VC.r * VC.r).xxx, plain) * Skin.w;
float3 surf = SurfTex.Sample(SurfTexSampler, UV).rgb;
float3 ts = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
float3 gr = UnpackNormalMap(GrainTex.Sample(GrainTexSampler, UV * float2(@BT_GRAIN@))).xyz;
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - plain;
float3 n = normalize(V0 - V1 * slope.x - V2 * slope.y) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
Nrm = n;
Rough = eye > 0.5 ? 0.08 : lerp(surf.r, 0.45, plain);
Spec = (eye > 0.5 ? 0.7 : 0.30) * loss.g;
Ao = lerp(surf.g, 1.0, plain);
Sss = saturate(base * surf.b * (1.0 - plain) * Skin.z * loss);
return saturate(base * loss);
