// The lamps' light function: the net of light on the animals and the floor, and the shafts in the water. The engine draws the fog's copy on one
// plane tens of metres down the light: that is how the two are told apart. Carried at 1 / BT_GAIN, being clamped to 0..1. Inputs: WP, Time.
// The lamps stand in pools (bt.lamps) over the front of the tank (bt.front), a weak flood (BT_FLOOD) behind: the light is strong under them and
// weak between and beyond, on things and in the water alike, so an animal passes through light and shade and the water has shafts. BT_NET: how much of the net (the rest is even light), how much larger than the waves make
// it, how much softer. BT_FALL: the light just under the surface and what each metre of depth takes (the water's share of that is in
// bigtank_water.hlsl: the fog's plane has no depth).
float3 p = WP * 0.01, to = float3(@BT_TO_LAMP@), net = float3(@BT_NET@);
float2 fall = float2(@BT_FALL@);
float depth = @BT_DEEP@ - p.z;
float2 q = p.xy + to.xy * (depth / to.z);
float pool = bt.lamps(q), spots = @BT_FLOOD@ + bt.front(q.x) * (0.35 + 1.5 * pool);          // the flood everywhere; under the spots up to 2
float v;
if (depth > 9.0) {
	float s = bt.noise(q * 0.9 + Time * 0.05) * 0.65 + bt.noise(q * 2.4 - Time * 0.07 + 7.0) * 0.35;
	v = spots * (0.45 + 1.1 * smoothstep(0.35, 0.70, s));               // the shafts: narrow, and 1 to 3.4 across a gap
} else {
	float c = bt.caustic(q / net.y, max(depth, 0.3) * net.z, Time * 0.8);
	c = c < 1.8 ? c : 1.8 + 1.4 * (1.0 - exp((1.8 - c) / 1.4));          // the brightest knots keep their shape under the clamp
	v = lerp(1.0, c, net.x) * spots * fall.x * exp(-fall.y * max(depth, 0.0));
}
return saturate(v / @BT_GAIN@).xxx;
