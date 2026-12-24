// The big tank's sand and its built rock: one photographed tile laid on from three sides. Vertex colour: r how open to the light; the rock's also g, b (below).
// Inputs: WP, Cam, Fwd, Near; ColourTex, NormalTex; VC; Tint (rgb, w tiles a metre); Face (relief, roughness, how blotched, specular); More (x: 1 for rock, 0 for sand; y: 1 for the ledges' darker rock).
// The sand's: 1 - VC.g is how much gravel lies there (bigtank_rock.py: at the ledges' feet; the earlier sands have none).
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
	// Built rock as a big tank's is (Georgia's, on film: broken, layered, blue-grey, its worn edges pale, crusts on it, sand lying in it and against it).
	// The shape is a scan's (bigtank_rock.py), and so are the vertices: VC.g the scan's own light and dark (0.5 its mean), VC.b height over the sand / 0.5 m
	float crev = smoothstep(0.18, 0.75, open), edge = smoothstep(0.68, 0.92, open);
	float tone = clamp(VC.g * 2.0, 0.25, 1.9);
	float cracks = smoothstep(0.05, 0.0, abs(bt.noise(p.xy * 2.3 + p.z * 1.9 + 3.0) - 0.5));
	// (the tile is a photograph of live rock, with coralline mauve all over it: the ledges take its light and dark and next to nothing of its colour)
	base = lerp(base * Tint.rgb, dot(base * Tint.rgb, float3(0.2126, 0.7152, 0.0722)) * float3(1.12, 0.99, 0.80), 0.92 * More.y);
	tone = lerp(tone, min(tone, 1.4), More.y);
	base *= lerp(1.0, 0.45 + 1.1 * blotch, Face.z) * tone * lerp(0.05, 1.0, crev) * (1.0 - 0.45 * cracks) * (1.0 + lerp(0.7, 0.35, More.y) * edge * lerp(0.35, 1.0, VC.a));
	base *= lerp(0.45, 1.0, smoothstep(-0.5, 0.35, n.z));
	float ledge = More.y;                                               // the ledges (24 Dec, evening): darker than the sand, near neutral, no coralline pink
	float algae = smoothstep(0.50, 0.72, bt.noise(p.xy * 1.3 + p.z * 0.9 + 20.0)) * saturate(n.z + 0.2);
	base = lerp(base, base * float3(0.60, 0.95, 0.42) + float3(0.0, 0.006, 0.0), 0.6 * algae);
	// crusts: coralline pink where it is shaded, and pale cream ones in patches with ragged rims
	float rag = bt.noise(p.xy * 9.0 + p.z * 7.0) * 0.6 + bt.noise(p.yz * 21.0 + p.x * 17.0) * 0.4;
	float pink = smoothstep(0.60, 0.70, bt.noise(p.yz * 2.1 + p.x * 1.7 + 50.0) * 0.8 + rag * 0.2) * crev;
	base = lerp(base, float3(0.150, 0.060, 0.095) * (0.6 + 0.8 * rag) * tone, 0.55 * pink * (1.0 - ledge));
	// theirs instead: warm brown and olive films in broad ragged patches, thin enough for the rock's own light and dark to show through
	float brown = smoothstep(0.50, 0.66, bt.noise(p.yz * 1.3 + p.x * 1.1 + 31.0) * 0.75 + rag * 0.25) * crev;
	float olive = smoothstep(0.52, 0.66, bt.noise(p.xy * 1.6 + p.z * 1.2 + 63.0) * 0.75 + rag * 0.25) * crev * saturate(n.z + 0.35);
	base = lerp(base, float3(0.092, 0.064, 0.040) * (0.6 + 0.8 * rag) * tone, 0.50 * brown * ledge);
	base = lerp(base, float3(0.066, 0.070, 0.032) * (0.6 + 0.8 * rag) * tone, 0.55 * olive * ledge);
	float pale = smoothstep(0.63, 0.69, bt.noise(p.xy * 1.9 + p.z * 2.4 + 80.0) * 0.72 + rag * 0.28) * crev * smoothstep(-0.3, 0.2, n.z);
	float mine = VC.a;                                                  // each rock its own share of the pale crust and of sand on its top: some have next to none
	base = lerp(base, float3(0.21, 0.20, 0.165) * (0.55 + 0.9 * rag) * tone, 0.65 * pale * lerp(0.05, 1.0, mine) * lerp(1.0, 0.35, ledge));
	// sand on the ledges, and blown up against the foot
	float dust = smoothstep(0.78, 0.97, n.z) * smoothstep(0.35, 0.70, bt.noise(p.xy * 3.0 + 9.0)) * smoothstep(0.15, 0.5, open);
	float skirt = 1.0 - smoothstep(0.02, 0.16, VC.b + 0.10 * (rag - 0.5));
	base = lerp(base, float3(0.19, 0.18, 0.155) * (0.8 + 0.4 * rag), saturate(lerp(0.45, 0.18, More.y) * dust * lerp(0.15, 1.0, frac(mine * 7.3)) + 0.8 * skirt * lerp(0.35, 1.0, crev)));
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
	float gravel = saturate(1.0 - VC.g);                                // stones of 1 to 4 cm, thick against the rock and thinning out over the sand
	if (gravel > 0.01) {                                                // each a lump of its own: one to a cell of 4.5 cm, turned and stretched its own way
		float2 g = p.xy * 22.0, cell = floor(g), lean = 0.0;
		float best = -1.0, who = 0.0;
		for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
			float2 at = cell + float2(i, j);
			float h = bt.hash(at), h2 = bt.hash(at + 57.0), h3 = bt.hash(at + 113.0);
			if (h > gravel * 0.85) continue;
			float2 d = g - at - 0.5 - 0.5 * (float2(h2, h3) - 0.5);
			float turn = h3 * 6.2832, r = 0.16 + 0.32 * h2 * h2;
			float2 e = float2(dot(d, float2(cos(turn), sin(turn))), dot(d, float2(-sin(turn), cos(turn))) * (1.2 + 0.7 * h3)) / r;
			float k = 1.0 - dot(e, e) + 0.7 * (bt.noise(g * 4.0 + 90.0 * h) - 0.5);
			if (k > best) { best = k; who = frac(h2 * 7.0 + h3); lean = d / r; }
		}
		float stone = smoothstep(0.0, 0.30, best) * near;
		base *= 1.0 - 0.40 * near * smoothstep(-0.7, 0.0, best) * (1.0 - stone);        // the dark where it sits in the sand
		base = lerp(base, float3(0.125, 0.112, 0.090) * (0.45 + 1.0 * who), 0.92 * stone);
		Nrm = normalize(Nrm + float3(lean, 0.0) * 0.9 * stone);
	}
}
base *= lerp(1.0, 0.6, smoothstep(11.0, 19.0, p.x));                   // far back the floor is darker, so its far edge is lost in the water (.35 until the spots'
                                                                       // light was spread over 6 to 18 m: with both, the sand ended in an edge 14 m in)
float3 loss = bt.tint(path);
Rough = Face.y;
Spec = Face.w * loss.g;
return saturate(base * loss);
