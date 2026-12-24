// The air on a diving animal's back: fine bubbles caught in the feathers and dragged along them, a sprinkle at the shoulders, a white crust at the tail.
// For the animal's own skin shader. Inputs: P = the point on the resting body in cm, x toward the tail, z up, the middle at 0, as if it were 65 cm long;
// Coat = 0..1 (bubbles.py's `coat`); N = the normal in that same frame. Returns how much of the skin is covered by air, 0..1: blend the colour to the light
// from above times 0.6, the roughness to 0.25.
struct SMCoat {
	float grain(float3 p) { float3 i = floor(p), q = frac(i * 0.1031); q = q + dot(q, float3(q.y, q.z, q.x) + float3(33.33, 33.33, 33.33)); return frac((q.x + q.y) * q.z); }
	float bead(float3 p, float some) { float3 f = frac(p) - 0.5; return grain(p) < some ? saturate(1.5 - 5.0 * dot(f, f)) : 0.0; }
};
SMCoat ct;
float back = smoothstep(-0.05, 0.55, N.z), to_tail = smoothstep(-20.0, 20.0, P.x), wide = 2.5 + 6.0 * to_tail;       // a wedge: narrow between the shoulders, all of the back at the tail
float wedge = exp(-(P.y * P.y) / (wide * wide)), torn = 0.5 + 0.5 * sin(P.x * 0.31 + 2.0 * sin(P.y * 0.42 + 1.3)) * sin(P.y * 0.85 + 0.17 * P.x);
float some = saturate(1.25 * pow(max(Coat, 1e-5), 0.3)) *                                              // the last of the air is what clings hardest: a coat nearly empty still shows
	 back * (0.10 + 0.90 * to_tail * to_tail) * (0.25 + 0.75 * wedge) * (0.45 + 0.55 * torn);
float3 along = float3(P.x * 3.0, P.y * 5.0, P.z * 5.0);                                               // beads drawn out along the body
return saturate(some * some * 0.55 + ct.bead(along, some * 0.60) * 0.80 + ct.bead(along * 1.9 + 7.3, some * 0.70) * 0.70 + ct.bead(along * 0.8 + 3.1, some * 0.12));
