// A speck: a soft dot in the same moving light as everything else. Inputs: WP, UV, Light, Snow, Cam, Fwd, Near; SeaCaustic, SeaSlope.
float2 d = UV * 2 - 1;
float a = saturate(1 - dot(d, d));
float3 p = WP * 0.01;
float c = ow.caustic(SeaCaustic, SeaCausticSampler, SeaSlope, SeaSlopeSampler, p, 0.08).g;
float air = ow.storm * exp(-max(ow.depth(p), 0.0) / 1.5);                                     // a storm's: in the upper water as many are air as specks, and brighter
return lerp(float3(@OW_SPECK_COLOUR@), float3(1.0, 1.0, 1.0), air) * (1 + 3.0 * air) * Snow * a * a * Light * (0.35 * ow.sky.w + 0.65 * c * ow.sun.w) * ow.daylight(ow.depth(p)) * ow.tint(ow.water_path(WP, Cam, Fwd, Near));
