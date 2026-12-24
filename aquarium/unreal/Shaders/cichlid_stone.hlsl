// The cichlid tanks' boulders and sand (aquarium/tools/cichlid_rock.py makes the meshes and the tiles). A Custom node: returns the base colour.
// In: WP (cm, the point where it truly is, before the tank's squash), VN (the mesh's normal, world), VC (algae, brown, open to the light, dust of sand),
//     Tone (what the colour is multiplied by; w: how green the growth), Floor (the tank's floor, cm up in the world; the sand's height at the glass, cm; the glass itself, cm),
//     Id (the stone's own number 0..1, its tone 0 grey .. 1 warm), Tile (1 / the tile's width in cm; bump; how strong the algae; 1 for sand), BaseTex (sRGB),
//     ReliefTex (linear: slope to the right, slope downwards, how open the pore is).
// Out: Nrm (world), Rough, Spec, Ao.
float3 vn = normalize(VN);
float3 bw = pow(abs(vn), float3(6.0, 6.0, 6.0));
bw /= bw.x + bw.y + bw.z;
float3 at = WP * Tile.x + Id.x * float3(17.31, 5.17, 9.73);                      // each stone from its own piece of the tile
float3 ca = BaseTex.Sample(BaseTexSampler, at.yz).rgb, cb = BaseTex.Sample(BaseTexSampler, at.xz).rgb, cc = BaseTex.Sample(BaseTexSampler, at.xy).rgb;
float3 ra = ReliefTex.Sample(ReliefTexSampler, at.yz).rgb, rb = ReliefTex.Sample(ReliefTexSampler, at.xz).rgb, rc = ReliefTex.Sample(ReliefTexSampler, at.xy).rgb;
float3 grain = ca * bw.x + cb * bw.y + cc * bw.z;
float pore = ra.z * bw.x + rb.z * bw.y + rc.z * bw.z;
// the same tile once more, five times as large and turned: what breaks its repeat, and the slow blotches of the stone
float3 big = BaseTex.Sample(BaseTexSampler, at.zy * 0.21 + 0.37).rgb * bw.x + BaseTex.Sample(BaseTexSampler, at.zx * 0.21 + 0.37).rgb * bw.y + BaseTex.Sample(BaseTexSampler, at.yx * 0.21 + 0.37).rgb * bw.z;
float3 rise = float3(0.0, (ra.x - 0.5) * 4.0, (ra.y - 0.5) * 4.0) * bw.x + float3((rb.x - 0.5) * 4.0, 0.0, (rb.y - 0.5) * 4.0) * bw.y + float3((rc.x - 0.5) * 4.0, (rc.y - 0.5) * 4.0, 0.0) * bw.z;
rise -= vn * dot(rise, vn);
float worn = Tile.w < 0.5 ? 0.5 : 1.0;                                            // river stones are worn smooth: the grain shows, the bumps hardly
Nrm = normalize(vn - rise * Tile.y * worn);
float lum = dot(grain, float3(0.2126, 0.7152, 0.0722)), slow = dot(big, float3(0.2126, 0.7152, 0.0722)) / 0.44;
float3 base = grain * lerp(1.0, slow, 0.65);
float film = 0.0;
if (Tile.w < 0.5) {
	base *= lerp(float3(0.64, 0.68, 0.66), float3(0.88, 0.76, 0.58), Id.y) * lerp(0.62, 1.20, frac(Id.x * 7.7));      // no two stones are alike
	// brown: iron and old film on the flanks and undersides, deepest in the pores
	float rust = saturate(VC.y * (0.75 + 0.7 * (slow - 0.85)) + 0.30 * (1.0 - pore) * VC.y);
	base = lerp(base, base * float3(0.56, 0.38, 0.19) + float3(0.016, 0.009, 0.003), rust * 0.62);
	// algae: a thin lawn where the light falls, thickest in the pores and hollows, worn off the grains that stand out
	// a film on the tops only, and some stones have hardly any
	float grown = lerp(0.25, 1.05, smoothstep(0.15, 0.85, frac(Id.x * 3.37 + 0.21)));
	film = smoothstep(0.30, 1.15, VC.x * Tile.z * grown + 0.45 * (0.45 - lum) + 0.30 * (1.0 - pore) + 0.55 * (0.92 - slow)) * smoothstep(0.15, 0.85, vn.z) * saturate(VC.x * 3.0);
	float3 young = float3(0.300, 0.350, 0.045), old = float3(0.050, 0.085, 0.022);
	float3 lawn = lerp(old, young, saturate(VC.x * 1.15 - 0.25 + 0.5 * (slow - 0.9))) * (0.55 + 1.15 * lum);
	base = lerp(base, lerp(dot(lawn, float3(0.2126, 0.7152, 0.0722)) * float3(1.18, 1.0, 0.62), lawn, Tone.w), film * 0.92);
	base *= lerp(0.55, 1.0, smoothstep(0.0, 7.0, WP.z - Floor.x - Floor.y));            // wet and shaded at the foot
	base = lerp(base, float3(0.60, 0.55, 0.46) * (0.6 + 0.8 * lum), smoothstep(0.35, 0.80, VC.w * (0.65 + 0.75 * (1.0 - pore) + 0.5 * lum)) * 0.80);
} else {
	base = lerp(base, base * float3(0.52, 0.44, 0.30), VC.y * 0.75);                   // what the fish leave lies in the hollows by the stones
	// low swells and the shallow pits that the fish dig, too fine for the mesh: they turn the light, and the darker grains lie in them
	float2 q = WP.xy;
	float2 slope = float2(0.0, 0.0);
	float low = 0.0;
	for (int i = 0; i < 3; i++) {
		float a = 0.9 + 2.1 * i, k = 0.55 + 0.31 * i;                                    // waves of 11, 7 and 5 cm, each along its own way and bent by the one before
		float2 way = float2(cos(a), sin(a));
		float t = dot(q, way) * k + 1.7 * sin(dot(q, float2(-way.y, way.x)) * k * 0.43 + 2.0 * i);
		low -= sin(t) / 3.0;
		slope += way * cos(t) * 0.075;
	}
	float2 cell = floor(q / 9.0);
	for (int j = 0; j < 9; j++) {
		float2 c0 = cell + float2(j % 3 - 1, j / 3 - 1), h = frac(sin(float2(dot(c0, float2(127.1, 311.7)), dot(c0, float2(269.5, 183.3)))) * 43758.5453);
		if (h.x + h.y < 0.95) continue;                                                  // half of the places have none
		float2 d = q - (c0 + 0.2 + 0.6 * h) * 9.0;
		float wide = 2.0 + 2.2 * frac(h.x * 7.1), far = length(d) / wide, deep = exp(-far * far);
		slope += d / wide * deep * 0.55;
		low += deep * 0.9;
	}
	Nrm = normalize(Nrm - float3(slope, 0.0) * saturate(vn.z * 2.0 - 1.0));
	base *= lerp(float3(1.0, 1.0, 1.0), float3(0.70, 0.66, 0.58), saturate(low) * 0.55);
	// against the glass the bed is no ruled line: where it dips there, its top darkens a little way in too
	float in_ = Floor.z - WP.x, yy = WP.y;
	float dip = 0.5 + 0.5 * sin(yy * 0.23 + 2.1 * sin(yy * 0.071)) * sin(yy * 0.61 + 1.3);
	base *= lerp(1.0, 0.62, dip * dip * (1.0 - smoothstep(0.0, 1.0 + 4.0 * dip, in_)));
}
base *= Tone.rgb * lerp(0.55, 1.0, pore) * lerp(Tile.w < 0.5 ? 0.22 : 0.30, 1.0, smoothstep(0.05, Tile.w < 0.5 ? 0.75 : 0.98, VC.z));      // what lies in the angle of a stone and the sand sees little light: the engine's own is too even there
if (Tile.w > 0.5 && vn.x < -0.5) {
	// the sand as it lies against the glass: in heaps and dips, its light dying between the grains; no ruled edge
	float y = WP.y * 0.01, down = Floor.x + Floor.y - WP.z;
	float roll = 0.5 + 0.28 * sin(y * 13.0 + 1.9 * sin(y * 5.3)) + 0.22 * sin(y * 37.0 + 2.4 * sin(y * 11.0));
	float crest = (0.08 + 0.5 * roll) * Floor.y + 0.5 * (lum - 0.4);
	Nrm = normalize(lerp(float3(0.0, 0.0, 1.0), Nrm, smoothstep(0.0, crest, down)));
	base *= lerp(1.0, 0.45, smoothstep(0.3 * crest, crest + 0.6 * Floor.y, down));
}
Ao = saturate(VC.z * VC.z * 1.15) * lerp(0.6, 1.0, pore);
Rough = lerp(0.72, 0.92, film) - 0.45 * smoothstep(0.50, 0.68, lum) * (1.0 - 0.6 * film);          // clear grains glint
Spec = lerp(0.05, 0.45, smoothstep(0.50, 0.68, lum));                              // under water stone hardly shines: only its clear grains do
return base;
