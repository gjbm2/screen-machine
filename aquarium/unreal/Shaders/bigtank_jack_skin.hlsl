// A trevally's skin (the big tank's bigeye trevally and, on the same body, the golden; aquarium/tools/bigtank_export_jack.py). Its own since
// 24 Dec: on the sharks' skin (bigtank_shark_skin.hlsl) it read as a toy: the silver was cut out of the colour's brightness, so the mirror
// ended on a hard edge and filled to white inside it; the eye was paint; the fins were card.
// Inputs: WP, Cam, Fwd, Near; Pix (a point of the screen, as a share of its distance along the view); UV (on the skin the sheet: along the body from left to right, the flanks' map in the top band, the belly's in the
// middle, the back's below; on a fin its own place: x from the root to the free edge or the tip, y from the front edge to the hind one); Kind
// (UV1: x 0 skin, 1 a fin; y 1 on the flanks, as bigtank_shark_move, and on the side fins); VC (a fin's colour, as its square root); ColourTex, NormalTex (the
// relief's slopes), SurfTex (r roughness, g cavity, b how much of a mirror the skin is there); GrainTex (tileable, slopes); V0 V1 V2 from
// bigtank_shark_move (V2 as long as the animal in metres); LP (the point at rest, cm; the mesh is 100 long); Up (its back's direction in the
// world); Skin (relief, grain, a fin's roughness, gain); Wet (the skin's own specular under water, the eye's, the eye's roughness); Sheen (how
// much of a metal the mirror is, its roughness, how much of the water's own light it returns, the whole mirror's gain); Mirror (how upright
// the plates stand, the lit water's strength, how fast it comes on as a plate tips up, the curve's power); Fin (how much light comes through
// a fin, -, how strong its rays are); Eye (the iris's colour, how much of a mirror the iris is).
//
// The mirror. A silver fish's flank is stacks of plates that stand upright in the fish's own frame, whatever the body's curve; they return
// the water beside the fish when it swims level, the lit water above when it rolls that flank up a few degrees, the dark below when it rolls
// it down. So: the plate's normal is the skin's with most of its lean along the fish's own back taken out, and what it returns is a smooth
// curve of how far the plate and its reflected sight line tip up: no threshold anywhere, so no edge. How much of the skin is mirror is the
// sheet's (none on the back, all of the flank, a little less under the belly, none on the scutes), a broad painted gradient. Each scale's
// plate leans its own few degrees and returns a little more or less, and rows of scales differ along the body: close to, the flank is a
// fine grain of small rounded glints in slanting rows and not one sheet of foil (a noise on a square grid there read as a mosaic at 1.75 m). The school's dark fish and flashing fish are each fish's own roll and heading.
// The eye is drawn here from where the point is on the body at rest, as sharp as the screen: a black pupil, a pale iris that is itself
// part mirror, the clear lid's dull ring round it; its front is smooth and domed, so the lamps put their own glint on it.
// A fin is thin: dark rays with clearer web between, and the lamps come through it (two-sided foliage's light from behind). A side fin is clear:
// it wears the flank's own skin from right behind it, and only its front edge, its rays and the smudge where they fan out are its own.
struct JACKSKIN {
	float h3(float3 p) { p = frac(p * 0.1031); p += dot(p, p.zyx + 31.32); return frac((p.x + p.y) * p.z); }
	float n3(float3 p) {
		float3 i = floor(p), f = frac(p);
		f = f * f * (3.0 - 2.0 * f);
		return lerp(lerp(lerp(h3(i), h3(i + float3(1, 0, 0)), f.x), lerp(h3(i + float3(0, 1, 0)), h3(i + float3(1, 1, 0)), f.x), f.y),
			lerp(lerp(h3(i + float3(0, 0, 1)), h3(i + float3(1, 0, 1)), f.x), lerp(h3(i + float3(0, 1, 1)), h3(i + float3(1, 1, 1)), f.x), f.y), f.z);
	}
	// scales in staggered rows. q: in scales, along the body and up it. x: the scale's own number, 0 to 1; y: 1 in its middle, nothing at its edge
	float2 scale(float2 q) {
		float2 d = float2(q.x + q.y, q.x - q.y), f = sin(3.14159 * frac(d));
		return float2(h3(float3(floor(d), 3.0)), f.x * f.y);
	}
};
JACKSKIN jk;
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float plain = step(0.5, Kind.x);
// The sheet's steps from one point of the screen to the next are given, not left to the sampler (bigtank_shark_skin.hlsl says why)
float metres = max(length(V2), 1e-3);
float3 pb = float3(LP.y, LP.z, -LP.x) * 0.01;                         // at rest, body lengths: to its right, up its back, towards its tail from the pivot
float side = plain * step(0.5, Kind.y);                               // a side fin
float4 band = float4(@BT_JK_FLANK@);
float2 at = lerp(UV, lerp(float2(0.5, 0.999), band.xz + band.yw * float2(pb.z + @BT_SK_PIVOT@, pb.y), side), plain);       // a fin reads nothing off the sheet, a side fin the flank behind it
float2 dx = ddx(at), dy = ddy(at);
float even = min(length(ddx(WP)), length(ddy(WP))) * @BT_SK_SHEET@ / (100.0 * metres);
// ... and never more than four points of the screen could: where the outline steps both ways at once, both steps are the jump to the water
// behind, and the sheet's average came back, half white belly: a row of white dots along the back
float one = max(dot(WP - Cam, Fwd), 1.0) * Pix * @BT_SK_SHEET@ / (100.0 * metres);
even = min(even, 4.0 * one);
if (max(dot(dx, dx), dot(dy, dy)) > 64.0 * even * even) {
	dx = float2(even, 0.0);
	dy = float2(0.0, even);
}
float3 base = ColourTex.SampleGrad(ColourTexSampler, at, dx, dy).rgb;
float3 pm = pb * metres;
float px = max(length(ddx(pm)), length(ddy(pm)));                     // metres to a point of the screen
float rays = 0.0, thin = 0.0, ink = plain;                             // ink: how much of a fin is its own colour
if (plain > 0.5) {
	// rays fan from the root, a little uneven; drawn only where a ray is wider than a point of the screen
	float fan = UV.y * lerp(34.0, 15.0, side) + 0.5 * jk.n3(float3(UV * float2(3.0, 9.0), 1.7));
	float on = 1.0 - smoothstep(0.25, 0.80, abs(frac(fan) - 0.5) * 2.0);
	rays = (on - 0.42) * saturate(1.6 - 3.5 * (abs(ddx(fan)) + abs(ddy(fan)))) * smoothstep(0.02, 0.20, UV.x);      // (by the ray's own width on the screen: too fine, it shimmered)
	float lead = (1.0 - smoothstep(0.03, 0.15 + 0.25 * UV.x, UV.y)) * smoothstep(0.0, 0.04, UV.x);
	float2 fanned = (UV - float2(0.17, 0.72)) / float2(0.10, 0.34);
	float own = max(0.85 * lead, 0.80 * exp(-dot(fanned, fanned))) + (0.10 + 0.55 * rays) * smoothstep(0.06, 0.22, UV.x) * (1.0 - 0.5 * UV.x);
	ink = lerp(1.0, saturate(own), side);
	base = lerp(base, VC.rgb * VC.rgb * (1.0 - Fin.z * 0.55 * rays * (1.0 - side)), ink);
	thin = smoothstep(0.0, 0.35, UV.x) * (1.0 - 0.6 * max(rays, 0.0));
}
base *= Skin.w;
float3 surf = SurfTex.SampleGrad(SurfTexSampler, at, dx, dy).rgb;
float3 ts = UnpackNormalMap(NormalTex.SampleGrad(NormalTexSampler, at, dx, dy)).xyz;
float2 tiles = float2(@BT_SK_GRAIN@);
float3 gr = UnpackNormalMap(GrainTex.SampleGrad(GrainTexSampler, at * tiles, dx * tiles, dy * tiles)).xyz;
// slopes under two degrees are the sheet's compression, in blocks of four texels, and the mirror's steep curve showed them
ts.xy -= clamp(ts.xy, -0.035, 0.035);
// x: the slope along the body, y: across the map (up the flank, or to the right over the belly and the back)
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - ink;
float3 back = V2 / metres;
// a side fin shows the flank behind it, so it is lit as that flank is, which leans down there (the fin's own plane stands upright: it returned
// brighter water and was a pale leaf on the fish). BT_JK_LEAN: how far the flank's normal tips up, at the middle line and for each body length above it
float3 upAxis = normalize(Up);
float2 leaning = float2(@BT_JK_LEAN@);
float3 N0 = normalize(lerp(V0, V0 - upAxis * dot(V0, upAxis) + upAxis * (leaning.x + leaning.y * pb.y), side * (1.0 - ink)));
float3 n = normalize(N0 - back * slope.x - V1 * slope.y) * Parameters.TwoSidedSign;
float2 plate = (slope + gr.xy * Skin.y * saturate(1.5 - path / 3.0)) * (1.0 - ink);              // the mirror's own: the relief without the grain (with it, the flank was salt and pepper)
float3 nm = normalize(N0 - back * plate.x - V1 * plate.y) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
float mirror = surf.b * (1.0 - ink) * (1.0 - 0.22 * side);
// the eye: e towards the tail and up, 1 at the iris's rim
float3 eyeAt = float3(@BT_JK_EYE@), pupilAt = float3(@BT_JK_PUPIL@);
float flank = (1.0 - plain) * step(0.5, Kind.y);
float2 e = float2(pb.z + @BT_SK_PIVOT@ - eyeAt.x, pb.y - eyeAt.y) / eyeAt.z;
float qe = length(e);
float soft = max(px / (metres * eyeAt.z), 0.025);                     // a point of the screen, in eye radii
float lid = flank * (1.0 - smoothstep(1.30 - soft, 1.70 + soft, qe));
float ball = flank * (1.0 - smoothstep(0.94 - soft, 1.08 + soft, qe));
// the pupil is not a disc: drawn out a little towards the snout, where a swimming fish looks
float2 pe = float2(pb.z + @BT_SK_PIVOT@ - pupilAt.x, pb.y - pupilAt.y) / eyeAt.z;
float qp = length(pe * float2(pe.x < 0.0 ? 0.88 : 1.02, 1.03 + 0.10 * pe.x));
float pupil = ball * (1.0 - smoothstep(pupilAt.z / eyeAt.z - soft, pupilAt.z / eyeAt.z + soft, qp));
if (lid > 0.0) {
	float streak = jk.n3(float3(e * 2.2, 0.5)), rp = pupilAt.z / eyeAt.z;
	// measured off a photograph: the pupil 0.56 of the ring and in its middle, a thin dark line round the ring at three quarters. The ring is
	// silver to dull gold, little lighter than the cheek, dark under the brow (a pale ring stared, whatever one photograph has: owner's lead);
	// the eye lies flush: a narrow soft shade round it, more above, and no dark moat
	float rim = (qp - rp - 0.075) / 0.050;
	float3 iris = Eye.rgb * (0.80 + 0.40 * streak) * (0.80 + 1.5 * exp(-rim * rim)) * lerp(1.0, 0.45, smoothstep(-0.10, 0.80, e.y)) * (1.0 - 0.60 * smoothstep(0.72, 1.0, qe));
	// the fatty lid: clear tissue over the eye's front and hind parts, a tall opening left over the pupil; it greys what is under it
	float fat = flank * smoothstep(0.42, 0.95, abs(e.x)) * (1.0 - smoothstep(1.0, 1.75, length(e * float2(0.80, 1.15))));
	iris = lerp(iris, float3(0.115, 0.135, 0.135), 0.45 * fat);
	float sock = 1.0 - smoothstep(1.02, lerp(1.16, 1.34, saturate(0.5 + 0.5 * e.y)), qe);
	float shade = flank * sock * (1.0 - ball) * lerp(0.45, 1.0, saturate(0.5 + 0.7 * e.y));
	base *= 1.0 - 0.65 * shade;
	base *= 1.0 - 0.18 * fat * (1.0 - ball);
	base = lerp(base, lerp(iris, float3(0.004, 0.004, 0.005), pupil), ball);
	mirror = lerp(mirror * (1.0 - 0.65 * shade), Eye.w * (1.0 - pupil) * (0.4 + 1.2 * streak), ball);
}
// at the outline a point's normal can turn from the eye; lit so, each slice of the mesh put a white dot on the fish's back
float3 v = normalize(Cam - WP);
float facing = smoothstep(-0.05, 0.25, dot(n, v));
n = normalize(n + v * max(0.12 - dot(n, v), 0.0));
Nrm = n;
// scales, each with its own lean and its own return, in rows that run along the body; they fade where a scale is smaller than the screen's
// point; none on the head
float2 drift = float2(jk.n3(pm * 40.0), jk.n3(pm * 40.0 + 9.0));
float2 sc = jk.scale(float2(pm.z * 330.0, pm.y * 230.0) + 2.5 * drift);
float fine = saturate(1.8 - px * 850.0) * (1.0 - ink) * (1.0 - ball) * smoothstep(0.255, 0.285, pb.z + @BT_SK_PIVOT@);
// every scale a little brighter in its middle than at its edge; only where the light just catches them do single ones flash, in patches that
// wander over the flank as it turns (bright ones strewn evenly were sequins)
float caught = smoothstep(0.50, 0.85, jk.n3(float3(pm.z * 16.0, pm.y * 26.0, 4.0 * dot(v, back) + 3.0)));
float glint = smoothstep(0.35, 1.0, sc.x) * sc.y * sc.y * caught;
float3 up = normalize(Up);
nm = lerp(nm, n, max(ball, ink));
float3 np = nm - up * dot(nm, up) * Mirror.x * (1.0 - ball);
// skin that faces straight up or down has its plates edge on: no mirror there (made whole again below, their little lean filled the back with lamplight)
mirror *= lerp(smoothstep(0.30, 0.85, length(nm - up * dot(nm, up))), 1.0, ball) * facing;
np = normalize(np + up * ((sc.x - 0.5) * sc.y * 0.010 * fine));
float3 r = reflect(-v, np);
float gain = pow(smoothstep(-1.0, 1.0, Mirror.z * (0.5 * r.z + np.z)), Mirror.w);
float lampy = (0.35 + 0.65 * bt.lamps(WP.xy * 0.01)) * bt.front(WP.x * 0.01);
float3 water = bt.veil(r);
// (a mirror in blue water is not as blue as the water: a third of what it returns is taken as steel, the photographs' flanks: red a fifth of
// blue, green three quarters)
water = lerp(water, dot(water, float3(0.3, 0.5, 0.2)) * float3(0.45, 1.45, 1.75), 0.4);
float3 room = water * Sheen.z + float3(0.42, 0.86, 1.0) * (Mirror.y * gain * lampy);
// The flank from above to below: the plates lean a little with the body's curve, so along the shoulder they find the lit water and the lamps,
// under the scutes the dim water below. (With the plates bolt upright all over, the side was one flat grey.) And the lit water is not even:
// waves break it into patches a hand wide that lie across the fish, and rows of scales return it unequally.
float high = smoothstep(-0.105, 0.085, pb.y + 0.045 * dot(N0, up));
float patches = smoothstep(0.30, 0.80, jk.n3(float3(WP.x * 0.055, WP.y * 0.055 + WP.z * 0.02, 5.0 + pm.y * 5.0))) - 0.42;
float rowsOf = jk.n3(float3(pm.z * 34.0, pm.y * 150.0, 8.1)) - 0.5;
room *= lerp(0.44, 1.50, high) * (1.0 + 1.0 * patches * high + 0.03 * rowsOf);
float fres = lerp(0.70, 1.0, pow(1.0 - saturate(abs(dot(n, v))), 3.0));
float3 stain = saturate(base / max(dot(base, float3(0.2126, 0.7152, 0.0722)), 0.03));
Glow = room * lerp(float3(1.0, 1.0, 1.0), stain, 0.6) * (Sheen.w * mirror * fres * (1.0 + fine * (0.45 * glint + 0.13 * (sc.y - 0.4) + 0.10 * (sc.x - 0.5) * sc.y))) * loss;
// the eye is wet: one small light in it, where the lamps overhead put it, above the pupil's edge towards the snout
float2 gl = (e - float2(-0.22, 0.42)) / float2(0.110, 0.050), dome = (e - float2(-0.05, 0.62)) / float2(0.55, 0.26);
Glow += float3(0.75, 0.92, 1.0) * (ball * (1.7 * exp(-dot(gl, gl)) + 0.05 * exp(-dot(dome, dome))) * (0.35 + 0.65 * lampy)) * loss;
base *= (1.0 - 0.75 * mirror * (1.0 - ball)) * lerp(1.0, lerp(0.75, 1.0, high), 1.0 - ink);      // the sand's light under it is weak
float3 bx = ddx(n), by = ddy(n);
surf.r = saturate(sqrt(surf.r * surf.r + min(0.30, dot(bx, bx) + dot(by, by))));      // a ridge narrower than a point of the screen has no glint of its own (the dotted outlines)
Rough = lerp(lerp(lerp(surf.r, Skin.z, ink) + 0.08 * rays * Fin.z, Sheen.y + 0.08 * (1.0 - sc.y) * fine, mirror), Wet.z, ball);
Spec = lerp(Wet.x * smoothstep(0.10, 0.45, dot(n, v)), Wet.y, ball) * loss.g;
Ao = lerp(surf.g, 1.0, ink);
Metal = Sheen.x * mirror * (1.0 - ball);
Sss = saturate(base * Fin.x * thin * ink * loss);
return saturate(base * loss);
