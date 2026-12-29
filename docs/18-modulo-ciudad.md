# 18 · Módulo ciudad: Piura y Castilla

Actualizado: 2026-11-27.

Este documento fija el alcance del módulo ciudad. La regla no cambia: **si no hay
fuente, no se dibuja**. El módulo es divulgativo y documental; no es un mapa de
riesgo, no emite alertas y no publica rutas de evacuación.

## 1. Decisión

Se abre un módulo de ciudad para **Piura y Castilla**, a escala documental, con
fuentes públicas y sin geometría nueva. El nivel ciudad deja de estar fuera del
alcance, pero solo en su forma documental: las capas urbanas siguen bloqueadas
hasta que exista un vector oficial con escala, fecha, método y licencia.

La página publicada es `/ciudad`. No se agrega un segundo visor interactivo: la
lámina usa texto, fuentes y una figura de contexto generada por el ETL. El mapa
interactivo de la cuenca sigue siendo `/mapa`.

## 2. Qué publica el módulo

1. Las **cuatro categorías** de inundación que separa INDECI 2009: desborde
   fluvial, lluvia local, drenaje insuficiente y escorrentía desde zonas
   adyacentes.
2. Una explicación de **cuenca ciega** y de por qué no se dibuja.
3. La **mancha de 2017** como contexto, con su escala y sus límites.
4. Una tabla de **lo que falta**: cuencas ciegas, zonas de inundación urbana y
   evacuación, con el custodio de cada dato.
5. Enlaces a las fuentes y a los canales oficiales.

## 3. Qué no publica

- Polígonos de cuencas ciegas propios o digitalizados sin control.
- Zonas de inundación urbana a escala calle.
- Rutas, refugios o zonas de evacuación.
- Un mapa base de calles o teselas externas.
- Un modelo hidráulico propio.

`CONTRIBUTING.md` ya excluye pronósticos, alertas y recomendaciones de evacuación.
El módulo no cambia esa regla.

## 4. Fuentes y ámbito

El campo opcional `ambito` de `data/sources.yml` declara el alcance de una fuente:
`cuenca`, `ciudad`, `regional` o `nacional`. No es una jerarquía de calidad; es el
ámbito en el que la fuente puede usarse sin exagerar su escala.

| Fuente | Ámbito | Qué sostiene en el módulo |
|---|---|---|
| `indeci-piura-castilla-2009` | `ciudad` | Cuatro categorías, drenaje, cuencas ciegas y 1983/1998 |
| `copernicus-ems-emsr199` | `cuenca`, `ciudad` | Mancha observada de marzo de 2017 |
| `siar-piura` | `cuenca`, `ciudad` | Caudal de 1983 y contexto hidrológico |
| `siar-evaluacion-200` | `cuenca`, `ciudad` | Caudal y fecha de 1998; discrepancia 12/16 de marzo |
| `hydrorivers` | `cuenca`, `ciudad` | Red derivada ~500 m en la figura |
| `osm-lugares` | `cuenca`, `ciudad` | Nodos de localidad de Piura, Castilla y Catacaos |
| `ana-zee-piura` | `regional` | Por qué la capa de peligro de la ZEE no se publica |
| `zee-piura-memoria-2012` | `regional` | Metodología y escala de la ZEE |
| `ingemmet-susceptibilidad-inundacion-vector` | `nacional` | Por qué la susceptibilidad 1:1 000 000 no es un mapa urbano |
| `sigrid-piura-peligros-inundacion` | `ciudad` | Mapas PDF de peligros; evidencia documental |

## 5. Las cuatro categorías

INDECI 2009 separa fenómenos que no deben mezclarse:

1. **Inundación por desborde fluvial:** el río sale de su cauce.
2. **Inundación por precipitación local:** la lluvia se acumula en la ciudad.
3. **Acumulación por drenaje insuficiente:** la red pluvial no evacua.
4. **Escorrentía procedente de zonas adyacentes:** el agua llega desde fuera.

Una sola capa de «inundación» mezclaría causas y escalas distintas. El módulo las
presenta por separado y no crea una capa unificada.

## 6. Cuencas ciegas

Una cuenca ciega es una depresión urbana sin salida superficial. El agua se
acumula hasta infiltrarse, evaporarse o bombearse. En una ciudad plana, cualquier
depresión puede funcionar como cuenca ciega.

INDECI 2009 delimita cuencas ciegas y lagunas de retención en los planos 1–16.
El estudio menciona que elaboró *shapes*, pero no los publica. Los planos son PDF
o JPG, no están georreferenciados de forma directa y el documento no declara una
licencia de reutilización. Por eso el atlas no las dibuja.

Para incorporarlas haría falta una de estas dos vías:

- vectores oficiales de INDECI, la Municipalidad Provincial de Piura o ARCC, con
  escala, fecha, CRS y método; o
- una reconstrucción documentada con puntos de control, error (RMSE) y aviso
  visible, marcada como `interpretacion`.

La primera es preferible. La segunda solo se acepta si el método se puede
explicar y reproducir.

## 7. La figura de contexto

`etl/build_ciudad.py` genera `web/public/data/ciudad-contexto.jpg` y su JSON de
metadatos. La figura compone capas ya publicadas:

- mancha de 2017 (Copernicus EMSR199, AOI10);
- red hídrica derivada de HydroRIVERS, dibujada discontinua para no sugerir un
  eje oficial;
- nodos de localidad de OpenStreetMap.

Ventana: `(-80.85, -5.43, -80.52, -5.14)`. No es un límite administrativo ni un
área urbana oficial. La figura no crea geometría nueva.

La mancha se detiene al sur del casco urbano y aparece fragmentada. Eso no
significa que la ciudad no se haya inundado: significa que el vector EMSR199 no
resuelve la inundación urbana, ni la pluvial, ni la de drenaje. La figura lo dice
de forma visible.

## 8. Datos que faltan y custodios

| Dato | Custodio probable | Uso |
|---|---|---|
| Vectores de cuencas ciegas | INDECI / Municipalidad / ARCC | capa urbana |
| Zonas de inundación urbana | Municipalidad / CENEPRED / ANA | escenario calle |
| Plan de evacuación vigente | INDECI / Municipalidad | refugios y rutas; no se publican sin plan |
| Topografía local y batimetría | Municipalidad / PECHP / MVCS | modelo hidráulico, fuera del alcance actual |
| Serie diaria de caudales 2017/2023 | SENAMHI / ANA | comparación hidrológica |

Las solicitudes se registran en `docs/07-solicitudes.md` y en la tabla de
pendientes de `docs/08-pendientes.md`.

## 9. Compuertas para una fase 2 cartográfica

Una capa urbana solo entra si cumple todo:

1. La fuente es oficial o la reconstrucción está documentada.
2. Declara escala, fecha, CRS y método.
3. La licencia permite publicar el dato o un derivado.
4. La geometría es válida y se puede recortar sin inventar.
5. La capa no mezcla las cuatro categorías.
6. La página muestra el límite de escala y la fecha de vigencia.
7. `check_data.py` y las pruebas pasan.

Si falta una, la capa queda como documento o como `pendiente`, no como geometría.

## 10. Criterios de cierre de esta fase

- `/ciudad` publica las cuatro categorías separadas y una fuente por afirmación.
- La página declara que no es un mapa de riesgo ni una guía de evacuación.
- No se agregó geometría nueva.
- La figura de contexto es reproducible desde `etl/build_ciudad.py`.
- `check_data.py`, las pruebas Python y `npm run verify` pasan.
- La página tiene captura real en escritorio y móvil.
- La línea pluvial publica tabla de eventos, figura de límites y lámina; no agrega
  geometría urbana ni capa interactiva.
- `docs/01`, `docs/08`, `docs/12`, `docs/20` y `README.md` reflejan el módulo y la
  línea pluvial.

## 11. Línea pluvial (2026-12-06)

Se abre la línea de inundaciones pluviales dentro del módulo, documentada en
`docs/20`. Publica:

- un capítulo `#lluvia` con la pregunta «por qué Piura se inunda aunque el río no
  se desborde»;
- una tabla de eventos que separa lluvia, caudal, desborde y causa;
- una figura de límites que compara la pendiente urbana (0,4 ‰) con el error del
  DEM (< 4 m);
- una lámina de contexto con relieve, drenaje colaborativo de OpenStreetMap,
  mancha de 2017 y ciudades.

No agrega geometría urbana nueva ni una capa interactiva. No dibuja cuencas
ciegas, depresiones, rutas de escorrentía ni zonas de riesgo. La razón está en
`docs/20`: el DEM es un DSM de 30 m, la malla de trabajo es ~143 m, la malla
interactiva ~467 m y el error vertical supera la pendiente urbana. Sin un DTM o
LiDAR local, un mapa de depresiones sería un artefacto.

Las compuertas de la sección 9 siguen vigentes. Las fuentes nuevas
(`imerg-final-v07`, `ghsl-built-s`, `osm-drenaje`, `arcc-plan-drenaje-2022`,
`arcc-avance-drenaje-2023`, `anin-drenaje-2026`, `anin-comunicado-2026-07`,
`contraloria-informe-001-2025-oci`, `cenepred-evar-piura-2017`,
`cenepred-evar-castilla-2017`, `munipiura-plan-operaciones-2024-2026`,
`udep-drenaje-pluvial-2025`, `senamhi-idf-peru`) están en `data/sources.yml` y
en `LICENSES/DATOS.md`.

La ficha `arcc-plan-drenaje-2022` se amplió con la fecha de emisión
(18/11/2022), los tres volúmenes y la cadena contractual. El plan de 2022 **no es
el proyecto vigente**: la ANIN amplió el ámbito a Catacaos y reorganizó la
solución en 52 sistemas y 10 paquetes (CUI 2667637), con viabilidad en junio de
2026. El capítulo `#lluvia` publica un recuadro que separa ambos objetos y no suma
sus cifras.

## 12. Registro

- 2026-11-27: se abre el módulo documental de Piura y Castilla. Se publica
  `/ciudad`, se genera la figura de contexto y se declaran los tres vacíos:
  cuencas ciegas, zonas de inundación urbana y evacuación.
- 2026-11-27: el evento de lluvias extremas del 26–27/11 se documenta en
  `/evento/2026-11` y `docs/19-evento-2026-11.md`. El módulo ciudad aporta el
  marco de cuatro categorías; el evento no agrega geometría ni rutas.
- 2026-12-06: se abre la línea pluvial (`docs/20`). Se publican el capítulo
  `#lluvia`, la tabla de eventos, la figura de límites y la lámina de contexto;
  se añaden diez fuentes. No se agrega geometría urbana nueva.
