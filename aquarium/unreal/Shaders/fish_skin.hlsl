// Fish skin. Vertex colour: g thin membrane, b eye. The ORM texture's metallic marks guanine: tiny flat mirrors in the flank.
// Inputs: WP, Cam, Fwd, Near, UV, VC, BaseTex, NormalTex, OrmTex, UpTurn (the fish's back axis in the world, slice turn),
// Seed, LP (cm on the still fish, 100 long: x along it, z its back), Sheen (guanine strength, iridescence, fin light, gain). Outputs Nrm, Rough, Metal, Spec, Sss, Glow.
float path = aq.water_path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float3 base = BaseTex.Sample(BaseTexSampler, UV).rgb * Sheen.w * (0.90 + 0.20 * frac(Seed * 17.3));
base = max(lerp(aq.lum3(base), base, 1.18), 0);                    // the water takes colour before the glass does
float3 orm = OrmTex.Sample(OrmTexSampler, UV).rgb;
float3 tsn = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
float3 n = normalize(mul(tsn, Parameters.TangentToWorld)) * Parameters.TwoSidedSign;
// turn the normal with the bending slice
float3 up = normalize(UpTurn.xyz);
float sn, cs; sincos(UpTurn.w, sn, cs);
n = normalize(n * cs + cross(up, n) * sn + up * dot(up, n) * (1 - cs));
float3 v = normalize(Cam - WP);
float fin = saturate(VC.g), eye = step(0.5, VC.b), skin = (1 - fin) * (1 - eye);
float g = saturate(orm.b * Sheen.x) * skin;
// scales, some forty to a body: each lies at its own slight angle, so a turning flank glitters scale by scale and not as one sheet
float2 sc = LP.xz * float2(0.42, 0.50);
sc.x += 0.5 * frac(floor(sc.y) * 0.5) * 2;
float2 cell = floor(sc), in_ = frac(sc) - float2(0.35, 0.5);
float seen = saturate(1.6 - 2.2 * max(fwidth(LP.x), fwidth(LP.z)) * 0.5) * skin;
float tilt = aq.hash(cell + floor(Seed * 97)) - 0.5, side = aq.hash(cell.yx + 31) - 0.5;
n = normalize(n + (up * tilt + cross(up, n) * side) * (0.10 + 0.34 * g) * seen);
float edge = smoothstep(0.34, 0.62, length(in_)) * seen;
base *= 1 - 0.16 * edge;
float nv = saturate(dot(n, v));
// Silver is not a lamp but a mirror hung upright: it shows the water's own light from wherever it faces. Level, a flank shows the water
// behind the viewer and almost melts into the blue; rolled a little it turns brighter or darker than its neighbour's; rolled far, it shows
// the sky's window and the sun, the whole side at once.
float back = smoothstep(0.30, 0.75, dot(n, up)) * skin;                                  // and the back is dark, seen from above
float mirror = g * (1 - back);
float3 plane = normalize(n - up * dot(n, up) * 0.60);
float3 r = reflect(-v, plane);
float3 room = aq.veil(r) + float3(0.55, 0.85, 1.0) * (1.10 * aq.sky.w * smoothstep(0.50, 0.85, r.z));
float glint = saturate(dot(r, aq.to_sun()));
room += float3(1.0, 0.96, 0.88) * (aq.sun.w * (1.6 * pow(glint, 14) + 5.0 * pow(glint, 90)));
// guanine is a stack of thin films: its colour runs from warm to blue-green as the flank turns away
float film = 6.2831853 * (0.55 + 1.15 * nv + 0.25 * Seed + 0.10 * tilt * seen);
float3 hue = 1.0 + float3(cos(film), cos(film - 1.9), cos(film - 3.6)) * 0.45;
base *= lerp(1.0, hue, Sheen.y * 0.45 * skin) * lerp(1.0, 0.50, back * saturate(orm.b * 2));
float3 stain = saturate(base * 1.5 / max(dot(base, float3(0.2126, 0.7152, 0.0722)) * 1.5, 0.05));       // stripes show in the silver too
float3 loss = aq.tint(path);
Glow = room * lerp(1.0, stain, 0.55) * lerp(1.0, hue, Sheen.y) * (0.80 * mirror) * loss;
base *= 1 - 0.55 * mirror;
Nrm = n;
Rough = eye > 0 ? 0.08 : lerp(clamp(orm.g, 0.30, 0.8), 0.40, g);
Metal = 0;
Spec = eye > 0 ? 0.7 : 0.25 * loss.g;
Sss = saturate(base * fin * Sheen.z * loss);
return saturate(base * loss * lerp(1.0, 0.75, fin));
