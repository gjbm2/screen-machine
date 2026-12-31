// The giant grouper's movement: bigtank_grouper.pose() of aquarium/tools, repeated for one vertex; aquarium/tools/bigtank_grouper_check.py runs
// this very file beside it. In order, as there: the lower jaw swings down about its joint (a yawn) and the gill covers flare; a side fin is
// carried from the frame it has in the mesh to the frame it has now (bigtank_grouper.fin_frame: sculling, feathering, swept back as a plane);
// then the body's middle line bends as the sharks' does (bigtank_shark_move.hlsl), every slice turning with the line.
// Inputs: LP (cm, the mesh's own place: 100 cm from snout to tail tip, the origin where the animal turns), Nl (its normal, in the world),
// Kind (UV1: x 0 skin, 1 a plain part, 2 an eyeball; y 1 where the sheet's map runs up the flank, on a fin its number), Fin (UV2: y 1 the right side fin, -1 the
// left, x how far along it from root to tip; y .25 the back and anal fins, +-.5 a belly fin, x how much of their slow ripple it takes), Jaw (the colour's alpha: how much of the jaw's swing the point takes),
// Ex Ey Ez (the instance's axes in the world, as long as its scale);
// Phase (tail beats, turns), Amp (the tail's strength: the side fins are swept back by as much), Bend (the record's: 1 = @BT_GR_BEND@ rad between
// snout and tail tip, to the right), Pect (the fins' sculling beat, turns), Yawn (0..1: up to @BT_GR_BREATH@ a breath, above it the yawn), K (the left fin's rowing, the right's, both fins'
// flapping, each -1..1), each by was(now, before).
// Returns the offset in the world, cm. Outputs for the skin: V0 the normal now, V1 and V2 what a slope of the relief across and along the
// sheet's map takes off it; V2 is as long as the animal is in metres. Body frame inside: x its right, y its back, z towards the tail; body
// lengths. Constants come from bigtank_grouper.py (bigtank_export_grouper.numbers).
struct GROUPER {
	float phase, amp, bend, wave;
	float travel(float s) { return @BT_GR_A0@ + s * (@BT_GR_A1@ + s * @BT_GR_A2@); }
	float angle(float s) {
		float k = 6.2831853 * (phase - s / wave);
		float slope = amp * ((@BT_GR_A1@ + 2.0 * @BT_GR_A2@ * s) * sin(k) - travel(s) * (6.2831853 / wave) * cos(k));
		return atan(slope) + bend * (s - @BT_GR_PIVOT@);
	}
	// a side fin's own axes where it is u of the way from root to tip: fe along its rays, fc across the blade, fn the blade's face
	float3 fe, fc, fn;
	void fin(float side, float u, float pect, float row, float heave, float fold) {
		float3 idle = float3(@BT_GR_REST@), hover = float3(@BT_GR_HOVER@), back = float3(@BT_GR_FOLD@);      // out from the flank, up, the blade's turn
		float ph = 6.2831853 * (pect - @BT_GR_LAG@ * u), held = 1.0 - fold;
		float reach = (0.55 + 0.45 * u) * @BT_GR_SWING@ * held;
		float work = min(abs(row) + abs(heave), 1.0);
		float3 at = (idle + (hover - idle) * work * (2.0 - work)) * held + back * fold;      // at rest a fan lying back; working, further out
		float phi = at.x + reach * abs(row) * sin(ph) + @BT_GR_ASIDE@ * abs(heave) * fold;
		float th = at.y + reach * abs(heave) * sin(ph);
		float twist = at.z - @BT_GR_PLANE@ * heave * fold + (@BT_GR_FEATHER@ * min(max(row - heave, -1.0), 1.0) * (2.0 - work) * tanh(3.0 * cos(ph))
			+ @BT_GR_FLUTTER@ * u * sin(2.0 * ph + 1.3)) * held;
		float sp = sin(phi), cp = cos(phi), st = sin(th), ct = cos(th), sn = sin(twist), cn = cos(twist);
		fe = float3(side * sp * ct, st, cp * ct);
		float3 fw = float3(side * cp, 0.0, -sp), up = float3(-side * sp * st, ct, -cp * st);
		fc = up * cn - fw * sn;
		fn = fw * cn + up * sn;
	}
};
GROUPER f;
float3 p = float3(LP.y, LP.z, -LP.x) * 0.01;
float size = max(length(Ez), 1e-6);
float3 nb = float3(dot(Nl, Ey), dot(Nl, Ez), -dot(Nl, Ex)) / size;        // the normal in the body's frame
float3 bx = float3(1, 0, 0), by = float3(0, 1, 0), bz = float3(0, 0, 1);  // what the body's own axes have become at this point, before the spine
// the jaw
float breath = min(Yawn / @BT_GR_BREATH@, 1.0), wide = max((Yawn - @BT_GR_BREATH@) / (1.0 - @BT_GR_BREATH@), 0.0);      // the record's pamp: a breath, then the yawn
float a = Jaw * (wide + @BT_GR_AJAR@ * (1.0 - breath)) * @BT_GR_GAPE@;
if (a > 0.0) {
	float2 hinge = float2(@BT_GR_HINGE@);
	float y = p.y - hinge.x, z = p.z - hinge.y, sa = sin(a), ca = cos(a);
	p.y = hinge.x + y * ca + z * sa;
	p.z = hinge.y + z * ca - y * sa;
	by = float3(0.0, ca, -sa);
	bz = float3(0.0, sa, ca);
}
// a breath lifts the gill covers' hind edges; a yawn flares them and drops the throat (the skin only: not the fins, the eyes or the mouth's lining)
float3 sw = float3(1.0, 0.0, 0.0);                                         // what the swelling does to a normal: x by this, y and z less these
if (Yawn > 0.0 && Kind.x < 0.5) {
	float s0 = p.z + @BT_GR_PIVOT@, h0 = p.y - @BT_GR_COVERY@, hind = @BT_GR_COVER@ - 0.012 - @BT_GR_COVERK@ * h0 * h0;
	float q = (s0 - 0.22) / 0.09, swell = wide * exp(-q * q), steep = swell * -2.0 * q / 0.09;
	float far = (s0 - hind) / (s0 < hind ? 0.055 : 0.012);
	float lift = breath * @BT_GR_FLARE@ * exp(-far * far) * smoothstep(-0.150, -0.110, p.y) * (1.0 - smoothstep(0.060, 0.100, p.y)) * tanh(p.x / 0.02);
	float slope = lift * -2.0 * far / (s0 < hind ? 0.055 : 0.012);
	float t = saturate((p.y - 0.02) / -0.08);
	t = t * t * (3.0 - 2.0 * t);
	p.y -= 0.012 * swell * t;
	sw = float3(1.0 / (1.0 + 0.10 * swell), slope * 2.0 * @BT_GR_COVERK@ * h0, 0.10 * steep * p.x + slope);
	p.x = p.x * (1.0 + 0.10 * swell) + lift;
}
// a side fin
if (abs(Fin.y) > 0.75) {
	float side = Fin.y > 0.0 ? 1.0 : -1.0;
	float3 base = float3(@BT_GR_BASE@);
	base.x *= side;
	f.fin(side, 0.0, 0.0, 0.0, 0.0, 0.0);
	float3 e0 = f.fe, c0 = f.fc, n0 = f.fn;
	f.fin(side, Fin.x, Pect, side > 0.0 ? K.y : K.x, K.z, saturate(Amp));
	float3 e = f.fe, c = f.fc, n = f.fn;
	float3 q = p - base;
	p = base + e * dot(q, e0) + c * dot(q, c0) + n * dot(q, n0);
	bx = e * e0.x + c * c0.x + n * n0.x;
	by = e * e0.y + c * c0.y + n * n0.y;
	bz = e * e0.z + c * c0.z + n * n0.z;
}
else if (abs(Fin.y) > 0.1) {                                               // the soft fins' ripple: a small slow wave running back through them
	float3 sway = float3(@BT_GR_SWAY@);
	float2 belly = float2(@BT_GR_BELLY@);
	float3 way = abs(Fin.y) < 0.4 ? float3(1.0, 0.0, 0.0) : float3(Fin.y > 0.0 ? belly.x : -belly.x, belly.y, 0.0);
	float turn = 6.2831853 * (Pect - sway.y * p.z), big = sway.x * (1.0 - (1.0 - sway.z) * saturate(Amp)) * Fin.x;
	float steep = -6.2831853 * sway.y * big * cos(turn);
	p = p + way * (big * sin(turn));
	nb.z -= steep * dot(nb, way);
}
nb = bx * nb.x + by * nb.y + bz * nb.z;
nb.x *= sw.x;
nb.y -= sw.y * nb.x;
nb.z -= sw.z * nb.x;
nb = normalize(nb);
// the spine: the line from the place it turns about to here, by Gauss's eight points (unrolled: a constant array is all zeros in a Custom node)
float s = saturate(p.z + @BT_GR_PIVOT@);
f.phase = Phase;
f.amp = Amp;
f.bend = Bend * @BT_GR_BEND@;
f.wave = @BT_GR_WAVE@;
float half_ = 0.5 * (s - @BT_GR_PIVOT@), mid = 0.5 * (s + @BT_GR_PIVOT@), cc = 0.0, d = 0.0, a1, a2;
#define PAIR(x, w) a1 = f.angle(mid - half_ * x); a2 = f.angle(mid + half_ * x); cc += w * (cos(a1) + cos(a2)); d += w * (sin(a1) + sin(a2));
PAIR(0.1834346425, 0.3626837834)
PAIR(0.5255324099, 0.3137066459)
PAIR(0.7966664774, 0.2223810345)
PAIR(0.9602898565, 0.1012285363)
#undef PAIR
float X = half_ * d + Amp * f.travel(@BT_GR_PIVOT@) * sin(6.2831853 * (Phase - @BT_GR_PIVOT@ / f.wave));
float Z = half_ * cc;
float t2 = f.angle(s), st = sin(t2), ct = cos(t2);
float3 now = float3(X + ct * p.x, p.y, Z - st * p.x);
float eps = 0.004;
float keep = max(1.0 - (f.angle(s + eps) - f.angle(s - eps)) / (2.0 * eps) * p.x, 0.05);
float3 cx = float3(ct, 0.0, -st) * keep, cy = float3(0.0, keep, 0.0), cz = float3(st, 0.0, ct);
float3 v0 = cx * nb.x + cy * nb.y + cz * nb.z;
float3 across = Kind.y > 0.5 ? by : bx;
float3 v1 = cx * across.x + cy * across.y + cz * across.z;
float3 v2 = cx * bz.x + cy * bz.y + cz * bz.z;
V0 = (Ey * v0.x + Ez * v0.y - Ex * v0.z) / size;
V1 = (Ey * v1.x + Ez * v1.y - Ex * v1.z) / size;
V2 = Ey * v2.x + Ez * v2.y - Ex * v2.z;
float3 rest = float3(LP.y, LP.z, -LP.x) * 0.01;
float3 o = (now - rest) * 100.0;
return Ey * o.x + Ez * o.y - Ex * o.z;
