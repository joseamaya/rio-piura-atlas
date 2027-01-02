extends SceneTree
## Escribe licencias.html: avisos de los datos y textos de Godot y sus bibliotecas.
## Uso: godot --headless --path . --script herramientas/generar_licencias.gd -- <salida.html>

const DATOS := [
	["OpenStreetMap", "https://www.openstreetmap.org/copyright", "Contiene información de OpenStreetMap, © colaboradores de OpenStreetMap, disponible bajo la Open Database License (ODbL) 1.0. Consulta del 30/12/2026 UTC."],
	["Google Open Buildings v3", "https://sites.research.google/gr/open-buildings/", "Huellas de edificios detectadas automáticamente, usadas bajo la ODbL 1.0."],
	["Copernicus Sentinel-1 (29/12/2026 y 23/11/2026)", "https://dataspace.copernicus.eu/", "Contiene datos modificados de Copernicus Sentinel (2026). Análisis propio del agua nueva, sin verificar en campo."],
	["Google Open Buildings 2.5D Temporal v1", "https://sites.research.google/gr/open-buildings/temporal/", "Presencia y altura de edificios en 2017, usadas bajo la ODbL 1.0. Aprovecha datos Copernicus Sentinel (2016-2023) procesados por la ESA."],
	["Copernicus EMS, EMSR199", "https://mapping.emergency.copernicus.eu/activations/EMSR199/", "Contiene información de Copernicus Emergency Management Service (© Unión Europea), activación EMSR199, área 10 (Piura)."],
	["Copernicus DEM GLO-30", "https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM", "Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved."],
]


func _init() -> void:
	var h := "<!doctype html>\n<html lang=\"es\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><meta name=\"robots\" content=\"noindex\"><title>Licencias · Piura 2017</title><style>body{font:16px/1.55 system-ui,sans-serif;max-width:46rem;margin:0 auto;padding:1.5rem;color:#1d2a30;background:#f7f5ef}a{color:#1a5f7a}h2{margin-top:2rem}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.8rem}summary{cursor:pointer;padding:.3rem 0}</style></head><body>\n"
	h += "<p><a href=\"index.html\">← Volver a la recreación</a></p><h1>Licencias y atribuciones</h1><p><strong>Recreación divulgativa de marzo de 2017. No es un pronóstico ni una alerta.</strong> Ninguna de las entidades citadas la respalda.</p><h2>Datos</h2><ul>"
	for d: Array in DATOS:
		h += "<li><a href=\"%s\">%s</a>: %s</li>\n" % [d[1], d[0], d[2].xml_escape()]
	h += "</ul><p>La capa de edificios une OpenStreetMap y Google Open Buildings. Esa base derivada se ofrece bajo la <a href=\"https://opendatacommons.org/licenses/odbl/1-0/\">ODbL 1.0</a>; el método está en <a href=\"https://github.com/joseamaya/rio-piura-atlas/tree/main/simulador\">el repositorio del atlas</a> y la copia de OpenStreetMap usada, en <a href=\"https://github.com/joseamaya/rio-piura-atlas/releases\">sus versiones publicadas</a>.</p>"
	h += "<h2>Programa</h2><p>El código de esta recreación usa la licencia MIT.</p><details><summary>Texto de la licencia</summary><pre>%s</pre></details>" % FileAccess.get_file_as_string("res://LICENSE").xml_escape()
	h += "<h2>Motor Godot</h2><p>Hecho con <a href=\"https://godotengine.org/license/\">Godot Engine</a>.</p><details open><summary>Licencia de Godot</summary><pre>%s</pre></details>" % Engine.get_license_text().xml_escape()
	h += "<h3>Bibliotecas incluidas en Godot</h3><details><summary>Autoría por componente</summary><pre>"
	for c: Dictionary in Engine.get_copyright_info():
		h += "\n" + str(c.name).xml_escape() + "\n"
		for p: Dictionary in c.parts:
			for a: String in p.copyright:
				h += "  © " + a.xml_escape() + "\n"
			h += "  Licencia: " + str(p.license).xml_escape() + "\n"
	h += "</pre></details>"
	var textos := Engine.get_license_info()
	for k: String in textos:
		h += "<details><summary>%s</summary><pre>%s</pre></details>\n" % [k.xml_escape(), str(textos[k]).xml_escape()]
	h += "</body></html>\n"
	var ruta: String = OS.get_cmdline_user_args()[0]
	var f := FileAccess.open(ruta, FileAccess.WRITE)
	if f == null:
		push_error("No se pudo escribir " + ruta)
		quit(1)
		return
	f.store_string(h)
	f.close()
	print("licencias: ", textos.size(), " textos")
	quit()
