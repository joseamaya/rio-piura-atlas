shader_type spatial;
// Fachadas y techos ilustrativos: colores, ventanas, puertas y calaminas no proceden de ningún dato.
// UV2 lleva empaquetados color, ángulo y marcas (ver herramientas/edificios.py).
uniform float resaltar = 0.0;
uniform sampler2D ruido : filter_linear_mipmap_anisotropic, repeat_enable;
varying flat vec3 tono;
varying flat vec3 marca;
varying flat float techo;
varying flat vec2 eje;
varying flat float azar;
varying vec3 mundo;

float h1(float x) { return fract(sin(x * 91.345) * 4375.85); }
float h2(vec2 p) { return fract(sin(dot(p, vec2(12.99, 78.23))) * 4375.85); }
// Banda con bordes suavizados según el tamaño del píxel.
float banda(float x, float a, float b, float w) { return smoothstep(a - w, a + w, x) - smoothstep(b - w, b + w, x); }

void vertex() {
	int rgb = int(UV2.x + 0.5);
	int m = int(UV2.y + 0.5);
	tono = vec3(float((rgb >> 16) & 255), float((rgb >> 8) & 255), float(rgb & 255)) / 255.0;
	techo = float((m >> 12) & 1);
	int tipo = (m >> 8) & 3; // 0 OSM, 1 estimada, 2 supuesta
	// Sin naranja: queda reservado para la inundación. Lo más frecuente (Google) va en gris.
	vec3 osm = vec3(0.01, 0.30, 0.20);
	vec3 est = mix(vec3(0.045, 0.16, 0.36), vec3(0.30, 0.28, 0.34), float((m >> 10) & 1));
	marca = tipo == 0 ? osm : (tipo == 1 ? est : vec3(0.80, 0.56, 0.06));
	float a = float(m & 255) / 255.0 * TAU;
	eje = vec2(cos(a), sin(a));
	azar = techo > 0.5 ? UV.x : h1(dot(tono, vec3(17.0, 31.0, 53.0)) + float(m & 255) * 0.13);
	NORMAL = techo > 0.5 ? vec3(0.0, 1.0, 0.0) : vec3(eje.x, 0.0, eje.y);
	mundo = VERTEX;
}

void fragment() {
	vec3 base = pow(tono, vec3(2.1));
	float gris = dot(base, vec3(0.3, 0.59, 0.11));
	vec3 c;
	float r = 0.92;
	float brillo = 0.25;
	float lejos = length(VERTEX);
	if (techo < 0.5) {
		c = mix(vec3(gris), base, 0.72) * 0.80;
		float w = clamp(max(fwidth(UV.x), fwidth(UV.y)), 0.004, 0.6);
		float detalle = 1.0 - smoothstep(0.25, 0.60, w);
		float sucio = texture(ruido, vec2(UV.x * 0.035 + azar * 7.0, UV.y * 0.012)).r;
		// Medianera sin tarrajear: ladrillo a la vista en parte de los muros.
		float ladrillo = step(0.74, azar);
		vec2 q = vec2(UV.x / 0.26, UV.y / 0.105);
		q.x += 0.5 * mod(floor(q.y), 2.0);
		float junta = max(1.0 - banda(fract(q.x), 0.05, 0.95, 0.04), 1.0 - banda(fract(q.y), 0.10, 0.90, 0.08));
		vec3 barro = vec3(0.27, 0.135, 0.09) * (0.75 + 0.5 * h2(floor(q)));
		barro = mix(barro, vec3(0.36, 0.33, 0.29), junta * 0.8);
		barro = mix(vec3(0.265, 0.165, 0.12), barro, 1.0 - smoothstep(0.02, 0.07, w));
		c = mix(c, barro, ladrillo);
		// Zócalo y losas entre pisos.
		float zocalo = (1.0 - smoothstep(0.9 - w, 0.9 + w, UV.y)) * step(0.45, h1(azar)) * (1.0 - ladrillo);
		c = mix(c, c * vec3(0.55, 0.50, 0.50), zocalo * 0.8);
		c = mix(c, vec3(0.42, 0.40, 0.37), banda(fract((UV.y + 0.12) / 3.0), 0.0, 0.07, w / 3.0) * step(2.0, UV.y) * detalle * 0.8);
		// Huecos: puertas y portones abajo, ventanas arriba.
		vec2 id = vec2(floor(UV.x / 3.2), floor(max(UV.y, 0.0) / 3.0));
		vec2 p = vec2(fract(UV.x / 3.2) * 3.2, UV.y - id.y * 3.0);
		float s = h2(id + azar * 31.0);
		float abierto = step(s, ladrillo > 0.5 ? 0.12 : 0.80) * step(0.0, UV.y);
		float puerta = step(id.y, 0.5) * step(0.45, h1(s + 0.3));
		float porton = puerta * step(0.80, h1(s + 0.7));
		vec4 v = puerta > 0.5 ? (porton > 0.5 ? vec4(0.35, 2.85, 0.0, 2.45) : vec4(1.1, 2.05, 0.0, 2.15)) : vec4(0.95, 2.35, 0.95, 2.15);
		float marco = banda(p.x, v.x - 0.09, v.y + 0.09, w) * banda(p.y, v.z - 0.09, v.w + 0.09, w) * abierto * detalle;
		float hueco = banda(p.x, v.x, v.y, w) * banda(p.y, v.z, v.w, w) * abierto * detalle;
		float vidrio = hueco * (1.0 - puerta);
		vec3 relleno = puerta > 0.5
				? mix(vec3(0.16, 0.085, 0.045), vec3(0.10, 0.16, 0.19), step(0.5, h1(s + 0.1))) * (0.8 + 0.35 * step(0.5, fract(UV.x * 5.0)))
				: vec3(0.035, 0.05, 0.062);
		c = mix(c, c * 1.18 + 0.03, marco);
		c = mix(c, relleno, hueco);
		// Reja y travesaño.
		c = mix(c, vec3(0.22, 0.21, 0.20), vidrio * (1.0 - smoothstep(0.02, 0.06, w)) * banda(fract((p.x - v.x) / 0.7), 0.0, 0.08, w / 0.7));
		c *= mix(1.0, 0.88, (1.0 - detalle) * (1.0 - ladrillo));
		// Chorreras, polvo y sombra al pie.
		c *= mix(mix(0.90, 1.04, smoothstep(0.30, 0.68, sucio)), 1.0, smoothstep(0.1, 0.5, w));
		c = mix(vec3(0.30, 0.245, 0.17), c, 0.55 + 0.45 * smoothstep(0.0, 1.1, UV.y));
		c *= mix(0.62, 1.0, smoothstep(0.0, 1.6, UV.y));
		r = mix(r, 0.12, vidrio);
		brillo = mix(brillo, 0.6, vidrio);
	} else {
		vec2 p = vec2(dot(mundo.xz, vec2(-eje.y, eje.x)), dot(mundo.xz, eje));
		float w = clamp(max(fwidth(p.x), fwidth(p.y)), 0.004, 4.0);
		float n = texture(ruido, mundo.xz / 23.0).r;
		float fino = texture(ruido, mundo.xz / 5.3).r;
		float grande = step(18.0, UV.y);
		if (azar < mix(0.52, 0.72, grande)) {
			// Calamina: ondas, planchas y óxido.
			vec2 plancha = vec2(floor(p.x / 0.85), floor(p.y / 2.6 + h1(floor(p.x / 0.85)) * 0.3));
			float t = mix(h2(plancha), 0.5, smoothstep(0.35, 0.9, w));
			float oxido = smoothstep(0.42, 0.70, n * 0.65 + t * 0.32 + h1(azar) * 0.12);
			c = mix(vec3(0.27, 0.275, 0.275), vec3(0.40, 0.40, 0.39), t);
			c = mix(c, mix(vec3(0.10, 0.16, 0.13), vec3(0.20, 0.075, 0.055), step(0.5, h1(azar * 3.0))), step(0.90, h1(azar * 5.0)) * 0.7);
			c = mix(c, vec3(0.21, 0.125, 0.08), oxido * mix(0.75, 0.30, grande));
			float onda = 1.0 - smoothstep(0.03, 0.11, w);
			c *= 1.0 - 0.16 * onda * (0.5 + 0.5 * sin(p.x * TAU / 0.21));
			r = 0.62;
			brillo = 0.4;
		} else if (azar < 0.90) {
			// Losa de concreto con manchas de humedad y polvo.
			c = mix(vec3(0.26, 0.245, 0.22), vec3(0.34, 0.315, 0.28), smoothstep(0.30, 0.70, n * 0.75 + fino * 0.25));
			c = mix(c, mix(vec3(gris), base, 0.5), 0.18);
		} else {
			// Torta de barro y ladrillo pastelero.
			c = mix(vec3(0.33, 0.235, 0.15), vec3(0.42, 0.29, 0.20), fino) * (0.8 + 0.4 * n);
		}
		c *= 0.70 + 0.55 * h1(azar * 7.0);
		c *= mix(mix(0.92, 1.07, fino), 1.0, smoothstep(0.8, 3.0, w));
	}
	ALBEDO = mix(c, marca, resaltar * 0.85);
	ROUGHNESS = r;
	SPECULAR = brillo;
}
