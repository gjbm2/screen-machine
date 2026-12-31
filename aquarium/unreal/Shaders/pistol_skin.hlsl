// A shrimp's shell, after aq. Spin: how far that piece has been turned (axis times angle, world). VC.b 1 = a thin blade the light comes through.
float path = aq.water_path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float3 base = BaseTex.Sample(BaseTexSampler, UV).rgb * (0.92 + 0.16 * frac(Seed * 17.3));
base = max(lerp(aq.lum3(base), base, 1.15), 0);                    // the water takes colour before the glass does
float3 orm = OrmTex.Sample(OrmTexSampler, UV).rgb;
float3 n = normalize(mul(UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz, Parameters.TangentToWorld)) * Parameters.TwoSidedSign;
float turn = length(Spin);
if (turn > 1e-3) {
	float3 k = Spin / turn;
	float sn, cs; sincos(turn, sn, cs);
	n = normalize(n * cs + cross(k, n) * sn + k * (dot(k, n) * (1 - cs)));
}
float3 loss = aq.tint(path);
float thin = step(0.9, VC.b), graze = 1 - saturate(dot(n, normalize(Cam - WP)));
base *= lerp(0.55, 1.0, orm.r);
Glow = 0;
Nrm = n;
Rough = clamp(orm.g, 0.22, 0.8);
Spec = 0.45 * loss.g;
Sss = saturate(base * (0.10 + 0.45 * thin + 0.30 * graze * graze) * loss);      // the shell's edge lets light through
return saturate(base * loss * lerp(1.0, 0.8, thin));
