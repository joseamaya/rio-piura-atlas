class_name Mundo
extends Node3D
## Carga los archivos de datos/ y arma la geometría. No simula agua.

signal progreso(fraccion: float)

const DATOS := "res://datos/"
## Más lejos (m), los edificios se ven pintados en el suelo.
const VER_EDIFICIOS := 9000.0
## Más lejos (m), solo techos y edificios altos: el muro de una casa mide menos de 2 píxeles.
const VER_MUROS := 2600.0

var meta: Dictionary
var hoy: Dictionary
var _hoy: Node3D
var _rotulos_hoy: Array[Label3D] = []
var _espera := 0.0
## Zonas de la pantalla que tapan los paneles: ahí no se pone un rótulo.
var tapado: Callable
var _hoy_rio: Node3D      # caduca con el aviso; las cuencas ciegas y los reportes se quedan
var _nombres: Array[Label3D] = []
var _notas_17: Array[Label3D] = []
var _cotas: PackedFloat32Array
var _no_detectados: Array[MeshInstance3D] = []
var _mat_terreno := ShaderMaterial.new()
var _mat_edificio := ShaderMaterial.new()
var _ruido_base: NoiseTexture2D
var _mat_pista := ShaderMaterial.new()
var _mat_vereda: ShaderMaterial
var _tanques_extra: Array[MultiMeshInstance3D] = []


## Reparte la carga en varios cuadros para que la ventana (o el navegador) no se congele.
func cargar() -> bool:
	if not FileAccess.file_exists(DATOS + "meta.json"):
		return false
	meta = JSON.parse_string(FileAccess.get_file_as_string(DATOS + "meta.json"))
	_cotas = FileAccess.get_file_as_bytes(DATOS + "terreno.bin").to_float32_array()
	_ruido_base = _ruido(0.02, false)
	_cielo()
	_terreno()
	_entorno()
	progreso.emit(0.1)
	await get_tree().process_frame
	await _edificios()
	_pistas()
	_puentes()
	_tanques()
	_arboles()
	_rotulos()
	_notas()
	await _situacion()
	progreso.emit(1.0)
	return true


func mostrar_fechas(d26: bool, d30: bool) -> void:
	for mat: ShaderMaterial in [_mat_terreno, _mat_pista, _mat_vereda]:
		mat.set_shader_parameter("ver_26", float(d26))
		mat.set_shader_parameter("ver_30", float(d30))
	for r in _notas_17:
		r.visible = d26 or d30


func hay_escenarios() -> bool:
	return FileAccess.file_exists(DATOS + "escenarios.png.bin")


## 0 ninguno, 1 crecida de 50 años, 2 de 100 años (INDECI/CONIDA 2022), 3 situación de hoy, 4 hoy caducada.
func mostrar_escenario(n: int) -> void:
	_mat_terreno.set_shader_parameter("escenario", mini(n, 3))
	_mat_pista.set_shader_parameter("escenario", mini(n, 3))
	_mat_vereda.set_shader_parameter("escenario", mini(n, 3))
	if not _hoy:
		return
	_hoy.visible = n >= 3
	_hoy_rio.visible = n == 3
	_espera = 0.0
	for r in _nombres:
		r.visible = true


## Rótulos que dicen qué agua es cada una. Puntos tomados del centro de las manchas mayores.
func _notas() -> void:
	var fecha := "Agua observada\nen marzo de 2017"
	for p: Array in [[2392, 11972], [-3808, 2988], [-1748, 8604], [3108, -6860], [-2272, 6596], [1524, -4336]]:
		_notas_17.append(_nota(fecha, p[0], p[1], Color(1.0, 0.80, 0.50), 6000.0))
	_nota("Lagunas: no es inundación", -1800, -1740, Color(0.68, 0.87, 1.0), 4500.0)
	for p: Array in [[-1167, -2727], [4716, -9520], [3900, -7600]]:
		_nota("Río Piura: cauce habitual", p[0], p[1], Color(0.68, 0.87, 1.0), 4500.0)


func _nota(texto: String, x: float, z: float, color: Color, alcance: float) -> Label3D:
	var r := Label3D.new()
	r.text = texto
	r.modulate = color
	r.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	r.fixed_size = true
	r.pixel_size = 0.00052
	r.font_size = 34
	r.outline_size = 12
	r.outline_modulate = Color(0.05, 0.07, 0.09, 0.95)
	r.no_depth_test = true
	r.position = Vector3(x, cota(x, z) + 35.0, z)
	r.visibility_range_end = alcance
	add_child(r)
	return r


## En la web se lee del sitio, para actualizarla sin volver a exportar. Sin archivo, la vista actual no aparece.
func _leer_situacion() -> String:
	if not OS.has_feature("web"):
		return FileAccess.get_file_as_string("res://situacion.json") if FileAccess.file_exists("res://situacion.json") else ""
	# Lee el navegador y no HTTPRequest: GitHub Pages declara el tamaño comprimido y Godot cortaría ahí el texto.
	JavaScriptBridge.eval("""window.situacionPiura = null;
		fetch('situacion.json?t=' + Date.now()).then(r => r.ok ? r.text() : '')
			.then(t => { window.situacionPiura = t; }).catch(() => { window.situacionPiura = ''; });""", true)
	var limite := Time.get_ticks_msec() + 15000
	while Time.get_ticks_msec() < limite:
		var texto: Variant = JavaScriptBridge.eval("window.situacionPiura", true)
		if texto != null:
			return str(texto)
		await get_tree().process_frame
	return ""


## Marca lugares como puntos. No dibuja agua ni delimita una zona.
func _situacion() -> void:
	var texto: String = await _leer_situacion()
	var leido: Variant = JSON.parse_string(texto) if texto else null
	if not leido is Dictionary:
		return
	hoy = leido
	_hoy = Node3D.new()
	_hoy.visible = false
	add_child(_hoy)
	_hoy_rio = Node3D.new()
	_hoy.add_child(_hoy_rio)
	for l: Dictionary in hoy.lugares:
		_marcador(l.x, l.z, l.nombre if l.seguro else l.nombre + " (¿?)", Color(0.85, 0.08, 0.06) if l.seguro else Color(0.98, 0.86, 0.25), 0.8, _hoy_rio)
	var c: Dictionary = hoy.caudales[0]
	_marcador(hoy.estacion.x, hoy.estacion.z, "%s: río en %s\n%s m³/s · %s" % [c.lugar, hoy.aviso.nivel, str(int(c.m3s)).insert(1, " "), c.hora], Color(0.95, 0.42, 0.05), 0.55, _hoy_rio)
	# Agua de lluvia: otra causa, otros colores. El punto es el nombre del sector, no el área con agua.
	for l: Dictionary in hoy.lluvia:
		var texto_l: String = l.nombre
		if l.ciega:
			texto_l += "\ncuenca ciega" + (" · agua el " + l.fecha if l.fecha else "")
		else:
			texto_l += "\nagua el " + l.fecha
		_marcador(l.x, l.z, texto_l, Color(0.50, 0.22, 0.88) if l.ciega else Color(0.10, 0.66, 0.70), 0.7 if l.ciega else 0.5, _hoy)


func _marcador(x: float, z: float, texto: String, color: Color, k: float, padre: Node3D) -> void:
	var y := cota(x, z)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var palo := MeshInstance3D.new()
	var c := CylinderMesh.new()
	c.top_radius = 28.0 * k
	c.bottom_radius = 28.0 * k
	c.height = 260.0
	palo.mesh = c
	palo.material_override = mat
	palo.position = Vector3(x, y + 130.0, z)
	palo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	padre.add_child(palo)
	var punto := MeshInstance3D.new()
	var e := SphereMesh.new()
	e.radius = 120.0 * k
	e.height = 240.0 * k
	punto.mesh = e
	punto.material_override = mat
	punto.position = Vector3(x, y + 270.0, z)
	punto.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	padre.add_child(punto)
	var r := Label3D.new()
	r.text = texto
	r.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	r.fixed_size = true
	r.pixel_size = 0.00062
	r.font_size = 34
	r.outline_size = 12
	r.outline_modulate = color.darkened(0.55)
	r.no_depth_test = true
	r.render_priority = 2
	r.outline_render_priority = 1
	r.position = Vector3(x, y + 480.0, z)
	r.set_meta("largo", texto)
	r.set_meta("corto", texto.get_slice("\n", 0))
	r.set_meta("peso", k)
	_rotulos_hoy.append(r)
	padre.add_child(r)


## Acomoda los rótulos de la situación actual para que no se pisen: primero los cercanos.
## Si no hay sitio se queda solo el punto; al acercarse vuelve su nombre.
func _process(dt: float) -> void:
	if not _hoy or not _hoy.visible:
		return
	_espera -= dt
	if _espera > 0.0:
		return
	_espera = 0.08
	var cam := get_viewport().get_camera_3d()
	var pantalla := get_viewport().get_visible_rect().size
	var ocupado: Array[Rect2] = tapado.call() if tapado.is_valid() else ([] as Array[Rect2])
	var por_px := pantalla.y / (2.0 * tan(deg_to_rad(cam.fov) / 2.0))
	var lista := _rotulos_hoy.filter(func(r: Label3D) -> bool: return r.get_parent().visible)
	lista.sort_custom(func(p: Label3D, q: Label3D) -> bool:
		return cam.position.distance_to(p.position) / p.get_meta("peso") < cam.position.distance_to(q.position) / q.get_meta("peso"))
	for r: Label3D in lista:
		r.visible = false
		if cam.is_position_behind(r.position):
			continue
		var textos: Array = [r.get_meta("largo"), r.get_meta("corto")]
		if cam.position.distance_to(r.position) > 9500.0:
			textos = [r.get_meta("corto")]
		for texto: String in textos:
			for sube: float in [0.0, 55.0, -120.0]:
				var caja := _hueco(r, texto, sube, cam, por_px)
				if Rect2(Vector2.ZERO, pantalla).encloses(caja) and not ocupado.any(caja.intersects):
					r.text = texto
					r.offset.y = sube
					r.visible = true
					ocupado.append(caja)
					break
			if r.visible:
				break
	for r in _nombres:
		var caja := _hueco(r, r.text, 0.0, cam, por_px)
		r.visible = not cam.is_position_behind(r.position) and not ocupado.any(caja.intersects)
		if r.visible:
			ocupado.append(caja)


func _hueco(r: Label3D, texto: String, sube: float, cam: Camera3D, por_px: float) -> Rect2:
	var e := r.pixel_size * por_px
	var t := ThemeDB.fallback_font.get_multiline_string_size(texto, HORIZONTAL_ALIGNMENT_LEFT, -1, r.font_size) * e
	return Rect2(cam.unproject_position(r.position) - t / 2.0 - Vector2(0, sube * e), t).grow(3.0)


func solo_2017(activo: bool) -> void:
	for mi in _no_detectados:
		mi.visible = not activo
	for mi in _tanques_extra:
		mi.visible = not activo


func resaltar_origen(activo: bool) -> void:
	_mat_edificio.set_shader_parameter("resaltar", float(activo))


## Cota visual del terreno (m) con interpolación bilineal.
func cota(x: float, z: float) -> float:
	var nc := int(meta.columnas)
	var nf := int(meta.filas)
	var c := clampf((x + (meta.x1 - meta.x0) / 2.0) / meta.paso, 0.0, nc - 1.001)
	var f := clampf((z + (meta.y1 - meta.y0) / 2.0) / meta.paso, 0.0, nf - 1.001)
	var i := int(f) * nc + int(c)
	var a := lerpf(_cotas[i], _cotas[i + 1], fposmod(c, 1.0))
	var b := lerpf(_cotas[i + nc], _cotas[i + nc + 1], fposmod(c, 1.0))
	return lerpf(a, b, fposmod(f, 1.0))


func _textura(nombre: String) -> ImageTexture:
	var img := Image.new()
	img.load_png_from_buffer(FileAccess.get_file_as_bytes(DATOS + nombre))
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


func _ruido(frecuencia: float, normal: bool) -> NoiseTexture2D:
	var t := NoiseTexture2D.new()
	var n := FastNoiseLite.new()
	n.frequency = frecuencia
	t.noise = n
	t.seamless = true
	t.generate_mipmaps = true
	t.as_normal_map = normal
	t.bump_strength = 6.0
	return t


func _terreno() -> void:
	var nc := int(meta.columnas)
	var nf := int(meta.filas)
	var paso: float = meta.paso
	var ox: float = -(meta.x1 - meta.x0) / 2.0
	var oz: float = -(meta.y1 - meta.y0) / 2.0
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()
	v.resize(nc * nf)
	n.resize(nc * nf)
	uv.resize(nc * nf)
	idx.resize((nc - 1) * (nf - 1) * 6)
	var k := 0
	for f in nf:
		for c in nc:
			var i := f * nc + c
			v[i] = Vector3(ox + c * paso, _cotas[i], oz + f * paso)
			uv[i] = Vector2(float(c) / (nc - 1), float(f) / (nf - 1))
			var dx := _cotas[f * nc + mini(c + 1, nc - 1)] - _cotas[f * nc + maxi(c - 1, 0)]
			var dz := _cotas[mini(f + 1, nf - 1) * nc + c] - _cotas[maxi(f - 1, 0) * nc + c]
			n[i] = Vector3(-dx, 2.0 * paso, -dz).normalized()
			if c < nc - 1 and f < nf - 1:
				for q: int in [i, i + 1, i + nc, i + 1, i + nc + 1, i + nc]:
					idx[k] = q
					k += 1
	_mat_terreno.shader = preload("res://shaders/terreno.gdshader")
	_mat_terreno.set_shader_parameter("mascaras", _textura("mascaras.png.bin"))
	if hay_escenarios():
		var img := Image.new()
		img.load_png_from_buffer(FileAccess.get_file_as_bytes(DATOS + "escenarios.png.bin"))
		_mat_terreno.set_shader_parameter("escenarios", ImageTexture.create_from_image(img))
	if FileAccess.file_exists(DATOS + "radar.png.bin"):
		_mat_terreno.set_shader_parameter("radar", _textura("radar.png.bin"))
	_mat_terreno.set_shader_parameter("suelo", _textura("suelo.png.bin"))
	_mat_terreno.set_shader_parameter("ruido", _ruido_base)
	_mat_terreno.set_shader_parameter("ondas", _ruido(0.03, true))
	_mat_terreno.set_shader_parameter("limite_aoi_z", meta.aoi_norte_z)
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = v
	a[Mesh.ARRAY_NORMAL] = n
	a[Mesh.ARRAY_TEX_UV] = uv
	a[Mesh.ARRAY_INDEX] = idx
	_malla(a, _mat_terreno, false)


func _malla(a: Array, mat: Material, sombra := true) -> MeshInstance3D:
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	m.surface_set_material(0, mat)
	var mi := MeshInstance3D.new()
	mi.mesh = m
	if not sombra:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	return mi


func _edificios() -> void:
	_mat_edificio.shader = preload("res://shaders/edificio.gdshader")
	_mat_edificio.set_shader_parameter("ruido", _ruido_base)
	var fh := FileAccess.open(DATOS + "edificios.bin", FileAccess.READ)
	var trozos: Array = meta.trozos
	var reloj := Time.get_ticks_msec()
	for k in trozos.size():
		var t: Dictionary = trozos[k]
		fh.seek(int(t.desde))
		var b := fh.get_buffer(int(t.comprimido)).decompress(
				int(t.vertices) * 28 + int(t.indices) * 4, FileAccess.COMPRESSION_DEFLATE)
		var cerca := _trozo(b, t, int(t.vertices), int(t.indices), true)
		cerca.visibility_range_end = VER_MUROS
		var lejos := _trozo(b, t, int(t.lejos_v), int(t.lejos_i), false)
		lejos.visibility_range_begin = VER_MUROS
		lejos.visibility_range_end = VER_EDIFICIOS
		if not t.en_2017:
			_no_detectados.append_array([cerca, lejos])
		if Time.get_ticks_msec() - reloj > 40:
			progreso.emit(0.1 + 0.85 * k / trozos.size())
			await get_tree().process_frame
			reloj = Time.get_ticks_msec()
	solo_2017(true)


## Toma los primeros nv vértices y ni índices de un trozo (todo, o solo la versión lejana).
func _trozo(b: PackedByteArray, t: Dictionary, nv: int, ni: int, sombra: bool) -> MeshInstance3D:
	var total := int(t.vertices)
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = b.slice(0, nv * 12).to_vector3_array()
	a[Mesh.ARRAY_TEX_UV] = b.slice(total * 12, total * 12 + nv * 8).to_vector2_array()
	a[Mesh.ARRAY_TEX_UV2] = b.slice(total * 20, total * 20 + nv * 8).to_vector2_array()
	a[Mesh.ARRAY_INDEX] = b.slice(total * 28, total * 28 + ni * 4).to_int32_array()
	var mi := _malla(a, _mat_edificio, sombra)
	# Misma caja en las dos versiones: así el relevo ocurre a la vez, sin huecos ni duplicados.
	mi.custom_aabb = AABB(Vector3(t.x - 650.0, 0, t.z - 650.0), Vector3(1300, 130, 1300))
	return mi


## Pistas nítidas para verlas de cerca; de lejos las pinta el terreno.
func _pistas() -> void:
	_mat_pista.shader = preload("res://shaders/pista.gdshader")
	_mat_pista.set_shader_parameter("ruido", _ruido_base)
	for t: String in ["mascaras", "suelo"]:
		_mat_pista.set_shader_parameter(t, _mat_terreno.get_shader_parameter(t))
	_mat_vereda = _mat_pista.duplicate()
	_mat_vereda.set_shader_parameter("de_vereda", 1.0)
	var fh := FileAccess.open(DATOS + "pistas.bin", FileAccess.READ)
	for t: Dictionary in JSON.parse_string(FileAccess.get_file_as_string(DATOS + "pistas.json")):
		var nv := int(t.tramos) * 4
		fh.seek(int(t.desde))
		var b := fh.get_buffer(int(t.comprimido)).decompress(nv * 28, FileAccess.COMPRESSION_DEFLATE)
		var idx := PackedInt32Array()
		idx.resize(int(t.tramos) * 6)
		for k in int(t.tramos):
			for q in 6:
				idx[k * 6 + q] = k * 4 + [0, 1, 2, 0, 2, 3][q]
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = b.slice(0, nv * 12).to_vector3_array()
		a[Mesh.ARRAY_TEX_UV] = b.slice(nv * 12, nv * 20).to_vector2_array()
		a[Mesh.ARRAY_TEX_UV2] = b.slice(nv * 20, nv * 28).to_vector2_array()
		a[Mesh.ARRAY_INDEX] = idx
		var mi := _malla(a, _mat_pista, false)
		mi.custom_aabb = AABB(Vector3(t.x - 265.0, 0, t.z - 265.0), Vector3(530, 90, 530))
		mi.visibility_range_end = 1500.0
		var v: MeshInstance3D = mi.duplicate()
		v.material_override = _mat_vereda
		v.visibility_range_end = 900.0
		add_child(v)


func _puentes() -> void:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.50, 0.49, 0.47)
	mat.roughness = 0.9
	var asfalto := StandardMaterial3D.new()
	asfalto.albedo_color = Color(0.17, 0.17, 0.17)
	for p: Dictionary in meta.puentes:
		var pts: Array = p.puntos
		var ancho: float = p.ancho
		for i in pts.size() - 1:
			var a := Vector3(pts[i][0], pts[i][1], pts[i][2])
			var b := Vector3(pts[i + 1][0], pts[i + 1][1], pts[i + 1][2])
			var base := Transform3D(Basis.looking_at(b - a), (a + b) / 2.0)
			var largo := a.distance_to(b) + 0.15
			_caja(base, Vector3(0, -0.45, 0), Vector3(ancho + 1.6, 0.9, largo), mat)
			_caja(base, Vector3(0, 0.03, 0), Vector3(ancho, 0.08, largo), asfalto)
			for lado: float in [-1.0, 1.0]:
				_caja(base, Vector3(lado * (ancho / 2.0 + 0.6), 0.45, 0), Vector3(0.25, 0.9, largo), mat)
			if i > 0 and i % 3 == 0:
				_caja(Transform3D(Basis(), a), Vector3(0, -4.5, 0), Vector3(2.2, 8, 2.2), mat)


func _caja(base: Transform3D, centro: Vector3, tam: Vector3, mat: Material) -> void:
	var c := BoxMesh.new()
	c.size = tam
	c.material = mat
	var mi := MeshInstance3D.new()
	mi.mesh = c
	mi.transform = base.translated_local(centro)
	add_child(mi)


## Cielo con nubes (ilustrativo). El agua refleja este cielo.
func _cielo() -> void:
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/cielo.gdshader")
	mat.set_shader_parameter("ruido", _ruido_base)
	var ambiente: WorldEnvironment = get_parent().get_node_or_null("Ambiente")
	if ambiente:
		ambiente.environment.sky.sky_material = mat


## Faja lisa y neutra que prolonga el borde del recorte hasta el horizonte. No representa terreno real.
func _entorno() -> void:
	var nc := int(meta.columnas)
	var nf := int(meta.filas)
	var ancho: float = (meta.x1 - meta.x0) / 2.0
	var fondo: float = (meta.y1 - meta.y0) / 2.0
	var borde: Array[Vector2i] = []
	for c in range(0, nc - 1, 4):
		borde.append(Vector2i(c, 0))
	for f in range(0, nf - 1, 4):
		borde.append(Vector2i(nc - 1, f))
	for c in range(nc - 1, 0, -4):
		borde.append(Vector2i(c, nf - 1))
	for f in range(nf - 1, 0, -4):
		borde.append(Vector2i(0, f))
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var idx := PackedInt32Array()
	for i in borde.size():
		var p := borde[i]
		var q := Vector3(-ancho + p.x * float(meta.paso), _cotas[p.y * nc + p.x] - 0.4, -fondo + p.y * float(meta.paso))
		v.append(q)
		v.append(Vector3(q.x * 5.0, 15.0, q.z * 5.0))
		n.append_array([Vector3.UP, Vector3.UP])
		var a := i * 2
		var b := ((i + 1) % borde.size()) * 2
		idx.append_array([a, a + 1, b, b, a + 1, b + 1])
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/entorno.gdshader")
	mat.set_shader_parameter("ruido", _ruido_base)
	var m := []
	m.resize(Mesh.ARRAY_MAX)
	m[Mesh.ARRAY_VERTEX] = v
	m[Mesh.ARRAY_NORMAL] = n
	m[Mesh.ARRAY_INDEX] = idx
	_malla(m, mat, false)


## Reparte posiciones en celdas para que el motor descarte las que no se ven.
func _celdas(d: PackedFloat32Array, lado: float) -> Dictionary:
	var grupos := {}
	for i in range(0, d.size(), 4):
		var clave := Vector2i(floori(d[i] / lado), floori(d[i + 2] / lado))
		if not grupos.has(clave):
			grupos[clave] = PackedInt32Array()
		grupos[clave].append(i)
	return grupos


## Tanques de agua en algunas azoteas. Ilustrativos: ningún dato dice qué casa tiene uno.
func _tanques() -> void:
	var d := FileAccess.get_file_as_bytes(DATOS + "tanques.bin").to_float32_array()
	var cuerpo := CylinderMesh.new()
	cuerpo.top_radius = 0.42
	cuerpo.bottom_radius = 0.55
	cuerpo.height = 1.35
	cuerpo.radial_segments = 9
	cuerpo.rings = 0
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.roughness = 0.55
	cuerpo.material = mat
	var azar := RandomNumberGenerator.new()
	azar.seed = 55
	var grupos := _celdas(d, 500.0)
	for clave: Vector2i in grupos:
		for en_2017: bool in [true, false]:
			var quien := Array(grupos[clave]).filter(func(i: int) -> bool: return (d[i + 3] > 0.5) == en_2017)
			if quien.is_empty():
				continue
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.use_colors = true
			mm.mesh = cuerpo
			mm.instance_count = quien.size()
			var centro := Vector3((clave.x + 0.5) * 500.0, 0, (clave.y + 0.5) * 500.0)
			for j in quien.size():
				var i: int = quien[j]
				mm.set_instance_transform(j, Transform3D(Basis(), Vector3(d[i], d[i + 1] + 0.67, d[i + 2]) - centro))
				mm.set_instance_color(j, Color(0.035, 0.035, 0.04) if azar.randf() < 0.6 else Color(0.05, 0.13, 0.26))
			var mi := MultiMeshInstance3D.new()
			mi.multimesh = mm
			mi.position = centro
			mi.visibility_range_end = 1300.0
			add_child(mi)
			if not en_2017:
				_tanques_extra.append(mi)


## Copa de varios lóbulos irregulares y tronco. UV2.x: 1 = hoja, 0 = tronco.
func _malla_arbol(semilla: int, lobulos: int, segmentos: int, anillos: int) -> ArrayMesh:
	var azar := RandomNumberGenerator.new()
	azar.seed = semilla
	var ruido := FastNoiseLite.new()
	ruido.seed = semilla
	ruido.frequency = 1.6
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var total := 0
	for k in lobulos:
		var ang := TAU * k / maxf(lobulos - 1, 1) + azar.randf() * 0.8
		var centro := Vector3(0, 0.74, 0) if k == 0 else Vector3(cos(ang) * 0.30, azar.randf_range(0.52, 0.72), sin(ang) * 0.30)
		var radio := 0.36 if k == 0 else azar.randf_range(0.22, 0.32)
		if lobulos == 1:
			radio = 0.52
			centro.y = 0.62
		for a in anillos + 1:
			for s in segmentos + 1:
				var lat := PI * a / anillos
				var lon := TAU * (s % segmentos) / segmentos
				var dir := Vector3(sin(lat) * cos(lon), cos(lat), sin(lat) * sin(lon))
				var bulto := 1.0 + 0.55 * ruido.get_noise_3dv(dir * 1.3 + centro * 4.0)
				st.set_normal((dir + Vector3(0, 0.25, 0)).normalized())
				st.set_color(Color.WHITE)
				st.set_uv2(Vector2(1, 0))
				st.add_vertex(centro + dir * Vector3(1, 0.70, 1) * radio * bulto)
		for a in anillos:
			for s in segmentos:
				var i := total + a * (segmentos + 1) + s
				for q: int in [i, i + 1, i + segmentos + 1, i + 1, i + segmentos + 2, i + segmentos + 1]:
					st.add_index(q)
		total += (anillos + 1) * (segmentos + 1)
	if lobulos > 1:
		for s in 6:
			var lon := TAU * s / 5.0
			for alto: float in [0.0, 0.62]:
				var dir := Vector3(cos(lon), 0, sin(lon))
				st.set_normal(dir)
				st.set_color(Color.WHITE)
				st.set_uv2(Vector2.ZERO)
				st.add_vertex(dir * lerpf(0.050, 0.028, alto / 0.62) + Vector3(0.04 * alto, alto, 0))
		for s in 5:
			var i := total + s * 2
			for q: int in [i, i + 1, i + 2, i + 1, i + 3, i + 2]:
				st.add_index(q)
	return st.commit()


func _arboles() -> void:
	const LADO := 800.0
	var d := FileAccess.get_file_as_bytes(DATOS + "arboles.bin").to_float32_array()
	var mat := ShaderMaterial.new()
	mat.shader = preload("res://shaders/arbol.gdshader")
	mat.set_shader_parameter("ruido", _ruido_base)
	var cerca: Array[ArrayMesh] = [_malla_arbol(3, 6, 9, 6), _malla_arbol(11, 5, 9, 6), _malla_arbol(29, 7, 9, 6)]
	var lejos := _malla_arbol(5, 1, 7, 4)
	var azar := RandomNumberGenerator.new()
	azar.seed = 2017
	var grupos := _celdas(d, LADO)
	for clave: Vector2i in grupos:
		var quien: PackedInt32Array = grupos[clave]
		var centro := Vector3((clave.x + 0.5) * LADO, 0, (clave.y + 0.5) * LADO)
		var pos: Array[Transform3D] = []
		var tonos: Array[Color] = []
		for i in quien:
			var h := d[i + 3]
			var b := Basis(Vector3.UP, azar.randf() * TAU).scaled(Vector3(h * azar.randf_range(0.95, 1.4), h, h * azar.randf_range(0.95, 1.4)))
			pos.append(Transform3D(b, Vector3(d[i], d[i + 1] - 0.1, d[i + 2]) - centro))
			tonos.append(Color(0.105, 0.145, 0.05).lerp(Color(0.17, 0.17, 0.075), azar.randf()) * azar.randf_range(0.75, 1.25))
		for nivel in 2:
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.use_colors = true
			mm.mesh = lejos if nivel else cerca[posmod(clave.x * 7 + clave.y, 3)]
			mm.instance_count = quien.size()
			for j in quien.size():
				mm.set_instance_transform(j, pos[j])
				mm.set_instance_color(j, tonos[j])
			var mi := MultiMeshInstance3D.new()
			mi.multimesh = mm
			mi.material_override = mat
			mi.position = centro
			if nivel:
				mi.visibility_range_begin = 1100.0
				mi.visibility_range_end = 6500.0
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			else:
				mi.visibility_range_end = 1100.0
			mi.custom_aabb = AABB(Vector3(-LADO / 2, 0, -LADO / 2), Vector3(LADO, 100, LADO))
			add_child(mi)


func _rotulos() -> void:
	for l: Dictionary in meta.lugares:
		var r := Label3D.new()
		r.text = l.nombre
		r.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		r.fixed_size = true
		r.pixel_size = 0.00075 if l.tipo in ["city", "town", "suburb"] else 0.00055
		r.font_size = 34
		r.outline_size = 10
		r.outline_modulate = Color(0.05, 0.07, 0.09, 0.9)
		r.no_depth_test = true
		r.position = Vector3(l.x, l.y + 60.0, l.z)
		r.visibility_range_end = 40000.0 if l.tipo in ["city", "town"] else 6500.0
		add_child(r)
		_nombres.append(r)
