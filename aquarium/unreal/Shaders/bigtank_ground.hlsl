// The big tank's sand and its built rock: one photographed tile laid on from three sides. Vertex colour: r how open to the light.
// Inputs: WP, Cam, Fwd, Near; ColourTex, NormalTex; VC; Tint (rgb, w tiles a metre); Face (relief, roughness, how blotched, specular); More (x: 1 for rock, 0 for sand).
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float3 p = WP * 0.01, q = p * Tint.w;
float3 n = normalize(Parameters.TangentToWorld[2]);
float3 w = pow(abs(n), 5.0);
w /= w.x + w.y + w.z;
float3 base = ColourTex.Sample(ColourTexSampler, q.yz).rgb * w.x + ColourTex.Sample(ColourTexSampler, q.xz).rgb * w.y + ColourTex.Sample(ColourTexSampler, q.xy).rgb * w.z;
float2 nx = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, q.yz)).xy, ny = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, q.xz)).xy, nz = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, q.xy)).xy;
Nrm = normalize(n + (float3(0, nx) * w.x + float3(ny.x, 0, ny.y) * w.y + float3(nz, 0) * w.z) * Face.x);
float blotch = bt.noise(q.xy * 0.9 + q.z * 0.7) * 0.6 + bt.noise(q.xy * 3.1 + q.z * 2.3 + 7.0) * 0.4;
float open = VC.r;
Ao = open;
if (More.x > 0.5) {
	// Built rock as a tank's is (24 Dec: at 5 m it was one blue with soft blobs): crevices that go black, cracks, strata at one height (ledges),
	// dark undersides, a film of algae and patches of coralline pink on what faces the light, and pale sediment lying on the tops
	float crev = smoothstep(0.20, 0.85, open);
	float cracks = smoothstep(0.06, 0.0, abs(bt.noise(p.xy * 2.3 + p.z * 1.9 + 3.0) - 0.5)) * 0.6 + smoothstep(0.05, 0.0, abs(bt.noise(p.yz * 5.1 + p.x * 4.3 + 11.0) - 0.5)) * 0.4;
	float ledge = bt.noise(float2(p.z * 7.0 + 1.8 * bt.noise(p.xy * 0.7), 5.0));
	base *= Tint.rgb * lerp(1.0, 0.45 + 1.1 * blotch, Face.z) * lerp(0.04, 1.0, crev) * (1.0 - 0.85 * cracks) * (0.50 + 0.70 * ledge * ledge);
	base *= lerp(0.40, 1.0, smoothstep(-0.5, 0.35, n.z));
	float algae = smoothstep(0.52, 0.74, bt.noise(p.xy * 1.3 + p.z * 0.9 + 20.0)) * saturate(n.z);
	base = lerp(base, base * float3(0.55, 0.95, 0.40) + float3(0.0, 0.006, 0.0), 0.55 * algae);
	float pink = smoothstep(0.60, 0.80, bt.noise(p.yz * 2.1 + p.x * 1.7 + 50.0)) * crev;
	base = lerp(base, float3(0.150, 0.060, 0.095), 0.5 * pink);
	float dust = smoothstep(0.72, 0.96, n.z) * (0.25 + 0.75 * bt.noise(p.xy * 4.0 + 9.0)) * crev;
	base = lerp(base, float3(0.16, 0.15, 0.13), 0.32 * dust);                    // at .6 of a paler dust the rock's tops were as bright as half the sand
	Ao = crev * crev;
} else {
	// Sand: ripples 10 cm from crest to crest that wander, their troughs darker (the dark grains lie there); they go out before they are finer
	// than the picture. Darker patches, and flecks of detritus near the glass
	base *= Tint.rgb * lerp(1.0, 0.45 + 1.1 * blotch, Face.z) * lerp(0.45, 1.0, open);
	float near = 1.0 - smoothstep(8.5, 13.5, path);
	float ph = 6.2832 * (dot(p.xy, float2(0.94, 0.34)) / 0.10 + bt.noise(p.xy * 0.55) * 2.6 + bt.noise(p.xy * 1.7 + 4.0) * 0.5);
	Nrm = normalize(Nrm + float3(0.94, 0.34, 0.0) * (0.30 * cos(ph) * near));
	base *= 1.0 - 0.14 * near * (0.5 - 0.5 * sin(ph));
	float patch = smoothstep(0.50, 0.80, bt.noise(p.xy * 0.33 + 4.0));
	float fleck = smoothstep(0.80, 0.93, bt.noise(p.xy * 11.0)) * smoothstep(0.35, 0.70, bt.noise(p.xy * 0.8 + 9.0));
	base *= (1.0 - 0.22 * patch) * (1.0 - 0.5 * fleck * near);
}
base *= lerp(1.0, 0.6, smoothstep(11.0, 19.0, p.x));                   // far back the floor is darker, so its far edge is lost in the water (.35 until the spots'
                                                                       // light was spread over 6 to 18 m: with both, the sand ended in an edge 14 m in)
float3 loss = bt.tint(path);
Rough = Face.y;
Spec = Face.w * loss.g;
return saturate(base * loss);
