shader_type spatial;
// Fachadas ilustrativas: colores y ventanas no proceden de ningún dato.
// UV2 lleva empaquetados color, ángulo y marcas (ver herramientas/edificios.py).
uniform float resaltar = 0.0;
varying vec3 tono;
varying vec3 marca;
varying float techo;

void vertex() {
	int rgb = int(UV2.x + 0.5);
	int m = int(UV2.y + 0.5);
	tono = vec3(float((rgb >> 16) & 255), float((rgb >> 8) & 255), float(rgb & 255)) / 255.0;
	techo = float((m >> 12) & 1);
	int tipo = (m >> 8) & 3; // 0 OSM, 1 estimada, 2 supuesta
	vec3 osm = vec3(0.04, 0.42, 0.33);
	vec3 est = mix(vec3(0.05, 0.22, 0.62), vec3(0.36, 0.16, 0.62), float((m >> 10) & 1));
	marca = tipo == 0 ? osm : (tipo == 1 ? est : vec3(0.85, 0.32, 0.04));
	float a = float(m & 255) / 255.0 * TAU;
	NORMAL = techo > 0.5 ? vec3(0.0, 1.0, 0.0) : vec3(cos(a), 0.0, sin(a));
}

void fragment() {
	vec3 c = tono;
	float r = 0.9;
	if (techo < 0.5) {
		float cerca = 1.0 - smoothstep(250.0, 700.0, length(VERTEX));
		vec2 celda = vec2(fract(UV.x / 3.2), fract(UV.y / 3.0));
		float ventana = step(0.32, celda.x) * step(celda.x, 0.68) * step(0.36, celda.y) * step(celda.y, 0.76);
		c = mix(c, vec3(0.07, 0.09, 0.11), ventana * cerca * step(0.0, UV.y) * 0.85);
		r = mix(r, 0.3, ventana * cerca);
		c *= mix(0.72, 1.0, smoothstep(0.0, 0.7, UV.y));
	} else {
		c = mix(c, vec3(0.52, 0.49, 0.45), 0.45);
	}
	c = pow(c, vec3(1.9)) * 0.9;
	ALBEDO = mix(c, marca, resaltar * 0.85);
	ROUGHNESS = r;
}
