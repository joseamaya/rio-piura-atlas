extends Node3D

## x, z en metros locales; distancia en metros; rumbo 0 = mirando al norte.
const VISTAS := [
	{"nombre": "Todo el recorte", "x": 0.0, "z": 3000.0, "d": 29500.0, "rumbo": 0.0, "incl": 62.0,
		"nota": "Naranja: agua que el satélite observó el 26 y el 30 de marzo de 2017. Azul: río, canales y lagunas; no es inundación. Nada de esto muestra lo que pasa hoy."},
	{"nombre": "Centro de Piura", "x": 4600.0, "z": -9000.0, "d": 1500.0, "rumbo": 25.0, "incl": 24.0,
		"nota": "Centro de Piura: el agua llegó a la Plaza de Armas el 27 de marzo de 2017, pero el satélite no la delimitó y aquí no se dibuja. Lo azul es el río."},
	{"nombre": "Sur de Piura", "x": 2600.0, "z": -6750.0, "d": 1900.0, "rumbo": 35.0, "incl": 27.0,
		"nota": "Sur de Piura: lo naranja, junto al río, es agua observada por satélite en marzo de 2017. Lo azul es el cauce del río."},
	{"nombre": "Catacaos", "x": -1750.0, "z": -2050.0, "d": 1500.0, "rumbo": -20.0, "incl": 24.0,
		"nota": "Catacaos: lo azul es el río y unas lagunas, no una inundación. La mancha de 2017 más cercana está a unos 2 km del centro. Eso no prueba que el pueblo no se inundara."},
	{"nombre": "Pedregal y Narihualá", "x": -3700.0, "z": 2300.0, "d": 2600.0, "rumbo": 10.0, "incl": 30.0,
		"nota": "Pedregal y Narihualá: lo naranja es agua observada en marzo de 2017 junto al río. El satélite no delimitó agua a menos de 1 km del centro de estos pueblos."},
	{"nombre": "Extremo sur", "x": 2300.0, "z": 11900.0, "d": 4200.0, "rumbo": 15.0, "incl": 32.0,
		"nota": "Extremo sur: lo naranja es agua observada en marzo de 2017. El mapa termina aquí; la mayor parte de la inundación de 2017 quedó más al sur."},
]

## Recorrido de la situación actual: ciudad, río, cuencas ciegas y Bajo Piura.
const VISTAS_HOY := [
	{"nombre": "Ciudad completa", "x": 4500.0, "z": -9700.0, "d": 11500.0, "rumbo": 0.0, "incl": 64.0,
		"nota": "Dos problemas distintos: el río crecido y la lluvia que se queda en las zonas bajas. Morado: cuencas ciegas, barrios en una hondonada de donde el agua no sale sola."},
	{"nombre": "Río en la ciudad", "x": 4350.0, "z": -9300.0, "d": 3600.0, "rumbo": 8.0, "incl": 36.0,
		"nota": "El río entre Piura y Castilla. Se dibuja su cauce habitual: no localizamos un dato público que diga hasta dónde llega hoy el agua."},
	{"nombre": "Cuencas ciegas", "x": 2700.0, "z": -10600.0, "d": 5600.0, "rumbo": -4.0, "incl": 44.0,
		"nota": "Ignacio Merino, El Chilcal, 4 de Octubre y otras hondonadas. El agua sale con bombas. No hay un plano público con sus límites: cada punto marca el barrio, no el área con agua."},
	{"nombre": "Castilla", "x": 7600.0, "z": -10000.0, "d": 7200.0, "rumbo": 0.0, "incl": 54.0,
		"nota": "Castilla: sectores donde vecinos o autoridades reportaron agua de lluvia estancada, con la fecha de cada reporte. Puede haber otros sin marcar."},
	{"nombre": "Catacaos", "x": -1750.0, "z": -2050.0, "d": 3200.0, "rumbo": -12.0, "incl": 34.0,
		"nota": "Catacaos: el río pasa junto al pueblo. Lo azul oscuro es el cauce y unas lagunas permanentes, no una inundación."},
	{"nombre": "Bajo Piura", "x": -1300.0, "z": 6300.0, "d": 13500.0, "rumbo": 0.0, "incl": 52.0,
		"nota": "Bajo Piura: centros poblados que SENAMHI nombra por la crecida, y dos lugares con viviendas inundadas según El Regional: los vecinos de Mocará lo atribuyen al río; en Cura Mori fue un dren."},
]

@onready var mundo: Mundo = $Mundo
@onready var camara: CamaraLibre = $Camara
@onready var interfaz: Interfaz = $Interfaz

## Por encima de este tiempo por cuadro (s), sostenido, se pasa solo a calidad normal.
const LENTO := 0.045
var _segundos_lentos := 0.0
var _vigilar := false
var _vistas: Array = VISTAS


func _ready() -> void:
	_teclas()
	camara.activar(false)
	var t0 := Time.get_ticks_msec()
	mundo.progreso.connect(interfaz.mostrar_carga)
	interfaz.mostrar_carga(0.0)
	await get_tree().process_frame
	if not await mundo.cargar():
		interfaz.avisar_sin_datos()
		return
	camara.mundo = mundo
	camara.activar(true)
	print("datos cargados en %d ms" % (Time.get_ticks_msec() - t0))
	interfaz.fechas_cambiadas.connect(mundo.mostrar_fechas)
	interfaz.origen_cambiado.connect(mundo.resaltar_origen)
	interfaz.solo_2017_cambiado.connect(mundo.solo_2017)
	interfaz.vista_pedida.connect(ver)
	interfaz.escenario_cambiado.connect(_al_cambiar_modo)
	interfaz.calidad_cambiada.connect(_al_elegir_calidad)
	mundo.tapado = interfaz.zonas_tapadas
	interfaz.armar(mundo.meta, VISTAS, VISTAS_HOY, mundo.hay_escenarios(), mundo.hoy)
	if mundo.hoy.is_empty():
		ver(0, 0.0)
	else:
		interfaz.elegir_hoy()
		ver(0, 0.0)
	calidad(interfaz.boton_calidad.button_pressed)
	_vigilar = interfaz.boton_calidad.button_pressed and OS.get_cmdline_user_args().is_empty()
	print("listo")
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--ahora="):      # prueba de caducidad: hora Unix simulada
			interfaz.ahora_prueba = float(a.trim_prefix("--ahora="))
		if a.begins_with("--hoy="):
			_capturar_hoy(a.trim_prefix("--hoy="))
		if a.begins_with("--capturas="):
			_capturar(a.trim_prefix("--capturas="))
		elif a.begins_with("--calidad="):
			_capturar_calidad(a.trim_prefix("--calidad="))
		elif a.begins_with("--escenarios="):
			_capturar_escenarios(a.trim_prefix("--escenarios="))


## Alta: sombra ambiental, sombras suaves y bordes más limpios. Normal: sin esos efectos; los datos son los mismos.
func calidad(alta: bool) -> void:
	var env: Environment = $Ambiente.environment
	env.ssao_enabled = alta
	get_viewport().msaa_3d = Viewport.MSAA_4X if alta else Viewport.MSAA_2X
	RenderingServer.directional_soft_shadow_filter_set_quality(
			RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM if alta else RenderingServer.SHADOW_QUALITY_SOFT_LOW)


## Lo que elige la persona manda: después ya no se cambia sola.
func _al_elegir_calidad(alta: bool) -> void:
	_vigilar = false
	calidad(alta)


func _process(dt: float) -> void:
	# Desde muy alto la bruma taparía el mapa: se aclara con la altura.
	$Ambiente.environment.fog_density = 2.2e-5 * clampf(2200.0 / maxf(camara.position.y, 1.0), 0.12, 1.0)
	if not _vigilar or not get_window().has_focus():
		_segundos_lentos = 0.0
		return
	_segundos_lentos = _segundos_lentos + minf(dt, 0.5) if dt > LENTO else maxf(_segundos_lentos - dt * 2.0, 0.0)
	if _segundos_lentos > 3.0:
		interfaz.boton_calidad.button_pressed = false      # emite la señal y deja de vigilar
		print("calidad normal: el equipo iba lento")


func _al_cambiar_modo(n: int) -> void:
	mundo.mostrar_escenario(n)
	var antes := _vistas
	_vistas = VISTAS_HOY if n >= 3 else VISTAS
	if antes != _vistas:
		ver(0)


func ver(i: int, segundos := 2.6) -> void:
	var v: Dictionary = _vistas[i]
	camara.ir_a(Vector3(v.x, 0, v.z), v.d, v.rumbo, v.incl, segundos)
	interfaz.explicar(v.nota)


func _unhandled_key_input(e: InputEvent) -> void:
	if e.is_pressed() and camara.mundo and e.keycode >= KEY_1 and e.keycode < KEY_1 + _vistas.size():
		ver(e.keycode - KEY_1)


func _teclas() -> void:
	var mapa := {
		"adelante": [KEY_W, KEY_UP], "atras": [KEY_S, KEY_DOWN], "izquierda": [KEY_A, KEY_LEFT],
		"derecha": [KEY_D, KEY_RIGHT], "subir": [KEY_E], "bajar": [KEY_Q],
	}
	for accion: String in mapa:
		InputMap.add_action(accion)
		for k: Key in mapa[accion]:
			var e := InputEventKey.new()
			e.physical_keycode = k
			InputMap.action_add_event(accion, e)


## Modo de prueba: guarda una imagen por vista y mide cuadros por segundo.
func _capturar(carpeta: String) -> void:
	interfaz.elegir_fecha(3)
	for i in VISTAS.size() + 7:
		if i < VISTAS.size():
			ver(i, 0.0)
		elif i == VISTAS.size():
			ver(1, 0.0)
			interfaz.boton_origen.button_pressed = true
		elif i < VISTAS.size() + 4:
			interfaz.boton_origen.button_pressed = false
			ver(5, 0.0)
			interfaz.elegir_fecha(i - VISTAS.size() - 1)
		elif i < VISTAS.size() + 6:
			interfaz.elegir_fecha(3)
			camara.ir_a(Vector3(3150, 0, -5850), 900.0, 0.0, 35.0, 0.0)
			interfaz.boton_2017.button_pressed = i == VISTAS.size() + 4
		else:
			interfaz.boton_2017.button_pressed = true
			interfaz.abrir_ficha()
		for k in 12:
			await get_tree().process_frame
		var t0 := Time.get_ticks_usec()
		for k in 30:
			await get_tree().process_frame
		var fps := 30e6 / (Time.get_ticks_usec() - t0)
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(carpeta.path_join("vista_%d.png" % i))
		print("captura %d · %.0f fps · %d triángulos" % [
			i, fps, RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
	get_tree().quit()


## Modo de prueba de los escenarios de estudio y de la vuelta a 2017.
func _capturar_escenarios(carpeta: String) -> void:
	var tomas := [[4, 9000.0, 70.0], [5, 9000.0, 70.0], [4, 1500.0, 28.0], [5, 1500.0, 28.0], [3, 1500.0, 28.0]]
	for i in tomas.size():
		interfaz.elegir_fecha(tomas[i][0])
		camara.ir_a(Vector3(4300, 0, -8300 if i > 1 else -7300), tomas[i][1], 10.0, tomas[i][2], 0.0)
		for k in 30:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(carpeta.path_join("escenario_%d.png" % i))
	interfaz.abrir_ficha()
	for k in 5:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(carpeta.path_join("escenario_ficha.png"))
	get_tree().quit()


func _capturar_hoy(carpeta: String) -> void:
	await get_tree().process_frame
	interfaz.refrescar_hoy()
	for i in VISTAS_HOY.size():
		ver(i, 0.0)
		await get_tree().create_timer(0.5).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(carpeta.path_join("hoy_%d.png" % (i + 1)))
	get_tree().quit()


## Modo de prueba del aspecto: pocas tomas, sin paneles, a varias alturas, con el tiempo por cuadro.
func _capturar_calidad(carpeta: String) -> void:
	interfaz.visible = false
	calidad("--normal" not in OS.get_cmdline_user_args())
	var tomas := [[4600, -9000, 1500, 25, 24], [4700, -9150, 330, 25, 16], [4560, -8900, 150, 60, 10],
			[2600, -6750, 1900, 35, 27], [-3700, 2300, 2600, 10, 30], [-3600, 3000, 420, 10, 14], [0, 3000, 29500, 0, 62]]
	for i in tomas.size():
		var t: Array = tomas[i]
		camara.ir_a(Vector3(t[0], 0, t[1]), t[2], t[3], t[4], 0.0)
		for k in 8:
			await get_tree().process_frame
		var t0 := Time.get_ticks_usec()
		for k in 25:
			await get_tree().process_frame
		var ms := (Time.get_ticks_usec() - t0) / 25e3
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(carpeta.path_join("calidad_%d.png" % i))
		print("toma %d · %.1f ms · %d triángulos" % [i, ms, RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
	get_tree().quit()
