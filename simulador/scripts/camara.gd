class_name CamaraLibre
extends Camera3D
## Vuelo libre: arrastrar para mirar, WASD/QE para moverse, rueda para acercar.
## En pantallas táctiles: un dedo mira; dos dedos desplazan y, al separarlos, acercan.

var mundo: Mundo
var _giro := Vector2.ZERO
var _viaje: Tween
var _dedos := {}


func activar(si: bool) -> void:
	set_process(si)
	set_process_unhandled_input(si)


func ir_a(objetivo: Vector3, distancia: float, rumbo: float, inclinacion: float, segundos := 2.6) -> void:
	var suelo := Vector3(objetivo.x, mundo.cota(objetivo.x, objetivo.z), objetivo.z)
	var giro := Vector2(deg_to_rad(rumbo), deg_to_rad(-inclinacion))
	var destino := suelo + Basis.from_euler(Vector3(giro.y, giro.x, 0)) * Vector3(0, 0, distancia)
	if _viaje:
		_viaje.kill()
	if segundos <= 0.0:
		position = destino
		_giro = giro
		_aplicar()
		return
	giro.x = _giro.x + wrapf(giro.x - _giro.x, -PI, PI)
	_viaje = create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	_viaje.tween_property(self, "position", destino, segundos)
	_viaje.tween_method(func(g: Vector2) -> void:
		_giro = g
		_aplicar(), _giro, giro, segundos)


func _aplicar() -> void:
	rotation = Vector3(_giro.y, _giro.x, 0)


func _altura() -> float:
	return maxf(position.y - mundo.cota(position.x, position.z), 2.0)


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventScreenTouch:
		if e.pressed:
			_dedos[e.index] = e.position
		else:
			_dedos.erase(e.index)
	elif e is InputEventScreenDrag:
		_dos_dedos(e)
	elif _dedos.size() < 2 and e is InputEventMouseMotion and e.button_mask & (MOUSE_BUTTON_MASK_LEFT | MOUSE_BUTTON_MASK_RIGHT):
		_cancelar()
		_giro.x -= e.relative.x * 0.003
		_giro.y = clampf(_giro.y - e.relative.y * 0.003, -1.55, 0.6)
		_aplicar()
	elif e is InputEventMouseButton and e.pressed:
		if e.button_index == MOUSE_BUTTON_WHEEL_UP:
			_avanzar(-basis.z * _altura() * 0.18)
		elif e.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_avanzar(basis.z * _altura() * 0.18)


func _dos_dedos(e: InputEventScreenDrag) -> void:
	if _dedos.size() != 2 or not _dedos.has(e.index):
		_dedos[e.index] = e.position
		return
	var otro: Vector2 = _dedos[_dedos.keys().filter(func(k: int) -> bool: return k != e.index)[0]]
	var antes: float = _dedos[e.index].distance_to(otro)
	var acercar := (e.position.distance_to(otro) - antes) * 0.004
	var mover: Vector2 = (e.position - _dedos[e.index]) * 0.0012
	_dedos[e.index] = e.position
	_avanzar((-basis.z * acercar + Basis(Vector3.UP, _giro.x) * Vector3(-mover.x, 0, -mover.y)) * _altura())


func _process(dt: float) -> void:
	var d := Vector3(
		Input.get_axis("izquierda", "derecha"), Input.get_axis("bajar", "subir"), Input.get_axis("adelante", "atras"))
	if d == Vector3.ZERO:
		return
	var plano := Basis(Vector3.UP, _giro.x) * Vector3(d.x, 0, d.z)
	var vel := clampf(_altura() * 0.9, 12.0, 4000.0) * (3.0 if Input.is_key_pressed(KEY_SHIFT) else 1.0)
	_avanzar((plano + Vector3.UP * d.y * 0.6) * vel * dt)


func _avanzar(paso: Vector3) -> void:
	_cancelar()
	position += paso
	position.x = clampf(position.x, -11000, 11000)
	position.z = clampf(position.z, -15000, 15000)
	position.y = clampf(position.y, mundo.cota(position.x, position.z) + 2.0, 16000)


func _cancelar() -> void:
	if _viaje:
		_viaje.kill()
