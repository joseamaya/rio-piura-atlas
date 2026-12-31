shader_type spatial;
render_mode cull_disabled;
// Trazo y superficie: OpenStreetMap. Ancho, veredas, líneas y desgaste: ilustrativos.
uniform sampler2D ruido : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D mascaras : filter_linear_mipmap, repeat_disable;
uniform sampler2D suelo : filter_linear_mipmap, repeat_disable;
uniform float ver_26 = 1.0;
uniform float ver_30 = 1.0;
uniform int escenario = 0;
uniform float de_vereda = 0.0; // 1 = este pase dibuja solo las veredas, algo más abajo para no cruzar las pistas
uniform vec2 tam = vec2(20000.0, 26600.0);
varying vec3 mundo;
varying flat float medio;
varying flat float marca;

void vertex() {
	marca = floor(UV2.x / 100.0);
	medio = UV2.x - marca * 100.0;
	NORMAL = vec3(0.0, 1.0, 0.0);
	mundo = VERTEX;
	VERTEX.y += (0.10 + 0.0006 * length(CAMERA_POSITION_WORLD - VERTEX)) * mix(1.0, 0.45, de_vereda);
}

void fragment() {
	float lejos = length(VERTEX);
	vec2 uv = mundo.xz / tam + 0.5;
	vec4 m = texture(mascaras, uv);
	float lateral = abs(UV.x);
	float w = max(fwidth(UV.x), 0.01);
	float tierra = step(1.5, marca);
	float linea = mod(marca, 2.0) * (1.0 - tierra);
	float g = texture(ruido, mundo.xz / 61.0).r;
	float n = texture(ruido, mundo.xz / 13.0).r;
	float f = texture(ruido, mundo.zx / 2.9).r;
	vec3 asfalto = mix(vec3(0.150, 0.146, 0.140), vec3(0.230, 0.219, 0.200), g * 0.55 + n * 0.45) * mix(0.90, 1.10, f);
	asfalto = mix(asfalto, vec3(0.30, 0.25, 0.18), smoothstep(medio - 1.3, medio, lateral + (n - 0.5) * 1.6) * 0.65);
	vec3 afirmado = mix(vec3(0.29, 0.245, 0.185), vec3(0.41, 0.355, 0.275), n * 0.6 + f * 0.4);
	afirmado *= 1.0 - 0.16 * (1.0 - smoothstep(0.15, 0.5, abs(lateral - 0.85)));      // huellas de rueda
	vec3 c = mix(asfalto, afirmado, tierra);
	float extremo = min(UV.y, UV2.y - UV.y);
	float pintura = linea * smoothstep(9.0, 12.0, extremo) * (1.0 - smoothstep(0.07 - w * 0.5, 0.07 + w, lateral))
			* step(0.45, fract(UV.y / 6.0)) * smoothstep(0.32, 0.55, n);
	c = mix(c, vec3(0.62, 0.55, 0.30), pintura * 0.75 * (1.0 - smoothstep(0.15, 0.5, w)));
	// Vereda solo junto a casas; en otra parte la faja lateral no se dibuja.
	float vereda = step(medio, lateral);
	float urbano = texture(suelo, uv).a;
	if (vereda != de_vereda) { discard; }
	if (vereda > 0.5 && (urbano < 0.07 || tierra > 0.5)) { discard; }
	float junta = 1.0 - smoothstep(0.02, 0.02 + w, abs(fract(UV.y / 1.5) - 0.5) * 1.5);
	vec3 losa = vec3(0.36, 0.345, 0.315) * mix(0.82, 1.10, n * 0.5 + f * 0.5) * (1.0 - 0.25 * junta);
	losa = mix(losa, vec3(0.46, 0.44, 0.40), 1.0 - smoothstep(0.12, 0.18 + w, lateral - medio));
	c = mix(c, losa, vereda);
	// Donde hay agua o mancha manda el terreno, para no taparlas.
	if (m.g > 0.5 || max(m.b * ver_26, m.a * ver_30) > 0.45 || escenario == 1 || escenario == 2) { discard; }
	ALBEDO = c * mix(1.0, 0.82, smoothstep(0.15, 0.8, urbano));
	ROUGHNESS = 0.93;
	SPECULAR = 0.2;
}
