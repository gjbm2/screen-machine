// own_skin of the cichlids (aq_scene_fish.fish): colour follows rank. Shade (the record's x[2], through g.vertex): 1 a senior, as painted; 0 a junior, washed out,
// its bars hardly darker than the rest. Washed: what the colours pale towards (linear), w: the painted fish's usual brightness.
{
	float senior = saturate(Shade), light = dot(base, float3(0.2126, 0.7152, 0.0722));
	float3 pale = Washed.rgb * (0.62 + 0.38 * light / Washed.w);
	base = lerp(base, pale, 0.66 * (1.0 - senior) * (1.0 - step(0.5, VC.b)));
}
