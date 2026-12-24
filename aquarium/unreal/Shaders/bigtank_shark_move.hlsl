// A shark's swimming: bigtank_shark.swim() of aquarium/tools, repeated for one vertex; aquarium/tools/bigtank_shark_check.py runs this very
// file beside it. The body's middle line is given by its angle at every place along it and keeps its length; every slice turns with the line.
// Inputs: LP (cm, the mesh's own place: 100 cm from snout to tail tip, the origin where the animal turns), Nl (its normal, in the world),
// Kind (UV1: x 0 skin from the sheet, 1 a plain part, 2 an eyeball; y 1 where the sheet's map runs up the flank, 0 where it runs across the
// belly or the back), Ex Ey Ez (the instance's axes in the world, as long as its scale);
// Phase (tail beats, in turns), Amp (1 = the full beat), Bend (the record's: 1 = @BT_SK_BEND@ rad between snout and tail tip, to the right), each by
// was(now, before); Wave (body lengths in one wave of the body: the species' own).
// Returns the offset in the world, cm. Outputs for the skin: V0 the normal now, V1 and V2 what a slope of the relief across and along the
// sheet's map takes off it. V2 is as long as the animal is in metres (the instance's scale): the skin reads its size off it. Body frame inside: x its right, y its back, z towards the tail; body lengths. Constants come from bigtank_shark.py
// (bigtank_export_shark.numbers).
struct SHARK {
	float phase, amp, bend, wave;
	float travel(float s) { return @BT_SK_A0@ + s * (@BT_SK_A1@ + s * @BT_SK_A2@); }
	// the middle line's angle to the animal's own axis, at a place along it: 0 the snout, 1 the tail's tip
	float angle(float s) {
		float k = 6.2831853 * (phase - s / wave);
		float slope = amp * ((@BT_SK_A1@ + 2.0 * @BT_SK_A2@ * s) * sin(k) - travel(s) * (6.2831853 / wave) * cos(k));
		return atan(slope) + bend * (s - @BT_SK_PIVOT@);
	}
};
SHARK f;
float3 p = float3(LP.y, LP.z, -LP.x) * 0.01;
float s = saturate(p.z + @BT_SK_PIVOT@);
f.phase = Phase;
f.amp = Amp;
f.bend = Bend * @BT_SK_BEND@;
f.wave = Wave;
// the line from the place it turns about to here, by Gauss's eight points (unrolled: a constant array is all zeros in a Custom node)
float half_ = 0.5 * (s - @BT_SK_PIVOT@), mid = 0.5 * (s + @BT_SK_PIVOT@), c = 0.0, d = 0.0, a1, a2;
#define PAIR(x, w) a1 = f.angle(mid - half_ * x); a2 = f.angle(mid + half_ * x); c += w * (cos(a1) + cos(a2)); d += w * (sin(a1) + sin(a2));
PAIR(0.1834346425, 0.3626837834)
PAIR(0.5255324099, 0.3137066459)
PAIR(0.7966664774, 0.2223810345)
PAIR(0.9602898565, 0.1012285363)
#undef PAIR
float X = half_ * d + Amp * f.travel(@BT_SK_PIVOT@) * sin(6.2831853 * (Phase - @BT_SK_PIVOT@ / Wave));
float Z = half_ * c;
float t = f.angle(s), st = sin(t), ct = cos(t);
float3 now = float3(X + ct * p.x, p.y, Z - st * p.x);
// how a small step across, up and along the body has turned and stretched: a slice turns whole, and the outside of a bend is longer
float e = 0.004;
float keep = max(1.0 - (f.angle(s + e) - f.angle(s - e)) / (2.0 * e) * p.x, 0.05);
float3 cx = float3(ct, 0.0, -st) * keep, cy = float3(0.0, keep, 0.0), cz = float3(st, 0.0, ct);
float size = max(length(Ez), 1e-6);
float3 n = float3(dot(Nl, Ey), dot(Nl, Ez), -dot(Nl, Ex)) / size;
float3 v0 = cx * n.x + cy * n.y + cz * n.z;
float3 v1 = Kind.y > 0.5 ? cy : cx;
V0 = (Ey * v0.x + Ez * v0.y - Ex * v0.z) / size;
V1 = (Ey * v1.x + Ez * v1.y - Ex * v1.z) / size;
V2 = Ey * cz.x + Ez * cz.y - Ex * cz.z;
float3 o = (now - p) * 100.0;
return Ey * o.x + Ez * o.y - Ex * o.z;
