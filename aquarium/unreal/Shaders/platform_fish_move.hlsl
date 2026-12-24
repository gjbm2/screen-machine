// The example's fish: a wave down a bending middle line, as swim.py's (aquarium/tools/platform_example.py: posed() is the same rule in Python).
// Inputs: LP (cm; the mesh is 100 long, nose +X, right +Y, back +Z, the origin at @PIVOT@ of its length), Ex Ey Ez (the instance's axes in the
// world, as long as its scale), Nl (the normal in the world), Phase (turns), Amp (0..1), Bend (-1..1 of @BEND@ rad from snout to tail, to its right).
// Returns the offset in the world, cm. Nrm: the normal when it has moved.
struct LINE {
	float phase, amp, bend;
	float swing(float s) { return @A0@ + s * (@A1@ + s * @A2@); }
	float angle(float s) {
		float k = 6.2831853 * (phase - s / @WAVE@);
		float slope = amp * ((@A1@ + 2.0 * @A2@ * s) * sin(k) - swing(s) * (6.2831853 / @WAVE@) * cos(k));
		return atan(slope) + bend * (s - @PIVOT@);
	}
} f;
f.phase = Phase; f.amp = Amp; f.bend = Bend * @BEND@;
float s = saturate(@PIVOT@ - LP.x * 0.01), d = (s - @PIVOT@) / 8.0;
float2 c = float2(Amp * f.swing(@PIVOT@) * sin(6.2831853 * (Phase - @PIVOT@ / @WAVE@)), 0.0);
for (int i = 0; i < 8; i++) {
	float a = f.angle(@PIVOT@ + d * (i + 0.5));
	c += d * float2(sin(a), cos(a));
}
float t = f.angle(s), st = sin(t), ct = cos(t), across = LP.y * 0.01;
float size = max(length(Ez), 1e-6);
float3 n = float3(dot(Nl, Ex), dot(Nl, Ey), dot(Nl, Ez)) / size;
n.xy = float2(ct * n.x + st * n.y, ct * n.y - st * n.x);
Nrm = (Ex * n.x + Ey * n.y + Ez * n.z) / size;
float3 to = float3(st * across - c.y, c.x + ct * across, LP.z * 0.01) * 100.0;
float3 o = to - LP;
return Ex * o.x + Ey * o.y + Ez * o.z;
