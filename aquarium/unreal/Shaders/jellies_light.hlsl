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
// Stage 8 (2 Jan): the face-on animal. The inner bowl carries the bell's MILK: a pale body with light in it from crown to margin, which follows the
// gel's thickness, is uneven in the sheet's own flat coordinates and does not grow edge on (so a side view keeps stage 4's clear band and its line).
// It is tissue in the sums but pays out less light for its depth (Milk.y) and carries none of the gonads' glow: it hazes what lies under it. The
// gonads are fat beaded tubes, hardly denser than the milk, pale with a peach tint (Line.z); the silhouette's and the margin's lines take their
// weight from the lamp's side (Line.x, Line.y); the finest canals start on a neighbour and leave it (a fork); the fringe is a fine dense curtain.
// fwidth is asked of UV0.x and then UV0.y and of nothing else; ddx and ddy of UV0.x and then of Lit.x, and of WP: jellies_shader_check knows no more.
NOISE k;
k.own = floor(Tell.y * 25.0 + 0.5) * 0.04;                                                          // jellies_move's seed again, exactly: carried from the corners it trembles in its last bit on a graphics card, and the dice below make of that another canal in every pixel
int part = int(UV1.x + 0.5);
float3 to = WP - Eye, n = normalize(N.xyz);
float2 Veil = float2(Lit.w, N.w);
float D = length(to), c = abs(dot(n, to * (1.0 / D))), lit = 0.85 + 0.3 * Lit.z / max(length(N.xyz), 0.0001);                   // light: a sheet turned to the lamp takes more of it
float3 dpx = ddx(WP), dpy = ddy(WP);
float drx = ddx(UV0.x), dry = ddy(UV0.x), dlx = ddx(Lit.x), dly = ddy(Lit.x);
float fx = fwidth(UV0.x), fy = fwidth(UV0.y), soft_ = saturate((WP.x * 0.01 - Depth.y) / Depth.z);
float G = 0.0, S = 0.0, O = 0.0, GL = 0.0, og = 1.0, gw = 0.0, hid = 0.0, ridge = 0.0, MK = 0.0;                           // (MK: the share of the tissue's depth that is the bowl's milk) depth of gel, of tissue, of gonad; the gel's depth times its own light; the gonad's own side to the lamp; how much of a gonad's light the tissue here carries; how much of the sheet a gonad hides; the pale ridge along a gonad's lit top
if (part <= 1) {
	float r = UV0.x, turn = UV0.y, t = turn * 6.2831853, px = 2.0 * D * Px / Tell.w;               // px: a pixel here, in radii, were the sheet square to the eye
	float fr = fx + 0.012 * soft_, ft = fy * 6.2831853 * max(r, 0.02) + 0.012 * soft_;             // a pixel as it lies on the sheet, in radii: outward, and round
	// Where the bell ends, and its lobes, are asked only near the rim (the realism pass's stage 9, as is every "only where" below: work whose
	// answer is exactly nothing is not done, and the picture is the same to the last bit). No bell ends further in than 1 - 0.464 Fold.y (lobe():
	// its deepest notch with the deepest cleft; no dice are thrown for it here, a second throw need not agree with lobe()'s own on a graphics
	// card); inside that, less the reach of the margin's line (0.017) and of the bodies in the notches (5.5 of their widths), the sheet is whole
	// and the margin adds nothing.
	bool rim_ = r > 0.98 - 0.464 * max(Fold.y, 0.0) - 0.5 * fr - 5.5 * sqrt(0.00006 + fr * fr);
	float2 lb = float2(1.0, 1.0);
	if (rim_) lb = k.lobe(turn, Fold.y);
	float e = lb.x, body = rim_ ? 1.0 - smoothstep(e - 0.5 * fr - 0.002, e + 0.5 * fr, r) : 1.0;
	lit *= (1.0 + Milk.z * clamp(Lit.x, -1.0, 1.0)) / (1.0 + 0.5 * Milk.z);                                                  // the bell has a lit side: the tissue nearer the lamp takes more of it, evenly from one side of the animal to the other, as its gel does (Gel.z)
	if (part == 0) {
		// The outer skin: a film, so its depth is 1 / cos: next to nothing face on, and at the silhouette a line. The line is the mean of 1 / cos over
		// the pixel it falls in (for a dome's limb, where cos^2 grows evenly with the distance from the edge; two pixels of it): as bright as a film's
		// edge is, one pixel wide, and falling at once to the clear band behind it. (Until the realism pass's stage 4: 0.042 / sqrt(cos^2 + three
		// pixels), a fill three times as dense with a limb only twice its neighbours: an even tint inside an outline.)
		float c2 = c * c, w = max(2.0 * px, 0.0004);
		float line_ = w / (c2 + w);
		S = Power.x * 0.020 * (sqrt(c2 + w) - sqrt(max(c2 - w, 0.0))) / w + Rim.w * line_ * line_;
		S *= lerp(1.0, lerp(Line.x, Line.y, smoothstep(-0.5, 0.7, Lit.z / max(length(N.xyz), 0.0001))) * (0.78 + 0.22 * sin(turn * 18.8495559 + k.own * 50.0) + 0.16 * sin(turn * 43.9822972 + k.own * 90.0)), line_);   // the silhouette's line is not one weight (stage 8): heavy where the skin is turned to the lamp, nearly lost away from it, and uneven round the bell; the film inside the line is left as it was
	} else {
		// The under sheet is the inner bowl: the body of the animal. Not an even film with a drawing ruled on it (until the realism pass's stage 5:
		// face on, which most animals in a view are, it was a flat disc, a fan of ruled lines to the middle and four flat rings). It is thin and
		// clear over the crown and denser, paler, towards the margin, where the muscle and the canals are: unevenly, in soft patches of the animal's own.
		// Where it is the far wall, seen through the near one (its outside turned away, and the dome in the way: Veil.y), its drawing is dimmed to
		// Shade.z: side on, near and far canals crossed into a net.
		float edge_on = 1.0 / sqrt(c * c + 0.05), can = 0.0, zone = smoothstep(0.26, 0.90, r) * (1.0 - 0.55 * smoothstep(0.88, 0.995, r)), hp = k.die(k.own, 17.0);                    // the tissue's zone gives way in the last tenth, where the margin's line and the fringe stand
		float st, ct;                                                                                   // the milk (stage 8). In the sheet's flat coordinates, not round the axis: patches round the axis were a pinwheel at the crown
		sincos(t, st, ct);
		float ph = k.own * 40.0, hg = 1.0 - r * r * r * r * sqrt(r);                                       // the gel's thickness over this point, as jellies_place has it: thick over the crown, nothing at the margin
		float2 p = float2(ct, st) * r, pw = p + 0.16 * float2(sin(3.1 * p.y + ph), sin(2.7 * p.x + 1.3 * ph));
		float cloud = 0.30 * sin(4.3 * pw.x + 2.2 * pw.y + 2.0 * ph) + 0.30 * sin(4.9 * pw.y - 2.9 * pw.x + 3.0 * ph) + 0.20 * sin(9.1 * pw.x - 6.3 * pw.y + 5.0 * ph) + 0.20 * sin(7.0 * pw.x + 10.4 * pw.y + 7.0 * ph);   // clouds of two sizes on a bent grid, each animal its own; nothing finer than a sixth of the bell, so no pixel's smoothing is needed
		float milk = Milk.x * (0.22 + 0.78 * hg + 0.30 * exp(-r * r / 0.06)) * max(1.0 + Line.w * cloud, 0.15) * (1.0 - 0.85 * (Front < 0.0 ? 1.0 : 0.0) * saturate(Veil.y));   // a seen depth: denser in the middle, and next to none of it on the far wall of a bell seen from the side (that one was an opaque lampshade)
		float d = Power.y * 0.020 * (0.42 + 2.3 * zone * zone * (1.0 + 0.3 * sin(turn * 12.5663706 + k.own * 31.0 + 4.0 * r)));
		// Seen edge on, the dense zone was a broad band past the HDR knee along the far rim of a near animal (the engine's recording: the largest
		// patch over 300 nits 2,386 px at 4K, stage 3's 1,150). A body stays under the knee: what is seen of the bowl's own depth has a soft
		// ceiling at about what the even bowl reached edge on. What is drawn in it (canals, the margin, the gonads) is added after, and may pass.
		float seen_ = d * edge_on / Milk.w, s2_ = seen_ * seen_;                                            // the tissue's own ceiling edge on (0.30 until stage 8: the milk now stands where that was)
		d = d / sqrt(sqrt(1.0 + s2_ * s2_));
		float draw = lerp(1.0, Shade.z, (Front < 0.0 ? 1.0 : 0.0) * saturate(Veil.y) * smoothstep(0.0, 0.25, c));
		// Canals: 16 leave the stomach, and more start between them further out, each where it will: about 106 reach the margin (a real animal 105 to
		// 115). Four ranks, each halfway between the lines of the ranks before: at 1/16 turns, odd 1/32, odd 1/64, odd 1/128. A canal is not ruled:
		// it comes up out of the tissue slowly, faint and fine where it starts and plain only near the margin (in the owner's picture they are short
		// fine lines in the outer half of the bell and nothing crosses the middle), it wanders by a share of the gap to its neighbour, and its
		// weight changes along it.
		float wander = 0.6 + 0.8 * hp;
		for (int q = 0; q < 4; q++) {
			if (r > (q == 0 ? 0.299 : (q == 1 ? 0.464 : (q == 2 ? 0.50 : 0.60)))) {                       // only where a canal of this rank can have started: `from` below is never less
				float many = q < 2 ? 16.0 : (q == 2 ? 32.0 : 64.0), x = turn * many + (q == 0 ? 0.5 : 0.0), i = floor(x), id = i - many * floor(i / many) + q * 131.0;
				float h1 = k.die(id, k.own + 1.0), h2 = k.die(id, k.own + 2.0), h3 = k.die(id, k.own + 3.0);
				float from = q == 0 ? (frac(i * 0.25 + 0.125) < 0.25 ? 0.30 : 0.44) : (q == 1 ? 0.50 : (q == 2 ? 0.56 : 0.64)) + (q < 2 ? 0.07 : 0.24) * (h1 - 0.5);   // the four between the gonads leave the stomach itself
				float gap = 6.2831853 * max(r, 0.05) / many, up = smoothstep(from, from + 0.26 + 0.14 * h3, r);
				float at = 0.5 + 0.28 * (h2 - 0.5) + wander * 0.058 * sin(r * (9.0 + 8.0 * h3) + id);
				if (q >= 2) {                                                                                  // the two finest ranks fork (stage 8): each starts ON a line of a coarser rank beside it, leaves it over a tenth of the radius and runs on at its own place; where, and how fast, by the canal's own dice. Their starts are later for it (0.50 and 0.60 above)
					float sd = q == 2 ? (h2 < 0.5 ? 0.0 : 1.0) : (frac(i * 0.5) > 0.25 ? 1.0 : 0.0), bi = i + sd, hf = q == 2 ? 0.5 : 0.25;
					// the neighbour: boundary bi of this rank's cells is a line of rank 0 (its index whole) or of rank 1 (the 131 is its dice, as in the loop's own id)
					float in_ = floor(bi * hf), idn = in_ - 16.0 * floor(in_ * 0.0625) + (frac(bi * hf) > 0.25 ? 131.0 : 0.0);
					float h2n = k.die(idn, k.own + 2.0), h3n = k.die(idn, k.own + 3.0);
					float on = sd + (0.28 * (h2n - 0.5) + wander * 0.058 * sin(r * (9.0 + 8.0 * h3n) + idn)) * many * 0.0625;
					float join = q == 2 ? 0.51 + 0.20 * h3 : 0.61 + 0.25 * h1;
					at = lerp(on, at, smoothstep(join, join + 0.09 + 0.08 * h3, r));
					up = smoothstep(join - 0.01, join + 0.05, r);
				}
				float w = (0.0040 + 0.0035 * h3 + (q == 0 ? 0.002 : 0.0)) * (0.55 + 0.45 * up), dl = abs(x - i - at) * gap;
				float line_ = clamp(0.5 * (w + ft) - dl, 0.0, min(w, ft)) / max(ft, 0.00001);
				line_ = lerp(line_, w / gap, smoothstep(0.30, 0.70, ft / gap));                         // crowded into a pixel or two: their mean
				can += line_ * up * sqrt(up) * (0.45 + 0.8 * h1) * (q < 2 ? 1.0 : (q == 2 ? 0.75 : (h2 < 0.34 ? 0.0 : 0.6)));   // the later a canal starts the fainter it is; a third of the last rank never grows
			}
		}
		d += Power.z * 0.105 * can * draw;
		// the margin, where every canal ends in the ring canal: a line whose weight is the lobes' (full along a lobe, thin in the notch between
		// two, and no two lobes alike), a little beaded; and in each notch the small bright body that is the animal's sense organ there
		if (rim_) {
			float wr = 0.014, dr = abs(r - (e - 0.5 * wr - 0.003)), arc = (1.0 - lb.y) * 0.3927 * r, out_ = r - e + 0.016, wm = lerp(Line.x, Line.y, smoothstep(-0.9, 0.9, Lit.x));   // wm: the margin's line has the lamp's side too (stage 8)
			// (a line that fills a share of its pixel keeps that share of its light, not of its depth: on a far animal it was brighter than its body. look3-camera.md, 4b)
			float m0 = wm * 1.25 * Rim.z * 0.16 * draw * (0.45 + 0.55 * sqrt(lb.y)) * (1.0 + 0.3 * sin(turn * 18.8495559 + k.own * 40.0)) * (0.85 + 0.3 * k.bumps(turn * 96.0, k.own + 5.0, 96.0)) * edge_on;
			d += -0.8 * log(1.0 - clamp(0.5 * (wr + fr) - dr, 0.0, min(wr, fr)) / max(fr, 0.00001) * (1.0 - exp(-m0))) / edge_on;
			d += 0.55 * draw * exp(-(arc * arc + out_ * out_) / (0.00006 + fr * fr));
		}
		// the stomach in the middle, fuller in one that has eaten
		d += (0.06 + 0.10 * frac(hp * 61.7) * frac(hp * 17.9)) * exp(-r * r / 0.022);
		// Four gonads: bodies in the gel, not rings drawn on the sheet. Each is a tube round its own loop, nearly closed (a few open as horseshoes),
		// an egg, a kidney or a rounded triangle, its ends hooked in and thinner, its width changing along it, fuller in one animal and hardly there
		// in the next; it lies in its pouch, a soft cloud of the stomach's. It lies Gonad.y radii over this sheet, in the gel: what is drawn here
		// is what the sight meets at that height, so the gonads shift against canals and outline as the bell tilts (the shift of the
		// place for one radius of height is held to 0.08). Its edges are soft; the side of it turned
		// to the lamp is the brighter; and the tissue round it carries some of its light.
		// Nothing is carried from the vertex for this (a fourth carried value cost 2.4 ms of the P4000's frame until the realism pass's stage 9; since then it costs no run of the vertex, but all eight coordinate sets are in use: aq_jellies.py, moon()): the
		// sheet's own outward direction here is read from how UV0.x and the place change from pixel to pixel, laid into the sheet by its normal,
		// and the lamp's way along the sheet from how Lit.x changes. (aquarium/handover/wip/jellies/look3-form.md, 4; look3-gel.md, 2.4.)
		if (r > 0.02 && r < 0.68) {
			float gxx = dot(dpx, dpx), gyy = dot(dpy, dpy), gxy = dot(dpx, dpy), det = gxx * gyy - gxy * gxy;
			float2 sh = float2(0.0, 0.0), l2 = sh;
			if (det > 0.000001 * gxx * gyy) {
				float3 gr = dpx * (drx * gyy - dry * gxy) + dpy * (dry * gxx - drx * gxy), gL = (dpx * (dlx * gyy - dly * gxy) + dpy * (dly * gxx - dlx * gxy)) * (Tell.w / det);
				gr = gr - n * dot(n, gr);
				float3 tu = gr * (1.0 / max(sqrt(dot(gr, gr)), 0.000000001)), tt = cross(tu, n), see = to * (1.0 / D);
				float sn = dot(see, n);
				float3 tv = (see - n * sn) * (Gonad.y / (sn < 0.0 ? min(sn, -0.15) : max(sn, 0.15)));
				sh = float2(dot(tv, tu) * 0.87, dot(tv, tt) * 1.05);
				sh = sh * min(1.0, 0.08 / max(sqrt(dot(sh, sh)), 0.0001));
				l2 = float2(dot(gL, tu), dot(gL, tt));
				l2 = l2 * min(1.0, 1.0 / max(sqrt(dot(l2, l2)), 0.0001));
			}
			float r2 = r + sh.x, t2 = t + sh.y / max(r, 0.1), four = floor(t2 * 0.63661977), a0 = t2 - four * 1.5707963 - 0.7853982;
			float h4 = k.die(four - 4.0 * floor(four * 0.25), k.own + 4.0), h5 = frac(h4 * 61.7), h6 = frac(h4 * 323.1), h7 = frac(h4 * 17.9);
			float a = a0 - 0.157 * (h6 - 0.5), ca = cos(a), sa = sin(a), gx = r2 * ca - 0.335 - 0.036 * (h4 - 0.5), gs = r2 * sa, gl = sqrt(gx * gx + gs * gs);
			if (gl < 0.31) {
				float full = 0.25 + 0.75 * frac(hp * 323.1), f = atan2(gs, gx), fe = 2.9915927 - 0.95 * h7 * sqrt(h7), fc = clamp(f, -fe, fe), left = fe - abs(fc);
				float p1 = h4 * 6.2831853, p2 = h5 * 6.2831853, cf = cos(fc), sf = sin(fc);
				float ra = 0.138 * (0.84 + 0.30 * h5) * (1.0 + 0.14 * cos(fc - p1) + 0.10 * cos(2.0 * fc + p2)) * (1.0 - 0.30 * exp(-left * left / 0.2025));
				float fp = (11.0 + 7.0 * h6) * fc + 3.0 * p1 + 2.4 * sin(2.3 * fc + p2) + 0.9 * sin(6.1 * fc + 3.0 * p1), bead = 0.5 + 0.5 * cos(fp) * (0.6 + 0.4 * sin(0.43 * fp + 4.0 * p2)), some = smoothstep(0.0, 0.5, left) * (0.35 + 0.65 * smoothstep(-0.5, 0.7, sin(1.7 * fc + 2.0 * p1) + 0.6 * sin(3.1 * fc + p2)));   // stage 8: the tube is beaded, a gathered frill seen through milk: beads of uneven size and spacing (fp, bead), strong on some stretches of the loop and hardly there on others (some)
				float rb = Gonad.x * (0.80 + 0.35 * full) * (0.85 + 0.30 * h6) * (0.80 + 0.24 * sin(3.0 * fc + p2)) * (0.55 + 0.45 * smoothstep(0.0, 0.40, left)) * (1.0 + some * (0.26 * bead - 0.13));
				ra += rb * (some * 0.20 * (bead - 0.5) + 0.14 * sin(0.37 * fp + p2));                            // and its middle line wanders with them
				float gaps = 0.45 + 0.55 * smoothstep(-0.75, 0.1, sin(2.1 * fc + 5.0 * p2) + 0.5 * sin(5.3 * fc + p1)), thin = gaps * (1.0 + some * (0.36 * bead - 0.18));   // stretches of the loop are thin (gaps): the even edge is broken. The glow and the hiding go by gaps alone: with the beads in them the loop grew rays
				float ox = gx - ra * cf, oy = gs - ra * sf, dc = sqrt(ox * ox + oy * oy), es = max(max(fr, ft), 0.36 * rb), x = min(dc / rb, 1.0);
				float tube = 1.0 - smoothstep(rb - 0.5 * es, rb + 0.5 * es, dc), seen = (1.0 - smoothstep(0.66, 0.785, abs(a0))) * (1.0 - smoothstep(0.26, 0.31, gl)) * 1.09 / sqrt(c * c + 0.60);
				// A solid soft roll, not a ring with an outline: most of it through its middle, less towards its two flanks. Along it, on the side
				// of its round back that is turned to the lamp, runs a pale ridge (the lit top of a roll), which wanders from the outer flank to the
				// inner one round the loop and breaks a little along it.
				float across = clamp((gl - ra) / rb, -1.0, 1.0), lamp_ = ((l2.x * ca - l2.y * sa) * gx + (l2.x * sa + l2.y * ca) * gs) / max(gl, 0.001), off = across - 0.45 * lamp_;
				O = Power.w * (0.36 + 1.08 * full) * tube * (1.0 - 0.45 * x * x) * seen * thin;
				float o2_ = O * O * 2.7777778;                                                                  // a soft ceiling of 0.6 on the gonad's seen depth: where it is foreshortened it was a dense orange bar, and first over the HDR rule's knee
				O = O / sqrt(sqrt(1.0 + o2_ * o2_));
				ridge = 0.6 * (0.40 + 0.55 * full) * tube * exp(-off * off * 8.0) * (0.72 + 0.28 * sin(7.0 * fc + p1)) * seen * thin;
				d += (0.040 + 0.060 * full) * (1.0 - smoothstep(0.7 * ra, 1.5 * ra + 0.02, gl)) * seen;                    // the pouch it lies in
				og = 1.0 + 0.45 * across * lamp_;
				gw = Gonad.w * exp(-max(gl - ra - rb, 0.0) / 0.044 - max(ra - rb - gl, 0.0) / 0.044) * seen * 1.17 * gaps;
				hid = 0.45 * tube * gaps;                                                                  // a body: the sheet it lies on shines through it only in part (0.85 until stage 8: a paler, clearer tube). The milk is not hidden: the gonads are then lighter than the bell round them, as in the owner's picture; with the milk hidden they were duller than it
			}
		}
		S = d * edge_on + milk;
		MK = milk;                                                                                      // kept apart: the milk pays out less light (Milk.y), is not the dense sheet that takes more of the lamp (Shade.w) and carries none of the gonads' glow
		ridge *= edge_on;
	}
	S *= body;
	MK *= body;
	O *= body;
	ridge *= body;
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
	// A second lip (stage 6; UV1.y from 4: jellies_move, arm()): a sheer gathered sheet with a hem of its own and no dense middle; q runs from its
	// root on the blade, where it comes up out of nothing, to its hem. On a small animal it fades out before the mesh that has none takes over.
	float lay = floor((UV1.y + 0.5) * 0.25), two = lay > 0.5 ? 1.0 : 0.0, arm_ = floor(UV1.y - 4.0 * lay + 0.5), fw = Fold.w * (1.0 - 0.22 * two);
	float s = UV0.x, y = two > 0.5 ? 0.0 : UV0.y * 2.0 - 1.0, q = two > 0.5 ? UV0.y : abs(y), sgn = two > 0.5 ? (lay > 1.5 ? 1.0 : -1.0) : (y < 0.0 ? -1.0 : 1.0);
	float fq = (2.0 - two) * fy + 0.03 * soft_, px = 2.0 * D * Px / Tell.w, lip = two > 0.5 ? 0.45 + 0.55 * q : saturate((q - 0.60) / 0.40);
	float id = arm_ * 7.0 + k.own, sd = sgn * 5.0 + id * 3.7 + 2.3 * two, many = fw * 3.1, v1 = 35.814156, v2 = 60.946897;   // 2 pi x 5.7, 9.7
	float ha = k.die(k.own, 21.0), lush = 1.0 + Own.z * (0.55 * frac(ha * 61.7) - 0.30);                                 // jellies_move, open(): how fully this animal's arms are gathered
	// On the flat of the blade (lip 0) there is no crimp: its height om is 0 there, and so are the tilt, the scallop of the hem and the crowding,
	// exactly. So the crimp is only worked out in the lips.
	float th = 0.0, om = 0.0, j0 = 1.0, keep = 1.0, tilt = 0.0;
	if (lip > 0.0) {
		th = 6.2831853 * many * (s - 0.30 / v1 * cos(v1 * s + sd) - 0.16 / v2 * cos(v2 * s + 2.0 * sd)) + 5.0 * sd;
		om = min(1.25 * Fold.z * lush * smoothstep(0.06, 0.30, s) * (0.45 + 0.95 * smoothstep(0.22, 0.78, k.bumps(s * 8.5 + sd, 7.0, 4096.0))) * pow(lip, 2.6), 1.5);
		float o2 = om * om, j1 = om * (0.5 - o2 * (0.0625 - o2 * 0.002604167));
		j0 = 1.0 - o2 * (0.25 - o2 * (0.015625 - o2 * 0.000434028));
		keep = 1.0 - smoothstep(0.7, 2.2, fx * 6.2831853 * many);
		tilt = 2.0 * j1 / j0 * sin(th) * keep;
		float gone = 1.0 - saturate((UV1.x - 3.0) * 1000.0 / fw * 0.25 - 1.0);   // the share of the middle ruffle that this level's mesh cannot bend (jellies_place bends the rest): drawn here as the same waves' tilt, so a far animal keeps its hem's light and dark and nothing pops at the switch
		if (gone > 0.0) {
			float sm = sgn * 4.0 + id * 2.7 + 9.1 * two, u1 = 25.132741, u2 = 46.495571;   // as JELLY::arm has its second size: 2 pi x 4, 7.4
			float t2 = 6.2831853 * fw * (s - 0.38 / u1 * cos(u1 * s + sm) - 0.22 / u2 * cos(u2 * s + 2.0 * sm)) + 5.0 * sm;
			float w2 = min(1.05 * (1.0 + 0.2 * two) * Fold.z * lush * smoothstep(0.06, 0.30, s) * (0.20 + 1.30 * smoothstep(0.25, 0.75, k.bumps(s * 6.0 + sm, 6.0, 4096.0))), 1.9) * lip * lip, x2 = w2 * w2;
			tilt += gone * 2.0 * w2 * (0.5 - x2 * (0.0625 - x2 * 0.002604167)) / (1.0 - x2 * (0.25 - x2 * 0.015625)) * sin(t2) * (1.0 - smoothstep(0.7, 2.2, fx * 6.2831853 * fw));
		}
	}
	float tl = 1.0 / sqrt(1.0 + tilt * tilt);
	float nl = 1.0 / max(length(N.xyz), 0.0001), cv = (-dot(n, to) / D - tilt * Lit.x) * tl, cl = (Lit.z * nl - tilt * Lit.y) * tl;   // the crimped sheet's cosine to the eye and to the lamp
	float crowd = 1.0 + (1.0 - keep) * (1.0 / j0 - 1.0);                                           // too fine for the pixels: as much more sheet as the crimp takes up
	// the hem, scalloped by the crimp, its edge a pixel soft
	float e = 1.0 - 0.5 * fq - min(0.011 / max(Tell.z, 0.02), 0.09) * (0.5 - 0.5 * cos(th)) * min(om, 1.3) * smoothstep(0.55, 1.2, om) * keep, body = 1.0 - smoothstep(e - 0.5 * fq, e + 0.5 * fq, q);
	float wh = 0.05 + 0.05 * two, dh = abs(q - (e - 0.5 * wh)), hem = clamp(0.5 * (wh + fq) - dh, 0.0, min(wh, fq)) / max(fq, 0.00001);
	float flat_ = Arm.z * 0.024 * (two > 0.5 ? smoothstep(0.0, 0.15, q) : 1.0 + 1.0 * exp(-y * y / 0.02) + 0.8 * exp(-y * y / 0.2025)) * (1.0 - 0.55 * lip) * crowd;
	float roll = Arm.w * 0.11 * hem * smoothstep(0.06, 0.30, s) * (1.0 - 0.45 * two);              // none where the four are gathered at the mouth; a second lip's is lighter: two hems of one weight side by side were a net of lines
	float ends = body * smoothstep(0.0, 0.05, s) * (1.0 - 0.3 * s) * (1.0 - smoothstep(0.97, 1.0, s)) * min(1.0, 0.25 / max(fq, 0.001));   // the last: a sheet seen so edge on that a few pixels hold all its width
	if (two > 0.5) ends *= smoothstep(0.06, 0.18, s) * (1.0 - smoothstep(0.86, 0.95, s)) * (1.0 - smoothstep(0.018, 0.0286, px));   // a second lip: none at the mouth nor at the tip, and none on a bell under about 70 pixels across
	// One animal in five has lost the end of one arm: it stops at a ragged edge, healed and so a little denser there. (Drawing only: the world
	// still carries the whole arm, and the swimming is as it was.)
	if (frac(ha * 17.9) < 0.2 * Own.w && floor(frac(ha * 323.1) * 4.0) == arm_) {
		float cut = 0.35 + 0.45 * frac(ha * 141.3) + 0.05 * (k.bumps(y * 4.0 + 9.0, k.own + 2.0, 4096.0) - 0.5) + 0.012 * sin(23.0 * y + id);
		ends *= (1.0 - smoothstep(cut - max(2.0 * fx, 0.003), cut, s)) * (1.0 + 1.2 * smoothstep(cut - 0.035, cut - 0.005, s));
	}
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
	// Not a comb (the realism pass's stage 5): most hairs are short and a few long (the lengths are spread as logs are, and each animal lets its
	// fringe out more or less), and they hang in loose clumps of three to nine whose tips lean together, more in one animal and one clump than
	// the next. A hair seen here is found back to its root on the rim: the clump is as much narrower here as its hairs have leaned in.
	float al = UV0.x, turn = UV0.y, H = 0.0, hf = k.die(k.own, 37.0), let_ = 1.0 - Own.y * 0.40 * hf, pull = Own.y * (0.12 + 0.43 * frac(hf * 61.7)) * al * sqrt(sqrt(al));
	lit = 1.0;
	// Past the longest hair this animal lets out there is nothing (al >= let_); a lot adds nothing outside its clump (in_ 0); and a hair's own
	// length is only asked where the hair crosses the pixel.
	if (al < let_) for (int q = 0; q < 2; q++) {
		float many = 0.5 * Thread.y, C = floor(many / 6.0), y = turn * C + 0.5 * q, yw = y + 0.28 * sin(y * 37.699112 / C + k.own * 50.0 + q * 2.0), ci = floor(yw);
		float p = pull * (0.2 + 0.8 * k.die(ci - C * floor(ci / C) + q * 57.0, k.own + 41.0)), v0 = 0.5 + (yw - ci - 0.5) / (1.0 - p);
		float in_ = v0 > 0.0 && v0 < 1.0 ? 1.0 / (1.0 - p) : 0.0;
		if (in_ > 0.0) {
			float drift = (k.bumps(turn * 19.0 + q * 5.0, al * 1.7 + k.own + q * 3.0, 19.0) - 0.5) * al * (1.6 + 1.2 * q);
			float x = (ci + v0) * many / C + drift, i = floor(x), id = i - many * floor(i / many) + q * 211.0;
			float h2 = k.die(id, k.own + 7.0), h3 = k.die(id, k.own + 8.0);
			float w = 2.0 * Thread.x * many * 0.1591549 * (1.0 - 0.45 * al), f = (fy * many + 0.25 * soft_) * in_ + 0.000001, dl = abs(x - i - 0.5 - 0.5 * (h2 - 0.5) - 0.7 * (h3 - 0.5) * al * al);
			float hair = clamp(0.5 * (w + f) - dl, 0.0, min(w, f)) / f;
			if (hair > 0.0) {
				float h1 = k.die(id, k.own + 6.0), len = let_ * clamp(0.62 * pow(max(h1, 0.001) / max(1.0 - h1, 0.001), 0.20) * (h2 < 0.06 ? 1.9 : 1.0), 0.15, 1.0);
				hair = hair * (1.0 - smoothstep(len - 0.10, len, al)) * (0.55 + 0.9 * h3) * min(in_, 1.0);
			}
			float la = al / (0.62 * let_), l2 = la * la;
			H += lerp(hair, w * in_ * (al < let_ ? 1.0 / (1.0 + l2 * l2 * la) : 0.0), smoothstep(0.30, 0.75, f));
		}
	}
	// (seen edge on, a curtain that hangs plumb from the rim's end was a straight bright bar under it, as if the bell were cut there: the keeper, 2 Jan. A fringe is hairs, not a sheet: edge on they thin out)
	S = Thread.w * H * smoothstep(0.0, 0.03, al) * (1.0 - 0.5 * al) / sqrt(c * c + 0.30) * smoothstep(0.0, 0.5, c);   // (0.04 until stage 8: on a bell seen face on the foreshortened hairs were a bright, even picket)
} else {
	float v = (part == 4 ? UV0.x : UV0.y) * 2.0 - 1.0;                                             // a ribbon turned to the eye: the margin's line, or a thread
	lit = 1.0;
	S = Tell.w * max(1.0 - 4.0 * v * v, 0.0) * (part == 4 ? lerp(Line.x, Line.y, smoothstep(-0.9, 0.9, Lit.x)) : 1.0);   // the margin's ribbon: the lamp's side, as the line in the sheet
}
// The light that reaches this animal here: the lamp, the water between and the day's boost (Tell.x: jellies_place), the scene's fade, and how bright it all is.
// The tissue takes the bell's shade (Veil.x: jellies_place); the gel keeps the animal's middle light. And a dense sheet is milky: the light it scatters
// lights it again (Shade.w; look3-gel.md, 2.4, fitted there by eye to a marched volume).
float E = Tell.x * Glow * Depth.w, tis = lit * Veil.x * (1.0 + Shade.w * (1.0 - exp(-1.9 * (S - MK + O))));
// The gonads glow by themselves under the lamp. Their light has a ceiling of its own (Gonad.z): without it those of a well-lit animal passed the
// camera's shoulder, first in their red, and were cream patches and the largest things over the HDR knee; and it falls more slowly than the
// body's as the animal dims (a power of 0.75), for a dim orange on a dim blue body is brown on any screen.
float warm = 0.0;
if (O + gw > 0.0) {
	float gl_ = pow(max(E * tis * og / Gonad.z, 0.000001), 0.75);
	warm = ((1.0 - Line.z) * O + (S - MK) * gw) * Gonad.z * gl_ / sqrt(sqrt(1.0 + gl_ * gl_ * gl_ * gl_));
}
return float3((GL + ((S - MK) * (1.0 - hid) + Milk.y * MK + ridge + Line.z * O) * tis) * E, Film.w * G + S + O + ridge, warm);
