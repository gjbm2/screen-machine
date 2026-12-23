// Rocks, sand and corals: their glTF textures, lit by the sun through the caustic field.
shader_type spatial;
render_mode cull_back, depth_draw_opaque;

#include "res://shaders/caustics.gdshaderinc"

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_tex : filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform bool has_normal = false;
uniform bool has_ao = false;
uniform vec4 albedo_factor = vec4(1.0);
uniform vec3 tint = vec3(1.0);
uniform float roughness_factor = 1.0;
uniform float specular_f0 = 0.004;

varying vec3 world_pos;
varying vec3 caus;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec4 a = texture(albedo_tex, UV) * albedo_factor;
	ALBEDO = a.rgb * tint;
	vec4 orm = texture(orm_tex, UV);
	ROUGHNESS = clamp(orm.g * roughness_factor, 0.05, 1.0);
	METALLIC = 0.0;
	SPECULAR = specular_f0 / 0.08;
	if (has_ao) {
		AO = orm.r;
		AO_LIGHT_AFFECT = 0.25;
	}
	if (has_normal) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
	}
	caus = caustic_at(world_pos, (TIME + time_offset));
}

void light() {
	sun_and_lights(NORMAL, LIGHT, VIEW, LIGHT_COLOR, ATTENUATION, ROUGHNESS, specular_f0, caus,
			LIGHT_IS_DIRECTIONAL, DIFFUSE_LIGHT, SPECULAR_LIGHT);
}
