// The green turtle's pose: bigtank_turtle.stroke() of aquarium/tools, repeated for one vertex; aquarium/tools/bigtank_turtle_check.py runs this
// very file beside it. Body frame inside: x its right, y its back, z towards the tail; shell lengths. Capitals between at-signs are filled in
// from bigtank_turtle.py (bigtank_export_turtle.numbers).
// The mesh stands in its glide (bigtank_export_turtle.py). Each vertex carries where it is in its own part, which is what the stroke is made from:
//   Kind (the vertex colour's alpha x 7): 0 shell; 1 front flipper, 6 its claw; 2 hind flipper; 3 head above, 4 head's sides, 5 lids, 7 eyeball
//   Par (UV1), Par2.x (UV2)   front flipper: side x distance along it, across it (towards the hind edge), out of its upper face;
//                             hind flipper: side x (0.5 + across it), along it, out of its upper face; shell and head: not read
//   Par2.y                    which face of its sheet the point is on: 1 where the map's u, the way out of the surface and the map's v make
//                             a right hand (upper shell, a flipper's upper face), -1 where a left (the undersides, half of the head's sides)
// Inputs besides: LP (cm, the mesh's own place), Nl (its normal, in the world), Ex Ey Ez (the instance's axes in the world, as long as its
// scale), and the record, each by was(now, before) (Turtle.record, aquarium/handover/big-tank-turtle.md):
//   Phase  the beat, turns                         Amp   the stronger front flipper's share of the beat, 0 gliding .. 1
//   Bend   (right - left) / the stronger one       PAmp  the more folded flipper's fold, 0 .. 1
//   Pect   0.5 + 0.25 x (right fold - left fold) / the larger
//   K      the record's k, three values -1..1: the head's look right / 0.55 rad, up / 0.5 rad, the hind flippers' rudder / 0.75 rad
//   HasK   1 when the plug-in sends k. At 0 the head looks straight on and the rudder is guessed from Bend.
// Returns the offset in the world, cm. For the skin: V0 the normal now, V1 and V2 the way the map's u and v run on the surface there.
struct TURTLE {
	float phase, amp, gt, bt, own;
	float3 gd, u, bd, be, fC, fN;
	float ramp(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3.0 - 2.0 * t); }
	// the measured beat at a moment: the flipper's direction from elbow to tip, the elbow, the twist (nose down)
	void beat(float turns) {
		float a = 6.2831853 * turns, p = turns - floor(turns);
		float c1 = cos(a), s1 = sin(a), c2 = cos(2.0 * a), s2 = sin(2.0 * a), c3 = cos(3.0 * a), s3 = sin(3.0 * a), c4 = cos(4.0 * a), s4 = sin(4.0 * a);
		bd = float3(@TU_D0@) + float3(@TU_D1@) * c1 + float3(@TU_D2@) * s1 + float3(@TU_D3@) * c2 + float3(@TU_D4@) * s2
			+ float3(@TU_D5@) * c3 + float3(@TU_D6@) * s3 + float3(@TU_D7@) * c4 + float3(@TU_D8@) * s4;
		be = float3(@TU_UPPER@) + (float3(@TU_E1@) * c1 + float3(@TU_E2@) * s1 + float3(@TU_E3@) * c2 + float3(@TU_E4@) * s2) * @TU_FORE@;
		// (bigtank_turtle.TWIST: on its own flippers it holds them flatter, and turns them over a little past the end of the beat)
		if (own > 0.5) { p += p < 0.02 ? 1.0 : 0.0; bt = 0.017453293 * (44.0 - 66.0 * (ramp(0.12, 0.34, p) - ramp(0.90, 1.02, p))); }
		else bt = 0.017453293 * (72.0 - 100.0 * (ramp(0.20, 0.417, p) - ramp(0.86, 1.0, p)));
	}
	// which way the flipper's line runs, `rho` along it: the upper arm near the shoulder, the measured direction beyond, the tip a little late
	float3 dir(float rho) {
		float late = 0.045 * pow(max(saturate((rho - @TU_ARM@) / @TU_FORE@), 1e-9), 1.5);
		beat(phase - late);
		float3 d = gd + (bd - gd) * amp;
		d = d / length(d);
		float b = ramp(0.06, 0.36, rho);
		float3 D = u * (1.0 - b) + d * b;
		return D / length(D);
	}
	// across the flipper (fC) and out of its upper face (fN), for a line running along D, twisted by t
	void frame(float3 D, float t) {
		float h = max(sqrt(D.x * D.x + D.y * D.y), 1e-3), co = D.x / h, si = D.y / h;
		float3 C = float3(-D.z * co, -D.z * si, h), N = float3(-si, co, 0.0);
		fC = C * cos(t) + N * sin(t);
		fN = N * cos(t) - C * sin(t);
	}
};
TURTLE m;
float3 p = float3(LP.y, LP.z, -LP.x) * 0.01;
float size = max(length(Ez), 1e-6);
float3 n = float3(dot(Nl, Ey), dot(Nl, Ez), -dot(Nl, Ex)) / size;
float kind = floor(Kind * 7.0 + 0.5);
float side = Par.x < 0.0 ? -1.0 : 1.0;
// the record, read back
float left = Amp * (1.0 - max(Bend, 0.0)), right = Amp * (1.0 + min(Bend, 0.0));
// a turtle that swims by its own flippers says so in the half of Pect's circle the other never uses (bigtank_turtle.record)
float pect = Pect - floor(Pect), turned = Pect + 0.5 - floor(Pect + 0.5);
float own = abs(pect - 0.5) > 0.3125 ? 1.0 : 0.0;
float bal = clamp(own > 0.5 ? (turned - 0.5) * 8.0 : (Pect - 0.5) * 4.0, -1.0, 1.0);
float foldL = PAmp * (1.0 - max(bal, 0.0)), foldR = PAmp * (1.0 + min(bal, 0.0));
float flat_ = pow(max(min(foldL, foldR), 1e-9), 1.5);                 // lying on the sand: both flippers folded
float lookx = K.x * 0.55, looky = K.y * 0.5;
float rudder = HasK > 0.5 ? K.z * 0.75 : clamp(1.974 * Bend * (1.0 - PAmp) * (1.0 - PAmp), -0.75, 0.75) * (1.0 - flat_);
float lift = 0.45 * looky * (1.0 - flat_) - 0.06 * flat_;
float spread = own > 0.5 ? 0.08 + 0.64 * flat_ : 0.42 + 0.30 * flat_;      // and it trails its hind feet closer (bigtank_turtle.FEET)
// its front flippers then follow the head (bigtank_turtle.TRIM): their leading edges turn up with its look up, and apart with its look aside
float trimUp = own * 0.70 * looky * (1.0 - flat_), trimSide = own * 0.70 * lookx * (1.0 - flat_);
float mine = side < 0.0 ? left : right;
float3 now = p, v0 = n, v1 = float3(1.0, 0.0, 0.0), v2 = float3(0.0, 0.0, 1.0);
if (kind == 1.0 || kind == 6.0) {
	float r = abs(Par.x), fold = side < 0.0 ? foldL : foldR;
	m.phase = Phase;
	m.own = own;
	m.amp = mine;
	m.gd = float3(@TU_GLIDE_D@) + (float3(@TU_FOLD_D@) - float3(@TU_GLIDE_D@)) * fold;
	float3 ge = float3(@TU_UPPER@) + (float3(@TU_FOLD_E@) - float3(@TU_UPPER@)) * fold;
	m.gt = @TU_GLIDE_T@ + (@TU_FOLD_T@ - @TU_GLIDE_T@) * fold;
	m.beat(Phase);
	m.u = (ge + (m.be - ge) * mine) / @TU_ARM@;
	// the line from the shoulder to here, in three stretches (its bends lie at their ends), each by Gauss's four points
	float3 line_ = float3(@TU_SHOULDER@), acc;
	float lo = 0.0, hi, mid, hf;
#define STRETCH(to) hi = min(r, to); if (hi > lo) { mid = 0.5 * (lo + hi); hf = 0.5 * (hi - lo); acc = (m.dir(mid - hf * 0.8611363116) + m.dir(mid + hf * 0.8611363116)) * 0.3478548451 + (m.dir(mid - hf * 0.3399810436) + m.dir(mid + hf * 0.3399810436)) * 0.6521451549; line_ = line_ + acc * hf; lo = hi; }
	STRETCH(@TU_ARM@)
	STRETCH(0.36)
	STRETCH(1.0)
#undef STRETCH
	// under the shell it is pressed down, and bends up to its own line past the shell's edge (bigtank_turtle.clear)
	line_.y -= max(line_.y - float3(@TU_SHOULDER@).y - @TU_CLEAR_S@ * r, 0.0) * (1.0 - m.ramp(@TU_CLEAR_A@, @TU_CLEAR_B@, r));
	float3 D = m.dir(r);
	// turned down, the trim is left out of the down stroke (bigtank_turtle._flipper): `top` and `far` are the beat's 72 and 100 degrees (44 and 66)
	float trim = trimUp - side * trimSide;
	float top = own > 0.5 ? 0.76794487 : 1.2566371, far = own > 0.5 ? 1.15191731 : 1.7453293;
	if (trim < 0.0) trim *= 1.0 - mine * (1.0 - (top - m.bt) / far);
	m.frame(D, (m.gt + (m.bt - m.gt) * mine - trim) * m.ramp(0.05, 0.34, r));
	float3 C1 = m.fC, N1 = m.fN;
	float3 q = line_ + C1 * Par.y + N1 * Par2.x;
	now = float3(side * q.x, q.y, q.z);
	// the normal: out of the glide's frame, into this one
	float3 d0 = float3(@TU_GLIDE_D@);
	d0 = d0 / length(d0);
	float b0 = m.ramp(0.06, 0.36, r);
	float3 D0 = float3(@TU_UPPER@) * ((1.0 - b0) / @TU_ARM@) + d0 * b0;
	D0 = D0 / length(D0);
	m.frame(D0, @TU_GLIDE_T@ * m.ramp(0.05, 0.34, r));
	float3 ne = float3(side * n.x, n.y, n.z);
	float3 np = float3(dot(ne, D0), dot(ne, m.fN), dot(ne, m.fC));
	float3 nn = D * np.x + N1 * np.y + C1 * np.z;
	v0 = float3(side * nn.x, nn.y, nn.z);
	v1 = float3(D.x, side * D.y, side * D.z);
	v2 = float3(side * C1.x, C1.y, C1.z);
} else if (kind == 2.0) {
	float3 hip = float3(@TU_HIP@);
	float w = 6.2831853 * Phase;
	float a = side * (spread + 0.05 * sin(w) * mine) + rudder, a0 = side * 0.42;
	float up = lift + 0.10 * cos(w) * mine;
	float xs = Par.x - side * 0.5, l = Par.y;
	float sl = (1.6 * up * l - 0.02) / @TU_HIND@, sl0 = -0.02 / @TU_HIND@;      // how the flipper's height changes along it, now and in the glide
	float sa = sin(a), ca = cos(a), s0 = sin(a0), c0 = cos(a0);
	// on its own flippers its hind feet are turned, outer edges down: its fin and its rudder (bigtank_turtle.FEET)
	float tilt = own * 0.69813170 * m.ramp(0.0, 0.10, l) * max(1.0 - 2.2 * flat_, 0.0), st = sin(tilt), ct = cos(tilt), drop = Par2.x * ct - side * xs * st;
	xs = xs * ct + side * Par2.x * st;
	now = float3(side * hip.x + sa * l + xs * ca, hip.y + drop + (0.8 * up * l - 0.02) * l / @TU_HIND@, hip.z + ca * l - xs * sa);
	float3 np = float3(n.x * c0 - n.z * s0, n.y, n.x * s0 + n.z * c0);
	np = float3(np.x * ct + side * np.y * st, np.y * ct - side * np.x * st, np.z);
	np.z = np.z + (sl0 - sl) * np.y;
	v0 = float3(np.x * ca + np.z * sa, np.y, np.z * ca - np.x * sa);
	v1 = float3(ca * ct, -side * st, -sa * ct);
	v2 = float3(sa, sl, ca);
} else if (kind >= 3.0) {
	// the neck bends as an arc, the head beyond it stays straight
	float base = @TU_NECK@, d = max(base - p.z, 0.0);
	// (no smaller than 0.02: the arc's radius is 0.20 / k, and a card's sin() is a little out, which a huge radius turns into steps in the neck.
	// Below it ux and uy shrink with the look instead, and the bend still goes smoothly to nothing)
	float k = max(sqrt(lookx * lookx + looky * looky), 0.02), ux = lookx / k, uy = looky / k;
	float th = k * min(d / 0.20, 1.0), rad = 0.20 / k, beyond = max(d - 0.20, 0.0);
	float sh = sin(0.5 * th), over = 2.0 * sh * sh, sn = sin(th), cs = 1.0 - over;
	float fwd = rad * sn + beyond * cs, off = rad * over + beyond * sn;
	float s = p.x * ux + p.y * uy;
	now = float3(p.x + ux * (off - s * over), p.y + uy * (off - s * over), d > 0.0 ? base - fwd + s * sn : p.z);
	float nu = n.x * ux + n.y * uy, nf = -n.z;
	float au = -nu * over + nf * sn, af = -nf * over - nu * sn;
	v0 = float3(n.x + ux * au, n.y + uy * au, n.z - af);
	// the map runs round the head and along it: along it is all that is needed here
	v2 = float3(-sn * ux, -sn * uy, cs);
}
// the map's u and v on the surface itself, square to the normal. Leaning the sheet's own axes onto the surface goes wrong where it turns steep
// (the shell's rim, a flipper's round leading edge): there u still runs square to the sheet's v axis, and v square to its u axis.
float3 nb = v0 / max(length(v0), 1e-6);
float3 c1 = cross(nb, v2) * Par2.y, c2 = kind >= 3.0 ? v2 - nb * dot(v2, nb) : cross(v1, nb) * Par2.y;
// edge on (the very rim, where the two faces of a sheet meet) the cross product has nothing to stand on: there the sheet's own axis is right
float l1 = length(c1), l2 = length(c2);
v1 = lerp(v1, c1 / max(l1, 1e-4), saturate(l1 * 4.0 - 0.4));
v2 = lerp(v2, c2 / max(l2, 1e-4), saturate(l2 * 4.0 - 0.4));
V0 = (Ey * v0.x + Ez * v0.y - Ex * v0.z) / size;
V1 = (Ey * v1.x + Ez * v1.y - Ex * v1.z) / size;
V2 = (Ey * v2.x + Ez * v2.y - Ex * v2.z) / size;
float3 o = (now - p) * 100.0;
return Ey * o.x + Ez * o.y - Ex * o.z;
