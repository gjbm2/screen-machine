// The giant grouper's skin: the sharks' (bigtank_shark_skin.hlsl) with its own eye and its fins, which are on the sheet too.
// Inputs: WP, Cam, Fwd, Near; UV (the sheet, as the sharks'; every fin has its map in the strip beyond the body's end, bigtank_grouper_fins.py;
// on an eyeball its own place: towards the tail and up, 1 at its rim); Kind (UV1: x 0 skin, 1 a plain part, 2 an eyeball; y 1 on the flanks, on a fin its number);
// VC (a plain part's colour, as its square root; on a fin r how far out from its root, likewise); ColourTex, NormalTex (the relief's slopes), SurfTex
// (r roughness, g cavity, b on a fin how much light comes through); GrainTex
// (tileable, slopes); V0 V1 V2 from bigtank_grouper_move (V2 as long as the animal in metres); Skin (relief, grain, the plain parts' roughness,
// gain); LP: the point at rest in the mesh's own space, cm; Detail (-, the fine unevenness, the relief of the fins' rays, -);
// Wet (the skin's specular, the eye's, the eye's roughness, how much of the lamps' light comes through a fin's web); Clock seconds, Seed the
// animal's own number, Turn how hard its side fins turn it (-1..1): the eyes' looking about. The shading is two-sided foliage's.
//
// Why, beside photographs of giant groupers in tanks: (1) it is dull, rough and dirty-looking: no sheen anywhere (three rounds of stills had one, and
// it was plastic); (2) its patches have hard edges down to a centimetre, on the body; on the fins they are thin broken
// streaks along the rays; (3) the eye is small, sunk in a turret of skin (the mesh has it), nearly all dark; (4) the rays of its fins stand as ridges, darker between.
struct GROUPERSKIN {
	float h3(float3 p) { p = frac(p * 0.1031); p += dot(p, p.zyx + 31.32); return frac((p.x + p.y) * p.z); }
	float n3(float3 p) {
		float3 i = floor(p), f = frac(p);
		f = f * f * (3.0 - 2.0 * f);
		return lerp(lerp(lerp(h3(i), h3(i + float3(1, 0, 0)), f.x), lerp(h3(i + float3(0, 1, 0)), h3(i + float3(1, 1, 0)), f.x), f.y),
			lerp(lerp(h3(i + float3(0, 0, 1)), h3(i + float3(1, 0, 1)), f.x), lerp(h3(i + float3(0, 1, 1)), h3(i + float3(1, 1, 1)), f.x), f.y), f.z);
	}
	float cloud(float3 p) { return n3(p) * 0.5 + n3(p * 2.03 + 7.1) * 0.3 + n3(p * 4.01 + 3.3) * 0.2; }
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
float fin = plain * (1.0 - eye) * step(1.5, Kind.y), sheet = max(1.0 - plain, fin);      // sheet: it is on the sheet
float3 base = lerp(VC.rgb * VC.rgb, ColourTex.SampleGrad(ColourTexSampler, UV, dx, dy).rgb, sheet);
float3 pm = LP * 0.01 * metres;                                               // metres on the animal, at rest
float px = max(length(ddx(pm)), length(ddy(pm)));                             // metres to a point of the screen
if (eye < 0.5) {
	// finer than the sheet holds: grit, and a cloudy unevenness
	float cl = sk.cloud(pm * 9.0) - 0.5, fine = sk.cloud(pm * 700.0) - 0.5;
	base *= 1.0 + Detail.y * (0.35 * cl + 0.45 * fine * saturate(2.0 - px * 700.0 * 3.0));
}
float eyeIn = 0.0;
if (eye > 0.5) {
	// The eye, sunk in its turret: nearly all pupil, a narrow brown and gold ring round it, the lid's shade over its upper part. It lives: it looks
	// somewhere, holds that for a second or two, and flicks to somewhere else (both eyes together), and it looks into a turn.
	float beat = Clock * 0.45 + Seed * 37.0, n0 = floor(beat), f = saturate(frac(beat) * 14.0);
	float2 was = float2(sk.h3(float3(n0 - 1.0, 3.1, Seed * 9.0)), sk.h3(float3(n0 - 1.0, 7.7, Seed * 9.0))), now = float2(sk.h3(float3(n0, 3.1, Seed * 9.0)), sk.h3(float3(n0, 7.7, Seed * 9.0)));
	float2 look = (lerp(was, now, f * f * (3.0 - 2.0 * f)) - 0.5) * float2(0.26, 0.16);
	look.x = (look.x + 0.16 * clamp(Turn, -1.0, 1.0)) * (LP.y > 0.0 ? 1.0 : -1.0);      // both eyes swing the same way round
	float2 e = UV - look;
	float qe = length(e), rim = length(UV);
	float pupil = length(e / float2(0.62, 0.58));
	float streak = sk.n3(float3(atan2(e.y, e.x) * 11.0, qe * 3.0, 0.5));
	float3 ball = float3(0.20, 0.135, 0.050) * (0.55 + 0.8 * streak) * (1.0 - 0.65 * smoothstep(0.68, 0.95, rim));
	ball = lerp(ball, float3(0.42, 0.33, 0.14), 0.75 * (1.0 - smoothstep(0.0, 0.09, abs(pupil - 1.07))));
	ball *= 0.012 + 0.988 * smoothstep(0.94, 1.04, pupil);
	ball *= lerp(1.0, 0.45, smoothstep(0.0, 0.85, UV.y));
	eyeIn = 1.0 - smoothstep(0.90, 1.0, rim);
	base = lerp(float3(0.020, 0.016, 0.012), ball, eyeIn) + 0.003;
}
base *= Skin.w;
float3 surf = SurfTex.SampleGrad(SurfTexSampler, UV, dx, dy).rgb;
float3 ts = UnpackNormalMap(NormalTex.SampleGrad(NormalTexSampler, UV, dx, dy)).xyz;
float2 tiles = float2(@BT_GR_GRAIN@);
float3 gr = UnpackNormalMap(GrainTex.SampleGrad(GrainTexSampler, UV * tiles, dx * tiles, dy * tiles)).xyz;
// x: the slope along the body, y: across the map (up the flank, or to the right over the belly and the back)
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
float3 n = V0;
if (fin > 0.5) {
	// a fin's map fans out over it, so no two fixed directions carry its slopes: they are laid on the surface by how the place on the sheet and the
	// place in the world go from one point of the screen to the next (Mikkelsen 2010); where those jump, at an outline, there is none
	float3 px3 = ddx(WP), py3 = ddy(WP), r1 = cross(py3, V0), r2 = cross(V0, px3);
	float2 ux = ddx(UV), uy = ddy(UV), up = slope * Detail.z * @BT_GR_FINPER@ * metres;
	float det = dot(px3, r1);
	float3 lean = (r1 * dot(up, ux) + r2 * dot(up, uy)) * (det < 0.0 ? -1.0 : 1.0) / max(abs(det), 1e-7);
	// (24 Dec, the first still: at the rim a point's neighbour can be the fin's other face, which has the same place on the sheet: white specks. The
	// step from it does not lie in this face; and no slope is steeper than the map's own, but for the fan's stretch)
	bool torn = max(dot(ux, ux), dot(uy, uy)) > 64.0 * even * even || abs(det) < 0.8 * length(cross(px3, py3));
	n -= torn ? float3(0, 0, 0) : lean / max(length(lean) / (1.7 * length(slope) * Detail.z + 0.02), 1.0);
} else {
	slope *= 1.0 - plain;
	n -= V2 / metres * slope.x + V1 * slope.y;
}
n = normalize(n) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
Nrm = n;
// a fin's root is still skin: it goes over into the fin along its first third (at the tail the change stood as a line)
float finned = plain * smoothstep(0.05, 0.40, VC.r * VC.r);
// a grouper is dull: rough all over, no sheen along its back; its fins the same; only the eye is wet
Rough = eye > 0.5 ? lerp(0.70, Wet.z, eyeIn) : lerp(Skin.z, surf.r, sheet);
Spec = (eye > 0.5 ? lerp(Wet.x, Wet.y, eyeIn) : Wet.x * lerp(1.0, 0.5, finned)) * loss.g;
Ao = lerp(1.0, surf.g, sheet);
// a fin is a membrane: the lamps come through its web, warm, less through its rays and its marks and not through its fleshy root (without it every
// upright fin was a black card against the water)
Sss = (2.0 * base + float3(0.060, 0.045, 0.022)) * loss * (fin * surf.b * Wet.w);
return saturate(base * loss);
