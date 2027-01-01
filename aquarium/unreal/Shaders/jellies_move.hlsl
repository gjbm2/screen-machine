// Every vertex of a moon jelly, placed from its row of T_JellyPoints (aquarium/handover/jellies-contract.md, section 0). Centimetres from the
// animal's centre, in Unreal's axes. A row: bell 0-319 (32 meridians x 10 rings from the crown), four arms 320-879 (28 along x 5 across),
// 32 threads of 11 from the rim, 880-1231. Needs jellies_noise.
struct JELLY {
	int row;                          // of the texture: the animal, and 80 more in the pass that asks where it was
	float3 axis;                      // towards the crown
	float rad, light, shut, seed;     // the open bell's radius (cm); the light, 0..1; how far it has closed, 0..1; its own number
	float4 gel, fold, thread;         // the material's numbers: jellies_export.py, LOOK
	NOISE own;

	float4 at(Texture2D T, int x) { return T.Load(int3(x, row, 0)); }

	void open(Texture2D T) {
		rad = max(at(T, 0).w, 0.001);
		axis = normalize(float3(at(T, 1).w, at(T, 2).w, at(T, 3).w) + float3(0.0, 0.0, 0.0001));
		light = clamp(at(T, 4).w * 0.01, 0.0, 1.0);
		shut = clamp(at(T, 5).w * 0.01, 0.0, 1.0);
		seed = floor(at(T, 6).w * 10.0 + 0.5) * 0.04;                                              // in steps, so that no rounding on the way makes it tremble
		own.own = seed;
	}

	// The weights of the four points round a place on a curve, and how they change along it. thru: through the points; near_: a rounder curve near them.
	float4 thru(float t) { return float4(((2.0 - t) * t - 1.0) * t, (3.0 * t - 5.0) * t * t + 2.0, ((4.0 - 3.0 * t) * t + 1.0) * t, (t - 1.0) * t * t) * 0.5; }
	float4 thru_d(float t) { return float4((4.0 - 3.0 * t) * t - 1.0, (9.0 * t - 10.0) * t, (8.0 - 9.0 * t) * t + 1.0, (3.0 * t - 2.0) * t) * 0.5; }
	float4 near_(float t) { float s = 1.0 - t; return float4(s * s * s, (3.0 * t - 6.0) * t * t + 4.0, (3.0 * s - 6.0) * s * s + 4.0, t * t * t) * (1.0 / 6.0); }
	float4 near_d(float t) { float s = 1.0 - t; return float4(-s * s, (3.0 * t - 4.0) * t, (4.0 - 3.0 * s) * s, t * t) * 0.5; }
	float3 mix4(float3 a, float3 b, float3 c, float3 d, float4 w) { return a * w.x + b * w.y + c * w.z + d * w.w; }

	// The rim folds into some 16 pleats as it closes, here deep, there hardly any. x: how far out of the sheet, in radii; y, z: how that changes
	// with the angle and with u.
	float3 pleat(float u, float turn) {
		float b = turn * 18.8495559 + seed, a = turn * 100.5309649 + 1.6 * sin(b), u2 = u * u;
		float k = -fold.x * shut * u2 * u2 * (0.35 + 1.3 * own.bumps(turn * 9.0, seed + 11.0, 9.0));
		return float3(k * u * cos(a), -k * u * sin(a) * (100.5309649 + 30.159289 * cos(b)), k * 5.0 * cos(a));
	}

	// The bell at u (0 crown, 1 rim) and turn (0..1 round). The points are its under sheet; the outer skin lies the gel's thickness above.
	// nrm: outward. Over the crown the curve goes on down the other side.
	float3 bell(Texture2D T, float u, float turn, bool under, out float3 nrm) {
		float3 P = float3(0.0, 0.0, 0.0), A = P, B = P;
		nrm = axis;
		if (u <= 0.0) {
			for (int k = 0; k < 32; k += 4) P = P + at(T, k * 10).xyz * 0.125;
			return P + axis * (under ? 0.0 : gel.x * rad);
		}
		float x = turn * 32.0, y = max(u * 9.35 - 0.35, 0.0);                                      // ring q lies at u = (q + 0.35) / 9.35
		int i = int(floor(x)), j = min(int(y), 8);
		float4 wx = thru(x - i), dx = thru_d(x - i), wy = thru(y - j), dy = thru_d(y - j);
		for (int q = 0; q < 4; q++) {
			int m = ((i + q + 31) & 31) * 10, o = ((i + q + 15) & 31) * 10;
			float3 p1 = at(T, m + j).xyz, p2 = at(T, m + j + 1).xyz, p0, p3;
			if (j > 0) p0 = at(T, m + j - 1).xyz; else p0 = at(T, o).xyz * 0.7 + at(T, o + 1).xyz * 0.3;
			if (j < 8) p3 = at(T, m + j + 2).xyz; else p3 = p2 * 2.0 - p1;
			float3 p = mix4(p0, p1, p2, p3, wy);
			float a = q == 0 ? wx.x : q == 1 ? wx.y : q == 2 ? wx.z : wx.w, b = q == 0 ? dx.x : q == 1 ? dx.y : q == 2 ? dx.z : dx.w;
			P = P + p * a;
			A = A + p * (b * 32.0);
			B = B + mix4(p0, p1, p2, p3, dy) * (a * 9.35);
		}
		float3 n = normalize(cross(A, B)), f = pleat(u, turn);
		if (!under) {                                                                              // near the crown straight up, so that a small dent stays a small dent
			n = normalize(lerp(axis, n, smoothstep(0.0, 0.7, u)));
			float left = max(1.0 - u * u, 0.0);
			f.x = f.x + gel.x * pow(left, 0.75);
			f.z = f.z - 1.5 * gel.x * u * pow(max(left, 0.08), -0.25);
		}
		nrm = normalize(cross(A + n * (f.y * rad), B + n * (f.z * rad)));
		return P + n * (f.x * rad);
	}

	// Point k of strand m; k = 0 is the rim itself.
	float3 strand(Texture2D T, int m, int k) { m = m & 31; return at(T, k <= 0 ? m * 10 + 9 : 879 + m * 11 + min(k, 11)).xyz; }

	// The fringe at `turn` (0..1 round the rim) and `along` (0..1 of a simulated strand's length): between the strands beside it, evenly. (Until
	// 1 Jan its threads leaned together into 28 locks; the owner's picture of that day has separate, even hairs.)
	float3 skirt(Texture2D T, float turn, float along, out float3 way) {
		float x = turn * 32.0, s = clamp(along, 0.0, 1.0) * 11.0;
		int i = int(floor(x)), j = min(int(s), 10);
		float4 wx = thru(x - i), ws = near_(s - j), ds = near_d(s - j);
		float3 P = float3(0.0, 0.0, 0.0);
		way = P;
		for (int q = 0; q < 4; q++) {
			int m = i + q + 31;
			float3 p1 = strand(T, m, j), p2 = strand(T, m, j + 1), p0, p3 = strand(T, m, j + 2);
			if (j > 0) p0 = strand(T, m, j - 1); else p0 = p1 * 2.0 - p2;                          // so that it starts at the rim exactly
			if (j > 9) p3 = p2 * 2.0 - p1;
			float a = q == 0 ? wx.x : q == 1 ? wx.y : q == 2 ? wx.z : wx.w;
			P = P + mix4(p0, p1, p2, p3, ws) * a;
			way = way + mix4(p0, p1, p2, p3, ds) * a;
		}
		if (s < 4.0) {                                                                             // its root is on the rim as drawn: ragged and pleated
			float3 n, edge = bell(T, own.edge(turn, fold.y) - 0.012, turn, true, n), p0 = P * 0.0;
			float4 w0 = thru(turn * 32.0 - floor(turn * 32.0));
			int m = int(floor(turn * 32.0)) + 31;
			p0 = mix4(strand(T, m, 0), strand(T, m + 1, 0), strand(T, m + 2, 0), strand(T, m + 3, 0), w0);
			P = P + (edge - p0) * ((1.0 - s / 4.0) * (1.0 - s / 4.0));
		}
		return P;
	}

	// A mouth arm: a (0-3), s along, v across (0..1). Smoothed both ways (through the points across, a bunched arm came to sharp corners), its edges
	// where the points say. A ribbon with a smooth middle and two frilled lips: the frill is extra length at the edge, in two sizes at once, the finer
	// one nearer the hem, fixed to the sheet so that it travels with it and never waves by itself (Pelagic's mantle, particulate-medusae's 2.4 times
	// longer edge, Sharon 2002: research_notes/Aquarium views/jellies-render-prior-art.md, 3d). `wide`, `fine`: how much of the broad and of the fine
	// frill this mesh can bend (0..1). way: the direction along it, frills and all.
	float3 arm(Texture2D T, float a, float s, float v, float wide, float fine, out float3 nrm, out float3 way) {
		int base = 320 + int(a + 0.5) * 140;
		float x = s * 27.0, y = (0.5 + (v - 0.5) * 0.72) * 4.0;                                    // the ribbon: the middle 0.72 of the world's sheet, which is wider than an arm
		int i = min(int(x), 26), j = min(int(y), 3);
		float4 wx = near_(x - i), dx = near_d(x - i), wy = near_(y - j), dy = near_d(y - j);
		float3 P = float3(0.0, 0.0, 0.0), A = P, B = P;
		for (int q = 0; q < 4; q++) {
			int k = base + min(max(i + q - 1, 0), 27) * 5;
			float3 p1 = at(T, k + j).xyz, p2 = at(T, k + j + 1).xyz, p0, p3;
			if (j > 0) p0 = at(T, k + j - 1).xyz; else p0 = p1 * 2.0 - p2;
			if (j < 3) p3 = at(T, k + j + 2).xyz; else p3 = p2 * 2.0 - p1;
			float3 p = mix4(p0, p1, p2, p3, wy);
			float g = q == 0 ? wx.x : q == 1 ? wx.y : q == 2 ? wx.z : wx.w, h = q == 0 ? dx.x : q == 1 ? dx.y : q == 2 ? dx.z : dx.w;
			P = P + p * g;
			A = A + p * (h * 27.0);
			B = B + mix4(p0, p1, p2, p3, dy) * (g * 4.0);
		}
		float w = v * 2.0 - 1.0, far_ = abs(w), side = w > 0.0 ? 1.0 : 0.0, sg = w > 0.0 ? 1.0 : -1.0, id = a * 7.0 + seed;
		float root = smoothstep(0.08, 0.38, s) * (1.0 - 0.5 * smoothstep(0.85, 1.0, s));            // none at the mouth, where the four are one tube and gathered under the bell; less at the tip
		float q1 = saturate((far_ - 0.12) / 0.88), q2 = saturate((far_ - 0.40) / 0.60), e1 = pow(q1, 1.6), e2 = pow(q2, 1.6), v1 = 3.2 * pow(q1, 0.6) / 0.88, v2 = 3.2 * pow(q2, 0.6) / 0.60;
		float a1 = wide * fold.z * 0.9 * root * (0.35 + 1.3 * own.bumps(s * 5.0 + id, side * 3.0 + id, 4096.0));
		float a2 = fine * fold.z * root * (0.45 + 1.1 * own.bumps(s * 13.0 + id * 2.0, side * 5.0 + id, 4096.0));
		float k1 = fold.w * 0.29, g1 = 4.0 * s + id + 2.0 * side, p1 = k1 * s + 1.9 * sin(g1) + id * 1.7 + side * 2.4, d1 = k1 + 7.6 * cos(g1);
		float g2 = 9.0 * s + id * 3.0 + side, p2 = fold.w * s + 1.1 * sin(g2) + 0.6 * sin(p1) + side * 1.1, d2 = fold.w + 9.9 * cos(g2) + 0.6 * cos(p1) * d1;
		float c1 = cos(p1), s1 = sin(p1), c2 = cos(p2), s2 = sin(p2);
		// out of the sheet only: moved along or across it as well (a steep wave's crests, a scalloped hem) the lobes came to thorns
		float up = a1 * e1 * s1 + a2 * e2 * s2, up_s = a1 * e1 * c1 * d1 + a2 * e2 * c2 * d2, up_v = sg * (a1 * s1 * v1 + a2 * s2 * v2);
		float3 n = normalize(cross(A, B) + axis * 0.00001);
		way = A + n * (up_s * rad);
		nrm = normalize(cross(way, B + n * (up_v * rad)) + axis * 0.00001);
		return P + n * (up * rad);
	}
};
