// A speck: a soft dot, lit by the same shafts and caustics as the reef. Inputs: WP, UV, Light, Snow, Cam, Fwd, Near; SeaCaustic.
float2 d = UV * 2 - 1;
float a = saturate(1 - dot(d, d));
float3 p = WP * 0.01;
float c = SMSeaCaustic(SeaCaustic, SeaCausticSampler, aq.sun_foot(p), max(@SURFACE_M@ - p.z, 0.3), 0.08).g;
return float3(0.85, 0.95, 1.0) * @SNOW_LIGHT@ * Snow * a * a * Light * (0.35 * Sky.w + 0.65 * c * Sun.w) * aq.tint(aq.water_path(WP, Cam, Fwd, Near));
