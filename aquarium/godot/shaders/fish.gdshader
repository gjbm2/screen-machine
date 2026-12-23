// A school's fish (one MultiMesh): each swims along its school's heading, which wraps round the span out of
// sight, with a body wave whose beat rate follows its speed (tail-beat frequency ~ speed / length, amplitude ~0.1
// body length at the tail). The same motion as aquarium/unreal/Shaders/Aquarium.ush.
// INSTANCE_CUSTOM: beat phase, speed multiplier, length (m), unused.
shader_type spatial;
render_mode cull_back, depth_draw_opaque;

#include "res://shaders/caustics.gdshaderinc"

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, hint_default_white;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D orm_tex : filter_linear_mipmap_anisotropic, hint_default_white;
uniform bool has_normal = false;
uniform float specular_f0 = 0.05;      // wet scales and guanine: shinier than rock
uniform float albedo_gain = 1.7;       // the sample fish's texture is darker than a reef fish
uniform float span_m = 20.0;
uniform float speed_mps = 0.4;
uniform float school_phase = 0.5;
uniform float model_length = 0.643;
uniform float head_z = 0.318;
uniform float beat_per_bl = 1.5;       // tail beats a second per body length a second
uniform float tail_amp = 0.1;          // of body length, at the tail

varying vec3 world_pos;
varying vec3 caus;

void vertex() {
	float t = (TIME + time_offset);
	float len_m = INSTANCE_CUSTOM.z;
	float scale = len_m / model_length;
	float spd = speed_mps * INSTANCE_CUSTOM.y;
	float s = clamp((head_z - VERTEX.z) / model_length, 0.0, 1.0);
	float f = beat_per_bl * spd / len_m;
	float ph = 6.2831853 * (f * t + INSTANCE_CUSTOM.x - s);
	VERTEX.x += tail_amp * model_length * (0.12 + 0.88 * s * s) * sin(ph);
	float d = mod(school_phase * span_m + speed_mps * t, span_m) - 0.5 * span_m;
	float seed = INSTANCE_CUSTOM.x * 61.0;
	VERTEX.z += (d + 0.15 * sin(t * 0.31 + seed)) / scale;
	VERTEX.x += 0.22 * sin(t * 0.21 + seed * 1.7) / scale;
	VERTEX.y += 0.10 * sin(t * 0.17 + seed * 2.3) / scale;
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	ALBEDO = min(texture(albedo_tex, UV).rgb * albedo_gain, vec3(0.9));
	vec4 orm = texture(orm_tex, UV);
	ROUGHNESS = clamp(orm.g, 0.15, 1.0);
	METALLIC = 0.0;
	SPECULAR = specular_f0 / 0.08;
	if (has_normal) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
	}
	caus = caustic_at(world_pos, (TIME + time_offset));
}

void light() {
	sun_and_lights(NORMAL, LIGHT, VIEW, LIGHT_COLOR, ATTENUATION, ROUGHNESS, specular_f0, caus,
			LIGHT_IS_DIRECTIONAL, DIFFUSE_LIGHT, SPECULAR_LIGHT);
}
