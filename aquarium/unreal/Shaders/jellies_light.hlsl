// What one sheet of a moon jelly adds at one point: three sums, never a colour and never finished light. The sheets of all animals add up in any
// order, and the grade resolves the sums once a pixel (jellies_grade.hlsl):
//   green  depth: how much stuff the line of sight crosses here: tissue and gonads, and a share of the gel (Film.w: gel is nearly water, it glows
//                 through its whole thickness and hides little; its sum is signed, see below). Geometry only: no light in it.
//   red    lit:   the gel's and the tissue's depth times the light that reaches them: the lamp, the water and the day (Tell.x), the side turned to the lamp.
//   blue   warm:  the same for the gonads, which glow in a colour of their own.
// So what is dense is opaque, and as bright as the light that reaches it and no brighter: a far animal's lines dim with its body, and a pile of
// sheets stops at the tissue's own light. (Until the realism pass, 1 Jan, the light multiplied the depth: a far animal kept bright lines over a
// faded body.) A sheet seen edge on, which the sight crosses for longer, is still a line.
// (Greg James' thick volumes, 2003; Pelagic's JellyTissue: research_notes/Aquarium views/jellies-render-prior-art.md, 3a and "Take these"; the sums:
// aquarium/handover/wip/jellies/look3-gel.md, 2.1.)
// Inputs: N, Tell, Lit (jellies_place; the fourth of Lit and of N are the bell's shade and its wall in the way, Veil below), UV0, UV1, WP, Eye, Px (the tangent of half a pixel), Front (1 where the outside faces the eye, else -1),
// Glow (MPC_Jellies), and the material's vectors (jellies_export.py, LOOK). Needs jellies_noise. No colour here: the lamp's is the grade's.
// Every fine line is smoothed over the pixel it falls in (its share of the pixel, exactly, for a box): crisp close by, its mean far off, no crawl.
// fwidth is asked of UV0.x and then UV0.y and of nothing else: jellies_shader_check knows no more.
NOISE k;
k.own = floor(Tell.y * 25.0 + 0.5) * 0.04;                                                          // jellies_move's seed again, exactly: carried from the corners it trembles in its last bit on a graphics card, and the dice below make of that another canal in every pixel
int part = int(UV1.x + 0.5);
float3 to = WP - Eye, n = normalize(N.xyz);
float2 Veil = float2(Lit.w, N.w);
float D = length(to), c = abs(dot(n, to * (1.0 / D))), lit = 0.85 + 0.3 * Lit.z / max(length(N.xyz), 0.0001);                   // light: a sheet turned to the lamp takes more of it
float fx = fwidth(UV0.x), fy = fwidth(UV0.y), soft_ = saturate((WP.x * 0.01 - Depth.y) / Depth.z);
float G = 0.0, S = 0.0, O = 0.0, GL = 0.0;                                                         // depth of gel, of tissue, of gonad; the gel's depth times its own light
if (part <= 1) {
	float r = UV0.x, turn = UV0.y, t = turn * 6.2831853, px = 2.0 * D * Px / Tell.w;               // px: a pixel here, in radii, were the sheet square to the eye
	float fr = fx + 0.012 * soft_, ft = fy * 6.2831853 * max(r, 0.02) + 0.012 * soft_;             // a pixel as it lies on the sheet, in radii: outward, and round
	float e = k.edge(turn, Fold.y), body = 1.0 - smoothstep(e - 0.5 * fr - 0.002, e + 0.5 * fr, r);
	if (part == 0) {
		// The outer skin: a film, so its depth is 1 / cos: next to nothing face on, and at the silhouette a line. The line is the mean of 1 / cos over
		// the pixel it falls in (for a dome's limb, where cos^2 grows evenly with the distance from the edge; two pixels of it): as bright as a film's
		// edge is, one pixel wide, and falling at once to the clear band behind it. (Until the realism pass's stage 4: 0.042 / sqrt(cos^2 + three
		// pixels), a fill three times as dense with a limb only twice its neighbours: an even tint inside an outline.)
		float c2 = c * c, w = max(2.0 * px, 0.0004);
		float line_ = w / (c2 + w);
		S = Power.x * 0.020 * (sqrt(c2 + w) - sqrt(max(c2 - w, 0.0))) / w + Rim.w * line_ * line_;
	} else {
		// The under sheet is the inner bowl. Where it is the far wall, seen through the near one (its outside turned away, and the dome in the way:
		// Veil.y), its drawing is dimmed to Shade.z: side on, near and far canals crossed into a net.
		float edge_on = 1.0 / sqrt(c * c + 0.05), d = Power.y * 0.020, can = 0.0;
		float draw = lerp(1.0, Shade.z, (Front < 0.0 ? 1.0 : 0.0) * saturate(Veil.y) * smoothstep(0.0, 0.25, c));
		// Canals: 16 leave the stomach, and more start between them further out, each where it will: about 106 reach the margin (a real animal 105 to
		// 115). Four ranks, each halfway between the lines of the ranks before: at 1/16 turns, odd 1/32, odd 1/64, odd 1/128.
		for (int q = 0; q < 4; q++) {
			float many = q < 2 ? 16.0 : (q == 2 ? 32.0 : 64.0), x = turn * many + (q == 0 ? 0.5 : 0.0), i = floor(x), id = i - many * floor(i / many) + q * 131.0;
			float h1 = k.die(id, k.own + 1.0), h2 = k.die(id, k.own + 2.0), h3 = k.die(id, k.own + 3.0);
			float from = q == 0 ? (frac(i * 0.25 + 0.125) < 0.25 ? 0.17 : 0.44) : (q == 1 ? 0.50 : (q == 2 ? 0.58 : 0.68)) + 0.07 * (h1 - 0.5);   // the four between the gonads leave the stomach itself
			float gap = 6.2831853 * max(r, 0.05) / many, at = 0.5 + 0.28 * (h2 - 0.5) + 0.05 * sin(r * (7.0 + 9.0 * h3) + id);
			float w = 0.0065 + 0.003 * h3 + (q == 0 ? 0.002 : 0.0), dl = abs(x - i - at) * gap;
			float line_ = clamp(0.5 * (w + ft) - dl, 0.0, min(w, ft)) / max(ft, 0.00001);
			line_ = lerp(line_, w / gap, smoothstep(0.30, 0.70, ft / gap));                         // crowded into a pixel or two: their mean
			can += line_ * smoothstep(from, from + 0.05, r) * (0.75 + 0.5 * h1) * (q < 2 ? 1.0 : (q == 2 ? 0.75 : (h2 < 0.34 ? 0.0 : 0.6)));   // the later a canal starts the fainter it is; a third of the last rank never grows
		}
		d += Power.z * 0.105 * can * draw;
		// the margin, where every canal ends in the ring canal: one even line, a little beaded
		float wr = 0.014, dr = abs(r - (e - 0.5 * wr - 0.003));
		d += Rim.z * 0.16 * draw * clamp(0.5 * (wr + fr) - dr, 0.0, min(wr, fr)) / max(fr, 0.00001) * (0.8 + 0.4 * k.bumps(turn * 96.0, k.own + 5.0, 96.0));
		// the stomach in the middle
		d += 0.09 * exp(-r * r / 0.022);
		S = d * edge_on;
		// Four gonads, horseshoes open towards the middle: the exact distance to an arc (Quilez), an edge one pixel soft, and the profile of a tube,
		// which is brighter along its two edges than along its middle. No two alike; a crinkled inner side.
		float four = floor(turn * 4.0), a = t - four * 1.5707963 - 0.7853982, h4 = k.die(four, k.own + 4.0), h5 = k.die(four, k.own + 5.0);
		float gx = r * cos(a) - 0.325 - 0.02 * (h4 - 0.5), gs = r * sin(a), gy = abs(gs), gl = sqrt(gx * gx + gy * gy);
		float ra = 0.138 + 0.020 * (h5 - 0.5), rb = 0.026, open_ = 2.25 + 0.3 * (h4 - 0.5), sa = sin(open_), ca = cos(open_);
		ra += 0.004 * sin(atan2(gs, gx) * 7.0 + h4 * 6.0) + 0.0015 * sin(atan2(gs, gx) * 17.0 + h5 * 6.0);
		float ex = gy - sa * ra, ey = gx - ca * ra, dg = (ca * gy > sa * gx ? sqrt(ex * ex + ey * ey) : abs(gl - ra)) - rb, fg = max(fr, ft);
		float tube = saturate(0.5 - dg / max(fg, 0.00001)), mid = saturate(-dg / rb);
		O = Power.w * (tube * (1.0 - 0.45 * mid * mid) + 0.035 * (1.0 - smoothstep(ra - rb - 0.03, ra - rb, gl))) / sqrt(c * c + 0.35);
	}
	S *= body;
	O *= body;
	// The gel between the two sheets glows through its whole thickness: every sheet adds or takes away its own distance, and what is left over all of
	// them is the way through: long along the silhouette of the dome, short across its face. (Gel.w 0: for an engine that will not take light away,
	// the same for a shell of even bend, from the skin alone.) It glows more on the lamp's side: evenly more from one side of the animal to the
	// other, which still adds up exactly along the line of sight.
	float x = (D - Tell.z) / Tell.w, here = Lit.x, along = Lit.y / D;
	if (Gel.w > 0.5) {
		float side = Front * (part == 0 ? -1.0 : 1.0) * Gel.y;
		G = side * clamp(x, -2.0, 2.0);
		GL = side * clamp(x * (1.0 + Gel.z * (here - 0.5 * x * along)), -2.0, 2.0);
	} else if (part == 0) {
		float h = Gel.x * (0.85 + 0.30 * k.die(k.own, 21.0)) * (1.0 - r * r * r * r * sqrt(r)), b = 1.1 * c;     // jellies_move, deep()
		G = Gel.y * (b - sqrt(max(b * b - 2.2 * h + h * h, 0.0)));
		GL = G * (1.0 + Gel.z * here);
	}
} else if (part == 3) {
	// A mouth arm: a folded blade with gathered lips (jellies_move, arm()). What is drawn on it: a dense middle along the midrib, a broad smooth
	// flat, a sheer lip, and a rolled hem at the true edge, which is the brightest thing on the arm. The sheet is nearly clear where it is flat to
	// the eye and a line where a fold turns edge on (its depth over the cosine, with a small floor), so the ruffles bent in the mesh draw
	// themselves. The third size of ruffle, the tight crimp, is too fine for the mesh: it is drawn, as the tilt it would give the sheet's normal
	// along the arm (its steepness is 2 J1 / J0 sin(phase), from the same meander as the bent sizes), so its folds show as fine lines running in
	// from the hem wherever they turn edge on; and it scallops the hem. Where a wave is under about three pixels it fades to its mean.
	// (aquarium/handover/wip/jellies/look3-form.md, 2.2.)
	float s = UV0.x, w0 = UV0.y * 2.0 - 1.0, y = w0 * (1.4 - 0.4 * w0 * w0), q = abs(y), sgn = y < 0.0 ? -1.0 : 1.0;     // jellies_move's columns
	float fq = 2.0 * fy * abs(1.4 - 1.2 * w0 * w0) + 0.03 * soft_, px = 2.0 * D * Px / Tell.w, lip = saturate((q - 0.60) / 0.40);
	float id = floor(UV1.y + 0.5) * 7.0 + k.own, sd = sgn * 5.0 + id * 3.7, many = Fold.w * 3.1, v1 = 35.814156, v2 = 60.946897;   // 2 pi x 5.7, 9.7
	float th = 6.2831853 * many * (s - 0.30 / v1 * cos(v1 * s + sd) - 0.16 / v2 * cos(v2 * s + 2.0 * sd)) + 5.0 * sd;
	float om = min(1.25 * Fold.z * smoothstep(0.06, 0.30, s) * (0.45 + 0.95 * smoothstep(0.22, 0.78, k.bumps(s * 8.5 + sd, 7.0, 4096.0))) * pow(lip, 2.6), 1.5), o2 = om * om;
	float j0 = 1.0 - o2 * (0.25 - o2 * (0.015625 - o2 * 0.000434028)), j1 = om * (0.5 - o2 * (0.0625 - o2 * 0.002604167));
	float keep = 1.0 - smoothstep(0.7, 2.2, fx * 6.2831853 * many), tilt = 2.0 * j1 / j0 * sin(th) * keep;
	float gone = 1.0 - saturate((UV1.x - 3.0) * 1000.0 / Fold.w * 0.25 - 1.0);   // the share of the middle ruffle that this level's mesh cannot bend (jellies_place bends the rest): drawn here as the same waves' tilt, so a far animal keeps its hem's light and dark and nothing pops at the switch
	if (gone > 0.0) {
		float sm = sgn * 4.0 + id * 2.7, u1 = 25.132741, u2 = 46.495571;   // as JELLY::arm has its second size: 2 pi x 4, 7.4
		float t2 = 6.2831853 * Fold.w * (s - 0.38 / u1 * cos(u1 * s + sm) - 0.22 / u2 * cos(u2 * s + 2.0 * sm)) + 5.0 * sm;
		float w2 = min(1.05 * Fold.z * smoothstep(0.06, 0.30, s) * (0.20 + 1.30 * smoothstep(0.25, 0.75, k.bumps(s * 6.0 + sm, 6.0, 4096.0))), 1.9) * lip * lip, x2 = w2 * w2;
		tilt += gone * 2.0 * w2 * (0.5 - x2 * (0.0625 - x2 * 0.002604167)) / (1.0 - x2 * (0.25 - x2 * 0.015625)) * sin(t2) * (1.0 - smoothstep(0.7, 2.2, fx * 6.2831853 * Fold.w));
	}
	float tl = 1.0 / sqrt(1.0 + tilt * tilt);
	float nl = 1.0 / max(length(N.xyz), 0.0001), cv = (-dot(n, to) / D - tilt * Lit.x) * tl, cl = (Lit.z * nl - tilt * Lit.y) * tl;   // the crimped sheet's cosine to the eye and to the lamp
	float crowd = 1.0 + (1.0 - keep) * (1.0 / j0 - 1.0);                                           // too fine for the pixels: as much more sheet as the crimp takes up
	// the hem, scalloped by the crimp, its edge a pixel soft
	float e = 1.0 - 0.5 * fq - min(0.011 / max(Tell.z, 0.02), 0.09) * (0.5 - 0.5 * cos(th)) * min(om, 1.3) * smoothstep(0.55, 1.2, om) * keep, body = 1.0 - smoothstep(e - 0.5 * fq, e + 0.5 * fq, q);
	float wh = 0.05, dh = abs(q - (e - 0.5 * wh)), hem = clamp(0.5 * (wh + fq) - dh, 0.0, min(wh, fq)) / max(fq, 0.00001);
	float flat_ = Arm.z * 0.024 * (1.0 + 1.0 * exp(-y * y / 0.02) + 0.8 * exp(-y * y / 0.2025)) * (1.0 - 0.55 * lip) * crowd;
	float roll = Arm.w * 0.11 * hem * smoothstep(0.06, 0.30, s);                                   // none where the four are gathered at the mouth
	float ends = body * smoothstep(0.0, 0.05, s) * (1.0 - 0.3 * s) * (1.0 - smoothstep(0.97, 1.0, s)) * min(1.0, 0.25 / max(fq, 0.001));   // the last: a sheet seen so edge on that a few pixels hold all its width
	S = (flat_ / sqrt(cv * cv + max(0.006, 2.0 * px)) + roll / sqrt(cv * cv + 0.03)) * ends;
	// A dense sheet is a body: it takes the lamp as a surface does, bright on the side turned to the lamp, dim on the side turned away, and the
	// light must come through it when the lamp is behind. Single scattering in a slab (Chandrasekhar 1950; look3-gel.md, 2.2): for a film it is
	// 1, so only the midrib, the hems and the folds show where the lamp is. Shade.y: the light that comes from every side.
	float tau = 1.25 * (flat_ + roll) * ends, mv = max(abs(cv), 0.06), mi = max(abs(cl), 0.06);
	lit = 1.0;
	if (tau > 0.05) {
		float seen = 1.0 - exp(-tau / mv), gap = mi - mv;
		float same = mi / (mi + mv) * (1.0 - exp(-tau * (1.0 / mi + 1.0 / mv)));
		float thru = abs(gap) > 0.01 ? mi / gap * (exp(-tau / mi) - exp(-tau / mv)) : tau / mv * exp(-tau / mv);
		lit = Shade.y + (1.0 - Shade.y) * lerp(thru, same, smoothstep(-0.08, 0.08, cl * (cv < 0.0 ? -1.0 : 1.0))) / max(seen, 0.0001);
	}
} else if (part == 5) {
	// The fringe: hairs drawn in a curtain that hangs from the margin, two lots that drift across each other, each hair with its own length and
	// light. A hair is as wide as a hair: where that is less than a pixel it is as much dimmer, and where a pixel holds several it shows their mean.
	float al = UV0.x, turn = UV0.y, H = 0.0;
	lit = 1.0;
	for (int q = 0; q < 2; q++) {
		float many = 0.5 * Thread.y, drift = (k.bumps(turn * 19.0 + q * 5.0, al * 1.7 + k.own + q * 3.0, 19.0) - 0.5) * al * (1.6 + 1.2 * q);
		float x = turn * many + 0.5 * q + drift, i = floor(x), id = i - many * floor(i / many) + q * 211.0;
		float h1 = k.die(id, k.own + 6.0), h2 = k.die(id, k.own + 7.0), h3 = k.die(id, k.own + 8.0), len = 0.42 + 0.58 * h1;
		float w = 2.0 * Thread.x * many * 0.1591549 * (1.0 - 0.45 * al), f = fy * many + 0.25 * soft_, dl = abs(x - i - 0.5 - 0.5 * (h2 - 0.5));
		float hair = clamp(0.5 * (w + f) - dl, 0.0, min(w, f)) / max(f, 0.00001) * (1.0 - smoothstep(len - 0.10, len, al)) * (0.55 + 0.9 * h3);
		H += lerp(hair, w * saturate((1.0 - al) / 0.58), smoothstep(0.30, 0.75, f));
	}
	S = Thread.w * H * smoothstep(0.0, 0.03, al) * (1.0 - 0.5 * al) / sqrt(c * c + 0.04);
} else {
	float v = (part == 4 ? UV0.x : UV0.y) * 2.0 - 1.0;                                             // a ribbon turned to the eye: the margin's line, or a thread
	lit = 1.0;
	S = Tell.w * max(1.0 - 4.0 * v * v, 0.0);
}
// The light that reaches this animal here: the lamp, the water between and the day's boost (Tell.x: jellies_place), the scene's fade, and how bright it all is.
// The tissue takes the bell's shade (Veil.x: jellies_place); the gel keeps the animal's middle light. And a dense sheet is milky: the light it scatters
// lights it again (Shade.w; look3-gel.md, 2.4, fitted there by eye to a marched volume).
float E = Tell.x * Glow * Depth.w, tis = lit * Veil.x * (1.0 + Shade.w * (1.0 - exp(-1.9 * (S + O))));
return float3((GL + S * tis) * E, Film.w * G + S + O, O * tis * E);
