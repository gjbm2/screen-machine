// home-reef: an anemone's fingers (SM_HomeReef_AnemoneA, _B), every vertex where aquarium/tools/home_reef_anemone.py Crown.points() puts it, from the
// world's nine points of its finger (the SHAPE message, home_reef.RECORDS). home_reef_move_check.py lays this text beside the Python, vertex by vertex.
// Worked in the scene's frame, metres (x right, y up, z toward the viewer); Unreal's is X = -z, Y = x, Z = y, cm.
// Inputs:
//   Points   the plug-in's points (SMPointsTexture), or a still's copy: row j (0..8) is point j of every finger, column the finger; cm, Unreal's axes
//   Old      0 now, @OLD@ in the pass that works out the frame before
//   First    this mesh's first column (the anemones' fingers lie one after another)
//   UV1      (finger, along): which finger of this mesh (-1: the column, disc and mouth, which never move); how far along it
//   UV2      (ring + turn, radius): the ring's number (@RINGS@: the tip's pole) plus how far round it (0 .. 0.9, tenths); its radius, metres
//   UV3 UV4 UV5   the finger's two `side` vectors, scene axes: (s0.x, s0.y), (s0.z, s1.x), (s1.y, s1.z)
//   WP       where the vertex is when nothing moves it (cm, the world)
// Returns how far to move it (cm, the world). Nrm: its normal in the world.
struct HRFINGERS {
	int col, old;
	float3 raw(Texture2D T, int j) { float4 v = T.Load(int3(col, old + j, 0)); return float3(v.y, v.z, -v.x) * 0.01; }
	float3 pt(Texture2D T, int j) {                                     // the ends carried straight on (Catmull-Rom's missing neighbours)
		if (j < 0) return 2.0 * raw(T, 0) - raw(T, 1);
		if (j > 8) return 2.0 * raw(T, 8) - raw(T, 7);
		return raw(T, j);
	}
	float ringS(int m) {                                                // home_reef_anemone.RING_S: never a constant array (the engine reads those as zeros)
		if (m < 2) return 0.0;
		if (m < 6) return 0.1 * (m - 1);
		if (m == 6) return 0.50; if (m == 7) return 0.57; if (m == 8) return 0.61; if (m == 9) return 0.64; if (m == 10) return 0.66;
		if (m == 11) return 0.68; if (m == 12) return 0.70; if (m == 13) return 0.72; if (m == 14) return 0.74; if (m == 15) return 0.77;
		if (m == 16) return 0.80; if (m == 17) return 0.84; if (m == 18) return 0.89; if (m == 19) return 0.93;
		if (m == 20) return 1.0 - @CAP@; if (m == 21) return 1.0 - @CAP@ * 0.62; if (m == 22) return 1.0 - @CAP@ * 0.32;
		return 1.0 - @CAP@ * 0.12;
	}
	// the smooth line's place (C) and its tangent (D) at s, as home_reef_anemone._weights
	void curve(Texture2D T, float s, out float3 c, out float3 d) {
		float u = min(s * 8.0, 8.0 - 1e-6);
		int i = min(int(floor(u)), 7);
		float t = u - i, t2 = t * t, t3 = t2 * t;
		float4 w = float4(-0.5 * t3 + t2 - 0.5 * t, 1.5 * t3 - 2.5 * t2 + 1.0, -1.5 * t3 + 2.0 * t2 + 0.5 * t, 0.5 * t3 - 0.5 * t2);
		float4 e = float4(-1.5 * t2 + 2.0 * t - 0.5, 4.5 * t2 - 5.0 * t, -4.5 * t2 + 4.0 * t + 0.5, 1.5 * t2 - t);
		float3 p0 = pt(T, i - 1), p1 = pt(T, i), p2 = pt(T, i + 1), p3 = pt(T, i + 2);
		c = w.x * p0 + w.y * p1 + w.z * p2 + w.w * p3;
		d = e.x * p0 + e.y * p1 + e.z * p2 + e.w * p3;
	}
	float3 unit(float3 v) { return v / max(length(v), 1e-12); }
	float3 ue(float3 v) { return float3(-v.z, v.x, v.y); }
};
HRFINGERS f;
float3 moved = float3(0.0, 0.0, 0.0);
Nrm = float3(0.0, 0.0, 1.0);
if (UV1.x > -0.5) {
	f.col = int(First + UV1.x + 0.5);
	f.old = int(Old + 0.5);
	float ringTurn = UV2.x;
	int m = int(floor(ringTurn + 1e-3));
	float3 o, n;
	if (m >= @RINGS@) {                                                 // the tip's pole: the finger's last point
		float3 c, d;
		f.curve(Points, 1.0, c, d);
		o = f.raw(Points, 8);
		n = f.unit(d);
	} else {
		float turn = round((ringTurn - m) * @SIDES@) / @SIDES@;
		float3 s0 = float3(UV3.x, UV3.y, UV4.x), s1 = float3(UV4.y, UV5.x, UV5.y);
		float3 c, d;
		f.curve(Points, 0.0, c, d);
		float3 t0 = f.unit(d);
		float3 a0 = s0 - dot(s0, t0) * t0, a1 = s1 - dot(s1, t0) * t0;
		float3 a = f.unit(length(a0) < 0.3 ? a1 : a0);
		float3 t = t0, cm = c;
		for (int k = 1; k <= m; k++) {                                  // the side carried along the finger without twisting
			f.curve(Points, f.ringS(k), cm, d);
			t = f.unit(d);
			a = f.unit(a - dot(a, t) * t);
		}
		if (m == 0) cm = c - t0 * @SINK@;
		float3 b = cross(t, a);
		float ang = 6.28318530718 * turn;
		n = cos(ang) * a + sin(ang) * b;
		o = cm + UV2.y * n;
	}
	moved = f.ue(o) * 100.0 - WP;
	Nrm = f.ue(n);
}
return moved;
