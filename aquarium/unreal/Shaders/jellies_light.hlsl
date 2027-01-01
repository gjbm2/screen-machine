// What one sheet of a moon jelly adds at one point: optical depth, in colour. How much glowing stuff the line of sight crosses here, never finished
// light: the sheets of all animals add up in any order, and the grade turns the sum into light once, 1 - exp(-1.25 x sum) (jellies_grade.hlsl). So
// a pile of sheets pales towards white and never burns flat, and a sheet seen edge on, which the sight crosses for longer, is a bright line.
// (Greg James' thick volumes, 2003; Pelagic's JellyTissue: research_notes/Aquarium views/jellies-render-prior-art.md, 3a and "Take these".)
// Three stuffs: the gel, which scatters the lamp's colour thinned with white; tissue (skin, canals, margin, hairs, arms), paler; the gonads, warm.
// Inputs: N, Tell, Lit (jellies_place), UV0, UV1, WP, Eye, Px (the tangent of half a pixel), Front (1 where the outside faces the eye, else -1),
// Tint Body Glow (MPC_Jellies), and the material's vectors (jellies_export.py, LOOK). Needs jellies_noise.
// Every fine line is smoothed over the pixel it falls in (its share of the pixel, exactly, for a box): crisp close by, its mean far off, no crawl.
// fwidth is asked of UV0.x and then UV0.y and of nothing else: jellies_shader_check knows no more.
NOISE k;
k.own = Tell.y;
int part = int(UV1.x + 0.5);
float3 to = WP - Eye, n = normalize(N);
float D = length(to), c = abs(dot(n, to * (1.0 / D))), lit = 0.85 + 0.3 * Lit.z / max(length(N), 0.0001);                   // a sheet turned to the lamp takes more of it
float fx = fwidth(UV0.x), fy = fwidth(UV0.y), soft_ = saturate((WP.x * 0.01 - Depth.y) / Depth.z);
float top = max(Tint.r, max(Tint.g, Tint.b));
float3 lamp = max(Tint.rgb * (1.0 / max(top, 0.0001)), 0.004);                                   // the lamp's hue at full strength; its powers below are that hue, paler
float G = 0.0, S = 0.0, O = 0.0;                                                                   // depth of gel, of tissue, of gonad
if (part <= 1) {
	float r = UV0.x, turn = UV0.y, t = turn * 6.2831853, px = 2.0 * D * Px / Tell.w;               // px: a pixel here, in radii, were the sheet square to the eye
	float fr = fx + 0.012 * soft_, ft = fy * 6.2831853 * max(r, 0.02) + 0.012 * soft_;             // a pixel as it lies on the sheet, in radii: outward, and round
	float e = k.edge(turn, Fold.y), body = 1.0 - smoothstep(e - 0.5 * fr - 0.002, e + 0.5 * fr, r);
	if (part == 0) {
		// the outer skin: a film, so its depth is 1 / cos: next to nothing face on, a crisp line at the silhouette, never finer than a pixel and a half
		S = Power.x * 0.042 / sqrt(c * c + max(0.005, 3.0 * px));
	} else {
		float edge_on = 1.0 / sqrt(c * c + 0.05), d = Power.y * 0.020, can = 0.0;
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
		d += Power.z * 0.105 * can;
		// the margin, where every canal ends in the ring canal: one even line, a little beaded
		float wr = 0.014, dr = abs(r - (e - 0.5 * wr - 0.003));
		d += Rim.z * 0.16 * clamp(0.5 * (wr + fr) - dr, 0.0, min(wr, fr)) / max(fr, 0.00001) * (0.8 + 0.4 * k.bumps(turn * 96.0, k.own + 5.0, 96.0));
		// the stomach in the middle
		d += Power.y * 0.045 * exp(-r * r / 0.022);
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
	S *= body * lit;
	O *= body * lit;
	// The gel between the two sheets glows through its whole thickness: every sheet adds or takes away its own distance, and what is left over all of
	// them is the way through: long along the silhouette of the dome, short across its face. (Gel.w 0: for an engine that will not take light away,
	// the same for a shell of even bend, from the skin alone.) It glows more on the lamp's side: evenly more from one side of the animal to the
	// other, which still adds up exactly along the line of sight.
	float x = (D - Tell.z) / Tell.w, here = Lit.x, along = Lit.y / D;
	if (Gel.w > 0.5) G = Front * (part == 0 ? -1.0 : 1.0) * clamp(x * (1.0 + Gel.z * (here - 0.5 * x * along)), -2.0, 2.0) * Gel.y;
	else if (part == 0) {
		float h = Gel.x * pow(max(1.0 - r * r, 0.0), 0.75), b = 1.1 * c;
		G = Gel.y * (1.0 + Gel.z * here) * (b - sqrt(max(b * b - 2.2 * h + h * h, 0.0)));
	}
} else if (part == 3) {
	// A mouth arm: one whole ribbon to its tip, nearly clear where it is flat to the eye. Its folds show by themselves, because a sheet seen edge on
	// is crossed for longer (1 / cos, with a small floor): a fold is a line. A crisp hem at the true edge, and a soft line along the middle.
	float s = UV0.x, y = UV0.y * 2.0 - 1.0, q = abs(y), fq = 2.0 * fy + 0.03 * soft_, px = 2.0 * D * Px / Tell.w;
	float wh = 0.055, dh = abs(q - (1.0 - 0.5 * wh)), hem = clamp(0.5 * (wh + fq) - dh, 0.0, min(wh, fq)) / max(fq, 0.00001);
	float flat_ = 0.024 * (1.0 + 1.2 * exp(-y * y / 0.010) + 0.5 * smoothstep(0.40, 1.0, q));
	S = Arm.z * flat_ / sqrt(c * c + max(0.006, 2.0 * px)) + Arm.w * 0.11 * hem * smoothstep(0.06, 0.36, s) / sqrt(c * c + 0.03);   // no hem where the four are gathered at the mouth
	S *= smoothstep(0.0, 0.07, s) * (1.0 - 0.35 * s) * (0.85 + 0.3 * abs(Lit.z) / max(length(N), 0.0001));
	S *= min(1.0, 0.25 / max(fq, 0.001));                                                          // a sheet seen so edge on that a few pixels hold all its width
} else if (part == 5) {
	// The fringe: hairs drawn in a curtain that hangs from the margin, two lots that drift across each other, each hair with its own length and
	// light. A hair is as wide as a hair: where that is less than a pixel it is as much dimmer, and where a pixel holds several it shows their mean.
	float al = UV0.x, turn = UV0.y, H = 0.0;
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
	S = Tell.w * max(1.0 - 4.0 * v * v, 0.0);
}
float3 colour = pow(lamp, Pale.x) * G + pow(lamp, Pale.y) * S + Warm.rgb * pow(lamp, Pale.z) * O;
return colour * (Tell.x * pow(max(Body, 0.0001), Lamp.z) * Glow * Depth.w);
