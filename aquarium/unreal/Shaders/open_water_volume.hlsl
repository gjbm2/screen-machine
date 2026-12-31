// The water as a volume in the engine's fog, which has one extinction for all colours: light scattered at a distance is dimmed here by the extra
// loss of its colour over it, which makes the result right for three. Inputs: WP, Cam, Fwd, Near. Out: Albedo (for the sun's shafts).
// In a storm (aq_open_water.Water(storm=...)) also the sea's maps SeaCaustic, SeaSlope: clouds of air that the breaking crests drive down.
float path = ow.water_path(WP, Cam, Fwd, Near);
float3 extra = exp(-(ow.loss() - @OW_FOG@) * path);
Albedo = saturate(float3(@OW_SHAFT@) * ow.daylight(ow.depth(WP * 0.01)) * extra);
float3 own = ow.veil(normalize(WP - Cam)) * ow.loss() * extra;
#if @OW_GOLDEN@
{
	// a low sun's shafts carry its colour near the surface, most looking towards it; a few metres down the water has taken the red. The water itself stays blue
	float t = saturate(dot(normalize(WP - Cam), ow.to_sun()));
	t *= t;
	Albedo = ow.golden(Albedo, 1.2 * t * t * exp(-max(ow.depth(WP * 0.01), 0.0) / 4.0));
}
#endif
#if @OW_STORMY@
{
	// under the white water of a gale, a metre or two down: torn clouds of bubbles that scatter the light from above, milky white, and rise and thin out.
	// From below the breaking sea is a ceiling of them, thinning downwards; in a real gale they reach 10 m and more (echosounder and lidar work on storm seas)
	float3 q = WP * 0.01;
	float under = max(ow.depth(q), 0.0);
	float shape = smoothstep(0.45, 0.8, ow.noise(q * float3(0.8, 0.8, 1.5) + float3(0.0, 0.0, -0.22 * ow.clock)) * 0.65 + ow.noise(q * 2.3 + float3(0.0, 0.0, -0.5 * ow.clock)) * 0.35);
	float air = ow.storm * saturate(0.08 + 1.6 * ow.whitewater(SeaSlope, SeaSlopeSampler, q.xy, 1.5)) * exp(-under / 1.6) * shape;
	own += air * 0.45 * ow.lum3(ow.veil(float3(0, 0, 1))) * float3(0.9, 1.0, 1.0) * ow.daylight(under) * extra;
	Albedo = saturate(Albedo + air * 0.02 * extra);
}
#endif
return own;
