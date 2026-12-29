#!/usr/bin/env python3
"""Construye las capas web del atlas a partir de los datos crudos.

Entrada:  data/raw/{limits,network,water}.json  y el DEM del laboratorio de modelos
Salida:   data/processed/*.geojson  y  web/public/data/*

Uso:
    python3 etl/build_layers.py
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
import shapefile
from PIL import Image, ImageDraw, ImageFont
from pyproj import Transformer
from shapely import set_precision
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, mapping, shape
from shapely.ops import transform, unary_union
from shapely.validation import explain_validity

try:  # Ejecución como módulo (`python -m etl.build_layers`)
    from etl.topology import (
        Tolerances,
        as_polygonal,
        audit_components,
        directed_hausdorff_sampled,
        fidelity_metrics,
        geodesic_area_km2,
        inspect_geometry,
        metric_area_km2,
        repair_to_polygonal,
        to_metric_crs,
    )
except ModuleNotFoundError:  # Ejecución directa (`python etl/build_layers.py`)
    from topology import (
        Tolerances,
        as_polygonal,
        audit_components,
        directed_hausdorff_sampled,
        fidelity_metrics,
        geodesic_area_km2,
        inspect_geometry,
        metric_area_km2,
        repair_to_polygonal,
        to_metric_crs,
    )

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
WEB = ROOT / "web" / "public" / "data"
DEM_PATH = Path(os.environ.get("PIURA_DEM", ROOT.parent / "blender/projects/piura/data/dem.npz"))

RELIEF_W = 3072
EMSR = RAW / "emsr199"
FLOOD_MIN_AREA_M2 = 5_000
FLOOD_SIMPLIFY_M = 25

# Trazo de referencia Poechos → Curumuy. No es el eje oficial: la ficha pública
# del PECHP documenta 54 km y 70 m³/s, pero no publica el eje. Se dibuja recto,
# punteado y marcado como interpretación; no se inventa un meandro.
CANAL_DANIEL_ESCOBAR = [
    (-80.5036, -4.6686),  # dique de Poechos (PECHP)
    (-80.5350, -4.7600),
    (-80.5750, -4.8550),
    (-80.6100, -4.9500),
    (-80.6302, -5.0283),  # Curumuy
]
POECHOS_DIQUE = (-80.5036, -4.6686)

FLOOD_AOIS = [
    {
        "id": "AOI10",
        "carpeta": "aoi10_piura",
        "zona": "Piura, Catacaos y La Unión",
    },
    {
        "id": "AOI11",
        "carpeta": "aoi11_parachique",
        "zona": "Parachique y llanura baja",
    },
]

# Los atributos del vector son la fuente directa para fecha y sensor. El PDF v2
# de AOI10 declara Sentinel-1A, pero el DBF del mismo producto declara Radarsat
# (26/03) y Cosmo-SkyMed (30/03). Se usan los atributos del vector y se advierte
# la discrepancia en la ficha.
SENSOR_LABELS = {
    "Radarsat Ultra-Fine Beam imagery": "Radarsat Ultra-Fine Beam",
    "Cosmo-Skymed 3-15m Stripmap imagery": "Cosmo-SkyMed 3-15m Stripmap",
}
MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)

FIG_BBOX = (-81.18, -6.12, -80.30, -5.06)


def round_ring(ring, nd=5):
    return [[round(x, nd), round(y, nd)] for x, y in ring]


def rdp(points, tol):
    """Ramer–Douglas–Peucker; conserva el cierre si el anillo viene cerrado."""
    closed = len(points) > 2 and points[0] == points[-1]
    if closed:
        points = points[:-1]
    if len(points) < 3:
        return points + [points[0]] if closed else points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        x1, y1 = points[i]
        x2, y2 = points[j]
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1e-12
        best, idx = -1.0, i
        for k in range(i + 1, j):
            d = abs(dy * (points[k][0] - x1) - dx * (points[k][1] - y1)) / n
            if d > best:
                best, idx = d, k
        if best > tol:
            keep[idx] = True
            stack += [(i, idx), (idx, j)]
    out = [p for p, k in zip(points, keep) if k]
    return out + [out[0]] if closed else out


def write(name, obj):
    for base in (OUT, WEB):
        base.mkdir(parents=True, exist_ok=True)
        path = base / name
        path.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
    size = (OUT / name).stat().st_size / 1e3
    print(f"  {name:24s} {size:7.0f} kB")


def feature(geom, props):
    return {"type": "Feature", "geometry": geom, "properties": props}


def build_limits():
    data = json.loads((RAW / "limits.json").read_text(encoding="utf-8"))
    basin = _geom_from_record(data)
    if basin is None or not basin.is_valid:
        detail = explain_validity(basin) if basin is not None else "geometría vacía"
        raise SystemExit(f"limits.json: la cuenca no es válida: {detail}")

    cuenca = feature(
        _json_geom(basin, nd=data.get("precision_decimales", 7)),
        {
            "nombre": "Cuenca del río Piura",
            "area_km2": data["area_km2"],
            "area_fuente_km2": data.get("area_fuente_km2"),
            "fuente": "ana-subcuencas",
            "escala": "1:100 000",
            "codigo": data.get("code"),
            "metodo": "geometría ANA simplificada una vez; área geodésica",
        },
    )
    subs = []
    for s in data["subbasins"]:
        geom = _geom_from_record(s)
        if geom is None or not geom.is_valid:
            detail = explain_validity(geom) if geom is not None else "geometría vacía"
            raise SystemExit(f"limits.json: subcuenca {s['name']} no es válida: {detail}")
        es_bajo = s["name"] == "Bajo Piura"
        subs.append(
            feature(
                _json_geom(geom, nd=s.get("precision_decimales", 7)),
                {
                    "nombre": s["name"],
                    "area_km2": s["area_km2"],
                    "area_fuente_km2": s.get("area_fuente_km2"),
                    "origen": s.get("origen"),
                    "fuente": "bajo-piura-derivado" if es_bajo else "ana-subcuencas",
                    "metodo": (
                        "derivada de ANA antes de simplificar; reconciliación topológica"
                        if es_bajo
                        else "ANA simplificada y reconciliada topológicamente"
                    ),
                },
            )
        )
    write("cuenca.geojson", feature_collection([cuenca]))
    write("subcuencas.geojson", feature_collection(subs))
    return basin


def feature_collection(features):
    return {"type": "FeatureCollection", "features": features}


def _round_coords(coords, nd=5):
    if not coords:
        return coords
    if isinstance(coords[0], (int, float)):
        return [round(float(v), nd) for v in coords]
    return [_round_coords(c, nd) for c in coords]


def _only_polygons(geom):
    """Extrae Polygon/MultiPolygon de una geometría, sin líneas ni puntos."""
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    if geom.geom_type == "MultiPolygon":
        return list(geom.geoms)
    parts = []
    if hasattr(geom, "geoms"):
        for child in geom.geoms:
            parts.extend(_only_polygons(child))
    return parts


def _json_geom(geom, nd: int = 5):
    """Geometría GeoJSON redondeada, conservando agujeros y multipartes."""
    if geom.geom_type not in {"Polygon", "MultiPolygon"}:
        parts = _only_polygons(geom)
        if not parts:
            raise ValueError("la geometría no contiene polígonos")
        geom = parts[0] if len(parts) == 1 else MultiPolygon(parts)
    return {
        "type": geom.geom_type,
        "coordinates": _round_coords(mapping(geom)["coordinates"], nd),
    }


def _geom_from_record(record, label: str = "registro"):
    """Reconstruye Polygon/MultiPolygon sin reparar en silencio.

    Si el registro es inválido, el build se detiene con el motivo. Una reparación
    automática solo puede ocurrir en el ETL que produce el registro, no aquí.
    """
    if not record:
        return None
    try:
        polygons = record.get("polygons")
        if polygons:
            parts = [
                Polygon(p["ring"], p.get("holes") or [])
                for p in polygons
                if p.get("ring")
            ]
        elif record.get("ring"):
            parts = [Polygon(record["ring"], record.get("holes") or [])]
        else:
            return None
        if not parts:
            return None
        component_audit = audit_components(
            parts,
            label,
            Tolerances(),
            allow_repair=False,
        )
        errors = [f for f in component_audit.findings if f.severity == "error"]
        if errors:
            detail = "; ".join(f.message() for f in errors)
            raise SystemExit(f"{label}: componentes inválidos o solapados: {detail}")
        for finding in component_audit.findings:
            if finding.severity == "warning":
                print(f"  aviso: {label}: {finding.message()}")
        if component_audit.compound_geometry is None:
            note = (
                component_audit.compound_audit.note
                if component_audit.compound_audit
                else "sin geometría compuesta"
            )
            raise SystemExit(f"{label}: no se pudo construir la geometría: {note}")
        return as_polygonal(component_audit.compound_geometry)
    except SystemExit:
        raise
    except Exception as exc:
        raise SystemExit(f"{label}: no se pudo reconstruir la geometría: {exc}") from exc


def _line_parts(geom):
    """Extrae las componentes LineString de una intersección."""
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [geom]
    if geom.geom_type in {"MultiLineString", "GeometryCollection"}:
        out = []
        for child in geom.geoms:
            out.extend(_line_parts(child))
        return out
    return []


def point_in_ring(x, y, ring):
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i - 1]
        x2, y2 = ring[i]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            inside = not inside
    return inside


def build_rivers():
    net = json.loads((RAW / "network.json").read_text(encoding="utf-8"))
    limits = json.loads((RAW / "limits.json").read_text(encoding="utf-8"))
    basin = _geom_from_record(limits)
    if basin is None:
        raise SystemExit("limits.json no contiene la cuenca para recortar la red")
    feats = []
    for seg in net["rivers"]:
        if seg["upland"] < 150 or len(seg["coords"]) < 2:
            continue
        line = LineString(seg["coords"])
        clipped = line.intersection(basin)
        parts = [p for p in _line_parts(clipped) if p.length > 1e-8]
        for n, part in enumerate(parts):
            simplified = part.simplify(0.0004, preserve_topology=True)
            coords = [
                [round(x, 5), round(y, 5)]
                for x, y in simplified.coords
            ]
            # La simplificación y el redondeo pueden duplicar puntos consecutivos.
            dedup = [coords[0]]
            for point in coords[1:]:
                if point != dedup[-1]:
                    dedup.append(point)
            if len(dedup) < 2:
                continue
            props = {
                "aporte_km2": seg["upland"],
                "orden": seg["order"],
                "fuente": "hydrorivers",
                "metodo": "intersección exacta con la cuenca ANA; simplificado a 0.0004°",
            }
            if len(parts) > 1:
                props["parte"] = n + 1
            feats.append(feature({"type": "LineString", "coordinates": dedup}, props))
    write("red_hidrica.geojson", feature_collection(feats))


def build_water():
    data = json.loads((RAW / "water.json").read_text(encoding="utf-8"))
    feats = []
    for b in data["bodies"]:
        if b.get("manual"):
            continue
        nombre = b.get("name") or "(sin nombre)"
        geom = _geom_from_record(b, f"water.json: {nombre}")
        if geom is None:
            continue
        if not geom.is_valid or geom.is_empty:
            detail = explain_validity(geom)
            raise SystemExit(f"water.json: cuerpo {nombre} inválido: {detail}")
        simplified = geom.simplify(0.0005, preserve_topology=True)
        if not simplified.is_valid or simplified.is_empty:
            raise SystemExit(
                f"water.json: cuerpo {nombre}: la simplificación produjo una "
                f"geometría inválida: {explain_validity(simplified)}"
            )
        feats.append(
            feature(
                _json_geom(simplified),
                {
                    "nombre": b["name"] or "Cuerpo de agua sin nombre",
                    "area_km2": b["area_km2"],
                    "intermitente": b["intermittent"],
                    "fuente": "osm-agua",
                    "metodo": "OSM; polígono simplificado conservando agujeros",
                },
            )
        )
    write("agua.geojson", feature_collection(feats))


# Nodos de localidad de OpenStreetMap, no centroides de distrito. Las coordenadas
# se leen de data/raw/lugares_osm.json (etl/download_osm_places.py): escribirlas a
# mano dejó Castilla ~5 km al oeste de Piura y Cura Mori a ~9 km de su capital.
LUGARES = [
    ("Piura", "ciudad", 1, False),
    ("Castilla", "ciudad", 2, False),
    ("Catacaos", "ciudad", 2, False),
    ("Chulucanas", "ciudad", 1, False),
    ("Tambogrande", "ciudad", 2, False),
    ("Morropón", "ciudad", 2, False),
    ("Sechura", "ciudad", 2, False),
    ("Paita", "ciudad", 2, True),
    ("La Unión", "ciudad", 3, False),
    ("Cura Mori", "ciudad", 3, False),
    ("Huarmaca", "ciudad", 3, False),
    ("Salitral", "ciudad", 3, False),
    ("Canchaque", "ciudad", 3, False),
]


def build_places():
    nodos = json.loads((RAW / "lugares_osm.json").read_text(encoding="utf-8"))["lugares"]
    feats = []
    for nombre, tipo, jerarquia, fuera in LUGARES:
        nodo = nodos[nombre]
        props = {
            "nombre": nombre,
            "tipo": tipo,
            "jerarquia": jerarquia,
            "fuente": "osm-lugares",
            "nodo_osm": nodo["nodo_osm"],
            "metodo": "nodo de localidad OSM; coordenada aproximada",
        }
        if nombre == "Cura Mori":
            props["nota"] = "distrito rotulado en su capital, Cucungará"
        if fuera:
            props["fuera_cuenca"] = True
        coords = [round(nodo["lon"], 5), round(nodo["lat"], 5)]
        feats.append(feature({"type": "Point", "coordinates": coords}, props))
    write("lugares.geojson", feature_collection(feats))


def _polygonal(geom):
    """Devuelve solo la parte poligonal de una geometría validada."""
    if geom is None:
        return None
    if geom.geom_type in {"Polygon", "MultiPolygon"}:
        return geom
    if geom.geom_type == "GeometryCollection":
        parts = [g for g in geom.geoms if g.geom_type in {"Polygon", "MultiPolygon"}]
        if not parts:
            return None
        return unary_union(parts)
    return None


def _iso_date(value) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    text = str(value).strip()
    if len(text) == 8 and text.isdigit():
        return f"{text[:4]}-{text[4:6]}-{text[6:]}"
    return text or None


def _sensor_label(value) -> str:
    raw = str(value or "").strip()
    return SENSOR_LABELS.get(raw, raw or "Sensor no declarado")


def _fecha_texto(fechas) -> str:
    from datetime import date

    days = sorted({_iso_date(f) for f in fechas if _iso_date(f)})
    if not days:
        return "fecha no declarada"
    parsed = [date.fromisoformat(d) for d in days]
    if len(parsed) == 1:
        d = parsed[0]
        return f"{d.day} de {MESES[d.month - 1]} de {d.year}"
    a, b = parsed[0], parsed[-1]
    if a.year == b.year and a.month == b.month:
        return f"{a.day}–{b.day} de {MESES[a.month - 1]} de {a.year}"
    if a.year == b.year:
        return f"{a.day} {MESES[a.month - 1]} – {b.day} {MESES[b.month - 1]} de {a.year}"
    return (
        f"{a.day} {MESES[a.month - 1]} {a.year} – "
        f"{b.day} {MESES[b.month - 1]} {b.year}"
    )


def _group_flood_records(records):
    """Agrupa observaciones por fecha y sensor, sin inferir valores ausentes."""
    grouped: dict[tuple[str | None, str], list] = {}
    for record in records:
        grouped.setdefault(
            (record.get("fecha"), record.get("sensor") or "Sensor no declarado"),
            [],
        ).append(record["geom"])
    return grouped


def _flood_observations(records):
    """Devuelve observaciones, uniones por fecha/sensor y cierre de áreas.

    La suma de observaciones no es una superficie de inundación: las fechas
    pueden solaparse. Se devuelven ambos valores para que el llamador no los
    confunda.
    """
    grouped = _group_flood_records(records)
    observaciones = []
    observation_unions = []
    for (fecha, sensor), geoms in sorted(
        grouped.items(),
        key=lambda item: (item[0][0] or "", item[0][1] or ""),
    ):
        raw_union = unary_union(geoms)
        observation_unions.append(raw_union)
        observaciones.append(
            {
                "fecha": fecha,
                "sensor": sensor,
                "area_original_km2": round(raw_union.area / 1e6, 3),
                "partes": len(geoms),
            }
        )

    observation_sum = sum(o["area_original_km2"] for o in observaciones)
    observation_overlap = 0.0
    for i in range(len(observation_unions)):
        for j in range(i + 1, len(observation_unions)):
            observation_overlap += (
                observation_unions[i].intersection(observation_unions[j]).area / 1e6
            )
    union_original = unary_union([record["geom"] for record in records])
    return observaciones, observation_unions, observation_sum, observation_overlap, union_original


def _flood_date_sensor_summary(observaciones):
    """Resume fechas y sensores conservando los ausentes de forma explícita."""
    fechas = sorted({o["fecha"] for o in observaciones if o.get("fecha")})
    fechas_incompletas = any(o.get("fecha") is None for o in observaciones)
    if not fechas or fechas_incompletas:
        fecha = None
        fecha_texto = "fecha no declarada"
    elif len(fechas) == 1:
        fecha = fechas[0]
        fecha_texto = _fecha_texto(fechas)
    else:
        fecha = f"{min(fechas)}/{max(fechas)}"
        fecha_texto = _fecha_texto(fechas)
    sensores = []
    for observacion in observaciones:
        sensor = observacion.get("sensor") or "Sensor no declarado"
        fecha_obs = observacion.get("fecha")
        if fecha_obs:
            sensores.append(f"{sensor} ({fecha_obs[8:10]}/{fecha_obs[5:7]})")
        else:
            sensores.append(f"{sensor} (fecha no declarada)")
    return fecha, fecha_texto, "; ".join(sensores)


def _filter_flood_geometry(geom, min_area_m2: float):
    """Filtra componentes menores y registra la superficie eliminada."""
    parts = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
    kept = [part for part in parts if part.area >= min_area_m2]
    removed = [part for part in parts if part.area < min_area_m2]
    removed_km2 = sum(part.area for part in removed) / 1e6
    removed_geom = None
    if removed:
        removed_geom = removed[0] if len(removed) == 1 else MultiPolygon(removed)
    if not kept:
        return None, removed_km2, len(parts), 0, removed_geom
    filtered = kept[0] if len(kept) == 1 else MultiPolygon(kept)
    return filtered, removed_km2, len(parts), len(kept), removed_geom


def _simplify_flood_geometry(geom, tolerance_m: float):
    """Simplifica conservando topología y registra el cambio de área."""
    simplified = geom.simplify(tolerance_m, preserve_topology=True)
    audit = inspect_geometry(simplified, "simplificada")
    if audit.empty or not audit.valid:
        raise ValueError(f"simplificación inválida: {audit.reason or 'vacía'}")
    simplified = _polygonal(simplified)
    if simplified is None:
        raise ValueError("la simplificación no es poligonal")
    delta_km2 = simplified.area / 1e6 - geom.area / 1e6
    return simplified, audit, delta_km2


def _publish_flood_geometry(geom, transformer):
    """Reproyecta, redondea y registra el cambio de área de la publicación."""
    wgs = transform(transformer.transform, geom)
    wgs = _polygonal(set_precision(wgs, 1e-5))
    audit = inspect_geometry(wgs, "publicada")
    if wgs is None or audit.empty or not audit.valid:
        raise ValueError(f"publicación inválida: {audit.reason or 'vacía'}")
    published_utm_geom = to_metric_crs(wgs)
    published_utm = metric_area_km2(wgs)
    delta_km2 = published_utm - geom.area / 1e6
    return wgs, published_utm_geom, audit, published_utm, delta_km2


def _flood_fidelity(source, target, *, hausdorff_override=None):
    """Fidelidad entre dos etapas ya expresadas en EPSG:32717."""
    return fidelity_metrics(
        source,
        target,
        already_metric=True,
        hausdorff_override=hausdorff_override,
    )


def _flood_hausdorff_override(removed_geom, filtered_geom):
    """Hausdorff dirigido de la unión a la geometría filtrada.

    La geometría filtrada es un subconjunto de la unión; el Hausdorff dirigido
    desde la unión es el de los fragmentos eliminados hacia la geometría
    filtrada. Se muestrea el límite de los fragmentos cada 1 m y se consulta el
    segmento más cercano del límite filtrado con un STRtree. Es una cota
    inferior con error máximo de 0,5 m; el método se declara en el informe.
    """
    if removed_geom is None or removed_geom.is_empty:
        return 0.0, "sin componentes eliminados"
    value = directed_hausdorff_sampled(removed_geom, filtered_geom, step_m=1.0)
    return value, "dirigido muestreado a 1 m (error ≤ 0,5 m)"


def _flood_records(shp_path: Path, label: str):
    """Lee `crisis_information_poly` y conserva solo `Flooded Area`.

    Devuelve cada polígono con la fecha de imagen (`src_date`) y el sensor
    (`source_nam`) que declara el atributo del vector. No se deduce el sensor
    del pie del PDF: el propio producto puede tener metadatos discrepantes.

    Si un registro del shapefile es inválido, se repara solo con registro
    explícito; el shapefile oficial no debería necesitarlo.
    """
    reader = shapefile.Reader(str(shp_path), encoding="latin1")
    fields = [f[0] for f in reader.fields[1:]]
    records = []
    repairs = []
    for sr in reader.iterShapeRecords():
        props = dict(zip(fields, sr.record))
        if props.get("interpret") != "Flooded Area":
            continue
        raw = shape(sr.shape.__geo_interface__)
        audit = inspect_geometry(raw, label)
        geom = raw
        if audit.empty or not audit.valid or raw.geom_type not in {"Polygon", "MultiPolygon"}:
            geom, repair_audit = repair_to_polygonal(raw, label, allow_repair=True)
            if geom is None:
                print(f"  aviso: {label}: {repair_audit.note or 'geometría no poligonal'}; se omite")
                continue
            repairs.append(repair_audit)
        parts = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
        for part in parts:
            records.append(
                {
                    "geom": part,
                    "fecha": _iso_date(props.get("src_date")),
                    "sensor": _sensor_label(props.get("source_nam")),
                }
            )
    return records, repairs


def _keep_parts(geom, min_area_m2: float):
    parts = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
    parts = [p for p in parts if p.area >= min_area_m2]
    if not parts:
        return None
    return parts[0] if len(parts) == 1 else MultiPolygon(parts)


def build_flood():
    """Publica la mancha oficial de 2017 (Copernicus EMSR199, AOI10 + AOI11)."""
    if not EMSR.exists():
        print("  (sin EMSR199 en data/raw; se omite flood_2017.geojson)")
        return

    transformer = Transformer.from_crs("EPSG:32717", "EPSG:4326", always_xy=True)
    feats = []
    audit_report = {
        "crs_metrico": "EPSG:32717",
        "fuente": "copernicus-ems-emsr199",
        "nota": (
            "Unión de observaciones por fecha; no es una mancha simultánea. "
            "La fidelidad se mide en EPSG:32717. La etapa publicada se proyecta "
            "de vuelta a EPSG:32717 para comparar la reproyección y el redondeo."
        ),
        "aois": {},
    }
    for aoi in FLOOD_AOIS:
        shp_files = list((EMSR / aoi["carpeta"]).glob("*crisis_information_poly.shp"))
        if not shp_files:
            print(f"  (sin shapefile para {aoi['id']}; se omite)")
            continue
        records, repairs = _flood_records(shp_files[0], f"EMSR199 {aoi['id']}")
        if not records:
            print(f"  ({aoi['id']} sin polígonos 'Flooded Area'; se omite)")
            continue

        (
            observaciones,
            _observation_unions,
            observation_sum,
            observation_overlap,
            union_original_geom,
        ) = _flood_observations(records)
        fecha, fecha_texto, sensores = _flood_date_sensor_summary(observaciones)
        union_original = union_original_geom.area / 1e6

        (
            filtered_geom,
            removed_area_km2,
            _components_union,
            _components_filtered,
            removed_geom,
        ) = _filter_flood_geometry(union_original_geom, FLOOD_MIN_AREA_M2)
        if filtered_geom is None:
            print(f"  ({aoi['id']} sin partes por encima del área mínima; se omite)")
            continue
        filtered = filtered_geom.area / 1e6

        try:
            simplified_geom, _simplified_audit, simplify_delta_km2 = _simplify_flood_geometry(
                filtered_geom,
                FLOOD_SIMPLIFY_M,
            )
            (
                wgs,
                published_utm_geom,
                _wgs_audit,
                published_utm,
                publish_delta_km2,
            ) = _publish_flood_geometry(simplified_geom, transformer)
        except ValueError as exc:
            raise SystemExit(f"EMSR199 {aoi['id']}: {exc}") from exc

        simplified_area = simplified_geom.area / 1e6
        published_geo = geodesic_area_km2(wgs)
        if abs((observation_sum - observation_overlap) - union_original) > 0.02:
            raise SystemExit(
                f"EMSR199 {aoi['id']}: la unión no cierra con las observaciones "
                f"({observation_sum - observation_overlap:.3f} vs {union_original:.3f} km²)"
            )

        hausdorff_override, hausdorff_metodo = _flood_hausdorff_override(
            removed_geom,
            filtered_geom,
        )
        fidelity_filter = _flood_fidelity(
            union_original_geom,
            filtered_geom,
            hausdorff_override=hausdorff_override,
        )
        fidelity_simplify = _flood_fidelity(filtered_geom, simplified_geom)
        fidelity_publish = _flood_fidelity(simplified_geom, published_utm_geom)
        component_counts = {
            "union_original": fidelity_filter.components_source,
            "filtrada": fidelity_filter.components_target,
            "simplificada": fidelity_simplify.components_target,
            "publicada": fidelity_publish.components_target,
        }
        auditoria_geometrica = {
            "crs": "EPSG:32717",
            "informe": "flood_2017_audit.json",
            "iou_union_filtrada": round(fidelity_filter.iou, 6),
            "iou_filtrada_simplificada": round(fidelity_simplify.iou, 6),
            "iou_simplificada_publicada": round(fidelity_publish.iou, 6),
            "componentes": component_counts,
            "superficie_eliminada_filtro_km2": round(removed_area_km2, 3),
            "cambio_area_simplificacion_km2": round(simplify_delta_km2, 3),
            "cambio_area_reproyeccion_redondeo_km2": round(publish_delta_km2, 3),
        }
        audit_report["aois"][f"EMSR199_{aoi['id']}"] = {
            "zona": aoi["zona"],
            "observaciones": observaciones,
            "areas_km2": {
                "union_original": round(union_original, 3),
                "filtrada": round(filtered, 3),
                "simplificada": round(simplified_area, 3),
                "publicada_utm": round(published_utm, 3),
                "publicada_geodesica": round(published_geo, 3),
            },
            "componentes": component_counts,
            "fidelidad": {
                "union_a_filtrada": {
                    **fidelity_filter.as_dict(),
                    "hausdorff_metodo": hausdorff_metodo,
                },
                "filtrada_a_simplificada": {
                    **fidelity_simplify.as_dict(),
                    "hausdorff_metodo": "exacto",
                },
                "simplificada_a_publicada": {
                    **fidelity_publish.as_dict(),
                    "hausdorff_metodo": "exacto",
                },
            },
            "superficie_eliminada_filtro_km2": round(removed_area_km2, 3),
            "cambio_area_simplificacion_km2": round(simplify_delta_km2, 3),
            "cambio_area_reproyeccion_redondeo_km2": round(publish_delta_km2, 3),
            "reparaciones": [audit.as_dict() for audit in repairs],
        }

        feats.append(
            feature(
                mapping(wgs),
                {
                    "evento": "Inundación de marzo de 2017",
                    "zona": aoi["zona"],
                    "aoi": f"EMSR199_{aoi['id']}",
                    "fecha": fecha,
                    "fecha_texto": fecha_texto,
                    "sensores": sensores,
                    "observaciones": observaciones,
                    "clase": "Flooded Area",
                    "area_km2": round(published_utm, 3),
                    "area_original_km2": round(union_original, 3),
                    "area_observaciones_sum_km2": round(observation_sum, 3),
                    "solapamiento_observaciones_km2": round(observation_overlap, 3),
                    "area_union_original_km2": round(union_original, 3),
                    "area_filtrada_km2": round(filtered, 3),
                    "area_simplificada_km2": round(simplified_area, 3),
                    "area_publicada_utm_km2": round(published_utm, 3),
                    "area_publicada_geodesica_km2": round(published_geo, 3),
                    "auditoria_geometrica": auditoria_geometrica,
                    "reparaciones": [audit.as_dict() for audit in repairs],
                    "fuente": "copernicus-ems-emsr199",
                    "metodo": (
                        "vector oficial EMSR199; unión de observaciones por fecha; "
                        "disuelto, filtrado (<0,5 ha) y simplificado (25 m); "
                        "reproyectado a WGS84 y redondeado a 5 decimales; "
                        "no es una mancha simultánea"
                    ),
                    "esquematico": False,
                    "cobertura": (
                        "Cubre la llanura baja y el desierto adyacente; no toda la cuenca. "
                        "La extensión publicada es la unión de las observaciones, no la "
                        "extensión máxima simultánea."
                    ),
                    "advertencia": (
                        "La ficha del PDF v2 declara Sentinel-1A; los atributos del vector "
                        "declaran Radarsat (26/03) y Cosmo-SkyMed (30/03). Se usan los "
                        "atributos del vector. En esta auditoría no se reabrió el PDF: la "
                        "discrepancia queda pendiente de confirmación documental. La cifra "
                        "publicada es la unión simplificada, no la suma de observaciones."
                    ),
                },
            )
        )
        print(
            f"  {aoi['id']}: {len(records)} polígonos · "
            f"{len(observaciones)} observación(es) · unión {union_original:.3f} km² · "
            f"publicada {published_utm:.3f} km²"
        )

    if feats:
        write("flood_2017.geojson", feature_collection(feats))
        if audit_report["aois"]:
            write("flood_2017_audit.json", audit_report)


def build_obras():
    """Publica Poechos y el canal Daniel Escobar como referencias esquemáticas.

    Poechos se publica como punto en el dique, no como polígono: no hay geometría
    oficial del embalse en las fuentes disponibles y el contorno anterior estaba
    ~19 km al sur. El canal se dibuja como una recta de referencia entre el dique
    y Curumuy; la longitud oficial (54 km) no se representa a escala.
    """
    feats = [
        feature(
            {"type": "Point", "coordinates": list(POECHOS_DIQUE)},
            {
                "nombre": "Represa de Poechos",
                "tipo": "represa",
                "esquematico": True,
                "fuente": "obras-esquematicas",
                "referencia": "PECHP: dique 4°40′07″S, 80°30′13″W",
                "nota": (
                    "Punto en el dique según la ficha del PECHP. No se dibuja el embalse "
                    "porque no hay geometría oficial publicada."
                ),
            },
        ),
        feature(
            {
                "type": "LineString",
                "coordinates": [[round(x, 5), round(y, 5)] for x, y in CANAL_DANIEL_ESCOBAR],
            },
            {
                "nombre": "Canal Daniel Escobar",
                "tipo": "canal",
                "esquematico": True,
                "fuente": "obras-esquematicas",
                "longitud_oficial_km": 54,
                "caudal_m3s": 70,
                "nota": (
                    "Recta de referencia Poechos–Curumuy; no es el eje oficial ni está "
                    "a escala. El PECHP documenta 54 km y 70 m³/s."
                ),
            },
        ),
    ]
    write("obras.geojson", feature_collection(feats))


def _px(lon: float, lat: float, bbox, size) -> tuple[float, float]:
    west, south, east, north = bbox
    width, height = size
    return (
        (lon - west) / (east - west) * width,
        (north - lat) / (north - south) * height,
    )


def _font(size: int):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _font_bold(size: int):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def build_flood_figure():
    """Genera una figura estática de la mancha para /escenarios."""
    flood_path = WEB / "flood_2017.geojson"
    relief_path = WEB / "relieve.jpg"
    if not flood_path.exists() or not relief_path.exists():
        print("  (sin mancha o relieve; se omite flood_2017.jpg)")
        return

    flood = json.loads(flood_path.read_text(encoding="utf-8"))
    if not flood.get("features"):
        print("  (la mancha no tiene elementos; se omite la figura)")
        return

    relief = Image.open(relief_path).convert("RGB")
    info_path = OUT / "relieve_info.json"
    if info_path.exists():
        info = json.loads(info_path.read_text(encoding="utf-8"))
        # relieve_info.json guarda [oeste, norte, este, sur].
        full_bbox = [info["bbox"][0], info["bbox"][3], info["bbox"][2], info["bbox"][1]]
    else:
        full_bbox = [-81.45, -6.25, -79.30, -4.55]

    west, south, east, north = FIG_BBOX
    left, top = _px(west, north, full_bbox, relief.size)
    right, bottom = _px(east, south, full_bbox, relief.size)
    crop = relief.crop(
        (
            max(0, int(left)),
            max(0, int(top)),
            min(relief.width, int(right)),
            min(relief.height, int(bottom)),
        )
    )
    fig_w = 900
    fig_h = max(1, round(crop.height * fig_w / crop.width))
    crop = crop.resize((fig_w, fig_h), Image.LANCZOS)

    mask = Image.new("L", (fig_w, fig_h), 0)
    mask_draw = ImageDraw.Draw(mask)
    polygons = []
    for feat in flood["features"]:
        geom = feat.get("geometry") or {}
        pieces = geom.get("coordinates") or []
        if geom.get("type") == "Polygon":
            pieces = [pieces]
        for piece in pieces:
            if not piece:
                continue
            exterior = [_px(x, y, FIG_BBOX, (fig_w, fig_h)) for x, y in piece[0]]
            if len(exterior) >= 3:
                mask_draw.polygon(exterior, fill=155)
                for hole in piece[1:]:
                    if hole:
                        mask_draw.polygon(
                            [_px(x, y, FIG_BBOX, (fig_w, fig_h)) for x, y in hole],
                            fill=0,
                        )
                polygons.append(piece)

    blue = Image.new("RGB", (fig_w, fig_h), (0, 105, 160))
    crop = Image.composite(blue, crop, mask)

    draw = ImageDraw.Draw(crop)
    for piece in polygons:
        exterior = [_px(x, y, FIG_BBOX, (fig_w, fig_h)) for x, y in piece[0]]
        if len(exterior) >= 2:
            draw.line(exterior, fill=(0, 66, 100), width=1)

    cuenca_path = WEB / "cuenca.geojson"
    if cuenca_path.exists():
        cuenca = json.loads(cuenca_path.read_text(encoding="utf-8"))
        for feat in cuenca.get("features", []):
            ring = ((feat.get("geometry") or {}).get("coordinates") or [[]])[0]
            if len(ring) >= 2:
                draw.line(
                    [_px(x, y, FIG_BBOX, (fig_w, fig_h)) for x, y in ring],
                    fill=(107, 46, 38),
                    width=3,
                )

    lugares_path = WEB / "lugares.geojson"
    if lugares_path.exists():
        lugares = json.loads(lugares_path.read_text(encoding="utf-8"))
        for feat in lugares.get("features", []):
            props = feat.get("properties") or {}
            lon, lat = (feat.get("geometry") or {}).get("coordinates") or (None, None)
            if lon is None or lat is None:
                continue
            if not (west <= lon <= east and south <= lat <= north):
                continue
            x, y = _px(lon, lat, FIG_BBOX, (fig_w, fig_h))
            jerarquia = int(props.get("jerarquia") or 3)
            size = 22 if jerarquia == 1 else 18 if jerarquia == 2 else 16
            nombre = str(props.get("nombre") or "")
            # Piura y Castilla están a ~0,5 km: se rotulan
            # a lados opuestos para que la figura estática no los superponga.
            offsets = {
                "Castilla": (9, 0, "lm"),
                "Piura": (-9, 0, "rm"),
                "Catacaos": (8, 1, "lm"),
                "Cura Mori": (-9, -8, "rm"),
                "La Unión": (8, 6, "lm"),
                "Paita": (8, 0, "lm"),
                "Sechura": (8, 0, "lm"),
            }
            dx, dy, anchor = offsets.get(nombre, (7, -size * 0.7, "lm"))
            draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(26, 34, 44))
            draw.text(
                (x + dx, y + dy),
                nombre,
                font=_font_bold(size) if jerarquia <= 2 else _font(size),
                fill=(26, 34, 44),
                stroke_width=2,
                stroke_fill=(247, 244, 234),
                anchor=anchor,
            )

    # Leyenda
    legend = (14, fig_h - 96, min(fig_w - 14, 390), fig_h - 14)
    draw.rounded_rectangle(legend, radius=6, fill=(247, 244, 234), outline=(217, 210, 191))
    ly = legend[1] + 12
    draw.rectangle((legend[0] + 12, ly, legend[0] + 30, ly + 14), fill=(0, 105, 160))
    draw.text(
        (legend[0] + 38, ly - 3),
        "Inundación de marzo de 2017",
        font=_font(16),
        fill=(26, 34, 44),
    )
    ly += 24
    draw.line((legend[0] + 12, ly + 7, legend[0] + 30, ly + 7), fill=(107, 46, 38), width=3)
    draw.text(
        (legend[0] + 38, ly - 3),
        "Límite de cuenca (ANA)",
        font=_font(16),
        fill=(26, 34, 44),
    )
    draw.text(
        (legend[0] + 12, legend[3] - 22),
        "Copernicus EMSR199 · observaciones de marzo de 2017",
        font=_font(13),
        fill=(76, 88, 102),
    )

    # Norte
    nx, ny = fig_w - 42, 28
    draw.text((nx - 5, ny - 22), "N", font=_font_bold(18), fill=(26, 34, 44),
              stroke_width=2, stroke_fill=(247, 244, 234))
    draw.polygon([(nx, ny - 4), (nx - 9, ny + 20), (nx, ny + 14), (nx + 9, ny + 20)],
                 fill=(26, 34, 44), outline=(247, 244, 234))

    # Escala de 20 km
    km_lon = 111.32 * math.cos(math.radians((south + north) / 2))
    bar = 20 / ((east - west) * km_lon) * fig_w
    bx, by = fig_w - 42 - bar, fig_h - 34
    draw.line((bx, by, bx + bar, by), fill=(26, 34, 44), width=3)
    draw.line((bx, by - 5, bx, by + 5), fill=(26, 34, 44), width=2)
    draw.line((bx + bar, by - 5, bx + bar, by + 5), fill=(26, 34, 44), width=2)
    draw.text((bx + bar / 2 - 16, by - 24), "20 km", font=_font(14), fill=(26, 34, 44),
              stroke_width=2, stroke_fill=(247, 244, 234))

    path = WEB / "flood_2017.jpg"
    crop.save(path, quality=86, optimize=True)
    print(f"  {'flood_2017.jpg':24s} {path.stat().st_size / 1e3:7.0f} kB")


def build_relief():
    if not DEM_PATH.exists():
        print(f"  (sin DEM en {DEM_PATH}; se omite el relieve)")
        return
    dem = np.load(DEM_PATH)
    elev = dem["elev"]
    lon, lat = dem["lon"], dem["lat"]

    h, w = elev.shape
    W = RELIEF_W
    H = int(round(W * h / w))
    big = np.asarray(Image.fromarray(elev).resize((W, H), Image.BICUBIC), dtype=np.float32)

    stops = [
        (0, (206, 188, 150)), (120, (208, 191, 152)), (400, (196, 184, 141)),
        (800, (172, 172, 120)), (1300, (139, 155, 97)), (1900, (110, 137, 84)),
        (2500, (101, 126, 80)), (3100, (150, 138, 112)), (3700, (198, 189, 175)),
        (4100, (234, 233, 228)),
    ]
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    color = np.empty((H, W, 3), dtype=np.float32)
    for c in range(3):
        color[:, :, c] = np.interp(big, xs, np.array([s[1][c] for s in stops], dtype=np.float32))

    dx = 111_320 * abs(lon[1] - lon[0]) / w
    dy = 110_540 * abs(lat[0] - lat[1]) / h
    gy, gx = np.gradient(elev, dy, dx)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    hs = np.zeros_like(elev)
    for az, alt, wgt in ((315, 42, 0.6), (45, 38, 0.25), (225, 30, 0.15)):
        a, e = math.radians(az), math.radians(alt)
        hs += wgt * np.clip(np.sin(e) * np.cos(slope) + np.cos(e) * np.sin(slope) * np.cos(a - aspect), 0, 1)
    hs_big = np.asarray(Image.fromarray((hs * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR),
                        dtype=np.float32) / 255.0

    from scipy.ndimage import label

    rough = big <= 0.5
    tags, _ = label(rough)
    border = set(np.unique(np.concatenate([tags[0, :], tags[-1, :], tags[:, 0], tags[:, -1]])))
    border.discard(0)
    sea = np.isin(tags, list(border)) if border else np.zeros_like(rough)
    color[sea] = (56, 104, 132)
    color *= (0.70 + 0.55 * (hs_big - 0.5)).clip(0.5, 1.18)[:, :, None]

    img = Image.fromarray(np.clip(color, 0, 255).astype(np.uint8))
    path = WEB / "relieve.jpg"
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, quality=86, optimize=True)
    write(
        "relieve_info.json",
        {
            "bbox": [float(lon[0]), float(lat[0]), float(lon[1]), float(lat[1])],
            "size": [W, H],
        },
    )
    print(f"  {'relieve.jpg':24s} {path.stat().st_size / 1e3:7.0f} kB")


def main() -> None:
    print("capas:")
    build_limits()
    build_rivers()
    build_water()
    build_places()
    build_obras()
    build_flood()
    build_relief()
    build_flood_figure()
    print("listo")


if __name__ == "__main__":
    main()
