// home-reef: a seahorse (SM_HomeReef_Seahorse, _v1, _v2), every vertex where aquarium/tools/home_reef_seahorse.py Horse.posed() puts it, from the
// record alone (home_reef.RECORDS, "seahorse"). home_reef_move_check.py lays this text beside the Python, vertex by vertex, in mm.
// One skin: a vertex is C(u) + across * X + out * O + along * T, where C is the middle line and its axes as Line() bends them from the record's curl, bow,
// head and snap. The line's heading is worked out exactly: each of its bends integrates to a smootherstep of the plan's place, the coil to a polynomial
// (Line() sums the same on a grid of 449); its place by Simpson's rule from the trunk's middle, where the body's frame is held.
// Worked in the body's frame, body lengths (x its right, y up, z toward its back); the mesh is that in glTF metres, so its local X = -z, Y = x, Z = y, cm.
// Inputs:
//   LP, N0   the vertex and its normal where nothing moves them (the mesh's own, Unreal's local axes): the mesh is drawn holding on (curl 1)
//   UV1      (u, part): its place along the middle line from the lips (0) to the tail's tip (@END@); 0 skin, 1 eye, 2 back fin, 3 side fin, 4 anal fin
//   UV2      (across, out) from that line;  UV3 (along, free): along the line (the eyes only), how far out a fin (0..1)
//   Phase Amp Bend Pect Pamp K   the record: the back fin's wave (turns) and its work, the head turned (-1..1), the side fins' flutter and work;
//            K = (curl, bow, snap)
//   Ex Ey Ez the instance's axes in the world, as long as its scale (its length)
// Returns how far to move the vertex (cm, the world). Nrm: its normal in the world.
struct HRHORSE {
	float curl, bow, snap;
	float s5(float q) { q = saturate(q); return q * q * q * (10.0 + q * (-15.0 + 6.0 * q)); }
	float ease(float q) { q = saturate(q); return q * q * (3.0 - 2.0 * q); }
	float plan(float u) {                                               // home_reef_seahorse.plan: (0, .305, .575, END) -> (0, .25, .52, END)
		if (u < 0.305) return u * (0.25 / 0.305);
		if (u < 0.575) return 0.25 + (u - 0.305);
		return 0.52 + (u - 0.575) * ((@END@ - 0.52) / (@END@ - 0.575));
	}
	float coil(float u) {                                               // the integral of (1 + .35 (u - .8)) ease((u - .735) / .065) from 0 to u
		float w = 0.065, A = 1.0 + 0.35 * (0.735 - 0.8), B = 0.35 * w;
		if (u <= 0.735) return 0.0;
		if (u < 0.8) { float s = (u - 0.735) / w, s3 = s * s * s, s4 = s3 * s; return w * (A * (s3 - 0.5 * s4) + B * (0.75 * s4 - 0.4 * s4 * s)); }
		float e = u - 0.8;
		return w * (0.5 * A + 0.35 * B) + e + 0.175 * e * e;
	}
	float H(float u) {                                                  // the heading less its value at the lips: Line()'s run(k)
		float v = plan(u);
		float h = -1.50 * s5((v - 0.150) / 0.072) - 0.42 * s5((v - 0.222) / 0.078) - 0.12 * s5((v - 0.30) / 0.10) + 0.52 * s5((v - 0.40) / 0.13)
		        - 0.42 * s5((v - 0.53) / 0.17) - 1.7 * s5((v - 0.72) / 0.32) - 1.7 * s5((v - 1.0) / (@END@ - 1.0));
		h -= curl * 30.0 * coil(u);
		h += (@LIFT@ * snap - @BOW@ * bow) * s5((v - 0.160) / 0.115);
		return h;
	}
	float head(float u, float h0) { return H(u) - h0 - 1.62; }          // 0 straight back, -pi/2 straight down
	// the line's place at u (up, back from the trunk's middle, plus AT): Simpson's rule on @NS@ pieces
	float2 at(float u, float h0) {
		float a = @FIXED@, dz = (u - a) / @NS@;
		float2 sum = float2(0.0, 0.0);
		for (int i = 0; i <= @NS@; i++) {
			float g = head(a + dz * i, h0);
			float wgt = (i == 0 || i == @NS@) ? 1.0 : ((i % 2 == 1) ? 4.0 : 2.0);
			sum += wgt * float2(sin(g), cos(g));
		}
		return float2(@AT_UP@, @AT_BACK@) + sum * (dz / 3.0);
	}
	float side(float u) {                                               // the coils lie side by side; |k| = -k beyond .70 (every bend there is toward the front)
		if (u <= 0.70) return 0.0;
		float wound = -(H(u) - H(0.70)) / 6.28318530718;
		return @SPREAD@ * ease(curl) * max(wound - 0.55, 0.0);
	}
	float3 turn(float3 v, float3 ax, float c, float s) { return v * c + cross(ax, v) * s + ax * dot(v, ax) * (1.0 - c); }
};
HRHORSE z;
z.curl = K.x; z.bow = K.y; z.snap = K.z;
float u = UV1.x, part = UV1.y, X = UV2.x, O = UV2.y, T = UV3.x, fr = UV3.y;
float h0 = z.H(@FIXED@);
float h = z.head(u, h0);
float2 ub = z.at(u, h0);
float3 C = float3(z.side(u), ub.x, ub.y);
float3 along = float3(0.0, sin(h), cos(h)), out_ = float3(0.0, cos(h), -sin(h)), across = float3(1.0, 0.0, 0.0);
// the rest normal (the mesh's, drawn at curl 1) in the line's frame there, turned with the line
float3 n0 = float3(N0.y, N0.z, -N0.x);
z.curl = 1.0; z.bow = 0.0; z.snap = 0.0;
float hm = z.head(u, z.H(@FIXED@));
z.curl = K.x; z.bow = K.y; z.snap = K.z;
float na = dot(n0, float3(0.0, cos(hm), -sin(hm))), nb = dot(n0, float3(0.0, sin(hm), cos(hm)));
float3 n = float3(n0.x, 0.0, 0.0) + na * out_ + nb * along;
// the fins: a wave down the back fin, a flutter on the side fins
float side_x = X;
if (abs(part - 2.0) < 0.5) side_x += 0.0085 * Amp * fr * sin(6.28318530718 * (Phase - (u - 0.462) / 0.045));
if (abs(part - 3.0) < 0.5) side_x += 0.006 * Pamp * fr * sin(6.28318530718 * (Pect - O / 0.03)) * sign(X);
float3 P = C + side_x * across + O * out_ + T * along;
float hd = @TURN_HEAD@ * Bend;
if (abs(hd) > 0.0) {                                                    // the head turns on the neck: all of the skin above it, about the neck's own line
	float lo = @LO@, hi = @HI@;
	float2 rb = z.at(hi, h0);
	float3 root = float3(z.side(hi), rb.x, rb.y), ax = normalize(float3(0.0, 1.0, 0.12));
	float t = -hd * (1.0 - z.ease((u - lo) / (hi - lo)));
	float c = cos(t), s = sin(t);
	P = root + z.turn(P - root, ax, c, s);
	n = z.turn(n, ax, c, s);
}
float3 Lnew = float3(-P.z, P.x, P.y) * 100.0, dl = Lnew - LP;
Nrm = normalize(Ex * (-n.z) + Ey * n.x + Ez * n.y);
return Ex * dl.x + Ey * dl.y + Ez * dl.z;
