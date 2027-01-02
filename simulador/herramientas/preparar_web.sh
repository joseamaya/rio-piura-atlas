#!/usr/bin/env bash
# Deja exportar/web/ listo para GitHub Pages. NO publica nada.
set -euo pipefail
cd "$(dirname "$0")/.."
W="$PWD/exportar/web"
mkdir -p "$W"
touch exportar/.gdignore        # que Godot no importe ni empaquete la exportación anterior
rm -f "$W"/*.import
registro="$(mktemp)"; trap 'rm -f "$registro"' EXIT
godot --headless --export-release Web "$W/index.html" >"$registro" 2>&1 || { cat "$registro"; exit 1; }
if grep -E 'ERROR|SCRIPT ERROR' "$registro"; then echo "La exportación dio errores"; exit 1; fi
godot --headless --path . --script herramientas/generar_licencias.gd -- "$W/licencias.html"
touch "$W/.nojekyll"
# La situación va fuera del paquete: el sitio copia encima la versión de Git en cada despliegue.
cp situacion.json "$W/situacion.json"
# Nada de solo-local puede salir en la versión pública.
if grep -aqE 'datos/(hoy|escenarios)[a-z.]*' "$W/index.pck"; then echo "ALTO: el paquete lleva datos de solo uso local"; exit 1; fi
if find "$W" -size +99M | grep .; then echo "ALTO: archivo por encima del límite de GitHub (100 MB)"; exit 1; fi
if grep -rlE "$HOME" "$W"; then echo "ALTO: rutas personales en la exportación"; exit 1; fi
du -sh "$W"
# Paquetes para adjuntar a un release de GitHub: la web y la copia de OpenStreetMap (ODbL 4.6).
python3 - "$PWD" <<'PY'
import hashlib, json, sys, zipfile
from pathlib import Path
raiz = Path(sys.argv[1])
ficha = raiz / "publicacion.json"
p = json.loads(ficha.read_text())
def empaquetar(nombre, archivos):
    destino = raiz / "exportar" / nombre
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for origen, dentro in archivos:
            info = zipfile.ZipInfo(dentro, (2017, 3, 27, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, origen.read_bytes())
    print(f"{destino.relative_to(raiz)}: {destino.stat().st_size / 1e6:.0f} MB")
    return hashlib.sha256(destino.read_bytes()).hexdigest()
web = sorted(x for x in (raiz / "exportar/web").iterdir() if x.is_file())
p["sha256"] = empaquetar(p["archivo"], [(x, x.name) for x in web])
osm = sorted((raiz / "datos_origen/osm").glob("*.json"))
empaquetar("simulador-osm.zip", [(x, x.name) for x in osm] + [(raiz / "LICENCIAS.md", "LICENCIAS.md")])
ficha.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n")
PY
echo "Lista en exportar/. No se ha publicado nada."
