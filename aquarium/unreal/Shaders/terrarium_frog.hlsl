// The terrarium's dart frog, one vertex: aquarium/tools/terrarium_frog.py's pose() line for line (skeleton(), _bend(), _axes(), _made()), so that the
// engine draws the frog the world moves. aquarium/tools/terrarium_move_check.py runs this text beside pose() on every vertex, in millimetres.
// Inputs, the mesh (terrarium_frog.export): LP (cm; body lengths x 100 in Unreal's frame: x the nose, y right, z up), Nl (its normal, world),
// UV0 (its two bones), UV1 (the share of the second, eyeball), UV2, UV3 (the place as made: x, y; z, roughness). Ex Ey Ez: the instance's axes in
// the world, as long as its scale (the body's length): nose, right, up. Reach: the record's amp (0 sits .. 1 legs straight); Crouch: its bend.
// Returns the offset in the world, cm. Nrm: the posed normal, world.
// Inside: the body's own frame, body lengths: x right, y up, z to the tail.
struct FROG {
	float3 unit(float3 v) { return v / max(length(v), 1e-9); }
	float ramp(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3.0 - 2.0 * t); }
	// _bend(): the middle joint of a limb from a to b on the side of `pole`; b comes nearer if it is too far (written back in `e`)
	float3 e;
	float3 bend(float3 a, float3 b, float la, float lb, float3 pole) {
		float3 d = b - a;
		float far = min(length(d), 0.985 * (la + lb));
		d = unit(d);
		e = a + d * far;
		float x = (la * la - lb * lb + far * far) / (2.0 * far);
		float3 n = pole - dot(pole, d) * d;
		return a + d * x + unit(n) * sqrt(max(la * la - x * x, 0.0));
	}
	// a bone: start s, end t, and the side vector given with it
	float3 s[11], t[11], v[11];
	void skeleton(float reach, float crouch) {
		float r = ramp(0.0, 1.0, reach);
		float tl = @TILT@ * (1.0 - 0.8 * r);
		float3 f = float3(0.0, sin(tl), -cos(tl)), u = float3(0.0, cos(tl), sin(tl));
		float3 mid = float3(0.0, 0.055 - 0.09 * crouch, 0.0);
		s[0] = mid + f * 0.5; t[0] = mid - f * 0.5; v[0] = u;
		for (int k = 0; k < 2; k++) {
			float sd = k == 0 ? -1.0 : 1.0;
			float3 x = float3(sd, 0.0, 0.0);
			float3 hip = mid - f * 0.36 + x * 0.085 - u * 0.02;
			float3 ankle = float3(sd * 0.20, -@GROUND@ + 0.035, 0.37) * (1.0 - r) + (hip + unit(float3(sd * 0.20, -0.10, 1.0)) * 0.72) * r;
			float3 knee = bend(hip, ankle, @THIGH@, @SHANK@, float3(sd * 0.75, 0.42, -1.0) * (1.0 - r) + float3(sd, 0.3, 0.0) * r);
			ankle = e;
			float3 toe = ankle + unit(float3(sd * 0.42, -0.045, -1.0) * (1.0 - r) + float3(sd * 0.10, -0.25, 1.0) * r) * @FOOT@;
			float3 sh = mid + f * 0.15 + x * 0.125 - u * 0.075;
			float3 wrist = float3(sd * 0.235, -@GROUND@ + 0.025, -0.20) * (1.0 - r) + (sh + unit(float3(sd * 0.55, -0.75, -0.25)) * 0.33) * r;
			float3 elbow = bend(sh, wrist, @UPPER@, @FORE@, float3(sd * 0.8, -0.1, 1.0));
			wrist = e;
			int i = 1 + 5 * k;
			s[i] = hip; t[i] = knee; v[i] = x;
			s[i + 1] = knee; t[i + 1] = ankle; v[i + 1] = x;
			s[i + 2] = ankle; t[i + 2] = toe; v[i + 2] = x;
			s[i + 3] = sh; t[i + 3] = elbow; v[i + 3] = x;
			s[i + 4] = elbow; t[i + 4] = wrist; v[i + 4] = x;
		}
	}
	void made() {
		float3 y = float3(0.0, 1.0, 0.0);
		s[0] = float3(0.0, 0.0, -0.5); t[0] = float3(0.0, 0.0, 0.5); v[0] = y;
		for (int k = 0; k < 2; k++) {
			float sd = k == 0 ? -1.0 : 1.0;
			float3 hip = float3(sd * 0.085, -0.02, 0.36);
			float3 knee = hip + unit(float3(sd, 0.0, -0.30)) * @THIGH@;
			float3 ankle = knee + unit(float3(sd, 0.0, 0.75)) * @SHANK@;
			float3 toe = ankle + unit(float3(sd * 1.0, 0.0, -0.35)) * @FOOT@;
			float3 sh = float3(sd * 0.125, -0.075, -0.15);
			float3 elbow = sh + unit(float3(sd, 0.0, 0.10)) * @UPPER@;
			float3 hand = elbow + unit(float3(sd, 0.0, -0.55)) * @FORE@;
			int i = 1 + 5 * k;
			s[i] = hip; t[i] = knee; v[i] = y;
			s[i + 1] = knee; t[i + 1] = ankle; v[i + 1] = y;
			s[i + 2] = ankle; t[i + 2] = toe; v[i + 2] = y;
			s[i + 3] = sh; t[i + 3] = elbow; v[i + 3] = y;
			s[i + 4] = elbow; t[i + 4] = hand; v[i + 4] = y;
		}
	}
	// _axes() for bone j: along, up, and their cross (columns)
	float3 ca, cu, cc;
	void axes(int j) {
		float3 a = unit(t[j] - s[j]);
		float3 up = v[0];
		if (j > 0) {
			int k = (j - 1) / 5, q = (j - 1) % 5;
			float sd = k == 0 ? -1.0 : 1.0;
			int i = 1 + 5 * k;
			if (q == 2) up = float3(0.0, 1.0, 0.0);
			else {
				int p = q < 2 ? i : i + 3;
				float3 n = cross(unit(t[p] - s[p]), unit(t[p + 1] - s[p + 1]));
				n = n * (p == i ? -sd : sd);
				if (length(n) < 1e-3) n = float3(0.0, 1.0, 0.0);
				up = n;
			}
		}
		up = unit(up - dot(up, a) * a);
		ca = a; cu = up; cc = cross(a, up);
	}
};

FROG F;
float L = length(Ex);
float3 nose = Ex / L, right = Ey / L, top = Ez / L;
float3 own = float3(LP.y, LP.z, -LP.x) / 100.0;
float3 P0 = float3(UV2.x, UV2.y, UV3.x);
int j0 = (int)round(UV0.x), j1 = (int)round(UV0.y);
float sh = UV1.x;
// the bones as made: their frames
F.made();
F.axes(j0); float3 a0 = F.ca, u0 = F.cu, c0 = F.cc, o0 = F.s[j0];
F.axes(j1); float3 a1 = F.ca, u1 = F.cu, c1 = F.cc, o1 = F.s[j1];
// at rest (the mesh's POSITION and normals are the pose at reach 0, crouch 0): their frames, for the normal
F.skeleton(0.0, 0.0);
F.axes(j0); float3 r0a = F.ca, r0u = F.cu, r0c = F.cc;
F.axes(j1); float3 r1a = F.ca, r1u = F.cu, r1c = F.cc;
// as they are now
F.skeleton(Reach, Crouch);
F.axes(j0); float3 A0 = F.ca, U0 = F.cu, C0 = F.cc, O0 = F.s[j0];
F.axes(j1); float3 A1 = F.ca, U1 = F.cu, C1 = F.cc, O1 = F.s[j1];
float3 q0 = P0 - o0, q1 = P0 - o1;
float3 g0 = A0 * dot(a0, q0) + U0 * dot(u0, q0) + C0 * dot(c0, q0) + O0;
float3 g1 = A1 * dot(a1, q1) + U1 * dot(u1, q1) + C1 * dot(c1, q1) + O1;
float3 P = g0 * (1.0 - sh) + g1 * sh;
// hands and feet lie on what it sits on: whatever would be below it is laid flat on it
float flat = 1.0 - F.ramp(0.0, 0.3, Reach);
if (P.y < -@GROUND@) P.y = P.y + (-@GROUND@ + 0.15 * (P.y + @GROUND@) - P.y) * flat;
// the normal turns as its two bones do, from rest to now
float3 nb = float3(dot(Nl, right), dot(Nl, top), -dot(Nl, nose));
float3 n0 = A0 * dot(r0a, nb) + U0 * dot(r0u, nb) + C0 * dot(r0c, nb), n1 = A1 * dot(r1a, nb) + U1 * dot(r1u, nb) + C1 * dot(r1c, nb);
float3 n = normalize(n0 * (1.0 - sh) + n1 * sh + float3(0.0, 1e-6, 0.0));
Nrm = normalize(right * n.x + top * n.y - nose * n.z);
float3 d = P - own;
return (Ey * d.x + Ez * d.y - Ex * d.z) * 100.0;
