# 01 · Alcance

## Preguntas que el atlas debe responder

1. ¿Dónde nace y por dónde pasa el río Piura?
2. ¿Por qué no llega al mar en un año normal?
3. ¿Qué pasó en 1983, 1998 y 2017?
4. ¿Qué obras existen y qué hacen?
5. ¿Qué zonas están expuestas y por qué?

Cada pregunta tiene una respuesta **visual** y una **ficha de fuente**. Si una
pregunta no se puede responder con datos verificables, se responde con un «no hay
dato público» explícito.

## Escalas

| Nivel | Alcance | Qué se puede afirmar | Dato mínimo |
|---|---|---|---|
| Cuenca | 1:100 000 – 1:150 000 | divisoria, subcuencas, red, pendientes, obras mayores | ANA 1:100k + DEM de trabajo ~140 m (origen GLO-30) |
| Valle | 1:10 000 – 1:25 000 | llanura, diques, bocatomas, ancho de cauce | cartografía 1:25k, imágenes, batimetría |
| Ciudad | 1:1 000 – 1:5 000 | calles afectadas, cotas locales | levantamiento local y modelo hidráulico |

El atlas se compromete con el **nivel cuenca** y el **nivel valle**. El nivel ciudad
se publica como **módulo documental** (`/ciudad`) para Piura y Castilla: explica
las cuatro categorías de inundación y declara los vacíos, pero no dibuja cuencas
ciegas, zonas de inundación urbana ni rutas de evacuación. Las capas urbanas solo
entran con dato oficial, escala, licencia y socio institucional.

## Dentro del alcance

- Mapa base con relieve real y límites oficiales.
- Red hídrica, subcuencas y obras mayores (represa y canal como geometría
  esquemática; diques y bocatomas solo si hay dato público).
- Cortes transversales calculados del DEM, con la fuente declarada.
- Escenarios **históricos** de inundación documentados.
- Módulo documental de ciudad para Piura y Castilla: cuatro categorías de
  inundación, cuencas ciegas y evacuación como vacíos declarados, sin geometría
  urbana nueva.
- Lectura documental y analítica de inundaciones pluviales: tabla de eventos que
  separa lluvia, caudal, desborde y causa, figura de límites del DEM y lámina de
  contexto. No publica depresiones, rutas de escorrentía ni un mapa de riesgo.
- Registro documental de eventos recientes, con fuentes oficiales, fecha de
  revisión y sin geometría nueva.
- Fichas de fuente navegables desde cada capa.
- Versión accesible (texto alternativo, navegación por teclado, contraste).

## Fuera del alcance (por ahora)

- Pronóstico y alerta temprana.
- Modelamiento hidráulico propio (HEC-RAS / IBER).
- Datos en tiempo real.
- Recomendaciones de evacuación o de ingeniería.
- Cartografía urbana de cuencas ciegas, zonas de inundación o rutas de evacuación
  sin fuente oficial.
- Mapas de depresiones o rutas de escorrentía derivados de un DSM de 30 m: el
  error vertical supera la pendiente urbana.

## Criterios de éxito de la fase 1

- Una persona sin formación técnica entiende, en menos de 10 minutos, por qué el río
  no llega al mar.
- Toda capa visible tiene fuente consultable en dos clics.
- El sitio funciona en móvil y sin conexión rápida (< 2 MB de carga inicial).
- Se puede citar una versión concreta.

## Público y tono

Divulgativo. Frases cortas, una idea por pantalla, sin jerga sin glosario. Las cifras
van con su fuente y su fecha; la incertidumbre se dice, no se esconde.
