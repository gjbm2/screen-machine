// A fish's swimming, as an offset in its own axes (cm; the mesh is 100 long: snout x = +50, tail -50, y its right, z its back).
// Every input that moves arrives through a PreviousFrameSwitch. Phases are in turns: only whole multiples of them.
// Inputs: LP, VC, Phase, Amp, Bend, Pect, Pamp, Wave (species.json: half amplitude a + b s + c s^2 in body lengths, s = 0
// snout to 1 tail, then waves along the body; for a ray tip lift, tip power, waves along the chord, -1), Fin (pectoral
// sweep rad, feathering). Output Turn: the slice's turn about z, rad.
float s = saturate(0.5 - LP.x * 0.01);
bool ray = Wave.w < 0;
float th = 6.2831853 * (Phase - s * Wave.w);
float env = Wave.x + Wave.y * s + Wave.z * s * s, denv = Wave.y + 2 * Wave.z * s;
float y = 100.0 * Amp * env * sin(th) + Bend * 35.0 * s * s;
float dyds = 100.0 * Amp * (denv * sin(th) - env * 6.2831853 * Wave.w * cos(th)) + Bend * 70.0 * s;     // cm per body length
Turn = atan(-dyds * 0.01);                                     // x runs from the tail to the snout
float sn, cs; sincos(Turn, sn, cs);
float3 q = LP;
if (ray) {
	// a ray: the wings beat up and down, the beat travelling back along the chord
	float r = VC.r, k = 6.2831853 * (Pect - s * Wave.z - r * 0.10);
	float lift = Pamp * 100.0 * Wave.x * pow(r, Wave.y) * sin(k);
	q.z += lift;
	q.y -= sign(LP.y) * abs(lift) * 0.22 * r;
	y = 0; Turn = 0; sn = 0; cs = 1;
} else {
	// pectoral fins: swept forward and back about their root, feathering
	float k = 6.2831853 * Pect, a = Pamp * Fin.x * sin(k), r = VC.r;
	float reach = r * 11.0, sg = sign(LP.y);
	q.x += -reach * sin(a);
	q.y += sg * reach * (cos(a) - 1.0) * 0.5 + sg * Pamp * reach * 0.35;
	q.z += Pamp * Fin.y * reach * cos(k);
}
float3 o = float3(q.x - sn * q.y, y + cs * q.y, q.z);
return o - LP;
