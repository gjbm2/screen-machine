// The mirrors of a tank, one see-through material on instanced planes that paints what the mirror shows: it follows the thrown-back line
// of sight through the picture already drawn (the scene's colour and depth, as they are before anything see-through) to the first thing it
// meets, and takes that thing's colour. Kind, an instance's number:
//   0 a glass end from inside: a full mirror for every eye in the room (total reflection), flat
//   1 the underside of the water's surface: a full mirror too, leaning with the ripples
//   2 the water's surface from above (the terrarium's pool): a mirror by Fresnel's rule, the rest is seen through; leaning with ripples and rings
// The squash under the waterline needs no thought for kind 0 (a mirror across the tank commutes with it); for kind 1 the line of sight is
// unsquashed, thrown back off the true surface, and squashed again.
// Inputs: WP, Cam, N, Kind, Here (the scene's colour at this pixel), Time, Level, and the shell's.
float3 d = normalize(WP - Cam);
float3 n = normalize(N);
if (dot(n, d) > 0.0) n = -n;                                             // the side the eye is on
float3 r;
if (Kind < 0.5) {
	r = reflect(d, n);
} else {
	float squash = Kind < 1.5 ? @TS_K@ : 1.0;
	float3 q = ts.drawn(WP);
	float y;
	float2 g = ts.slope(float2(q.x, q.z * squash), y);
	float3 dt = normalize(ts.dir(d) * float3(1.0, 1.0, squash));
	float3 nt = normalize(float3(-g.x, 1.0, -g.y)) * (dt.y > 0.0 ? -1.0 : 1.0);
	float3 rt = reflect(dt, nt);
	rt.y = dt.y > 0.0 ? -abs(rt.y) : abs(rt.y);                          // thrown back to the side it came from, however the water leans
	r = normalize(ts.undir(rt * float3(1.0, 1.0, 1.0 / squash)));
}
// along the thrown-back line, in the picture: the first place where the scene is nearer than the line
float reach = 100.0 * (ts.Box.z + 0.25 * ts.Box.x), before = 0.0, found = 0.0, gone = 0.0;
float2 at = 0, last = 0;
float4 lim = ResolvedView.BufferBilinearUVMinMax;
for (int i = 1; i <= 16; i++) {
	float t = reach * pow(i / 16.0, 1.6);
	float4 c = mul(float4(WP + r * t - Cam + ResolvedView.TranslatedWorldCameraOrigin, 1.0), ResolvedView.TranslatedWorldToClip);
	if (c.w <= 1.0) break;
	float2 uv = c.xy / c.w * ResolvedView.ScreenPositionScaleBias.xy + ResolvedView.ScreenPositionScaleBias.wz;
	if (uv.x < lim.x || uv.y < lim.y || uv.x > lim.z || uv.y > lim.w) break;
	last = uv;
	gone = t;
	float behind = c.w - CalcSceneDepth(uv);
	if (behind > 0.0 && behind < 12.0 + 0.5 * (t - before)) {
		float lo = before, hi = t;                                       // closer, by halves
		for (int k = 0; k < 4; k++) {
			float mid = 0.5 * (lo + hi);
			float4 cm = mul(float4(WP + r * mid - Cam + ResolvedView.TranslatedWorldCameraOrigin, 1.0), ResolvedView.TranslatedWorldToClip);
			float2 um = cm.xy / cm.w * ResolvedView.ScreenPositionScaleBias.xy + ResolvedView.ScreenPositionScaleBias.wz;
			if (cm.w - CalcSceneDepth(um) > 0.0) { hi = mid; at = um; } else lo = mid;
		}
		if (dot(at, at) == 0.0) at = uv;
		gone = hi;
		found = 1.0;
		break;
	}
	before = t;
}
// what the line never met in the picture is taken from where it left it: the back wall's colour, mostly
float3 seen = DecodeSceneColorForMaterialNode(found > 0.5 ? at : last);
if (dot(last, last) == 0.0) seen = Here.rgb;
if (Kind < 1.5) return seen * exp(-ts.Wet.rgb * (gone * 0.01 * @TS_K@));   // under water: the thrown-back stretch is water too
float cs = saturate(dot(-d, n));
float back = 0.02 + 0.98 * pow(1.0 - cs, 5.0);                            // Fresnel, for water seen from the air
return lerp(Here.rgb * exp(-ts.Wet.rgb * 0.25), seen, back);
