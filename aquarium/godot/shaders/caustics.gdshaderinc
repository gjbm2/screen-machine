// The shared water functions (the same maths as aquarium/unreal/Shaders/Aquarium.ush).
// Caustics by Alex Ameye's method (https://alexanderameye.github.io/notes/realtime-caustics/, as ported in
// Godot-RealTimeCaustics, MIT): one tileable caustic texture, projected along the sun, sampled twice at different
// scales drifting in different directions, combined with min(), raised to a power, split slightly per colour.
// caustic_a: tile size (m), drift speed (m/s), power, colour split (tile units).
// caustic_b: strength, unused, surface y, depth (m) at which the pattern is sharpest.
global uniform sampler2D caustic_atlas : filter_linear_mipmap, repeat_enable;
global uniform vec4 caustic_a;
global uniform vec4 caustic_b;
global uniform vec3 sun_to;
global uniform float time_offset;   // TIME + time_offset is scene time (TIME keeps motion vectors right)

float _caus_tap(vec2 uv, vec2 gx, vec2 gy, float lod, bool use_lod) {
	return use_lod ? textureLod(caustic_atlas, uv, lod).r : textureGrad(caustic_atlas, uv, gx, gy).r;
}

// The caustic light (mean about 1) at a world point, per colour.
vec3 caustic_lookup(vec3 wp, float t, vec2 dqx, vec2 dqy, float extra_lod) {
	float hdepth = max(caustic_b.z - wp.y, 0.0);
	vec2 q = (wp.xz + sun_to.xz * (hdepth / max(sun_to.y, 0.2))) / caustic_a.x;
	float soft = clamp(hdepth / caustic_b.w, 0.6, 3.0);
	vec2 drift = vec2(caustic_a.y * t / caustic_a.x);
	vec2 uv1 = q + drift * vec2(0.75, 0.21);
	vec2 uv2 = -q * 1.13 + drift * vec2(-0.18, 1.0);
	vec2 gx = dqx * soft;
	vec2 gy = dqy * soft;
	bool use_lod = extra_lod > 0.0;
	float lod = extra_lod + log2(soft);
	float s = caustic_a.w;
	vec3 c1 = vec3(_caus_tap(uv1 + vec2(s, s), gx, gy, lod, use_lod),
				   _caus_tap(uv1 + vec2(s, -s), gx, gy, lod, use_lod),
				   _caus_tap(uv1 + vec2(-s, -s), gx, gy, lod, use_lod));
	vec3 c2 = vec3(_caus_tap(uv2 + vec2(s, s), gx * 1.13, gy * 1.13, lod, use_lod),
				   _caus_tap(uv2 + vec2(s, -s), gx * 1.13, gy * 1.13, lod, use_lod),
				   _caus_tap(uv2 + vec2(-s, -s), gx * 1.13, gy * 1.13, lod, use_lod));
	vec3 c = pow(min(c1, c2), vec3(caustic_a.z));
	return 1.0 + caustic_b.x * (c / 0.226 - 1.0);   // 0.226: min(c1, c2)^2's measured mean for this texture
}

vec3 caustic_at(vec3 wp, float t) {
	vec2 q = wp.xz / caustic_a.x;
	return caustic_lookup(wp, t, dFdx(q), dFdy(q), 0.0);
}

// A GGX specular lobe and a Lambert diffuse for the sun, with the caustic in it (Godot's light() replaces the
// built-in lighting, so this is the whole direct-light model for these materials).
void sun_and_lights(vec3 N, vec3 L, vec3 V, vec3 light_col, float atten, float rough, float f0, vec3 caus,
		bool directional, inout vec3 diffuse, inout vec3 specular) {
	float ndl = max(dot(N, L), 0.0);
	vec3 c = light_col * atten * (directional ? max(caus, vec3(0.0)) : vec3(1.0));
	diffuse += c * ndl / PI;
	vec3 H = normalize(L + V);
	float ndh = max(dot(N, H), 0.0);
	float ndv = max(dot(N, V), 1e-4);
	float a = rough * rough;
	float a2 = a * a;
	float dd = ndh * ndh * (a2 - 1.0) + 1.0;
	float D = a2 / (PI * dd * dd);
	float k = (rough + 1.0) * (rough + 1.0) / 8.0;
	float G = 1.0 / ((ndl * (1.0 - k) + k) * (ndv * (1.0 - k) + k));
	float F = f0 + (1.0 - f0) * pow(1.0 - max(dot(V, H), 0.0), 5.0);
	specular += c * ndl * D * G * F / 4.0;
}
