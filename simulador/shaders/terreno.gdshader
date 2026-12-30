shader_type spatial;
render_mode cull_disabled;
// Los escenarios de INDECI son una digitalización de sus mapas, no un cálculo propio.
// Pinta el suelo, las calles y las superficies de agua. No calcula nada:
// la mancha sale tal cual de los polígonos de Copernicus EMSR199.
uniform sampler2D mascaras : filter_linear_mipmap_anisotropic, repeat_disable; // calles, agua, 26/03, 30/03
uniform sampler2D suelo : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D ruido : filter_linear_mipmap, repeat_enable;
uniform sampler2D ondas : filter_linear_mipmap, repeat_enable;
uniform sampler2D escenarios : filter_nearest, repeat_disable; // clase x 60: R 50 años, G 100 años
uniform int escenario = 0; // 0 ninguno, 1 = 50 años, 2 = 100 años, 3 = situación de hoy (no pinta agua)
uniform float ver_26 = 1.0;
uniform float ver_30 = 1.0;
uniform float limite_aoi_z = -10131.9;
varying vec3 mundo;

void vertex() { mundo = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

float corte(float v) {
	float w = max(fwidth(v), 0.08);
	return smoothstep(0.5 - w, 0.5 + w, v);
}

void fragment() {
	vec4 m = texture(mascaras, UV);
	float lejos = length(CAMERA_POSITION_WORLD - mundo);
	float n = texture(ruido, mundo.xz / 37.0).r * 0.6 + texture(ruido, mundo.xz / 410.0).r * 0.4;
	vec3 c = pow(texture(suelo, UV).rgb, vec3(2.2)) * (0.72 + 0.5 * n);
	float calle = smoothstep(0.15, 0.62, m.r);
	c = mix(c, vec3(0.085, 0.082, 0.08) * (0.85 + 0.3 * n), calle * 0.88);

	float permanente = corte(m.g);
	float valor = max(m.b * ver_26, m.a * ver_30);
	float mancha = corte(valor);
	// Color y rayado de mapa, a propósito poco realistas: que nadie lo tome por una foto de hoy.
	float raya17 = step(0.68, fract((mundo.x + mundo.z) / (26.0 + lejos * 0.012)));
	vec3 observada = mix(vec3(0.62, 0.17, 0.02), vec3(0.80, 0.36, 0.08), raya17);
	vec3 rio = vec3(0.035, 0.13, 0.24);
	c = mix(c, rio, permanente);
	c = mix(c, observada, mancha * 0.88);
	float borde = mancha * (1.0 - smoothstep(0.5, 0.98, valor));
	c = mix(c, vec3(1.0, 0.93, 0.75), borde * 0.9);

	// Escenario modelado: azules según profundidad y rayado, para no confundirlo con lo observado.
	if (escenario == 1 || escenario == 2) {
		vec4 e = texture(escenarios, UV);
		int clase = int(round((escenario == 1 ? e.r : e.g) * 255.0 / 60.0));
		if (clase > 0) {
			vec3 azul = clase == 1 ? vec3(0.25, 0.38, 0.50) : clase == 2 ? vec3(0.10, 0.23, 0.42)
					: clase == 3 ? vec3(0.045, 0.11, 0.29) : vec3(0.045, 0.025, 0.17);
			float trama = step(0.80, fract((mundo.x - mundo.z) / 22.0)) * (1.0 - smoothstep(1500.0, 4000.0, lejos));
			azul = mix(azul, vec3(0.85, 0.93, 1.0), trama * 0.13);
			c = mix(c, azul, 0.80 - 0.25 * calle);
		}
	}

	// Fuera del área analizada por el satélite: rayado.
	float raya = step(0.82, fract((mundo.x + mundo.z) / 90.0));
	float fuera = escenario > 0 ? 0.0 : step(mundo.z, limite_aoi_z);
	c = mix(c, vec3(0.75, 0.74, 0.72), fuera * raya * 0.22 * smoothstep(400.0, 2500.0, lejos));
	float franja = 1.0 - smoothstep(6.0 + lejos * 0.0012, 10.0 + lejos * 0.003, abs(mundo.z - limite_aoi_z));
	c = mix(c, vec3(0.9, 0.35, 0.75), escenario > 0 ? 0.0 : franja * 0.85);

	vec2 o = (texture(ondas, mundo.xz / 46.0 + vec2(TIME * 0.018, TIME * 0.011)).rg
			+ texture(ondas, mundo.xz / 19.0 - vec2(TIME * 0.021, 0.0)).rg - 1.0);
	float fuerza = 0.16 * exp(-lejos / 1800.0);
	vec3 plano = normalize(vec3(o.x * fuerza, 1.0, o.y * fuerza));
	vec3 normal_mundo = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	if (normal_mundo.y < 0.0) { normal_mundo = -normal_mundo; }
	NORMAL = normalize((VIEW_MATRIX * vec4(mix(normal_mundo, plano, permanente * (1.0 - mancha)), 0.0)).xyz);
	ALBEDO = c;
	ROUGHNESS = mix(mix(0.95, 0.12, permanente), 0.95, mancha);
	SPECULAR = mix(mix(0.15, 0.6, permanente), 0.05, mancha);
}
