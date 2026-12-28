// The sun's light function: the moving light on everything that stands or swims in it, and the shafts in the fog. Clamped at 1 by the engine, so it is
// carried at a fraction. The engine makes the fog's copy in a pass of its own, which has LIGHT_TYPE 3, on one plane far down the light.
// Inputs: WP, Cam, Clear (the caustics' share), Rays; SeaCaustic, SeaSlope.
float3 p = WP * 0.01;
float v;
#if defined(LIGHT_TYPE) && LIGHT_TYPE == 3
	// a beam is one of the caustics' own bright lines, where a broader patch of the sea is gathering light too
	float2 q = ow.sun_foot(p);
	float fine = SMSeaCaustic(SeaCaustic, SeaCausticSampler, q, 3.0, @OW_RAY_FINE@).g, wide = SMSeaCaustic(SeaCaustic, SeaCausticSampler, q, 3.0, 0.6).g;
	v = lerp(1.0, min(max(fine * wide - @OW_RAY_FROM@, 0.0) * @OW_RAY_GAIN@, 4.0), Rays);
#else
	float d = ow.depth(p);
	float c = dot(ow.caustic(SeaCaustic, SeaCausticSampler, SeaSlope, SeaSlopeSampler, p, length(WP - Cam) * 0.01 * 0.0007), 1.0 / 3.0);
	c = c < 2.0 ? c : 2.0 + 2.0 * (1.0 - exp(-0.5 * (c - 2.0)));                     // the brightest hearts keep their shape under the clamp
	v = lerp(1.0, c, Clear) * (d > 0 ? ow.dimming(d) : ow.dimming(0));
#endif
#if @OW_STORMY@
	// a storm: the overcast takes most of the sun, and the white water over the way it comes in takes more, in patches that go with the sea
	v *= (1 - 0.65 * ow.storm) * (1 - 0.7 * ow.storm * ow.whitewater(SeaSlope, SeaSlopeSampler, ow.sun_foot(p), 0.6));
#endif
return saturate(v / @OW_CARRIED@).xxx;
