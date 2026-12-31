// What the water throws into the line of sight: a little light from everywhere, and the lamps' own where they shine, which is what makes the
// shafts under spots. One sheet just inside the front glass that adds to what is behind it. The line goes on to the back wall, or to the
// thing it meets; at an end pane's mirror it goes on into the mirrored tank, so its place is folded back; at the surface from below it is thrown back
// off the leaning water, which breaks the shafts in the mirror into dashes.
// The ripples gather and spread each spot's light, so its shaft is made of soft rays that wander: taken once for each lamp, where the line passes under it.
// Inputs: WP, Cam, Fwd, Depth (the scene's), Own (this pixel's own depth), Dither (0..1, a pixel's own), Px (a pixel, as a share of the picture's width), Time, Level, and the shell's.
float3 u = normalize(WP - Cam), q = ts.drawn(WP), v = ts.dir(u);
q.z = min(q.z, -1e-4);
float far = min(max(Depth - Own, 0.0) * 0.01 / max(dot(u, Fwd), 0.2), (ts.Box.z / @TS_K@ + q.z) / max(-v.z, 0.05));
if (v.y < 0.0) far = min(far, q.y / -v.y);
float true_ = length(float3(v.x, v.y, v.z * @TS_K@)), ds = far / 6.0;
float half_w = 0.5 * ts.Box.x;
float3 sum = 0, c = 0, off = 0;
float turn = v.y > 1e-4 ? (ts.Box.w - q.y) / v.y : 1e9;                       // where it comes to the surface
if (turn < far) {
	c = q + v * turn;
	float y;
	float cover = 1.5 * Px * ts.Box.x;
	float2 g = ts.slope(float2(c.x, c.z * @TS_K@), y, float2(cover, cover * @TS_K@ * clamp(-v.z / max(v.y, 1e-3), 1.0, 12.0)));
	off = reflect(v * float3(1.0, 1.0, @TS_K@), normalize(float3(-g.x, 1.0, -g.y)));
	off = float3(off.x, -max(abs(off.y), 1e-3), off.z / @TS_K@);
}
float4 net = 1.0;
for (int j = 0; j < 4; j++) {
	if (ts.L[j].w <= 0.0 || ts.S[j].w < 0.5) continue;
	float s = clamp((ts.L[j].z / @TS_K@ - q.z) / min(v.z, -0.05), 0.0, min(far, turn));
	float3 p = q + v * s;
	p = float3(clamp(p.x, -half_w, half_w), p.y, p.z * @TS_K@);
	net[j] = lerp(1.0, ts.caustic(j, p, 0.075), 0.7);
}
for (int i = 0; i < 6; i++) {
	float s = ds * (i + Dither);
	float3 p = s < turn ? q + v * s : c + off * (s - turn);
	if (p.x > half_w) p.x = 2.0 * half_w - p.x;
	if (p.x < -half_w) p.x = -2.0 * half_w - p.x;
	p.z = clamp(p.z, -ts.Box.z / @TS_K@, 0.0);
	p.z *= @TS_K@;
	sum += (@TS_GLOW@ * ts.Ends.w + ts.passing(p, net)) * exp(-ts.Wet.rgb * (ds * true_ * (i + 0.5)));
}
return ts.Veil.rgb * sum * (ds * true_ * Level);
