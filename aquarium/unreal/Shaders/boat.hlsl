// The boat's skin: painted planks, worn; lit by the engine like the reef, and at the very edge of the water by the sky itself.
// Inputs: WP, Cam, Fwd, Near, UV, VC, LP, BaseTex, NormalTex, OrmTex, SeaWake, SeaMove, S0, Phase, Bright (paint, ambient). Outputs Nrm, Rough, Spec, Ao, Glow.
float path = aq.water_path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float3 base = BaseTex.Sample(BaseTexSampler, UV).rgb * Bright.x;
float3 orm = OrmTex.Sample(OrmTexSampler, UV).rgb;
FSMBoat b = SMWakeBoat(SeaWake);
float3 n = normalize(mul(UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz, Parameters.TangentToWorld)) * Parameters.TwoSidedSign;
if (VC.r > 0.5) {                                                // the blades have turned, their mesh's normals have not
	float s, c;
	sincos(b.Turn, s, c);
	float3 right = float3(-b.Ahead.y, b.Ahead.x, 0);
	float y = dot(n, right), z = n.z;
	n += right * (y * c - z * s - y) + float3(0, 0, y * s + z * c - z);
}
// how far under the water this is, here and now: just outside the hull, where the wave map holds the water and not the hull's dent
float2 p = WP.xy * 0.01;
float up = WP.z * 0.01 - @SURFACE_M@, deep = 1;
if (up > -0.4) {
	float2 q = SMWakeLocal(b, p);
	p += 0.10 * sign(q.y) * float2(-b.Ahead.y, b.Ahead.x);
	float4 w = SMWakeHolds(b, p) ? SeaWake.SampleLevel(SeaWakeSampler, float3(p / SM_WAKE_M, 0), 0) : 0;
	deep = max(SMWakeSeaMove(SeaMove, SeaMoveSampler, p, 0.04, w.w).z + SMSeaSwell(SeaMove, p, S0, Phase).x + w.x - up, 0);
}
float3 loss = aq.tint(path);
Glow = base * float3(0.8, 1.0, 1.05) * (0.9 * exp(-deep / 0.018) + Bright.y) * aq.sky.rgb * aq.sky.w * loss;
Nrm = normalize(n);
Rough = clamp(orm.g, 0.35, 1.0);
Spec = 0.25 * loss.g;
Ao = orm.r;
return saturate(base * loss);
