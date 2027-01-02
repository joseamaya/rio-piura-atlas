class_name Interfaz
extends CanvasLayer
## Rótulo permanente, fechas observadas, vistas y ficha de fuentes.

signal fechas_cambiadas(d26: bool, d30: bool)
signal escenario_cambiado(n: int)
signal vista_pedida(indice: int)
signal origen_cambiado(activo: bool)
signal solo_2017_cambiado(activo: bool)
signal calidad_cambiada(alta: bool)

const MARCA := "MARZO DE 2017 · NO ES LO QUE PASA HOY"
const AVISO := "DATOS DE MARZO DE 2017 · NO ES LO QUE PASA HOY · NO ES UN PRONÓSTICO NI UNA ALERTA"
const MARCA_E := "ESCENARIO DE ESTUDIO · NO MUESTRA LO QUE PASA HOY"
const AVISO_E := "ESCENARIO MODELADO (INDECI/CONIDA 2022) · NO ES UN PRONÓSTICO NI UNA ALERTA"

const FUERA := "AVISO DEL RÍO VENCIDO · CONSULTA A SENAMHI Y AL COER PIURA"
const CARGA := "RÍO PIURA Y CUENCAS CIEGAS · NO ES UN PRONÓSTICO NI UNA ALERTA"

var ahora_prueba := 0.0
var _hoy: Dictionary
var _boton_hoy: Button
var _ley_hoy: VBoxContainer
var _ley_rio: VBoxContainer
var _ley_vencida: Label
var _vistas_hoy: Array[Button] = []
var _vistas_2017: Array[Button] = []
var _comparar: Array[Control] = []
var _solo_comparar: Array[Control] = []
var _izq: PanelContainer
var _abajo: PanelContainer
var _controles: Label
var _marcas: Array[Label] = []
var _titulo: Label
var _en_escenario := false
var _aviso: Label
var _ley_2017: VBoxContainer
var _ley_escenario: VBoxContainer
var _detalle: Label
var _nota: Label
var _ficha: PanelContainer
var _meta: Dictionary
var _fechas: Array[BaseButton]
var _conteo: Label
var _carga: Label
var _fondo: ColorRect
var _girar: Label
var _compacta := false
var boton_2017: CheckButton
var boton_origen: CheckButton
var boton_calidad: CheckButton


func mostrar_carga(fraccion: float) -> void:
	if not _carga:
		_adaptar()
		get_window().size_changed.connect(_adaptar)
		_fondo = ColorRect.new()
		_fondo.color = Color(0.05, 0.08, 0.11)
		_fondo.set_anchors_preset(Control.PRESET_FULL_RECT)
		add_child(_fondo)
		_carga = _texto("", 22)
		_carga.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_carga.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
		_carga.grow_horizontal = Control.GROW_DIRECTION_BOTH
		_carga.grow_vertical = Control.GROW_DIRECTION_BOTH
		_carga.add_theme_constant_override("outline_size", 10)
		_carga.add_theme_color_override("font_outline_color", Color(0.05, 0.08, 0.11))
		add_child(_carga)
	_carga.text = "%s\n\nCargando la ciudad… %d %%" % [CARGA, roundi(fraccion * 100.0)]
	_carga.visible = fraccion < 1.0
	_fondo.visible = _carga.visible


## En un teléfono agranda los textos y, si está vertical, pide girarlo.
func _adaptar() -> void:
	if not OS.has_feature("web"):
		return
	var ancho := float(JavaScriptBridge.eval("window.innerWidth"))
	var alto := float(JavaScriptBridge.eval("window.innerHeight"))
	_compacta = minf(ancho, alto) < 500.0
	get_window().content_scale_factor = 1.4 if _compacta else 1.0
	if not _girar:
		_girar = _texto("Gira el teléfono para ver el mapa.\nFunciona mejor en una computadora.", 44)
		_girar.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_girar.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		_girar.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_girar.set_anchors_preset(Control.PRESET_FULL_RECT)
		_girar.mouse_filter = Control.MOUSE_FILTER_STOP
		var s := StyleBoxFlat.new()
		s.bg_color = Color(0.05, 0.08, 0.11)
		s.set_content_margin_all(60)
		_girar.add_theme_stylebox_override("normal", s)
		_girar.z_index = 10
		add_child(_girar)
	_girar.visible = _compacta and alto > ancho


func avisar_sin_datos() -> void:
	_carga.text = "Faltan los datos. Ejecuta herramientas/preparar_datos.py (ver README)."


## Repite la marca sobre la escena para que siga visible en una captura recortada.
func _marcar(raiz: Control) -> void:
	for fila in 4:
		for lado in 2:
			var l := _texto(MARCA, 20, Color(1, 1, 1, 0.60))
			l.add_theme_constant_override("outline_size", 5)
			l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.50))
			l.mouse_filter = Control.MOUSE_FILTER_IGNORE
			l.rotation = deg_to_rad(-14.0)
			l.anchor_left = 0.02 + 0.5 * lado + 0.07 * (fila % 2)
			l.anchor_top = 0.26 + 0.21 * fila
			raiz.add_child(l)
			_marcas.append(l)


## Cambia título, marcas y leyenda para que lo modelado nunca parezca observado ni actual.
func _modo_escenario(n: int) -> void:
	var si := n > 0
	var marca := MARCA_E if si else MARCA
	var aviso := AVISO_E if si else AVISO
	var titulo := "Escenario de estudio" if si else "Bajo Piura, marzo de 2017"
	if n == 3 and _caduco():
		n = 4
	if n >= 3:
		titulo = "Situación al " + str(_hoy.corte_texto)
		marca = "FOTO FIJA · %s · NO SE ACTUALIZA" % str(_hoy.corte_texto).to_upper()
		aviso = "AVISOS AL %s · NO ES UN PRONÓSTICO · SIGUE AL COER Y A SENAMHI" % str(_hoy.corte_texto).to_upper()
	if n == 4:
		marca = "FOTO FIJA · %s · AVISO VENCIDO" % str(_hoy.corte_texto).to_upper()
		aviso = FUERA
	for l in _marcas:
		l.text = marca
		l.modulate.a = 0.55 if n >= 3 else 1.0      # que no compita con los rótulos
	_aviso.text = aviso
	var caja: Control = _aviso.get_parent()
	caja.reset_size()
	caja.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 12)
	_titulo.text = titulo
	if _ley_escenario:
		_ley_escenario.visible = n == 1 or n == 2
		_ley_hoy.visible = n >= 3
		if _ley_rio:
			_ley_rio.visible = n == 3
			_ley_vencida.visible = n == 4
		_controles.visible = n < 3      # sitio para la leyenda de hoy
		_ley_2017.visible = not si
		_nota.get_parent().visible = not si or n >= 3
		for c in _solo_comparar:
			c.visible = n < 3
		_botones_de_vista(n >= 3)
		_izq.reset_size.call_deferred()
		var der: Control = _ley_2017.get_parent().get_parent()
		der.reset_size()
		der.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
		der.offset_top += 48
		der.offset_bottom += 48
	if boton_2017 and si != _en_escenario:
		boton_2017.button_pressed = not si
	_en_escenario = si
	escenario_cambiado.emit(n)


## Cada modo tiene su propio recorrido. En el teléfono solo se ven con los paneles ocultos.
func _botones_de_vista(de_hoy: bool) -> void:
	var caben := not (_compacta and _izq.visible)
	for b in _vistas_hoy:
		b.visible = de_hoy and caben
	for b in _vistas_2017:
		b.visible = not de_hoy and caben
	_centrar_abajo.call_deferred(_abajo)


func zonas_tapadas() -> Array[Rect2]:
	var z: Array[Rect2] = []
	if not visible:
		return z
	for c: Control in [_izq, _abajo, _aviso.get_parent(), _nota.get_parent(), _ley_2017.get_parent().get_parent()]:
		if c.is_visible_in_tree():
			z.append(c.get_global_rect())
	return z


## Vuelve a comprobar la caducidad sin cambiar de modo.
func refrescar_hoy() -> void:
	_modo_escenario(3)


## Lo del río deja de mostrarse cuando vence el aviso, o si el reloj marca una hora anterior al corte.
func _caduco() -> bool:
	var t := ahora_prueba if ahora_prueba > 0.0 else Time.get_unix_time_from_system()
	return t >= float(_hoy.fin_unix) or t < float(_hoy.corte_unix) - 3600.0


func elegir_hoy() -> void:
	_boton_hoy.button_pressed = true


func armar(meta: Dictionary, vistas: Array, vistas_hoy: Array, con_escenarios := false, hoy := {}) -> void:
	_meta = meta
	_hoy = hoy
	var raiz := Control.new()
	raiz.set_anchors_preset(Control.PRESET_FULL_RECT)
	raiz.mouse_filter = Control.MOUSE_FILTER_IGNORE
	raiz.theme = _tema()
	add_child(raiz)

	_marcar(raiz)
	var aviso := _panel(Color(0.62, 0.16, 0.08, 0.95))
	aviso.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 12)
	aviso.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_aviso = _texto(AVISO, 17)
	aviso.add_child(_aviso)
	raiz.add_child(aviso)

	var izq := _panel()
	izq.position = Vector2(16, 64)
	izq.custom_minimum_size.x = 330
	raiz.add_child(izq)
	_izq = izq
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 7)
	izq.add_child(col)
	_titulo = _texto("Bajo Piura, marzo de 2017", 22)
	col.add_child(_titulo)
	var grupo := ButtonGroup.new()
	var km: Dictionary = meta.mancha_km2
	var opciones := [
		["Solo el río, sin inundación", false, false, "Solo el agua cartografiada en OpenStreetMap: río, canales y lagunas."],
		["26 de marzo de 2017", true, false, "%s km² delimitados en este recorte. Imagen Radarsat, un día antes de que se inundara el centro de Piura." % _km(km["2017-03-26"])],
		["30 de marzo de 2017", false, true, "%s km² delimitados en este recorte. Imagen COSMO-SkyMed, tres días después de que se inundara el centro de Piura." % _km(km["2017-03-30"])],
		["Las dos fechas de 2017", true, true, "%s km² al unir las dos imágenes. Es una suma de lugares: no estuvieron todos bajo el agua a la vez." % _km(km["union"])],
	]
	if con_escenarios:
		opciones.append(["Crecida de 50 años", false, false, "Modelo para 2 925 m³/s en Sánchez Cerro, menos que el pico de 2017 (3 468). Solo entre los puentes Cáceres y Grau: fuera de ahí no se calculó.", 1])
		opciones.append(["Crecida de 100 años", false, false, "Modelo para 4 453 m³/s en Sánchez Cerro, similar al pico de 1998 (4 424). Solo entre los puentes Cáceres y Grau: fuera de ahí no se calculó.", 2])
	if not hoy.is_empty():
		opciones.append(["Situación actual: río y cuencas ciegas", false, false, "Foto fija: no se actualiza sola. Los puntos dicen dónde, no hasta dónde llega el agua.", 3])
	# Lo actual va arriba; 2017 y los estudios quedan plegados, para comparar.
	var arriba := VBoxContainer.new()
	col.add_child(arriba)
	_detalle = _parrafo("")
	col.add_child(_detalle)
	var plegar := _boton("+ Comparar con 2017")
	plegar.visible = not hoy.is_empty()
	col.add_child(plegar)
	plegar.pressed.connect(func() -> void:
		var abrir := not _comparar[0].visible
		for c in _comparar:
			c.visible = abrir
		plegar.text = ("– " if abrir else "+ ") + "Comparar con 2017"
		izq.reset_size.call_deferred())
	for i in opciones.size():
		var o: Array = opciones[i]
		if o.size() > 4 and o[4] == 1:
			var p := _parrafo("Escenarios modelados sobre la ciudad actual:")
			col.add_child(p)
			_comparar.append(p)
		var b := _boton(o[0], true)
		b.button_group = grupo
		if o.size() > 4 and o[4] == 3:
			_boton_hoy = b
		b.toggled.connect(func(si: bool) -> void:
			if si:
				_detalle.text = o[3]
				_modo_escenario(o[4] if o.size() > 4 else 0)
				fechas_cambiadas.emit(o[1], o[2]))
		if o.size() > 4 and o[4] == 3:
			arriba.add_child(b)
		else:
			col.add_child(b)
			_comparar.append(b)
			_fechas.append(b)
	if not hoy.is_empty():
		for c in _comparar:
			c.visible = false
	elegir_fecha(3)
	var e: Dictionary = meta.edificios
	var c17 := _interruptor("Solo casas detectadas en 2017", true)
	boton_2017 = c17
	col.add_child(c17)
	_solo_comparar.append(c17)
	_conteo = _parrafo("")
	_conteo.custom_minimum_size.y = 42
	col.add_child(_conteo)
	_solo_comparar.append(_conteo)
	c17.toggled.connect(func(si: bool) -> void:
		_contar(si, e)
		solo_2017_cambiado.emit(si))
	_contar(true, e)
	var origen := _interruptor("Colorear por origen del dato", false)
	boton_origen = origen
	col.add_child(origen)
	_solo_comparar.append(origen)
	var clave := VBoxContainer.new()
	clave.visible = false
	for q: Array in [
		[Color(0.13, 0.62, 0.50), "OpenStreetMap, con altura"],
		[Color(0.27, 0.48, 0.74), "OpenStreetMap, altura estimada"],
		[Color(0.66, 0.65, 0.75), "Google, altura estimada"],
		[Color(0.95, 0.82, 0.30), "Altura supuesta: 3,2 m"],
	]:
		clave.add_child(_fila_color(q[0], q[1]))
	col.add_child(clave)
	origen.toggled.connect(func(si: bool) -> void:
		clave.visible = si
		izq.reset_size()
		origen_cambiado.emit(si))
	boton_calidad = _interruptor("Calidad alta", not _compacta)
	boton_calidad.toggled.connect(func(si: bool) -> void: calidad_cambiada.emit(si))
	col.add_child(boton_calidad)
	var bf := _boton("Fuentes y límites")
	bf.pressed.connect(func() -> void: _ficha.visible = not _ficha.visible)
	col.add_child(bf)

	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 6)
	var abajo := _panel()
	abajo.add_child(fila)
	raiz.add_child(abajo)
	_abajo = abajo
	for lista: Array in [[vistas_hoy, _vistas_hoy], [vistas, _vistas_2017]]:
		for i: int in lista[0].size():
			var b := _boton("%d  %s" % [i + 1, lista[0][i].nombre])
			b.pressed.connect(func() -> void: vista_pedida.emit(i))
			fila.add_child(b)
			lista[1].append(b)
	abajo.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE, 14)
	abajo.grow_horizontal = Control.GROW_DIRECTION_BOTH
	abajo.grow_vertical = Control.GROW_DIRECTION_BEGIN

	# Explica la vista elegida: qué agua se ve y qué no se sabe.
	var caja := _panel(Color(0.05, 0.08, 0.11, 0.9))
	raiz.add_child(caja)
	_nota = _parrafo("")
	_nota.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_nota.custom_minimum_size.x = 640 if _compacta else 860
	caja.add_child(_nota)
	caja.grow_horizontal = Control.GROW_DIRECTION_BOTH
	caja.grow_vertical = Control.GROW_DIRECTION_BEGIN
	caja.anchor_left = 0.5
	caja.anchor_right = 0.5
	caja.anchor_top = 1.0
	caja.anchor_bottom = 1.0
	caja.offset_top = -76
	caja.offset_bottom = -76
	if _compacta:      # deja libre la leyenda
		caja.offset_left = -185
		caja.offset_right = -185

	var der := _panel()
	raiz.add_child(der)
	var leyendas := VBoxContainer.new()
	der.add_child(leyendas)
	var ley := VBoxContainer.new()
	leyendas.add_child(ley)
	_ley_2017 = ley
	_ley_escenario = VBoxContainer.new()
	_ley_escenario.visible = false
	_ley_escenario.set_meta("activa", con_escenarios)
	leyendas.add_child(_ley_escenario)
	_ley_escenario.add_child(_texto("Profundidad modelada", 15))
	for q: Array in [
		[Color(0.56, 0.71, 0.83), "Menos de 0,50 m"], [Color(0.32, 0.51, 0.74), "0,50 a 0,75 m"],
		[Color(0.21, 0.33, 0.58), "0,75 a 1,50 m"], [Color(0.20, 0.18, 0.42), "Más de 1,50 m"],
	]:
		_ley_escenario.add_child(_fila_color(q[0], q[1]))
	_ley_escenario.add_child(_texto("Sin color no significa seguro: el estudio tiene\nerrores y límites. No usar para evacuar.", 14))
	for q: Array in [
		[Color(1.0, 0.60, 0.25), "Inundación observada en marzo de 2017"],
		[Color(0.22, 0.42, 0.54), "Río, canales y lagunas: no es inundación"],
		[Color(1.0, 0.47, 0.81), "Límite norte del área analizada"],
	]:
		ley.add_child(_fila_color(q[0], q[1]))
	ley.add_child(_texto("Sin naranja no significa que no se inundara:\nel satélite no delimitó el centro de Piura.", 14))
	_ley_hoy = VBoxContainer.new()
	_ley_hoy.visible = false
	leyendas.add_child(_ley_hoy)
	if not hoy.is_empty():
		_armar_hoy()
	_controles = _texto("Arrastrar: mirar · WASD y Q/E: volar\nRueda: acercar · Mayús: más rápido\nTáctil: un dedo mira; dos mueven y acercan", 13, Color(0.75, 0.8, 0.84))
	leyendas.add_child(_controles)
	var creditos := _texto("© colaboradores de OpenStreetMap (ODbL)\nGoogle Open Buildings · Copernicus", 12, Color(0.75, 0.8, 0.84))
	leyendas.add_child(creditos)
	der.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	der.offset_top += 48
	der.offset_bottom += 48
	der.grow_horizontal = Control.GROW_DIRECTION_BEGIN

	var ocultar := _boton("")
	var mostrar := func(ver: bool) -> void:
		izq.visible = ver
		# En el teléfono la leyenda, con su advertencia, queda siempre a la vista.
		der.visible = ver or _compacta
		_botones_de_vista(_boton_hoy != null and _boton_hoy.button_pressed)
		ocultar.text = "Ocultar paneles" if ver else "Mostrar paneles"
		_centrar_abajo.call_deferred(abajo)
	ocultar.pressed.connect(func() -> void: mostrar.call(not izq.visible))
	mostrar.call(not _compacta)
	fila.add_child(ocultar)
	_ficha = _panel(Color(0.05, 0.08, 0.11, 0.97))
	_ficha.custom_minimum_size.x = 980
	_ficha.visible = false
	raiz.add_child(_ficha)
	_ficha.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	_ficha.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_ficha.grow_vertical = Control.GROW_DIRECTION_BOTH
	var cf := VBoxContainer.new()
	cf.add_theme_constant_override("separation", 9)
	_ficha.add_child(cf)
	cf.add_child(_texto("Fuentes y límites", 22))
	for t: String in _textos_ficha():
		cf.add_child(_parrafo(t))
	if OS.has_feature("web"):
		var lic := _boton("Licencias completas")
		lic.pressed.connect(func() -> void: OS.shell_open("licencias.html"))
		cf.add_child(lic)
	var cerrar := _boton("Cerrar")
	cerrar.pressed.connect(func() -> void: _ficha.hide())
	cf.add_child(cerrar)


func _armar_hoy() -> void:
	_ley_rio = VBoxContainer.new()
	_ley_hoy.add_child(_ley_rio)
	_ley_rio.add_child(_texto("EL RÍO · aviso %s N.° %s de SENAMHI\nvence: %s" % [_hoy.aviso.nivel, _hoy.aviso.numero, _hoy.fin_texto], 15))
	for c: Dictionary in _hoy.caudales:
		var rojo: bool = c.m3s >= c.rojo
		_ley_rio.add_child(_fila_color(Color(0.85, 0.08, 0.06) if rojo else Color(0.95, 0.42, 0.05),
				"%s: %s m³/s\n%s, %s · rojo desde %s" % [c.lugar, _suelto(c.m3s), c.hora, c.tendencia, _suelto(c.rojo)]))
	_ley_rio.add_child(_fila_color(Color(0.85, 0.08, 0.06), "Centro poblado que nombra el aviso"))
	_ley_rio.add_child(_fila_color(Color(0.98, 0.86, 0.25), "Igual, pero de ubicación probable (¿?)"))
	if not _compacta:      # en el teléfono no cabe: está en «Fuentes y límites»
		_ley_rio.add_child(_texto("Sin ubicar: %s." % ",\n".join(_hoy.sin_ubicar), 13))
	_ley_vencida = _texto("EL RÍO · el aviso que se copió aquí venció\n(%s). Mira el vigente en senamhi.gob.pe" % _hoy.fin_texto, 15, Color(1.0, 0.86, 0.6))
	_ley_vencida.visible = false
	_ley_hoy.add_child(_ley_vencida)
	_ley_hoy.add_child(_texto("AGUA EN LOS BARRIOS", 15))
	_ley_hoy.add_child(_fila_color(Color(0.50, 0.22, 0.88), "Cuenca ciega. Sin fecha: no hay reporte\nlocalizado; no significa que esté seca" if not _compacta else "Cuenca ciega (sin fecha no es «seca»)"))
	_ley_hoy.add_child(_fila_color(Color(0.10, 0.66, 0.70), "Otro sector con agua, según la prensa.\nPuede haber cambiado desde esa fecha" if not _compacta else "Otro sector con agua, según la prensa"))
	if not _compacta:
		_ley_hoy.add_child(_texto("Cuencas sin ubicar: %s.\nCon agua, sin ubicar o fuera del mapa:\n%s." % [" y ".join(_hoy.cuencas_sin_ubicar), ",\n".join(_hoy.agua_sin_ubicar)], 13))
	if _hoy.has("radar"):
		_ley_hoy.add_child(_fila_color(Color(0.16, 0.38, 0.95), "Agua nueva que vio el radar el %s\nAnálisis propio, sin verificar en campo" % str(_hoy.radar).get_slice(",", 0)))
	_ley_hoy.add_child(_texto("Sin marca no significa sin riesgo. Junto al río,\naléjate y ve a zona segura.\nDefensa Civil 115 · Bomberos 116", 14, Color(1.0, 0.86, 0.6)))
	var reloj := Timer.new()
	reloj.wait_time = 20.0
	reloj.autostart = true
	reloj.timeout.connect(func() -> void:
		if _boton_hoy.button_pressed and _caduco() != (_aviso.text == FUERA):
			_modo_escenario(3))
	add_child(reloj)


func _suelto(n: float) -> String:
	return _miles(n).replace(" ", "\u00a0") if n >= 1000.0 else str(int(n))


## 0 sin mancha, 1 el 26, 2 el 30, 3 ambas, 4 y 5 escenarios de 50 y 100 años.
func elegir_fecha(i: int) -> void:
	_fechas[i].button_pressed = true


func explicar(t: String) -> void:
	_nota.text = t
	_nota.get_parent().reset_size.call_deferred()


func _centrar_abajo(p: Control) -> void:
	p.reset_size()
	p.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE, 14)


func abrir_ficha() -> void:
	_ficha.show()


func _textos_ficha() -> Array[String]:
	var e: Dictionary = _meta.edificios
	var textos: Array[String] = [
		"Mancha: Copernicus EMSR199, área 10 (Piura), escala 1:80 000. Imágenes del 26 y del 30 de marzo de 2017. No informa profundidad, velocidad ni duración, y aquí no se inventan.",
		"Centro de Piura: la prensa documentó que el agua llegó a la Plaza de Armas el 27 de marzo de 2017 (El Comercio, Actualidad Ambiental). El producto satelital no delimitó agua allí; en este recorte tampoco se dibuja.",
		"Edificios: %s de OpenStreetMap (© colaboradores de OpenStreetMap, ODbL, consulta del %s UTC) y %s huellas de Google Open Buildings v3 (ODbL). Las de Google son detecciones automáticas: puede haber casas omitidas, falsas o unidas." % [_miles(e.osm), str(_meta.osm_fecha).left(10), _miles(e.google)],
		"Casas de 2017: Google Open Buildings 2.5D Temporal (ODbL), estimación centrada en el 30 de junio de 2017, con un detalle real de unos 4 m. No es la ciudad exacta de marzo, y no detectar una casa no prueba que no existiera. Las calles y el entorno son los actuales.",
		"Alturas: %s edificios la traen de OpenStreetMap, %s la estiman con Google y %s usan 3,2 m supuestos. La estimación es gruesa: en unos 100 edificios con altura conocida difiere unos 3 m en promedio. Colores, ventanas, techos y tanques de agua son ilustrativos." % [int(e.altura_osm), _miles(e.altura_estimada), _miles(e.altura_supuesta)],
		"Relieve: elaborado con Copernicus WorldDEM-30 (GLO-30), © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, proporcionado bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados. Malla de unos 143 m, suavizada. No sirve para saber hacia dónde corre el agua en la ciudad.",
		"También son ilustrativos la curva de los puentes, el ancho, las veredas y las líneas de las pistas, el ancho de los canales y del río aguas abajo, la posición de la mayoría de los árboles, los surcos, las orillas, el cielo y el llano gris que rodea el mapa.",
		"Para alertas y decisiones: SENAMHI, ANA, INDECI y el COER Piura.",
	]
	if not _hoy.is_empty():
		textos.insert(0, "Situación actual, corte del %s: caudales y centros poblados de los avisos de SENAMHI; cuencas ciegas según la Municipalidad de Piura e Infobae; sectores con agua según Correo, El Tiempo, El Regional y Piura Virtual. Los puntos marcan el nombre del lugar, no el área con agua. Sin ubicar o fuera del mapa: %s (río); %s (cuencas); %s (agua)." % [_hoy.corte_texto, " y ".join(_hoy.sin_ubicar), " y ".join(_hoy.cuencas_sin_ubicar), ", ".join(_hoy.agua_sin_ubicar)])
	if _hoy.has("radar"):
		textos.insert(1, "Radar del %s: contiene datos modificados de Copernicus Sentinel (2026), Sentinel-1C, comparados con el 23/11/2026. Análisis propio, no oficial ni verificado en campo. Muestra agua lisa a cielo abierto de más de 0,2 ha; no distingue lluvia, riego ni desborde, y no ve el agua entre casas o bajo vegetación." % _hoy.radar)
	if _ley_escenario.get_meta("activa", false):
		textos.insert(1, "Escenarios de 50 y 100 años: INDECI y CONIDA (2022), SIGRID documento 18988. Mapas del PDF digitalizados aquí, no es una capa oficial; cada píxel mide unos 11 m. Se omiten los de 5 a 25 años: el estudio inunda la ciudad desde 900 m³/s, y en diciembre de 2026 pasaron unos 2 000 sin que localizáramos reportes de desborde del río en ella. Puede exagerar y también quedarse corto: en 2017 el agua llegó a la Plaza de Armas y el escenario de 50 años apenas toca esa zona.")
	return textos


func _contar(solo: bool, e: Dictionary) -> void:
	_conteo.text = ("%s edificios detectados. Es aproximado: puede omitir casas pequeñas." % _miles(e.detectados_2017)) if solo \
			else ("%s edificios: incluye los no detectados en 2017, por ser posteriores o por omisión." % _miles(e.total))


func _miles(n: float) -> String:
	return "%d %03d" % [int(n) / 1000, int(n) % 1000]


func _fila_color(color: Color, t: String) -> HBoxContainer:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 8)
	# Filo claro: los tonos oscuros no se pierden sobre el panel.
	var c := Panel.new()
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.border_color = Color(1, 1, 1, 0.55)
	s.set_border_width_all(1)
	c.add_theme_stylebox_override("panel", s)
	c.custom_minimum_size = Vector2(20, 14)
	c.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(c)
	h.add_child(_texto(t, 14))
	return h


func _interruptor(t: String, activo: bool) -> CheckButton:
	var b := CheckButton.new()
	b.text = t
	b.focus_mode = Control.FOCUS_NONE
	b.button_pressed = activo
	return b


func _km(v: float) -> String:
	return ("%.1f" % v).replace(".", ",")


func _tema() -> Theme:
	var t := Theme.new()
	t.default_font_size = 16
	return t


func _panel(color := Color(0.05, 0.08, 0.11, 0.84)) -> PanelContainer:
	var p := PanelContainer.new()
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(6)
	s.set_content_margin_all(12)
	p.add_theme_stylebox_override("panel", s)
	return p


func _texto(t: String, tam: int, color := Color(0.95, 0.96, 0.97)) -> Label:
	var l := Label.new()
	l.text = t
	l.add_theme_font_size_override("font_size", tam)
	l.add_theme_color_override("font_color", color)
	return l


func _parrafo(t: String) -> Label:
	var l := _texto(t, 15, Color(0.86, 0.89, 0.91))
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l


func _boton(t: String, alterna := false) -> Button:
	var b := Button.new()
	b.text = t
	b.toggle_mode = alterna
	b.focus_mode = Control.FOCUS_NONE
	if alterna:
		var s := StyleBoxFlat.new()
		s.bg_color = Color(0.10, 0.42, 0.52)
		s.set_corner_radius_all(4)
		s.set_content_margin_all(6)
		b.add_theme_stylebox_override("pressed", s)
	return b
