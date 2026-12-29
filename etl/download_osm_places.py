#!/usr/bin/env python3
"""Descarga los nodos de localidad de OpenStreetMap que rotula el atlas.

Entrada:  Overpass, por identificador de nodo (NODOS)
Salida:   data/raw/lugares_osm.json

Las coordenadas no se escriben a mano: `build_layers.py` las lee de este archivo
y `check_data.py` comprueba que lo publicado coincida con él.

Uso:
    python3 etl/download_osm_places.py --force
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "lugares_osm.json"
OVERPASS = "https://overpass-api.de/api/interpreter"
USER_AGENT = "rio-piura-atlas/1.0 (nodos de localidad)"

# Rótulo del atlas → nodo OSM. Cura Mori es un distrito: se usa su capital,
# Cucungará, porque OSM no tiene un nodo de localidad con el nombre del distrito.
NODOS = {
    "Piura": 272379571,
    "Castilla": 3285242971,
    "Catacaos": 320109749,
    "Chulucanas": 320030135,
    "Tambogrande": 1588558260,
    "Morropón": 2507483632,
    "Sechura": 2505711675,
    "Paita": 6486650875,
    "La Unión": 2610809567,
    "Cura Mori": 3285241339,
    "Huarmaca": 2917011131,
    "Salitral": 2683591317,
    "Canchaque": 2684176241,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="vuelve a descargar")
    args = parser.parse_args()
    if OUT.exists() and not args.force:
        print(f"ya existe {OUT}; usa --force para actualizar")
        return 0

    ids = ",".join(str(i) for i in NODOS.values())
    response = requests.post(
        OVERPASS,
        data={"data": f"[out:json][timeout:60];node(id:{ids});out;"},
        headers={"User-Agent": USER_AGENT},
        timeout=90,
    )
    response.raise_for_status()
    nodos = {e["id"]: e for e in response.json().get("elements", [])}
    faltan = [nombre for nombre, i in NODOS.items() if i not in nodos]
    if faltan:
        print(f"OSM no devolvió: {', '.join(faltan)}", file=sys.stderr)
        return 1

    payload = {
        "fuente": "osm-lugares",
        "licencia": "ODbL 1.0 · © OpenStreetMap contributors",
        "consultado": date.today().isoformat(),
        "lugares": {
            nombre: {
                "nodo_osm": i,
                "nombre_osm": nodos[i].get("tags", {}).get("name"),
                "place": nodos[i].get("tags", {}).get("place"),
                "lon": nodos[i]["lon"],
                "lat": nodos[i]["lat"],
            }
            for nombre, i in NODOS.items()
        },
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(NODOS)} nodos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
