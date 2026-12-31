shader_type spatial;
render_mode cull_disabled;
// Follaje ilustrativo. UV2.x de la malla: 1 = hoja, 0 = tronco.
uniform sampler2D ruido : filter_linear_mipmap, repeat_enable;
varying vec3 local;
varying float hoja;

void vertex() {
	local = VERTEX;
	hoja = UV2.x;
	vec3 o = MODEL_MATRIX[3].xyz;
	VERTEX.xz += sin(TIME * 1.1 + o.x * 0.31 + o.z * 0.17) * 0.012 * hoja * max(VERTEX.y, 0.0);
}

void fragment() {
	if (!FRONT_FACING) { NORMAL = -NORMAL; }
	float lejos = length(VERTEX);
	float n = texture(ruido, local.xz * 1.7 + local.y * 0.9).r;
	float m = texture(ruido, local.zy * 2.3 + local.x * 0.7).r;
	float grano = mix((n + m) * 0.5, 0.5, smoothstep(250.0, 900.0, lejos));
	vec3 copa = COLOR.rgb * mix(0.50, 1.55, smoothstep(0.28, 0.72, grano));
	copa *= mix(0.42, 1.12, smoothstep(0.30, 1.0, local.y));      // más oscuro por dentro y debajo
	ALBEDO = mix(vec3(0.115, 0.085, 0.06), copa, hoja);
	NORMAL = normalize(NORMAL + (vec3(n, m, 0.5) - 0.5) * 1.3 * hoja * (1.0 - smoothstep(150.0, 500.0, lejos)));
	BACKLIGHT = vec3(0.10, 0.14, 0.04) * hoja;
	ROUGHNESS = 0.9;
	SPECULAR = 0.15;
}
