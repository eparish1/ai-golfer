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
}
