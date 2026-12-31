// Drifting specks: one mesh of 5,000 quads, each with its speck's random numbers in its colour. They ride the scene's own water (its swell with depth,
// its tide) and wrap round a box in front of the glass. Never thinner than a pixel and a bit: the light, not the size, falls with distance.
// Inputs: UV (corner), VC (random), T (the clock), Cam, Right, Up, Near, Px (tan of half a pixel). Out: Light (how much of a full speck is left).
float3 box = float3(@OW_SPECK_BOX@), at = float3(@OW_SPECK_AT@);                               // cm
// its place comes from its random numbers, not from its corners: those could wrap round the box one by one
float4 v = round(VC * 255.0);
float3 home = frac(float3(dot(v, float4(0.6180, 0.0137, 0.3719, 0.1071)), dot(v, float4(0.2361, 0.7549, 0.0291, 0.4142)), dot(v, float4(0.0443, 0.3247, 0.8191, 0.7321))));
float big = pow(VC.a, @OW_SPECK_FEW@);                                                          // most are fine, a few are flakes
// all that goes on for ever goes a whole number of boxes, or of turns, in the clock's 3000 s
float3 own = float3((VC.rg - 0.5) * 2.0 * @OW_SPECK_STRAY@, -@OW_SPECK_SINK@ * (0.6 + 0.8 * big)) + float3(@OW_SPECK_TIDE@);
float3 c = home * box + round(own * 3000.0 / box) * box / 3000.0 * T + 1.6 * sin(T * round((0.35 + 0.4 * VC.gbr) * 477.46) / 477.46 + 40.0 * VC.rgb);
float3 u = frac(c / box + 0.5) - 0.5;
c = u * box + at;
c += ow.carried(c * 0.01, T) * 100.0;
float dist = length(c - Cam);
float size = lerp(@OW_SPECK_SIZE@, big);                                                        // radius, cm
float seen = max(size, dist * Px * 0.9);
float3 edge = smoothstep(0.5, 0.42, abs(u));                                                    // none comes or goes at the box's faces at a stroke
Light = (size * size) / (seen * seen) * edge.x * edge.y * edge.z * smoothstep(1.02, 1.12, dist / max(Near, 1.0)) * (c.z < 100.0 * @OW_SURFACE@ - 3.0 ? 1.0 : 0.0);
return c + (Right * (UV.x * 2 - 1) + Up * (UV.y * 2 - 1)) * seen;
