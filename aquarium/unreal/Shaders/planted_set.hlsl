// The planted view's set: wood, leaf litter and sand (aquarium/tools/planted_set.py), the living plants and the stones (planted_green.py). A Custom node: returns the base colour.
// In: Kind (0 wood, 1 leaves, 2 sand, 3 a plant's leaves, 4 stone), UV, Id (UV1: wood: its own tone, how thick it is; leaves: its own number, how long it has lain;
//     a plant: its own number, which plant (0 Anubias, 1 Java fern, 2 stems, 3 carpet, 4 moss, 5 bushes)), VC (wood: how scoured and pale,
//     how much dust and algae, open to the light, 1 less where two limbs meet; leaves: how long it has lain, its own shade, open, dust; sand: crumbs and mulm, slow shade, open, sand (0: dark soil);
//     a plant: how young and pale, brown or a red tip, open; stone: its own tone, a crevice, open). A plant's UV is across its leaf and along it, not a tile.
//     A stone takes the sand's maps at its own scale for its grain.
//     BaseTex (sRGB), NormalTex (normal), OrmTex (linear: cavity, roughness).
// Out: Nrm (world), Rough, Spec, Ao, Sss (light that comes through a leaf).
float3 base = BaseTex.Sample(BaseTexSampler, UV).rgb, orm = OrmTex.Sample(OrmTexSampler, UV).rgb;
float3 tsn = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
float lum = dot(base, float3(0.2126, 0.7152, 0.0722));
Rough = orm.g;
Spec = 0.30;
Sss = float3(0.0, 0.0, 0.0);
if (Kind < 0.5) {
	// the same skin once more, a third as fine, breaks its repeat
	float3 big = BaseTex.Sample(BaseTexSampler, UV * float2(1.0, 0.31) + float2(0.43, 0.27)).rgb;
	base *= lerp(1.0, dot(big, float3(0.2126, 0.7152, 0.0722)) / 0.10, 0.40);
	base = lerp(float3(0.088, 0.058, 0.036), lerp(float3(lum, lum, lum) * float3(1.10, 1.0, 0.86), base, 0.72), 0.70);                                  // waterlogged: greyer and less streaked than dry
	base *= lerp(float3(0.50, 0.45, 0.42), float3(1.95, 1.90, 1.78), VC.r * VC.r) * lerp(0.82, 1.14, Id.x);                 // soaked and dark beneath, scoured above
	float3 dust = float3(0.105, 0.085, 0.042) * (0.6 + 2.6 * lum);
	float settled = saturate(VC.g * 1.25 - 0.55 * lum / 0.18 + 0.35 * (1.0 - orm.r));
	base = lerp(base, dust, settled * 0.72);
	base *= lerp(0.35, 1.0, VC.a);
	Rough = lerp(Rough, 0.92, settled);
} else if (Kind < 1.5) {
	float old = VC.r, own = frac(Id.x * 7.31);
	float3 tint = lerp(float3(1.02, 0.98, 0.88), float3(0.34, 0.31, 0.30), old);                                          // fresh ones tan, old ones soaked nearly black
	tint *= own < 0.12 ? float3(1.25, 0.96, 0.80) : own > 0.80 ? float3(1.35, 1.42, 1.32) : float3(1.0, 1.0, 1.0);                  // some red, a few paled to straw
	base = lerp(float3(lum, lum, lum) * float3(1.16, 0.98, 0.76), base, 0.62) * tint * lerp(0.78, 1.22, VC.g);
	base = lerp(base, float3(0.090, 0.066, 0.036) * (0.7 + 1.6 * lum), saturate(VC.a * 1.2 - 0.45) * 0.60);                // mulm
	Rough = saturate(orm.g + 0.15 * VC.a);
	Sss = base * 0.55 * (1.0 - 0.7 * old);
	Spec = 0.35;
} else if (Kind < 2.5) {
	base *= float3(1.22, 1.24, 1.26) * lerp(0.90, 1.08, VC.g);                                                                         // wet and lit through the glass it is nearly cream
	base = lerp(base, float3(0.085, 0.058, 0.032) * (0.5 + 1.2 * orm.r), smoothstep(0.35, 0.95, VC.r + 0.35 * (0.6 - orm.r)) * 0.62);
	base = lerp(float3(0.034, 0.027, 0.020) * (0.6 + 0.8 * orm.r), base, VC.a);                                                    // VC.a below 1: the green tank's dark aqua soil, its grains from the same map
	Rough = lerp(0.85, Rough, VC.a);
} else if (Kind < 3.5) {
	// living leaves: each plant its own green, deep and old or pale and new; a lighter midrib; Anubias glossy; light comes through them all
	float own = frac(Id.x * 7.31);
	float3 deep = Id.y < 0.5 ? float3(0.030, 0.088, 0.020) : Id.y < 1.5 ? float3(0.022, 0.060, 0.016) : Id.y < 2.5 ? float3(0.050, 0.140, 0.030)
	            : Id.y < 3.5 ? float3(0.060, 0.170, 0.026) : Id.y < 4.5 ? float3(0.042, 0.105, 0.014) : float3(0.050, 0.150, 0.030);
	float3 young = deep * float3(3.4, 2.6, 1.7);
	base = lerp(deep, young, VC.r) * (0.80 + 0.40 * own);
	float3 tip = Id.y > 1.5 && Id.y < 2.5 ? float3(0.30, 0.07, 0.05) : float3(0.11, 0.075, 0.030);                // a stem plant's red top; elsewhere brown and algae
	base = lerp(base, tip, saturate(VC.g) * 0.8);
	float rib = exp(-pow((UV.x - 0.5) / 0.07, 2.0)) * smoothstep(0.0, 0.15, UV.y) * (1.0 - smoothstep(0.75, 1.0, UV.y));
	base *= 1.0 + 0.35 * rib * (Id.y < 1.5 ? 1.0 : 0.4);
	Rough = Id.y < 0.5 ? 0.26 : Id.y < 1.5 ? 0.38 : 0.50;
	Spec = Id.y < 0.5 ? 0.50 : 0.35;
	Sss = base * (Id.y < 1.5 ? 0.6 : 1.3);
	orm = float3(1.0, Rough, 0.0);
	tsn = float3(0.0, 0.0, 1.0);
} else {
	// stone: grey-blue, pitted; its grain from the sand's map at a stone's scale
	float3 g = lerp(float3(0.040, 0.043, 0.048), float3(0.15, 0.155, 0.165), VC.r * 0.6 + 0.4 * saturate(lum / 0.35));      // run 5: the film's are dark
	base = g * lerp(1.0, 0.35, VC.g);
	Rough = lerp(0.62, 0.85, VC.g);
	Spec = 0.35;
}
Ao = saturate(VC.b * 1.35) * lerp(0.55, 1.0, orm.r);
Nrm = normalize(mul(tsn, Parameters.TangentToWorld)) * Parameters.TwoSidedSign;
return base;
