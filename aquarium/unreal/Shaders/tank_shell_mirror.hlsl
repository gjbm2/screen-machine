// The mirrors of a tank, one see-through material on instanced planes that paints what the mirror shows: it follows the thrown-back line
// of sight through the picture already drawn (the scene's colour and depth, as they are before anything see-through) to the first thing it
// meets, and takes that thing's colour. Kind, an instance's number:
//   0 an end pane from inside: a full mirror for every eye in the room (total reflection), flat; it gives back a little less than it gets
//   1 the underside of the water's surface: a full mirror too, leaning with the ripples. Where a ripple stands so steep that the line meets it within
//     48.6 degrees of square, it is a window for that moment: a lamp overhead flashes through it, or the dark room over the tank shows
//   2 the water's surface from above (the terrarium's pool): a mirror by Fresnel's rule, the rest is seen through; leaning with ripples and rings
// Where the line meets another of the tank's mirrors on its way it is thrown back there too: the corner, where the surface shows a mirrored end.
// The line is followed in the shell's frame as drawn (squashed under the water); only at the surface is it unsquashed, thrown back off the
// leaning water and squashed again. A flat mirror across the tank needs no such thought.
// Inputs: WP, Cam, Kind, Here (the scene's colour at this pixel), Dither (0..1, a pixel's own, new each frame: the flat mirrors stand still and the engine
// makes one picture of many frames), Steady (the same, never changing: moving water gets no such help, and would sparkle), Px (a pixel, as a share of the picture's
// width), Time, Level, and the shell's.
struct BOUNCE {
	// d, a direction as drawn, thrown back off the water at p (as drawn), whose surface leans; k: the squash there
	float2 B;                                                                    // how much of the water one pixel covers
	float3 off(TANKSHELL ts, float3 p, float3 d, float k) {
		float y;
		float2 g = ts.slope(float2(p.x, p.z * k), y, B);
		float3 t = normalize(d * float3(1.0, 1.0, k));
		float side = t.y > 0.0 ? -1.0 : 1.0;
		float3 r = reflect(t, normalize(float3(-g.x, 1.0, -g.y)) * side);
		r.y = side * max(abs(r.y), 1e-3);                                      // back to the side it came from, however the water leans
		return normalize(r * float3(1.0, 1.0, 1.0 / k));
	}
	// what a line of sight d (as drawn) sees through the water at p, over it: rgb, and how much of the picture there that is
	float4 window(TANKSHELL ts, float3 p, float3 d, float k, float Level) {
		float y;
		float2 g = ts.slope(float2(p.x, p.z * k), y, B);
		float3 t = normalize(d * float3(1.0, 1.0, k)), n = normalize(float3(-g.x, 1.0, -g.y));
		float c = dot(t, n), s2 = 1.776889 * (1.0 - c * c);
		if (c <= 0.0 || s2 >= 1.0) return 0;
		float3 o = 1.333 * t + (sqrt(1.0 - s2) - 1.333 * c) * n;                 // the line as it goes on in the air
		float3 lit = 0.20 * ts.Mist.w * Level;                                   // a lid's underside, lit by the lamps (at 0.05, a black room: a dark fleck in a bright mirror; 0.12 still grey blobs)
		if (o.y > 0.02) for (int j = 0; j < 4; j++) {
			if (ts.L[j].w <= 0.0) continue;
			float2 e = float2(p.x, p.z * k) + o.xz * (ts.L[j].y / o.y) - ts.L[j].xz;       // where it passes the lamp's height, from the lamp
			float2 out_by = max(abs(e) - 0.5 * ts.S[j].xy, 0.0);
			lit += ts.C[j].rgb * (Level * 3.0 * exp(-dot(out_by, out_by) / 0.0016));          // it, and the glare round it
		}
		return float4(lit, 1.0 - pow(1.0 - sqrt(1.0 - s2), 4.0));
	}
	float2 screen(TANKSHELL ts, float3 p, float3 Cam, out float w) {           // where a point as drawn is in the picture, and how deep
		float4 c = mul(float4(ts.undrawn(p) - Cam + ResolvedView.TranslatedWorldCameraOrigin, 1.0), ResolvedView.TranslatedWorldToClip);
		w = c.w;
		return c.xy / max(c.w, 1e-3) * ResolvedView.ScreenPositionScaleBias.xy + ResolvedView.ScreenPositionScaleBias.wz;
	}
};
BOUNCE bounce;
float3 q = ts.drawn(WP), d = ts.dir(normalize(WP - Cam)), r = d;
float k = Kind < 1.5 ? @TS_K@ : 1.0, half_w = 0.5 * ts.Box.x, top = ts.Box.w;
bool full = ts.Ends.z < 0.5 && Kind < 1.5;
float own = Kind < 0.5 ? Dither : Steady, eye_z = ts.drawn(Cam).z;
float cover = 1.5 * Px * ts.Box.x * (eye_z - q.z) / max(eye_z, 0.1);
bounce.B = float2(cover, cover * k * clamp(abs(d.z) / max(abs(d.y), 1e-3), 1.0, 12.0));
if (full && Kind > 0.5) {
	// the plane lies under the deepest trough; the water is met a little further on, at the first crest that stands in the way. A line that comes to
	// the back wall first sees the wall: the surface's far edge is as wavy as the water. The search goes 2 mm past the highest crest drawn (rise() stops
	// at DIP): at DIP itself a line under a crest that high was never "over" it, met nothing, and showed what is behind the surface, which over a
	// full tank's walls is nothing; dark blots in the mirror once the waves of 4 to 30 cm made such crests common (25 Dec, r7)
	float to = min((ts.Box.w + @TS_DIP@ + 0.002 - q.y) / max(d.y, 1e-3), (q.z + ts.Box.z / k) / max(-d.z, 1e-3)), a = 0.0, b = 0.0;
	bool met = false;
	for (int s = 1; s <= 8 && !met; s++) {
		b = to * (s - 0.5 * own) / 8.0;
		if (s == 8) b = to;
		float3 at_b = q + d * b;
		met = at_b.y > ts.Box.w + ts.rise(float2(at_b.x, at_b.z * k));
		if (!met) a = b;
	}
	if (!met) return Here.rgb;
	for (int s = 0; s < 4; s++) { float c = 0.5 * (a + b); float3 at_c = q + d * c; if (at_c.y > ts.Box.w + ts.rise(float2(at_c.x, at_c.z * k))) b = c; else a = c; }
	q += d * b;
	q.x = clamp(q.x, -half_w + 0.0002, half_w - 0.0002);
}
float3 share = 1.0;
if (Kind < 0.5) { r.x = -r.x; share = float3(@TS_END@); } else { r = bounce.off(ts, q, d, k); }
float reach = 1.15 * ts.Box.z / k + 0.25 * ts.Box.x, gone = 0.0;                    // m, along the line as drawn
if (full && Kind < 0.5) top += ts.rise(float2(sign(q.x) * (half_w - 0.05), -ts.Box.z));       // near enough: what shows is the far edge
float4 lim = ResolvedView.BufferBilinearUVMinMax;
float3 p = q + r * 0.0005;
if (Kind < 0.5) p.x = clamp(p.x, -half_w + 0.0002, half_w - 0.0002);
float w;
float back_z = ts.Box.z / k, was = 1e9;                                     // `was`: how deep the picture is where the line last was
float2 at = 0;
float3 since = p;                                                             // where this stretch of the line began
float thick = 1.1;                                                          // cm that a thing is taken to be deep at the least: more on a floor or a wall met aslant, where the picture's depth is coarse, than at an outline
float edge = -1.0, z0 = 0.0, go = 0.0;                                      // `edge`: how deep the outline is of the thing that the line now runs behind
bool found = false;
int steps = ts.Mark.z > 0.5 ? int(ts.Mark.z) : 56;                           // the enclosure's own count (Shell.steps); a record made before it: 56
[loop] for (int i = 1; i <= steps && !found; i++) {
	float to = reach * pow((i - 0.9 * own) / float(steps), 1.25), ds = to - go;     // each pixel's steps fall elsewhere: no bands
	go = to;
	float3 n = p + r * ds;
	if (Kind < 0.5 && r.y > 0.0 && n.y > top) {                          // from an end pane up to the surface
		p += r * ((top - p.y) / r.y);
		r = bounce.off(ts, p, r, k);
		since = p;
		n = p + r * ds;
	}
	if (Kind > 0.5 && ((n.x > half_w && ts.Ends.y > 0.5) || (n.x < -half_w && ts.Ends.x > 0.5)) && Kind < 1.5) {      // from the surface to an end pane
		p += r * max(((r.x > 0.0 ? half_w : -half_w) - p.x) / r.x, 0.0);
		r.x = -r.x;
		since = p;
		share *= float3(@TS_END@);
		n = p + r * ds;
	}
	bool last = n.z < -back_z - 0.004;                                        // past the back wall: this step ends just behind it, and is the last
	if (last) { ds = max((-back_z - 0.004 - p.z) / min(r.z, -1e-4), 0.0); n = p + r * ds; }
	float2 uv = bounce.screen(ts, n, Cam, w);
	if (w <= 1.0 || uv.x < lim.x || uv.y < lim.y || uv.x > lim.z || uv.y > lim.w) break;
	float z = CalcSceneDepth(uv);
	if (w <= z) edge = -1.0;
	else {
		float lo = 0.0, hi = ds, mid;
		float2 um;
		if (edge < 0.0) {                                                      // it came behind something in this step: through its front, or past its outline?
			float zm = z, wm = w, zf = was, zh;
			at = uv;
			for (int m = 0; m < 6; m++) {
				mid = 0.5 * (lo + hi);
				um = bounce.screen(ts, p + r * mid, Cam, w);
				zh = CalcSceneDepth(um);
				if (w > zh) { hi = mid; at = um; zm = zh; wm = w; } else { lo = mid; zf = zh; }
			}
			if (wm - zm < (zf - zm < 3.0 ? 0.8 : 0.05)) { found = true; gone += hi; }    // through its front: that is the thing the mirror shows (at an outline the picture's depth jumps)
			edge = zm;
			thick = zf - zm < 3.0 ? 1.1 : 0.6;
			lo = hi;
			hi = ds;
		} else if (abs(z - z0) > 6.0) { edge = z; thick = 0.6; }                                // now behind another thing
		if (!found) {
			// what is behind a thing's front is not in the picture. It is taken to be as deep behind its outline as its front stands before it, so a
			// stone or a fish is round, and what is flat is a card; a line that misses that runs on behind it. It wears its front's colours there
			um = bounce.screen(ts, n, Cam, w);
			if (w - z < thick + 1.4 * max(edge - z, 0.0)) {
				at = um;
				for (int m = 0; m < 4; m++) {
					mid = 0.5 * (lo + hi);
					um = bounce.screen(ts, p + r * mid, Cam, w);
					float zh = CalcSceneDepth(um);
					if (w > zh && w - zh < thick + 1.4 * max(edge - zh, 0.0)) { hi = mid; at = um; } else lo = mid;
				}
				found = true;
				gone += hi;
			}
		}
		z0 = z;
	}
	was = z;
	if (!found) gone += ds;
	p = n;
	if (last) break;
}
if (!found) {
	// what it never met is the bed or the back wall, whichever it comes to first; if something stands before that place, the same thing nearer the end, at the same
	// height: the wall is brighter higher up, and a thing's outline would show on it
	float rise_ = (ts.Bed.y - ts.Bed.x) / back_z, slide = 0.03 * (0.5 + own);
	float to_wall = (-back_z - since.z) / min(r.z, -1e-3), fall = r.y + rise_ * r.z;
	float to_bed = fall < -1e-4 ? max((ts.Bed.x - rise_ * since.z - since.y) / fall, 0.0) : 1e9;
	float3 end = since + r * min(to_wall, to_bed);
	end = float3(clamp(end.x, -half_w + 0.03, half_w - 0.03), clamp(end.y, 0.02, Kind < 1.5 ? ts.Box.w - 0.004 : 9.0), clamp(end.z, -back_z, -0.01));
	at = bounce.screen(ts, end, Cam, w);
	bool hidden = CalcSceneDepth(at) < w - 3.0, clear = !hidden;
	for (int j = 0; j < 10 && hidden; j++) {                                    // and one step further, off that thing's soft outline
		hidden = !clear;
		float side = end.x + slide * sign(end.x);
		if (abs(side) < half_w - 0.02) end.x = side;
		else if (to_bed < to_wall) { float nearer = min(end.z + 2.0 * slide, -0.02); end.y -= rise_ * (nearer - end.z); end.z = nearer; }      // no room there: along the bed to the glass
		else { end.x -= 2.0 * slide * sign(end.x); end.y = min(end.y + 2.0 * slide, Kind < 1.5 ? ts.Box.w - 0.004 : 9.0); }      // or up the wall and inwards
		float2 next = bounce.screen(ts, end, Cam, w);
		bool free = CalcSceneDepth(next) >= w - 3.0;
		if (free || !clear) at = next;                                        // the step further may meet the next thing: then the place before it stays
		clear = clear || free;
	}
}
// nothing of the tank lies further from the eye than its back wall: past that the plain scene is empty (over a full tank's walls, behind the top of the
// picture; beyond the end panes), and off the picture it is not there at all. A line that ends there takes the back wall instead, at its own x, just
// under the water. A net only: off the engine (tank_shell_mirror_check with that band empty) no line came here once the search above was mended
if (at.x < lim.x || at.y < lim.y || at.x > lim.z || at.y > lim.w || CalcSceneDepth(at) > 100.0 * (eye_z + back_z) + 40.0)
	at = bounce.screen(ts, float3(clamp(since.x, -half_w + 0.03, half_w - 0.03), min(since.y, ts.Box.w - 0.03), -back_z), Cam, w);
float2 size = (ResolvedView.ViewSizeAndInvSize.xy - 1.0) / (lim.zw - lim.xy);     // at a pixel's middle, or the thing next to it bleeds in along its outline
float3 seen = DecodeSceneColorForMaterialNode((floor(at * size) + 0.5) / size);
seen *= Kind < 1.5 ? share * exp(-ts.Wet.rgb * (gone * @TS_K@)) : 1.0;        // under water: the thrown-back stretch is water too
if (Kind < 0.5) return seen;
if (Kind < 1.5) { float4 over = bounce.window(ts, q, d, k, Level); return lerp(seen, over.rgb, over.w); }
float y;
float2 g = ts.slope(q.xz, y, bounce.B);
float cs = saturate(abs(dot(d, normalize(float3(-g.x, 1.0, -g.y)))));
float back = 0.02 + 0.98 * pow(1.0 - cs, 5.0);                               // Fresnel, for water seen from the air
return lerp(Here.rgb * exp(-ts.Wet.rgb * 0.25), seen, back);
