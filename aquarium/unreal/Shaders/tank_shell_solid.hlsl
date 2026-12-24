// Every solid piece of the shell, one material on instanced cubes and spheres, lit by the engine's own lamps (so what stands in the tank casts
// its shadow on them). An instance's four numbers: its colour, and what it is:
//   0 plain: the walls, the silicone in the corners, the dark line where the water meets a wall
//   1 glows: a lit back panel
//   2 the bed: grains
//   4 a stand-in too: a river stone (tank_shell_stone.hlsl)
//   3 a grey stand-in at its true place: its vertices are squashed as a view's own things are (tank_shell_squash.hlsl, in the world position offset)
// Emissive: the light with no direction, that the water (or, in the air, the painted walls) throws about; TS_FILL of it, for Lumen adds its own.
// Inputs: WP, Data, N (the face's own direction), Time, Level, and the shell's. Outputs: return (emissive), Base, Nrm (in the world).
float3 q = ts.drawn(WP);
float kind = Data.w, room = @TS_ROOM@;
Base = 0;
Nrm = N;
if (kind > 0.5 && kind < 1.5) return Data.rgb * Level;
Base = Data.rgb;
if (kind > 1.5 && kind < 2.5) {
	// the bed: grains 4 mm across, each tipped its own way so that the lamps pick some out; soft hollows between; shades that wander. Where it stands
	// in section against the glass its top edge is uneven and rounded, not ruled
	float3 p = ts.place(WP);
	bool section = ts.dir(N).z > 0.5;
	float2 c = float2(p.x, section ? p.y : p.z) / 0.0038, foot = fwidth(c), to = 0;
	float seen = saturate(1.6 / max(max(foot.x, foot.y), 1e-3));              // grains finer than a pixel are only their mean
	float near = 9.0;
	float3 r = 0.5;
	for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) {              // the nearest grain: each lies somewhere in its own cell
		float2 g = floor(c) + float2(a, b);
		float3 h = frac(sin(float3(dot(g, float2(127.1, 311.7)), dot(g, float2(269.5, 183.3)), dot(g, float2(419.2, 371.9)))) * 43758.5453);
		float2 e = g + 0.12 + 0.76 * h.xy - c;
		if (dot(e, e) < near) { near = dot(e, e); to = e; r = h; }
	}
	float2 lie = float2(cos(p.x * 21.0 + 2.0 * sin(p.z * 13.0)), cos(p.z * 27.0 + 1.7 * sin(p.x * 9.0)));
	float shade = 0.5 + 0.25 * sin(p.x * 7.3 + 1.3 * sin(p.z * 11.0)) + 0.25 * sin(p.z * 9.1 - p.x * 4.7);
	Base *= (0.90 + 0.16 * shade) * lerp(0.80, (0.62 + 0.62 * r.z * r.z + 0.15 * r.x) * (1.0 - 0.75 * smoothstep(0.12, 0.60, near)), seen);
	float3 tip = float3(-0.9 * to.x * seen + 0.07 * lie.x, 0.0, -0.9 * to.y * seen + 0.07 * lie.y);      // round grains
	if (section) {
		float crest = 0.0080 + 0.0045 * sin(p.x * 23.0 + 2.0 * sin(p.x * 9.0)) + 0.0030 * r.x, down = ts.Bed.x - p.y;
		Nrm = lerp(ts.undir(float3(0, 1, 0)), N, 0.85 * smoothstep(0.0, crest, down));
		Base *= lerp(1.0, 0.45, smoothstep(0.0, 0.8 * ts.Bed.x, down));         // the light dies between the grains
		tip = tip.xzy;
		room += 0.10;                                                        // the light of the room falls on what lies against the glass
	}
	Nrm = normalize(Nrm + ts.undir(tip));
}
if (kind > 3.5) {
	// a river stone: mottled, faintly layered, a film of green where it looks up
	float3 p = WP * 0.01, n = N;
	float e = 0.0015, h = stone.skin(p);
	float3 up = float3(stone.skin(p + float3(e, 0, 0)), stone.skin(p + float3(0, e, 0)), stone.skin(p + float3(0, 0, e))) - h;
	up /= e;
	Nrm = normalize(n - 0.9 * (up - n * dot(up, n)));
	float m = stone.noise(p / 0.05), f = stone.noise(p / 0.006), v = sin(260.0 * (p.z + 0.35 * p.y) + 9.0 * stone.noise(p / 0.06 + 7.0) + 3.0 * f);
	Base *= (0.55 + 0.55 * m) * (0.72 + 0.5 * f) * (1.0 + 0.16 * v);
	Base = lerp(Base, Base * float3(0.72, 0.95, 0.45), 0.6 * saturate(n.z) * stone.noise(p / 0.03 + 3.0));
}
float amb = (ts.wet(q) ? @TS_GLOW@ * ts.Ends.w : 0.16 * 0.27 * ts.Mist.w) * Level;
return Base * (room + @TS_FILL@ * amb);
