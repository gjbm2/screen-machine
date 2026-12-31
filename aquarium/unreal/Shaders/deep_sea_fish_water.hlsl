// What fish_skin.hlsl asks of the water, for a small fish in the deep sea's lamps (fins_tank_water.hlsl is the tanks'). What its silver mirrors: the
// nearest bright lamp, small, and black water all round with a trace of blue. Its colour lost on the way to the eye beyond the engine's fog: tint.
// Inputs: WP (cm), Cam (cm), Lamps (the lamps' level 0..1, MPC_DeepSea), Water (the water's own light, linear, and how bright the lamp shows in silver).
// Follows deep_sea_water.hlsl (struct DSW).
struct AQ {
	float4 sun, sky;
	float4 water;
	float path;
	float3 to_sun() { return sun.xyz; }
	float3 veil(float3 dir) { return water.rgb * (0.4 + 0.6 * smoothstep(-0.6, 0.8, dir.z)); }
	float water_path(float3 wp_cm, float3 cam_cm, float3 fwd, float near_cm) { return path; }
	float3 tint(float p) { DSW w; return w.tint(2.0 * p); }                           // the lamps hang near the eye: there and back
	float hash(float2 p) { float3 q = frac(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return frac((q.x + q.y) * q.z); }
	float3 lum3(float3 c) { float l = dot(c, float3(0.2126, 0.7152, 0.0722)); return float3(l, l, l); }
};
AQ aq;
{
	DSW w;
	float3 p = w.scene(WP);
@NEAREST@
	aq.sun = float4(normalize(best - p), Water.w * Lamps);
	aq.sky = float4(1.0, 1.0, 1.0, 0.0);
	aq.water = float4(Water.rgb * Lamps, 0.0);
	aq.path = w.beyond(WP, Cam);
}
