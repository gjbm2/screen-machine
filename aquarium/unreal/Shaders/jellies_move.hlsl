// Every vertex of a moon jelly, placed from its row of T_JellyPoints (aquarium/handover/jellies-contract.md, section 0). Centimetres from the
// animal's centre, in Unreal's axes. A row: bell 0-319 (32 meridians x 10 rings from the crown), four arms 320-879 (28 along x 5 across),
// 32 threads of 11 from the rim, 880-1231. Needs jellies_noise.
struct JELLY {
	int row;                          // of the texture: the animal, and 80 more in the pass that asks where it was
	float3 axis;                      // towards the crown
	float rad, light, shut, seed;     // the open bell's radius (cm); the light, 0..1; how far it has closed, 0..1; its own number
	float thick;                      // its gel's thickness over the crown, in radii: the look's, times 0.85 to 1.15 by the animal
	float4 gel, fold, thread;         // the material's numbers: jellies_export.py, LOOK
	NOISE own;
	float3 bc, bx;                    // the bell's mouth (mouth()): the middle of its rim, and the way its rim faces, towards the crown
	float ba;                         // and the rim's radius (cm)
	float4 differ;                    // how far the animals differ from each other (Own: jellies_export.py, LOOK)
	float lush;                       // how fully this animal's arms are gathered, of the look's

	float4 at(Texture2D T, int x) { return T.Load(int3(x, row, 0)); }

	void open(Texture2D T) {
		rad = max(at(T, 0).w, 0.001);
		axis = normalize(float3(at(T, 1).w, at(T, 2).w, at(T, 3).w) + float3(0.0, 0.0, 0.0001));
		light = clamp(at(T, 4).w * 0.01, 0.0, 1.0);
		shut = clamp(at(T, 5).w * 0.01, 0.0, 1.0);
		seed = floor(at(T, 6).w * 10.0 + 0.5) * 0.04;                                              // in steps, so that no rounding on the way makes it tremble
		own.own = seed;
		float h = own.die(seed, 21.0);
		thick = gel.x * (0.85 + 0.30 * h);
		lush = 1.0 + differ.z * (0.55 * frac(h * 61.7) - 0.30);
	}

	// The gel's thickness at u, in radii, and how it changes with u: nearly all of it to three quarters of the way out, then thinning fast to nothing
	// at the rim, so the skin stands off as a rounded shoulder (the owner's picture of 1 Jan: 0.20 R at the crown, 0.15 at the flank. Until the
	// realism pass's stage 4: 0.17 (1 - u^2)^0.75, a lens that was thin over half the bell).
	float2 deep(float u) { float u2 = u * u, u35 = u2 * u * sqrt(u); return float2(thick * (1.0 - u35 * u), -4.5 * thick * u35); }

	// The bell's mouth, for what lies in the bell's shade or behind its wall: the disc its rim spans, from four points of the rim, so it follows the
	// bell as it beats and leans. (The realism pass's stage 4 first fitted a whole bowl, a surface of second degree through crown, middle ring
	// and rim, and sent two rays against it a vertex: the same picture, and 4.5 ms of the P4000's 16 at 4K. Every vertex of every animal pays for
	// what stands here.)
	void mouth(Texture2D T) {
		float3 r0 = at(T, 9).xyz, r1 = at(T, 89).xyz, r2 = at(T, 169).xyz, r3 = at(T, 249).xyz;
		bc = (r0 + r1 + r2 + r3) * 0.25;
		bx = cross(r0 - r2, r1 - r3);
		bx = normalize(bx * (dot(bx, axis) < 0.0 ? -1.0 : 1.0) + axis * (0.02 * rad * rad));
		ba = max(0.25 * (length(r0 - bc) + length(r1 - bc) + length(r2 - bc) + length(r3 - bc)), 0.2 * rad);
	}

	// From p (cm from the animal's centre) along d (a unit), against the mouth. x: how surely the way goes up through the mouth, into the bell (or
	// starts over it, within the rim); y: how surely it goes down through it, out of the bell; z: how surely p lies within the rim, seen along the
	// axis. All three change evenly with p and d, wherever p is: a point that crosses the rim's plane as the bell beats must not jump (the first
	// writing asked "over or under the plane?" and the fringe's light popped by a third, at one vertex in ten).
	float3 through(float3 p, float3 d) {
		float3 r = p - bc;
		float h = dot(r, bx), v = dot(d, bx), t = max(-h / (abs(v) > 0.0001 ? v : 0.0001), 0.0);
		float3 q = r - bx * h, x = q + (d - bx * v) * t;
		float here = 1.0 - smoothstep(0.80, 1.10, length(q) / ba), there = 1.0 - smoothstep(0.80, 1.10, length(x) / ba);
		return float3(there * smoothstep(0.0, 0.2, v), there * smoothstep(0.0, 0.2, -v), here);
	}


	// No two bells alike (the realism pass's stage 5): what is the animal's own in its bell's shape, as pleat() gives the pleats (x: out of the
	// sheet, in radii; y, z: how that changes with the angle and with u). A dent in four of ten, a round hollow with a soft edge, shallower while
	// the bell is shut; and a margin that turns in along most of the rim and flares in places, more in one animal than the next (two, three and
	// nine times round, all from one sine and cosine). Both sheets take it alike, so the gel between them adds up as before.
	// (Not here: an oval bell and a crown off the middle. Written four ways in this shader, through bell()'s slopes or as one stretch of the
	// finished point, each cost 1.2 to 1.9 ms of the P4000's 16 at 4K, even with its branch not taken; what stands here costs 0.3. They belong in
	// the world's points. aquarium/handover/jellies.md, stage 5.)
	float3 shape(float u, float turn) {
		float3 f = float3(0.0, 0.0, 0.0);
		if (differ.x <= 0.0) return f;
		float has = own.die(seed, 26.0);
		if (has < 0.4) {
			float u0 = 0.35 + 0.40 * frac(has * 61.7), wd = 0.18 + 0.12 * frac(has * 323.1), iw = 0.3333333 / (wd * wd), du = u - u0;
			float s = (frac(turn - frac(has * 17.9) + 0.5) - 0.5) * 6.2831853 * u0, m = max(1.0 - (du * du + s * s) * iw, 0.0);
			float g = -differ.x * (0.028 + 0.105 * has) * (1.0 - 0.6 * shut) * m * m;                 // m^3: nothing beyond 1.7 widths
			f = float3(g * m, -6.0 * g * s * iw * 6.2831853 * u0, -6.0 * g * du * iw);
		}
		if (u > 0.8) {
			float g = own.die(seed, 27.0), q = (u - 0.8) * 5.0, cu = differ.x * (0.5 + 0.8 * frac(has * 141.3)), s1, c1;
			float4 k = float4(g - 0.5, frac(g * 61.7) - 0.5, frac(g * 323.1) - 0.5, frac(g * 17.9) - 0.5) * float4(0.062, 0.062, 0.032, 0.032);
			sincos(6.2831853 * (turn + frac(g * 141.3)), s1, c1);
			float s2 = 2.0 * s1 * c1, c2 = 1.0 - 2.0 * s1 * s1, s3 = s1 * (3.0 - 4.0 * s1 * s1), c3 = c1 * (4.0 * c1 * c1 - 3.0), s9 = s3 * (3.0 - 4.0 * s3 * s3), c9 = c3 * (4.0 * c3 * c3 - 3.0);
			float k0 = 0.034 * s2 + k.x * s3 + k.y * c3 + k.z * s9 + k.w * c9 - 0.012;
			float k1 = 6.2831853 * (0.068 * c2 + 3.0 * (k.x * c3 - k.y * s3) + 9.0 * (k.z * c9 - k.w * s9));
			f = f + float3(cu * q * q * k0, cu * q * q * k1, cu * 10.0 * q * k0);
		}
		return f;
	}

	// The weights of the four points round a place on a curve, and how they change along it. thru: through the points; near_: a rounder curve near them.
	float4 thru(float t) { return float4(((2.0 - t) * t - 1.0) * t, (3.0 * t - 5.0) * t * t + 2.0, ((4.0 - 3.0 * t) * t + 1.0) * t, (t - 1.0) * t * t) * 0.5; }
	float4 thru_d(float t) { return float4((4.0 - 3.0 * t) * t - 1.0, (9.0 * t - 10.0) * t, (8.0 - 9.0 * t) * t + 1.0, (3.0 * t - 2.0) * t) * 0.5; }
	float4 thru_dd(float t) { return float4(2.0 - 3.0 * t, 9.0 * t - 5.0, 4.0 - 9.0 * t, 3.0 * t - 1.0); }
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
		float3 P = float3(0.0, 0.0, 0.0), A = P, B = P, Att = P, Atu = P, Buu = P;                  // the place; how it changes round and outward; and how those change
		nrm = axis;
		if (u <= 0.0) {
			for (int k = 0; k < 32; k += 4) P = P + at(T, k * 10).xyz * 0.125;
			return P + axis * (under ? 0.0 : thick * rad);
		}
		float x = turn * 32.0, y = max(u * 9.35 - 0.35, 0.0);                                      // ring q lies at u = (q + 0.35) / 9.35
		int i = int(floor(x)), j = min(int(y), 8);
		float4 wx = thru(x - i), dx = thru_d(x - i), wy = thru(y - j), dy = thru_d(y - j), ex = thru_dd(x - i), ey = thru_dd(y - j);
		for (int q = 0; q < 4; q++) {
			int m = ((i + q + 31) & 31) * 10, o = ((i + q + 15) & 31) * 10;
			float3 p1 = at(T, m + j).xyz, p2 = at(T, m + j + 1).xyz, p0, p3;
			if (j > 0) p0 = at(T, m + j - 1).xyz; else p0 = at(T, o).xyz * 0.7 + at(T, o + 1).xyz * 0.3;
			if (j < 8) p3 = at(T, m + j + 2).xyz; else p3 = p2 * 2.0 - p1;
			float3 p = mix4(p0, p1, p2, p3, wy);
			float a = q == 0 ? wx.x : q == 1 ? wx.y : q == 2 ? wx.z : wx.w, b = q == 0 ? dx.x : q == 1 ? dx.y : q == 2 ? dx.z : dx.w;
			P = P + p * a;
			A = A + p * (b * 32.0);
			float3 py = mix4(p0, p1, p2, p3, dy) * 9.35;
			B = B + py * a;
			if (!under) {
				Att = Att + p * ((q == 0 ? ex.x : q == 1 ? ex.y : q == 2 ? ex.z : ex.w) * 1024.0);
				Atu = Atu + py * (b * 32.0);
				Buu = Buu + mix4(p0, p1, p2, p3, ey) * (a * 87.4225);
			}
		}
		float3 N = cross(A, B), f = pleat(u, turn) + shape(u, turn);
		float nl = max(length(N), 0.000001);
		float3 n = N * (1.0 / nl);
		if (!under) {
			// Near the crown the skin stands straight up, so that a small dent stays a small dent; further out it stands off along the sheet's own
			// normal. That direction turns from place to place, as the sheet bends and as it goes over from the one to the other, so the skin is
			// longer each way than the sheet under it, and leans. Its own normal needs that turning (here from how the sheet's slopes change):
			// without it the normal was up to 6 degrees out on the thick shoulder, and the skin's line at the silhouette was lost there.
			float2 h = deep(u);
			float s = saturate(u / 0.7), m = s * s * (3.0 - 2.0 * s);
			float3 nt = cross(Att, B) + cross(A, Atu), nu = cross(Atu, B) + cross(A, Buu);
			nt = (nt - n * dot(n, nt)) * (m / nl);
			nu = (nu - n * dot(n, nu)) * (m / nl) + (n - axis) * (8.5714286 * s * (1.0 - s));
			float3 v = lerp(axis, n, m);
			float vl = max(length(v), 0.0001);
			n = v * (1.0 / vl);
			f.x = f.x + h.x;
			f.z = f.z + h.y;
			// Where the sheet is creased more sharply than the gel is thick (a kinking bell), a skin set off along the normal folds over itself in a
			// sliver, and its true normal turns right round there: a bright line across the dome, and a light that flips. A skin of gel does not
			// fold: each of its slopes keeps at least three tenths of the sheet's own.
			float3 As = A + (nt - n * dot(n, nt)) * (f.x * rad / vl), Bs = B + (nu - n * dot(n, nu)) * (f.x * rad / vl);
			A = As + A * max(0.3 - dot(As, A) / max(dot(A, A), 0.000001), 0.0);
			B = Bs + B * max(0.3 - dot(Bs, B) / max(dot(B, B), 0.000001), 0.0);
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

	// What a gathered hem needs (bend, below): the Bessel functions J0 to J3 of w, as short sums, good to w = 1.9.
	float4 bessel(float w) {
		float w2 = w * w;
		return float4(1.0 - w2 * (0.25 - w2 * (0.015625 - w2 * 0.000434028)), w * (0.5 - w2 * (0.0625 - w2 * 0.002604167)),
		              w2 * (0.125 - w2 * (0.010416667 - w2 * 0.000325521)), w * w2 * (0.020833333 - w2 * 0.001302083));
	}

	// A mouth arm: a (0-3), s along, v across (0..1). Not a strip with a wave pushed out of it (until the realism pass's stage 2: seen from the side
	// a sine is a zigzag, and the arms were paper strips with saw teeth). A blade like a pea pod, on the world's own sheet: its middle line is the
	// sheet's, its width the whole of the sheet's, with a pod's outline (narrow where the four leave the mouth, a rounded end); folded in a V along
	// the midrib, shut at the mouth, open along the middle, shut again at the tip, with a rounded keel; twisted slowly. Only its two lips are
	// gathered, and a gathered hem is a meander: a curve too long for its seam that cannot stretch swings its direction as w sin(phase) (the curve
	// of river bends), and its height, its overhang along the seam and the length it uses all follow from w alone. So no height is set by guess:
	// set by guess they were thorns and stars. Nor does the lip stretch across: every fibre from the lip's seam to the hem keeps its length and
	// curls, evenly, by the angle that puts the hem at the meander's height, so a deep ruffle stands up and leans over as cloth does. (Pushed
	// straight out of the sheet, as the first draft had it, the lip between seam and hem was drawn out into fins.) Two sizes are bent here, a few
	// big soft waves and the rounded ruffles on them, which overhang where they are fullest (w past 1.57); the third, the tight crimp, is drawn by
	// the pixel shader as a tilted normal. Gathered in bunches, here deep, there hardly any, with wavelengths that stray a third each way; every
	// noise is keyed to the place on the sheet and the animal's number, so the frill travels with the arm and never waves by itself.
	// (aquarium/handover/wip/jellies/look3-form.md, 2.1; Sharon and others 2002 for the sizes.)
	// `wide`, `fine`: how much of the big and of the middle size this mesh can bend (0..1). nrm: the folded sheet's own normal; way: along it, frills
	// and all, a unit; broad: the blade's half width here, in radii (for a second lip: its own width).
	// A SECOND LIP (the realism pass's stage 6; a from 4: arm + 4 on the one side, arm + 8 on the other; v then runs from its root, 0, to its hem, 1).
	// The owner's picture has frills in layers: inside each gathered lip hangs another. It is rooted on the blade at 0.38 of the blade's half width,
	// stands off it into the fold by an angle that changes along the arm, is here narrower and there wider than what is left of the blade, so
	// that its hem weaves in and out of the first lip's, and it is gathered over its whole width, by the same meander with waves of its own.
	float3 arm(Texture2D T, float a, float s, float v, float wide, float fine, out float3 nrm, out float3 way, out float broad) {
		float lay = floor((a + 0.5) * 0.25);
		a = a - 4.0 * lay;
		int base = 320 + int(a + 0.5) * 140;
		float x = s * 27.0;
		int i = min(int(x), 26);
		float4 wx = near_(x - i), dx = near_d(x - i);
		float3 C = float3(0.0, 0.0, 0.0), A = C, E0 = C, A0 = C, E1 = C, A1 = C;                   // the middle line and the two edges of the world's sheet, and how each runs on
		for (int q = 0; q < 4; q++) {
			int k = base + min(max(i + q - 1, 0), 27) * 5;
			float g = q == 0 ? wx.x : q == 1 ? wx.y : q == 2 ? wx.z : wx.w, h = (q == 0 ? dx.x : q == 1 ? dx.y : q == 2 ? dx.z : dx.w) * 27.0;
			float3 p0 = at(T, k).xyz, p2 = at(T, k + 2).xyz, p4 = at(T, k + 4).xyz;
			C = C + p2 * g; A = A + p2 * h;
			E0 = E0 + p0 * g; A0 = A0 + p0 * h;
			E1 = E1 + p4 * g; A1 = A1 + p4 * h;
		}
		float la = max(length(A), 0.0001);
		float3 t = A * (1.0 / la), H = (E1 - E0) * 0.5, b = H - t * dot(H, t);
		float bl = max(length(b), 0.0001);
		b = b * (1.0 / bl);
		float3 n = cross(t, b);
		float w = lay > 0.5 ? (lay > 1.5 ? 0.38 : -0.38) : v * 2.0 - 1.0;                             // across the blade, -1..1. (The mesh has its columns where the sheet bends: four in each lip, jellies_export.py. Until stage 6 they were even in the mesh and drawn together towards the hems here, and a lip had three)
		float aw = abs(w), side = w < 0.0 ? -1.0 : 1.0, id = a * 7.0 + seed, two = lay > 0.5 ? 1.0 : 0.0;
		// the pod's outline
		float tip = saturate((s - 0.86) / 0.14);
		float wl = bl * sqrt(max(1.0 - tip * tip, 0.04)) * (0.42 + 0.58 * smoothstep(0.0, 0.22, s)) * (0.85 + 0.3 * own.bumps(s * 3.0 + id, 1.0, 4096.0));
		// the slow twist, and the V with its rounded keel: the blade as far as the lip's seam
		float tw = 0.6 * (own.bumps(s * 2.2 + id * 1.3, 2.0, 4096.0) - 0.5) * smoothstep(0.05, 0.45, s), ct = cos(tw), st = sin(tw);
		float3 b2 = b * ct + n * st, n2 = n * ct - b * st;
		float phi = clamp(1.0 - 0.62 * smoothstep(0.03, 0.30, s) + 0.45 * smoothstep(0.80, 1.0, s) + 0.40 * (own.bumps(s * 3.1 + id * 2.1, 3.0, 4096.0) - 0.5), 0.0, 1.3);
		float seam = 0.60, cp = cos(phi), sp = sin(phi), in_ = min(aw, seam), gk = sqrt(in_ * in_ + 0.04), g1 = in_ / gk, X = in_ - (1.0 - cp) * (gk - 0.2), Y = sp * (gk - 0.2);
		float ux = 1.0 - (1.0 - cp) * g1, uy = sp * g1, ul = 1.0 / sqrt(ux * ux + uy * uy);
		float3 u = (b2 * (side * ux) + n2 * uy) * ul, out_ = (n2 * ux - b2 * (side * uy)) * ul;    // across the sheet here, towards the hem; and out of it
		float3 P = C + b2 * (side * wl * X) + n2 * (wl * Y);
		float3 S = A + (A1 - A0) * (0.5 * side * X * wl / bl);                                     // along: the world's sheet turns and widens as it goes
		float3 B = u * (side * wl);                                                                // across
		float rho = 0.0, d = 0.0, ub = ux * ul;                                                    // the gathered lip: how far out in it (0 its seam, 1 its hem), its width (cm), and how much of its way out is the world's sheet's own way across
		if (two > 0.5) {
			float dl = 0.25 + 0.55 * own.bumps(s * 3.7 + id * 5.1 + side * 2.0, 9.0, 4096.0), cd = cos(dl), sdl = sin(dl);
			float3 u2 = u * cd + out_ * sdl;
			out_ = out_ * cd - u * sdl;
			u = u2;
			ub = (ux * cd - uy * sdl) * ul;
			rho = v;
			d = wl * 0.62 * (0.75 + 0.60 * own.bumps(s * 2.9 + id * 4.3 + side, 8.0, 4096.0)) * smoothstep(0.05, 0.25, s) * (1.0 - smoothstep(0.84, 0.98, s)) + 0.0001;
			wl = d;
		} else if (aw > seam) {
			rho = (aw - seam) / (1.0 - seam);
			d = (1.0 - seam) * wl;
		}
		if (rho > 0.0) {
			// the lip: what the two sizes ask of the hem (height, how that changes along, overhang along the seam, and how that changes)
			float root = fold.z * lush * smoothstep(0.06, 0.30, s), high = 0.0, high_s = 0.0, over = 0.0, over_s = 0.0;
			for (int j = 0; j < 2; j++) {
				float many = fold.w * (j == 0 ? 0.45 : 1.0) * (1.0 - 0.22 * two), most = (j == 0 ? 0.50 : 1.05) * (1.0 + 0.2 * two), can = j == 0 ? wide : fine;
				float sd = side * (3.0 + j) + id * (1.7 + j) + 9.1 * two, v1 = 6.2831853 * (2.3 + 1.7 * j), v2 = 6.2831853 * (5.1 + 2.3 * j);
				float th = 6.2831853 * many * (s - 0.38 / v1 * cos(v1 * s + sd) - 0.22 / v2 * cos(v2 * s + 2.0 * sd)) + 5.0 * sd;
				float stray = 1.0 + 0.38 * sin(v1 * s + sd) + 0.22 * sin(v2 * s + 2.0 * sd);           // how much shorter the wave is here
				float om = min(can * most * root * (0.20 + 1.30 * smoothstep(0.25, 0.75, own.bumps(s * (3.5 + 2.5 * j) + sd, 5.0 + j, 4096.0))), 1.9);
				float4 J = bessel(om);
				float c1 = cos(th), s1 = sin(th), K = la / (many * 3.1415927 * stray), i0 = 1.0 / J.x;   // K: the wave's own length here, over pi
				i0 = i0 * min(1.0, 0.6 * d * J.x / (K * J.y + 0.000001));   // a gather is no taller than the cloth it is gathered in: 0.6 of the lip's width. Without this a narrow arm's waves all reached the fibre's limit and the hem stood in square teeth
				high = high + K * i0 * (J.y * c1 + J.w * c1 * (4.0 * c1 * c1 - 3.0) * 0.3333333);
				high_s = high_s - 2.0 * la * i0 * (J.y * s1 + J.w * s1 * (3.0 - 4.0 * s1 * s1));
				over = over + K * i0 * J.z * s1 * c1;
				over_s = over_s + 2.0 * la * i0 * J.z * (2.0 * c1 * c1 - 1.0);
			}
			// A fibre of the lip's own length d, curled evenly by al in all, lifts its end by d (1 - cos al) / al: never more than 0.72 d. So what
			// the meander asks is held under that, softly (a narrow lip cannot stand as high as a wide one), and al follows from it.
			float e = high / d, e2 = e * e * 1.9290123, hold = 1.0 / sqrt(sqrt(1.0 + e2 * e2)), ec = e * hold, c2 = ec * ec;
			float al = 2.0 * ec * (1.0 + c2 * (0.41 + 0.8 * c2)), al_s = 2.0 * (1.0 + c2 * (1.23 + 4.0 * c2)) * hold / (1.0 + e2 * e2) * high_s / d;
			float z = al * rho, cz = cos(z), sz = sin(z), reach = d * rho, rise = 0.5 * d * rho * z, reach_a = -0.3333333 * d * rho * rho * z, rise_a = 0.5 * d * rho * rho;
			if (abs(al) > 0.02) {
				float ia = 1.0 / al;
				reach = d * sz * ia; rise = d * (1.0 - cz) * ia;
				reach_a = d * (z * cz - sz) * ia * ia; rise_a = d * (z * sz - 1.0 + cz) * ia * ia;
			}
			float slide = hold * rho * sqrt(rho);
			P = P + u * reach + out_ * rise + t * (over * slide);
			S = S + (A1 - A0) * (0.5 * side * reach * ub / bl) + (u * reach_a + out_ * rise_a) * al_s + t * (over_s * slide);
			B = (u * cz + out_ * sz) * (side * d) + t * (side * 1.5 * sqrt(rho) * hold * over);
		}
		way = normalize(S + axis * 0.00001);
		nrm = normalize(cross(S, B) + axis * 0.00001);
		broad = wl / rad;
		return P;
	}
};
