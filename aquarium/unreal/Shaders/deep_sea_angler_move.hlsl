// The anglerfish (SM_DeepSea_Angler): every vertex where aquarium/tools/deep_sea_angler.py posed() puts it, from the record alone
// (deep_sea_angler.pose() of the world turns the record into the pose; deep_sea_move_check.py holds this text and the Python together, in mm).
// Everything is worked in the fish's own frame, metres of the shape (x its right, y its back, z toward its tail; the mesh is that / @FULL@ in glTF, so
// that in Unreal its local X = -z, Y = x, Z = y, cm, one metre long). Inputs:
//   LP, N0      the vertex and its normal where nothing moves them (the mesh's own, Unreal's local axes)
//   UV1         (u, s): across a fan and along its rays; round and along the rod
//   UV2         (a, b): a fan's ray length (reach, 1 the mean) and how far off its middle sheet (shape metres); on the rod (its radius, 0)
//   UV3         a back or belly fan's: its ray's root height on the body and how it changes across; the tail's and side fins': the next rays' lengths
//   VC          g: the body's share of the lower jaw; r: the part x 32 (0 body, 1 tail fan, 2 back fan, 3 belly fan, 4 right side fin, 5 left side fin, 6 rod, 7 lure)
//   Phase Amp Bend K   the record: the rear's wave (turns), its size (of 1 radian), the curve that steers (of 0.55 radian); K the three fans -1 shut .. 1 open
//   XA XB XC XD XE     its 18 numbers: x0..x3, x4..x7, x8..x11, x12..x15, (x16, x17)
//   Ex Ey Ez    the instance's axes in the world, as long as its scale
// Returns how far to move the vertex (cm, the world). Nrm: its normal in the world.
struct DSANGLER {
	float amp, bias, q;
	float ss(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3.0 - 2.0 * t); }
	float sm(float x) { x = saturate(x); return x * x * (3.0 - 2.0 * x); }
	// the rear's middle line at beat qq: its angle and place at z (bend() of deep_sea_motion.py, on the world's grid of @NG@)
	float3 bent(float3 p, float qq, out float beta) {
		beta = 0.0;
		if (p.z <= @BEND0@) return p;
		float zc = min(p.z, @TIP@), h = (@TIP@ - @BEND0@) / (@NG@ - 1.0);
		float cx = 0.0, cz = @BEND0@, ps = 0.0, pc = 0.0, pb = 0.0, px = 0.0, pz = 0.0;
		for (int i = 0; i < @NG@; i++) {
			float g = @BEND0@ + h * i;
			float rise = sm((g - @BEND0@) / @QUICKLY@) * (@REACH_ROOT@ + (@REACH_TIP@ - @REACH_ROOT@) * (g - @BEND0@) / (@TIP@ - @BEND0@));
			float b = amp * rise * sin(6.28318530718 * (qq - (g - @BEND0@) / @WAVE@)) + bias * sm((g - @BEND0@) / (@ZJ@ - @BEND0@));
			float s = sin(b), c = cos(b);
			if (i > 0) { cx += (s + ps) * 0.5 * h; cz += (c + pc) * 0.5 * h; }
			if (i > 0 && (g >= zc || i == @NG@ - 1)) {
				float f = (zc - (g - h)) / h;
				beta = pb + (b - pb) * f;
				float mx = px + (cx - px) * f, mz = pz + (cz - pz) * f, past = p.z - zc;
				float sb = sin(beta), cb = cos(beta);
				return float3(mx + p.x * cb + past * sb, p.y, mz - p.x * sb + past * cb);
			}
			ps = s; pc = c; pb = b; px = cx; pz = cz;
		}
		return p;
	}
	float3 rot(float3 n, float b) { return float3(n.x * cos(b) + n.z * sin(b), n.y, -n.x * sin(b) + n.z * cos(b)); }
	// a fan's middle sheet at column c (of nu) and row j (of na), marched out from its root ray by ray (fan_points of deep_sea_angler.py)
	float3 march(float U, int j, int na, float3 root, float3 dir, float3 mean_dir, float lens, float3 nrm, float curl, float wrist) {
		float3 at = root;
		float cc = curl * (0.7 + 0.6 * U);
		for (int k = 1; k < 32; k++) {
			if (k > j) break;
			float s0 = pow((k - 1.0) / (na - 1.0), 0.9), s1 = pow(k / (na - 1.0), 0.9), mid = 0.5 * (s0 + s1);
			float w = wrist > 0.0 ? 1.0 - ss(0.78 * wrist, 1.06 * wrist, mid) : 0.0;
			float3 way = normalize(dir * (1.0 - w) + mean_dir * w);
			float c = cc * mid * 1.3;
			way = normalize(way * cos(c) + nrm * sin(c));
			at += way * ((s1 - s0) * lens);
		}
		return at;
	}
};
DSANGLER a;
a.amp = Amp; a.bias = Bend * 0.55; a.q = Phase;
int part = int(VC.r * 255.0 / 32.0 + 0.5);
float3 P0 = float3(LP.y, LP.z, -LP.x) * (@FULL@ / 100.0);              // the vertex in the fish's frame at rest, shape metres
float3 n0 = normalize(float3(N0.y, N0.z, -N0.x));
float3 X = float3(1.0, 0.0, 0.0);
float3 P = P0, n = n0;
float beta;
if (part == 0) {                                                       // skin, teeth, eyes, gills: the lower jaw by its share, then the rear's wave
	float jaw = @JAW_SHUT@ + XE.x * (@JAW_WIDE@ - @JAW_SHUT@), ang = VC.g * jaw;
	float y = P0.y - (@HINGE_Y@), z = P0.z - (@HINGE_Z@);
	P = float3(P0.x, @HINGE_Y@ + y * cos(ang) - z * sin(ang), @HINGE_Z@ + y * sin(ang) + z * cos(ang));
	n = float3(n0.x, n0.y * cos(ang) - n0.z * sin(ang), n0.y * sin(ang) + n0.z * cos(ang));
	P = a.bent(P, a.q, beta);
	n = a.rot(n, beta);
} else if (part <= 5) {
	int nu, na;
	float U = UV1.x, s = UV1.y, late = 0.0, fold = 0.0, wrist = 0.0, curl, lens, side = 1.0;
	float3 nrm = X, e = X, t = X;
	float spread = 0.0;
	if (part == 1) {
		nu = @TAIL_NU@; na = @TAIL_NA@;
		spread = @TAIL_G0@ + (K.x + 1.0) * 0.5 * (@TAIL_G1@ - @TAIL_G0@);
		curl = clamp(0.6 * XD.y * 0.7, -0.4, 0.4);
		late = 0.05; fold = 0.10;
	} else if (part <= 3) {
		nu = part == 2 ? @DORSAL_NU@ : @ANAL_NU@; na = part == 2 ? @DORSAL_NA@ : @ANAL_NA@;
		side = part == 2 ? 1.0 : -1.0;
		curl = clamp(0.6 * (part == 2 ? XD.z : XD.w) * 0.7, -0.5, 0.5);
		late = @LATE@ * (part == 2 ? @DORSAL_LONG@ : @ANAL_LONG@);
	} else {
		nu = @PECT_NU@; na = @PECT_NA@;
		float sg = part == 4 ? 1.0 : -1.0;
		float phi = part == 4 ? XA.y : XA.x, psi = part == 4 ? XA.w : XA.z;
		float pl = part == 4 ? atan2(XB.w, XB.y) : atan2(XB.z, XB.x);
		float op = part == 4 ? XC.y : XC.x, prate = (part == 4 ? XD.x : XC.w) * 4.0;
		float3 e0 = float3(@PECT_OUT_X@ * sg, @PECT_OUT_Y@, @PECT_OUT_Z@);
		float3 f1 = normalize(float3(0.0, 0.0, 1.0) - e0.z * e0);
		float3 f2 = cross(e0, f1);
		f2 = f2.y > 0.0 ? -f2 : f2;
		float3 dd = cos(pl) * f1 + sin(pl) * f2;
		e = cos(phi) * e0 + sin(phi) * dd;
		float3 w = cos(phi) * dd - sin(phi) * e0, g = cross(e, w);
		nrm = cos(psi) * w + sin(psi) * g;
		t = cos(psi) * g - sin(psi) * w;
		spread = 1.12 * (@PECT_G0@ + op * (@PECT_G1@ - @PECT_G0@));
		curl = -clamp(0.22 * prate, -0.6, 0.6) * cos(psi);
		wrist = @PECT_ARM@;
		side = sg;
	}
	int c = int(U * (nu - 1.0) + 0.5), j = int(pow(saturate(s), 1.0 / 0.9) * (na - 1.0) + 0.5);
	// the sheet at this point and its four neighbours on the grid (one-sided at the edges, as numpy's gradient)
	int c0 = c > 0 ? c - 1 : c, c1 = c < nu - 1 ? c + 1 : c, j0 = j > 0 ? j - 1 : j, j1 = j < na - 1 ? j + 1 : j;
	float3 G0 = X, G1 = X, G2 = X, G3 = X, G4 = X;
	float mean_c = 0.0;
	if (part >= 4) { float dg = 2.0 * spread / (nu - 1.0); mean_c = sin(nu * dg * 0.5) / (nu * sin(dg * 0.5)); }
	for (int m = 0; m < 5; m++) {
		int cm = m == 1 ? c0 : (m == 2 ? c1 : c), jm = m == 3 ? j0 : (m == 4 ? j1 : j);
		float Uc = cm / (nu - 1.0), sj = pow(jm / (na - 1.0), 0.9), g, ln;
		float3 rt, dr, md = X;
		if (part == 1) {
			g = (2.0 * Uc - 1.0) * spread;
			rt = float3(0.0, (2.0 * Uc - 1.0) * @TAIL_ROOT@, @TAIL_Z@);
			dr = float3(0.0, sin(g), cos(g));
			ln = @TAIL_LONG@ * (m == 1 ? UV3.x : (m == 2 ? UV3.y : UV2.x)) * (1.0 - 0.20 * pow(abs(2.0 * Uc - 1.0), 2.0));
		} else if (part <= 3) {
			float z = part == 2 ? @DORSAL_Z0@ + (@DORSAL_Z1@ - @DORSAL_Z0@) * Uc : @ANAL_Z0@ + (@ANAL_Z1@ - @ANAL_Z0@) * Uc;
			float o = part == 2 ? (K.y + 1.0) * 0.5 : (K.z + 1.0) * 0.5;
			float c0d = part == 2 ? @DORSAL_C0@ : @ANAL_C0@, c1d = part == 2 ? @DORSAL_C1@ : @ANAL_C1@, o0d = part == 2 ? @DORSAL_O0@ : @ANAL_O0@, o1d = part == 2 ? @DORSAL_O1@ : @ANAL_O1@;
			float an = radians((c0d + (c1d - c0d) * Uc) * (1.0 - o) + (o0d + (o1d - o0d) * Uc) * o);
			rt = float3(0.0, UV3.x + UV3.y * (Uc - U), z);
			dr = float3(0.0, side * sin(an), cos(an));
			ln = (part == 2 ? @DORSAL_LONG@ : @ANAL_LONG@) * UV2.x * (0.42 + 0.58 * sin(3.14159265359 * (0.10 + 0.72 * Uc)));
		} else {
			g = (2.0 * Uc - 1.0) * spread;
			rt = float3(@PECT_AT_X@ * side, @PECT_AT_Y@, @PECT_AT_Z@) - e * 0.010 + t * ((2.0 * Uc - 1.0) * 0.0120);
			dr = cos(g) * e + sin(g) * t;
			md = mean_c * e;
			ln = @PECT_LONG@ * (m == 1 ? UV3.x : (m == 2 ? UV3.y : UV2.x)) * (1.0 - 0.36 * pow(abs(2.0 * Uc - 1.0), 2.2));
		}
		float3 at = a.march(Uc, jm, na, rt, dr, md, ln, nrm, curl, wrist), here;
		if (part == 1) {
			float b0, b1;
			float3 p0 = a.bent(at, a.q - late * sj, b0), p1 = a.bent(at, a.q - late * sj - fold * sj, b1);
			float wf = pow(abs(2.0 * Uc - 1.0), 1.5);
			here = p0 * (1.0 - wf) + p1 * wf;
		} else {
			here = a.bent(at, a.q - late * sj, beta);
		}
		if (m == 0) G0 = here; else if (m == 1) G1 = here; else if (m == 2) G2 = here; else if (m == 3) G3 = here; else G4 = here;
	}
	float3 du = (G2 - G1) / max(float(c1 - c0), 1.0), ds = (G4 - G3) / max(float(j1 - j0), 1.0);
	float3 cn = cross(du, ds);
	n = cn / max(length(cn), 1e-12);
	P = G0 - n * (UV2.y * (part == 1 ? 1.0 : side));
} else if (part == 6) {                                                // the rod, bowed a little
	float th = @ROD_REST@ + XC.z;
	float3 d = float3(0.0, cos(th), -sin(th)), up = cross(d, X);
	float s = UV1.y, bow = -0.16 * pow(s, 1.6), ang = 6.28318530718 * UV1.x;
	float3 mid = float3(0.0, @ROD_AT_Y@, @ROD_AT_Z@) + d * (s * @ROD_L@) - up * (bow * @ROD_L@ * 0.5);
	n = cos(ang) * X + sin(ang) * up;
	P = mid + UV2.x * n;
} else {                                                               // the lure on its end
	float3 d = float3(0.0, cos(@ROD_REST@), -sin(@ROD_REST@));
	float3 d1 = normalize(d - cross(d, X) * (-0.16 * 0.8));
	float3 c0 = float3(0.0, @ROD_AT_Y@, @ROD_AT_Z@) + d * @ROD_L@ - cross(d, X) * (-0.16 * @ROD_L@ * 0.5) + d1 * (@LURE@ * 1.1);
	float3 L = float3(dot(P0 - c0, X), dot(P0 - c0, d1), dot(P0 - c0, cross(X, d1)));
	float3 Ln = float3(dot(n0, X), dot(n0, d1), dot(n0, cross(X, d1)));
	float th = @ROD_REST@ + XC.z;
	d = float3(0.0, cos(th), -sin(th));
	d1 = normalize(d - cross(d, X) * (-0.16 * 0.8));
	float3 tip = float3(0.0, @ROD_AT_Y@, @ROD_AT_Z@) + d * @ROD_L@ - cross(d, X) * (-0.16 * @ROD_L@ * 0.5);
	P = tip + d1 * (@LURE@ * 1.1) + L.x * X + L.y * d1 + L.z * cross(X, d1);
	n = Ln.x * X + Ln.y * d1 + Ln.z * cross(X, d1);
}
float3 Lnew = float3(-P.z, P.x, P.y) * (100.0 / @FULL@), dl = Lnew - LP;
Nrm = normalize(Ex * (-n.z) + Ey * n.x + Ez * n.y);
return Ex * dl.x + Ey * dl.y + Ez * dl.z;
