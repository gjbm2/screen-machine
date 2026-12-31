// A lamp's light function. The shell gives the engine two or three lamps for each of its own (Which.y):
//   0 the lamp where it is, for what stands in the air (only where the picture has air in it)
//   1 the lamp as it stands seen from under the water, 1.333 times as high and drawn nearer the glass like everything there: for what is wet
//   2 the same mirrored in the front glass: its light thrown back by the pane, which lights the fronts of things
// The engine's fall-off is by the drawn distance; this puts in the true one, the lamp's cone, the 1.777 times that a lamp gains under water,
// and the net of light (the light off the front glass came through the same surface, so it carries the net too, mirrored). Carried at
// 1 / TS_GAIN, being clamped to 0..1.
// Inputs: WP, Which (the lamp's number, which of the three, and the piece of a long lamp that this light is: its middle along the lamp, half its length), Time, Level, and the shell's.
float3 p = ts.place(WP);
if (abs(p.x) > 0.5 * ts.Box.x + 0.05 || p.z > 0.005 || p.z < -ts.Box.z - 0.03) return float3(0, 0, 0);
int j = int(Which.x + 0.5);
bool under = ts.under(p.y);
if (under != (Which.y > 0.5)) return float3(0, 0, 0);
float side = Which.y > 1.5 ? -1.0 : 1.0;
float across = clamp(p.x - ts.L[j].x, Which.z - Which.w, Which.z + Which.w);  // the nearest of this piece of a long lamp to the point: its cone is taken from there
float3 l = float3(ts.L[j].x + across, ts.Box.w + ts.L[j].y * (under ? @TS_N@ : 1.0), ts.L[j].z * side) - p;
float r2 = dot(l, l), sn = sqrt(max(1.0 - l.y * l.y / r2, 0.0));
float v = ts.cone(j, under ? @TS_N@ * sn : sn);
if (under) {
	float3 d = float3(l.xy, l.z / @TS_K@);                                 // the same line as drawn
	v *= 1.776889 * dot(d, d) / r2;
	// down the back wall the light runs so steeply that the net is drawn out into bright strands, like weed; in the films a back wall shows only soft shafts
	if (ts.S[j].w > 0.5) v *= ts.caustic(j, float3(p.xy, p.z * side), 0.07 * saturate((0.015 - p.z - ts.Box.z) / 0.010));
}
return saturate(v * Level / @TS_GAIN@).xxx;
