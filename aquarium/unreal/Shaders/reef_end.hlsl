// The end of every reef pixel shader: the caustics' coloured edges, then the water's loss of colour.
#if !defined(LUMEN_CARD_CAPTURE)
if (path < 9.0) {
	float depth = max(@SURFACE_M@ - p.z, 0.3);
	float3 c = SMSeaCaustic(SeaCaustic, SeaCausticSampler, aq.sun_foot(p), depth, path * 0.0007);
	float3 fringe = c / max(dot(c, 1.0 / 3.0), 1e-3);
	base *= lerp(1.0, fringe, Fringe * saturate(dot(nrm, to_sun) * 2) * saturate((9.0 - path) / 3.0));
}
#endif
float3 loss = aq.tint(path);
Nrm = nrm;
Rough = rough;
Spec = spec * loss.g;
Ao = ao;
Sss = saturate(sss * loss);
return saturate(base * loss);
