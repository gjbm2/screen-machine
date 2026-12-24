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
// own steps, unless they are more than eight times what unbroken skin could make here at this animal's size, and then that.
// What unbroken skin could make is taken from the smaller of the pixel's two steps in the world. The larger was used until 24 Dec, and on the
// outline it is the step from the animal to the water behind it, metres long: there the test passed anything, the sampler read the sheet's
// average again, and at 60 % render size the outline was a row of pale beads (seen once the belly's rim was dark). Of the two steps one at
// least nearly always stays on the animal.
float2 dx = ddx(UV), dy = ddy(UV);
float even = min(length(ddx(WP)), length(ddy(WP))) * @BT_SHEET@ / (100.0 * max(Span, 1e-3));
if (max(dot(dx, dx), dot(dy, dy)) > 64.0 * even * even) {
	dx = float2(even, 0.0);
	dy = float2(0.0, even);
}
float2 tiles = float2(@BT_GRAIN@);
float3 base = lerp(ColourTex.SampleGrad(ColourTexSampler, UV, dx, dy).rgb, (VC.r * VC.r).xxx, plain) * Skin.w;
// Close to the glass a pixel is 0.6 mm of skin and the sheet's texel 0.8 mm: below that the hide is drawn here, by place on the animal (so it
// rides with the skin): a mottling a finger wide, a speckle of 4 mm and one of 1.5 mm. `fine`: what of each a pixel can still hold; none
// far off. Photographs close to (24 Dec set): never an even tone; pale scuffs and pinpricks on the back, grey freckling under the wings.
float2 hide = UV * max(Span, 1e-3);                                   // about metres of skin
float px_m = max(length(ddx(WP)), length(ddy(WP))) * 0.01;            // metres of skin in a pixel
float m0 = bt.noise(hide * 55.0) - 0.5, m1 = bt.noise(hide * 250.0 + 17.0) - 0.5, m2 = bt.noise(hide * 660.0 + 41.0) - 0.5;
float f0 = saturate(2.0 - px_m / 0.009), f1 = saturate(2.0 - px_m / 0.002), f2 = saturate(2.0 - px_m / 0.00075);
float mott = (0.16 * m0 * f0 + 0.14 * m1 * f1 + 0.12 * m2 * f2) * (1.0 - eye);
base *= 1.0 + mott * (1.0 + plain);            // the parts off the sheet have nothing else: twice as much
float3 surf = SurfTex.SampleGrad(SurfTexSampler, UV, dx, dy).rgb;
float3 ts = UnpackNormalMap(NormalTex.SampleGrad(NormalTexSampler, UV, dx, dy)).xyz;
float3 gr = UnpackNormalMap(GrainTex.SampleGrad(GrainTexSampler, UV * tiles, dx * tiles, dy * tiles)).xyz;
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - plain;
float3 n = normalize(V0 - V1 * slope.x - V2 * slope.y) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
Nrm = n;
// Wet skin under water throws little mirror light: water (1.33) against skin and its slime (about 1.40 to 1.45) reflects a tenth to a
// twentieth of what the same skin does in air, where Specular 0.5 stands for 4 %. At 0.30 and a roughness near 0.55 the lamps drew a broad
// pale patch on the back, six times its own colour's light (the live frames, 24 Dec). The photographs from above show a black back with a
// narrow satin light along the ridges of the body and the leading edges, and none on the flat of the wing: so a low level (0.07: above the
// physical figure, or the unlit back is flat black with no form) and, on the dark skin, a tight one (roughness about 0.27: `dark` is 1 on
// the black ground and 0 on anything pale, which keeps the sheet's own roughness less 0.04). The eye's cornea is barely brighter.
// Round three (24 Dec): the tight lobe drew nothing: the lamp's mirror normals on a back turned to the room are a thin line, and the
// relief breaks it up. Satin instead: on the dark skin roughness about 0.40 and specular 0.15. At 0.50 and 0.18 the still showed a veil,
// not a ridge light: the whole lit back half as bright again to twice as bright (0.016 to 0.025 and 0.036 beside water at 0.13).
float dark = saturate(1.0 - dot(base, float3(0.3333, 0.3333, 0.3333)) / 0.12) * (1.0 - plain);
Rough = eye > 0.5 ? 0.18 : saturate(lerp(surf.r, 0.45, plain) - 0.04 + 0.02 * dark + 0.25 * mott);
// Round four: ten metres off the satin lifted the whole lit back (0.79 of the water beside it to 0.92; a photograph's black back is 0.12
// of its water), so it is kept to the glancing view: none where the skin faces the eye, all of it from about 55 degrees off.
float graze = smoothstep(0.25, 0.75, 1.0 - saturate(dot(n, normalize(Cam - WP))));
Spec = (eye > 0.5 ? 0.12 : lerp(0.07, 0.17, dark * graze)) * loss.g;
Ao = lerp(surf.g, 1.0, plain);
Sss = saturate(base * surf.b * (1.0 - plain) * Skin.z * loss);
return saturate(base * loss);
