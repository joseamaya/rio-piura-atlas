#!/usr/bin/env python3
"""Descarga y audita el drenaje colaborativo de OpenStreetMap en Piura.

Entrada:  consulta Overpass waterway=drain|ditch|canal
Salida:   data/raw/osm_drenaje/overpass.json
          data/raw/osm_drenaje/drenaje_osm.geojson
          data/raw/osm_drenaje/auditoria.json

No publica una capa: solo guarda el insumo y mide su completitud. La lámina de
contexto lo dibuja discontinuo y con aviso de «colaborativo, incompleto».

Uso:
    python3 etl/download_osm_drainage.py
    python3 etl/download_osm_drainage.py --force
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "osm_drenaje"

# Sur, oeste, norte, este. Ventana urbana de Piura, Castilla y Catacaos.
DEFAULT_BBOX = (-5.35, -80.75, -5.05, -80.50)
OVERPASS = "https://overpass-api.de/api/interpreter"
USER_AGENT = "rio-piura-atlas/1.0 (auditoria de drenaje colaborativo)"


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    radius = 6371.0088
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(h))


def query(bbox: tuple[float, float, float, float]) -> str:
    south, west, north, east = bbox
    return (
        "[out:json][timeout:120];"
        'way["waterway"~"^(drain|ditch|canal)$"]'
        f"({south},{west},{north},{east});"
        "out geom;"
    )


def to_geojson(payload: dict, bbox: tuple[float, float, float, float]) -> tuple[dict, dict]:
    features = []
    counts = Counter()
    lengths = Counter()
    names = Counter()
    for element in payload.get("elements", []):
        tags = element.get("tags") or {}
        waterway = tags.get("waterway")
        geometry = element.get("geometry") or []
        if waterway not in {"drain", "ditch", "canal"} or len(geometry) < 2:
            continue
        coords = [[float(p["lon"]), float(p["lat"])] for p in geometry]
        total = sum(
            haversine_km(
                (coords[i][1], coords[i][0]),
                (coords[i + 1][1], coords[i + 1][0]),
            )
            for i in range(len(coords) - 1)
        )
        counts[waterway] += 1
        lengths[waterway] += total
        if tags.get("name"):
            names[tags["name"]] += 1
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": coords},
                "properties": {
                    "osm_id": element.get("id"),
                    "waterway": waterway,
                    "name": tags.get("name"),
                    "tunnel": tags.get("tunnel"),
                    "covered": tags.get("covered"),
                    "intermittent": tags.get("intermittent"),
                    "fuente": "osm-drenaje",
                },
            }
        )
    geojson = {"type": "FeatureCollection", "features": features}
    audit = {
        "consulta": "waterway=drain|ditch|canal",
        "ventana": list(bbox),
        "timestamp_osm": payload.get("osm3s", {}).get("timestamp_osm_base"),
        "tramos": sum(counts.values()),
        "por_tipo": {k: counts[k] for k in sorted(counts)},
        "longitud_km_por_tipo": {k: round(lengths[k], 1) for k in sorted(lengths)},
        "longitud_km_total": round(sum(lengths.values()), 1),
        "tramos_con_nombre": sum(names.values()),
        "nombres": names.most_common(20),
        "advertencia": (
            "Digitalización colaborativa e incompleta; mezcla riego y drenaje "
            "pluvial; no es la red oficial ni un inventario municipal."
        ),
    }
    return geojson, audit


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="sobrescribe archivos existentes")
    parser.add_argument(
        "--bbox",
        default=",".join(str(v) for v in DEFAULT_BBOX),
        help="sur,oeste,norte,este",
    )
    args = parser.parse_args()

    try:
        bbox = tuple(float(v) for v in args.bbox.split(","))
    except ValueError:
        print("bbox inválida: usa sur,oeste,norte,este", file=sys.stderr)
        return 2
    if len(bbox) != 4:
        print("bbox inválida: usa sur,oeste,norte,este", file=sys.stderr)
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    raw = OUT / "overpass.json"
    if raw.exists() and not args.force:
        print(f"ya existe {raw}; usa --force para volver a descargar", file=sys.stderr)
        return 1

    print(f"consultando Overpass · ventana {bbox}")
    response = requests.post(
        OVERPASS,
        data={"data": query(bbox)},
        headers={"User-Agent": USER_AGENT},
        timeout=180,
    )
    response.raise_for_status()
    payload = response.json()
    raw.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    geojson, audit = to_geojson(payload, bbox)
    (OUT / "drenaje_osm.geojson").write_text(
        json.dumps(geojson, ensure_ascii=False), encoding="utf-8"
    )
    (OUT / "auditoria.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"  tramos: {audit['tramos']}")
    for kind, count in audit["por_tipo"].items():
        print(f"  {kind:5s} {count:3d} · {audit['longitud_km_por_tipo'][kind]:6.1f} km")
    print(f"  total: {audit['longitud_km_total']:.1f} km")
    print(f"  con nombre: {audit['tramos_con_nombre']} de {audit['tramos']}")
    print(f"  sello OSM: {audit['timestamp_osm']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
