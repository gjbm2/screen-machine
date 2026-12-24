// The water as a volume in the engine's fog, which has one extinction for all colours: light scattered at a distance is dimmed here by the extra
// loss of its colour over it, which makes the result right for three. Inputs: WP, Cam, Fwd, Near. Out: Albedo (for the sun's shafts).
float path = ow.water_path(WP, Cam, Fwd, Near);
float3 extra = exp(-(ow.loss() - @OW_FOG@) * path);
Albedo = saturate(float3(@OW_SHAFT@) * ow.daylight(ow.depth(WP * 0.01)) * extra);
return ow.veil(normalize(WP - Cam)) * ow.loss() * extra;
