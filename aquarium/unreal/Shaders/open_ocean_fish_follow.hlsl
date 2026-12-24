// More fish than the world has: a mesh may hold several fish one inside the other (open_ocean_fish.mesh(level, many=K)), and here each but the first takes a place of its own,
// beside its leader and a moment after it, so that no message and no instance is added. A mesh of one fish goes through unchanged.
// Beside: by the world's directions, not the fish's, so that it does not swing round when its leader turns; and drifting, each at its own pace, so no two keep station.
// After: a tenth of a second or so, on the arc the leader's bend tells of (the world's rule: a bend of 1 is a turn of 1.33 in every length swum). Not more: a sardine
// mends its course so quickly that its bend says nothing of where it was half a second ago (measured: a follower a length behind slid sideways by half its way).
// The second fish: where the world names a free place beside its leader (K, of 16 cm; open-ocean-school.md), it swims there, and so touches no one. The rule here is for the others.
// A stray with its followers beside it gives them away: two or three parallel fish alone in the water. A stray has nobody above it (Shade, how much of the light from above
// its school keeps off it: under .08 for nine strays in ten, for one or two in ten of the others), so there the followers grow small and are gone, one after another.
// Inputs: D (open_ocean_fish_move's), Turn, LP, S, Copy (second coordinates' second number: 2 for each fish, + 1 on a fin), Seed, Bend, Time (s), Shade.
// Outputs: the point's place from the mesh's own, in the fish's axes; Turned: this slice's turn; Apart: to add in the world, cm.
float Which = floor(Copy * 0.5 + 0.25);
Turned = Turn; Apart = 0;
if (Which < 0.5) return D;
float Here = smoothstep(0.01 + 0.02 * Which, 0.07 + 0.025 * Which, Shade);
float Long = -LP.x / (S - @OF_PIVOT@), q = Which * 0.6180340;
// No two turn in the same picture: each comes round after its leader by a delay of its own (up to some .15 s: by the bend, a tenth to seven tenths of a length ago; only its
// heading, never its place, or it would slide), and holds a few degrees of its own, slowly changing.
float4 hc = frac(Seed * float4(17.9, 23.3, 37.7, 47.1) + q * float4(3, 1, 7, 5));
float turn = clamp(Bend * 1.3333 * lerp(0.1, 0.7, hc.x), -0.35, 0.35) + 0.07 * sin(6.2831853 * ((0.05 + 0.10 * hc.y) * Time + hc.z)), sp, cp;
sincos(0.06 * sin(6.2831853 * ((0.05 + 0.10 * hc.z) * Time + hc.w)), sp, cp);
float3 own = LP + D;
own = float3(cp * own.x - sp * own.z, own.y, sp * own.x + cp * own.z);
if (Which < 1.5 && dot(abs(K), float3(1, 1, 1)) > 0.02) {
	float st, ct; sincos(turn, st, ct);
	Turned = Turn + turn; Apart = K * 16; own *= Here * (0.93 + 0.10 * frac(Seed * 83.9));
	return float3(ct * own.x + st * own.y, ct * own.y - st * own.x, own.z) - LP;
}
float4 ha = frac(Seed * float4(7.31, 13.73, 29.17, 41.93) + q * float4(1, 3, 5, 7)), hb = frac(Seed * float4(53.9, 61.7, 71.3, 83.9) + q * float4(2, 4, 6, 8));
float back = lerp(@OF_BACK0@, @OF_BACK1@, frac(q + ha.x)), a = clamp(Bend * 1.3333 * back, -1.4, 1.4), a2 = a * a;
float3 at = Long * back * float3(-(1 - a2 * (1 - a2 * 0.05) / 6), 0.5 * a * (1 - a2 * (1 - a2 / 30) / 12), 0);
float sa, ca; sincos(turn, sa, ca);
own *= Here * (0.92 + 0.16 * hb.w);
Turned = Turn + turn;
float2 pace = 6.2831853 * (0.006 + 0.012 * ha.yz) * (hb.x < 0.5 ? -1 : 1) * Time + 6.2831853 * hb.yz;
float s0, c0, s1, c1; sincos(pace.x, s0, c0); sincos(0.9 * sin(pace.y), s1, c1);
Apart = Long * lerp(@OF_BESIDE0@, @OF_BESIDE1@, sqrt(ha.w)) * float3(c0 * c1, s0 * c1, s1);
return at + float3(ca * own.x + sa * own.y, ca * own.y - sa * own.x, own.z) - LP;
