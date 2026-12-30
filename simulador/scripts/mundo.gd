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
var _nombres: Array[Label3D] = []
var _notas_17: Array[Label3D] = []
var _cotas: PackedFloat32Array
var _no_detectados: Array[MeshInstance3D] = []
var _mat_terreno := ShaderMaterial.new()
var _mat_edificio := ShaderMaterial.new()


## Reparte la carga en varios cuadros para que la ventana (o el navegador) no se congele.
func cargar() -> bool:
	if not FileAccess.file_exists(DATOS + "meta.json"):
		return false
	meta = JSON.parse_string(FileAccess.get_file_as_string(DATOS + "meta.json"))
	_cotas = FileAccess.get_file_as_bytes(DATOS + "terreno.bin").to_float32_array()
	_terreno()
	progreso.emit(0.1)
	await get_tree().process_frame
	await _edificios()
	_puentes()
	_arboles()
	_rotulos()
	_notas()
	_situacion()
	progreso.emit(1.0)
	return true


func mostrar_fechas(d26: bool, d30: bool) -> void:
	_mat_terreno.set_shader_parameter("ver_26", float(d26))
	_mat_terreno.set_shader_parameter("ver_30", float(d30))
	for r in _notas_17:
		r.visible = d26 or d30


func hay_escenarios() -> bool:
	return FileAccess.file_exists(DATOS + "escenarios.png.bin")


## 0 ninguno, 1 crecida de 50 años, 2 de 100 años (INDECI/CONIDA 2022), 3 situación de hoy, 4 hoy caducada.
func mostrar_escenario(n: int) -> void:
	_mat_terreno.set_shader_parameter("escenario", mini(n, 3))
	if not _hoy:
		return
	_hoy.visible = n == 3
	for r in _nombres:
		r.visible = n != 3 or not hoy.lugares.any(func(l: Dictionary) -> bool:
			return Vector2(l.x - r.position.x, l.z - r.position.z).length() < 450.0)


## Rótulos que dicen qué agua es cada una. Puntos tomados del centro de las manchas mayores.
func _notas() -> void:
	var fecha := "Agua observada\nen marzo de 2017"
	for p: Array in [[2392, 11972], [-3808, 2988], [-1748, 8604], [3108, -6860], [-2272, 6596], [1524, -4336]]:
		_notas_17.append(_nota(fecha, p[0], p[1], Color(1.0, 0.80, 0.50), 6000.0))
	_nota("Lagunas: no es inundación", -1800, -1740, Color(0.68, 0.87, 1.0), 4500.0)
	for p: Array in [[-1167, -2727], [4716, -9520]]:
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


## Marca los lugares del aviso como puntos. No dibuja agua ni delimita una zona.
func _situacion() -> void:
	if not FileAccess.file_exists(DATOS + "hoy.json"):
		return
	hoy = JSON.parse_string(FileAccess.get_file_as_string(DATOS + "hoy.json"))
	_hoy = Node3D.new()
	_hoy.visible = false
	add_child(_hoy)
	for l: Dictionary in hoy.lugares:
		_marcador(l.x, l.z, l.nombre if l.seguro else l.nombre + " (¿?)", Color(0.85, 0.08, 0.06) if l.seguro else Color(0.98, 0.86, 0.25))
	_marcador(hoy.estacion.x, hoy.estacion.z, "Puente Eguiguren\naviso rojo", Color(0.55, 0.0, 0.30))


func _marcador(x: float, z: float, texto: String, color: Color) -> void:
	var y := cota(x, z)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var palo := MeshInstance3D.new()
	var c := CylinderMesh.new()
	c.top_radius = 28.0
	c.bottom_radius = 28.0
	c.height = 260.0
	palo.mesh = c
	palo.material_override = mat
	palo.position = Vector3(x, y + 130.0, z)
	palo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_hoy.add_child(palo)
	var punto := MeshInstance3D.new()
	var e := SphereMesh.new()
	e.radius = 120.0
	e.height = 240.0
	punto.mesh = e
	punto.material_override = mat
	punto.position = Vector3(x, y + 270.0, z)
	punto.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_hoy.add_child(punto)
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
	for otro in _hoy.get_children():      # dos lugares contiguos: separa el segundo rótulo en pantalla
		if otro is Label3D and Vector2(otro.position.x - x, otro.position.z - z).length() < 450.0:
			r.offset.y = otro.offset.y + (-46.0 if z > otro.position.z else 46.0)
	_hoy.add_child(r)


func solo_2017(activo: bool) -> void:
	for mi in _no_detectados:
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
	_mat_terreno.set_shader_parameter("suelo", _textura("suelo.png.bin"))
	_mat_terreno.set_shader_parameter("ruido", _ruido(0.02, false))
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


func _arboles() -> void:
	var d := FileAccess.get_file_as_bytes(DATOS + "arboles.bin").to_float32_array()
	var copa := SphereMesh.new()
	copa.radius = 0.55
	copa.height = 0.8
	copa.radial_segments = 7
	copa.rings = 3
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.roughness = 1.0
	copa.material = mat
	var grupos := {}
	for i in range(0, d.size(), 4):
		var clave := Vector2i(floori(d[i] / 2500.0), floori(d[i + 2] / 2500.0))
		if not grupos.has(clave):
			grupos[clave] = []
		grupos[clave].append(i)
	var azar := RandomNumberGenerator.new()
	azar.seed = 2017
	for clave: Vector2i in grupos:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.mesh = copa
		mm.instance_count = grupos[clave].size()
		var centro := Vector3((clave.x + 0.5) * 2500.0, 0, (clave.y + 0.5) * 2500.0)
		for j in mm.instance_count:
			var i: int = grupos[clave][j]
			var h := d[i + 3]
			var b := Basis(Vector3.UP, azar.randf() * TAU).scaled(Vector3(h * azar.randf_range(0.9, 1.3), h, h))
			mm.set_instance_transform(j, Transform3D(b, Vector3(d[i], d[i + 1] + h * 0.42, d[i + 2]) - centro))
			mm.set_instance_color(j, Color(0.12, 0.18, 0.07) * azar.randf_range(0.7, 1.35))
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.position = centro
		mi.visibility_range_end = 5500.0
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
