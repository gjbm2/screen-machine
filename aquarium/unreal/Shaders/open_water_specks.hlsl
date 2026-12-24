// A speck: a soft dot in the same moving light as everything else. Inputs: WP, UV, Light, Snow, Cam, Fwd, Near; SeaCaustic, SeaSlope.
float2 d = UV * 2 - 1;
float a = saturate(1 - dot(d, d));
float3 p = WP * 0.01;
float c = ow.caustic(SeaCaustic, SeaCausticSampler, SeaSlope, SeaSlopeSampler, p, 0.08).g;
return float3(@OW_SPECK_COLOUR@) * Snow * a * a * Light * (0.35 * Sky.w + 0.65 * c * Sun.w) * ow.daylight(ow.depth(p)) * ow.tint(ow.water_path(WP, Cam, Fwd, Near));
