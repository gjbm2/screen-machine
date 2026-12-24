// Bubbles, shared by the shaders below: the points a trail is remembered by (service/world/bubbles.py; platform/bubbles.md has the layout) and
// where each single bubble is round them. Unreal's axes, centimetres, z up. The same text runs on the processor (tools/bubbles_film.py).
//   Grid   points a trail, quads a point, the water's surface (cm), - (this frame's rows; `Old` = 80 for the frame before)
//   Look   haze, how far bubbles gather into threads, a bubble's least size on the screen (half pixels), how bright they shine
// A quad's UV1 = (slot + (k + 0.5) / quads a point, row). k 0 to 3 are haze: the air too fine to be seen one by one. The others are bubbles.
struct SMBubbles {
	uint stir(uint h) { h ^= h >> 16; h *= 0x7feb352du; h ^= h >> 15; h *= 0x846ca68bu; h ^= h >> 16; return h; }
	float unit(uint h) { return float(h >> 8) * (1.0 / 16777216.0); }

	// A soft patch of haze is not a disc: it is torn by the same small eddies. q: the place on it, -1..1; own: the patch's own number.
	float torn(float2 q, float own) {
		float2 p = q * float2(2.3, 1.5) + float2(own * 37.0, own * 91.0);
		float n = 0.0, a = 0.55;
		for (int i = 0; i < 3; i++) { n += a * sin(p.x + 1.7 * sin(p.y * 1.3 + 2.0 * n)) * sin(p.y + 1.7 * sin(p.x * 1.1 + 1.3)); p = float2(p.x * 1.6 - p.y * 1.2, p.x * 1.2 + p.y * 1.6); a *= 0.6; }
		return saturate(0.45 + 0.95 * n);
	}

	// cm a second at which a bubble of r millimetres rises: a fine one hangs, one of a millimetre and more goes at a quarter of a metre
	float rise(float r) { return 25.0 * (1.0 - exp(-pow(r * 1.6667, 1.5))); }

	// The small eddies of a wake, too fine for the points: they gather bubbles into sheets and threads (bright where many stand behind one another).
	// g: where the bubble is across the trail, in spreads; s: along it, in turns of the whole ring, so that the ring's end meets its beginning.
	float3 gather(float3 g, float s, float turn, float points) {
		float3 d = float3(0.0, 0.0, 0.0);
#define BB_WAVE(kx, ky, kz, slots, a, w, ph) { float p = kx * g.x + ky * g.y + kz * g.z + 6.2831853 * floor(points / slots) * s + w * turn + ph; d = d - float3(kx, ky, kz) * (a * sin(p)); }
		BB_WAVE(1.10, 0.35, -0.60, 13.0, 0.34, 0.5, 0.3)
		BB_WAVE(-0.50, 1.25, 0.55, 9.0, 0.30, -0.7, 1.9)
		BB_WAVE(0.75, -0.80, 1.20, 7.0, 0.24, 0.6, 4.4)
		BB_WAVE(-1.60, -1.10, 0.90, 4.6, 0.13, -1.1, 2.7)
		BB_WAVE(1.30, -1.70, -1.40, 3.3, 0.10, 1.3, 5.6)
#undef BB_WAVE
		return d;
	}

	// The core of a wake's own eddies, a thread that winds along the trail: air is drawn into it and stands there bright and thin (the white lines in the
	// owner's picture, and in the films). Two of them; each is there on some stretches and not on others. own 0 or 1. Returns the place in spreads; w: how much it is there.
	float4 core(float s, float own, float turn, float points) {
		float a = 6.2831853 * s, o = own * 2.4;
		float n1 = floor(points / 10.0), n2 = floor(points / 5.3), n3 = floor(points / 3.1), n4 = floor(points / 17.0);
		return float4(1.0 * sin(n1 * a + o + 0.4 * turn) + 0.40 * sin(n2 * a + 1.0 + 3.0 * o) + 0.10 * sin(n3 * a + 2.0 * o),
			1.0 * sin(n1 * a + 1.7 + o - 0.3 * turn) + 0.40 * sin(n2 * a + 2.8 + 2.0 * o) + 0.10 * sin(n3 * a + 1.3 + o),
			0.8 * sin(n1 * a + 3.9 + 2.0 * o) + 0.40 * sin(n2 * a + 4.4 + o + 0.5 * turn) + 0.10 * sin(n3 * a + 4.0),
			smoothstep(-0.1, 0.9, sin(n4 * a + 2.6 * own + 1.0) + 0.5 * sin(n1 * a + 4.0 * own)));
	}

	// A quad's middle. a, b: this slot's two texels; c, d: the next slot's. Out: big = radius cm; many = how many bubbles it stands for (0: none);
	// wide = the trail's spread there; crowd = how thick the cloud is there (0..1).
	float3 place(int slot, int k, int row, float4 a, float4 b, float4 c, float4 d, float4 Grid, float4 Look, out float big, out float many, out float wide, out float crowd) {
		uint h0 = stir(uint(slot) * 1021u + uint(k) + uint(row) * 262147u + 1u), h1 = stir(h0 + 1u), h2 = stir(h0 + 2u), h3 = stir(h0 + 3u), h4 = stir(h0 + 4u), h5 = stir(h0 + 5u);
		float f = unit(h0), count = b.y;
		float age = lerp(b.x, d.x, f) * 0.02;
		wide = lerp(a.w, c.w, f);
		float r1 = sqrt(-2.0 * log(1.0 - 0.985 * unit(h1))), r2 = sqrt(-2.0 * log(1.0 - 0.985 * unit(h2)));
		// Churned water has an edge: nine in ten stand evenly inside it, the rest are thrown clear of it.
		if (unit(h5) < 0.9) r1 = 1.6 * sqrt(unit(h1));
		float3 g = float3(r1 * cos(6.2831853 * unit(h3)), r1 * sin(6.2831853 * unit(h3)), r2 * cos(6.2831853 * unit(h4)));
		float z = r2 * sin(6.2831853 * unit(h4));                                                    // the fourth of the four: its size
		float shown = Grid.y - 4.0, thick = Look.x * count / (wide * wide);
		crowd = 1.0 - exp(-1.5 * thick);
		float3 p = lerp(a.xyz, c.xyz, f);
		float s = (float(slot) + f) / Grid.x, grown = (1.0 - exp(-1.6 * age)) * (1.0 + 0.3 * min(age, 5.0));
		float hold = max(b.w * 0.02, 0.01), up = age - hold * (1.0 - exp(-age / hold));                // seconds of rising: the turning water holds bubbles at first
		if (k < 4) {                                                                                 // a soft patch of haze, one of many that overlap
			float gone = rise(b.z * 0.01) * up / wide;                                               // how far its bubbles have risen out of it: it goes with them
			many = (1.0 - exp(-0.7 * Look.x * count / (wide * 6.0))) * exp(-0.02 * gone * gone);
			big = wide * (0.8 + 0.7 * unit(h5));
			p.z += rise(b.z * 0.0035) * up;                                                            // the finest of them, which rise slowly
			p = p + (g * 0.5 + gather(g * 0.5, s, age, Grid.x) * (Look.y * grown * 0.8)) * wide;
			many *= saturate((Grid.z - p.z) / big);                                                    // none of it stands out of the water
			return p;
		}
		float mm = b.z * 0.01 * exp(0.55 * z);                                                             // the same 0.55 as SPREAD in bubbles.py
		many = saturate(count - float(k - 4)) * max(count / shown, 1.0);
		g = g + gather(g, s, age, Grid.x) * (Look.y * grown * (0.8 + 0.4 * unit(h5)));
		float drawn = 0.0;
		if (k % 3 == 2) {                                                                            // one in three near a core is drawn into it, and held there
			float4 line_ = core(s, (k / 3) % 2 == 0 ? 0.0 : 1.0, age, Grid.x);
			drawn = line_.w * saturate(age * 3.0 - 0.3) * saturate(3.2 - 0.6 * age);
			g = lerp(g, line_.xyz + g * (0.05 + 0.30 * unit(h1) * unit(h1)), drawn);
			many *= 1.0 + drawn;
			mm = lerp(mm, 0.5 * mm + 0.65, drawn);
			crowd = max(crowd, 0.8 * drawn);
		}
		p = p + g * wide;
		// It rises through the cloud by its size; from a millimetre up it winds as it goes.
		p.z += rise(mm) * up * (1.0 - 0.9 * drawn);
		float wind = 0.16 * saturate(mm - 0.8) * saturate(age * 2.0), turn = 6.2831853 * (5.5 * age + unit(h5));
		p.x += wind * cos(turn);
		p.y += wind * sin(turn);
		big = 0.1 * mm;
		many *= saturate((Grid.z - p.z) * 0.5);                                                       // at the surface it is gone
		return p;
	}
};
SMBubbles bb;
