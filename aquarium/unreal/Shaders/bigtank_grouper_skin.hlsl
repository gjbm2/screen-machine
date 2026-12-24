// The giant grouper's skin: the sharks' (bigtank_shark_skin.hlsl) with its own eye, its fins' rays, the slime's sheen and its wear.
// Inputs: WP, Cam, Fwd, Near; UV (the sheet, as the sharks'; on a fin its own place: x from root to edge, y from the front edge to the hind one;
// on an eyeball its own place: towards the tail and up, 1 at its rim); Kind (UV1: x 0 skin, 1 a plain part, 2 an eyeball; y 1 on the flanks);
// VC (a plain part's colour, as its square root); ColourTex, NormalTex (the relief's slopes), SurfTex (r roughness, g cavity); GrainTex
// (tileable, slopes); V0 V1 V2 from bigtank_grouper_move (V2 as long as the animal in metres); Skin (relief, grain, the plain parts' roughness,
// gain); LP: the point at rest in the mesh's own space, cm; Detail (pale flecks and scars, mottle, fin rays, how much darker the back is);
// Wet (the skin's specular, the eye's, the eye's roughness, the slime: how much smoother and brighter the skin is where it faces away; and how
// much of the lamps' light comes through a fin: twice this). The shading is two-sided foliage's, as the turtle's and the fusilier's.
//
// Why, beside photographs of giant groupers in tanks: (1) the skin is slimy, not dry like a shark's: a soft sheen along the back and the
// head's upper edge under the lamps, none of a mirror; (2) the mottling goes on below what a 0.4 mm sheet holds: fine pale freckles and a
// cloudy unevenness at every size; (3) an old fish is marked: pale scratches along the flanks, nicked fin edges; (4) the eye is small, set in a
// socket, a golden-brown iris with a thin bright ring round a round pupil, shaded from above by the brow; (5) the fins are rayed and uneven.
struct GROUPERSKIN {
	float h3(float3 p) { p = frac(p * 0.1031); p += dot(p, p.zyx + 31.32); return frac((p.x + p.y) * p.z); }
	float n3(float3 p) {
		float3 i = floor(p), f = frac(p);
		f = f * f * (3.0 - 2.0 * f);
		return lerp(lerp(lerp(h3(i), h3(i + float3(1, 0, 0)), f.x), lerp(h3(i + float3(0, 1, 0)), h3(i + float3(1, 1, 0)), f.x), f.y),
			lerp(lerp(h3(i + float3(0, 0, 1)), h3(i + float3(1, 0, 1)), f.x), lerp(h3(i + float3(0, 1, 1)), h3(i + float3(1, 1, 1)), f.x), f.y), f.z);
	}
	float cloud(float3 p) { return n3(p) * 0.5 + n3(p * 2.03 + 7.1) * 0.3 + n3(p * 4.01 + 3.3) * 0.2; }
	// one dot to a cell, well inside it, of its own size: the skin cuts some through the middle and some near the edge, most not at all
	float fleck(float3 p) {
		float3 i = floor(p), f = frac(p);
		float3 at = 0.25 + 0.5 * float3(h3(i), h3(i + 17.3), h3(i + 41.7));
		float r = 0.08 + 0.17 * h3(i + 71.1) * h3(i + 5.5);
		return (1.0 - smoothstep(r * 0.55, r, length(f - at))) * step(0.42, h3(i + 23.9));        // most cells have none
	}
};
GROUPERSKIN sk;
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float plain = step(0.5, Kind.x), eye = step(1.5, Kind.x);
// The sheet's steps from one point of the screen to the next are given, not left to the sampler. The sheet's bands meet on the animal where they
// lie far apart on the sheet, and the plain parts and the eyes are not on it at all; between two such neighbours on the screen the place read
// jumps, a sampler left to itself takes the jump for distance and reads the sheet's smallest copy: its average colour, as a line one point
// wide along every join (24 Dec, the first still: pale dashes along the sand tiger's flank, where the back is darker than the average).
// So: the screen's own steps, unless they are more than this skin could make at its size, and then what unbroken skin makes here.
// What unbroken skin makes is taken from the SMALLER of the pixel's two steps in the world (as the manta's shader, 24 Dec): on the animal's
// outline the larger one is the jump to the water behind, which read the sheet's average there and gave the rim pale teeth at distance.
float metres = max(length(V2), 1e-3);
float2 dx = ddx(UV), dy = ddy(UV);
float even = min(length(ddx(WP)), length(ddy(WP))) * @BT_GR_SHEET@ / (100.0 * metres);
if (max(dot(dx, dx), dot(dy, dy)) > 64.0 * even * even) {
	dx = float2(even, 0.0);
	dy = float2(0.0, even);
}
float3 base = lerp(ColourTex.SampleGrad(ColourTexSampler, UV, dx, dy).rgb, VC.rgb * VC.rgb, plain);
float rays = 0.0, scar = 0.0;
if (Detail.x + Detail.y + Detail.z + Detail.w > 0.0 && eye < 0.5) {
	float3 pm = LP * 0.01 * metres;                                       // metres on the animal, at rest
	float px = max(length(ddx(pm)), length(ddy(pm)));                     // metres to a point of the screen
	float lum = dot(base, float3(0.3, 0.5, 0.2));
	float dark = 1.0 - smoothstep(0.22, 0.42, lum);                       // the back's colour, not the belly's
	// lit from above, a back as pale as the sheet's came out no darker than the shaded belly: the countershading did its work and the animal
	// read as one grey. In the photographs the back stays plainly the darker
	base *= 1.0 - Detail.w * dark;
	float fl = max(sk.fleck(pm * 170.0) * saturate(2.0 - px * 170.0 * 3.0), 0.8 * sk.fleck(pm * 410.0 + 9.1) * saturate(2.0 - px * 410.0 * 3.0));
	base *= 1.0 + Detail.x * (0.25 + 0.75 * dark) * fl * 0.90 * smoothstep(0.30, 0.62, sk.cloud(pm * 5.0 + 3.7));     // pale freckles, in drifts
	if (plain < 0.5) {
		// old scratches: thin pale lines a hand or two long, mostly along the body, a few to a flank
		float3 sc = pm * float3(90.0, 90.0, 5.0) + 3.0 * sk.n3(pm * 2.2 + 5.0);
		float line_ = abs(sk.n3(sc) - 0.5);
		scar = (1.0 - smoothstep(0.004, 0.012, line_)) * smoothstep(0.62, 0.74, sk.cloud(pm * 2.6 + 11.0)) * saturate(2.0 - px * 600.0);
		base = lerp(base, float3(0.30, 0.28, 0.24), 0.55 * Detail.x * scar);
	}
	float cl = sk.cloud(pm * 9.0) - 0.5, fine = sk.cloud(pm * 55.0) - 0.5;
	base *= 1.0 + Detail.y * (0.40 + 0.60 * dark) * (0.55 * cl + 0.30 * fine * saturate(2.0 - px * 55.0 * 4.0));      // the belly is the cleaner
	if (plain > 0.5 && UV.y < 0.99) {
		// a fin: rays fan from the root; finer and closer toward the edge
		float fan = UV.y * (70.0 + 40.0 * UV.x) + 2.5 * sk.n3(float3(UV * float2(3.0, 9.0), 1.7));
		float ray = sk.n3(float3(fan, UV.x * 2.0, 4.2)) - 0.5;
		rays = ray * saturate(2.0 - px * 600.0) * smoothstep(0.03, 0.25, UV.x);
		base *= 1.0 + Detail.z * (1.10 * rays + 0.25 * (sk.cloud(float3(UV * float2(5.0, 7.0), 2.0)) - 0.5));
		// black spots, crowding and running together toward the edge; none at the root, which wears the body's skin
		float2 fp = UV * float2(9.0, 13.0) + 0.6 * sk.n3(float3(UV * 4.0, 8.8));
		float spots = max(sk.fleck(float3(fp, 3.3)), sk.fleck(float3(fp * 1.7 + 5.1, 6.1)) * smoothstep(0.35, 0.9, UV.x));
		base *= 1.0 - 0.85 * Detail.z * spots * smoothstep(0.08, 0.30, UV.x);
	}
}
float eyeIn = 0.0;
if (eye > 0.5) {
	// The eye lies sunk in a socket: the eyeball's outer ring is drawn as the socket's skin, falling into shade towards the eye; the eye itself
	// is the smaller disc inside it: a golden-brown iris, streaked, darker at its rim, a thin bright ring round a round pupil, the brow's shade
	// over its upper part (the light is from above), no white.
	float disc = 0.80;
	float2 e = UV / disc;
	float qe = length(e);
	float pupil = length(e / float2(0.36, 0.33));
	float streak = sk.n3(float3(atan2(e.y, e.x) * 11.0, qe * 3.0, 0.5));
	float3 ball = float3(0.50, 0.35, 0.11) * (0.65 + 0.7 * streak) * (1.0 - 0.50 * smoothstep(0.55, 1.0, qe));
	ball = lerp(ball, float3(0.62, 0.50, 0.22), 0.8 * (1.0 - smoothstep(0.0, 0.16, abs(pupil - 1.16))));
	ball *= 0.02 + 0.98 * smoothstep(0.90, 1.10, pupil);
	ball *= lerp(1.0, 0.50, smoothstep(0.0, 0.85, e.y));
	float3 socket = float3(0.085, 0.070, 0.052) * (0.40 + 0.60 * smoothstep(1.0, 1.0 / disc, qe));
	eyeIn = 1.0 - smoothstep(0.88, 1.06, qe);
	base = lerp(socket, ball, eyeIn) + 0.004;
}
// the inside of the mouth: what lies between the two lips is one narrow strip of the mesh, which an opening jaw stretches into a sheet from lip
// to lip. It is the jaw's weight between none and all, in front of the joint and on the mouth's line (the throat below it takes a part of the jaw's swing too, and is skin): dark, as the hole it stands for
float gap = 0.0;
if (plain < 0.5) {
	float3 m = float3(@BT_GR_MOUTH@);
	float ms = -LP.x * 0.01 + @BT_GR_PIVOT@, my = LP.z * 0.01;
	float full = 1.0 - smoothstep(@BT_GR_JOINT@ - 0.05, @BT_GR_JOINT@, ms);
	float w = VC.a / max(full, 0.2);
	gap = smoothstep(0.02, 0.07, w) * (1.0 - smoothstep(0.93, 0.985, w)) * step(ms, m.x) * smoothstep(-0.016, -0.010, my - lerp(m.y, m.z, saturate(ms / m.x)));
	base = lerp(base, float3(0.012, 0.007, 0.006), gap);
}
base *= Skin.w;
float3 surf = SurfTex.SampleGrad(SurfTexSampler, UV, dx, dy).rgb;
float3 ts = UnpackNormalMap(NormalTex.SampleGrad(NormalTexSampler, UV, dx, dy)).xyz;
float2 tiles = float2(@BT_GR_GRAIN@);
float3 gr = UnpackNormalMap(GrainTex.SampleGrad(GrainTexSampler, UV * tiles, dx * tiles, dy * tiles)).xyz;
// x: the slope along the body, y: across the map (up the flank, or to the right over the belly and the back)
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - plain;
float3 n = normalize(V0 - V2 / metres * slope.x - V1 * slope.y) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
Nrm = n;
// the slime: where the skin turns away from the eye it is smoother and catches more (a soft sheen along the back's edge under the lamps)
float3 v = normalize(Cam - WP);
float graze = pow(1.0 - saturate(dot(n, v)), 3.0);
// a fin's root is still skin: it goes over into the fin along its first third (at the tail the change stood as a line)
float finned = plain * smoothstep(0.05, 0.40, UV.x);
float skinRough = saturate(lerp(lerp(surf.r, 0.42, plain), Skin.z, finned) + 0.08 * rays * Detail.z + 0.10 * scar - Wet.w * (0.10 + 0.25 * graze) * (1.0 - plain));
Rough = eye > 0.5 ? lerp(0.62, Wet.z, eyeIn) : lerp(skinRough, 0.9, gap);
// (a fin is a flat plate: with the skin's specular the side fin, held at 45 degrees under the lamps, was one white glare)
Spec = (eye > 0.5 ? lerp(Wet.x, Wet.y, eyeIn) : Wet.x * lerp(1.0 + 1.5 * Wet.w * graze, 0.35, finned)) * loss.g * (1.0 - 0.95 * gap);
Ao = lerp(surf.g, 1.0, plain);
// a fin is a membrane: the lamps come through it (without it every upright fin was a black card against the water)
Sss = base * loss * (plain * (1.0 - eye) * Wet.w * 2.0);
return saturate(base * loss);
