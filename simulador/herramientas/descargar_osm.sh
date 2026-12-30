#!/usr/bin/env bash
# Consulta de OpenStreetMap usada en el prototipo. La copia del 30/12/2026 (01:05 UTC) va en un release:
# volver a ejecutarla trae datos más nuevos y cambia los conteos.
set -euo pipefail
destino="${1:?uso: descargar_osm.sh <carpeta de destino>}"
mkdir -p "$destino"
B="-5.402,-80.760,-5.158,-80.570"
q() { curl -fsS -m 170 -A 'osm-prototype/0.1' --data-urlencode "data=$2" -o "$destino/$1" https://overpass-api.de/api/interpreter; }
q edificios.json "[out:json][timeout:160];(way[building]($B);relation[building]($B););out body geom;"
q entorno.json "[out:json][timeout:160];(way[highway]($B);way[waterway]($B);way[natural]($B);relation[natural]($B);node[natural=tree]($B);way[man_made=dyke]($B);node[place]($B);way[landuse]($B);way[leisure~\"park|pitch\"]($B););out body geom;"
