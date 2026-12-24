// The manta's skin. Inputs: WP, Cam, Fwd, Near; UV (belly in the sheet's upper half, back in the lower); VC (r colour of a plain part, as its
// square root; g 1 = plain part; b eye); ColourTex, NormalTex (the relief's slopes), SurfTex (r roughness, g cavity, b how thin the flesh is);
// GrainTex (tileable, slopes); V0 V1 V2 from bigtank_manta_move; Span (the animal's span in metres: its instance's scale); Skin (relief, grain,
// light through the thin wing, gain).
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float plain = step(0.5, VC.g), eye = step(0.5, VC.b);
// The sheet's steps from one point of the screen to the next are given, not left to the sampler (as bigtank_shark_skin.hlsl, which says why).
// Here the belly's map and the back's meet along the wing's rim, half a sheet apart, and the plain parts are not on the sheet at all: left to
// itself the sampler read the sheet's average along the rim, a pale dotted fringe (24 Dec, the stills `raised` and `curled`). So: the screen's
// own steps, unless they are more than four times what unbroken skin could make here at this animal's size, and then that.
float2 dx = ddx(UV), dy = ddy(UV);
float even = max(length(ddx(WP)), length(ddy(WP))) * @BT_SHEET@ / (100.0 * max(Span, 1e-3));
if (max(dot(dx, dx), dot(dy, dy)) > 16.0 * even * even) {
	dx = float2(even, 0.0);
	dy = float2(0.0, even);
}
float2 tiles = float2(@BT_GRAIN@);
float3 base = lerp(ColourTex.SampleGrad(ColourTexSampler, UV, dx, dy).rgb, (VC.r * VC.r).xxx, plain) * Skin.w;
float3 surf = SurfTex.SampleGrad(SurfTexSampler, UV, dx, dy).rgb;
float3 ts = UnpackNormalMap(NormalTex.SampleGrad(NormalTexSampler, UV, dx, dy)).xyz;
float3 gr = UnpackNormalMap(GrainTex.SampleGrad(GrainTexSampler, UV * tiles, dx * tiles, dy * tiles)).xyz;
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
