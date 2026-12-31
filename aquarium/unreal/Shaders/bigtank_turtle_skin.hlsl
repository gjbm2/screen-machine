// The green turtle's skin. Inputs: WP, Cam, Fwd, Near; UV (the one sheet, in quarters: shell above, shell below, flippers, head); VC (rgb the
// colour of a plain part, as its square root; a the point's KIND / 7, as bigtank_turtle_move reads it: 5 lids, 6 claw, 7 eyeball are plain);
// ColourTex, NormalTex (the relief's slopes), SurfTex (r roughness, g cavity, b how thin: the front flippers' blades only); GrainTex (tileable,
// slopes); V0 V1 V2 from bigtank_turtle_move (the normal, and the surface's directions along the sheet's u and v, in the world);
// LP (the point at rest in the mesh's own space, cm: the eye is drawn from it); Skin (relief, grain, light through the blades, gain); Wet (the skin's specular, the eye's, the eye's roughness, unused): under water horn and
// the eye's front are near the water's own index, so both shine far less than in air (0.32 and 0.7 read as wet plastic).
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float kind = VC.a * 7.0;
float plain = step(4.5, kind), eye = step(6.5, kind);
float3 base = lerp(ColourTex.Sample(ColourTexSampler, UV).rgb, VC.rgb * VC.rgb, plain) * Skin.w;
// The eye, drawn from the point's own place in the eye's frame (bigtank_export_turtle.eye_frame; the left eye is the right one's mirror).
// The ball: a dark brown iris streaked from the middle, darker at its rim, round a black pupil a little wider than high. The lids: a smooth
// pale ring read as rubber round a hole; in the photographs only their inner edge is pale, and the rest is as dark as the plates beside it
// and folded across.
float lidp = step(4.5, kind) * (1.0 - step(5.5, kind));
if (eye + lidp > 0.5) {
	float3 ep = float3(abs(LP.y), LP.z, -LP.x) * 0.01 - float3(@TU_EYE_C@);
	float3 eo = float3(@TU_EYE_OUT@), e1 = float3(@TU_EYE_E1@);
	float2 q = float2(dot(ep, e1), dot(ep, cross(eo, e1)));
	float ang = atan2(q.y, q.x);
	if (eye > 0.5) {
		float streak = 0.5 + 0.5 * sin(ang * 19.0 + 3.0 * sin(ang * 5.0));
		float3 iris = float3(0.060, 0.037, 0.017) * (0.65 + 0.7 * streak) * (1.0 - 0.65 * smoothstep(0.011, 0.018, length(q)));
		base = lerp(float3(0.004, 0.004, 0.004), iris, smoothstep(0.85, 1.15, length(q / float2(0.0080, 0.0062))));
		// deep set under a heavy upper lid: the light is from above, and the lid's shade lies over the upper part of the ball (third round)
		base *= lerp(1.0, 0.20, smoothstep(-0.0015, 0.0055, q.y));
	} else {
		float rho = length(q / float2(0.0240, 0.0165));
		float fold = 0.5 + 0.5 * sin(ang * 23.0 + 4.0 * sin(ang * 3.0) + rho * 9.0);
		// the pale inner edge is the lower lid's; the upper one is heavy and dark to its edge (a pale ring all round read as drawn)
		float low = smoothstep(0.004, -0.004, q.y);
		// (24 Dec, beside iNaturalist 130847742 and 20743500: heavy PALE lids, tan and creased, only their edge at the ball dark. Dark all over, the eye was a hole)
		float3 inner = lerp(float3(0.035, 0.026, 0.018), float3(0.22, 0.165, 0.10), 0.10 + 0.60 * low);
		base = lerp(inner, float3(0.36, 0.265, 0.155), smoothstep(0.80, 1.00, rho)) * (0.62 + 0.55 * fold);
	}
}
float3 surf = SurfTex.Sample(SurfTexSampler, UV).rgb;
// a seam is sunk and holds dirt: darker by its own colour as well as by the light it loses
base *= lerp(1.0, surf.g * surf.g, 0.65 * (1.0 - plain));
// the shell above (the sheet's first quarter) is horn, a little glossier than the wet-matt skin
float shell = step(UV.x, 0.5) * step(UV.y, 0.5) * (1.0 - plain);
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
Rough = eye > 0.5 ? Wet.z : lerp(lerp(max(surf.r, 0.58), clamp(surf.r * 0.85 + 0.30 * (bt.noise(UV * 90.0) - 0.45) + 0.20 * (bt.noise(UV * 23.0) - 0.5), 0.42, 0.92), shell), 0.55, plain);
Spec = (eye > 0.5 ? Wet.y : Wet.x * lerp(1.0, 1.35 - 1.1 * saturate((surf.r - 0.40) * 2.2), shell)) * loss.g;     // where a matt film lies on the horn it hardly shines at all
Ao = lerp(surf.g * surf.g, 1.0, plain);
Sss = saturate(base * surf.b * (1.0 - plain) * Skin.z * loss);
return saturate(base * loss);
