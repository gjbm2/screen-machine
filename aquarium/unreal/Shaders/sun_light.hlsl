// The sun's light function: the caustics on every surface, and the shafts in the fog. The engine draws the fog's copy
// on one plane tens of metres down the light, which is how the two are told apart. Carried at a fraction, being clamped to 0..1.
// Inputs: WP (cm), Cam (cm), Time, Caustics, Rays.
float3 p = WP * 0.01;
float depth = @SURFACE_M@ - p.z;
float2 q = aq.sun_foot(p);
float v;
if (depth > 14.0) {
	float s = aq.caustic(q, 3.0, Time, 0.16, 0.30).g;
	float wide = aq.caustic(q * 0.37 + 7.0, 3.0, Time * 0.6, 0.16, 0.45).g;
	v = lerp(1.0, min(max(s * wide - 0.85, 0.0) * 3.0, 4.0), Rays);
} else {
	depth = max(depth, 0.3);
	float c = dot(aq.caustic(q, depth, Time, aq.soft(depth, length(WP - Cam) * 0.01), 0.30), 1.0 / 3.0) / 0.95;
	v = lerp(1.0, c, Caustics) * exp(-0.06 * (depth - 3.0));
}
return saturate(v / @LF_GAIN@).xxx;
