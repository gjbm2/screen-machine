// Fish skin. Vertex colour: g thin membrane, b eye. The ORM texture's metallic marks guanine: tiny flat mirrors in the flank.
// Inputs: WP, Cam, Fwd, Near, UV, VC, BaseTex, NormalTex, OrmTex, UpTurn (the fish's back axis in the world, slice turn),
// Seed, Sheen (guanine strength, iridescence, fin light, gain). Outputs Nrm, Rough, Metal, Spec, Sss.
float path = aq.water_path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float3 base = BaseTex.Sample(BaseTexSampler, UV).rgb * Sheen.w * (0.90 + 0.20 * frac(Seed * 17.3));
float3 orm = OrmTex.Sample(OrmTexSampler, UV).rgb;
float3 tsn = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
float3 n = normalize(mul(tsn, Parameters.TangentToWorld)) * Parameters.TwoSidedSign;
// turn the normal with the bending slice
float3 up = normalize(UpTurn.xyz);
float sn, cs; sincos(UpTurn.w, sn, cs);
n = normalize(n * cs + cross(up, n) * sn + up * dot(up, n) * (1 - cs));
float3 v = normalize(Cam - WP);
float nv = saturate(dot(n, v));
float fin = saturate(VC.g), eye = step(0.5, VC.b);
float g = saturate(orm.b * Sheen.x) * (1 - fin) * (1 - eye);
// guanine is a stack of thin films: its colour runs from warm to blue-green as the flank turns away
float film = 6.2831853 * (0.55 + 1.15 * nv + 0.25 * Seed);
float3 hue = 1.0 + float3(cos(film), cos(film - 1.9), cos(film - 3.6)) * 0.45;
float3 silver = lerp(base * 1.4, float3(0.72, 0.78, 0.80), 0.55) * lerp(1.0, hue, Sheen.y);
base = lerp(base, silver, g);
base *= lerp(1.0, hue, Sheen.y * 0.35 * (1 - fin) * (1 - eye));
float3 loss = aq.tint(path);
Nrm = n;
Rough = eye > 0 ? 0.08 : lerp(clamp(orm.g, 0.30, 0.8), 0.27, g);
Metal = 0.80 * g;
Spec = eye > 0 ? 0.7 : 0.25 * loss.g;
Sss = saturate(base * fin * Sheen.z * loss);
return saturate(base * loss * lerp(1.0, 0.75, fin));
