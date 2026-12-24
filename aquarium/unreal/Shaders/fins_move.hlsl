// A small fish's movement, for one vertex: a body that swims by a wave down its spine (aquarium/service/world/swim.py, Spine) and rows with
// its two side fins (aquarium/service/world/fins.py, blade): the drawn blade is the plate that pushes, by the same formula. One shader for
// every kind; the kind's numbers arrive as vectors. aquarium/tools/scene_fish.py runs this very text beside the Python, in millimetres.
// In order: the scene's own movement of the straight fish, if it has one; a side fin turns about its root; the tail fin leans; the spine
// bends, every slice turning with the line.
// Inputs, the mesh: LP (cm on the straight fish, 100 long, the origin at the place it turns about), Nl (its normal, world), Part (UV1: x its
// place along the spine from the snout, 0..1; y its part), Fin (UV2: x how far along a side fin, y 1 the right one, -1 the left, 0 neither);
// Ex Ey Ez (the instance's axes in the world, as long as its scale: nose, right, back).
// The record, each now and in the frame before: Phase (tail, turns), Amp, Bend (-1..1), Pect (the fins' stroke, turns), Pamp (how hard they
// work), K (left forward, right forward, both up), X (what the left presses up more, and the right less; the brake, or the tail's lean).
// The kind: Stroke (half travel a0 + a1 s + a2 s^2 in lengths, waves: s of one wave), Body (pivot; the full bend, rad; the amp that 1 is; the
// tail's full lean, rad: then X.y is that and not the brake), Blade (swing, back, droop, fold, rad), Beat (apart, turns; the power stroke's
// share; how late the fin's tip follows, turns; the share of its length over which its foot stays with the flank),
// Root (a side fin's root: out from the middle, up, along; how far out along the fin the plate that pushes sits),
// Arm (a side fin at rest in the mesh, the right one: the way its middle ray points; w: its length), Chord (from its lower rays to its upper ones; w: how
// much its rays close when it is folded).
// Returns the offset in the world, cm. Turned: how the skin's normal turns here: axis (world) and angle; on the body the axis is always the back.
// Inside: x the fish's right, y its back, z towards the tail; body lengths.
struct FINS {
	float phase, amp, bend, wave, a0, a1, a2, pivot;
	float travel(float s) { return a0 + s * (a1 + s * a2); }
	float angle(float s) {
		float k = 6.2831853 * (phase - s / wave);
		return atan(amp * ((a1 + 2.0 * a2 * s) * sin(k) - travel(s) * (6.2831853 / wave) * cos(k))) + bend * (s - pivot);
	}
	// the middle line at s: x to the right, z the way along; its length is kept (Gauss's eight points; a constant array is all zeros in a Custom node)
	float lineX, lineZ;
	void walk(float s) {
		float h = 0.5 * (s - pivot), m = 0.5 * (s + pivot), c = 0.0, d = 0.0, a, b;
#define PAIR(x, w) a = angle(m - h * x); b = angle(m + h * x); c += w * (cos(a) + cos(b)); d += w * (sin(a) + sin(b));
		PAIR(0.1834346425, 0.3626837834)
		PAIR(0.5255324099, 0.3137066459)
		PAIR(0.7966664774, 0.2223810345)
		PAIR(0.9602898565, 0.1012285363)
#undef PAIR
		lineX = h * d + amp * travel(pivot) * sin(6.2831853 * (phase - pivot / wave));
		lineZ = h * c;
	}
	// ---- fins.py's blade(): a side fin's own axes now, in the slice of the body it is rooted in: e along it, c across it (towards its upper
	// rays), n its face; and how far it is folded
	float3 e, c, n;
	float shut;
	float ease(float q) { q = saturate(q); return q * q * (3.0 - 2.0 * q); }
	void blade(float side, float stroke, float forward, float up, float work, float brake, float4 B, float power) {
		float p = frac(stroke), m = min(sqrt(forward * forward + up * up), 1.0);
		float along = 0.5 * atan2(2.0 * forward * up, forward * forward - up * up + 0.01), cl = cos(along), sl = sin(along);      // the line it rows along
		float push = forward * cl + up * sl;
		float wave = p < power ? -cos(3.14159265 * p / power) : cos(3.14159265 * (p - power) / (1.0 - power));
		float edge = p < 0.045 ? 1.0 - ease(p / 0.09 + 0.5) : p > 0.955 ? 1.0 - ease((p - 1.0) / 0.09 + 0.5) : ease((p - power) / 0.09 + 0.5);
		float w = ease(m / 0.15), fan = clamp(work - m, 0.0, 0.3), open = ease(work / 0.25), on = open * (1.0 - brake);
		float far = 1.05 * push / sqrt(abs(push) + 0.1) * wave;
		float a = lerp(lerp(B.w, B.y, open), 0.14, brake) + on * B.x * (far * cl - fan * cos(6.2831853 * p));
		float d = lerp(lerp(0.3 * B.z, B.z, open), -0.2, brake) + on * B.x * far * sl;
		float f = on * (along + 1.5707963 * (edge * w + 0.5 * (1.0 - w))) - 0.5 * brake * up;
		a = clamp(a, -0.45, 1.5);
		d = clamp(d, -0.6, 1.4);
		float ca = cos(a), sa = sin(a), cd = cos(d), sd = sin(d);
		e = float3(side * ca * cd, -sd, sa * cd);
		n = float3(-side * sa, 0.0, ca) * cos(f) + float3(-side * ca * sd, -cd, -sa * sd) * sin(f);
		n = n / max(length(n), 1e-6);
		c = cross(n, e) * side;
		shut = 1.0 - open;
	}
	float3 slice(float3 v, float sn, float cs) { return float3(cs * v.x + sn * v.z, v.y, cs * v.z - sn * v.x); }      // turned with a slice of the body
};
FINS f;
f.phase = Phase; f.amp = Amp * Body.z; f.bend = Bend * Body.y; f.pivot = Body.x;
f.a0 = Stroke.x; f.a1 = Stroke.y; f.a2 = Stroke.z; f.wave = Stroke.w;
float3 rest = float3(LP.y, LP.z, -LP.x) * 0.01, p = rest;
float s = saturate(p.z + Body.x);
float size = max(length(Ez), 1e-6);
float3 bx = float3(1.0, 0.0, 0.0), by = float3(0.0, 1.0, 0.0), bz = float3(0.0, 0.0, 1.0);      // what the body's own axes have become at this point
@OWN@
float3 now;
bool whole = abs(bx.x - 1.0) + abs(by.y - 1.0) + abs(bz.z - 1.0) > 1e-5;                   // the skin's turn is more than its slice's
if (abs(Fin.y) > 0.5) {
	float side = Fin.y > 0.0 ? 1.0 : -1.0, u = Fin.x;
	float3 e0 = float3(Arm.x * side, Arm.y, Arm.z), c0 = float3(Chord.x * side, Chord.y, Chord.z), n0 = cross(e0, c0);      // the straight fin's axes, mirrored for the left one
	float forward = side > 0.0 ? K.y : K.x, lift = K.z - side * X.x, brake = Body.w > 0.0 ? 0.0 : saturate(X.y);
	float stroke = Pect + (side > 0.0 ? Beat.x : 0.0) - Beat.z * (u - Root.w), h = 0.02;
	f.blade(side, stroke - Beat.z * h, forward, lift, Pamp, brake, Blade, Beat.y);
	float3 softly = f.e, twist = f.c;
	f.blade(side, stroke + Beat.z * h, forward, lift, Pamp, brake, Blade, Beat.y);
	softly = (softly - f.e) / (2.0 * h);                                       // how a soft fin's bending turns its rays from root to tip,
	twist = (twist - f.c) / (2.0 * h);                                         // and its face
	f.blade(side, stroke, forward, lift, Pamp, brake, Blade, Beat.y);
	float3 q = p - float3(Root.x * side, Root.y, Root.z - Body.x);
	float foot = f.ease(u / max(Beat.w, 1e-3));
	float3 across = c0 + (f.c - c0) * foot;                                    // its foot is fast to the flank: further along it twists free of it
	float qe = dot(q, e0), qc = dot(q, c0) * (1.0 - Chord.w * f.shut * foot), qn = dot(q, n0);
	float3 r = f.e * qe + across * qc + cross(f.e, f.c) * qn;
	f.walk(Root.z);
	float a = f.angle(Root.z), sn = sin(a), cs = cos(a);
	now = f.slice(float3(Root.x * side, 0.0, 0.0) + r, sn, cs) + float3(f.lineX, Root.y, f.lineZ);
	// the turn of its skin: from the straight fin's axes to the bent one's
	float turnover = u < Beat.w ? 6.0 * (u / Beat.w) * (1.0 - u / Beat.w) / Beat.w : 0.0;      // how fast the foot lets go, along the fin
	float3 e1 = f.e + softly * u + ((f.c - c0) * turnover + twist * foot) * (qc / max(Arm.w, 1e-3)) - across * (dot(q, c0) * Chord.w * f.shut * turnover / max(Arm.w, 1e-3));
	e1 = f.slice(e1 / max(length(e1), 1e-6), sn, cs);
	float3 n1 = cross(e1, f.slice(across, sn, cs));
	n1 = n1 / max(length(n1), 1e-6);
	float3 c1 = cross(n1, e1);
	bx = e1 * e0.x + c1 * c0.x + n1 * n0.x;
	by = e1 * e0.y + c1 * c0.y + n1 * n0.y;
	bz = e1 * e0.z + c1 * c0.z + n1 * n0.z;
	whole = true;
} else {
	// the tail fin leans as it sweeps, its upper edge behind
	float lean = Body.w * X.y * cos(6.2831853 * (Phase - s / Stroke.w)) * f.ease((s - 0.78) / 0.12), sl = sin(lean), cl = cos(lean);
	float3 r = float3(p.x * cl - p.y * sl, p.y * cl + p.x * sl, p.z);
	float w = saturate(r.z + Body.x), past = r.z + Body.x - w;                 // what lies beyond the ends of the line goes straight on
	f.walk(w);
	float a = f.angle(w), sn = sin(a), cs = cos(a);
	now = f.slice(float3(r.x, r.y, past), sn, cs) + float3(f.lineX, 0.0, f.lineZ);
	// the skin turns with its slice, and a little more where the bend stretches the outer side and crowds the inner one
	float keep = max(1.0 - (f.angle(w + 0.004) - f.angle(w - 0.004)) / 0.008 * r.x, 0.05);
	float nx = dot(Nl, Ey) / size, nz = -dot(Nl, Ex) / size, level = nx * nx + nz * nz;
	float more = level > 1e-4 ? atan2(nx * nz * (1.0 - keep), keep * nx * nx + nz * nz) * min(level * 4.0, 1.0) : 0.0;
	Turned = float4(Ez / size, more - a);
	if (whole) {
		bx = f.slice(bx, sn, cs);
		by = f.slice(by, sn, cs);
		bz = f.slice(bz, sn, cs);
	}
}
if (whole) {
	float3 v = float3(by.z - bz.y, bz.x - bx.z, bx.y - by.x) * 0.5;
	float sine = length(v), cosine = (bx.x + by.y + bz.z - 1.0) * 0.5;
	v = sine > 1e-4 ? v / sine : float3(0.0, 1.0, 0.0);
	Turned = float4((Ey * v.x + Ez * v.y - Ex * v.z) / size, -atan2(sine, cosine));
}
float3 o = (now - rest) * 100.0;
return Ey * o.x + Ez * o.y - Ex * o.z;
