	// ---- the sun's light gathered by the waves, 1 = calm water. Needs SMSeaSample.ush and the maps SeaCaustic, SeaSlope.
	// The plug-in follows the beams down to 3.3 m. Below that only the longer waves still draw lines, for the short ones have crossed over and
	// evened out: here the slopes are read as blurred as the depth calls for, and where the light from them lands is worked out on the spot:
	// a point q of the surface lights q + depth * bend * slope(q), so its light is one over that map's determinant.
	float2 leaning(Texture2DArray Slope, SamplerState SlopeSampler, float2 q, float wide) {
		float2 x = float2(wide, 0), y = float2(0, wide);
		return Slope.SampleGrad(SlopeSampler, float3(SMSeaUV(q, 0), 0), SMSeaUV(x, 0), SMSeaUV(y, 0)).xy
			+ Slope.SampleGrad(SlopeSampler, float3(SMSeaUV(q, 1), 1), SMSeaUV(x, 1), SMSeaUV(y, 1)).xy;
	}
	float3 deep(Texture2DArray Slope, SamplerState SlopeSampler, float2 q, float d) {
		float wide = 0.06 + 0.022 * d, e = 1.2 * wide, b = 0.25 * d;
		float2 s = q - b * leaning(Slope, SlopeSampler, q, wide);
		float2 hx = (leaning(Slope, SlopeSampler, s + float2(e, 0), wide) - leaning(Slope, SlopeSampler, s - float2(e, 0), wide)) / (2 * e);
		float2 hy = (leaning(Slope, SlopeSampler, s + float2(0, e), wide) - leaning(Slope, SlopeSampler, s - float2(0, e), wide)) / (2 * e);
		float3 k = b * float3(0.97, 1.0, 1.04);
		float3 det = (1 + k * hx.x) * (1 + k * hy.y) - k * k * hx.y * hy.x;
		return @OW_DEEP_MEAN@ / sqrt(det * det + 0.09);
	}
	// p: the lit point, m. size: metres that one pixel covers there.
	float3 caustic(Texture2DArray Caustic, SamplerState CausticSampler, Texture2DArray Slope, SamplerState SlopeSampler, float3 p, float size) {
		float d = max(depth(p), 0.05);
		float2 q = sun_foot(p);
		float3 c = 1;
		if (d < 4.4) c = SMSeaCaustic(Caustic, CausticSampler, q, d, size);
#if @OW_IS_DEEP@
		if (d > 3.0) c = lerp(c, deep(Slope, SlopeSampler, q, d), smoothstep(3.0, 4.4, d));
#endif
		return lerp(1, c, @OW_CAUSTIC@ * exp(-d / @OW_CAUSTIC_FADE@));      // light scattered on the way fills the dark between the lines
	}
	// how much of the sea over q is white water, 0..1, blurred over about `wide` metres: the two longer tiles' foam. Only a storm reads it.
	float whitewater(Texture2DArray Slope, SamplerState SlopeSampler, float2 q, float wide) {
		float n, h, k;
		Slope.GetDimensions(n, h, k);
		float a = Slope.SampleLevel(SlopeSampler, float3(SMSeaUV(q, 0), 0), max(log2(wide * n / 23.0), 0.0)).w;
		float b = Slope.SampleLevel(SlopeSampler, float3(SMSeaUV(q, 1), 1), max(log2(wide * n / 7.3), 0.0)).w;
		return saturate(a + b);
	}
