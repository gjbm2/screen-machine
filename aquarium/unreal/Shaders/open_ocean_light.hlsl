// The open ocean's light by direction: what a small mirror held at that angle would show. One formula for the fish, and for the sea behind them until the
// scene's own water is in. It is already blurred by the half-width of a fish's flank (about 20 degrees), so a flash is a whole side and not a point.
// Directions in Unreal's axes, z up, unit. Numbers: open_ocean_fish.LIGHT (aquarium/tools), pasted in by aq_open_ocean.code().
struct OceanLight {
	// the water itself: dark below, bright above, in proportion for every step up; brighter towards the sun
	float3 water(float3 d) {
		return float3(@OO_LEVEL@) * exp(@OO_UP@ * min(d.z, 0.6) + @OO_SIDE@ * dot(d.xy, float2(@OO_SUNWARD@)));
	}
	// and what comes through the surface: the sky's round window, and the sun spread by the waves
	float3 room(float3 d) {
		float sun = saturate(dot(d, float3(@OO_SUN@)));
		return water(d) + float3(@OO_SKY@) * smoothstep(0.25, 0.90, d.z) + float3(@OO_SUNLIGHT@) * pow(sun, @OO_SPREAD@);
	}
	// what falls on something dull that faces d
	float3 falls(float3 d) { return lerp(float3(@OO_BELOW@), float3(@OO_ABOVE@), (0.5 + 0.5 * d.z) * (0.5 + 0.5 * d.z)); }
	// light that is left after that many metres of water
	float3 loss(float m) { return exp(-float3(@OO_LOSS@) * m); }
	// the open sea, looking along d with nothing in the way: it brightens quickly towards the surface near by
	float3 sea(float3 d) { return float3(@OO_LEVEL@) * exp(@OO_SEEN@ * clamp(d.z, -0.45, 0.30) + @OO_SIDE@ * dot(d.xy, float2(@OO_SUNWARD@))); }
	// and as much of it as stands before something that many metres off
	float3 veil(float3 d, float m) { return sea(d) * (1 - exp(-@OO_HAZE@ * m)); }
} oo;
// what open_ocean_fish_skin.hlsl asks of any water (open_ocean_fish_water.hlsl answers from the scene's own)
#define FISH_ROOM(d) oo.room(d)
#define FISH_FALLS(d) oo.falls(d)
#define FISH_BEHIND(d) oo.water(d)
#define FISH_SEEN(c, d, path) ((c) * oo.loss(path) + oo.veil(d, path))
