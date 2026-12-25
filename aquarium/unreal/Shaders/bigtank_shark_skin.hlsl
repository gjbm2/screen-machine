// A shark's skin. Inputs: WP, Cam, Fwd, Near; UV (the sheet: along the body from left to right, the flanks' map in the top band, the belly's
// in the middle, the back's below; on an eyeball its own place: towards the tail and up, 1 at its rim); Kind (UV1, as bigtank_shark_move; on an
// eyeball y says which eye: 0 the sand tiger's, 1 the blacktip's); VC (a plain part's colour, as its square root: fins, teeth);
// ColourTex, NormalTex (the relief's slopes), SurfTex (r roughness, g cavity); GrainTex (tileable, slopes); V0 V1 V2 from bigtank_shark_move
// (V2 as long as the animal in metres); Skin (relief, grain, the plain parts' roughness, gain).
// LP: the point at rest in the mesh's own space, cm (the mesh is 100 long); on a fin UV is its own place (x from root to tip, y from the front
// edge to the hind one). Detail (flecks, mottle, fin rays, how much darker the back is: with all four 0 none is worked out); Wet (the skin's specular, the eye's, the eye's
// roughness, 1: the eye drawn as in the photographs). With both left at their defaults the picture is what it was before 24 Dec.
// WearTex, Wear, Seed, Up: the hide's own life, laid on in the round at a place that is this animal's and this side's alone (Seed: the instance's
// number, 0..1; Up: its back's way in the world): bigtank_shark_skin.wear has the sheet. Wear: how strong its marks and its relief, how many rusty
// spots, how uneven the blotches; all 0: none of it.
//
// Why (24 Dec, beside photographs of both sharks under water): (1) under water a skin barely mirrors: its index is close to the water's, so the
// plastic look and the white ring round the eye were the air's specular (0.28, the eye 0.5); (2) a real back is peppered with dark flecks a
// millimetre or three across and clouded at hand's breadth scale, which a 0.6 mm sheet cannot hold crisp at the glass; (3) fins are not flat
// card: fine rays run from root to edge, and the colour is uneven.
struct SHARKSKIN {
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
SHARKSKIN sk;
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
float even = min(length(ddx(WP)), length(ddy(WP))) * @BT_SK_SHEET@ / (100.0 * metres);
if (max(dot(dx, dx), dot(dy, dy)) > 64.0 * even * even) {
	dx = float2(even, 0.0);
	dy = float2(0.0, even);
}
float3 base = lerp(ColourTex.SampleGrad(ColourTexSampler, UV, dx, dy).rgb, VC.rgb * VC.rgb, plain);
float rays = 0.0;
if (Detail.x + Detail.y + Detail.z + Detail.w > 0.0 && eye < 0.5) {
	float3 pm = LP * 0.01 * metres;                                       // metres on the animal, at rest
	float px = max(length(ddx(pm)), length(ddy(pm)));                     // metres to a point of the screen
	float lum = dot(base, float3(0.3, 0.5, 0.2));
	float dark = 1.0 - smoothstep(0.22, 0.42, lum);                       // the back's colour, not the belly's
	if (Wear.z > 0.0) {
		// the sand tiger's back goes over into its belly slowly: within the narrow step above the darkening drew an edge along the flank that the
		// paint does not have. And its gums are flesh (pink: as much blue as green, and more red), not back: by brightness alone they lost up
		// to half their light and went grey, with the gum round each tooth's foot a dark dash (24 Dec)
		dark = 1.0 - smoothstep(0.14, 0.62, lum);
		dark *= 1.0 - smoothstep(0.88, 0.97, base.b / max(base.g, 0.001)) * smoothstep(1.08, 1.20, base.r / max(base.g, 0.001)) * smoothstep(0.10, 0.24, lum);
	}
	// lit from above, a back as pale as the sheet's came out no darker than the shaded belly: the countershading did its work and the animal
	// read as one grey. In the photographs the back stays plainly the darker
	base *= 1.0 - Detail.w * dark;
	float fl = max(sk.fleck(pm * 170.0) * saturate(2.0 - px * 170.0 * 3.0), 0.8 * sk.fleck(pm * 410.0 + 9.1) * saturate(2.0 - px * 410.0 * 3.0));
	float3 pm1 = pm + Seed * float3(37.0, 11.0, 23.0);                    // the clouds and flecks: this animal's own
	base *= 1.0 - Detail.x * (0.08 + 0.92 * dark) * fl * 0.50 * smoothstep(0.30, 0.62, sk.cloud(pm1 * 5.0 + 3.7));     // in drifts, not an even pepper
	float cl = sk.cloud(pm1 * 9.0) - 0.5, fine = sk.cloud(pm1 * 55.0) - 0.5;
	base *= 1.0 + Detail.y * (0.40 + 0.60 * dark) * (0.55 * cl + 0.30 * fine * saturate(2.0 - px * 55.0 * 4.0));      // the belly is the cleaner
	if (plain > 0.5 && UV.y < 0.99) {
		// a fin: rays fan from the root; finer and closer toward the edge
		float fan = UV.y * (90.0 + 60.0 * UV.x) + 2.5 * sk.n3(float3(UV * float2(3.0, 9.0), 1.7));
		float ray = sk.n3(float3(fan, UV.x * 2.0, 4.2)) - 0.5;
		rays = ray * saturate(2.0 - px * 600.0) * smoothstep(0.03, 0.25, UV.x);
		base *= 1.0 + Detail.z * (0.35 * rays + 0.25 * (sk.cloud(float3(UV * float2(5.0, 7.0), 2.0)) - 0.5));
	}
}
// The hide's wear. Two views of one tile, from the side and from above, mixed by which way the hide faces at rest, so no join shows; each side
// of the body reads its own part of the tile, and each animal its own.
float3 worn = 0.0;                  // the marks' slope, in the world
float rough = 0.0;                  // how much rougher
float hide = (1.0 - eye) * (plain > 0.5 ? step(UV.y, 0.99) : 1.0);          // not the eyes, not the teeth
if (Wear.x + Wear.y + Wear.z + Wear.w > 0.0 && hide > 0.5) {
	float3 q = float3(@BT_SK_PIVOT@ - LP.x * 0.01, LP.z * 0.01, LP.y * 0.01);          // aft of the snout, up, to the right: body lengths
	float3 upw = normalize(Up), aft = normalize(V2), right = normalize(cross(upw, -aft));
	float facing = abs(dot(V0, upw));
	float top = smoothstep(0.62, 0.88, facing);
	float2 own = frac(Seed * float2(7.13, 3.71) + (q.z > 0.0 ? float2(0.37, 0.61) : 0.0));
	float4 a = WearTex.Sample(WearTexSampler, q.xy / @BT_SK_WEAR@ + own) - 0.5;
	float4 b = WearTex.Sample(WearTexSampler, q.xz / @BT_SK_WEAR@ + frac(Seed * float2(3.17, 9.31)) + 0.29) - 0.5;
	float2 sa = a.xy * 1.25, sb = b.xy * 1.25;
	// a fin is thin and taut: the body's grain and dents on it read as crumpled paper (24 Dec). From its root outward they die away
	float taut = plain > 0.5 ? lerp(1.0, 0.22, smoothstep(0.02, 0.22, UV.x)) : 1.0;
	worn = (aft * lerp(sa.x, sb.x, top) + upw * sa.y * (1.0 - top) + right * sb.y * top) * Wear.y * taut;
	float3 pq = q + Seed * float3(5.0, 3.0, 7.0);
	// marks lie thick here and thin there: the tile's own repeat along the body never shows the same scar twice alike
	float thick = 0.30 + 1.15 * smoothstep(0.32, 0.66, sk.cloud(pq * 7.0 + 1.3));
	float tone = lerp(a.z, b.z, top) * 2.0 * thick * lerp(0.35, 1.0, taut);
	float pale = smoothstep(0.25, 0.50, dot(base, float3(0.3, 0.5, 0.2)));               // on a pale belly a pale scar hardly shows
	base *= max(1.0 + Wear.x * tone * (tone > 0.0 ? 1.0 - 0.75 * pale : 1.0 - 0.35 * pale), 0.35);
	// blotches a hand to a forearm across: darker and paler, and a little greyer or browner
	float blot = (sk.cloud(pq * float3(9.0, 15.0, 15.0)) - 0.5) * lerp(0.4, 1.0, taut), hue = sk.cloud(pq * float3(6.0, 11.0, 11.0) + 4.4) - 0.5;
	base *= (1.0 + Wear.w * (1.0 - 0.6 * pale) * 1.6 * blot) * (1.0 + Wear.w * 0.5 * hue * float3(1.0, 0.1, -0.9));
	if (Wear.z > 0.0) {
		// the sand tiger's rusty spots: thumbprints and pinheads, ragged, from under the first back fin along the upper and middle flank and out over
		// the tail and the back fins, never on the head or the paired fins (iNaturalist 234346103). Each is the hide's own colour turned to rust, so
		// it is brown on the pale flank and dark on the back; one colour for all of them came out black dots
		float3 ps = q * float3(62.0, 74.0, 74.0) + Seed * float3(71.0, 0.0, 0.0);
		ps += 0.75 * (float3(sk.n3(ps * 1.7), sk.n3(ps * 1.7 + 19.0), sk.n3(ps * 1.7 + 37.0)) - 0.5);
		float3 i = floor(ps), f = frac(ps);
		float3 at = 0.32 + 0.36 * float3(sk.h3(i), sk.h3(i + 17.3), sk.h3(i + 41.7));
		float r = 0.15 + 0.18 * sk.h3(i + 71.1);
		float spot = (1.0 - smoothstep(r * 0.55, r * 1.1, length(f - at))) * step(sk.h3(i + 23.9), saturate(2.0 * sk.cloud(pq * 7.0) - 0.42 + 0.30 * (q.x - 0.45)));
		spot *= smoothstep(0.27, 0.40, q.x) * smoothstep(-0.050, -0.022, q.y + 0.03 * smoothstep(0.75, 0.90, q.x));
		base *= lerp(1.0, float3(0.52, 0.31, 0.20), saturate(Wear.z * (0.38 + 0.36 * sk.h3(i + 5.5))) * spot);
	}
	rough = lerp(a.w, b.w, top) * lerp(0.4, 1.0, taut) + 0.55 * blot;
}
float eyeIn = 1.0, eyeNew = 0.0;
if (eye > 0.5 && Wet.w > 0.5) {
	// As the photographs have it under water (third round: a flat ringed disc was the first thing that said "drawn"): the eye lies sunk in a
	// socket. The eyeball's outer ring is drawn as the socket's skin, falling into shade towards the eye; the eye itself is the smaller disc
	// inside it: a dull iris, darker at its rim, a small pupil, the brow's shade over its upper part (the light is from above), no white.
	bool pale = Kind.y < 0.5;
	float disc = pale ? 0.78 : 0.82;      // (a wider, darker socket made a target of it: a dark moat round a dot)
	float2 e = UV / disc;
	float qe = length(e);
	float pupil = length(e / (pale ? float2(0.21, 0.27) : float2(0.17, 0.62)));
	float3 iris = pale ? float3(0.27, 0.25, 0.165) : float3(0.30, 0.275, 0.18);
	float streak = sk.n3(float3(atan2(e.y, e.x) * 9.0, qe * 3.0, 0.5));
	float3 ball = iris * (0.70 + 0.6 * streak) * (1.0 - 0.55 * smoothstep(0.45, 1.0, qe)) * (0.02 + 0.98 * smoothstep(0.85, 1.15, pupil));
	ball *= lerp(1.0, 0.28, smoothstep(-0.20, 0.70, e.y));
	float3 socket = (pale ? float3(0.120, 0.083, 0.048) : float3(0.160, 0.110, 0.062)) * (0.42 + 0.58 * smoothstep(1.0, 1.0 / disc, qe));
	if (pale) {      // the sand tiger's: a dark groove, then an uneven lid, paler below and in front than above (photographs, as bigtank_shark._eyes)
		float turn = atan2(e.y, e.x), lidAt = (qe - 1.13) / 0.075, groove = (qe - 1.02) / 0.05;
		float lid = exp(-lidAt * lidAt) * saturate(0.30 - 0.55 * sin(turn + 0.5) + 0.22 * sin(3.0 * turn + 1.0) + 0.14 * sin(7.0 * turn));
		socket *= 1.0 - 0.45 * exp(-groove * groove) + 1.5 * lid;
	}
	eyeIn = 1.0 - smoothstep(0.88, 1.06, qe);
	eyeNew = 1.0;
	base = lerp(socket, ball, eyeIn) + 0.004;
}
else if (eye > 0.5) {
	// drawn here from its own place, as sharp as the screen however few of its points are left (painted on its points it came out a pale
	// blob): bigtank_shark._eyes without the painted glint. The sand tiger's: small, pale, a pinprick of a pupil; the blacktip's: ringed, an upright slit
	bool pale = Kind.y < 0.5;
	float q = length(UV);
	float pupil = length(UV / (pale ? float2(0.24, 0.34) : float2(0.40, 0.70)));
	base = (pale ? float3(0.42, 0.40, 0.27) : float3(0.36, 0.33, 0.22)) * (1.0 - 0.35 * smoothstep(0.45, 0.80, q))
		* (0.03 + 0.97 * smoothstep(0.88, 1.12, pupil)) * (1.0 - (pale ? 0.60 : 0.90) * smoothstep(0.80, 0.90, q)) + 0.015;
}
base *= Skin.w;
float3 surf = SurfTex.SampleGrad(SurfTexSampler, UV, dx, dy).rgb;
float3 ts = UnpackNormalMap(NormalTex.SampleGrad(NormalTexSampler, UV, dx, dy)).xyz;
float2 tiles = float2(@BT_SK_GRAIN@);
float3 gr = UnpackNormalMap(GrainTex.SampleGrad(GrainTexSampler, UV * tiles, dx * tiles, dy * tiles)).xyz;
// x: the slope along the body, y: across the map (up the flank, or to the right over the belly and the back)
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - plain;
float3 n = normalize(V0 - V2 / metres * slope.x - V1 * slope.y - (worn - V0 * dot(worn, V0))) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
Nrm = n;
// an eye: wet, but not a mirror (at 0.08 it showed the lamps and the bright water over its whole dome)
// (the sunk eye of the third round: its front is smooth and catches one tight glint; the socket round it is skin)
Rough = eye > 0.5 ? lerp(Wet.z, lerp(0.62, 0.20, eyeIn), eyeNew) : lerp(surf.r, Skin.z, plain) + 0.08 * rays * Detail.z;
// a live hide under water has hardly a highlight, and what there is is broad and broken: rough all over, and unevenly
if (hide > 0.5 && Wear.x > 0.0) Rough = clamp(Rough + 0.14 + 0.55 * rough, 0.48, 0.95);
Spec = (eye > 0.5 ? lerp(Wet.y, lerp(Wet.x, 0.14, eyeIn), eyeNew) : Wet.x) * loss.g;
Ao = lerp(surf.g, 1.0, plain);
// A silver fish (Sheen: how much, its flank's roughness, the map's brightness from which it is silver; the sharks give none and keep their
// picture): its flank is a mirror, not paint. White paint under the lamps read as white fish; a mirror takes the water's colour and flashes
// when it turns to the lamps. Where the map is pale it is metal with its own tight roughness; the dark back stays pigment.
float silver = Sheen.x * smoothstep(Sheen.z, Sheen.w, dot(base, float3(0.3, 0.6, 0.1))) * (1.0 - plain) * (1.0 - eye);
Metal = 0.75 * silver;
Glow = 0.0;
Rough = lerp(Rough, Sheen.y, saturate(silver / max(Sheen.x, 0.001)));
if (silver > 0.0) {
	// A mirror needs something to mirror (fourth round: metal with only the scene's dim reflections read as flat grey toys). What a mirror
	// scale returns from this tank by where it faces, as the reef's fish have it (fish_skin.hlsl): level, the water's blue, so the flank melts
	// into it; rolled up a little, the lit water under the lamps and the surface; rolled down, the dark below. The lamps' own flash stays the
	// lit specular's, so it carries the lamps' moving light.
	// The mirror's plates stand upright in the fish's OWN frame (Up: its back's direction in the world), whatever the body's curve: so a level
	// fish shows the water beside it over its whole flank, and one that rolls a few degrees shows the lit water above, or the dark below, the
	// whole side at once. (Flattened against the world's up, as the reef's, a roll changed nothing; not flattened, every fish wore the same
	// pale band: 2 between the 10th and 90th fish of forty where the photographs have 9.)
	float3 v = normalize(Cam - WP), up = normalize(Up);
	float3 r = reflect(-v, normalize(n - up * dot(n, up) * 0.85));
	float3 room = bt.veil(r) + float3(0.55, 0.85, 1.0) * (6.0 * smoothstep(0.04, 0.42, r.z) * (0.35 + 0.65 * bt.lamps(WP.xy * 0.01)) * bt.front(WP.x * 0.01));
	float3 stain = saturate(base * 1.5 / max(dot(base, float3(0.2126, 0.7152, 0.0722)) * 1.5, 0.05));
	Glow = room * lerp(1.0, stain, 0.5) * (0.85 * silver) * loss;
	base *= 1.0 - 0.70 * silver;      // (at 0.55 the lamps on the pale paint evened the school out: 2.7 between the 10th and 90th fish, the photographs' 9)
}
return saturate(base * loss);
