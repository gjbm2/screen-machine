// The manta's stroke: bigtank_manta.stroke() of aquarium/tools, repeated for one vertex; aquarium/tools/bigtank_move_check.py runs this very
// file beside it. The wing is a line whose angle is given at every part of the span and whose length is kept, and it twists about that line.
// Inputs: LP (cm, the mesh's own place), Nl (its normal, in the world), Line (UV1: where the wing's axis lies along the body there, and its
// slope across the span; body lengths), Ex Ey Ez (the instance's axes in the world, as long as its scale);
// Phase (turns, 0 the top of the stroke), Amp, Bend (how much more the left wing beats than the right, 1 = 0.3), Held (0 beating .. 1 gliding),
// TailX TailY (the towed tail's curvature to the animal's right and upwards, 1 = @BT_TAILK@ a body length), each by was(now, before);
// PitchTrim RollTrim (radians of steady twist at three quarters of the span, beating or gliding: both trailing edges up, and the right one up
// with the left one down; they are how the animal steers itself: bigtank_manta_swim.py).
// Returns the offset in the world, cm. Outputs for the skin: V0 the normal now, V1 and V2 what a slope of the relief across and along the body
// takes off it. Body frame inside: x its right, y its back, z towards the tail; body lengths. Constants come from bigtank_manta.py (aq_bigtank.py).
struct MANTA {
	float phase, beat, glide, trim;
	float share(float r) { return saturate((r - @BT_ROOT@) / (1.0 - @BT_ROOT@)); }
	float bend(float r) {
		float q = share(r), q2 = q * q;
		return pow(max(q, 1e-6), 0.8) * (1.0 - 0.25 * q2 * q2);
	}
	float turned(float r) {
		float a = 6.2831853 * (phase - @BT_LAG@ * r);
		return a + @BT_SKEW@ * (1.0 - cos(a));
	}
	// the wing's angle above the body
	float angle(float r) {
		float b = bend(r);
		return b * ((@BT_K0@ * cos(turned(r)) + @BT_K1@) * beat + 0.27925268 * (1.0 - 0.55 * r * r * r) * glide);
	}
	float twist(float r) { return pow(max(min(share(r) / 0.72, 1.25), 1e-6), 1.3) * (@BT_TWIST@ * sin(turned(r)) * beat * (1.0 + 2.67 * 0.5 * (1.0 - beat + sqrt((1.0 - beat) * (1.0 - beat) + 0.01))) + trim); }	// 2.67: bigtank_manta.FEATHER
	float reach(float r) { float q = share(r); return -0.05 * q * q * sin(turned(r)) * beat; }
};
MANTA m;
float3 p = float3(LP.y, LP.z, -LP.x) * @BT_BL_CM@;
float side = p.x < 0.0 ? -1.0 : 1.0;
float s = abs(p.x), r = min(s / @BT_HALF@, 1.0);
m.phase = Phase;
m.beat = (Amp + (p.x < 0.0 ? 0.3 : -0.3) * Bend) * (1.0 - Held);
m.glide = Held;
m.trim = PitchTrim + side * RollTrim;
// the line from the root to here, by Gauss's eight points (unrolled: a constant array is all zeros in a Custom node)
float X = s, Y = 0.0, half_ = 0.5 * (r - @BT_ROOT@);
if (half_ > 0.0) {
	float mid = 0.5 * (r + @BT_ROOT@), c = 0.0, d = 0.0, a1, a2;
#define PAIR(x, w) a1 = m.angle(mid - half_ * x); a2 = m.angle(mid + half_ * x); c += w * (cos(a1) + cos(a2)); d += w * (sin(a1) + sin(a2));
	PAIR(0.1834346425, 0.3626837834)
	PAIR(0.5255324099, 0.3137066459)
	PAIR(0.7966664774, 0.2223810345)
	PAIR(0.9602898565, 0.1012285363)
#undef PAIR
	X = @BT_HALF@ * (@BT_ROOT@ + half_ * c);
	Y = @BT_HALF@ * half_ * d;
}
float t = m.angle(r), u = m.twist(r), f = m.reach(r);
float st = sin(t), ct = cos(t), su = sin(u), cu = cos(u);
float dz = p.z - Line.x;
float y2 = p.y * cu + dz * su, z2 = dz * cu - p.y * su;
float3 now = float3(side * (X - st * y2), Y + ct * y2, Line.x + z2 + f);
// how a small step across, up and along the body has turned and stretched: the skin's normal goes by the products of these
float e = 0.004, per = 1.0 / (2.0 * e * @BT_HALF@);
float dt = (m.angle(r + e) - m.angle(r - e)) * per, du = (m.twist(r + e) - m.twist(r - e)) * per, df = (m.reach(r + e) - m.reach(r - e)) * per;
float dy2 = du * z2 - Line.y * su, dz2 = -du * y2 - Line.y * cu;
float3 ps = float3(ct - ct * dt * y2 - st * dy2, st - st * dt * y2 + ct * dy2, Line.y + dz2 + df);
float3 py = float3(-st * cu, ct * cu, -su), pz = float3(-st * su, ct * su, cu);
float3 cx = cross(py, pz), cy = cross(pz, ps), cz = cross(ps, py);
float size = max(length(Ez), 1e-6);
float3 n = float3(dot(Nl, Ey), dot(Nl, Ez), -dot(Nl, Ex)) / size;
float3 v0 = cx * (n.x * side) + cy * n.y + cz * n.z;
v0.x *= side;
float3 v1 = cx * side, v2 = cz;
v1.x *= side;
v2.x *= side;
// the towed tail: one arc from its root (bigtank_manta.tail()); its skin turns with it
float tk = sqrt(TailX * TailX + TailY * TailY) * @BT_TAILK@;
if (p.z > @BT_TAILZ@ && s < 0.03 && tk > 1e-5) {
	float ex = TailX * @BT_TAILK@ / tk, ey = TailY * @BT_TAILK@ / tk, th = tk * (p.z - @BT_TAILZ@), sn = sin(th), cs = cos(th);
	float oe = now.x * ex + now.y * ey, lift = (1.0 - cs) / tk - oe * (1.0 - cs);
	now = float3(now.x + ex * lift, now.y + ey * lift, @BT_TAILZ@ + sn / tk - oe * sn);
#define SWING(v) { float a_ = v.x * ex + v.y * ey, b_ = v.z, c_ = a_ * (cs - 1.0) + b_ * sn; v = float3(v.x + ex * c_, v.y + ey * c_, b_ * cs - a_ * sn); }
	SWING(v0)
	SWING(v1)
	SWING(v2)
#undef SWING
}
V0 = (Ey * v0.x + Ez * v0.y - Ex * v0.z) / size;
V1 = (Ey * v1.x + Ez * v1.y - Ex * v1.z) / size;
V2 = (Ey * v2.x + Ez * v2.y - Ex * v2.z) / size;
float3 o = (now - p) / @BT_BL_CM@;
return Ey * o.x + Ez * o.y - Ex * o.z;
