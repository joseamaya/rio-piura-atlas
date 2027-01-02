# Simulador · río Piura y cuencas ciegas

> Parte del [Río Piura Atlas](../README.md). Se publica en <https://joseamaya.github.io/rio-piura-atlas/simulador/>
> desde un release, mientras `publicacion.json` diga `"publicar": true`. Fuentes registradas en `data/sources.yml`:
> `copernicus-ems-emsr199`, `copernicus-dem-30`, `osm-simulador-2017`, `google-open-buildings-v3` y
> `google-open-buildings-temporal`.

Prototipo **divulgativo**: una ciudad 3D hecha con datos abiertos, con la situación actual del río y de las
cuencas ciegas (foto fija y fechada) y, para comparar, el agua que el satélite observó en marzo de 2017. **No es un pronóstico, una alerta
ni un modelo hidráulico**: no calcula por dónde iría el agua. Los escenarios de 50 y 100 años
que puede mostrar son de un estudio de INDECI y CONIDA, no un cálculo propio.

## Abrir

```bash
godot --path simulador      # desde la raíz del atlas
```

Los demás comandos se ejecutan dentro de `simulador/`. Necesita Godot 4.7 y la carpeta `datos/` (no va en Git). Para regenerarla:

```bash
python3 -m venv .venv && .venv/bin/pip install -r herramientas/requirements.txt
.venv/bin/python herramientas/extraer_google.py huellas
.venv/bin/python herramientas/extraer_google.py temporal
.venv/bin/python herramientas/preparar_datos.py
.venv/bin/python herramientas/escenarios_indeci.py   # opcional: escenarios de estudio
.venv/bin/python herramientas/comprobar.py
```

La copia de OpenStreetMap usada va en `datos_origen/osm/` y se distribuye como `simulador-osm.zip` en un
release; la consulta está en `herramientas/descargar_osm.sh`.
`preparar_datos.py` lee los vectores EMSR199 del atlas (`--atlas`), el relieve
del laboratorio Blender (`--dem`) y `datos_origen/`. Los datos de Google no van en Git
(1,3 GB): `datos_origen/google/905_buildings.csv.gz`, de
`gs://open-buildings-data/v3/polygons_s2_level_4_gzip/`, y las nueve teselas
`904a4_2017_06_30/*.tif` que cubren el recorte, de
`gs://open-buildings-temporal-data/v1/geotiffs/`, en `datos_origen/google/temporal_2017/`.
Capturas de prueba: `godot --path . -- --capturas=$PWD/capturas`.

**Controles:** arrastrar para mirar, WASD y Q/E para volar, rueda para acercar,
Mayús para ir más rápido, 1–6 para cambiar de vista.

## Qué es dato y qué es ilustración

| Elemento | Procedencia | Límite |
|---|---|---|
| Mancha del 26 y 30/03/2017 | Copernicus EMSR199, AOI10, vectores sin simplificar | Escala 1:80 000; sin profundidad ni duración |
| Relieve | Copernicus DEM GLO-30 (30 m), malla de ~143 m suavizada | Incluye techos y árboles; no sirve para deducir escorrentía |
| Calles, agua, usos de suelo | OpenStreetMap (ODbL), consulta del 30/12/2026 UTC | Los actuales, no los de 2017 |
| 26 332 edificios | OpenStreetMap | Cobertura desigual |
| 197 555 edificios | Huellas de Google Open Buildings v3 | Detección automática: hay omisiones, falsos positivos y casas unidas |
| Detectado en 2017 (162 776) | Google Open Buildings 2.5D Temporal, 30/06/2017 | Detalle real de ~4 m; no detectar una casa no prueba que no existiera |
| Altura de edificios | 105 de OSM, 162 669 estimadas por Google (2017), 61 113 **supuestas** en 3,2 m | Ver abajo |
| Asfalto o tierra en las pistas | Etiqueta `surface` de OpenStreetMap | Sin etiqueta se dibuja asfalto, aunque puede no serlo |
| Colores, ventanas, puertas, ladrillo, calaminas, tanques de agua, veredas, líneas de pista, surcos, orillas y cielo | **Ilustrativo** | Ningún dato dice cómo es cada casa |
| Curva de puentes, ancho de pistas, canales y del río aguas abajo | **Ilustrativo** | |
| Llano gris alrededor del mapa | **Ilustrativo** | Solo tapa el vacío: no hay datos ahí |
| Árboles | Nodos e hileras de OSM; los demás, colocados al azar dentro de zonas arboladas de OSM | Posición **ilustrativa** |

## Cómo se unen los edificios

Son elecciones propias, no de las fuentes (`herramientas/edificios.py`):

- OpenStreetMap manda: se descarta la huella de Google que lo pisa en más del 10 %.
- De Google se acepta confianza ≥ 0,75, o menor si la capa de 2017 ve edificio
  (presencia ≥ 0,5), con al menos 12 m². Google estima en 0,813 el umbral para una
  precisión del 80 % en esta celda, así que **se aceptan más errores a cambio de cobertura**.
- «Detectado en 2017» significa presencia media ≥ 0,3 dentro de la huella.
- Alturas estimadas: mediana dentro de la huella, limitada a 2,4–30 m. En una prueba con
  100 edificios que traen altura o pisos en OSM (pisos × 3 m), la diferencia media absoluta
  fue de 3,2 m, con tendencia a sobrestimar 1,4 m. Son sobre todo edificios
  grandes o institucionales, no casas.

A más de unos 2,6 km solo se dibujan los techos y los edificios de 7 m o más, sin sombras.
Más allá de 9 km los edificios se ven pintados en el suelo, siempre con los de 2017.
En una Intel UHD 770, a 1600 × 831, la vista del centro pasó de 26–30 ms a 16 ms por cuadro.

## Calidad de imagen

«Calidad alta» añade sombra ambiental, sombras suaves y bordes más limpios. Si el equipo pasa unos
3 segundos por encima de 45 ms por cuadro, baja sola a la normal; lo que elija la persona se respeta. En teléfonos
empieza en normal. Los datos dibujados son los mismos en las dos.

Medido el 30/12/2026 en una Intel UHD 770, a 1600 × 831, en siete vistas (el equipo tenía otra carga, así que es orientativo):
versión anterior 12–18 ms por cuadro, normal 12–23 ms, alta 18–33 ms.
Para repetirlo: `godot --path . --disable-vsync -- --calidad=<carpeta> [--normal]`.

De cerca las pistas son geometría propia (`herramientas/pistas.py`); a más de 1 km las pinta el terreno.

## Cómo se evita confundirla con la situación actual

- **Paleta:** suelo, cultivos y río van apagados para que lo más vivo sea la inundación, también con daltonismo; el naranja no se
  usa para otra cosa en la vista de 2017, y las leyendas llevan el color tal como se ve en pantalla, no el del código.
- La inundación de 2017 va en **naranja rayado**, un color de mapa y no de agua, aunque el resto se vea realista; el río, los canales y las
  lagunas, en azul. Cada zona lleva su rótulo con la fecha.
- Cada vista explica qué se ve. En Catacaos no hay mancha a menos de unos 2 km del centro: lo azul es el río
  y unas lagunas de OpenStreetMap. No prueba que el pueblo no se inundara.
- El aviso rojo y las marcas de agua dicen «No es lo que pasa hoy».

## Lo que la mancha no muestra

- El agua llegó a la Plaza de Armas de Piura el 27/03/2017
  ([El Comercio](https://elcomercio.pe/peru/mes-desborde-rio-piura-inundo-ciudad-417267-noticia/),
  [Actualidad Ambiental](https://www.actualidadambiental.pe/desborde-de-rio-piura-llego-hasta-a-plaza-de-armas-y-el-amazonas-se-encuentra-en-alerta-roja/)).
  El producto satelital **no** delimitó agua allí. Sin mancha no significa sin inundación.
- Al norte de la línea rosada el satélite no analizó nada en este producto.
- En el recorte hay 3,7 km² (unión de fechas). La mayor parte de la mancha de 2017
  está más al sur, fuera del recorte.

## Escenarios de estudio (solo local)

Fuente: INDECI y CONIDA, 2022, «Elementos expuestos y peligro por inundación fluvial en el
tramo del río Piura puente Avelino Cáceres hasta el puente Grau»
([SIGRID, documento 18988](https://sigrid.cenepred.gob.pe/sigridv3/documento/18988)). El PDF va en
`datos_origen/indeci_2022/estudio.pdf` y necesita `pdfimages` (poppler).

| Escenario | Caudal en Sánchez Cerro | Comparación |
|---|---|---|
| 50 años | 2 925 m³/s | pico de 2017: 3 468 |
| 100 años | 4 453 m³/s | pico de 1998: 4 424 |

- Es una **digitalización propia** de mapas en imagen, por sus marcas de coordenadas y colores.
  Cada píxel mide unos 11 m. El cauce encaja con el río de OpenStreetMap con 0–4 m de desfase
  medio (coincidencia de áreas de 0,61 y 0,64, porque el cauce modelado y el actual no tienen el mismo ancho).
- Los rótulos y líneas impresos en el mapa se rellenan con el color vecino. En 0,5 km² el mapa
  de 50 años marca agua y el de 100 no: viene del estudio o de la lectura del color.
- **Puede exagerar:** el estudio inunda parte de la ciudad desde 900 m³/s (5 años). En diciembre de
  2026 pasaron unos 2 000 m³/s sin que se localizaran reportes de desborde del río en la ciudad
  (hasta el 30/12, 8:10 a. m.). Por eso **se omiten los mapas de 5 a 25 años**.
- **Puede quedarse corto:** en 2017 el agua llegó a la Plaza de Armas y el escenario de 50 años
  apenas moja el entorno de la catedral.
- Fuera del tramo, los bordes rectos son el límite del cálculo, no del agua.
- El PDF no trae licencia de reutilización: la exportación web excluye `datos/escenarios*`.

## Situación actual: río y cuencas ciegas

Es la vista con la que arranca. Lee `situacion.json`, una foto fija que se escribe con
`herramientas/situacion_hoy.py` copiando a mano avisos y reportes con su `id` de `data/sources.yml`.
En la web ese archivo va fuera del paquete: el despliegue copia la versión de Git, así que actualizar la
situación **no** exige exportar de nuevo ni crear otro release. Si falta, se abre la vista de 2017.

- **Río:** caudales con hora y centros poblados que nombra SENAMHI. Se retira sola cuando vence el aviso.
- **Cuencas ciegas (morado):** las siete que gestiona la Municipalidad de Piura, de las que cinco se ubican por el
  nombre del sector en OpenStreetMap, más Ignacio Merino y El Chilcal. Sin polígono público, no se dibuja su área.
- **Otros sectores con agua (turquesa):** con la fecha del reporte. Estos dos grupos se quedan al vencer el aviso.
- **Radar (azul vivo):** agua nueva del 29/12/2026 frente al 23/11, interpretación propia sin verificar en campo.

Los rótulos se acomodan solos para no pisarse; si no hay sitio queda el punto y el nombre vuelve al acercarse.
Prueba: `godot --path . --resolution 1600x831 -- --hoy=<carpeta>`; con `--ahora=<hora Unix>` antes, simula el vencimiento.

## Por qué no simula un desborde

Se probó el 30/12/2026 (`herramientas/prueba_relieve.py`): marcar las zonas bajas conectadas
al río según el relieve disponible. Con 1 m sobre el nivel del río señala unos 122 km²,
cuando el satélite delimitó unos 3 km² en las celdas comparadas, y solo el 2 % de lo marcado
coincide. La distancia al río discrimina mejor (AUC 0,93) que la altura (0,74). La mancha de
2017 no incluye el centro de Piura, así que ese 2 % es pesimista, pero no cambia la conclusión.
El relieve (~143 m) no ve diques, defensas ni calles. No se dibuja ese resultado.

## Atribución

Los avisos obligatorios y la licencia de cada fuente están en [LICENCIAS.md](LICENCIAS.md). El código es
MIT; la base de edificios derivada de OpenStreetMap y Google es ODbL 1.0.

## Versión web

Exportar (necesita las plantillas web de Godot 4.7.2 y los archivos de `datos/`):

```bash
herramientas/preparar_web.sh
```

El script exporta, añade `licencias.html`, se detiene si encuentra datos de solo uso local y crea en `exportar/`
los dos archivos para un release: `simulador-web.zip` y `simulador-osm.zip`. También anota la suma SHA-256 en
`publicacion.json`.

Abrirla en <http://127.0.0.1:8765> (no funciona abriendo el archivo directamente):

```bash
python3 -m http.server 8765 --bind 127.0.0.1 -d exportar/web
```

- `exportar/` no va a Git. El archivo mayor pesa 59 MB, por debajo del límite de 100 MB de GitHub.
- `edificios.bin` va comprimido por trozos con zlib y se lee por partes, con barra de avance.
- La marca con la fecha de los datos se repite sobre la escena para que siga en una
  captura recortada.
- En teléfonos los textos se agrandan y se pide usarlo en horizontal. Se probó con
  emulación táctil de Chrome, no en un teléfono real, ni en Firefox o Safari.
- La página lleva `noindex`. Desde el 02/01/2027 el menú del atlas la enlaza, por decisión del responsable del
  proyecto: hay que mantener los avisos visibles y `situacion.json` al día.

### Lista de publicación

- [x] Atribuciones y licencias revisadas (30/12/2026).
- [ ] Pasó la crecida: sin aviso rojo o naranja de SENAMHI para el río Piura en la ciudad.
- [ ] Probada en un teléfono real, en Firefox y en Safari.
- [ ] Decidir si se quita `noindex` (en `export_presets.cfg` y `generar_licencias.gd`).
- [x] Ejecutar `comprobar.py` y `preparar_web.sh`.
- [x] Crear en GitHub el release que indica `publicacion.json` (`version`) y adjuntar los dos zip.
- [x] Poner `"publicar": true` y fusionar a `main`.
- [x] Enlazar `/simulador/` desde el atlas (menú y pie, mientras `publicar` sea `true`).

Para retirarlo basta con volver a `"publicar": false` y fusionar: el siguiente despliegue ya no lo incluye.
