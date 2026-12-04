shader_type spatial;
render_mode diffuse_burley;

varying vec3 world_position;
uniform bool use_surface_map = false;
uniform sampler2D surface_map : source_color, filter_linear, repeat_disable;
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
	float footprint = max(length(dFdx(p)), length(dFdy(p)));
	float fine = (value_noise(p * 24.0) - 0.5) * (1.0 - smoothstep(0.012, 0.07, footprint));
	ALBEDO = base * (1.0 + detail_strength * (broad + fine));
	ROUGHNESS = 0.93;
	SPECULAR = 0.22;
}
