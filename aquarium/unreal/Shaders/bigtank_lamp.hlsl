// The lamps' light function: the net of light on the animals and the floor, and soft beams in the water. The engine draws the fog's copy on one
// plane tens of metres down the light: that is how the two are told apart. Carried at 1 / BT_GAIN, being clamped to 0..1. Inputs: WP, Time.
float3 p = WP * 0.01, to = float3(@BT_TO_LAMP@);
float depth = @BT_DEEP@ - p.z;
float2 q = p.xy + to.xy * (depth / to.z);
float v;
if (depth > 9.0) {
	float s = bt.noise(q * 0.9 + Time * 0.05) * 0.65 + bt.noise(q * 2.4 - Time * 0.07 + 7.0) * 0.35;
	v = max(s - 0.45, 0.0) * 5.0;
} else {
	float c = bt.caustic(q, max(depth, 0.3), Time);
	c = c < 1.8 ? c : 1.8 + 1.4 * (1.0 - exp((1.8 - c) / 1.4));          // the brightest knots keep their shape under the clamp
	v = lerp(1.0, c, 0.65);
}
return saturate(v / @BT_GAIN@).xxx;
