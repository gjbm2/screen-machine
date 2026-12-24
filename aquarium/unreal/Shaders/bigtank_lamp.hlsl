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
	// Two nets from the same waves at the same moment. The broad soft one reaches the sand (BT_NET: its strength there; it is nearly twice that
	// at 2 m). The fine one is the dapple that crawls over a back near the surface (BT_DAPPLE: its strength at the top, its cells against the
	// waves' own, how fast it comes to a focus; BT_DAPPLE_DEPTH: the depths, m, between which it goes out): cells of 10 to 30 cm, strong and
	// sharp in the top metre. An animal carried none of it (24 Dec), which is much of why the tank read flat
#define KNOTS(c) ((c) < 1.8 ? (c) : 1.8 + 1.4 * (1.0 - exp((1.8 - (c)) / 1.4)))      // the brightest knots keep their shape under the clamp
	float dd = max(depth, 0.0);
	float3 dap = float3(@BT_DAPPLE@);
	float2 gone = float2(@BT_DAPPLE_DEPTH@);
	// not one net everywhere (owner, 24 Dec: "a tiny bit more character"; that morning: "a bit overdone", so no brighter): where the skin above is lively
	// the waves draw the light into thin lines, where it is calm it lies in soft wide patches, and both wander (bt.lively). BT_LINES: what the net
	// takes from calm to lively: its strength, how far it is focused, how soft its lines are
	float live = bt.lively(q, Time);
	float4 ln = float4(@BT_LINES@);
	float2 sf = float2(@BT_LINES_SOFT@);
	float force = lerp(ln.x, ln.y, live), sharp = lerp(ln.z, ln.w, live), soft = lerp(sf.x, sf.y, live);
	float c = bt.caustic(q / net.y, max(dd, 0.3) * net.z * sharp, Time * 0.8, soft);
	float n = 1.0 + force * net.x * lerp(1.4, 1.0, smoothstep(2.0, 5.0, dd)) * (KNOTS(c) - 1.0);
	float fine = lerp(0.85, 1.05, live) * dap.x * (1.0 - smoothstep(gone.x, gone.y, dd));
	if (fine > 0.001) {
		float f = bt.caustic(q / dap.y, max(dd, 0.12) * dap.z, Time * 0.8);
		n += fine * (KNOTS(f) - 1.0);
	}
#undef KNOTS
	v = max(n, 0.05) * spots * fall.x * exp(-fall.y * dd);
}
return saturate(v / @BT_GAIN@).xxx;
