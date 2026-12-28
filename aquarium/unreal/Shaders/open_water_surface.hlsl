// The surface from below, unlit: it is its own mirror. Outside Snell's window a facet shows the water under it, inside it what is above comes through
// with the sun. The waves are the plug-in's sea. Optics as the reef's (surface.hlsl); the mirror shows this water's own light and its own floor.
// A scene's own files can stand at two places: rings and wakes that add to the slope `sl` at `p`, and things that hang in the mirror (`mirror`, along `r` from `p`).
// Inputs: WP, Calm (where this point was before the waves moved it), Cam, Fwd, Near, S0, Phase, SunColor; SeaMove, SeaSlope.
float2 p = Calm.xy * 0.01;
float3 dir = normalize(WP - Cam);
float path = ow.water_path(WP, Cam, Fwd, Near);
float2 dx = ddx(p), dy = ddy(p);
FSMSeaPoint s = SMSeaSlope(SeaSlope, SeaSlopeSampler, SeaMove, SeaMoveSampler, p, dx, dy);
float2 sl = s.Slope * @OW_STEEP@ + SMSeaSwell(SeaMove, p, S0, Phase).yz;
{
@OW_RIPPLE@
}
float3 n = normalize(float3(-sl, 1.0));                        // out of the water
// waves too fine for this pixel spread its facets over a range of tilts, and the edge of the window with them (slope variances of the three tiles,
// and their typical wavenumbers); without that every glint is a flake with a hard edge
float reach = max(length(dx), length(dy)), across = min(length(dx), length(dy));
float f = max(reach / 8.0, across);                            // what the 8-fold anisotropic filter leaves blurred, m
float3 lost = 1 - exp(-f * f * float3(6.0, 90.0, 1400.0));
float rough = SeaMove.Load(int4(1, 0, 2, 0)).a;                // how steep the waves are now, mean square, 1 = a wind of 7 m/s
float sigma = sqrt(dot(lost, float3(0.0054, 0.0046, 0.0058)) * @OW_STEEP@ * @OW_STEEP@ * rough + @OW_SOFT@ * @OW_SOFT@ * lerp(0.15, 1.0, min(rough, 1.0)));
sigma *= 1 + 1.5 * ow.storm;                                   // a storm's surface is torn finer than its maps hold: the window breaks up
float ci = max(dot(dir, n), 0.0);
float side = max(length(dir - ci * n), 1e-3);
float3 along = (dir - ci * n) / side;

// the mirror: the floor, if there is one, hidden by water with distance, and the water's own light
float3 r = dir - 2 * ci * n;
r.z = min(r.z, -0.03);
r = normalize(r);
float down = (@OW_SURFACE@ - @OW_BED@) / -r.z;
float3 T = exp(-ow.loss() * down);
float3 mirror = lerp(ow.veil(r) * @OW_MIRROR@, float3(@OW_FLOOR@) * ow.lit(float3(0, 0, 1), @OW_SURFACE@ - @OW_BED@, 1), T);

{
@OW_MIRRORED@
}

// the window: the share of the pixel's facets that are inside it, and the mean cosine of those (critical angle: cos 0.6613)
float w = sigma * side, z = (ci - 0.6613) / w;
float inside = 1.0 / (1.0 + exp(-1.7 * clamp(z, -8.0, 8.0)));
float c2 = min(0.6613 + w * log(1.0 + exp(1.7 * clamp(z, -8.0, 40.0))) / 1.7, 1.0);
float ct = sqrt(saturate(1 - 1.777 * (1 - c2 * c2)));
float3 tr = along * sqrt(saturate(1 - ct * ct)) + n * ct;      // the way it goes on in air
float rs = (1.333 * c2 - ct) / (1.333 * c2 + ct), rp = (1.333 * ct - c2) / (1.333 * ct + c2);
float share = 1 - 0.5 * (rs * rs + rp * rp);
float3 us = ow.to_sun();
float3 sun_air = normalize(float3(us.xy * 1.333, sqrt(max(1 - 1.777 * dot(us.xy, us.xy), 0.04))));
float mu = saturate(dot(tr, sun_air));
// above.window: the sky seen through the window only, not the light it sends down (ZENITH lights the fish too). The open ocean's 2.5 keeps its sun patches
// at about 2.5-3x SDR white for HDR at the shared exposure -0.75 (aquarium/handover/platform/look/hdr-open-ocean.md, 25 Dec)
float3 over = ow.above(tr, p) * ow.sky.rgb * ow.sky.w * @OW_WINDOW@;
over = lerp(over, ow.lum3(over) * float3(0.80, 0.88, 0.96) * 0.7, 0.8 * ow.storm);              // a storm's sky: low grey cloud
float3 disc = SunColor.rgb * @OW_SUN@ * ow.sun.w * (1 - 0.85 * ow.storm) * (0.8 * mu * mu * mu + 3.0 * pow(mu, 24.0) + 18.0 * pow(mu, 400.0));
float3 col = lerp(mirror, over + disc, inside * share);
// foam on the crests that fold over: light comes through it from everywhere, and it is no mirror. In a storm more crests break and their foam lies
// on in streaks and patches, milky with the light from above
float foam = s.Foam;
#if @OW_STORMY@
foam = saturate(foam * (1 + 1.5 * ow.storm) + 0.3 * ow.storm * smoothstep(0.5, 0.85, ow.noise(float3(p * 0.45, ow.clock * 0.06))));
#endif
col = lerp(col, over * 0.45 + 0.25 * ow.storm * ow.lum3(ow.veil(float3(0, 0, 1))), (0.7 + 0.25 * ow.storm) * smoothstep(0.25 - 0.15 * ow.storm, 0.9 - 0.3 * ow.storm, foam));
col *= ow.tint(path + @OW_NEUTRAL@);
#if @OW_GOLDEN@
// a low sun: the water takes the red out of all it holds within metres, but what comes straight in through the window, the sun itself, its bright patch and
// the glints round it, is still gold seen from a few metres under, most towards the sun and less with the water between (underwater film of sunset at sea)
{
	float toward = saturate(dot(dir, us));
	toward *= toward;
	col = ow.golden(col, 1.6 * inside * share * (0.35 + 0.65 * toward) * exp(-max(path - 2.0, 0.0) / 16.0));
}
#endif
return lerp(ow.veil(dir) * ow.tint(@OW_FAR@ + @OW_NEUTRAL@), col, exp(-@OW_FOG@ * max(path - @OW_FAR@, 0)));      // past the reach of the engine's fog it goes on here
