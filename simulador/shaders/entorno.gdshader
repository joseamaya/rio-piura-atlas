shader_type spatial;
// Llano neutro alrededor del recorte: evita el vacío, pero no representa terreno real.
uniform sampler2D ruido : filter_linear_mipmap, repeat_enable;
varying vec3 mundo;

void vertex() { mundo = VERTEX; }

void fragment() {
	float n = texture(ruido, mundo.xz / 900.0).r * 0.5 + texture(ruido, mundo.xz / 6100.0).r * 0.5;
	ALBEDO = vec3(0.36, 0.335, 0.29) * (0.86 + 0.28 * n);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}
