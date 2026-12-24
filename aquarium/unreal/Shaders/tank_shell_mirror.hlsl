// The mirrors of a tank, one see-through material on instanced planes that paints what the mirror shows: it follows the thrown-back line
// of sight through the picture already drawn (the scene's colour and depth, as they are before anything see-through) to the first thing it
// meets, and takes that thing's colour. Kind, an instance's number:
//   0 an end pane from inside: a full mirror for every eye in the room (total reflection), flat; it gives back a little less than it gets
//   1 the underside of the water's surface: a full mirror too, leaning with the ripples
//   2 the water's surface from above (the terrarium's pool): a mirror by Fresnel's rule, the rest is seen through; leaning with ripples and rings
// Where the line meets another of the tank's mirrors on its way it is thrown back there too: the corner, where the surface shows a mirrored end.
// The line is followed in the shell's frame as drawn (squashed under the water); only at the surface is it unsquashed, thrown back off the
// leaning water and squashed again. A flat mirror across the tank needs no such thought.
// Inputs: WP, Cam, Kind, Here (the scene's colour at this pixel), Time, Level, and the shell's.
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
	float2 screen(TANKSHELL ts, float3 p, float3 Cam, out float w) {           // where a point as drawn is in the picture, and how deep
		float4 c = mul(float4(ts.undrawn(p) - Cam + ResolvedView.TranslatedWorldCameraOrigin, 1.0), ResolvedView.TranslatedWorldToClip);
		w = c.w;
		return c.xy / max(c.w, 1e-3) * ResolvedView.ScreenPositionScaleBias.xy + ResolvedView.ScreenPositionScaleBias.wz;
	}
};
BOUNCE bounce;
float3 q = ts.drawn(WP), d = ts.dir(normalize(WP - Cam)), r = d;
float k = Kind < 1.5 ? @TS_K@ : 1.0, half_w = 0.5 * ts.Box.x;
float3 share = 1.0;
if (Kind < 0.5) { r.x = -r.x; share = float3(@TS_END@); } else { r = bounce.off(ts, q, d, k); }
float reach = ts.Box.z / k + 0.25 * ts.Box.x, gone = 0.0, found = 0.0;       // m, along the line as drawn
float2 at = 0, last = 0;
float4 lim = ResolvedView.BufferBilinearUVMinMax;
float3 p = q + r * 0.0005;
if (Kind < 0.5) p.x = clamp(p.x, -half_w + 0.0002, half_w - 0.0002);
for (int i = 1; i <= 18; i++) {
	float ds = reach * (pow(i / 18.0, 1.5) - pow((i - 1) / 18.0, 1.5));
	float3 n = p + r * ds;
	if (Kind < 0.5 && r.y > 0.0 && n.y > ts.Box.w) {                          // from an end pane up to the surface
		p += r * ((ts.Box.w - p.y) / r.y);
		r = bounce.off(ts, p, r, k);
		n = p + r * ds;
	}
	if (Kind > 0.5 && ((n.x > half_w && ts.Ends.y > 0.5) || (n.x < -half_w && ts.Ends.x > 0.5)) && Kind < 1.5) {      // from the surface to an end pane
		p += r * max(((r.x > 0.0 ? half_w : -half_w) - p.x) / r.x, 0.0);
		r.x = -r.x;
		share *= float3(@TS_END@);
		n = p + r * ds;
	}
	float w;
	float2 uv = bounce.screen(ts, n, Cam, w);
	if (w <= 1.0 || uv.x < lim.x || uv.y < lim.y || uv.x > lim.z || uv.y > lim.w) break;
	last = uv;
	float behind = w - CalcSceneDepth(uv);
	if (behind > 0.0 && behind < 8.0 + 60.0 * ds) {
		float lo = 0.0, hi = ds;                                             // closer, by halves
		at = uv;
		for (int m = 0; m < 4; m++) {
			float mid = 0.5 * (lo + hi);
			float2 um = bounce.screen(ts, p + r * mid, Cam, w);
			if (w - CalcSceneDepth(um) > 0.0) { hi = mid; at = um; } else lo = mid;
		}
		gone += hi;
		found = 1.0;
		break;
	}
	gone += ds;
	p = n;
}
// what the line never met in the picture is taken from where it left it: the back wall's colour, mostly
float3 seen = DecodeSceneColorForMaterialNode(found > 0.5 ? at : last);
if (dot(last, last) == 0.0) seen = Here.rgb;
if (Kind < 1.5) return seen * share * exp(-ts.Wet.rgb * (gone * @TS_K@));     // under water: the thrown-back stretch is water too
float y;
float2 g = ts.slope(q.xz, y);
float cs = saturate(abs(dot(d, normalize(float3(-g.x, 1.0, -g.y)))));
float back = 0.02 + 0.98 * pow(1.0 - cs, 5.0);                               // Fresnel, for water seen from the air
return lerp(Here.rgb * exp(-ts.Wet.rgb * 0.25), seen, back);
