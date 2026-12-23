// The water column, over everything opaque: per-channel extinction with distance, the water's own glow
// (brighter looking up and towards the sun: Henyey-Greenstein forward scattering), light shafts from the caustic
// field's fluctuation integrated along the view ray, then exposure and the tone curve. A full-screen quad in the
// transparent pass (it reads the opaque colour and depth). The same maths as aquarium/unreal/Shaders/Aquarium.ush.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, depth_test_disabled, fog_disabled, shadows_disabled;

#include "res://shaders/caustics.gdshaderinc"

uniform sampler2D screen_tex : hint_screen_texture, filter_nearest;
uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
global uniform vec3 water_sigma;
global uniform vec3 water_back;
global uniform vec4 water_sun;     // rgb: forward-glow colour, a: g
global uniform vec4 water_shaft;   // strength, range (m), steps, lod
global uniform float water_exposure;
global uniform vec4 water_ray;    // shaft tile (m), sky radiance, sun-disc radiance, wave slope scale
global uniform vec4 water_snow;   // cell (m), speck radius (m), brightness, range (m)

void vertex() {
	POSITION = vec4(VERTEX.xy, 1.0, 1.0);
}

vec3 aces(vec3 x) {
	return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

// the saved frame is the viewport's data as is, so encode for display here (as Unreal's water.hlsl does)
vec3 srgb(vec3 c) {
	return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c));
}

global uniform vec3 sun_col_lin;

vec3 sun_col_w() {
	return sun_col_lin;
}

// The shafts: the same caustic texture at a much larger tile and blurred (one layer), its fluctuation about
// its mean. Small caustic cells average out along a view ray; the larger focusing of wave groups is what
// shows as rays.
float shaft_at(vec3 wp, float t) {
	float hdepth = max(caustic_b.z - wp.y, 0.0);
	vec2 q = (wp.xz + sun_to.xz * (hdepth / max(sun_to.y, 0.2))) / water_ray.x;
	vec2 drift = vec2(caustic_a.y * t / water_ray.x);
	float a = textureLod(caustic_atlas, q + drift * vec2(0.75, 0.21), 3.0).r;
	float b = textureLod(caustic_atlas, -q * 1.31 + drift * vec2(-0.18, 1.0), 3.0).r;
	return (a * b) / 0.442 - 1.0;   // 0.442: the blurred texture's measured mean of a * b
}

float hash13(vec3 p) {
	p = fract(p * 0.1031);
	p += dot(p, p.zyx + 31.32);
	return fract((p.x + p.y) * p.z);
}

vec3 hash33(vec3 p) {
	p = fract(p * vec3(0.1031, 0.1030, 0.0973));
	p += dot(p, p.yxz + 33.33);
	return fract((p.xxy + p.yxx) * p.zyx);
}

// The surface's slope: four travelling waves (GPU Gems 1, ch. 1, sums of sines), wavelengths 0.7-4.3 m.
vec2 surface_slope(vec2 xz, float t) {
	vec2 g = vec2(0.0);
	vec4 L = vec4(4.3, 2.6, 1.5, 0.7);
	vec4 A = vec4(0.050, 0.030, 0.014, 0.005);
	vec2 D[4] = { normalize(vec2(1.0, 0.3)), normalize(vec2(0.6, -1.0)), normalize(vec2(-0.8, 0.5)), normalize(vec2(0.2, 1.0)) };
	for (int i = 0; i < 4; i++) {
		float k = 2.0 * PI / L[i];
		float w = sqrt(9.81 * k);
		g += D[i] * (A[i] * k * cos(k * dot(D[i], xz) - w * t));
	}
	return g * water_ray.w;
}

// What the underside of the surface shows along dir: the sky through Snell's window, or the depths by total
// internal reflection outside it.
vec3 surface_radiance(vec3 p, vec3 dir, float t) {
	vec2 sl = surface_slope(p.xz, t);
	vec3 n = normalize(vec3(-sl.x, 1.0, -sl.y));         // up, out of the water
	vec3 tr = refract(dir, -n, 1.333);
	vec3 rf = reflect(dir, -n);
	float ci = max(dot(dir, n), 0.0);
	float F = 1.0;
	if (dot(tr, tr) > 0.0) {
		float ct = max(dot(tr, n), 0.0);
		float rs = (1.333 * ci - ct) / (1.333 * ci + ct);
		float rp = (1.333 * ct - ci) / (1.333 * ct + ci);
		F = 0.5 * (rs * rs + rp * rp);
	}
	// below: the seabed and water seen by reflection, attenuated over the path down to it
	float down = max(-rf.y, 0.05);
	float d2 = (p.y - 0.0) / down;
	vec3 T2 = exp(-water_sigma * d2);
	vec3 below = vec3(0.45, 0.42, 0.34) * sun_col_w() * T2 + water_back * (0.62 - 0.38 * down) * (1.0 - T2);
	vec3 L = below * F;
	if (F < 1.0) {
		vec3 sun_air = refract(sun_to, vec3(0.0, -1.0, 0.0), 1.333);
		sun_air = dot(sun_air, sun_air) > 0.0 ? sun_air : vec3(0.0, 1.0, 0.0);
		float mu = max(dot(tr, normalize(sun_air)), 0.0);
		vec3 sky = vec3(0.55, 0.75, 0.95) * water_ray.y * (0.6 + 0.4 * tr.y);
		L += (1.0 - F) * (sky + vec3(1.0, 0.97, 0.9) * water_ray.z * (pow(mu, 2400.0) + 0.02 * pow(mu, 60.0)));
	}
	return L;
}

// Marine snow: a speck at a hashed place in each cell of a world grid, drifting slowly; the cells the ray
// passes are visited one step per cell. Lit by the sun with forward scattering.
vec3 snow(vec3 cam, vec3 dir, float dist, float t, float hg) {
	float cell = water_snow.x;
	float r = water_snow.y;
	float range = min(dist, water_snow.w);
	vec3 acc = vec3(0.0);
	for (int i = 0; i < 40; i++) {
		float s = (float(i) + 0.5) * cell * 0.5;
		if (s > range) break;
		vec3 p = cam + dir * s;
		vec3 drift = vec3(0.011, -0.006, 0.007) * t;
		vec3 c = floor((p - drift) / cell);
		vec3 h = hash33(c);
		if (hash13(c + 17.0) > 0.55) continue;           // not every cell has a speck
		vec3 q = (c + h) * cell + drift + 0.04 * sin(t * (0.3 + h.yzx) + h * 6.28);
		float along = dot(q - cam, dir);
		if (along < 0.05 || along > dist) continue;
		float d = length(q - cam - dir * along);
		float px = 0.0007 * along;                       // never thinner than about a pixel
		float rr = max(r * (0.5 + h.x), px);
		float a = smoothstep(rr, rr * 0.35, d) * min(1.0, (r * (0.5 + h.x)) / rr);
		acc += a * exp(-water_sigma * along);
	}
	return acc * water_snow.z * sun_col_w() * (0.25 + hg * 6.0);
}

void fragment() {
	vec3 col = texture(screen_tex, SCREEN_UV).rgb;
	float depth = texture(depth_tex, SCREEN_UV).r;
	vec3 ndc = vec3(SCREEN_UV * 2.0 - 1.0, depth);
	vec4 view = INV_PROJECTION_MATRIX * vec4(ndc, 1.0);
	view.xyz /= view.w;
	vec3 dir_v = normalize(view.xyz);
	float dist = depth <= 1e-7 ? 1e4 : length(view.xyz);
	vec3 dir = normalize((INV_VIEW_MATRIX * vec4(dir_v, 0.0)).xyz);
	vec3 cam = (INV_VIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;

	float t = TIME + time_offset;
	if (dir.y > 0.0) {                                   // the underside of the surface, where nothing is nearer
		float ts = (caustic_b.z - cam.y) / dir.y;
		if (ts < dist) {
			col = surface_radiance(cam + dir * ts, dir, t);
			dist = ts;
		}
	}
	vec3 T = exp(-water_sigma * dist);
	float mu = dot(dir, sun_to);
	float g = water_sun.a;
	float hg = (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * mu, 1.5) / (4.0 * PI);
	vec3 B = water_back * (0.62 + 0.38 * dir.y) + water_sun.rgb * hg;
	vec3 L = col * T + B * (1.0 - T);

	// shafts: the caustic's fluctuation about its mean, scattered towards the eye along the ray
	float tmax = min(dist, water_shaft.y);
	int n = int(water_shaft.z);
	float dt = tmax / float(n);
	float jit = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))) + (TIME + time_offset) * 7.31);
	vec3 acc = vec3(0.0);
	for (int i = 0; i < n; i++) {
		float s = (float(i) + jit) * dt;
		vec3 p = cam + dir * s;
		acc += exp(-water_sigma * s) * shaft_at(p, t) * dt;
	}
	L += water_sun.rgb * hg * water_shaft.x * acc * water_sigma.g * 4.0;
	L += snow(cam, dir, dist, t, hg);

	ALBEDO = srgb(aces(L * water_exposure));
}
