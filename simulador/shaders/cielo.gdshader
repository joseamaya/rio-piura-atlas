shader_type sky;
// Cielo ilustrativo: ni las nubes ni la hora proceden de ningún dato.
uniform sampler2D ruido : filter_linear_mipmap, repeat_enable;
uniform vec3 cenit : source_color = vec3(0.16, 0.36, 0.66);
uniform vec3 horizonte : source_color = vec3(0.73, 0.80, 0.85);

void sky() {
	vec3 d = EYEDIR;
	float alto = max(d.y, 0.0);
	vec3 c = mix(horizonte, cenit, 1.0 - exp(-alto * 3.6));
	float s = max(dot(d, LIGHT0_DIRECTION), 0.0);
	c += vec3(1.0, 0.80, 0.55) * (pow(s, 8.0) * 0.10 + pow(s, 90.0) * 0.22);
	if (d.y > 0.015) {
		vec2 p = d.xz / (d.y + 0.12);
		float n = texture(ruido, p * 0.055).r * 0.55 + texture(ruido, p * 0.16 + 0.37).r * 0.30
				+ texture(ruido, p * 0.47).r * 0.15;
		float nube = smoothstep(0.50, 0.74, n) * smoothstep(0.015, 0.16, d.y);
		vec3 blanco = mix(vec3(0.70, 0.75, 0.81), vec3(1.0, 0.98, 0.95), smoothstep(0.52, 0.70, n));
		c = mix(c, blanco, nube * 0.72);
	}
	if (!AT_CUBEMAP_PASS) {
		c += vec3(1.0, 0.92, 0.78) * smoothstep(0.99985, 0.99996, s) * 4.0;
	}
	COLOR = c;
}
