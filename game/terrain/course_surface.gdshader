shader_type spatial;
render_mode diffuse_burley;

varying vec3 world_position;
uniform bool use_surface_map = false;
uniform sampler2D surface_map : source_color, filter_linear, repeat_disable;
uniform bool use_photographic_materials = false;
uniform sampler2D grass_diff : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_rough : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sand_diff : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sand_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sand_rough : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D woodland_diff : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D woodland_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D woodland_rough : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float detail_strength : hint_range(0.0, 0.3) = 0.12;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x), u.y);
}

void fragment() {
	vec3 base = COLOR.rgb;
	if (use_surface_map) {
		base = texture(surface_map, UV).rgb;
	}
	vec2 p = world_position.xz;
	float broad = value_noise(p * 0.24) - 0.5;
	// Approximate water/sand from the fixed surface palette. This is a
	// ground material effect, not a flat water mesh or hydrodynamic model.
	float water = use_surface_map ? smoothstep(0.01, 0.05, base.b - base.r) : 0.0;
	float sand = use_surface_map ? smoothstep(0.04, 0.14, base.r - base.g) : 0.0;
	float footprint = max(length(dFdx(p)), length(dFdy(p)));
	float fine = (value_noise(p * 24.0) - 0.5) * (1.0 - smoothstep(0.012, 0.07, footprint));
	float mowing = sin(p.y * 0.72 + 0.15 * sin(p.x * 0.05));
	float stripe = 0.035 * mowing * (1.0 - water) * (1.0 - sand);
	float ripple = 0.025 * sin(p.x * 1.8 + p.y * 2.3 + TIME * 1.1)
		+ 0.015 * sin(p.x * 3.3 - p.y * 0.7 - TIME * 0.8);
	ALBEDO = base * (1.0 + detail_strength * (broad + fine) * (1.0 - water) + stripe + water * ripple);
	ROUGHNESS = mix(0.93, 0.17, water);
	SPECULAR = mix(0.22, 0.65, water);
	if (use_photographic_materials) {
		// Palette is decoded in linear space. Dark mapped woodland receives
		// a separate forest-floor material; preserve mapped surface colors.
		float woodland = use_surface_map ? (1.0 - smoothstep(0.065, 0.12, base.g)) * (1.0 - water) * (1.0 - sand) : 0.0;
		vec2 uv_grass = p / 1.8;
		vec2 uv_sand = p / 1.4;
		vec2 uv_wood = p / 2.5;
		vec3 g = texture(grass_diff, uv_grass).rgb;
		vec3 b = texture(sand_diff, uv_sand).rgb;
		vec3 w = texture(woodland_diff, uv_wood).rgb;
		float grass_detail = clamp(dot(g, vec3(0.2126, 0.7152, 0.0722)) * 3.0 + 0.45, 0.55, 1.55);
		float sand_detail = clamp(dot(b, vec3(0.2126, 0.7152, 0.0722)) * 1.8 + 0.45, 0.60, 1.45);
		vec3 textured = mix(ALBEDO * grass_detail, base * sand_detail, sand);
		textured = mix(textured, w * 0.65, woodland);
		ALBEDO = mix(textured, ALBEDO, water);
		vec3 gn = texture(grass_normal, uv_grass).rgb;
		vec3 bn = texture(sand_normal, uv_sand).rgb;
		vec3 wn = texture(woodland_normal, uv_wood).rgb;
		NORMAL_MAP = mix(mix(mix(gn, bn, sand), wn, woodland), vec3(0.5, 0.5, 1.0), water);
		NORMAL_MAP_DEPTH = 0.6;
		float gr = texture(grass_rough, uv_grass).r;
		float br = texture(sand_rough, uv_sand).r;
		float wr = texture(woodland_rough, uv_wood).r;
		ROUGHNESS = mix(mix(mix(gr, br, sand), wr, woodland), 0.17, water);
	}
}
