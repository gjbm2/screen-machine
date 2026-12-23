// The start of every reef pixel shader. Inputs shared by all: WP (cm, without sway), Cam, Fwd, Near, Time, Rand
// (per instance 0..1), UV, VC, BaseTex, NormalTex, OrmTex, DetailTex (rg slope, b height, a pit), NoiseTex
// (r clouds, g grain, b blotches, a fibres). Outputs besides the base colour: Nrm (world), Rough, Spec, Ao, Sss.
float3 p = WP * 0.01;
float path = aq.water_path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;                                                    // the bounce light's cache is not seen through water
#endif
float near01 = saturate(1.25 - path / 5.0);                    // close enough for polyps and grains
float3x3 tb = Parameters.TangentToWorld;
float3 vn = normalize(tb[2]);
float3 bw = pow(abs(vn), 6); bw /= bw.x + bw.y + bw.z;
float3 to_sun = aq.to_sun();
