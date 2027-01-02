shader_type spatial;
render_mode cull_disabled;
// Los escenarios de INDECI son una digitalización de sus mapas, no un cálculo propio.
// Pinta el suelo, las calles y las superficies de agua. No calcula nada:
// la mancha sale tal cual de los polígonos de Copernicus EMSR199.
// La textura fina (surcos, matas, arena, asfalto gastado, orillas) es ilustrativa.
uniform sampler2D mascaras : filter_linear_mipmap_anisotropic, repeat_disable; // calles, agua, 26/03, 30/03
uniform sampler2D suelo : filter_linear_mipmap_anisotropic, repeat_disable; // color y, en alfa, densidad de edificios
uniform sampler2D ruido : filter_linear_mipmap, repeat_enable;
uniform sampler2D ondas : filter_linear_mipmap, repeat_enable;
uniform sampler2D escenarios : filter_nearest, repeat_disable; // clase x 60: R 50 años, G 100 años
uniform sampler2D radar : filter_linear_mipmap, repeat_disable, hint_default_black; // agua nueva del 29/12/2026, solo uso local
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
	float grande = texture(ruido, mundo.xz / 410.0).r;
	float medio = texture(ruido, mundo.xz / 61.0).r;
	float mata = texture(ruido, mundo.xz / 13.0).r;
	float fino = texture(ruido, mundo.zx / 2.9).r;
	float cerca = 1.0 - smoothstep(120.0, 700.0, lejos);
	float n = medio * 0.6 + grande * 0.4;
	// Quiebra los bordes rectos del mapa de usos (píxeles de 8 m) sin mover las parcelas.
	vec2 quiebre = (vec2(mata, medio) - 0.5) * 11.0 / vec2(20000.0, 26600.0);
	vec4 s = texture(suelo, UV + quiebre);
	vec3 base = pow(s.rgb, vec3(2.2));
	float verde = smoothstep(-0.015, 0.055, s.g - s.r);
	float grano = mix(0.5, mata * 0.55 + fino * 0.45, cerca);

	// Cultivos: surcos (un solo rumbo, ilustrativo), matas y manchas secas.
	float surco = dot(mundo.xz, vec2(0.94, 0.342)) / 3.4;
	float nitido = 1.0 - smoothstep(0.12, 0.45, fwidth(surco));
	float fila = mix(0.5, 0.5 + 0.5 * sin(surco * TAU + mata * 2.0), nitido);
	vec3 campo = base * mix(vec3(0.62, 0.72, 0.50), vec3(1.12, 1.10, 0.95), n);
	campo = mix(campo, vec3(0.27, 0.215, 0.105), smoothstep(0.52, 0.74, grande * 0.55 + mata * 0.45) * 0.55);
	float labrado = 1.0 - smoothstep(0.055, 0.080, s.g - s.r);       // solo en cultivos, no en parques
	campo *= mix(0.72, 1.24, grano) * mix(1.0, mix(0.84, 1.10, fila), labrado);
	// Paleta apagada a propósito: el naranja de 2017 debe ser lo más vivo de la imagen.
	campo = mix(vec3(dot(campo, vec3(0.3, 0.6, 0.1))), campo, 0.68) * 1.12 + vec3(0.030, 0.036, 0.020);
	// Suelo desnudo: arena, tierra afirmada y matas dispersas.
	vec3 tierra = base * mix(vec3(0.72, 0.68, 0.62), vec3(1.02, 0.99, 0.94), n) * mix(0.80, 1.18, grano);
	tierra = mix(vec3(dot(tierra, vec3(0.3, 0.6, 0.1))), tierra, 0.64) * 1.08;
	float monte = smoothstep(0.52, 0.74, mata * 0.6 + medio * 0.4) * (1.0 - smoothstep(0.02, 0.25, s.a));
	tierra = mix(tierra, vec3(0.125, 0.130, 0.080), monte * 0.50);
	vec3 c = mix(tierra, campo, verde);
	c *= mix(1.0, 0.60, smoothstep(0.10, 0.80, s.a));          // sombra ambiental entre casas

	// Pistas: vereda, asfalto gastado y polvo en los bordes.
	float w = fwidth(m.r) * 0.5;
	float calle = smoothstep(0.24 - w, 0.50 + w, m.r + (fino - 0.5) * 0.05);
	float vereda = smoothstep(0.08, 0.18, m.r) * (1.0 - calle) * smoothstep(0.05, 0.22, s.a);
	// De cerca las pistas son geometría propia (pista.gdshader); aquí solo queda una huella de polvo.
	float pintado = escenario == 1 || escenario == 2 ? 1.0 : smoothstep(750.0, 1000.0, lejos);
	calle *= mix(0.0, 1.0, pintado);
	vereda *= pintado;
	c = mix(c, vec3(0.30, 0.285, 0.26) * mix(0.85, 1.15, fino), vereda * 0.65);
	vec3 asfalto = mix(vec3(0.105, 0.102, 0.098), vec3(0.185, 0.172, 0.152), medio * 0.6 + mata * 0.4) * mix(0.88, 1.12, grano);
	asfalto = mix(vec3(0.25, 0.215, 0.165), asfalto, 0.35 + 0.65 * smoothstep(0.35, 0.80, m.r));
	c = mix(c, asfalto, calle * 0.94);

	float permanente = corte(m.g);
	float valor = max(m.b * ver_26, m.a * ver_30);
	float mancha = corte(valor);
	// Color y rayado de mapa, a propósito poco realistas: que nadie lo tome por una foto de hoy.
	float raya17 = step(0.68, fract((mundo.x + mundo.z) / (26.0 + lejos * 0.012)));
	vec3 observada = mix(vec3(0.80, 0.275, 0.018), vec3(0.88, 0.44, 0.10), raya17);
	// Orilla: franja húmeda y oscura. El gradiente de la máscara borrosa hace de talud.
	float ribera = textureLod(mascaras, UV, 2.5).g;
	float humedo = smoothstep(0.02, 0.45, ribera) * (1.0 - permanente);
	c = mix(c, c * vec3(0.46, 0.44, 0.42), humedo * 0.85);
	float hondo = smoothstep(0.55, 1.0, ribera);
	vec3 rio = mix(vec3(0.115, 0.165, 0.165), vec3(0.058, 0.118, 0.140), hondo) * mix(0.85, 1.15, medio);
	c = mix(c, rio, permanente);
	c = mix(c, observada, mancha * 0.88);
	float borde = mancha * (1.0 - smoothstep(0.5, 0.98, valor));
	c = mix(c, vec3(1.0, 0.93, 0.75), borde * mix(0.9, 0.25, smoothstep(5000.0, 14000.0, lejos)));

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

	// Agua que el radar vio el 29/12/2026 y no estaba el 23/11: análisis propio sin verificar en campo.
	if (escenario == 3) {
		float r = texture(radar, UV).r;
		c = mix(c, vec3(0.035, 0.16, 0.80), corte(r) * 0.92);
		c = mix(c, vec3(0.90, 0.96, 1.0), smoothstep(0.12, 0.40, r) * (1.0 - smoothstep(0.45, 0.80, r)) * 0.85);
	}

	// Fuera del área analizada por el satélite: rayado.
	float fase = (mundo.x + mundo.z) / 90.0;
	float raya = mix(step(0.82, fract(fase)), 0.18, smoothstep(0.15, 0.5, fwidth(fase)));
	float fuera = escenario > 0 ? 0.0 : step(mundo.z, limite_aoi_z);
	c = mix(c, vec3(0.75, 0.74, 0.72), fuera * raya * 0.22 * smoothstep(400.0, 2500.0, lejos));
	float franja = 1.0 - smoothstep(6.0 + lejos * 0.0012, 10.0 + lejos * 0.003, abs(mundo.z - limite_aoi_z));
	c = mix(c, vec3(0.72, 0.07, 0.42), escenario > 0 ? 0.0 : franja * 0.85);

	float agua = permanente * (1.0 - mancha);
	vec2 o = (texture(ondas, mundo.xz / 46.0 + vec2(TIME * 0.018, TIME * 0.011)).rg
			+ texture(ondas, mundo.xz / 17.0 - vec2(TIME * 0.024, 0.0)).rg
			+ texture(ondas, mundo.zx / 5.1 + vec2(TIME * 0.05, TIME * 0.03)).rg * cerca + 0.5 * (1.0 - cerca) - 1.5);
	float fuerza = 0.20 * exp(-lejos / 1500.0);
	vec3 plano = normalize(vec3(o.x * fuerza, 1.0, o.y * fuerza));
	vec3 normal_mundo = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	if (normal_mundo.y < 0.0) { normal_mundo = -normal_mundo; }
	vec2 paso = vec2(14.0 / 20000.0, 14.0 / 26600.0);
	vec2 talud = vec2(textureLod(mascaras, UV + vec2(paso.x, 0.0), 2.0).g - textureLod(mascaras, UV - vec2(paso.x, 0.0), 2.0).g,
			textureLod(mascaras, UV + vec2(0.0, paso.y), 2.0).g - textureLod(mascaras, UV - vec2(0.0, paso.y), 2.0).g);
	vec2 rugoso = (texture(ondas, mundo.xz / 9.0).rg - 0.5) * mix(0.30, 0.75, verde) * cerca * (1.0 - calle * 0.8);
	normal_mundo = normalize(normal_mundo + vec3(talud.x * 0.55 + rugoso.x, 0.0, talud.y * 0.55 + rugoso.y) * (1.0 - mancha));
	NORMAL = normalize((VIEW_MATRIX * vec4(mix(normal_mundo, plano, agua), 0.0)).xyz);
	ALBEDO = c;
	ROUGHNESS = mix(mix(0.97, 0.55, humedo * 0.6), 0.09 + 0.22 * smoothstep(400.0, 6000.0, lejos), agua);
	SPECULAR = mix(mix(0.12, 0.30, humedo), 0.38, agua);
	if (mancha > 0.5) { ROUGHNESS = 0.95; SPECULAR = 0.05; }
}
