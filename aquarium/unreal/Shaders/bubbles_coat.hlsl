// The air on a diving animal's back: fine bubbles caught in the feathers, silver where they lie thick and streaked the way the water runs.
// For the animal's own skin shader. Inputs: P = the point on the resting body in cm, x toward the tail, z up; Coat = 0..1 (bubbles.py's `coat`);
// N = the normal in that same frame. Returns how much of the skin is covered by air, 0..1: blend the colour to a pale silver, the roughness to 0.25.
struct SMCoat {
	float grain(float3 p) { float3 i = floor(p), q = frac(i * 0.1031); q = q + dot(q, float3(q.y, q.z, q.x) + float3(33.33, 33.33, 33.33)); return frac((q.x + q.y) * q.z); }
	float bead(float3 p, float some) { float3 f = frac(p) - 0.5; return grain(p) < some ? saturate(1.4 - 5.0 * dot(f, f)) : 0.0; }
};
SMCoat ct;
float over = saturate(N.z * 0.9 + 0.35), patch_ = 0.5 + 0.5 * sin(P.x * 0.31 + 2.0 * sin(P.y * 0.42 + 1.3)) * sin(P.y * 0.55 + 0.17 * P.x);
float some = saturate(Coat * 1.25) * over * (0.35 + 0.65 * patch_);
float3 along = float3(P.x * 1.6, P.y * 5.0, P.z * 5.0);                                               // beads drawn out along the body
return saturate(some * 0.25 + ct.bead(along, some * 0.55) * 0.75 + ct.bead(along * 1.9 + 7.3, some * 0.5) * 0.55);
