// The kelp forest's rock (the ledge, the boulders): its maps laid on from three directions in the world, repeating every @TILE@ m (kelp_plant_skin.py,
// ROCK_TILE), tinted by its vertex colour (as written: the map's tint / 2). Inputs: WP (world, cm), N (the vertex normal, world), VC, ColTex, NrmTex.
// Returns the base colour. Nrm: world-space normal; Rough.
float3 p = WP * (0.01 / @TILE@);
float3 w = pow(abs(N), 4.0);
w /= max(w.x + w.y + w.z, 1e-5);
float3 c = ColTex.Sample(ColTexSampler, p.yz).rgb * w.x + ColTex.Sample(ColTexSampler, p.xz).rgb * w.y + ColTex.Sample(ColTexSampler, p.xy).rgb * w.z;
float2 nx = NrmTex.Sample(NrmTexSampler, p.yz).xy * 2.0 - 1.0, ny = NrmTex.Sample(NrmTexSampler, p.xz).xy * 2.0 - 1.0, nz = NrmTex.Sample(NrmTexSampler, p.xy).xy * 2.0 - 1.0;
// each projection's relief tilts the normal within its own plane ("whiteout" blending)
float3 b = float3(0.0, nx.x, nx.y) * w.x + float3(ny.x, 0.0, ny.y) * w.y + float3(nz.x, nz.y, 0.0) * w.z;
Nrm = normalize(N + @RELIEF@ * b);
Rough = @ROUGH@;
return c * saturate(VC.rgb * 2.0);
