// The sand at the burrow: what the shrimp has pushed out lies in one heap that travels down the way, spreads and settles; at night a plug closes the hole.
// The burrow's own axes, cm of the mesh (100 = its whole width): x out of the hole, y to its right, z up; the mouth is at the origin.
// What it has let go lies at the end of the way as a low spread of paler lumps until the water has levelled it (spoil: x, y, height).
// Lift: how far the sand there can rise (vertex colour). Heap: (x, y of its middle, its height, how far it has slumped 0..1). Shut 0..1: the plug.
struct BURROW {
	float4 heap;
	float3 spoil;
	float shut, seed;

	float grainy(float2 q) {
		return 0.45 * sin(q.x * 2.1 + 1.7 * sin(q.y * 1.3 + seed * 40.0)) * sin(q.y * 2.4 + 1.3 * sin(q.x * 1.1)) + 0.30 * sin(q.x * 4.7 + q.y * 1.9 + seed * 20.0) * sin(q.y * 5.3 - q.x * 1.2);
	}
	// Steepest where it is being pushed on from behind, a low tongue in front; hollowed on the side of the hands.
	float load(float2 at) {
		float2 d = at - float2(heap.x, heap.y);
		float wide = lerp(3.6, 6.4, heap.w), fore = lerp(3.3, 6.0, heap.w), aft = lerp(1.9, 5.0, heap.w);
		d.x += 0.10 * d.y * d.y / wide * (1.0 - heap.w);                    // its two ends trail
		float u = d.x > 0.0 ? d.x / fore : d.x / aft, v = d.y / wide;
		float r = sqrt(u * u + v * v + 0.02) + 0.10 * grainy(at - float2(heap.x, heap.y));  // its lumps go with it
		return heap.z * (r < 1.0 ? (1.0 - r) * (1.0 - r) * (1.0 + 2.0 * r) * 1.05 : 0.0);
	}
	// Loose sand at the angle it lies at: a low cone in the mouth, its top rounded.
	float plug(float2 at) {
		float2 d = float2((at.x + 2.5) / 13.0, at.y / 10.5);
		float r = sqrt(d.x * d.x + d.y * d.y + 0.03) + 0.03 * grainy(at);
		return 11.0 * max(shut * 1.05 - r, 0.0);
	}
	float lain(float2 at) {
		float2 d = float2((at.x - spoil.x) / 9.0, (at.y - spoil.y) / 9.5);
		float r = d.x * d.x + d.y * d.y;
		return r < 1.0 ? spoil.z * (1.0 - r) * (1.0 - r) * (1.0 + 0.45 * grainy(at)) : 0.0;
	}
	float height(float2 at) { return load(at) + plug(at) + lain(at); }
};
