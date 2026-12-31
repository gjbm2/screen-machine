// The tank shell's own water and lamps, shared by its materials (tank_shell_*.hlsl). Capitals between at-signs are filled in by
// aq_tank_shell.py from the record that aquarium/tools/tank_shell_export.py writes; the float4 inputs are one enclosure's settings, given
// to a material instance for each enclosure (the same names in every material):
//   Org   the shell's origin in Unreal's world, cm              Box   the front glass's width and height, the depth, the water's level (m)
//   Bed   substrate at the front, at the back, ruffle, flow      Wet   what a metre of water takes (rgb), the waves' change from end to end
//   Veil  light a metre of water throws to the eye (rgb), the dripper's period     Ends  left and right end a mirror (1) or not, air in the picture, the lamps' light on the water together
//   Mist  the dripper x, z, a drop's height (m), the lamps' light in the air             Mark  stain, meniscus (m), the mirrors' steps (0: 56), the bed's share of pebbles
//   Lamp0..3  a lamp: x, height above the water, z (m), power    Src0..3  what glows: along, across (m), half the row's length, makes a net
//   Col0..3   its colour, the sine of its cone
// The shell's frame, metres: x to the viewer's right, y up, z towards the viewer; the origin is the middle of the picture's bottom edge, on
// the front glass, which is the TV's pane. Under the water the picture is drawn nearer the glass by 1 / TS_K: `drawn` is where a point is in
// the picture, `place` where it really is. The waves are aquarium/service/world/tank_shell.py's table, the same numbers.
struct TANKSHELL {
	float3 Org; float4 Box, Bed, Wet, Veil, Ends, Mist, Mark; float4 L[4], S[4], C[4]; float T;

	float3 dir(float3 d) { return float3(d.y, d.z, -d.x); }                 // a direction of Unreal's, as the shell's
	float3 undir(float3 d) { return float3(-d.z, d.x, d.y); }
	float3 drawn(float3 wp) { return dir((wp - Org) * 0.01); }
	float3 undrawn(float3 q) { return Org + undir(q) * 100.0; }
	bool under(float y) { return y < Box.w + (Ends.z > 0.5 ? 0.0 : 0.03); }    // a full tank's walls go on a little over the level, for the ripples' crests to climb
	bool wet(float3 q) { return under(q.y) && q.z < 0.0; }
	float3 place(float3 wp) { float3 q = drawn(wp); if (wet(q)) q.z *= @TS_K@; return q; }

	// The waves at q = (x, z): height y, slopes g, second slopes h (xx, xz, zz). B: how far a lamp smears its net along and across (0: not at all)
	void waves(float2 q, float2 B, out float2 g, out float3 h, out float y) {
		g = 0; h = 0; y = 0;
		float fx = -Bed.w, amp = Bed.z;
#define W(kx, kz, a, w, ph) { float kf = (kx) * fx; float f = (a) * amp * exp(-(kf * kf * B.x * B.x + (kz) * (kz) * B.y * B.y) / 24.0); float p = kf * q.x + (kz) * q.y - (w) * T + (ph); float cs = cos(p), sn = sin(p); y += f * cs; g -= float2(kf, kz) * (f * sn); h -= float3(kf * kf, kf * (kz), (kz) * (kz)) * (f * cs); }
@TS_WAVES@
#undef W
		float d = Wet.w, e = 1.0 + d * q.x;                                  // livelier at the filter's end
		h = e * h + float3(2.0 * d * g.x, d * g.y, 0.0);
		g = e * g + float2(d * y, 0.0);
		y *= e;
	}

	// A dripper's rings: each drop a packet of short crests that runs out, spreads and dies; it also comes back off the front glass
	void rings(float2 q, out float2 g, out float y) {
		g = 0; y = 0;
		float P = Veil.w;
		if (P <= 0.0) return;
		float4 R = float4(@TS_RING@);                                       // the packet's speed, the crests' speed, their wavenumber, seconds of life
		float n0 = floor(T / P);
		for (int j = 0; j < @TS_DROPS@; j++) {
			float n = n0 - j;
			float age = T - (n + 0.5 * frac(n * 0.6180339887)) * P;
			if (age <= 0.0) continue;
			float2 c = Mist.xy + 0.02 * (float2(frac((n * 7.0 + 3.0) * 0.6180339887), frac((n * 13.0 + 5.0) * 0.6180339887)) - 0.5);
			for (int m = 0; m < 2; m++) {
				float2 e = q - float2(c.x, m == 0 ? c.y : -c.y);
				float r = length(e), k = m == 0 ? 1.0 : 0.6;
				float far = R.x * age, wide = 0.022 + 0.20 * far;
				float a = Mist.z * exp(-age / R.w) * min(age / 0.08, 1.0) * sqrt(0.10 / (r + 0.10));
				float env = exp(-(r - far) * (r - far) / (wide * wide)), ph = R.z * (r - R.y * age);
				float hh = a * env * cos(ph);
				float dh = a * env * (-R.z * sin(ph) - 2.0 * (r - far) / (wide * wide) * cos(ph)) - 0.5 * hh / (r + 0.10);
				y += k * hh;
				g += e * (k * dh / max(r, 1e-4));
			}
		}
	}

	// The surface at q: its slopes, and its height. B: how much of it one pixel covers (m, x and z), whose mean it is: finer ripples would only sparkle
	float2 slope(float2 q, out float y, float2 B = 0) {
		float2 g, gr; float3 h; float yr;
		waves(q, B, g, h, y);
		rings(q, gr, yr);
		y += yr;
		return g + gr;
	}

	// How far a full tank's surface stands over its level at the true place q, seen from below: nothing at the front glass, whose line the picture's top edge is
	float rise(float2 q) { float y; slope(q, y); return clamp(y * saturate(-q.y / 0.10), q.y / Box.z * @TS_DIP@, @TS_DIP@); }

	// Lamp j's net of light on the true place p under water, as a share of what a still surface would give it (mean about 1): the light that
	// lands at p came through the surface at q; where the surface leans it lands aside, uphill, and how thick it lands is one over how
	// much that map stretches. The lamp's size smears the net (Src: along, across)
	float caustic(int j, float3 p, float wide = 0.0) {
		float depth = max(Box.w - p.y, 0.0);
		float up = @TS_N@ * max(L[j].y, 0.03);
		float share = depth / (depth + up);
		float2 q = p.xz + (L[j].xz - p.xz) * share;
		float lean = depth * (1.0 - 1.0 / @TS_N@) * (1.0 - share);
		float2 B = S[j].xy * (depth / up) + wide, g; float3 h; float y;
		waves(q, B, g, h, y);
		q -= lean * g;
		waves(q, B, g, h, y);
		float det = (1.0 + lean * h.x) * (1.0 + lean * h.z) - lean * lean * h.y * h.y;
		return 1.0 / sqrt(det * det + 0.06);
	}

	// How much of a lamp's light runs this steeply (sn: the sine of its angle from straight down, in the air): its cone, with a soft edge.
	// Under water sn is 1.333 times the sine there, so no light runs flatter than 48.6 degrees, whatever the lamp
	float cone(int j, float sn) {
		float soft = @TS_SOFT@ - (@TS_SOFT@ - 0.2) * saturate((C[j].w - 0.8) / 0.2);		// a spot fades from its middle out, an open bar only near its edge
		float c = saturate((1.0 - sn / C[j].w) / soft);
		return c * c * (3.0 - 2.0 * c);
	}

	// The lamps' light that passes a true place p under water, times each one's colour (a white card held up to it would show it): for the
	// haze. A long lamp is summed along its length by the formula for a line, so that a bar gives one even sheet of light; its cone and its
	// slant are those of its nearest point. The same as tank_shell_motion.passing
	// net: how much more or less of each lamp comes this way through the ripples (1: the mean)
	float3 passing(float3 p, float4 net = 1.0) {
		float3 e = 0;
		for (int j = 0; j < 4; j++) {
			if (L[j].w <= 0.0) continue;
			float a = S[j].z;
			float3 l = float3(L[j].x + clamp(p.x - L[j].x, -a, a), Box.w + @TS_N@ * L[j].y, L[j].z) - p;
			float h = sqrt(l.y * l.y + l.z * l.z), r2 = dot(l, l);
			float up = l.y / sqrt(r2);
			if (up <= 0.0) continue;
			float s = a > 0.02 ? (atan((L[j].x + a - p.x) / h) - atan((L[j].x - a - p.x) / h)) / (2.0 * a * h) : 1.0 / r2;
			s = min(s, 50.0) * (0.9 * up + 0.1) * cone(j, @TS_N@ * sqrt(max(1.0 - up * up, 0.0)));
			e += C[j].rgb * (s * L[j].w * net[j] * @TS_CARD@ * 1.776889);
		}
		return e;
	}
};
TANKSHELL ts;
ts.Org = Org.xyz; ts.Box = Box; ts.Bed = Bed; ts.Wet = Wet; ts.Veil = Veil; ts.Ends = Ends; ts.Mist = Mist; ts.Mark = Mark; ts.T = Time;
ts.L[0] = Lamp0; ts.L[1] = Lamp1; ts.L[2] = Lamp2; ts.L[3] = Lamp3;
ts.S[0] = Src0; ts.S[1] = Src1; ts.S[2] = Src2; ts.S[3] = Src3;
ts.C[0] = Col0; ts.C[1] = Col1; ts.C[2] = Col2; ts.C[3] = Col3;
