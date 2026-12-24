// A shark's skin. Inputs: WP, Cam, Fwd, Near; UV (the sheet: along the body from left to right, the flanks' map in the top band, the belly's
// in the middle, the back's below; on an eyeball its own place: towards the tail and up, 1 at its rim); Kind (UV1, as bigtank_shark_move; on an
// eyeball y says which eye: 0 the sand tiger's, 1 the blacktip's); VC (a plain part's colour, as its square root: fins, teeth);
// ColourTex, NormalTex (the relief's slopes), SurfTex (r roughness, g cavity); GrainTex (tileable, slopes); V0 V1 V2 from bigtank_shark_move
// (V2 as long as the animal in metres); Skin (relief, grain, the plain parts' roughness, gain).
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float plain = step(0.5, Kind.x), eye = step(1.5, Kind.x);
// The sheet's steps from one point of the screen to the next are given, not left to the sampler. The sheet's bands meet on the animal where they
// lie far apart on the sheet, and the plain parts and the eyes are not on it at all; between two such neighbours on the screen the place read
// jumps, a sampler left to itself takes the jump for distance and reads the sheet's smallest copy: its average colour, as a line one point
// wide along every join (24 Dec, the first still: pale dashes along the sand tiger's flank, where the back is darker than the average).
// So: the screen's own steps, unless they are more than this skin could make at its size, and then what unbroken skin makes here.
float metres = max(length(V2), 1e-3);
float2 dx = ddx(UV), dy = ddy(UV);
float even = max(length(ddx(WP)), length(ddy(WP))) * @BT_SK_SHEET@ / (100.0 * metres);
if (max(dot(dx, dx), dot(dy, dy)) > 16.0 * even * even) {
	dx = float2(even, 0.0);
	dy = float2(0.0, even);
}
float3 base = lerp(ColourTex.SampleGrad(ColourTexSampler, UV, dx, dy).rgb, VC.rgb * VC.rgb, plain);
if (eye > 0.5) {
	// drawn here from its own place, as sharp as the screen however few of its points are left (painted on its points it came out a pale
	// blob): bigtank_shark._eyes without the painted glint. The sand tiger's: small, pale, a pinprick of a pupil; the blacktip's: ringed, an upright slit
	bool pale = Kind.y < 0.5;
	float q = length(UV);
	float pupil = length(UV / (pale ? float2(0.24, 0.34) : float2(0.40, 0.70)));
	base = (pale ? float3(0.42, 0.40, 0.27) : float3(0.36, 0.33, 0.22)) * (1.0 - 0.35 * smoothstep(0.45, 0.80, q))
		* (0.03 + 0.97 * smoothstep(0.88, 1.12, pupil)) * (1.0 - (pale ? 0.60 : 0.90) * smoothstep(0.80, 0.90, q)) + 0.015;
}
base *= Skin.w;
float3 surf = SurfTex.SampleGrad(SurfTexSampler, UV, dx, dy).rgb;
float3 ts = UnpackNormalMap(NormalTex.SampleGrad(NormalTexSampler, UV, dx, dy)).xyz;
float2 tiles = float2(@BT_SK_GRAIN@);
float3 gr = UnpackNormalMap(GrainTex.SampleGrad(GrainTexSampler, UV * tiles, dx * tiles, dy * tiles)).xyz;
// x: the slope along the body, y: across the map (up the flank, or to the right over the belly and the back)
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - plain;
float3 n = normalize(V0 - V2 / metres * slope.x - V1 * slope.y) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
Nrm = n;
// an eye: wet, but not a mirror (at 0.08 it showed the lamps and the bright water over its whole dome)
Rough = eye > 0.5 ? 0.2 : lerp(surf.r, Skin.z, plain);
Spec = (eye > 0.5 ? 0.5 : 0.28) * loss.g;
Ao = lerp(surf.g, 1.0, plain);
return saturate(base * loss);
