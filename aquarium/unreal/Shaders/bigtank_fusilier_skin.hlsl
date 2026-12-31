// A fusilier's skin (the big tank's small schooling fish; aquarium/tools/bigtank_export_fusilier.py). The sharks' and the trevally's skin
// (bigtank_shark_skin.hlsl) with what a fish of 26 cm seen in hundreds needs and no more: no eyeball (the eye is painted on the sheet), and
// three things of its own.
// Inputs: WP, Cam, Fwd, Near; UV (on the skin the sheet: along the body from left to right, the flanks' map in the top band, the belly's in the
// middle, the back's below; on a fin its own place: x from the root to the free edge, y from the front edge to the hind one); Kind (UV1: x 0
// skin, 1 a fin; y as bigtank_shark_move); VC (a fin's colour, as its square root; alpha: how solid the fin is there); ColourTex, NormalTex (the
// relief's slopes), SurfTex (r roughness: under 0.16 it is the eye; g cavity; b how much of a mirror the skin is there); GrainTex (tileable,
// slopes); V0 V1 V2 from bigtank_shark_move (V2 as long as the animal in metres); LP (the point at rest, cm; the mesh is 100 long); Skin (relief,
// grain, a fin's roughness, gain); Wet (the skin's own specular under water, the eye's, then from which
// slope of the mirrored sight line the lit water begins to show and where it is full); Sheen (how much of a mirror the mirror parts are, the
// mirror's roughness, how bright the lit water is in it,
// how far its plates follow the body's curve: 0 all upright); Fin (how much light comes through a fin, how much of the water behind shows through its web, how strong its rays are,
// how far up and down the sheet the colour's edge rides from fish to fish);
// Up (the fish's back, in the world). Outputs: Nrm, Rough, Spec, Ao, Metal, Sss (two-sided foliage's light from behind), Glow (emissive).
//
// Its own three things: (1) the mirror is where the sheet says, not where the colour is pale. The trevally is silver wherever it is pale; a
// yellowback's yellow is as pale as its belly and is pigment: as a mirror it took the water's colour and the fish lost its yellow. What the
// mirror shows is the trevally's (the note in bigtank_shark_skin.hlsl: the water beside the fish, the lit water above, the dark below, by how
// the fish is rolled), stained by the skin's own colour, so the blue band is a blue mirror. (2) a fin is thin: the lamps come through it
// (two-sided foliage's light from behind, by the fin's own colour), and where its web is not solid the water behind shows through it, between
// rays that are solid. (3) the eye is smooth and wet, so the lamps put their own light on it.
struct FUSILIER {
	float h3(float3 p) { p = frac(p * 0.1031); p += dot(p, p.zyx + 31.32); return frac((p.x + p.y) * p.z); }
	float n3(float3 p) {
		float3 i = floor(p), f = frac(p);
		f = f * f * (3.0 - 2.0 * f);
		return lerp(lerp(lerp(h3(i), h3(i + float3(1, 0, 0)), f.x), lerp(h3(i + float3(0, 1, 0)), h3(i + float3(1, 1, 0)), f.x), f.y),
			lerp(lerp(h3(i + float3(0, 0, 1)), h3(i + float3(1, 0, 1)), f.x), lerp(h3(i + float3(0, 1, 1)), h3(i + float3(1, 1, 1)), f.x), f.y), f.z);
	}
};
FUSILIER fu;
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float plain = step(0.5, Kind.x);
// The sheet's steps from one point of the screen to the next are given, not left to the sampler (bigtank_shark_skin.hlsl says why): the
// screen's own steps, unless they are more than this skin could make at its size, and then what unbroken skin makes here, taken from the
// smaller of the pixel's two steps in the world.
float metres = max(length(V2), 1e-3), base_shade = 1.0;
float2 at = lerp(UV, float2(0.5, 0.999), plain);                      // a fin reads nothing off the sheet
// no two fish alike: each its own shade, and the yellow's edge a row or so higher or lower. The sheet is read a little off its place in a soft
// patch round that edge, which dies away before the eye, the stalk and the joins. The fish's own length is what tells one from another
base_shade = 1.0 + 0.10 * sin(metres * 2311.0);
float2 patch = float2((UV.x - 0.46) / 0.13, (UV.y - 0.205) / 0.035);
at.y += Fin.w * sin(metres * 907.0) * exp(-dot(patch, patch)) * Kind.y * (1.0 - plain);
// At the outline a pixel's middle can lie just outside its triangle, and its place on the sheet is then carried past the edge of its own band
// into the next: the belly's white in the middle of a dark back, a fleck at every step of the outline. Each keeps to its own band
float band = @BT_SK_BAND@, which = Kind.y > 0.5 ? 0.0 : (LP.z > 0.0 ? 2.0 : 1.0);
at.y = lerp(clamp(at.y, (which + 0.02) * band, (which + 0.98) * band), at.y, plain);
float2 dx = ddx(at), dy = ddy(at);
float even = min(length(ddx(WP)), length(ddy(WP))) * @BT_SK_SHEET@ / (100.0 * metres);
// (3 here, 8 on the sharks: at the outline a point of the screen spans a long way across this small sheet, and a step that long read a copy so
// small that the white belly's band was in it: the pale line along the back)
if (max(dot(dx, dx), dot(dy, dy)) > 9.0 * even * even) {
	dx = float2(even, 0.0);
	dy = float2(0.0, even);
}
float3 base = lerp(ColourTex.SampleGrad(ColourTexSampler, at, dx, dy).rgb, VC.rgb * VC.rgb, plain);
float rays = 0.0, thin = 0.0, open = 0.0, free = 0.0;
if (plain > 0.5) {
	// a fin: stiff rays fan from the root, more of them toward the edge (they branch), the web between them thinner than they are; drawn only
	// where a ray is wider than a point of the screen, and beyond that the fin is its average
	float fan = UV.y * (7.0 + 7.0 * UV.x) + 0.6 * fu.n3(float3(UV * float2(3.0, 9.0), 1.7));
	float web = abs(frac(fan) - 0.5) * 2.0;                          // 0 on a ray, 1 midway between two
	// (second round's first still: 12 to 26 rays to a fin and a rule by distance drew a moire. Half as many, and they go by their own width
	// on the screen: gone at a point to a ray)
	float seen = saturate(1.6 - 1.6 * fwidth(fan)) * smoothstep(0.03, 0.22, UV.x);
	rays = (0.5 - web) * seen;
	base *= 1.0 + Fin.z * 0.5 * rays;
	// (a fin given as solid lies on the body: no light comes through it and it takes the light its own way, not the light above)
	free = smoothstep(1.0, 0.97, VC.a);
	thin = smoothstep(0.0, 0.30, UV.x) * free;
	open = (1.0 - VC.a) * Fin.y * lerp(0.75, saturate(0.35 + web), seen);
}
base *= Skin.w * base_shade;
float3 surf = SurfTex.SampleGrad(SurfTexSampler, at, dx, dy).rgb;
float3 ts = UnpackNormalMap(NormalTex.SampleGrad(NormalTexSampler, at, dx, dy)).xyz;
float2 tiles = float2(@BT_SK_GRAIN@);
float3 gr = UnpackNormalMap(GrainTex.SampleGrad(GrainTexSampler, at * tiles, dx * tiles, dy * tiles)).xyz;
// x: the slope along the body, y: across the map (up the flank, or to the right over the belly and the back)
float2 slope = -ts.xy / max(ts.z, 0.2) * Skin.x - gr.xy * Skin.y * saturate(1.5 - path / 3.0);
slope *= 1.0 - plain;
float3 n = normalize(V0 - V2 / metres * slope.x - V1 * slope.y) * Parameters.TwoSidedSign;
float3 loss = bt.tint(path);
float3 v = normalize(Cam - WP), up = normalize(Up);
// A fin is a sheet that passes light both ways: lit as if it leaned a little toward the light above, or a tail standing on edge under the lamps is
// darker than the stalk it grows from (third still: a hard step there)
// ... and the tail, where it leaves the body, faces as the stalk does there: an oval 0.37 as wide as it is high and 3.2 cm to its top on the mesh
// of 100 (both fish: bigtank_fusilier.Form at END), so flatter than a round one; flat by a third of the way out. Only the tail: on a pectoral the
// same rule was a black half-blade
float root = (1.0 - smoothstep(0.0, 0.35, UV.x)) * smoothstep(-34.0, -38.0, LP.x), th = clamp(LP.z / 3.2, -0.95, 0.95);
n = normalize(n + up * (plain * (0.15 * (1.0 - root) * free + root * 0.37 * th / sqrt(1.0 - th * th))));
// At the outline of so light a mesh the smoothed normal looks away from the eye, and the shine at that glancing angle was a white line one point
// wide along the back and the belly (third still): the normal is brought round to face the eye, and the shine fades out toward the outline
n = normalize(n + v * max(0.15 - dot(n, v), 0.0));
float facing = smoothstep(0.10, 0.45, dot(n, v));
Nrm = n;
float eye = (1.0 - plain) * smoothstep(0.20, 0.13, surf.r);
float silver = Sheen.x * surf.b * (1.0 - plain);
// every scale has its own roughness on the sheet: the mirror keeps half of that round its own
Rough = lerp(lerp(surf.r, Skin.z, plain) - 0.10 * rays * Fin.z, max(Sheen.y + 0.6 * (surf.r - 0.38), 0.08), surf.b * (1.0 - plain));
// (pigment is duller than plate: the shine is bluish white, and on the yellow it was half of what bleached it)
Spec = lerp(Wet.x * facing * lerp(lerp(0.35, 1.0, saturate(surf.b * 2.0)), 1.0, plain), Wet.y, eye) * loss.g;
Ao = lerp(surf.g, 1.0, plain);
// (second round's first still: a hard white line along the belly, the silver underside mirroring the lit sand. A fish's mirror plates stand
// upright: its underside is white skin, not a mirror of the floor)
Metal = 0.75 * silver * facing * (1.0 - 0.85 * smoothstep(0.35, 0.90, -dot(n, up)));
Glow = 0.0;
if (silver > 0.0) {
	// what a mirror scale returns from this tank by where it faces: bigtank_shark_skin.hlsl's, but not so flat and not so bright. As the
	// trevally has it, a fusilier above the eye had its whole flank past white at once, with a hard edge where the yellow begins (third still, the
	// top of the group). Here the plates follow the body's curve by half, so the flank goes from the lit water at its shoulder to the dark below
	// at its belly, and the lit water comes in over a wide range of angles and stays under white.
	float3 r = reflect(-v, normalize(n - up * dot(n, up) * (1.0 - Sheen.w)));
	// (below level the tank's veil falls away fast, as it does when one looks down into the deep: on a flank that was a hard dark half. In the
	// pictures the lower flank is the water beside it, a little darker: the sand's light comes back up)
	r.z = r.z < 0.0 ? 0.30 * r.z : r.z;
	float3 room = bt.veil(r) + float3(0.55, 0.85, 1.0) * (Sheen.z * smoothstep(Wet.z, Wet.w, r.z) * (0.35 + 0.65 * bt.lamps(WP.xy * 0.01)) * bt.front(WP.x * 0.01));
	float3 stain = saturate(base * 1.5 / max(dot(base, float3(0.2126, 0.7152, 0.0722)) * 1.5, 0.05));
	Glow = room * lerp(1.0, stain, 0.85) * (0.85 * silver) * loss;
	base *= 1.0 - 0.85 * silver;
}
if (open > 0.0) {
	// a fin's web: the water behind it, along the sight line, in place of that much of the fin
	Glow += bt.veil(-v) * open;
	base *= 1.0 - open;
}
Sss = saturate(base * Fin.x * thin * loss);
return saturate(base * loss);
