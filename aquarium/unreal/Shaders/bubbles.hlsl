// Bubbles, shared by the shaders below: the points a trail is remembered by (service/world/bubbles.py; platform/bubbles.md has the layout) and
// where each single bubble is round them. Unreal's axes, centimetres, z up. The same text runs on the processor (tools/bubbles_film.py).
//   Grid   points a trail, quads a point, the water's surface (cm), - (this frame's rows; `Old` = 80 for the frame before)
//   Look   haze, how far bubbles gather into threads, a bubble's least size on the screen (half pixels), how bright they shine
// A quad's UV1 = (slot + (k + 0.5) / quads a point, row). k 0 to BB_LINES - 1 are haze: the air too fine to be seen one by one, in 12 ribbons of two
// pieces from each point to the next. The others are bubbles.
#define BB_LINES 24
// BB_PART 1: a mesh of the bubbles only, 2: of the haze only; 0: both in one, as the film draws them.
#ifndef BB_PART
#define BB_PART 0
#endif
struct SMBubbles {
	uint stir(uint h) { h ^= h >> 16; h *= 0x7feb352du; h ^= h >> 15; h *= 0x846ca68bu; h ^= h >> 16; return h; }
	float unit(uint h) { return float(h >> 8) * (1.0 / 16777216.0); }

	// Haze is drawn as ribbons that run along the trail, each a line of the churned water itself: as the eddies fold the cloud the ribbons fold with it, and old
	// air shows the streaks and sheets of the owner's picture, not puffs. This is a ribbon's own grain, fibres drawn out along it: q across, -1..1; x along, in slots.
	float fibre(float q, float x, float own, float points) {
		float a = 6.2831853 * x / points, o = own * 40.0;
		float bend = 1.6 * sin(a * floor(points / 11.0) + o) + 0.9 * sin(a * floor(points / 5.0) + 2.0 * o) + 0.5 * sin(a * floor(points / 2.3) + 3.0 * o);
		float one = 0.5 + 0.5 * sin(q * (2.6 + 2.0 * own) + bend + o), two = 0.5 + 0.5 * sin(q * 6.5 - 1.7 * bend + 1.3 * sin(a * floor(points / 3.1) + o));
		float there = saturate(0.45 + 0.6 * sin(a * floor(points / 6.0) + 2.5 * q + 5.0 * o) + 0.5 * sin(a * floor(points / 2.7) - 3.0 * q + o));
		return there * (0.30 + 0.70 * one) * (0.45 + 0.75 * two * two);
	}

	// The haze's own specks, bubbles too fine and too many to be drawn one by one: without them it is smoke. q, x as above; its mean is about 1
	float speck(float q, float x, float own) {
		float u = (q + 1.0) * 17.0 + 0.45 * sin(x * 31.0 + 40.0 * own), v = x * 44.0 + unit(stir(uint(int(floor(u))) + 9u));      // no rows to be seen
		uint h = stir(uint(int(floor(u))) * 7919u + uint(int(floor(v))) * 131071u + uint(int(own * 4096.0)) * 31u);
		float r = unit(h), du = u - floor(u) - 0.3 - 0.4 * unit(stir(h + 1u)), dv = v - floor(v) - 0.3 - 0.4 * unit(stir(h + 2u));
		return 7.6 * r * r * r * saturate(1.0 - 5.0 * (du * du + dv * dv));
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

	// Where ribbon `line` of the churned water runs across the trail (in spreads), before the eddies fold it. s: along, in turns of the ring.
	float3 lane(int line_, int row, float s, float points) {
		uint h = stir(uint(line_) * 7919u + uint(row) * 262147u + 11u);
		float u = 1.25 * sqrt(unit(h)), turn = 6.2831853 * unit(stir(h + 1u)), n = 6.2831853 * floor(points / (9.0 + 9.0 * unit(stir(h + 2u)))) * s;
		return float3(u * cos(turn) + 0.35 * sin(n + turn), u * sin(turn) + 0.35 * sin(n + 2.0 * turn), 0.0);
	}

	// A point of ribbon `line`, at f of the way from this slot to the next: the same smooth line of the water all the way along, so that each piece ends where the
	// next begins. o, e: the places of the slot before and of the one after the next. wide: the trail's spread there, much: its bubbles, age: seconds.
	float3 strand(float slot, float f, int line_, int row, float3 o, float4 a, float4 b, float4 c, float4 d, float3 e, float4 Grid, float4 Look, out float wide, out float much, out float age) {
		float s = (slot + f) / Grid.x, i = 1.0 - f;
		age = lerp(b.x, d.x, f) * 0.02;
		wide = lerp(a.w, c.w, f);
		much = lerp(b.y, d.y, f);
		float grown = (1.0 - exp(-1.6 * age)) * (1.0 + 0.3 * min(age, 5.0)), hold = max(b.w * 0.02, 0.01), up = age - hold * (1.0 - exp(-age / hold));
		float3 g = lane(line_, row, s, Grid.x);
		g = g + gather(g, s, age, Grid.x) * (Look.y * grown);
		if (line_ < 2) g = lerp(g, core(s, float(line_), age, Grid.x).xyz, saturate(age * 3.0 - 0.3));
		float3 p = (o * (i * i * i) + a.xyz * (3.0 * f * f * f - 6.0 * f * f + 4.0) + c.xyz * (3.0 * i * i * i - 6.0 * i * i + 4.0) + e * (f * f * f)) * (1.0 / 6.0) + g * wide;
		float r = lerp(b.z, d.z, f) * 0.01, gone = rise(r) * up / wide;                              // it is the finest of its air, and fades as the rest leaves it
		p.z += rise(r * 0.35) * up;
		much *= exp(-0.02 * gone * gone);
		return p;
	}

	// A quad's middle. a, b: this slot's two texels; c, d: the next slot's. Out: big = radius cm; many = how many bubbles it stands for (0: none);
	// wide = the trail's spread there; crowd = how thick the cloud is there (0..1). some: the share of the mesh's bubbles drawn, each for the more (far away).
	float3 place(int slot, int k, int row, float4 a, float4 b, float4 c, float4 d, float4 Grid, float4 Look, float some, out float big, out float many, out float wide, out float crowd) {
		uint h0 = stir(uint(slot) * 1021u + uint(k) + uint(row) * 262147u + 1u), h1 = stir(h0 + 1u), h2 = stir(h0 + 2u), h3 = stir(h0 + 3u), h4 = stir(h0 + 4u), h5 = stir(h0 + 5u);
		float f = unit(h0), count = b.y;
		float age = lerp(b.x, d.x, f) * 0.02;
		wide = lerp(a.w, c.w, f);
		float r1 = sqrt(-2.0 * log(1.0 - 0.985 * unit(h1))), r2 = sqrt(-2.0 * log(1.0 - 0.985 * unit(h2)));
		// Churned water has an edge: nine in ten stand evenly inside it, the rest are thrown clear of it.
		bool clear_ = unit(h5) >= 0.9;
		if (!clear_) r1 = 1.6 * sqrt(unit(h1));
		float3 g = float3(r1 * cos(6.2831853 * unit(h3)), r1 * sin(6.2831853 * unit(h3)), r2 * cos(6.2831853 * unit(h4)));
		float z = r2 * sin(6.2831853 * unit(h4));                                                    // the fourth of the four: its size
		float shown = max((Grid.y - float(BB_LINES)) * some, 8.0), thick = Look.x * count / (wide * wide);
		crowd = 1.0 - exp(-5.0 * thick);
		float3 p = lerp(a.xyz, c.xyz, f);
		float s = (float(slot) + f) / Grid.x, grown = (1.0 - exp(-1.6 * age)) * (1.0 + 0.3 * min(age, 5.0));
		float hold = max(b.w * 0.02, 0.01), up = age - hold * (1.0 - exp(-age / hold));                // seconds of rising: the turning water holds bubbles at first
		float mm = b.z * 0.01 * exp(0.55 * z);                                                             // the same 0.55 as SPREAD in bubbles.py
		if (clear_) mm *= 1.2 + 1.8 * unit(h1) * unit(h2);                                             // what is thrown clear is what the eddies cannot hold: the big ones
		many = saturate(min(count, shown) - float(k - BB_LINES)) * max(count / shown, 1.0);
		// Half of them stand close round a ribbon's line: the streaks are made of bubbles first, and of haze only behind them
		float along = k % 2 == 0 && !clear_ ? 0.92 * saturate(age * 1.4 - 0.15) : 0.0;
		if (along > 0.0) g = lerp(g, lane(2 + (k / 2) % (BB_LINES / 2 - 2), row, s, Grid.x) + g * (0.10 + 0.25 * unit(h2)), along);
		g = g + gather(g, s, age, Grid.x) * (Look.y * grown * (along > 0.0 ? 1.0 : 0.8 + 0.4 * unit(h5)));
		many *= 0.25 + 3.0 * unit(h2) * unit(h2) * unit(h2);                                         // some catch the light, most do not: a cloud is grain, not milk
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
		p.z += rise(mm) * up * (1.0 - 0.9 * drawn) * (1.0 - 0.5 * along);
		float wind = 0.16 * saturate(mm - 0.8) * saturate(age * 2.0), turn = 6.2831853 * (5.5 * age + unit(h5));
		p.x += wind * cos(turn);
		p.y += wind * sin(turn);
		big = 0.1 * mm * clamp(sqrt(many), 1.0, 1.5);                                                 // one that stands for several is a clump of them
		many *= saturate((Grid.z - p.z) * 0.5);                                                       // at the surface it is gone
		return p;
	}
};
SMBubbles bb;
