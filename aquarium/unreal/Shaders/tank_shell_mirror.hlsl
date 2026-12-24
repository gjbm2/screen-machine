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
// Inputs: WP, Cam, Kind, Here (the scene's colour at this pixel), Dither (0..1, a pixel's own), Time, Level, and the shell's.
struct BOUNCE {
	// d, a direction as drawn, thrown back off the water at p (as drawn), whose surface leans; k: the squash there
	float3 off(TANKSHELL ts, float3 p, float3 d, float k) {
		float y;
		float2 g = ts.slope(float2(p.x, p.z * k), y);
		float3 t = normalize(d * float3(1.0, 1.0, k));
		float side = t.y > 0.0 ? -1.0 : 1.0;
		float3 r = reflect(t, normalize(float3(-g.x, 1.0, -g.y)) * side);
		r.y = side * max(abs(r.y), 1e-3);                                      // back to the side it came from, however the water leans
		return normalize(r * float3(1.0, 1.0, 1.0 / k));
	}
	// what a line of sight d (as drawn) sees through the water at p, over it: rgb, and how much of the picture there that is
	float4 window(TANKSHELL ts, float3 p, float3 d, float k, float Level) {
		float y;
		float2 g = ts.slope(float2(p.x, p.z * k), y);
		float3 t = normalize(d * float3(1.0, 1.0, k)), n = normalize(float3(-g.x, 1.0, -g.y));
		float c = dot(t, n), s2 = 1.776889 * (1.0 - c * c);
		if (c <= 0.0 || s2 >= 1.0) return 0;
		float3 o = 1.333 * t + (sqrt(1.0 - s2) - 1.333 * c) * n;                 // the line as it goes on in the air
		float3 lit = 0.05 * ts.Mist.w * Level;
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
if (full && Kind > 0.5) {
	// the plane lies under the deepest trough; the water is met a little further on, at the first crest that stands in the way. A line that comes to
	// the back wall first sees the wall: the surface's far edge is as wavy as the water
	float to = min((ts.Box.w + @TS_DIP@ - q.y) / max(d.y, 1e-3), (q.z + ts.Box.z / k) / max(-d.z, 1e-3)), a = 0.0, b = 0.0;
	bool met = false;
	for (int s = 1; s <= 8 && !met; s++) {
		b = to * (s - 0.5 * Dither) / 8.0;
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
float back_z = ts.Box.z / k, far;                                           // where this line comes to the back wall, if nothing is in its way
float3 end = p + r * ((-back_z - p.z) / min(r.z, -1e-3));
end = float3(clamp(end.x, -half_w + 0.03, half_w - 0.03), clamp(end.y, 0.02, Kind < 1.5 ? ts.Box.w - 0.004 : 9.0), -back_z);
float2 at = 0, clear = bounce.screen(ts, end, Cam, far), before = clear;     // `clear`: where the line last ran in front of everything, a step before it went behind
for (int j = 0; j < 4 && CalcSceneDepth(clear) < far - 3.0; j++) {            // something stands before that place: the wall beside it will do
	end.x -= 0.07 * sign(end.x);
	clear = bounce.screen(ts, end, Cam, far);
	before = clear;
}
float edge = -1.0, z0 = 0.0, go = 0.0;                                      // `edge`: how deep the outline is of the thing that the line now runs behind
bool found = false;
for (int i = 1; i <= 36 && !found; i++) {
	float to = reach * pow((i - 0.9 * Dither) / 36.0, 1.25), ds = to - go;     // each pixel's steps fall elsewhere: no bands
	go = to;
	float3 n = p + r * ds;
	if (Kind < 0.5 && r.y > 0.0 && n.y > top) {                          // from an end pane up to the surface
		p += r * ((top - p.y) / r.y);
		r = bounce.off(ts, p, r, k);
		n = p + r * ds;
	}
	if (Kind > 0.5 && ((n.x > half_w && ts.Ends.y > 0.5) || (n.x < -half_w && ts.Ends.x > 0.5)) && Kind < 1.5) {      // from the surface to an end pane
		p += r * max(((r.x > 0.0 ? half_w : -half_w) - p.x) / r.x, 0.0);
		r.x = -r.x;
		share *= float3(@TS_END@);
		n = p + r * ds;
	}
	bool last = n.z < -back_z - 0.004;                                        // past the back wall: this step ends just behind it, and is the last
	if (last) { ds = max((-back_z - 0.004 - p.z) / min(r.z, -1e-4), 0.0); n = p + r * ds; }
	float2 uv = bounce.screen(ts, n, Cam, w);
	if (w <= 1.0 || uv.x < lim.x || uv.y < lim.y || uv.x > lim.z || uv.y > lim.w) break;
	float z = CalcSceneDepth(uv);
	if (w <= z) { edge = -1.0; if (z < far + 3.0) { clear = before; before = uv; } }
	else {
		float lo = 0.0, hi = ds, mid;
		float2 um;
		if (edge < 0.0) {                                                      // it came behind something in this step: through its front, or past its outline?
			float zm = z, wm = w, zh;
			at = uv;
			for (int m = 0; m < 6; m++) {
				mid = 0.5 * (lo + hi);
				um = bounce.screen(ts, p + r * mid, Cam, w);
				zh = CalcSceneDepth(um);
				if (w > zh) { hi = mid; at = um; zm = zh; wm = w; } else lo = mid;
			}
			if (wm - zm < 0.8) { found = true; gone += hi; }                     // through its front: that is the thing the mirror shows
			edge = zm;
			lo = hi;
			hi = ds;
		} else if (abs(z - z0) > 6.0) edge = z;                                // now behind another thing
		if (!found) {
			// what is behind a thing's front is not in the picture. It is taken to be as deep behind its outline as its front stands before it, so a
			// stone or a fish is round, and what is flat is a card; a line that misses that runs on behind it. It wears its front's colours there
			um = bounce.screen(ts, n, Cam, w);
			if (w - z < 0.8 + 1.4 * max(edge - z, 0.0)) {
				at = um;
				for (int m = 0; m < 4; m++) {
					mid = 0.5 * (lo + hi);
					um = bounce.screen(ts, p + r * mid, Cam, w);
					float zh = CalcSceneDepth(um);
					if (w > zh && w - zh < 0.8 + 1.4 * max(edge - zh, 0.0)) { hi = mid; at = um; } else lo = mid;
				}
				found = true;
				gone += hi;
			}
		}
		z0 = z;
	}
	if (!found) gone += ds;
	p = n;
	if (last) break;
}
// what the line never met is taken from where it last ran clear: the wall behind, mostly
float2 size = (ResolvedView.ViewSizeAndInvSize.xy - 1.0) / (lim.zw - lim.xy), from = found ? at : clear;   // at a pixel's middle, or the thing next to it bleeds in along its outline
float3 seen = DecodeSceneColorForMaterialNode((floor(from * size) + 0.5) / size);
seen *= Kind < 1.5 ? share * exp(-ts.Wet.rgb * (gone * @TS_K@)) : 1.0;        // under water: the thrown-back stretch is water too
if (Kind < 0.5) return seen;
if (Kind < 1.5) { float4 over = bounce.window(ts, q, d, k, Level); return lerp(seen, over.rgb, over.w); }
float y;
float2 g = ts.slope(q.xz, y);
float cs = saturate(abs(dot(d, normalize(float3(-g.x, 1.0, -g.y)))));
float back = 0.02 + 0.98 * pow(1.0 - cs, 5.0);                               // Fresnel, for water seen from the air
return lerp(Here.rgb * exp(-ts.Wet.rgb * 0.25), seen, back);
