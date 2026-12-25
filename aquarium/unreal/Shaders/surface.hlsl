// The underside of the water surface, unlit: no reflection pass. Outside Snell's window a facet mirrors the water and reef
// below; inside it the sky and the sun come through. The waves are the plug-in's sea (SMSeaSample.ush).
// Inputs: WP, Calm (where this point was before the waves moved it), Cam, Fwd, Near, S0, Phase, SunColor; SeaMove, SeaSlope,
// SeaWake and SeaWash: a boat's (SMWakeSample.ush).
float2 p = Calm.xy * 0.01;
float3 dir = normalize(WP - Cam);
float path = aq.water_path(WP, Cam, Fwd, Near);
float2 dx = ddx(p), dy = ddy(p);
FSMBoat boat = SMWakeBoat(SeaWake);
float2 now = WP.xy * 0.01;
float4 wake = SMWakeAt(SeaWake, SeaWakeSampler, boat, now, ddx(now), ddy(now));      // height, slopes, how smooth
wake.w *= 0.75;                                                                    // churned water keeps some of its ripples
FSMSeaPoint s = SMWakeSeaSlope(SeaSlope, SeaSlopeSampler, SeaMove, SeaMoveSampler, p, dx, dy, wake.w);
float2 swell = SMSeaSwell(SeaMove, p, S0, Phase).yz;
float2 sl = s.Slope * @STEEP@ + swell;      // steeper than it is: at this angle a true sea shows few glints
sl += wake.yz / (1 + 1.5 * length(wake.yz));      // a boat's waves as they are: steeper, whole swells of its wake tip into the window as white ovals
float3 n = normalize(float3(-sl, 1.0));                        // out of the water
// The waves too fine for this pixel have not gone: they spread its facets over a range of tilts, and the edge of the window
// with them. Without that every glint is a flake with a hard edge. Slope variances of the tiles, and their typical wavenumbers.
float reach = max(length(dx), length(dy)), across = min(length(dx), length(dy));
float f = max(reach / 8.0, across);                            // what the 8-fold anisotropic filter leaves blurred, m
float3 lost = 1 - exp(-f * f * float3(6.0, 90.0, 1400.0));
lost *= float3(1, (1 - 0.65 * wake.w) * (1 - 0.65 * wake.w), (1 - wake.w) * (1 - wake.w));
// How steep the waves are now, mean square, 1 = in a wind of 7 m/s; near 0 in a calm: a clear mirror with the reef in it, and a sharp window.
// (SMSea.usf puts it there. Read here and not in SMSeaSample.ush: a change to that file makes every material of the reef compile again.)
float rough = SeaMove.Load(int4(1, 0, 2, 0)).a;
float sigma = sqrt(dot(lost, float3(0.0054, 0.0046, 0.0058)) * @STEEP@ * @STEEP@ * rough + @GLINT_SOFT@ * @GLINT_SOFT@ * lerp(0.15, 1.0, min(rough, 1.0)));
float ci = max(dot(dir, n), 0.0);
float side = max(length(dir - ci * n), 1e-3);
float3 along = (dir - ci * n) / side;

// the mirror: the reef below (its mean height and colour), hidden by water with distance
float3 r = dir - 2 * ci * n;
r.z = min(r.z, -0.03);
r = normalize(r);
float3 T = exp(-float3(@SIGMA@) * ((@SURFACE_M@ + 0.4) / -r.z));
float2 hit = p + r.xy * ((@SURFACE_M@ + 0.4) / -r.z);
float patchy = 0.5 + 0.5 * sin(hit.x * 2.1 + 1.7 * sin(hit.y * 1.3)) * sin(hit.y * 2.7 + 1.3 * sin(hit.x * 0.9));
float3 reef = lerp(float3(0.08, 0.07, 0.045), float3(0.42, 0.38, 0.30), patchy * patchy) * @REEF_LIGHT@;
// a facet lying nearly flat along the view shows the lit water far off, one that leans to us the dark below: that is what draws the waves
float down = smoothstep(0.02, 0.62, -r.z);
float3 mirror = lerp(aq.veil(r) * @MIRROR@ * lerp(2.5, 0.2, sqrt(down)), reef, T);
// A boat hangs upside down in it, torn by the waves, and so does its wash. The slopes are nearly the true ones here: how far a shape is torn shows.
if (boat.On > 0) {
	float2 ts = (s.Slope + wake.yz) * 1.15 + swell;
	float3 tn = normalize(float3(-ts, 1)), td = dir - 2 * max(dot(dir, tn), 0) * tn;
	td = normalize(float3(td.xy, min(td.z, -0.02)));
	float3 from = float3(now, WP.z * 0.01 - @SURFACE_M@);
	float2 across = SMWashNear(boat);
	float way = dot(td.xy, across), t = (dot(boat.TrailAt - from.xy, across) + SM_WASH_FORE) / (abs(way) > 1e-4 ? way : 1e-4);
	if (t > 0 && t < 14) {
		float3 at = from + td * t;
		float along = dot(at.xy - boat.TrailAt, boat.TrailAhead);
		float3 wash = SMWashAt(SeaWash, SeaWashSampler, float2(along, at.z), 2);
		wash *= smoothstep(0.1, 1.0, dot(boat.At - boat.TrailAt, boat.TrailAhead) + SM_BOAT_SHAFT.x - along);          // its double comes up behind the stern, not on a line
		mirror = lerp(mirror, lerp(aq.veil(td), SMWashLight(wash, SunColor.rgb * Sun.w, Sky.rgb * Sky.w), exp(-float3(@SIGMA@) * t)), 0.8 * wash.x);
	}
	if (boat.Here > 0) {
		float2 at = SMWakeLocal(boat, from.xy);
		float3 bd = float3(dot(td.xy, boat.Ahead), dot(td.xy, float2(-boat.Ahead.y, boat.Ahead.x)), 0);
		bd.z = td.z - boat.Pitch * bd.x - boat.Roll * bd.y;
		float2 hull = SMHullSeen(float3(at, min(from.z, 0.3) - 0.004 - SMWakeDeck(boat, at)), bd, 0.03 + min(sigma, 0.15));
		// its paint in its own shade, on average (wip/boat: the baked light times the texture)
		mirror = lerp(mirror, lerp(aq.veil(td), float3(0.018, 0.038, 0.050) * Sky.rgb * Sky.w, exp(-float3(@SIGMA@) * hull.y)), hull.x);
	}
}

// the window: the share of the pixel's facets that are inside it, and the mean cosine of those (critical angle: cos 0.6613)
float w = sigma * side, z = (ci - 0.6613) / w;
float inside = 1.0 / (1.0 + exp(-1.7 * clamp(z, -8.0, 8.0)));
float c2 = min(0.6613 + w * log(1.0 + exp(1.7 * clamp(z, -8.0, 40.0))) / 1.7, 1.0);
float ct = sqrt(saturate(1 - 1.777 * (1 - c2 * c2)));
float3 tr = along * sqrt(saturate(1 - ct * ct)) + n * ct;
float rs = (1.333 * c2 - ct) / (1.333 * c2 + ct), rp = (1.333 * ct - c2) / (1.333 * ct + c2);
float through = 1 - 0.5 * (rs * rs + rp * rp);
float3 us = aq.to_sun();
float3 sun_air = normalize(float3(us.xy * 1.333, sqrt(max(1 - 1.777 * dot(us.xy, us.xy), 0.04))));
float mu = saturate(dot(tr, sun_air));
// the rim of the window shows the whole horizon squeezed together, dim and hazy; further in the sky is open: soft rims, bright hearts
float3 above = float3(0.62, 0.85, 1.0) * lerp(1.0, SunColor.rgb, 0.7) * @SKY@ * Sky.rgb * Sky.w * lerp(0.22, 1.9, smoothstep(0.05, 0.85, ct));
float3 disc = SunColor.rgb * @SKY@ * Sun.w * (0.8 * mu * mu * mu + 3.0 * pow(mu, 24.0) + 18.0 * pow(mu, 400.0));
float3 col = lerp(mirror, above + disc, inside * through);
// foam on the crests that fold over, only in a lively wind: light comes through it from everywhere, and no mirror
col = lerp(col, above * 0.45, 0.7 * smoothstep(0.25, 0.9, s.Foam));
return col * exp(-(float3(@SIGMA@) - @SIGMA_FOG@) * path);
