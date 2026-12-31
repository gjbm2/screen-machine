// A fish's swimming, as an offset in its own axes (cm; the mesh is 100 long: snout x = +50, tail -50, y its right, z its back).
// Every input that moves arrives through a PreviousFrameSwitch. Phases are in turns: only whole multiples of them.
// Inputs: LP, VC, Phase, Amp, K (curvature of the spine to its right at 0.30, 0.55 and 0.80 of the way from snout to tail,
// 1 = 7 per body length), Pect, Pamp, Wave (species.json: half amplitude a + b s + c s^2 in body lengths, s = 0 snout to 1 tail,
// then waves along the body; for a ray tip lift, tip power, waves along the chord, -1), Fin (pectoral sweep rad, feathering).
// Bend, Crest: only for a fish with a tall first dorsal, below.
// Output Turn: the slice's turn about z, rad. Model: research_notes/Aquarium animal motion/model.md section 6.5.
struct FSpine {
	// the angle of the spine at s, from where its curvature begins
	float Bent(float s, float3 k) {
		float3 u = clamp((s - float3(0.30, 0.55, 0.80)) * 4, -1, 1);
		return dot(k, 0.25 * (0.5 * u + 0.5 + sin(PI * u) / (2 * PI)));
	}
} Spine;
float s = saturate(0.5 - LP.x * 0.01);
if (Wave.w < 0) {
	// a ray: the wings beat up and down, the beat travelling back along the chord
	Turn = 0;
	float r = VC.r, k = 6.2831853 * (Pect - s * Wave.z - r * 0.10);
	float lift = Pamp * 100.0 * Wave.x * pow(r, Wave.y) * sin(k);
	return float3(0, -sign(LP.y) * abs(lift) * 0.22 * r, lift);
}
// the bends, integrated along the spine from 0.38, where it turns about: so it keeps its length, and the head swings too
float3 bend = K * 7.0;
float a0 = clamp(dot(bend, float3(0.0183, -0.0552, -0.0107)), -0.22, 0.22) - Spine.Bent(0.38, bend);
float2 c = float2(0, dot(bend, float3(-0.0071, -0.0046, -0.0005)));
float ds = (s - 0.38) / 4;
for (int i = 0; i < 4; ++i) {
	float a = Spine.Bent(0.38 + ds * (i + 0.5), bend) + a0;
	c += ds * float2(cos(a), sin(a));
}
// and the tail beat, across it
float A = Spine.Bent(s, bend) + a0, th = 6.2831853 * (Phase - s * Wave.w);
float env = Wave.x + Wave.y * s + Wave.z * s * s, denv = Wave.y + 2 * Wave.z * s;
c += float2(-sin(A), cos(A)) * Amp * env * sin(th);
A += atan(Amp * (denv * sin(th) - env * 6.2831853 * Wave.w * cos(th)));
// what is not on the spine: from the middle of its own slice
float3 q = float3(LP.x - (50 - 100 * s), LP.y, LP.z);
// a tall first dorsal fin, folded back by Bend (0 up to 1 down) about where its rays stand. The fin is marked in the vertex blue, 0.04 to 0.20 along its
// base (0 elsewhere, 1 an eye). Crest: the mesh's x of its first and its last ray, the back's height there, radians at 1. All 0: a fish without
if (Crest.w > 0 && VC.b > 0.02 && VC.b < 0.30) {
	float2 d = LP.xz - float2(lerp(Crest.x, Crest.y, saturate((VC.b - 0.04) / 0.16)), Crest.z);
	float sf, cf; sincos(Crest.w * saturate(Bend), sf, cf);
	q.xz += float2(cf * d.x - sf * d.y, sf * d.x + cf * d.y) - d;
}
// pectoral fins: swept forward and back about their root, feathering
float beat = 6.2831853 * Pect, sweep = Pamp * Fin.x * sin(beat);
float reach = VC.r * 11.0, side = sign(LP.y);
q.x += -reach * sin(sweep);
q.y += side * reach * (cos(sweep) - 1.0) * 0.5 + side * Pamp * reach * 0.35;
q.z += Pamp * Fin.y * reach * cos(beat);
Turn = -A;
float sn, cs; sincos(Turn, sn, cs);
return float3(12 - 100 * c.x + cs * q.x - sn * q.y, 100 * c.y + sn * q.x + cs * q.y, q.z) - LP;
