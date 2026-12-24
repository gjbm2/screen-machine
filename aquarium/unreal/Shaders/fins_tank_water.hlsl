// What fish_skin.hlsl asks of the water, for a fish inside a lamp-lit tank (the reef's own is aq.hlsl). The tank shell takes the water's colour out
// afterwards, one sheet for everything, so nothing is lost here. What silver mirrors in a tank: the lamp, small and very bright; the shivering
// surface round it, bright straight above and a mirror of the tank itself further out; the walls; the pale bed.
// Inputs: LampA, LampB (each tank's own lamp as drawn: x y z cm, and half its length along y), Room (how bright the surface, the walls, the bed and
// the lamp show in silver), Warm (the lamps' colour, and their level 0..1), WP.
struct AQ {
	float4 sun, sky;
	float4 room, warm;
	float3 to_sun() { return sun.xyz; }
	float3 veil(float3 dir) {
		float above = smoothstep(0.55, 0.85, dir.z), bed = smoothstep(-0.05, -0.55, dir.z);
		float c = lerp(lerp(room.y * (0.55 + 0.45 * smoothstep(-0.3, 0.6, dir.z)), room.z, bed), room.x, above);      // inside 48.6 degrees of straight up the surface is a window
		return warm.rgb * (c * warm.w);
	}
	float water_path(float3 wp_cm, float3 cam_cm, float3 fwd, float near_cm) { return 0.0; }
	float3 tint(float path) { return float3(1.0, 1.0, 1.0); }
	float hash(float2 p) { float3 q = frac(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return frac((q.x + q.y) * q.z); }
	float3 lum3(float3 c) { float l = dot(c, float3(0.2126, 0.7152, 0.0722)); return float3(l, l, l); }
};
AQ aq;
{
	float4 lamp = abs(WP.y - LampA.y) - LampA.w <= abs(WP.y - LampB.y) - LampB.w ? LampA : LampB;
	float3 to = float3(lamp.xy, lamp.z) - WP;
	to.y = clamp(WP.y, lamp.y - lamp.w, lamp.y + lamp.w) - WP.y;             // a bar: its nearest place
	aq.sun = float4(normalize(to), Room.w * Warm.w);
	aq.sky = float4(1.0, 1.0, 1.0, 0.0);
	aq.room = Room;
	aq.warm = Warm;
}
