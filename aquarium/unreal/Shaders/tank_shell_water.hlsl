// The water's colour, one sheet just inside the front glass that multiplies what is behind it: every thing in the tank, the view's own too,
// loses what its stretch of this water takes (Wet, for each metre). The stretch is the true one: the drawn one, unsquashed, and no longer
// than the tank (the line of sight leaves the water at a wall, the floor or the surface).
// Inputs: WP, Cam, Fwd, Depth (the scene's), Own (this pixel's own depth), and the shell's.
float3 q = ts.drawn(WP), v = ts.dir(normalize(WP - Cam));
float far = max(Depth - Own, 0.0) * 0.01 / max(dot(normalize(WP - Cam), Fwd), 0.2);
float half_w = 0.5 * ts.Box.x, back = ts.Box.z / @TS_K@;
float out_x = v.x > 0.0 ? (half_w - q.x) / max(v.x, 1e-5) : (-half_w - q.x) / min(v.x, -1e-5);
float out_y = v.y > 0.0 ? (ts.Box.w - q.y) / max(v.y, 1e-5) : -q.y / min(v.y, -1e-5);
float out_z = v.z < 0.0 ? (-back - q.z) / min(v.z, -1e-5) : 0.0;
float len = max(min(far, min(out_x, min(out_y, out_z))), 0.0);
return exp(-ts.Wet.rgb * (len * length(float3(v.x, v.y, v.z * @TS_K@))));
