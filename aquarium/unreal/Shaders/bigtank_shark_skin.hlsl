// A shark's skin. Inputs: WP, Cam, Fwd, Near; UV (the sheet: along the body from left to right, the flanks' map in the top band, the belly's
// in the middle, the back's below); Kind (UV1, as bigtank_shark_move); VC (a plain part's colour, as its square root: fins, teeth, eyes);
// ColourTex, NormalTex (the relief's slopes), SurfTex (r roughness, g cavity); GrainTex (tileable, slopes); V0 V1 V2 from bigtank_shark_move;
// Skin (relief, grain, the plain parts' roughness, gain).
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float plain = step(0.5, Kind.x), eye = step(1.5, Kind.x);
float3 base = lerp(ColourTex.Sample(ColourTexSampler, UV).rgb, VC.rgb * VC.rgb, plain) * Skin.w;
float3 surf = SurfTex.Sample(SurfTexSampler, UV).rgb;
float3 ts = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
float3 gr = UnpackNormalMap(GrainTex.Sample(GrainTexSampler, UV * float2(@BT_SK_GRAIN@))).xyz;
// x: the slope along the body, y: across the map (up the flank, or to the right over the belly and the back)
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - plain;
float3 n = normalize(V0 - V2 * slope.x - V1 * slope.y) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
Nrm = n;
Rough = eye > 0.5 ? 0.08 : lerp(surf.r, Skin.z, plain);
Spec = (eye > 0.5 ? 0.7 : 0.28) * loss.g;
Ao = lerp(surf.g, 1.0, plain);
return saturate(base * loss);
