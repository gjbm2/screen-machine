// The terrarium's river turtle, one vertex: aquarium/tools/terrarium_turtle.py's pose() line for line (and its elbow()), so that the engine draws
// the animal the world moves. aquarium/tools/terrarium_move_check.py runs this very text beside pose() on every vertex, in millimetres.
// Inputs, the mesh (aquarium/tools/terrarium_export.py): LP (cm; shell lengths x 100 in Unreal's frame: x the nose, y right, z up), Nl (its normal, world),
// UV1 (LEG: along, lat; NECK: along, right; HEAD: right, up), UV2 (LEG: thick, part; NECK: up, part; HEAD: forward, part; part 0 shell, 1..4 legs, 5 neck, 6 head),
// UV3, UV4 (the anchor right, up; tail, stay). Ex Ey Ez: the instance's axes in the world, as long as its scale (the shell's length): nose, right, up.
// The record (terrarium.py's header): Out x[0]; Look x[1], x[2] (over 1.2 rad); A0..A3 the ankles x[3..14], each from its hip in 1.25 leg lengths;
// T0..T3 the toes' way x[15..26]; P0..P3 the soles' way x[27..38]; Spread: k[0..2], bend.
// Returns the offset in the world, cm. Nrm: the posed normal, world.
// Inside: the body's own frame, shell lengths: x right, y up, z to the tail, the nose at z = -0.5.
struct TURTLE {
	float3 unit(float3 v) { return v / max(length(v), 1e-9); }
	float side(int j) { return (j == 0 || j == 2) ? -1.0 : 1.0; }
	float leg(int j) { return j < 2 ? 0.36 : 0.40; }                       // the record's leg length (REC_LEG): the ankles are sent in 1.25 of these
	float foot(int j) { return j < 2 ? @FOOT_F@ : @FOOT_H@; }
	float2 bone(int j) { return j < 2 ? float2(@BONE_F@) : float2(@BONE_H@); }
	float3 hip(int j) { return j == 0 ? float3(-0.27, -0.075, -0.31) : j == 1 ? float3(0.27, -0.075, -0.31) : j == 2 ? float3(-0.25, -0.075, 0.33) : float3(0.25, -0.075, 0.33); }
	float3 root(int j) { return hip(j) + float3(-side(j) * @ROOT_IN@, 0.0, j < 2 ? @ROOT_Z@ : -@ROOT_Z@); }
	// elbow(): two bones of their own lengths, the joint toward a pole out, up and back (knee: forward); one that would stand above its root under the shell is turned down
	float3 elbow(int j, float3 h, float3 f) {
		float3 d = f - h;
		float far = length(d);
		float2 lb = bone(j) * max(far / (0.995 * (bone(j).x + bone(j).y)), 1.0);
		float fc = max(far, abs(lb.x - lb.y) + 1e-3);
		float x = (lb.x * lb.x - lb.y * lb.y + fc * fc) / (2.0 * fc);
		float bend = sqrt(max(lb.x * lb.x - x * x, 0.0));
		float3 u = d / max(far, 1e-9);
		float3 pole = float3(side(j) * @POLE_X@, @POLE_Y@, j < 2 ? @POLE_Z@ : -@POLE_Z@);
		pole = unit(pole - dot(pole, u) * u);
		float3 down = float3(side(j) * 0.5, -1.0, 0.0);
		down = unit(down - dot(down, u) * u);
		float3 knee = h + u * x + pole * bend;
		for (int k = 0; k < 5; k++) {
			float3 q = unit(pole * (1.0 - 0.25 * k) + down * (0.25 * k));
			knee = h + u * x + q * bend;
			if (knee.y <= h.y || (knee.x / @PLAN_X@) * (knee.x / @PLAN_X@) + (knee.z / @PLAN_Z@) * (knee.z / @PLAN_Z@) >= 1.0) break;
		}
		return knee;
	}
	// _bent(): the leg's middle line at s (0 hip, 1 knee, 2 ankle, then shell lengths along the foot), its corners rounded
	float3 at, t;
	void bent(float s, float3 p0, float3 p1, float3 p2, float3 p3, float fl) {
		float3 e1 = p1 - p0, e2 = p2 - p1, e3 = p3 - p2;
		at = s < 1.0 ? p0 + e1 * s : s < 2.0 ? p1 + e2 * (s - 1.0) : p2 + e3 / fl * (s - 2.0);
		t = s < 1.0 ? unit(e1) : s < 2.0 ? unit(e2) : unit(e3);
		if (s > 0.78 && s < 1.22) {
			float q = s < 1.0 ? 0.5 * (s - 0.78) / 0.22 : 0.5 + 0.5 * (s - 1.0) / 0.22;
			float3 A = p1 - e1 * 0.22, B = p1 + e2 * 0.22;
			at = (1.0 - q) * (1.0 - q) * A + 2.0 * q * (1.0 - q) * p1 + q * q * B;
			t = unit((1.0 - q) * (p1 - A) + q * (B - p1));
		}
		if (s > 1.87 && s < 2.0286) {
			float q = s < 2.0 ? 0.5 * (s - 1.87) / 0.13 : 0.5 + 0.5 * (s - 2.0) / 0.0286;
			float3 A = p2 - e2 * 0.13, B = p2 + e3 / fl * 0.0286;
			at = (1.0 - q) * (1.0 - q) * A + 2.0 * q * (1.0 - q) * p2 + q * q * B;
			t = unit((1.0 - q) * (p2 - A) + q * (B - p2));
		}
	}
	// a leg's point and its frame (w, b, t): the place along it, how far to its edge, how far to its sole
	float3 fw, fb, ft;
	float3 limb(int j, float s, float lat, float thick, float3 f, float3 toe, float3 face, float spread) {
		float3 h = root(j), t0 = unit(toe);
		float3 knee = elbow(j, h, f);
		bent(s, h, knee, f, f + t0 * foot(j), foot(j));
		float3 w0 = cross(unit(knee - h), unit(float3(0.0, -0.6, j < 2 ? 0.8 : 0.5)));
		float3 w1 = cross(t0, unit(face));
		float g = saturate((s - 0.5) / 1.3);
		g = g * g * (3.0 - 2.0 * g);
		float3 w = w0 * (1.0 - g) + w1 * g;
		w = unit(w - dot(w, t) * t);
		float3 b = cross(w, t);
		float fan = 1.0 + (0.68 + 0.34 * spread - 1.0) * saturate((s - 2.0) / 0.04);
		fw = w; fb = b; ft = t;
		return at + w * lat * fan + b * thick;
	}
	// the neck's curve and the head at its end
	float3 p4, hd, sd, cr, b0, c1, c2;
	void neck(float ext, float2 look, float3 up) {
		float3 nd = float3(sin(look.x) * cos(look.y), sin(look.y), -cos(look.x) * cos(look.y));
		float3 base = float3(0.0, @NECK_Y@ + 0.005, @NECK_Z@ + 0.07);
		float reach = 0.05 + ext * @NECK@;
		float3 p1 = base + float3(0.0, 0.0, -1.0) * (0.07 + reach * 0.15);
		float3 p3 = p1 + (nd * 0.8 + float3(0.0, 0.0, -0.2)) * reach * 0.70;
		hd = unit(nd - 0.75 * dot(nd, up) * up);
		p4 = p3 + (0.6 * hd + 0.4 * nd) * 0.06;
		b0 = float3(0.0, -0.048, -0.31);
		float span = length(p4 - b0);
		c1 = b0 + float3(0.0, 0.0, -1.0) * span * 0.50;
		c2 = p4 - hd * span * 0.33;
		sd = unit(cross(hd, up));
		cr = cross(sd, hd);
	}
	float3 neckpoint(float s, float a, float b) {
		float u = 1.0 - s;
		float3 p = u * u * u * b0 + 3.0 * s * u * u * c1 + 3.0 * s * s * u * c2 + s * s * s * p4;
		float3 tt = unit(u * u * (c1 - b0) + 2.0 * s * u * (c2 - c1) + s * s * (p4 - c2));
		float3 w = float3(1.0, 0.0, 0.0) * u + sd * s;
		w = unit(w - dot(w, tt) * tt);
		fw = w; fb = cross(w, tt); ft = tt;
		return p + w * a + cross(w, tt) * b;
	}
	// the whole pose of one point: its place, and its frame (columns fw, fb, ft) for the normal
	float3 pose(float part, float3 own, float3 p, float3 anchor, float stay, float ext, float2 look, float3 up, float3 a0, float3 a1, float3 a2, float3 a3,
	            float3 t0, float3 t1, float3 t2, float3 t3, float3 q0, float3 q1, float3 q2, float3 q3, float4 spread) {
		float3 P = own;
		fw = float3(1, 0, 0); fb = float3(0, 1, 0); ft = float3(0, 0, 1);
		int k = (int)round(part);
		if (k >= 1 && k <= 4) {
			int j = k - 1;
			float3 f = j == 0 ? a0 : j == 1 ? a1 : j == 2 ? a2 : a3;
			float3 toe = j == 0 ? t0 : j == 1 ? t1 : j == 2 ? t2 : t3;
			float3 face = j == 0 ? q0 : j == 1 ? q1 : j == 2 ? q2 : q3;
			float spr = j == 0 ? spread.x : j == 1 ? spread.y : j == 2 ? spread.z : spread.w;
			P = limb(j, p.x, p.y, p.z, f, toe, face, spr);
		} else if (k >= 5) {
			neck(ext, look, up);
			if (k == 5) P = neckpoint(p.x, p.y, p.z);
			else { P = p4 + sd * p.x + cr * p.y + hd * p.z; fw = sd; fb = cr; ft = hd; }
		}
		return P * (1.0 - stay) + anchor * stay;
	}
};

TURTLE T;
float L = length(Ex);
float3 nose = Ex / L, right = Ey / L, top = Ez / L;
float3 up = float3(right.z, top.z, -nose.z);                                          // the world's up in the body's frame
float3 own = float3(LP.y, LP.z, -LP.x) / 100.0;
float3 p = float3(UV1.x, UV1.y, UV2.x), anchor = float3(UV3.x, UV3.y, UV4.x);
float part = UV2.y, stay = UV4.y;
float3 a0 = A0 * 1.25 * T.leg(0) + T.hip(0), a1 = A1 * 1.25 * T.leg(1) + T.hip(1), a2 = A2 * 1.25 * T.leg(2) + T.hip(2), a3 = A3 * 1.25 * T.leg(3) + T.hip(3);
float3 P = T.pose(part, own, p, anchor, stay, Out, Look * 1.2, up, a0, a1, a2, a3, T0, T1, T2, T3, P0, P1, P2, P3, Spread);
float3 w1 = T.fw, b1 = T.fb, t1 = T.ft;
// the same point at rest, as the mesh was made: its frame, so that its normal turns as the skin does
float3 r = T.pose(part, own, p, anchor, stay, @REST_OUT@, float2(@REST_LOOK@), float3(0.0, 1.0, 0.0), float3(@RA0@), float3(@RA1@), float3(@RA2@), float3(@RA3@),
                  float3(@RT0@), float3(@RT1@), float3(@RT2@), float3(@RT3@), float3(@RP0@), float3(@RP1@), float3(@RP2@), float3(@RP3@), float4(@RS@));
float3 w0 = T.fw, b0_ = T.fb, t0_ = T.ft;
float3 nb = float3(dot(Nl, right), dot(Nl, top), -dot(Nl, nose));                     // the normal in the body's frame, at rest
float3 local = float3(dot(nb, w0), dot(nb, b0_), dot(nb, t0_));
float3 n = w1 * local.x + b1 * local.y + t1 * local.z;
n = n * (1.0 - stay) + nb * stay;                                                      // the loose skin at a root is part shell: its normal turns only in part
Nrm = normalize(right * n.x + top * n.y - nose * n.z);
float3 d = P - own;                                                                   // where it goes, less where the mesh has it: shell lengths, body frame
return (Ey * d.x + Ez * d.y - Ex * d.z) * 100.0;
