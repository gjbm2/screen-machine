// The tank shell's own water and lamps, shared by its materials (tank_shell_*.hlsl). Capitals between at-signs are filled in by
// aq_tank_shell.py from the record that aquarium/tools/tank_shell_export.py writes; the float4 inputs are one enclosure's settings, given
// to a material instance for each enclosure (the same names in every material):
//   Org   the shell's origin in Unreal's world, cm              Box   inside width, height, depth, water level (m)
//   Bed   substrate at the front, at the back, ruffle, flow      Wet   what a metre of water takes (rgb), -
//   Veil  the water's own lit colour (rgb), the dripper's period Room  wall lightness, the room's light, -, the water's own light
//   Mist  the nozzle x, z, a drop's height (m), -                Mark  stain, meniscus (m), -, -
//   Lamp0..3  a lamp's underside: x, y, z (m), power             Src0..3  what glows: along, across (m), half the row's length, makes a net
//   Col0..3   its colour
// The shell's frame, metres: x to the viewer's right, y up, z towards the viewer; the origin is the middle of the inside of the front glass
// on the inside floor. Under the waterline the picture is drawn nearer the glass by 1 / TS_K: `drawn` is where a point is in the picture,
// `place` where it really is. The waves are aquarium/service/world/tank_shell.py's table, the same numbers.
struct TANKSHELL {
	float3 Org; float4 Box, Bed, Wet, Veil, Room, Mist, Mark; float4 L[4], S[4], C[4]; float T;

	float3 dir(float3 d) { return float3(d.y, d.z, -d.x); }                 // a direction of Unreal's, as the shell's
	float3 undir(float3 d) { return float3(-d.z, d.x, d.y); }
	float3 drawn(float3 wp) { return dir((wp - Org) * 0.01); }
	bool wet(float3 q) { return q.y < Box.w && q.z < 0.0 && abs(q.x) < Box.x * 0.5 + 0.03; }
	float3 place(float3 wp) { float3 q = drawn(wp); if (wet(q)) q.z *= @TS_K@; return q; }

	// The waves at q = (x, z): height y, slopes g, second slopes h (xx, xz, zz). B: how far a lamp smears its net along and across (0: not at all)
	void waves(float2 q, float2 B, out float2 g, out float3 h, out float y) {
		g = 0; h = 0; y = 0;
		float fx = -Bed.w, amp = Bed.z;
#define W(kx, kz, a, w, ph) { float kf = (kx) * fx; float f = (a) * amp * exp(-(kf * kf * B.x * B.x + (kz) * (kz) * B.y * B.y) / 24.0); float p = kf * q.x + (kz) * q.y - (w) * T + (ph); float cs = cos(p), sn = sin(p); y += f * cs; g -= float2(kf, kz) * (f * sn); h -= float3(kf * kf, kf * (kz), (kz) * (kz)) * (f * cs); }
@TS_WAVES@
#undef W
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

	// The surface at q: its slopes, and its height
	float2 slope(float2 q, out float y) {
		float2 g, gr; float3 h; float yr;
		waves(q, float2(0, 0), g, h, y);
		rings(q, gr, yr);
		y += yr;
		return g + gr;
	}

	// Lamp j's net of light on the true place p under water, as a share of what a still surface would give it (mean about 1): the light that
	// lands at p came through the surface at q; where the surface leans it lands aside, uphill, and how thick it lands is one over how
	// much that map stretches. The lamp's size smears the net (Src: along, across)
	float caustic(int j, float3 p) {
		float depth = max(Box.w - p.y, 0.0);
		float up = @TS_N@ * max(L[j].y - Box.w, 0.03);
		float share = depth / (depth + up);
		float2 q = p.xz + (L[j].xz - p.xz) * share;
		float lean = depth * (1.0 - 1.0 / @TS_N@) * (1.0 - share);
		float2 B = S[j].xy * (depth / up), g; float3 h; float y;
		waves(q, B, g, h, y);
		q -= lean * g;
		waves(q, B, g, h, y);
		float det = (1.0 + lean * h.x) * (1.0 + lean * h.z) - lean * lean * h.y * h.y;
		return 1.0 / sqrt(det * det + 0.06);
	}

	// The lamps' light on a dry point p facing n: each lamp a row of five points that shine mostly down, and the lit water as a dim lamp
	// shining up. Without the room's own light
	float3 air(float3 p, float3 n) {
		float3 e = 0;
		for (int j = 0; j < 4; j++) {
			if (L[j].w <= 0.0) continue;
			float s = 0.0, u = 0.0;
			for (int i = 0; i < 5; i++) {
				float3 l = float3(L[j].x + S[j].z * (0.4 * i - 0.8), L[j].y, L[j].z) - p;
				float r2 = dot(l, l);
				l /= sqrt(r2);
				s += (0.9 * saturate(l.y) + 0.1) * saturate(dot(n, l)) / max(r2, 0.02);
				l = float3(Box.x * (0.2 * i - 0.4), Box.w, -0.5 * Box.z) - p;
				r2 = dot(l, l);
				l /= sqrt(r2);
				u += saturate(-l.y) * saturate(dot(n, l)) / max(r2, 0.02);
			}
			e += C[j].rgb * (L[j].w * 0.06 * (s + 0.45 * u));
		}
		return e;
	}

	// The same on a point under water: the lamp stands 1.333 times higher seen from below and is 1.78 times as strong, the front glass
	// throws its light back (with the lamp's net in it, mirrored), and (net > 0.5) a lamp that makes a net ripples
	float3 water(float3 p, float3 n, float net) {
		float3 e = 0;
		for (int j = 0; j < 4; j++) {
			if (L[j].w <= 0.0) continue;
			float s = 0.0, m = 0.0, vy = Box.w + @TS_N@ * (L[j].y - Box.w);
			for (int i = 0; i < 5; i++) {
				float3 l = float3(L[j].x + S[j].z * (0.4 * i - 0.8), vy, L[j].z) - p;
				float r2 = dot(l, l);
				l /= sqrt(r2);
				s += (0.9 * saturate(l.y) + 0.1) * saturate(dot(n, l)) / max(r2, 0.02);
				l = float3(L[j].x + S[j].z * (0.4 * i - 0.8), vy, -L[j].z) - p;
				r2 = dot(l, l);
				l /= sqrt(r2);
				m += (0.9 * saturate(l.y) + 0.1) * saturate(dot(n, l)) / max(r2, 0.02);
			}
			float c = 1.0, cm = 1.0;
			if (net > 0.5 && S[j].w > 0.5) { c = caustic(j, p); cm = caustic(j, float3(p.x, p.y, -p.z)); }   // the light off the front glass came through the same surface
			e += C[j].rgb * (L[j].w * 0.06 * 1.777 * (s * c + 0.6 * m * cm));
		}
		return e;
	}

	// Metres of true water on the eye's line between the front glass and a drawn point (both in the shell's frame as drawn)
	float path(float3 q, float3 eye) {
		float3 v = eye - q;
		float s = saturate(-q.z / max(v.z, 1e-4));
		return s * length(float3(v.x, v.y, v.z * @TS_K@));
	}
};
TANKSHELL ts;
ts.Org = Org.xyz; ts.Box = Box; ts.Bed = Bed; ts.Wet = Wet; ts.Veil = Veil; ts.Room = Room; ts.Mist = Mist; ts.Mark = Mark; ts.T = Time;
ts.L[0] = Lamp0; ts.L[1] = Lamp1; ts.L[2] = Lamp2; ts.L[3] = Lamp3;
ts.S[0] = Src0; ts.S[1] = Src1; ts.S[2] = Src2; ts.S[3] = Src3;
ts.C[0] = Col0; ts.C[1] = Col1; ts.C[2] = Col2; ts.C[3] = Col3;
