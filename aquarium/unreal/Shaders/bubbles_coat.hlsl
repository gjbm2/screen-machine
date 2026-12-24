// The air on a diving animal: fine bubbles caught in the feathers all over the body and dragged along them, a sprinkle at the neck, thickest on the back and a white
// crust at the tail, thinner on the flanks and the belly. As it goes it tears into patches; the head, whose feathers are short, holds none.
// For the animal's own skin shader. Inputs: P = the point on the resting body in cm, x toward the tail, z up, the middle at 0, as if it were 65 cm long;
// Coat = 0..1 (bubbles.py's `coat`); N = the normal in that same frame. Returns how much of the skin is covered by air, 0..1: blend the colour to the light
// from above times 0.6, the roughness to 0.25.
struct SMCoat {
	float grain(float3 p) { float3 i = floor(p), q = frac(i * 0.1031); q = q + dot(q, float3(q.y, q.z, q.x) + float3(33.33, 33.33, 33.33)); return frac((q.x + q.y) * q.z); }
	float bead(float3 p, float some) { float3 f = frac(p) - 0.5; return grain(p) < some ? saturate(1.5 - 5.0 * dot(f, f)) : 0.0; }
};
SMCoat ct;
float to_tail = smoothstep(-24.0, 22.0, P.x), body = smoothstep(-23.0, -16.0, P.x), up = 0.5 + 0.5 * N.z;                     // the dark head is bare
float round_ = 0.45 + (0.55 + 0.35 * smoothstep(6.0, 22.0, P.x)) * smoothstep(0.35, 0.95, up);                                              // the belly holds under half of what the back does
float torn = 0.5 + 0.28 * sin(P.x * 0.31 + 2.0 * sin(P.y * 0.42 + 1.3) + 0.9 * sin(P.z * 0.55)) + 0.22 * sin(P.y * 0.85 + 0.17 * P.x - 0.6 * P.z);
float left = pow(max(Coat, 1e-5), 0.3);                                                                // the last of the air clings hardest: a coat nearly empty still shows
float some = saturate(1.25 * left) * body * round_ * (0.22 + 0.78 * to_tail * to_tail) * smoothstep(0.75 - 1.05 * left, 1.35 - 1.05 * left, torn + 0.55 * to_tail);
float3 along = float3(P.x * 3.0, P.y * 5.0, P.z * 5.0);                                               // beads drawn out along the body
return saturate(some * some * 0.55 + ct.bead(along, some * 0.60) * 0.80 + ct.bead(along * 1.9 + 7.3, some * 0.70) * 0.70 + ct.bead(along * 0.8 + 3.1, some * 0.12));
