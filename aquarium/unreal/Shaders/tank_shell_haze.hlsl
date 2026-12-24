// What the water throws into the line of sight: a little light from everywhere, and the lamps' own where they shine, which is what makes the
// shafts under spots. One sheet just inside the front glass that adds to what is behind it. The line goes on to the back wall, or to the
// thing it meets; at a mirror (an end pane, the surface from below) it goes on into the mirrored tank, so its place is folded back.
// Inputs: WP, Cam, Fwd, Depth (the scene's), Own (this pixel's own depth), Dither (0..1, a pixel's own), Time, Level, and the shell's.
float3 u = normalize(WP - Cam), q = ts.drawn(WP), v = ts.dir(u);
q.z = min(q.z, -1e-4);
float far = min(max(Depth - Own, 0.0) * 0.01 / max(dot(u, Fwd), 0.2), (ts.Box.z / @TS_K@ + q.z) / max(-v.z, 0.05));
if (v.y < 0.0) far = min(far, q.y / -v.y);
float true_ = length(float3(v.x, v.y, v.z * @TS_K@)), ds = far / 6.0;
float half_w = 0.5 * ts.Box.x;
float3 sum = 0;
for (int i = 0; i < 6; i++) {
	float3 p = q + v * (ds * (i + Dither));
	if (p.x > half_w) p.x = 2.0 * half_w - p.x;
	if (p.x < -half_w) p.x = -2.0 * half_w - p.x;
	if (p.y > ts.Box.w) p.y = 2.0 * ts.Box.w - p.y;
	p.z *= @TS_K@;
	sum += (@TS_GLOW@ * ts.Ends.w + ts.passing(p)) * exp(-ts.Wet.rgb * (ds * true_ * (i + 0.5)));
}
return ts.Veil.rgb * sum * (ds * true_ * Level);
