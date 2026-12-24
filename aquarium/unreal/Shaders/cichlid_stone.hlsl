// The cichlid tanks' boulders and sand (aquarium/tools/cichlid_rock.py makes the meshes and the tiles). A Custom node: returns the base colour.
// In: WP (cm, the point where it truly is, before the tank's squash), VN (the mesh's normal, world), VC (algae, brown, open to the light, dust of sand),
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
Nrm = normalize(vn - rise * Tile.y);
float lum = dot(grain, float3(0.2126, 0.7152, 0.0722)), slow = dot(big, float3(0.2126, 0.7152, 0.0722)) / 0.44;
float3 base = grain * lerp(1.0, slow, 0.65);
float film = 0.0;
if (Tile.w < 0.5) {
	base *= lerp(float3(0.64, 0.68, 0.66), float3(1.00, 0.73, 0.40), Id.y) * lerp(0.42, 0.98, frac(Id.x * 7.7));      // no two stones are alike
	// brown: iron and old film on the flanks and undersides, deepest in the pores
	float rust = saturate(VC.y * (0.75 + 0.7 * (slow - 0.85)) + 0.30 * (1.0 - pore) * VC.y);
	base = lerp(base, base * float3(0.56, 0.38, 0.19) + float3(0.016, 0.009, 0.003), rust * 0.88);
	// algae: a thin lawn where the light falls, thickest in the pores and hollows, worn off the grains that stand out
	film = smoothstep(0.05, 1.02, VC.x * Tile.z + 0.55 * (0.45 - lum) + 0.35 * (1.0 - pore) + 0.45 * (0.92 - slow)) * saturate(VC.x * 4.0);
	float3 young = float3(0.300, 0.350, 0.045), old = float3(0.050, 0.085, 0.022);
	base = lerp(base, lerp(old, young, saturate(VC.x * 1.15 - 0.25 + 0.5 * (slow - 0.9))) * (0.55 + 1.15 * lum), film * 0.92);
	base = lerp(base, float3(0.60, 0.55, 0.46) * (0.6 + 0.8 * lum), smoothstep(0.35, 0.80, VC.w * (0.65 + 0.75 * (1.0 - pore) + 0.5 * lum)) * 0.80);
} else {
	base = lerp(base, base * float3(0.52, 0.44, 0.30), VC.y * 0.75);                   // what the fish leave lies in the hollows by the stones
}
base *= lerp(0.55, 1.0, pore);
Ao = saturate(VC.z) * lerp(0.6, 1.0, pore);
Rough = lerp(0.72, 0.92, film) - 0.45 * smoothstep(0.50, 0.68, lum) * (1.0 - 0.6 * film);          // clear grains glint
Spec = 0.35;
return base;
