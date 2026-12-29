# 07 · Solicitudes de información

## Base legal

En Perú, la **Ley N.° 27806 (Transparencia y Acceso a la Información Pública)** obliga
a las entidades del Estado a responder solicitudes de información pública en **diez
días hábiles**, prorrogables por cinco más de forma excepcional. Cualquier persona
puede solicitarla, sin necesidad de justificar el motivo.

Canales: mesa de partes de la entidad, portal `gob.pe` o la Plataforma de Atención al
Ciudadano. Conviene registrar la solicitud con número de expediente.

## Reglas para que funcionen

1. Pedir **datos**, no «información sobre el río».
2. Nombrar el **formato** (CSV, Excel, shapefile, GeoPackage).
3. Delimitar **periodo** y **estaciones**.
4. Pedir **diccionario de campos** y metadatos.
5. Indicar correo para notificaciones.
6. Anotar número de expediente y fecha en la tabla de seguimiento.

## Plantilla · datos hidrológicos (SENAMHI / ANA)

> **Asunto:** Solicitud de acceso a información pública — datos hidrológicos de la
> cuenca del río Piura
>
> Yo, [NOMBRE], identificado con DNI [NÚMERO], con domicilio en [DIRECCIÓN], solicito
> en virtud de la Ley N.° 27806:
>
> 1. Series de caudales medios diarios y niveles de agua de las estaciones
>    [ESTACIÓN 1], [ESTACIÓN 2], [ESTACIÓN 3], para el periodo [AÑO INICIO]–[AÑO FIN],
>    en formato CSV o Excel.
> 2. Diccionario de variables y metadatos de las series (datum, unidad, estado de
>    calidad de cada registro).
> 3. Documento técnico de máximas avenidas vigente para la cuenca, con anexos.
>
> Señalo como domicilio electrónico [CORREO] para las notificaciones.

## Plantilla · cartografía y obras (ANA / PECHP)

> **Asunto:** Solicitud de acceso a información pública — cartografía de la cuenca
> del río Piura
>
> Yo, [NOMBRE], con DNI [NÚMERO], solicito:
>
> 1. Cartografía de inundaciones históricas de 1983 y 1998 en formato shapefile o
>    GeoPackage, con metadatos. (La de 2017 se trabaja con el vector público de
>    Copernicus EMSR199.)
> 2. Inventario de infraestructura hidráulica (diques, bocatomas, canal Daniel
>    Escobar, represa de Poechos) con coordenadas y año de construcción.
> 3. Estudios de batimetría del cauce disponibles, con fecha de levantamiento.
> 4. Informes de operación de la represa de Poechos del periodo 2010–2025.
>
> Domicilio electrónico: [CORREO].

## Plantilla · cuencas ciegas y evacuación (INDECI / Municipalidad)

> **Asunto:** Solicitud de acceso a información pública — cartografía urbana de
> Piura y Castilla
>
> Yo, [NOMBRE], con DNI [NÚMERO], solicito:
>
> 1. Delimitación vectorial de las cuencas ciegas y lagunas de retención de Piura
>    y Castilla, en shapefile o GeoPackage, con escala, fecha de levantamiento,
>    CRS y diccionario de campos.
> 2. Zonas de inundación por desborde fluvial, lluvia local, drenaje insuficiente
>    y escorrentía, separadas por categoría, con el mismo nivel de metadatos.
> 3. Plan de evacuación vigente, con zonas de refugio, rutas y fecha de vigencia,
>    en formato vectorial o PDF georreferenciable.
> 4. Método de elaboración y licencia de reutilización de cada producto.
>
> Domicilio electrónico: [CORREO].

## Pedidos específicos de la auditoría v0.2.1

Estos son los datos que aún no están en el catálogo. No se envían automáticamente:
requieren firma, datos personales y registro de expediente.

| Dato | Entidad | Pedido concreto | Uso |
|---|---|---|---|
| Fecha exacta del pico de 1998 | SENAMHI | Serie de caudales medios diarios y niveles de Puente Sánchez Cerro, 01/01/1998–31/12/1998, con hora del máximo instantáneo | Resolver la discrepancia 12 vs 16 de marzo |
| Duración del episodio de 1983 | SENAMHI | Serie diaria de caudales y niveles, 01/01/1983–31/12/1983 | Documentar duración y volumen |
| La Niña 2023 | SENAMHI / ANA | Informe hidrológico, área y volumen, fechas de formación y desborde | Sustituir la nota de prensa por una medición |
| Vaso de Poechos y eje del canal Daniel Escobar | PECHP / ANA | Shapefile o GeoPackage con metadatos, escala y fecha de levantamiento | Dejar de usar punto y recta de referencia |
| Manchas de 1983 y 1998 | ANA / INDECI | Cartografía vectorial con metadatos y método | Publicar geometrías históricas |
| Informe ENFEN concreto | ENFEN | Edición exacta de los informes 1982-83, 1997-98 y 2017, con páginas | Sustituir la ficha genérica |
| Documento UDEP exacto | Universidad de Piura | Tesis o informe que sustente los picos de 3 200 y 4 424 m³/s | Dejar de usar un handle genérico |

## Pedidos específicos de las fases 2, 2.1 y 2.2

Estos pedidos nacen de la auditoría de fuentes de 2026. No se han enviado: faltan
firma, datos personales y registro de expediente.

| Dato | Entidad | Pedido concreto | Uso |
|---|---|---|---|
| Licencia de PISCOp v3.0 | SENAMHI | Confirmación escrita de la licencia de los NetCDF de PISCOp v3.0 (el artículo es CC BY 4.0 y aclara que el código es GPL 3.0; Figshare declara GPL 3.0+ para el dataset; la licencia del NetCDF no está explícita) | Publicar o no una serie derivada por subcuenca |
| Términos de la API histórica | SENAMHI | Confirmación escrita de si los términos de la web se aplican a la API; si se permite redistribuir el JSON crudo y publicar tablas o series derivadas; leyenda de atribución | Publicar o no las series y sus derivados |
| Licencia y metadatos de INGEMMET | INGEMMET | Licencia aplicable a WFS/WMTS y compatibilidad con un atlas CC BY 4.0; registro ISO 19115 del servicio; escala efectiva de geomorfología; leyenda completa de susceptibilidad; fecha de los registros de peligros | Evaluar geología, geomorfología y susceptibilidad |
| Semántica y licencia de la ZEE Piura | Gobierno Regional de Piura / MINAM | Confirmar qué representa `Nivel_Vuln` en la capa «Peligro Inundación», si la capa de 19 polígonos es la vulnerabilidad, la licencia de la Memoria 2012 y la Ordenanza Regional de aprobación | Evaluar la capa candidata |
| Registro IDEP del servicio de geología | INGEMMET | Registro de metadatos y enlaces WFS/WMTS del servicio `SERV_GEOLOGIA_100K_INTEGRADA` | Trazabilidad del servicio |
| Topobatimetría 2026 | PECHP | Archivo, método, fecha, cobertura y secciones del levantamiento topobatimétrico del río Piura | Superponer batimetría al DEM y documentar capacidad |
| Carta Geológica de Piura | INGEMMET | Hojas 1:100 000 que cubren la cuenca, con metadatos, CRS y licencia; el servicio vectorial ya está localizado, pero falta la licencia compatible | Geología superficial y geomorfología |
| Ejes de canales y diques | ANA / PECHP | Geometrías oficiales de canal Daniel Escobar, Chutuque, drenes, diques y bocatomas, con año y estado | Dejar de usar rectas de referencia |
| Coordenadas de la inspección 2026 | PECHP / ANA | Puntos, mapas y fichas técnicas de Tapa de Cuy, La Niña, Virrilá, puente de Bayóvar y Chutuque | Georreferenciar el registro documental |
| Serie diaria 2017 y 2023 | SENAMHI | Caudales y niveles diarios de Puente Sánchez Cerro y estaciones del Bajo Piura | Comparar con PISCO y con las notas de prensa |
| Serie diaria 1983 y 1998 | SENAMHI | Caudales y niveles diarios, con hora del máximo instantáneo | Resolver la fecha de 1998 y la duración de 1983 |
| Cartografía vectorial 1983/1998 | ANA / INDECI | Manchas oficiales en shapefile o GeoPackage, con metadatos y método | Publicar geometrías históricas |
| Cuencas ciegas vectoriales | INDECI / Municipalidad de Piura / ARCC | Delimitación de cuencas ciegas y lagunas de retención, en shapefile o GeoPackage, con escala, fecha, CRS y método | Capa urbana del módulo ciudad |
| Zonas de inundación urbana | Municipalidad / CENEPRED / ANA | Zonas separadas por categoría (fluvial, pluvial, drenaje, escorrentía), con metadatos | Escenario a escala calle |
| Plan de evacuación vigente | INDECI / Municipalidad | Zonas de refugio, rutas y fecha de vigencia, en vector o PDF georreferenciable | Refugios y rutas; no se publican sin plan |
| Reporte consolidado del evento 26/11/2026 | INDECI / COEN | Informe consolidado con daños, damnificados, sectores y fecha de corte | Sustituir cifras preliminares de prensa |
| Capa de calles inundadas del evento | Municipalidad / INDECI | Polígonos o ejes con escala, fecha y método | Mapa urbano del evento, si se autoriza |
| Coordenadas y ocupación de albergues | Municipalidad / INDECI | Puntos de albergue, capacidad, ocupación y vigencia | Punto de albergue con fuente oficial |
| Shapefiles de cuencas ciegas | Municipalidad / CENEPRED | Las siete cuencas ciegas del distrito de Piura, con metadatos | Capa urbana con escala y método |
| DTM o LiDAR local 1–5 m | Municipalidad / ANIN / ARCC / MVCS | Modelo digital del terreno bare-earth, con fecha, método y cobertura; no un DSM satelital | Depresiones y rutas de escorrentía con topografía real |
| Red de drenaje pluvial oficial | Municipalidad / ANIN / ARCC | Drenes, colectores, canales y estaciones de bombeo, con escala, fecha, CRS y diccionario | Capa de drenaje; dejar de usar OSM como referencia |

## Seguimiento

| # | Entidad | Pedido | Fecha | Expediente | Estado | Respuesta |
|---|---|---|---|---|---|---|
| 1 | SENAMHI | caudales diarios 1983/1998 | — | — | pendiente | — |
| 2 | ANA | cartografía de inundación 1983/1998 | — | — | pendiente | — |
| 3 | PECHP | operación y geometría de Poechos/canal | — | — | pendiente | — |
| 4 | CENEPRED | escenarios de riesgo | — | — | pendiente | — |
| 5 | ANA | informe hidrológico La Niña 2023 | — | — | pendiente | — |
| 6 | ENFEN | informe técnico concreto | — | — | pendiente | — |
| 7 | UDEP | documento exacto de contraste | — | — | pendiente | — |
| 8 | SENAMHI | licencia de PISCOp v3.0 | — | — | pendiente | — |
| 9 | PECHP | topobatimetría 2026 | — | — | pendiente | — |
| 10 | INGEMMET | shapefiles de la Carta Geológica de Piura | — | — | pendiente | — |
| 11 | ANA / PECHP | ejes de canales, diques y bocatomas | — | — | pendiente | — |
| 12 | PECHP / ANA | coordenadas de la inspección de 2026 | — | — | pendiente | — |
| 13 | SENAMHI | series diarias 2017 y 2023 | — | — | pendiente | — |
| 14 | SENAMHI | términos de la API histórica por estación | — | — | pendiente | — |
| 15 | INGEMMET | licencia WFS/WMTS, registro ISO 19115, escala y leyenda | — | — | pendiente | — |
| 16 | Gobierno Regional de Piura / MINAM | semántica de `Nivel_Vuln`, licencia y ordenanza de la ZEE | — | — | pendiente | — |
| 17 | INGEMMET | registro IDEP del servicio de geología | — | — | pendiente | — |
| 18 | INDECI / Municipalidad / ARCC | cuencas ciegas vectoriales de Piura y Castilla | — | — | pendiente | — |
| 19 | Municipalidad / CENEPRED / ANA | zonas de inundación urbana por categoría | — | — | pendiente | — |
| 20 | INDECI / Municipalidad | plan de evacuación vigente | — | — | pendiente | — |
| 21 | INDECI / COEN | reporte consolidado del evento 26/11/2026 | — | — | pendiente | — |
| 22 | Municipalidad / INDECI | capa de calles inundadas del evento | — | — | pendiente | — |
| 23 | Municipalidad / INDECI | coordenadas y ocupación de albergues | — | — | pendiente | — |
| 24 | Municipalidad / CENEPRED | shapefiles de las siete cuencas ciegas | — | — | pendiente | — |
| 25 | Municipalidad / ANIN / ARCC / MVCS | DTM o LiDAR local 1–5 m | — | — | pendiente | — |
| 26 | Municipalidad / ANIN / ARCC | red de drenaje pluvial oficial | — | — | pendiente | — |

Actualizar esta tabla al enviar y al recibir cada respuesta.
