// The sun's light function: the caustics on every surface, and the shafts in the fog. The engine draws the fog's copy
// on one plane tens of metres down the light, which is how the two are told apart. Carried at a fraction, being clamped to 0..1.
// Inputs: WP (cm), Cam (cm), Caustics, Rays; SeaCaustic.
float3 p = WP * 0.01;
float depth = @SURFACE_M@ - p.z;
float2 q = aq.sun_foot(p);
float v;
if (depth > 14.0) {
	// the beams are the caustics' own bright lines, a hand wide, where a broader patch of the sea is gathering light too
	float s = SMSeaCaustic(SeaCaustic, SeaCausticSampler, q, 3.0, 0.09).g, wide = SMSeaCaustic(SeaCaustic, SeaCausticSampler, q, 3.0, 0.6).g;
	v = lerp(1.0, min(max(s * wide - @RAY_FROM@, 0.0) * @RAY_GAIN@, 4.0), Rays);
} else {
	depth = max(depth, 0.3);
	float c = dot(SMSeaCaustic(SeaCaustic, SeaCausticSampler, q, depth, length(WP - Cam) * 0.01 * 0.0007), 1.0 / 3.0);
	c = c < 2.0 ? c : 2.0 + 2.0 * (1.0 - exp(-0.5 * (c - 2.0)));                 // the brightest hearts keep their shape under the clamp
	v = lerp(1.0, lerp(1.0, c, @CAUSTIC@), Caustics) * exp(-0.06 * (depth * 0.866 / aq.to_sun().z - 3.0));      // the way down is longer under a low sun
}
return saturate(v / @LF_GAIN@).xxx;
