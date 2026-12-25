// Every solid piece of the shell, one material on instanced cubes and spheres, lit by the engine's own lamps (so what stands in the tank casts
// its shadow on them). An instance's four numbers: its colour, and what it is:
//   0 plain: the walls, the silicone in the corners, the dark line where the water meets a wall; 0.005 to 0.45: a plain wall with that much patina (/ 0.45)
//   1 glows: a lit back panel
//   2 the bed: grains
//   4 a stand-in too: a river stone (tank_shell_stone.hlsl); 5 old wood; 6 the same, a pole
//   3 a grey stand-in at its true place: its vertices are squashed as a view's own things are (tank_shell_squash.hlsl, in the world position offset)
// Emissive: the light with no direction, that the water (or, in the air, the painted walls) throws about; TS_FILL of it, for Lumen adds its own.
// Inputs: WP, Data, N (the face's own direction), Time, Level, and the shell's. Outputs: return (emissive), Base, Nrm (in the world).
float3 q = ts.drawn(WP);
float kind = Data.w, room = @TS_ROOM@;
Base = 0;
Nrm = N;
if (kind > 0.5 && kind < 1.5) return Data.rgb * Level;
Base = Data.rgb;
if (kind > 0.005 && kind < 0.5) {
	// a wall that has stood in water for weeks (kind / 0.45 of it: the shell's `patina`): a thin film of algae in broad soft patches, a few green spots
	// where the light falls, and the darker greenish band of mulm along the bed. Never painted pristine, which read as felt or board. Above the water
	// (the terrarium) only a faint unevenness: no spots, no mulm. Dark spots of 3.5 mm everywhere read as dirt and plaster (25 Dec, r7)
	float3 p = ts.place(WP), n = ts.dir(N);
	float2 u = abs(n.z) > 0.5 ? p.xy : p.zy;
	float amount = saturate(kind / 0.45), under = ts.wet(q) ? 1.0 : 0.0;
	float mott = 0.65 * stone.noise(float3(u / 0.22, 1.7)) + 0.35 * stone.noise(float3(u / 0.06, 5.3));
	float dots = under * smoothstep(0.86, 0.92, stone.noise(float3(u / 0.006, 9.1))) * smoothstep(0.45, 0.70, stone.noise(float3(u / 0.15, 3.3))) * (0.2 + 0.8 * saturate(p.y / ts.Box.w));
	float mulm = under * (1.0 - smoothstep(0.0, 0.07, p.y - lerp(ts.Bed.x, ts.Bed.y, saturate(-p.z / ts.Box.z))));
	float film = under * smoothstep(0.35, 0.75, mott);                            // where the film of algae lies thicker
	Base *= lerp(1.0, (0.86 + 0.28 * mott * (0.4 + 0.6 * under)) * (1.0 - 0.12 * dots) * (1.0 - 0.30 * mulm), amount);
	Base = lerp(Base, Base * float3(0.74, 1.0, 0.55), amount * saturate(0.35 * mulm + 0.9 * dots + 0.30 * film));
}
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
	// the top lies in low heaps, as a bed that fish dig and water stirs does (the film's), two to four centimetres over 12 to 47 cm (slope about 0.3: under light from nearly overhead a gentler one does not show): by its light only, so the
	// bed's height (TS.bed, what a view's things stand on) is still the plane. Hollows a little darker, where fine dirt lies
	float heap = 0.0;
	float2 lie = 0.0;
#ifdef TS_BED
	{	// the bed's own material (tank_shell_bed.hlsl) has the heaps in its shape: only the hollows a little darker here
		float2 hg;
		heap = tsBedScale * (tsbed.heap(p.xz, hg) - 0.0128);
	}
#else
	for (int i = 0; i < 4; i++) {                                              // each: height, length, its way across (radians), phase. No array: a Custom node's is all zeros
		float4 hp = i == 0 ? float4(0.018, 0.47, 0.94, 1.3) : i == 1 ? float4(0.012, 0.33, -0.96, 4.1) : i == 2 ? float4(0.007, 0.21, 1.31, 2.2) : float4(0.0035, 0.12, -0.26, 5.0);
		float2 w = float2(cos(hp.z), sin(hp.z)) * (6.2831853 / hp.y);
		float ph = dot(w, p.xz) + hp.w;
		heap += hp.x * sin(ph);
		lie += hp.x * cos(ph) * w;
	}
#endif
	float shade = 0.5 + 0.25 * sin(p.x * 7.3 + 1.3 * sin(p.z * 11.0)) + 0.25 * sin(p.z * 9.1 - p.x * 4.7);
	Base *= (0.90 + 0.16 * shade) * (section ? 1.0 : saturate(1.0 + 4.5 * heap)) * lerp(0.80, (0.62 + 0.62 * r.z * r.z + 0.15 * r.x) * (1.0 - 0.75 * smoothstep(0.12, 0.60, near)), seen);
	Base *= lerp(1.0, (1.0 + 0.9 * (r.y - 0.5) * float3(0.35, -0.05, -0.55)) * (r.x > 0.90 ? 1.45 : r.x < 0.10 ? 0.62 : 1.0), seen);     // each its own colour, a few pale, a few dark
	if (section) lie = 0.0;
	float3 tip = float3(-0.9 * to.x * seen - lie.x, 0.0, -0.9 * to.y * seen - lie.y);      // round grains, on the heaps
	// gravel: a share (Mark.w) of cells 11 mm across hold a pebble of 6 to 11 mm among the grains, each its own shade, pale quartz to dark, with a
	// dark ring where it presses into the grains (photographs B11, B12; 0 in a record made before 25 Dec: none)
	if (ts.Mark.w > 0.0) {
		float2 cp = float2(p.x, section ? p.y : p.z) / 0.011, fp = fwidth(cp), pto = 0;
		float seenp = saturate(1.6 / max(max(fp.x, fp.y), 1e-3)), pn = 9.0;
		float3 pr = 0.5;
		for (int a2 = -1; a2 <= 1; a2++) for (int b2 = -1; b2 <= 1; b2++) {
			float2 g = floor(cp) + float2(a2, b2);
			float3 h = frac(sin(float3(dot(g, float2(63.7, 157.3)), dot(g, float2(281.9, 97.1)), dot(g, float2(19.3, 443.7)))) * 43758.5453);
			if (h.z >= ts.Mark.w) continue;
			float rr = 0.18 + 0.27 * frac(h.z * 91.7) * frac(h.z * 37.3);          // mostly small, a few large
			float2 e = g + 0.5 + 0.38 * (2.0 * h.xy - 1.0) - cp;                     // anywhere in its cell and over its edge: no rows
			if (length(e) / rr < pn) { pn = length(e) / rr; pto = e / rr; pr = h; }
		}
		float on = (1.0 - smoothstep(0.80, 1.0, pn)) * seenp, ring = smoothstep(0.95, 1.0, pn) * (1.0 - smoothstep(1.0, 1.35, pn)) * seenp;
		float3 stone = Data.rgb * (pr.y < 0.25 ? float3(1.55, 1.55, 1.50) : pr.y < 0.55 ? (0.50 + 0.25 * pr.x).xxx : float3(1.05, 0.88, 0.70) * (0.8 + 0.4 * pr.x));
		Base = lerp(Base, stone * (section ? 0.85 : 1.0), on) * (1.0 - 0.22 * ring);
		tip = lerp(tip, float3(-0.95 * pto.x, 0.0, -0.95 * pto.y), on);
	}
	if (section) {
		float roll = 0.5 + 0.28 * sin(p.x * 13.0 + 1.9 * sin(p.x * 5.3)) + 0.22 * sin(p.x * 37.0 + 2.4 * sin(p.x * 11.0));      // the bed lies against the glass in heaps and dips
		float top = ts.Bed.x;
#ifdef TS_BED
		{
			float2 hg;
			top += tsBedScale * tsbed.heap(float2(p.x, 0.0), hg);                // its top at the glass is the heaps'
		}
#endif
		float crest = (0.10 + 0.55 * roll) * ts.Bed.x + 0.0035 * r.x, down = top - p.y;
		Nrm = lerp(ts.undir(float3(0, 1, 0)), N, 0.85 * smoothstep(0.0, crest, down));
		Base *= lerp(1.0, 0.40, smoothstep(0.3 * crest, crest + 0.5 * ts.Bed.x, down));         // the light dies between the grains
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
	float m = stone.noise(p / 0.05), f = stone.noise(p / 0.006), v = kind > 4.5 ? 0.0 : sin(260.0 * (p.z + 0.35 * p.y) + 9.0 * stone.noise(p / 0.06 + 7.0) + 3.0 * f);
	Base *= (0.55 + 0.55 * m) * (0.72 + 0.5 * f) * (1.0 + 0.16 * v);
	Base = lerp(Base, Base * float3(0.72, 0.95, 0.45), 0.6 * saturate(n.z) * stone.noise(p / 0.03 + 3.0));
}
float amb = (ts.wet(q) ? @TS_GLOW@ * ts.Ends.w : 0.16 * 0.27 * ts.Mist.w) * Level;
return Base * (room + @TS_FILL@ * amb);
