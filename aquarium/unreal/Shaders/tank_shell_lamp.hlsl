// A lamp's light function: the engine's lamp stands where the lamp is and lights what is dry as it is. Under the water the light should fall
// off from the lamp as it stands seen from below (1.333 times as high, 1.78 times as strong), and it ripples: this puts both in, and keeps
// the lamp's light inside the tank (outside, the shell paints the lamp's spill itself). Carried at 1 / TS_GAIN, being clamped to 0..1.
// Which: the lamp's number; whether it is the lamp itself (1) or its light thrown back by the front glass (0: it stands in front of the glass, and carries the lamp's net mirrored).
// Inputs: WP, Which, Time, Level, and the shell's.
float3 p = ts.place(WP);
if (abs(p.x) > 0.5 * ts.Box.x + 0.005 || p.y < -0.005 || p.y > ts.Box.y + 0.6 || p.z > 0.005 || p.z < -ts.Box.z - 0.005) return float3(0, 0, 0);
int j = int(Which.x + 0.5);
float v = 1.0;
if (p.y < ts.Box.w) {
	float3 a = ts.L[j].xyz;
	if (Which.y < 0.5) a.z = -a.z;
	float3 t = a - p, u = float3(a.x, ts.Box.w + @TS_N@ * (a.y - ts.Box.w), a.z) - p;
	v = 1.777 * dot(t, t) / dot(u, u);
	if (ts.S[j].w > 0.5) v *= ts.caustic(j, Which.y > 0.5 ? p : float3(p.x, p.y, -p.z));
}
return saturate(v * Level / @TS_GAIN@).xxx;
