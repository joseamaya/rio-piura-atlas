# 20 · Línea de inundaciones pluviales

Actualizado: 2026-12-06.

Este documento fija el alcance de la línea de inundaciones pluviales del atlas. La
pregunta que abre es concreta: **¿por qué se inundan sectores de Piura durante
lluvias intensas, incluso cuando el río Piura no se desborda?** La línea complementa
el objetivo del proyecto —explicar la cuenca y sus inundaciones— y no lo sustituye.

La regla no cambia: **si no hay fuente, no se dibuja; si el dato no sostiene la
escala, no se publica como resultado**. La línea es documental y analítica. No es un
modelo hidráulico, no es un mapa de riesgo y no es un sistema de alerta.

## 1. Decisión

Se abre una línea de **inundación pluvial y de drenaje** dentro del módulo
`/ciudad`, con tres productos:

1. una lectura de eventos que separa lluvia, caudal, desborde y causa;
2. una lámina de contexto urbano que muestra lo que se sabe y lo que no;
3. una figura de límites que explica por qué el DEM actual no permite dibujar
   depresiones ni rutas de escorrentía.

No se agrega un segundo visor ni una capa urbana nueva. Las capas interactivas
solo entran cuando exista un vector oficial con escala, fecha, CRS, método y
licencia, o cuando una reconstrucción documentada supere las compuertas de
`docs/18`.

## 2. Qué ya existe

- `/ciudad` publica las cuatro categorías de INDECI 2009: desborde fluvial,
  precipitación local, drenaje insuficiente y escorrentía desde zonas adyacentes
  (`web/src/pages/ciudad.astro`).
- `/evento/2026-11` registra el evento del 26–27/11/2026 y declara que no se
  confirma un desborde del río en esas fechas; el de Tambogrande es del 26/12
  (`docs/19`).
- `data/sources.yml` reúne las fuentes; `etl/check_data.py` impide que una capa
  publicada use una fuente bloqueada.
- La mancha de 2017 es la única geometría oficial de inundación. No resuelve el
  casco urbano, el drenaje ni la lluvia local.
- El DEM es Copernicus GLO-30: un **DSM** de 30 m, con malla de trabajo ~143 m y
  malla interactiva ~467 m. No es un DTM bare-earth ni un LiDAR local.

## 3. Fenómenos que no se mezclan

| Fenómeno | Causa | Dato que lo sostiene | Dato que no lo sostiene |
|---|---|---|---|
| Fluvial | El río o un cauce sale de su lecho | Caudal, nivel, mancha observada, informe hidrológico | Lluvia local, drenaje urbano |
| Pluvial | La lluvia se acumula en calles y depresiones | Intensidad y duración, topografía local, registro de anegamientos | Caudal del río, mancha de la llanura |
| Drenaje insuficiente | La red pluvial no evacua | Inventario y capacidad del drenaje, reportes de fallas | Lluvia sola, desborde fluvial |
| Escorrentía | El agua llega desde zonas adyacentes o quebradas | Cartografía de quebradas, modelo de flujo, registros | Lluvia local sola |
| Mixto | Coexisten dos o más causas | Lectura conjunta de lluvia, caudal y drenaje | Una sola capa de «inundación» |

Una sola capa de «inundación» mezclaría causas y escalas. El atlas las presenta
por separado y, cuando no puede separarlas, declara «mixto» o «no concluyente».

## 4. La limitación central: el DEM no sirve para la ciudad

Números que el atlas puede sostener:

- Producto: Copernicus DEM GLO-30, un DSM que incluye edificios, infraestructura
  y vegetación.
- Precisión vertical absoluta: **< 4 m LE90**; relativa: **< 2 m**.
- Malla de trabajo: **~143 m**; malla interactiva: **~467 m**.
- Pendiente media de la cuenca: **8,7 ‰**; últimos 130 km: **0,4 ‰**.

En 1 km, la ciudad baja ~0,4 m. El DEM puede errar hasta 4 m. **La señal
topográfica urbana es menor que el error del dato.** Por eso no se publican:

- mapa de depresiones urbanas;
- rutas de escorrentía;
- índice de susceptibilidad por pendiente;
- afirmaciones del tipo «esta calle se inunda porque está en una depresión»
  basadas solo en este DEM.

La figura de límites de `/ciudad` muestra esta comparación. Es una figura
didáctica, no un mapa.

## 5. Datos reutilizables y límites

| Fuente | Qué aporta | Límite | Uso |
|---|---|---|---|
| `indeci-piura-castilla-2009` | Cuatro categorías, drenaje, cuencas ciegas, planos 1–16 | PDF/JPG, sin shapefiles; sin licencia explícita | Documental |
| `ana-tratamiento-cauce-2014` | Estudio del cauce; cita clave sobre 1998 | PDF, CC BY-NC-ND; sin GIS | Documental |
| `siar-piura`, `siar-evaluacion-200` | Caudales de 1983 y 1998 | Sin serie diaria; discrepancia de fecha | Dato medido citado |
| `copernicus-ems-emsr199` | Mancha oficial de 2017 | 1:76–80k; no resuelve el casco urbano | Contexto |
| `senamhi-historico-estaciones` | Precipitación diaria 1961–2015 | Sin licencia abierta; no cubre 2017/2023 | ETL local, no publicar |
| `senamhi-pisco` | Grilla 0,1° diaria 1981–2025 | Licencia en disputa; 10 km | No publicar |
| `pechp-hidrometeorologia-diaria` | Reportes diarios 2015–2026 | Sin API estable ni licencia clara | Documental |
| `senamhi-umbrales-piura-2026` | Umbrales por estación | No es pronóstico ni caudal actual | Contexto |
| `cenepred-plan-grd-piura-2023-2030` | Siete cuencas ciegas del distrito | Sin shapefile verificado | Documental |
| `munipiura-plan-contingencia-2023-2025` | Albergues, rutas y responsabilidades | Plan no vigente 2026; sin shapefiles | Documental |
| `lund-sediment-2024` | Modelo 1D; calibración 2017 con 3 468 m³/s | Tesis, no artículo; no es decisión oficial | Académico |
| `ana-zee-piura`, `ingemmet-*` | Peligro/susceptibilidad | Licencia no comercial o semántica ambigua | Bloqueadas |

## 6. Fuentes nuevas

| Fuente | Resolución / periodo | Licencia | Uso | Decisión |
|---|---|---|---|---|
| `imerg-final-v07` | 0,1° (~10 km), 30 min, 1998–2025 | Abierta con atribución; confirmar EOSDIS | Contexto de lluvia 2017/2023 | Evaluar; no publicar hasta confirmar |
| `ghsl-built-s` | 100 m, 1975–2030 | CC BY 4.0 | Superficie construida | Evaluar; no es impermeabilidad |
| `osm-drenaje` | Variable; consulta 2026 | ODbL 1.0 | Auditoría de drenaje; lámina | Usar con aviso; no es red oficial |
| `arcc-plan-drenaje-2022` | Urbana; presentado 27/10/2022, emitido 18/11/2022 | Documento público; citar | Plan Maestro en 3 volúmenes; 3 sistemas; sin shapefiles | Documental; no es la obra |
| `arcc-avance-drenaje-2023` | Urbana; 2023 | Documento público; citar | 21 sistemas, 50 intervenciones, S/ 2 612 M | Documental; avance, no el plan |
| `anin-drenaje-2026` | Urbana; 2026 | Documento público; citar | CUI 2667637: 52 sistemas, 10 paquetes, 7 621,23 ha | Documental; proyecto vigente |
| `anin-comunicado-2026-07` | Cuenca / ciudad; 2026 | Documento público; citar | El Plan Maestro no es habilitante; el proyecto es el CUI 2667637 | Documental |
| `contraloria-informe-001-2025-oci` | Cuenca / ciudad; 2025 | Documento público; citar | Plan concluido el 18/11/2022; procura detenida en enero de 2025 | Documental |
| `cenepred-evar-piura-2017` | Urbana; 1:35 000 | Documento público; citar | Peligro pluvial y fluvial | Documental |
| `cenepred-evar-castilla-2017` | Urbana; 1:35 000 | Documento público; citar | Peligro pluvial y fluvial | Documental |
| `munipiura-plan-operaciones-2024-2026` | Provincia; 2024–2026 | Documento público; citar | Cuencas ciegas | Documental |
| `udep-drenaje-pluvial-2025` | ~47 ha; 2025 | CC BY-ND 4.0 | IDF y drenaje del cercado | Citar; no derivar |
| `senamhi-idf-peru` | Punto; 1–24 h | Documento público; sin licencia abierta | Contexto de intensidad | Citar; no publicar como capa |

No se usan para capas publicadas: FABDEM (CC BY-NC-SA 4.0), INGEMMET (no
comercial), ZEE Piura (sin licencia), mapas de CENEPRED/INDECI/ARCC/ANIN sin
permiso de reutilización, ni figuras de UDEP (CC BY-ND).

El **Plan Maestro de 2022 no es el proyecto vigente**. La ANIN amplió el ámbito a
Catacaos y reorganizó la solución en 52 sistemas y 10 paquetes (CUI 2667637), con
viabilidad en junio de 2026. El plan de 2022 es evidencia documental; el proyecto
de 2026 es el objeto de inversión. No se presentan como equivalentes ni se suman
sus cifras.

## 7. Qué se puede demostrar

### A. Verificable y publicable ahora, sin geometría nueva

1. **Lectura de eventos.** Compara lluvia, caudal, desborde y causa para 1983,
   1998, 2017, 2023 y 2026. Es el producto central. La cita de ANA 2014 sobre
   1998 es la evidencia más directa: la ciudad se inundó por lluvia local y
   drenes insuficientes, mientras el encauzamiento de 4 000 m³/s protegía de los
   desbordes. La fuente consigna 4 424 m³/s de pico y, a la vez, esa protección;
   la tensión se deja visible y no se promedia.
2. **Figura de límites.** Pendiente vs. error del DEM; explica por qué no se
   dibujan depresiones ni rutas.
3. **Auditoría del drenaje disponible.** INDECI 2009, OSM, ARCC 2022 y ANIN 2026:
   qué existe, qué no y por qué no se publica como red oficial.
4. **Inventario documental de puntos críticos y cuencas ciegas.** Nombres y
   números de las fuentes oficiales, sin polígonos.

### B. Verificable con una fuente nueva

5. **Cambio de superficie construida (GHSL).** km² construidos en 1975–2030 en
   la ventana urbana. Se reporta como «superficie construida estimada», no como
   impermeabilidad.
6. **Serie diaria de lluvia IMERG para 2017/2023.** Contexto de episodio, no
   prueba de anegamiento.
7. **Curvas IDF de SENAMHI o UDEP.** Solo como cita y contexto; no se reproducen
   ni se calculan periodos de retorno propios sin serie subdiaria local.

### C. Solo permite hipótesis; no se publica como resultado

8. Mapa de depresiones topográficas.
9. Rutas de escorrentía o acumulación de flujo.
10. Índice de susceptibilidad pluvial sin calibración.
11. Atribución causal «la impermeabilización causó la inundación».

### D. Fuera de alcance

12. Modelo hidrológico/hidráulico (HEC-HMS, HEC-RAS, IBER, SWMM).
13. Mapa de riesgo, alerta temprana, pronóstico.
14. Rutas y refugios de evacuación.
15. Reportes ciudadanos sin protocolo de moderación.

## 8. Integración en el sitio

### Fase 1 — documental y analítica

- Capítulo `#lluvia` en `/ciudad`: «La ciudad que se inunda sin desborde».
- Tabla de eventos en `#eventos`, con caudal, desborde, causa y fuente.
- Figura de límites (pendiente vs. error del DEM).
- Lámina `pluvial-contexto.jpg` con relieve, drenaje colaborativo, mancha 2017 y
  ciudades. Sin geometría nueva.
- Nota «Qué no se puede afirmar».

No se añade un ítem al menú principal. El capítulo se enlaza desde `/ciudad` y
desde el pie.

### Fase 2 — capas conmutables, solo si pasan compuertas

Grupo «Ciudad y lluvia» en `/mapa`, con:

- superficie construida GHSL (100 m), marcada como derivada;
- drenaje colaborativo OSM, marcado como incompleto;
- puntos críticos documentados, marcados como documentales;
- mancha 2017, ya existente.

No se añaden capas si los datos publicados superan el presupuesto de 2 MB.

### Fase 3 — datos oficiales

Drenaje oficial, cuencas ciegas, LiDAR/DTM y manchas históricas. Cada capa
cumple las compuertas de `docs/18`: fuente oficial o reconstrucción documentada,
escala, fecha, CRS, método, licencia, geometría válida y categoría única.

### Reportes ciudadanos (futuro)

No se implementan ahora. El sitio es estático y no tiene backend. Si se decide
hacerlo, se usa un formulario externo o una plantilla de GitHub Issue, con
moderación previa, ubicación redondeada a 50 m, sin datos personales y con una
capa separada, marcada «no oficial». Nunca se mezcla con observaciones oficiales
ni se usa para alertas o evacuación.

## 9. Archivos y módulos

| Archivo | Cambio |
|---|---|
| `data/sources.yml` | Fichas nuevas de la línea pluvial |
| `LICENSES/DATOS.md` | Licencia de cada fuente nueva |
| `etl/download_osm_drainage.py` | Descarga y auditoría del drenaje OSM |
| `etl/build_pluvial.py` | Lámina de contexto y metadatos |
| `etl/check_data.py` | `check_pluvial()` y contrato de la lámina |
| `etl/tests/test_pluvial.py` | Contrato de la lámina y sus fuentes |
| `web/src/pages/ciudad.astro` | Capítulo `#lluvia`, tabla, figura y estilos de la lámina |
| `web/src/layouts/Base.astro` | Enlace en el pie; no en el menú |
| `web/tests/e2e/ciudad.spec.ts` | Prueba del capítulo y la tabla |
| `docs/02`, `docs/04`, `docs/08`, `docs/12`, `docs/13`, `docs/18` | Estado, fuentes y compuertas |
| `README.md` | Estado y páginas |

## 10. Prioridad y dependencias

| Prioridad | Trabajo | Dependencia | Riesgo |
|---|---|---|---|
| P0 | Este documento y las fichas de fuente | Ninguna | Bajo |
| P0 | Tabla de eventos y figura de límites | Fuentes ya catalogadas | Medio: separar causa |
| P1 | Auditoría OSM drenaje y lámina de contexto | Overpass y ODbL | Medio: datos cambiantes |
| P1 | Superficie construida GHSL | Descarga y licencia CC BY 4.0 | Bajo/medio |
| P2 | Serie IMERG 2017/2023 | Earthdata y licencia | Medio: 10 km |
| P2 | Solicitudes oficiales | Instituciones | Alto: pueden no llegar |
| P3 | Capas oficiales en `/mapa` | Datos y compuertas | Alto |
| P3 | Reportes ciudadanos | Protocolo y backend | Alto |

## 11. Riesgos

**Científicos.** DSM vs. DTM; error vertical mayor que la pendiente urbana; malla
de 143/467 m; lluvia de 10 km; atribución confundida; fuentes históricas
discrepantes; correlación no causal; 2026 preliminar.

**Técnicos.** Sitio estático; nuevas dependencias ETL; GHSL/IMERG pesados;
Overpass inestable; DEM fuera de Git; presupuesto de 2 MB; CI determinista.

**De licenciamiento.** SENAMHI sin licencia abierta; PISCO en disputa; INGEMMET
no comercial; ZEE sin licencia; FABDEM CC BY-NC-SA; CENEPRED/INDECI/ARCC/ANIN sin
licencia explícita; UDEP CC BY-ND; OSM ODbL share-alike; IMERG/GHSL/WorldCover/
SoilGrids CC BY 4.0.

## 12. Compuertas de publicación

Una capa pluvial solo entra si cumple todo:

1. La fuente es oficial o la reconstrucción está documentada.
2. Declara escala, fecha, CRS y método.
3. La licencia permite publicar el dato o un derivado.
4. La geometría es válida y se puede recortar sin inventar.
5. La capa no mezcla las cuatro categorías.
6. La página muestra el límite de escala, la fecha y la advertencia de no uso
   operativo.
7. `check_data.py` y las pruebas pasan.

Si falta una, la capa queda como documento o como `pendiente`, no como geometría.

## 13. Registro

- 2026-12-06: se abre la línea. Se publican el capítulo `#lluvia`, la tabla de
  eventos, la figura de límites y la lámina de contexto. Se añaden diez fuentes.
  No se agrega geometría urbana nueva ni una capa interactiva.
