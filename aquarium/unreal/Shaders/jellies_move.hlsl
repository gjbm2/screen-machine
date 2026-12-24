// Every vertex of a jellyfish, placed from its row of T_JellyPoints (aquarium/handover/jellies-contract.md; ported from the drawn prototype,
// research_notes/Aquarium views/prototypes/jelly-glow/glow.py). Centimetres, relative to the animal's centre, in Unreal's axes.
// Aquarium's tools/jellies_shader_check.py runs this same text on the processor, so keep to the few words of HLSL its shim knows.
struct JELLY {
	int row;                          // of the texture: the animal, and 80 more in the pass that asks where it was
	float3 axis, e1, e2;              // the body's own axes: towards the crown, towards meridian 0, towards meridian 4
	float hand;                       // 1 or -1: which way round those three go
	float rad, light, spare, seed;    // the open bell's radius; the light, 0..1; how far the rim has closed, 0..1
	float4 form, strand, arm;         // the material's numbers: see aq_jellies.py

	float4 at(Texture2D T, int x) { return T.Load(int3(x, row, 0)); }
	float die(float n) { return frac(sin(n * 12.9898 + seed * 4.137) * 43758.5453); }

	void open(Texture2D T) {
		float4 h = at(T, 0);
		rad = max(h.w, 0.001);
		axis = normalize(float3(at(T, 1).w, at(T, 2).w, at(T, 3).w) + float3(0.0, 0.0, 0.0001));
		light = at(T, 4).w * 0.01;
		spare = clamp(at(T, 5).w * 0.01, 0.0, 1.0);
		float3 a = at(T, 10).xyz, b = at(T, 54).xyz;
		e1 = normalize(a - axis * dot(a, axis) + float3(0.0001, 0.0, 0.0));
		b = b - axis * dot(b, axis);
		e2 = normalize(b - e1 * dot(b, e1) + float3(0.0, 0.0001, 0.0));
		hand = dot(cross(e1, axis), e2) < 0.0 ? -1.0 : 1.0;
	}

	// The four weights of a spline between points 1 and 2, and their slopes. thru: through the points; round_: a rounder one, for points
	// already moved out a little (see column), whose bend is smooth too: light on a thin skin shows every change of bend.
	float4 thru(float t) { return float4(((2.0 - t) * t - 1.0) * t, (3.0 * t - 5.0) * t * t + 2.0, ((4.0 - 3.0 * t) * t + 1.0) * t, (t - 1.0) * t * t) * 0.5; }
	float4 thru_d(float t) { return float4((4.0 - 3.0 * t) * t - 1.0, (9.0 * t - 10.0) * t, (8.0 - 9.0 * t) * t + 1.0, (3.0 * t - 2.0) * t) * 0.5; }
	float4 round_(float t) { float s = 1.0 - t; return float4(s * s * s, (3.0 * t - 6.0) * t * t + 4.0, (3.0 * s - 6.0) * s * s + 4.0, t * t * t) * (1.0 / 6.0); }
	float4 round_d(float t) { float s = 1.0 - t; return float4(-s * s, (3.0 * t - 4.0) * t, (4.0 - 3.0 * s) * s, t * t) * 0.5; }

	// One meridian at u: how far out and how high, and how fast both change with u. Over the crown it goes on down the other side.
	float4 column(Texture2D T, int m, float u) {
		float turn = m * 0.39269908;
		float3 e = e1 * cos(turn) + e2 * sin(turn);
		int i = min(int(u * 10.0), 9), rim = 12 - i;
		float t = u * 10.0 - i;
		float2 q[6];
		for (int k = 0; k < 6; k++) {
			int j = i - 2 + k;
			q[k] = float2(0.0, 0.0);
			if (j <= 10) {
				float3 p = at(T, j < 0 ? ((m + 8) & 15) * 11 - j : (m & 15) * 11 + j).xyz;
				q[k] = float2(dot(p, e), dot(p, axis));
			}
		}
		for (int n = rim + 1; n < 6; n++) q[n] = q[rim] * 2.0 - q[2 * rim - n];              // straight on past the rim
		float4 w = round_(t), d = round_d(t);
		float2 v = float2(0.0, 0.0), g = float2(0.0, 0.0);
		for (int c = 0; c < 4; c++) {
			float2 o = q[c + 1] * (4.0 / 3.0) - (q[c] + q[c + 2]) * (1.0 / 6.0);              // moved out, so that the round spline passes through
			v = v + o * (c == 0 ? w.x : c == 1 ? w.y : c == 2 ? w.z : w.w);
			g = g + o * (c == 0 ? d.x : c == 1 ? d.y : c == 2 ? d.z : d.w);
		}
		return float4(v.x, v.y, g.x * 10.0, g.y * 10.0);
	}

	// How far the rim is from round. x: outward, a share of the radius; y: upward, in radii; z w: how fast they change with the angle.
	float3 soft(float a) {
		float p = 6.2831853 * die(1.0), q = 6.2831853 * die(2.0), s = 6.2831853 * die(3.0);
		return float3(0.5 * cos(2.0 * a + p) + 0.6 * cos(3.0 * a + q) + 0.35 * cos(5.0 * a + s),
		              -1.0 * sin(2.0 * a + p) - 1.8 * sin(3.0 * a + q) - 1.75 * sin(5.0 * a + s), 0.0);
	}
	float4 folds(float a) {
		float b = 0.5 + 0.5 * cos(8.0 * a), b2 = b * b, b4 = b2 * b2, b11 = b4 * b4 * b2 * b;
		float lobe = 0.1 - 1.3 * b11 * b + 0.18 * cos(16.0 * a), lobes = 62.4 * b11 * sin(8.0 * a) - 2.88 * sin(16.0 * a);
		float3 s0 = soft(a), s1 = soft(a - 0.8975979);
		float o1 = (0.012 + 0.12 * spare) * form.z, o2 = (0.03 + 0.10 * spare) * form.w, h1 = -(0.02 + 0.12 * spare) * form.w, h2 = (0.02 + 0.10 * spare) * form.z;
		return float4(o1 * s0.x + o2 * lobe, h1 * lobe + h2 * s1.x, o1 * s0.y + o2 * lobes, h1 * lobes + h2 * s1.y);
	}

	// The bell's skin at u (0 crown, 1 rim) and angle a; under: the thin sheet below the gel. way: along the rim.
	float3 bell(Texture2D T, float u, float a, bool under, out float3 nrm, out float3 way) {
		float x = a * 2.5464791, f = frac(x);
		int m = int(floor(x)) + 15;
		float v = max(u, 0.004);
		float4 w = thru(f), d = thru_d(f), p, g;
		float4 c0 = column(T, m, v), c1 = column(T, m + 1, v), c2 = column(T, m + 2, v), c3 = column(T, m + 3, v);
		p = c0 * w.x + c1 * w.y + c2 * w.z + c3 * w.w;                                      // r, y, and their slopes with u
		g = (c0 * d.x + c1 * d.y + c2 * d.z + c3 * d.w) * 2.5464791;                        // and with the angle
		float u4 = v * v * v * v, u5 = u4 * v;
		float4 o = folds(a);
		float ra = g.x * (1.0 + u5 * o.x) + p.x * u5 * o.z, ya = g.y + rad * u5 * o.w;
		float ru = p.z * (1.0 + u5 * o.x) + p.x * 5.0 * u4 * o.x, yu = p.w + rad * 5.0 * u4 * o.y;
		float r = p.x * (1.0 + u5 * o.x), y = p.y + rad * u5 * o.y;
		if (under) {
			float left = max(1.0 - pow(v, 2.4), 0.0), gel = form.x * pow(left, 0.8) + form.y;
			float gone = -1.92 * form.x * pow(v, 1.4) * pow(max(left, 0.03), -0.2);
			y = y - rad * gel;
			yu = yu - rad * gone;
			ru = ru * (1.0 - 0.55 * gel) - 0.55 * r * gone;
			ra = ra * (1.0 - 0.55 * gel);
			r = r * (1.0 - 0.55 * gel);
		}
		float3 e = e1 * cos(a) + e2 * sin(a), t = e2 * cos(a) - e1 * sin(a);
		nrm = normalize(axis * ru - e * yu + t * ((yu * ra - ru * ya) / max(r, 0.0001)));
		way = t * r + e * ra + axis * ya;
		return e * (r * saturate(u * 250.0)) + axis * y;
	}

	// The rim alone: a sixth of the reading.
	float3 rim(Texture2D T, float a, out float3 way) {
		float x = a * 2.5464791, f = frac(x);
		int m = int(floor(x)) + 15;
		float4 w = thru(f), d = thru_d(f);
		float2 p = float2(0.0, 0.0), g = float2(0.0, 0.0);
		for (int k = 0; k < 4; k++) {
			float turn = (m + k) * 0.39269908;
			float3 q = at(T, ((m + k) & 15) * 11 + 10).xyz;
			float2 v = float2(dot(q, e1 * cos(turn) + e2 * sin(turn)), dot(q, axis));
			p = p + v * (k == 0 ? w.x : k == 1 ? w.y : k == 2 ? w.z : w.w);
			g = g + v * (k == 0 ? d.x : k == 1 ? d.y : k == 2 ? d.z : d.w);
		}
		float4 o = folds(a);
		float3 e = e1 * cos(a) + e2 * sin(a), t = e2 * cos(a) - e1 * sin(a);
		way = t * (p.x * (1.0 + o.x)) + e * (g.x * 2.5464791 * (1.0 + o.x) + p.x * o.z) + axis * (g.y * 2.5464791 + rad * o.w);
		return e * (p.x * (1.0 + o.x)) + axis * (p.y + rad * o.y);
	}

	// A chain of n points from texel x0, s (0..1) of the way along it. soft: near the points rather than through them, which takes the corners off.
	float3 chain(Texture2D T, int x0, int n, float s, bool soft, out float3 way) {
		int k = min(int(s * (n - 1)), n - 2);
		float t = s * (n - 1) - k;
		float4 w = thru(t), d = thru_d(t);
		float3 p1 = at(T, x0 + k).xyz, p2 = at(T, x0 + k + 1).xyz, p0 = p1, p3 = p2;
		if (soft) { w = round_(t); d = round_d(t); p0 = p1 * 2.0 - p2; p3 = p2 * 2.0 - p1; }          // past its ends, straight on
		if (k > 0) p0 = at(T, x0 + k - 1).xyz;
		if (k < n - 2) p3 = at(T, x0 + k + 2).xyz;
		way = (p0 * d.x + p1 * d.y + p2 * d.z + p3 * d.w) * (n - 1.0);
		return p0 * w.x + p1 * w.y + p2 * w.z + p3 * w.w;
	}

	// A strand of the fringe, or a tentacle, at q (0..1) round the rim: between the two simulated ones beside it.
	float3 thread(Texture2D T, float q, float s, float dice, out float3 way) {
		float x = q * 24.0, f = frac(x);
		int a = int(floor(x)) % 24, b = (a + 1) % 24;
		float3 wa, wb, none;
		float3 pa = chain(T, 176 + a * 14, 14, s, true, wa) - at(T, 176 + a * 14).xyz, pb = chain(T, 176 + b * 14, 14, s, true, wb) - at(T, 176 + b * 14).xyz;
		float own = lerp(strand.y, strand.z, dice);
		way = (wa * (1.0 - f) + wb * f) * own;
		return rim(T, q * 6.2831853, none) + (pa * (1.0 - f) + pb * f) * own;
	}

	// A mouth arm: flat in the middle, its edges longer than its spine and so ruffled. s along, v across (-1..1). The world wraps the clock at
	// 40 pi: only twentieths of it join up.
	float3 frill(float s, float v, float n, float clock) {
		float half_ = arm.x * rad;
		float w = half_ * (0.35 + 0.65 * sin(3.14159265 * pow(min(1.0, 0.12 + 1.1 * s), 0.75))) * (1.0 - 0.75 * s * s);
		float e = pow(abs(v), 1.6) * min(1.0, 0.15 + 3.5 * s) * arm.y, ph = 6.0 * die(11.0 + n) + (v > 0.0 ? 1.0 : 2.3);
		float am = 0.75 + 0.35 * sin(5.3 * s + 2.2 * ph), big = 31.0 * s + 2.4 * sin(6.0 * s + ph) + ph - clock;
		float up = e * w * am * (0.46 * sin(big) + 0.15 * sin(77.0 * s + 2.1 * ph + 3.0 * sin(4.0 * s + ph) + 0.7 * clock)) + 0.45 * w * v * v;
		return float3(v * w, up, e * w * 0.05 * cos(big));
	}
	float3 mouth_arm(Texture2D T, float n, float s, float v, out float3 nrm, out float3 way) {
		int x0 = 512 + int(n) * 16, k = min(int(s * 15.0), 14);
		float t = s * 15.0 - k, ph = (n + 0.5) * 1.5707963, clock = at(T, 6).w;
		// the flat of it starts along the rim's direction there and is carried down the spine without twisting
		float3 side = e2 * cos(ph) - e1 * sin(ph), b = side, b1 = side, t0 = axis * -1.0, t1 = t0;
		float3 before = at(T, x0).xyz, here = before, next = at(T, x0 + 1).xyz;
		for (int j = 0; j <= k + 1; j++) {
			float3 d = normalize(next - before + axis * -0.0001);
			b = b1; t0 = t1; t1 = d;
			b1 = normalize(b1 - d * dot(b1, d) + side * 0.0001);
			before = here; here = next;
			next = at(T, x0 + min(j + 2, 15)).xyz;
		}
		float3 q = chain(T, x0, 16, s, false, way);
		b = b * (1.0 - t) + b1 * t;
		float3 along = t0 * (1.0 - t) + t1 * t, up = cross(b, along) * hand;
		float3 o = frill(s, v, n, clock), os = (frill(s + 0.004, v, n, clock) - o) * 250.0, ov = (frill(s, v + 0.02, n, clock) - frill(s, v - 0.02, n, clock)) * 25.0;
		nrm = normalize(cross(way + b * os.x + up * os.y + along * os.z, b * ov.x + up * ov.y + along * ov.z) + axis * 0.000001);
		return q + b * o.x + up * o.y + along * o.z;
	}

	// The crystal jelly's mouth: one frilled skirt round the same four chains.
	float3 skirt(Texture2D T, float s, float a, out float3 nrm) {
		float3 m = float3(0.0, 0.0, 0.0), c = m, d = m, ms = m, cs = m, ds = m, w;
		for (int n = 0; n < 4; n++) {
			float ph = (n + 0.5) * 1.5707963;
			float3 p = chain(T, 512 + n * 16, 16, s, false, w);
			m = m + p * 0.25; c = c + p * (0.5 * cos(ph)); d = d + p * (0.5 * sin(ph));
			ms = ms + w * 0.25; cs = cs + w * (0.5 * cos(ph)); ds = ds + w * (0.5 * sin(ph));
		}
		float clock = at(T, 6).w, go = s * s * arm.y * rad * 0.05, z = 9.0 * a + 3.0 * sin(2.0 * a + 6.28 * die(4.0)) + 3.0 * s - clock;
		float z1 = 9.0 + 6.0 * cos(2.0 * a + 6.28 * die(4.0));
		float3 e = e1 * cos(a) + e2 * sin(a), t = e2 * cos(a) - e1 * sin(a);
		nrm = normalize(cross(ms + cs * cos(a) + ds * sin(a) + e * (3.0 * go * cos(z)), d * cos(a) - c * sin(a) + e * (go * cos(z) * z1) + t * (go * sin(z)) ) + axis * 0.000001);
		return m + c * cos(a) + d * sin(a) + e * (go * sin(z));
	}
};
