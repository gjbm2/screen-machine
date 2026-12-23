// A sea anemone's body and tentacles, worked out afresh for every vertex from four numbers that name it, and not from where the
// mesh has it (which is this same shape, open, in still water: aquarium/tools/make_anemones.py). One unit is a hundredth of the
// open crown's width; the foot is at the origin and +z is up the column.
// Ring: for a tentacle its foot's place across the disc (0 mouth, 1 rim); for the body 0..1 up the column, 1..2 rim to mouth.
// Turn: that place's angle, rad. Along: 0 foot to 1 tip of a tentacle; -1 = the body. Round: angle about the tentacle's axis.
// Dice: four random numbers of the tentacle. Shape: (column's height, disc's radius, tentacle's length, its radius), open;
// Shut: the same four closed; Kind: (how far the disc sinks into the body, how far the whole animal draws down, how high the rim's folds go,
// how many there are); Ball: (the closed body's half width, half height, the foot's radius, how far the water moves the tentacles);
// Rest: (the rock's height above the foot, which the tentacles lie on, how far the foot spreads over it, how wide the closed body stands on it).
// Knob: (the swelling near a tentacle's tip against its shaft, where, how long, where the round end begins).
// Open 0..1, Clock turns, Water (lean of the tentacles along x y now, rad, unit = full), Lag (the swell's angle and direction),
// Touch and Nest: (x, y, strength). Up: gravity's opposite in these axes. Outputs: Nrm; Tell (along, bulb, touched, openness here).
struct ANEMONE {
	float4 shape, shut, kind, ball, knob, rest;
	float open, clock, seed;
	float2 dir, drift;                         // the swell's direction and the steady current, in these axes
	float amp, angle;                          // its strength 0..1 and its phase here, rad
	float3 touch, nest, up;

	// One side closes a little before the other; at both ends they agree.
	float opened(float turn) {
		return saturate(open + 0.55 * open * (1.0 - open) * (0.65 * sin(turn + 6.2831853 * seed) + 0.35 * sin(2.0 * turn + 17.0 * seed)));
	}
	float swell(float lag) { return sin(angle - lag); }
	float tau(float k) { return 6.2831853 * k; }
	float own(float k) { return frac(seed * k); }                                     // one of the animal's own numbers, 0..1

	// How far from round the wall is at height s: an uneven outline, and folds from top to bottom that deepen as it shuts.
	float uneven(float turn, float s, float o) {
		float w = 0.075 * sin(2.0 * turn + tau(own(31.7)) + 1.1 * s) + 0.055 * sin(3.0 * turn + tau(own(57.3)) - 1.6 * s) + 0.030 * sin(5.0 * turn + tau(own(83.1)) + 2.2 * s);
		w += 0.10 * (1.0 - smoothstep(0.0, 0.45, s)) * sin(4.0 * turn + tau(own(41.9)) + 0.8 * sin(3.0 * turn));      // the foot holds on where it can
		float f = 0.5 + 0.5 * sin(11.0 * turn + 1.5 * sin(2.0 * turn + tau(own(23.3))) + 0.9 * sin(3.0 * turn + tau(own(67.9))) + 0.7 * s);
		float crease = 1.0 - f;                                                            // broad backs, narrow valleys
		crease = crease * crease * crease * (0.55 + 0.45 * sin(2.0 * turn + tau(own(13.1))));
		return 1.0 + w * lerp(0.8, 1.0, o) - crease * lerp(0.13, 0.045, o) * smoothstep(0.05, 0.75, s);
	}
	// The foot: the widest part of the lower column, spread over the rock with an uneven edge, thin where it ends.
	float skirt(float turn, float s) {
		float e = 1.0 - smoothstep(0.05, 0.34, s), edge = 0.42 * sin(3.0 * turn + tau(own(29.9))) + 0.34 * sin(5.0 * turn + tau(own(61.7))) + 0.24 * sin(9.0 * turn + tau(own(97.1)));
		return rest.y * e * e * (1.0 + 0.55 * edge + 0.7 * e * e * e * e);              // the last of it a thin lip
	}
	// Nobody stands straight: how far the axis has gone sideways at height z, and the disc with it.
	float2 lean_(float z) {
		float a = tau(own(47.7)), h = z / shape.x;
		return float2(cos(a), sin(a)) * ((1.5 + 6.5 * own(19.9)) * h * abs(h));
	}

	// The body's skin: ring 0..1 the column from the foot to the rim, 1..2 the disc from the rim in to the mouth.
	float3 body(float ring, float turn) {
		float o = opened(turn), c = 1.0 - o;
		float high = lerp(shut.x, shape.x, o), rim = lerp(shut.y, shape.y, smoothstep(0.0, 1.0, o));
		float lobes = sin(kind.w * turn + 9.0 * seed) * 0.62 + 0.38 * sin((kind.w + 2.0) * turn + 23.0 * seed + 0.5 * sin(tau(clock)));
		float folds = lobes * kind.z * lerp(0.10, 1.0, o) * (1.0 + 0.9 * o * c);          // half shut, the rim is at its most crumpled
		rim *= 1.0 + 0.12 * lobes * o;
		float r, z;
		if (ring <= 1.0) {
			float s = ring;
			// open: a stalk that flares into the disc; closed: an egg, turned in over the disc at the top
			float r1 = lerp(ball.z, rim, s * s * (3.0 - 2.0 * s)) - 1.8 * sin(3.14159265 * s), z1 = high * (1.0 - pow(1.0 - s, 1.35)) + folds * s * s * s;
			float from = asin(min(rest.z * ball.z / ball.x, 1.0)), to = 3.14159265 - asin(min(shut.y / ball.x, 1.0)), a = lerp(from, to, s);
			float r2 = ball.x * sin(a), z2 = ball.y * (cos(from) - cos(a)) + folds * s * s * s;
			float w = smoothstep(0.0, 1.0, o);
			r = lerp(r2, r1, w) * uneven(turn, s, o) + skirt(turn, s);
			z = lerp(z2, z1, w);
			// the foot goes on into the rock, which is never flat
			z -= 7.0 * (1.0 - smoothstep(0.0, 0.24, s));
		} else {
			float q = 2.0 - ring, w = smoothstep(0.0, 1.0, o);                              // q: 1 rim .. 0 mouth
			float to = 3.14159265 - asin(min(shut.y / ball.x, 1.0)), from = asin(min(rest.z * ball.z / ball.x, 1.0));
			float top = lerp(ball.y * (cos(from) - cos(to)), high, w), q2 = q * q;
			r = rim * q * lerp(1.0, uneven(turn, 1.0, o), q2);
			// open, the disc is a low dome whose rim hangs in folds; closed, it is drawn down into the body
			float sunk = kind.x * (1.0 - q2 * q2 * q2), dome = -5.0 * (1.0 - q2) + 2.5 * exp(-q2 * 60.0);
			z = top + folds * q2 * q - lerp(sunk, dome, smoothstep(0.0, 0.85, o));
		}
		float2 way = float2(cos(turn), sin(turn));
		// the column gives with the water, the foot does not
		float s1 = saturate(z / shape.x);
		float2 give = (dir * (amp * 3.2 * swell(0.25)) + drift * 1.5) * (s1 * s1 * lerp(0.35, 1.0, o));
		return float3(way * r + give + lean_(z), z - kind.y * c * c + dot(way * r, lean_(shape.x)) * -0.012 * smoothstep(0.5, 1.0, ring));
	}

	// One tentacle: where its axis is, and which way it runs, `along` of the way up.
	void axis(float ring, float turn, float along, float4 dice, out float3 at, out float3 way, out float thick, out float touched) {
		float o = opened(turn);
		float2 out2 = float2(cos(turn), sin(turn));
		float3 foot = body(2.0 - ring, turn);
		float2 crown = foot.xy + out2 * (6.0 * ring * o);
		float2 d1 = crown - touch.xy * 50.0, d2 = crown - nest.xy * 50.0;
		float t1 = touch.z * exp(-dot(d1, d1) / 190.0), t2 = nest.z * exp(-dot(d2, d2) / 130.0);
		touched = saturate(t1);
		// pulled in from the rim's rest length; those in the middle go first and furthest
		float mine = saturate(o * 1.18 - 0.18 * (1.0 - ring) * (1.0 - o) - 0.10 * (1.0 - o) * dice.x);
		float len = lerp(shut.z, shape.z * (0.80 + 0.38 * own(71.3)), mine) * (0.80 + 0.40 * dice.x) * (1.0 - 0.55 * t1) * (1.0 - 0.22 * t2);
		thick = lerp(shut.w, shape.w, mine) * (0.88 + 0.24 * dice.y) * (1.0 + 0.22 * t1);
		// how it stands: up in the middle, laid out over the rim at the edge; closed, all lean in and up through the opening
		float splay = lerp(-0.35 + 0.80 * ring + 1.1 * (dice.w - 0.4) * ring, 1.42 * pow(ring, 1.6), smoothstep(0.05, 0.9, o)) + 0.34 * (dice.y - 0.5);
		float swing = turn + 0.55 * (dice.z - 0.5);
		float3 d0 = float3(cos(swing) * sin(splay), sin(swing) * sin(splay), cos(splay));
		// the water: a tentacle hangs in it, so its tip answers later than its foot, and those in the lee later than those in front
		float lee = 0.55 * dot(crown, dir) / 36.0 + 0.5 * (dice.w - 0.5);
		float soft = lerp(0.45, 1.0, o) * (1.0 - 0.5 * t1);
		// its own slow curling: whole turns of the clock, so that it may wrap
		float n1 = 2.0 + floor(dice.x * 2.99), n2 = 3.0 + floor(dice.w * 3.99);
		float c1 = sin(tau(clock * n1 + dice.y)), c2 = sin(tau(clock * n2 + dice.z));
		float3 side = normalize(cross(d0, float3(-sin(swing), cos(swing), 0.15)));
		float3 flank = cross(side, d0);
		float3 p = foot, w = d0;
		const int N = 6;
		float h = len * along / N;
		for (int k = 0; k < N; k++) {
			float t = (k + 0.5) / N * along;
			float bend = t * (1.6 - 0.6 * t);
			float now = 0.82 * swell(0.35 + lee + 1.05 * t) + 0.18 * sin(3.0 * angle - 2.6 * t - tau(dice.z) * 0.35);
			float3 lean = float3(dir * (amp * now * 1.7 * ball.w) + drift * (0.8 * ball.w), 0.0);
			lean.z = 0.9 * max(-dot(lean, d0), 0.0);          // one that leans into the flow is lifted over, not folded under
			float3 curl = side * (c1 * (0.20 + 0.55 * t) + 0.16 * (dice.z - 0.5)) + flank * (c2 * (0.12 + 0.60 * t));
			float3 away = float3(d1 * (t1 * 0.09) + d2 * (t2 * 0.13), -0.25 * t2);
			w = normalize(d0 + bend * soft * (lean + 0.62 * curl - up * (0.15 + 0.55 * ring)) + away * bend);
			p += w * h;
		}
		// what hangs down to the rock lies on it
		float over = p.z - rest.x - 1.2, held = smoothstep(0.1, 0.5, along);
		float soft2 = sqrt(over * over + 9.0);
		p.z += 0.5 * (soft2 - over) * held;
		w = normalize(float3(w.xy, w.z * lerp(1.0, 0.5 + 0.5 * over / soft2, held)));
		at = p;
		way = w;
	}

	// How thick it is there against its middle: a slim finger, with a swelling near the end that not every tentacle has in full.
	float girth(float along, float4 dice, float o, out float bulb) {
		float b = (along - knob.y) / knob.z;
		bulb = exp(-b * b) * saturate(0.35 + 1.1 * dice.w) * lerp(0.25, 1.0, o);         // drawn in, it goes down
		return 1.12 - 0.34 * along + bulb * knob.x;
	}

	float3 point_(float ring, float turn, float along, float round_, float4 dice, out float3 nrm, out float4 tell) {
		if (along < 0.0) {
			float e = 0.012;
			float r0 = ring < 1.0 ? max(ring - e, 0.0) : max(ring - e, 1.0), r1 = ring < 1.0 ? ring + e : min(ring + e, 1.995);
			float3 du = body(r1, turn) - body(r0, turn), dt = body(min(ring, 1.985), turn + 0.02) - body(min(ring, 1.985), turn - 0.02);
			nrm = normalize(cross(dt, du) + float3(0, 0, 1e-5));
			tell = float4(ring, 0.0, 0.0, opened(turn));
			return body(ring, turn);
		}
		float3 at, w; float thick, touched, bulb;
		// the last ring of the mesh is drawn at 1 and closes the end: a dome of a radius of its own
		float tip = saturate((along - knob.w) / (1.0 - knob.w)), dome = sqrt(max(1.0 - tip * tip, 0.0));
		tell.w = opened(turn);
		axis(ring, turn, along, dice, at, w, thick, touched);
		float r = thick * girth(along, dice, tell.w, bulb) * dome;
		float3 x = normalize(cross(w, float3(-sin(turn), cos(turn), 0.21)));
		float3 y = cross(w, x);
		float3 ringway = x * cos(round_) + y * sin(round_);
		// a swelling's flanks look up and down the tentacle
		float b2, long_ = max(lerp(shut.z, shape.z, tell.w), 1.0), fall = (girth(along + 0.01, dice, tell.w, b2) - girth(along - 0.01, dice, tell.w, b2)) * thick / (0.02 * long_);
		nrm = normalize(ringway * max(dome, 0.02) + w * (tip - clamp(fall, -1.2, 1.2) * dome));
		tell = float4(along, bulb, touched, tell.w);
		return at + ringway * r;
	}
};
