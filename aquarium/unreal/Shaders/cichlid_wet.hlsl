// The cichlids' wet skin, laid over what the shared fish skin gives (aq_cichlid.py puts it between that and the material's pins). Under a bar lamp a fish is dark along
// the back, shines softly along the upper flank where it mirrors the bright water overhead, each scale catching it at its own slant; its fins let light through; its
// eye is a wet ball. Inputs: Base, Nrm0, Rough0, Spec0, Sss0, Glow0 (the shared skin's answers), WP, Cam, VC (g fin, b eye), UpTurn (the back's direction, the bent slice's
// turn), Warm (the lamps' colour and level), Wet (how much the scales stand out, how strong the sheen, how rough the skin, the colour that comes from inside it).
// Outputs: return (base colour), Nrm, Rough, Spec, Sss, Glow.
float3 v = normalize(Cam - WP), up = normalize(UpTurn.xyz);
float sn, cs; sincos(UpTurn.w, sn, cs);
float3 n0 = normalize(Parameters.TangentToWorld[2]) * Parameters.TwoSidedSign;              // the bare body, without its scales
n0 = normalize(n0 * cs + cross(up, n0) * sn + up * dot(up, n0) * (1.0 - cs));
float fin = saturate(VC.g), eye = step(0.5, VC.b), skin = (1.0 - fin) * (1.0 - eye);
float3 n = normalize(lerp(n0, Nrm0, lerp(1.0, Wet.x, skin)));
float top = dot(n0, up), nv = saturate(dot(n, v));
float3 base = Base * lerp(1.0, 0.40, smoothstep(0.20, 0.95, top) * skin) * (1.0 + 0.18 * smoothstep(0.2, 0.9, -top) * skin);
float3 r = reflect(-v, n), lit = Warm.rgb * Warm.w;
float sheen = skin * smoothstep(0.30, 0.95, r.z) * (0.10 + 0.60 * pow(1.0 - nv, 3.0)) * Wet.y;                      // the surface's light in the film of slime
float spark = eye * (1.4 * pow(saturate(dot(r, normalize(float3(-0.35, 0.0, 1.0)))), 60.0) + 0.05 * smoothstep(0.2, 0.9, r.z));
Nrm = n;
Rough = eye > 0.0 ? 0.06 : lerp(Rough0, Wet.z, skin);
Spec = eye > 0.0 ? 0.9 : lerp(Spec0, 0.42, skin);
Sss = Sss0 * 1.5;
Glow = Glow0 + lit * (lerp(1.0.xxx, base / max(max(base.r, max(base.g, base.b)), 0.02), 0.35) * sheen + spark) + base * Warm.w * (Wet.w * skin + 1.4 * Wet.w * fin);
return base;
