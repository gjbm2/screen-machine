// A Christmas tree worm (Spirobranchus): two spiral crowns, the lid and the mouth of the tube, worked out for every vertex from the numbers
// that name it. One unit is a hundredth of the crown's height; the origin is the tube's mouth on the coral's face, +z out of the coral.
// The same text is compiled as C++ for the mesh, the previews and the tests (aquarium/tools/assets_treeworm.py): change the shape here only.
// Part: 0 a crown, 1 its stem, 2 the tube, 3 the lid. T: 0 the lowest whorl .. 1 the top (tube: up the wall; lid: along it). U: 0 stem .. 1 the feather's tip.
// Dice: (which crown 0 1, two chances of the feather). Hid: 0 out .. 1 in: first the feathers fold up round the stem, then the bundle goes down
// the tube; the same way back, so that what comes out is a closed brush which then opens.
struct WORM {
	float hid, seed, form;
	float2 dir;                                // the swell's direction in these axes
	float amp, angle;                          // its strength 0..1 and its phase here, rad

	float own(float k) { return frac(seed * k); }
	float3 mix3(float3 a, float3 b, float t) { return a + (b - a) * t; }

	// The two stems lean apart; going down the one tube they come together and straighten.
	float3 lean(float side, float3 p, float sink, inout float3 n) {
		float s = side < 0.5 ? -1.0 : 1.0, together = smoothstep(0.0, 0.45, sink);
		float a = s * (0.40 + 0.16 * own(47.7)) * (1.0 - together), b = 0.22 * (own(83.1 + side) - 0.5) * (1.0 - together);
		float ca = cos(a), sa = sin(a), cb = cos(b), sb = sin(b);
		p = float3(p.x * ca + p.z * sa, p.y, p.z * ca - p.x * sa);
		p = float3(p.x, p.y * cb + p.z * sb, p.z * cb - p.y * sb);
		n = float3(n.x * ca + n.z * sa, n.y, n.z * ca - n.x * sa);
		n = float3(n.x, n.y * cb + n.z * sb, n.z * cb - n.y * sb);
		p.x += s * lerp(9.0, 2.5, together);
		p.z -= 118.0 * sink;
		// the water moves the feathers a little, the stem's foot not at all
		float z = saturate(p.z / 100.0), give = 7.0 * amp * z * sqrt(z) * (1.0 - hid) * sin(angle + 0.5 * side);
		p.x += dir.x * give; p.y += dir.y * give;
		return p;
	}

	// Where a point of a crown is: how far round and out from its stem, and how high, before the stem's lean.
	float3 crown(float side, float t, float u, float2 dice, out float3 nrm) {
		float turns = 4.4 + 1.5 * own(31.7), hand = side < 0.5 ? 1.0 : -1.0;
		float h = saturate(hid + 0.30 * hid * (1.0 - hid) * (dice.x - 0.5));
		float fold = smoothstep(0.0, 0.55, h), sink = smoothstep(0.25, 1.0, hid);
		float round_ = hand * 6.2831853 * turns * t + 6.2831853 * own(57.3) + 0.10 * (dice.y - 0.5) * u;
		// a cone, widest a little above its foot, the top a small tuft
		float wide = (46.0 * pow(max(1.0 - t, 0.0), 0.80) + 9.0) * lerp(0.62, 1.0, smoothstep(0.0, 0.10, t));
		wide *= (0.90 + 0.22 * own(13.1)) * (0.90 + 0.20 * dice.x);
		// each feather stands out nearly level low down, steeper at the top, and its tip turns up
		float rise = lerp(0.02, 0.62, t * t) + 0.42 * u * u;
		rise = lerp(rise, 1.46, fold);
		float reach = 3.0 + wide * u * lerp(1.0, 0.72, fold);
		float out_ = 2.6 + (reach - 2.6) * cos(rise), up = (reach - 2.6) * sin(rise);
		out_ = lerp(out_, 2.6 + 4.6 * u * (1.2 - t), fold);
		float stem = lerp(7.0 + 84.0 * t, 5.0 + 46.0 * t, fold);
		float3 way = float3(cos(round_), sin(round_), 0.0);
		// the sheet of feathers looks up and out; folded, only out
		nrm = normalize(way * lerp(0.55, 1.0, fold) + float3(0, 0, lerp(0.85, 0.15, fold)));
		return lean(side, float3(way.x * out_, way.y * out_, stem + up), sink, nrm);
	}
	float3 point_(float part, float t, float u, float3 dice, out float3 nrm) {
		if (part < 0.5) return crown(dice.x, t, u, float2(dice.y, dice.z), nrm);
		float a = 6.2831853 * u;
		float3 way = float3(cos(a), sin(a), 0.0);
		if (part < 1.5) {                                                                  // the stem, a thin spire
			float fold = smoothstep(0.0, 0.55, hid), r = 3.4 * (1.0 - 0.75 * t);
			nrm = way;
			return lean(dice.x, float3(way.x * r, way.y * r, lerp(94.0, 52.0, fold) * t), smoothstep(0.25, 1.0, hid), nrm);
		}
		if (part < 2.5) {                                                                  // the tube: skirt, lip, and the dark inside just under it
			float w = 1.0 + 0.13 * sin(2.0 * a + 9.0 * seed) + 0.08 * sin(3.0 * a + 31.0 * seed);
			float r, z;
			if (t < 0.2) { r = 33.0; z = -14.0; nrm = normalize(way + float3(0, 0, 0.9)); }
			else if (t < 0.5) { r = 21.0; z = 6.5; nrm = normalize(way * 0.5 + float3(0, 0, 0.9)); }
			else if (t < 0.8) { r = 15.5; z = 5.5; nrm = normalize(way * -0.4 + float3(0, 0, 0.9)); }
			else { r = 0.0; z = 2.0; nrm = float3(0, 0, 1); }
			return float3(way.x * r * w, way.y * r * w, z + (r > 1.0 ? 2.0 * sin(a + 17.0 * seed) : 0.0));
		}
		// the lid: a disc on a stalk beside the crowns; when they are in, it lies in the mouth of the tube
		float in_ = smoothstep(0.45, 1.0, hid), s = own(23.3) < 0.5 ? -1.0 : 1.0, tip = 1.0 * lerp(0.95, 0.0, in_);
		float3 c = float3(0.0, s * lerp(27.0, 0.0, in_), lerp(30.0, 6.0, in_));
		float3 axis = float3(0.0, s * sin(tip), cos(tip)), e = float3(1, 0, 0), f = float3(0.0, cos(tip), -s * sin(tip));
		if (t < 0.25) {                                                                    // its stalk, a strip
			nrm = normalize(float3(0, s, 0.2));
			float3 foot = float3(0.0, s * 5.0 * (1.0 - in_), 0.0), at = mix3(foot, c, dice.y);
			return at + e * ((u - 0.5) * 7.0);
		}
		float r = t < 0.5 ? 0.0 : t < 0.8 ? 12.5 : 9.0;
		nrm = normalize(axis + (e * cos(a) + f * sin(a)) * (r > 0.0 ? 0.5 : 0.0));
		return c + (e * cos(a) + f * sin(a)) * r + axis * (t < 0.5 ? 2.2 : t < 0.8 ? 0.0 : 9.0 * dice.y);
	}

	// Its colour (linear) and, in w, how much light gets there. Colour forms after photographs: see handover/small-animals.md.
	float4 skin(float part, float t, float u, float3 dice) {
		float f = floor(form + 0.5);
		float3 a, b, c;                            // near the stem, the feather, its tip
		float band = 0.0;
		if (f < 0.5) { a = float3(.86, .42, .07); b = float3(.80, .40, .010); c = float3(.86, .55, .030); }               // yellow
		else if (f < 1.5) { a = float3(.50, .55, .66); b = float3(.010, .075, .48); c = float3(.020, .15, .62); }          // cobalt, a pale heart
		else if (f < 2.5) { a = float3(.78, .72, .62); b = float3(.030, .018, .020); c = float3(.075, .050, .050); band = 1.0; }  // nearly black, barred white
		else if (f < 3.5) { a = float3(.80, .55, .38); b = float3(.74, .16, .030); c = float3(.82, .30, .11); }            // orange
		else if (f < 4.5) { a = float3(.80, .74, .62); b = float3(.76, .68, .50); c = float3(.84, .56, .06); }             // cream, tipped yellow
		else if (f < 5.5) { a = float3(.72, .30, .28); b = float3(.30, .012, .030); c = float3(.66, .40, .38); band = 0.5; }   // wine red, tipped white
		else if (f < 6.5) { a = float3(.74, .60, .34); b = float3(.40, .24, .022); c = float3(.17, .085, .015); band = 0.7; }    // old gold, barred dark
		else { a = float3(.62, .16, .10); b = float3(.50, .53, .56); c = float3(.78, .78, .76); }                          // grey-white, a red heart
		float self = 0.82 + 0.34 * own(77.3);
		if (part < 0.5) {
			float3 k = mix3(mix3(a, b, smoothstep(0.05, 0.42, u)), c, smoothstep(0.55, 1.0, u));
			// bars: some feathers are pale from stem to tip, in clumps round the whorl
			float bar = smoothstep(0.45, 0.70, sin(6.2831853 * t * (17.0 + 6.0 * own(19.9))) * 0.75 + 0.9 * (dice.z - 0.5));
			k = mix3(k, a, 0.85 * band * bar);
			float ao = lerp(0.30, 1.0, smoothstep(0.0, 0.85, u)) * lerp(0.72, 1.0, smoothstep(0.0, 0.5, t));
			k = k * (self * (0.86 + 0.28 * dice.y));
			return float4(k.x, k.y, k.z, lerp(ao, 0.55, 0.5 * smoothstep(0.1, 0.6, hid)));
		}
		if (part < 1.5) { a = a * self; return float4(a.x, a.y, a.z, 0.55); }
		if (part < 2.5) {
			if (t > 0.8) return float4(.020, .014, .012, 0.3);
			float3 k = mix3(float3(.20, .15, .10), float3(.46, .36, .31), smoothstep(0.1, 0.45, t));
			k = k * (0.75 + 0.4 * own(61.7));
			return float4(k.x, k.y, k.z, t > 0.5 ? 0.6 : 1.0);
		}
		float3 k = t < 0.25 ? float3(.55, .30, .22) : t < 0.5 ? float3(.66, .52, .46) : t < 0.8 ? float3(.62, .20, .24) : float3(.70, .52, .42);
		return float4(k.x, k.y, k.z, 0.85);
	}
};
