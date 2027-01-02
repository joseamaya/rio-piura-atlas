# Licencias y atribuciones

Revisadas el 30/12/2026 en las páginas oficiales enlazadas. No es asesoría legal.

| Qué | Licencia | Obligación y cómo se cumple |
|---|---|---|
| Código (`scripts/`, `shaders/`, `escenas/`, `herramientas/`) | [MIT](LICENSE) | conservar el aviso |
| Datos de [OpenStreetMap](https://www.openstreetmap.org/copyright) | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | atribuir, avisar de la licencia y compartir igual |
| [Google Open Buildings v3](https://sites.research.google/gr/open-buildings/) | CC BY 4.0 u ODbL 1.0, a elección; aquí **ODbL 1.0** | atribuir y compartir igual |
| [Google Open Buildings 2.5D Temporal](https://sites.research.google/gr/open-buildings/temporal/) | CC BY 4.0 u ODbL 1.0, a elección; aquí **ODbL 1.0** | atribuir; deriva de datos Copernicus Sentinel |
| [Copernicus EMS, EMSR199](https://mapping.emergency.copernicus.eu/activations/EMSR199/) | reutilización con atribución (© Unión Europea) | citar la activación ([DOI](https://doi.org/10.2905/JRC.GKDVN10)) |
| [Copernicus DEM GLO-30](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) | libre con aviso obligatorio | aviso de datos modificados, abajo |
| [Copernicus Sentinel-1](https://dataspace.copernicus.eu/) (29/12 y 23/11/2026) | libre con atribución | aviso de datos modificados, abajo |
| Motor Godot y bibliotecas | MIT y otras | textos completos en `licencias.html` de la versión web |

## Avisos

- Contiene información de OpenStreetMap, © colaboradores de OpenStreetMap, disponible bajo la
  Open Database License (ODbL) 1.0.
- Contiene información de Google Open Buildings v3 y 2.5D Temporal v1, usada bajo la ODbL 1.0.
  La capa temporal aprovecha datos Copernicus Sentinel (2016-2023) procesados por la ESA.
- Contiene información de Copernicus Emergency Management Service (© Unión Europea), EMSR199.
- Contiene datos modificados de Copernicus Sentinel (2026), procesados para este proyecto.
- Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH
  2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.

Ninguna de estas entidades respalda este trabajo ni responde por él.

## Base de datos derivada (ODbL 4.4 y 4.6)

La capa de edificios une OpenStreetMap con Google Open Buildings. Esa base derivada
(`edificios.bin`, `tanques.bin`, `pistas.bin`, `pistas.json`, `suelo.png.bin`, `arboles.bin` y la parte de `mascaras.png.bin` y `meta.json` que sale
de esas fuentes) se ofrece bajo **ODbL 1.0**, no bajo MIT. Para obtenerla sin costo:

- el método completo está en `herramientas/` (`preparar_datos.py`, `edificios.py`, `pistas.py`, `extraer_google.py`);
- la copia de OpenStreetMap usada, sin etiquetas de contacto, se adjunta como `simulador-osm.zip` al
  [release](https://github.com/joseamaya/rio-piura-atlas/releases) de la versión publicada;
- los archivos de Google se descargan de las rutas que indica el `README.md`.

## Lo que no se redistribuye

El estudio de INDECI y CONIDA (2022) no indica licencia de reutilización. Ni el PDF ni los mapas
digitalizados (`datos/escenarios*`) van en Git ni en la versión web.
