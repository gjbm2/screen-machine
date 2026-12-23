// The underside of the water surface, unlit: no reflection pass. Outside Snell's window a facet is a perfect mirror of
// the water and reef below; inside it, the sky and the sun's glitter come through.
// Inputs: WP, Cam, Fwd, Near, Time.
float2 p = WP.xy * 0.01;
float3 dir = normalize(WP - Cam);
float path = aq.water_path(WP, Cam, Fwd, Near);
float foot = path * 0.0009 / max(dir.z, 0.05);                 // a pixel's reach along the surface: finer waves would only boil
float2 sl = 1.4 * aq.slope(p, Time, foot * 0.35);
// ripples too short to focus light at the reef, but they break up the mirror
#define RIPPLE(kx, ky, steep, w) { float2 k = float2(kx, ky); float k2 = dot(k, k); \
	sl += k / sqrt(k2) * (steep * exp(-0.06 * k2 * foot * foot) * cos(dot(k, p) - w * Time)); }
@RIPPLES@
#undef RIPPLE
sl *= 1.9;
float3 n = normalize(float3(-sl, 1.0));                        // out of the water
float ci = max(dot(dir, n), 0.0);
float3 r = dir - 2 * ci * n;
r.z = min(r.z, -0.03);
r = normalize(r);
// what the mirror shows: the reef below (its mean height and colour), hidden by water with distance
float3 T = exp(-float3(@SIGMA@) * ((@SURFACE_M@ + 0.4) / -r.z));
float2 hit = p + r.xy * ((@SURFACE_M@ + 0.4) / -r.z);
float patchy = 0.5 + 0.5 * sin(hit.x * 2.1 + 1.7 * sin(hit.y * 1.3)) * sin(hit.y * 2.7 + 1.3 * sin(hit.x * 0.9));
float3 reef = lerp(float3(0.08, 0.07, 0.045), float3(0.42, 0.38, 0.30), patchy * patchy) * @REEF_LIGHT@;
float3 mirror = lerp(aq.veil(r), reef, T);
float3 tr = refract(dir, -n, 1.333);
float3 col = mirror;
if (dot(tr, tr) > 0.0) {
	float ct = max(dot(tr, n), 0.0);
	float rs = (1.333 * ci - ct) / (1.333 * ci + ct), rp = (1.333 * ct - ci) / (1.333 * ct + ci);
	float F = 0.5 * (rs * rs + rp * rp);
	float3 sun_air = normalize(float3(aq.to_sun().xy * 1.333, sqrt(max(1 - 1.777 * dot(aq.to_sun().xy, aq.to_sun().xy), 0.04))));
	float mu = saturate(dot(tr, sun_air));
	float3 above = float3(0.62, 0.85, 1.0) * @SKY@ * Sky.rgb * Sky.w * lerp(1.5, 0.8, tr.z);
	float3 disc = float3(1.0, 0.96, 0.88) * @SKY@ * Sun.w * (1.5 * pow(mu, 4.0) + 7.0 * pow(mu, 30.0) + 60.0 * pow(mu, 900.0));
	// just inside the window a facet shows only the dim edge of the sky: the glints have soft rims and bright hearts
	col = lerp((above + disc) * lerp(0.10, 1.25, smoothstep(0.0, 0.55, ct)), mirror, F);
}
return col * exp(-(float3(@SIGMA@) - @SIGMA_FOG@) * path);
