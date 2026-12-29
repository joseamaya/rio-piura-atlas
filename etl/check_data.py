#!/usr/bin/env python3
"""Valida la coherencia entre fuentes, capas y archivos publicados.

Se puede ejecutar sin el DEM y sin conexión. Pensado para CI y para antes de
publicar una versión del atlas.

Uso:
    python3 etl/check_data.py
"""

from __future__ import annotations

import json
import math
import re
import struct
import sys
from pathlib import Path

import yaml
from shapely.geometry import LineString, Point, Polygon, shape
from shapely.ops import unary_union
from shapely.validation import explain_validity

try:  # Ejecución como módulo (`python -m etl.check_data`)
    from etl.topology import (
        Tolerances,
        as_polygonal,
        audit_components,
        audit_partition,
        geodesic_area_km2,
        inspect_geometry,
        metric_area_km2,
    )
except ModuleNotFoundError:  # Ejecución directa (`python etl/check_data.py`)
    from topology import (
        Tolerances,
        as_polygonal,
        audit_components,
        audit_partition,
        geodesic_area_km2,
        inspect_geometry,
        metric_area_km2,
    )

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data" / "sources.yml"
RAW = ROOT / "data" / "raw"
WEB_DATA = ROOT / "web" / "public" / "data"
PROCESSED = ROOT / "data" / "processed"
MODEL = ROOT / "web" / "public" / "models" / "piura.glb"
DRACO = ROOT / "web" / "public" / "draco"
DRACO_FILES = ("draco_wasm_wrapper.js", "draco_decoder.wasm")

ESTADOS = {"disponible", "por_solicitar", "por_verificar"}
GRUPOS = {"Límites, relieve y red", "Agua", "Inundaciones y riesgo", "Estudios"}
CERTEZAS = {"medido", "derivado", "documentado", "interpretacion", "por_verificar"}
TIPOS = {"dataset", "documento", "prensa", "elaboracion_propia"}
DISPONIBILIDADES = {
    "localizada",
    "descargable",
    "procesada",
    "validada",
    "documental",
    "pendiente",
    "descartada",
}
PUBLICACIONES = {"autorizada", "bloqueada", "pendiente", "no_aplica"}
AMBITOS = {"cuenca", "ciudad", "regional", "nacional"}
TIPOS_EVIDENCIA = {
    "oficial",
    "academica",
    "cientifica",
    "historica",
    "observacion_satelital",
    "dato_medido",
    "reconstruccion_cartografica",
    "modelamiento",
    "prensa_documentacion_secundaria",
    "colaborativa",
}
CAMPOS = [
    "id",
    "titulo",
    "institucion",
    "url",
    "fecha",
    "escala",
    "licencia",
    "estado",
    "metodo",
    "grupo",
    "certeza",
    "tipo",
]

# Áreas y nombres de control. La cuenca se mide en EPSG:32717 y, para el área
# publicada, con Geod (WGS84). ANA publica Shape_Area en EPSG:32718, que no es
# la zona del polígono.
BASIN_AREA_TOLERANCE = 0.005  # 0,5 %
TOPOLOGY_TOLERANCES = Tolerances()
RIVER_TOLERANCE_DEG = 0.001   # ~100 m; el redondeo a 5 decimales deja <2 m
PROFILE_STEP_TOLERANCE = 0.90
POECHOS = (-80.5036, -4.6686)
CURUMUY = (-80.6302, -5.0283)
FECHA_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])(-\d{2})?$")
CONSULTA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TOPOLOGY_SEEN: set[tuple] = set()

errores: list[str] = []
avisos: list[str] = []


def error(msg: str) -> None:
    errores.append(msg)


def aviso(msg: str) -> None:
    avisos.append(msg)


def add_findings(findings, prefix: str) -> None:
    """Agrega hallazgos sin duplicar los que ya vienen de limits.json."""
    for finding in findings:
        key = (
            finding.kind,
            finding.severity,
            finding.names,
            round(finding.area_km2, 4),
        )
        if key in TOPOLOGY_SEEN:
            continue
        TOPOLOGY_SEEN.add(key)
        message = finding.message(prefix)
        if finding.severity == "error":
            error(message)
        else:
            aviso(message)


def report_geometry_audit(prefix: str, audit) -> None:
    """Reporta la validez original y, si hubo, la reparación explícita."""
    if audit is None:
        return
    label = f"{prefix}: {audit.name}".strip()
    if audit.empty:
        error(f"{label}: geometría vacía")
    elif not audit.valid:
        error(f"{label}: geometría inválida: {audit.reason}")
    if audit.repaired:
        detail = audit.note or f"reparada a {audit.repaired_type}"
        if audit.discarded_parts:
            detail += (
                f"; {audit.discarded_parts} componente(s) descartada(s)"
                f" de tipos {', '.join(audit.discarded_types)}"
            )
        aviso(f"{label}: {detail}")


def report_component_audit(prefix: str, component_audit) -> None:
    """Reporta la auditoría de componentes antes de la unión."""
    if component_audit is None:
        return
    add_findings(component_audit.findings, prefix)
    compound = component_audit.compound_audit
    if compound is None:
        return
    label = f"{prefix}: {compound.name}".strip()
    if compound.empty:
        error(f"{label}: la geometría compuesta quedó vacía")
    elif not compound.valid:
        error(f"{label}: la geometría compuesta es inválida: {compound.reason}")


def cargar_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        error(f"falta {path.relative_to(ROOT)}")
    except json.JSONDecodeError as exc:
        error(f"JSON inválido en {path.relative_to(ROOT)}: {exc}")
    return None


def geom_of(feature: dict):
    return shape(feature["geometry"])


def geodesic_km2(geom) -> float:
    return geodesic_area_km2(geom)


def utm_km2(geom) -> float:
    return metric_area_km2(geom)


def load_valid_basin(label: str):
    """Carga la cuenca publicada y falla si no es un polígono válido."""
    data = cargar_json(WEB_DATA / "cuenca.geojson")
    if not data or not data.get("features"):
        return None
    raw = geom_of(data["features"][0])
    audit = inspect_geometry(raw, "cuenca.geojson")
    report_geometry_audit(label, audit)
    if audit.empty or not audit.valid:
        return None
    try:
        return as_polygonal(raw)
    except ValueError as exc:
        error(f"{label}: {exc}")
        return None


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1 = map(math.radians, a)
    lon2, lat2 = map(math.radians, b)
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(h))


def check_sources():
    if not SOURCES.exists():
        error("falta data/sources.yml")
        return {}
    data = yaml.safe_load(SOURCES.read_text(encoding="utf-8")) or {}
    fuentes = data.get("fuentes") or []
    if not fuentes:
        error("data/sources.yml no tiene fuentes")
        return {}

    ids: dict[str, dict] = {}
    for i, fuente in enumerate(fuentes, start=1):
        if not isinstance(fuente, dict):
            error(f"fuente #{i} no es un objeto")
            continue
        for campo in CAMPOS:
            if campo not in fuente:
                error(f"fuente {fuente.get('id', f'#{i}')}: falta el campo '{campo}'")
        fid = fuente.get("id")
        if not fid:
            error(f"fuente #{i} sin id")
            continue
        if fid in ids:
            error(f"id duplicado en sources.yml: {fid}")
        ids[fid] = fuente
        if fuente.get("estado") not in ESTADOS:
            error(f"{fid}: estado inválido '{fuente.get('estado')}'")
        if fuente.get("grupo") not in GRUPOS:
            error(f"{fid}: grupo inválido '{fuente.get('grupo')}'")
        if not fuente.get("institucion"):
            error(f"{fid}: institución vacía")
        if not fuente.get("licencia"):
            error(f"{fid}: licencia vacía")
        if not fuente.get("metodo"):
            error(f"{fid}: método vacío")

        certeza = fuente.get("certeza")
        if certeza not in CERTEZAS:
            error(f"{fid}: certeza inválida '{certeza}'")
        tipo = fuente.get("tipo")
        if tipo not in TIPOS:
            error(f"{fid}: tipo inválido '{tipo}'")
        if certeza == "medido" and tipo == "elaboracion_propia":
            error(f"{fid}: una geometría propia no puede declararse 'medido'")
        if tipo == "elaboracion_propia" and "Río Piura Atlas" not in str(fuente.get("institucion")):
            error(f"{fid}: una fuente de elaboración propia debe atribuirse al atlas")

        disponibilidad = fuente.get("disponibilidad")
        if disponibilidad is not None:
            if not isinstance(disponibilidad, str) or disponibilidad not in DISPONIBILIDADES:
                error(f"{fid}: disponibilidad inválida '{disponibilidad}'")
            elif disponibilidad in {"validada", "procesada"} and fuente.get("estado") != "disponible":
                error(f"{fid}: una fuente validada o procesada debe estar disponible")
        publicacion = fuente.get("publicacion")
        if publicacion is not None:
            if not isinstance(publicacion, str) or publicacion not in PUBLICACIONES:
                error(f"{fid}: publicación inválida '{publicacion}'")
            elif publicacion == "autorizada" and disponibilidad not in {
                "validada",
                "procesada",
                "documental",
            }:
                error(
                    f"{fid}: no puede estar autorizada para publicación con "
                    f"disponibilidad '{disponibilidad}'"
                )
        ambito = fuente.get("ambito")
        if ambito is not None:
            if not isinstance(ambito, list) or not ambito:
                error(f"{fid}: ambito debe ser una lista no vacía")
            else:
                for valor in ambito:
                    if not isinstance(valor, str) or valor not in AMBITOS:
                        error(f"{fid}: ambito inválido '{valor}'")
        tipo_evidencia = fuente.get("tipo_evidencia")
        if tipo_evidencia is not None:
            if not isinstance(tipo_evidencia, list) or not tipo_evidencia:
                error(f"{fid}: tipo_evidencia debe ser una lista no vacía")
            else:
                for evidencia in tipo_evidencia:
                    if not isinstance(evidencia, str) or evidencia not in TIPOS_EVIDENCIA:
                        error(f"{fid}: tipo_evidencia inválido '{evidencia}'")
        descarga = fuente.get("descarga")
        if descarga is not None and (
            not isinstance(descarga, str) or not re.match(r"^https?://", descarga)
        ):
            error(f"{fid}: descarga debe ser una URL http(s) o null")
        capas = fuente.get("capas")
        if capas is not None and (
            not isinstance(capas, list)
            or any(not isinstance(capa, str) or not capa for capa in capas)
        ):
            error(f"{fid}: capas debe ser una lista de identificadores")

        fecha = fuente.get("fecha")
        if fecha is not None:
            if not isinstance(fecha, str):
                error(f"{fid}: fecha no es texto")
            elif not FECHA_RE.match(fecha):
                error(f"{fid}: fecha '{fecha}' no tiene formato YYYY-MM o YYYY-MM-DD")
            elif fecha.endswith("-01-01") and fuente.get("estado") != "disponible":
                aviso(f"{fid}: fecha {fecha} parece un marcador de posición")
        consultado = fuente.get("consultado")
        if consultado is not None:
            if not isinstance(consultado, str) or not CONSULTA_RE.match(consultado):
                error(f"{fid}: 'consultado' debe ser una fecha YYYY-MM-DD")
        if fuente.get("pagina") and not fuente.get("documento"):
            error(f"{fid}: declara página sin documento")

        url = fuente.get("url")
        if url is not None and not isinstance(url, str):
            error(f"{fid}: URL no es texto")
        if fuente.get("estado") == "disponible" and tipo != "elaboracion_propia":
            if not url and not fuente.get("documento"):
                error(f"{fid}: está disponible pero no tiene URL ni documento")
        generic = {
            "https://www.senamhi.gob.pe/",
            "https://enfen.gob.pe/",
            "https://www.openstreetmap.org/",
            "https://sigrid.cenepred.gob.pe/",
        }
        if (
            fuente.get("estado") == "disponible"
            and url in generic
            and not fuente.get("documento")
        ):
            aviso(f"{fid}: enlace genérico; falta el documento concreto")

    disponible = sum(1 for f in ids.values() if f.get("estado") == "disponible")
    print(f"fuentes: {len(ids)} · disponibles: {disponible}")
    return ids


def check_licencias(ids: dict[str, dict]):
    path = ROOT / "LICENSES" / "DATOS.md"
    if not path.exists():
        error("falta LICENSES/DATOS.md")
        return
    text = path.read_text(encoding="utf-8")
    for fid in ids:
        if fid in text:
            continue
        if fid.startswith("senamhi-") and "senamhi-*" in text:
            continue
        error(f"{fid}: falta en LICENSES/DATOS.md")
    print(f"licencias: {len(ids)} fuentes revisadas")


def check_page_sources(ids: dict[str, dict]):
    """Comprueba que los enlaces /fuentes#id de las páginas existan."""
    import re

    for path in sorted((ROOT / "web" / "src" / "pages").glob("*.astro")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"/fuentes#([a-z0-9-]+)", text):
            fid = match.group(1)
            if fid not in ids:
                error(f"{path.name}: enlace a fuente desconocida '{fid}'")
    print("  páginas: enlaces a fuentes revisados")


# Superficie que ANA publica para la cuenca (km²). Ninguna otra área del atlas la
# supera: una cifra mayor delata una coma decimal escrita como separador de miles.
AREA_MAXIMA_KM2 = 11_022


def areas_excesivas(texto: str) -> list[str]:
    """Áreas en km² mayores que la cuenca, con cualquier separador de miles."""
    import re

    patron = r"(?<![\d.,])(\d{1,3}(?:(?:[ .,\u00a0\u202f]|&nbsp;)\d{3})+|\d{4,})\s*(?:<small>\s*)?km²"
    return [
        m.group(1)
        for m in re.finditer(patron, texto)
        # Con coma y un solo grupo es un decimal del atlas: 56,772 km².
        if not re.fullmatch(r"\d{1,3},\d{3}", m.group(1))
        and int(re.sub(r"\D", "", m.group(1))) > AREA_MAXIMA_KM2
    ]


def check_page_areas():
    for path in sorted((ROOT / "web" / "src").rglob("*.astro")):
        for cifra in areas_excesivas(path.read_text(encoding="utf-8")):
            error(f"{path.name}: {cifra} km² supera la superficie de la cuenca")
    print("  páginas: áreas revisadas")


def check_citation():
    path = ROOT / "CITATION.cff"
    if not path.exists():
        error("falta CITATION.cff")
        return
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for campo in ["cff-version", "title", "authors", "version", "date-released", "license"]:
        if campo not in data:
            error(f"CITATION.cff: falta '{campo}'")
    package = ROOT / "web" / "package.json"
    if package.exists():
        version = json.loads(package.read_text(encoding="utf-8")).get("version")
        if version and str(data.get("version")) != str(version):
            error(f"CITATION.cff: versión {data.get('version')} no coincide con web/package.json ({version})")
    print(f"citación: versión {data.get('version', '?')}")


def check_geometry(path: Path, geom: dict):
    gtype = geom.get("type")
    if gtype == "Point":
        coords = geom.get("coordinates") or []
        if len(coords) != 2 or not all(isinstance(v, (int, float)) for v in coords):
            error(f"{path.name}: punto sin dos coordenadas numéricas")
        return
    if gtype == "LineString":
        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            error(f"{path.name}: línea con menos de 2 puntos")
            return
        line = LineString(coords)
        if not line.is_simple:
            error(f"{path.name}: línea autointersectada")
        if line.length == 0:
            error(f"{path.name}: línea de longitud cero")
        return
    if gtype in {"Polygon", "MultiPolygon"}:
        polygons = [geom.get("coordinates") or []] if gtype == "Polygon" else (geom.get("coordinates") or [])
        if not polygons:
            error(f"{path.name}: geometría sin polígonos")
            return
        for polygon in polygons:
            if not polygon:
                error(f"{path.name}: polígono vacío")
                continue
            ring = polygon[0]
            if len(ring) < 4 or ring[0] != ring[-1]:
                error(f"{path.name}: anillo no cerrado o con menos de 4 puntos")
            for hole in polygon[1:]:
                if len(hole) < 4 or hole[0] != hole[-1]:
                    error(f"{path.name}: hueco no cerrado o con menos de 4 puntos")
        geom_obj = shape(geom)
        if not geom_obj.is_valid:
            error(f"{path.name}: geometría inválida: {explain_validity(geom_obj)}")
        if geom_obj.is_empty:
            error(f"{path.name}: geometría vacía")
        return
    if gtype in {"MultiLineString", "GeometryCollection"}:
        for child in geom.get("geometries") or geom.get("coordinates") or []:
            if isinstance(child, dict):
                check_geometry(path, child)
        return
    error(f"{path.name}: geometría no soportada '{gtype}'")


def check_layer_fuentes(ids: dict[str, dict]):
    for path in sorted(WEB_DATA.glob("*.geojson")):
        data = cargar_json(path)
        if not data:
            continue
        for feature in data.get("features", []):
            props = feature.get("properties") or {}
            fuente = props.get("fuente")
            if not fuente:
                error(f"{path.name}: elemento sin 'fuente'")
            elif fuente not in ids:
                error(f"{path.name}: fuente desconocida '{fuente}'")
            elif ids[fuente].get("estado") != "disponible":
                error(f"{path.name}: usa la fuente '{fuente}', que no está disponible")
            elif ids[fuente].get("disponibilidad") not in {None, "validada", "procesada"}:
                error(
                    f"{path.name}: usa la fuente '{fuente}', cuya disponibilidad "
                    f"'{ids[fuente].get('disponibilidad')}' no permite publicarla"
                )
            publicacion = ids[fuente].get("publicacion")
            if publicacion is not None and publicacion != "autorizada":
                error(
                    f"{path.name}: usa la fuente '{fuente}', cuya publicación "
                    f"está '{publicacion}'"
                )
            if not feature.get("geometry"):
                error(f"{path.name}: feature sin geometría")
                continue
            check_geometry(path, feature["geometry"])
        print(f"  {path.name}: {len(data.get('features', []))} elementos")


def _geometry_from_record(record, label: str):
    """Reconstruye la geometría auditando cada componente antes de unirlos.

    Devuelve ``(geometría_compuesta, auditoría_de_componentes)``. La auditoría
    conserva la validez de cada polígono original, los solapamientos, los
    contactos, las reparaciones y los componentes descartados. La unión solo se
    construye después de esa inspección.
    """
    if not record:
        return None, None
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
            return None, None
    except Exception as exc:  # anillo mal formado, coordenadas no numéricas, etc.
        error(f"{label}: no se pudo construir la geometría: {exc}")
        return None, None
    if not parts:
        error(f"{label}: el registro no contiene polígonos")
        return None, None
    component_audit = audit_components(
        parts,
        label,
        TOPOLOGY_TOLERANCES,
        allow_repair=True,
    )
    return component_audit.compound_geometry, component_audit


def check_raw_limits():
    data = cargar_json(RAW / "limits.json")
    if not data:
        return None
    if not data.get("metodo"):
        error("limits.json: falta el método de construcción")
    basin, basin_components = _geometry_from_record(data, "cuenca")
    report_component_audit("limits.json", basin_components)
    if basin is None:
        error("limits.json: no se pudo reconstruir la cuenca")
        return data

    subs = data.get("subbasins") or []
    if len(subs) != 9:
        error(f"limits.json: se esperaban 9 subcuencas; hay {len(subs)}")
    named = []
    component_audits = [basin_components] if basin_components is not None else []
    for sub in subs:
        name = sub.get("name", "?")
        geom, components = _geometry_from_record(sub, name)
        report_component_audit(f"limits.json: {name}", components)
        if components is not None:
            component_audits.append(components)
        if geom is None:
            error(f"limits.json: no se pudo reconstruir la subcuenca {name}")
            continue
        if not sub.get("area_km2"):
            error(f"limits.json: subcuenca {name} sin área")
        named.append((name, geom))

    if component_audits:
        total_parts = sum(item.count for item in component_audits)
        total_overlaps = sum(item.overlap_pairs for item in component_audits)
        total_touches = sum(item.touching_pairs for item in component_audits)
        total_invalid = sum(item.invalid_count for item in component_audits)
        total_empty = sum(item.empty_count for item in component_audits)
        print(
            f"  componentes: {len(component_audits)} registros · {total_parts} partes · "
            f"{total_overlaps} solapamientos · {total_touches} contactos · "
            f"{total_invalid} inválidos · {total_empty} vacíos"
        )

    report = audit_partition(basin, named, TOPOLOGY_TOLERANCES)
    add_findings(report.findings, "limits.json")

    reconciliation = data.get("reconciliacion") or {}
    for field in (
        "crs_metrico",
        "tolerancia_simplificacion_deg",
        "caras",
        "slivers_asignados_km2",
        "solapamientos_eliminados_km2",
        "superficie_fuera_eliminada_km2",
        "area_antes_km2",
        "area_despues_km2",
        "cambios_area_pct",
        "reasignacion",
        "fidelidad",
        "reparaciones",
        "umbrales",
        "metodo",
    ):
        if field not in reconciliation:
            error(f"limits.json: falta 'reconciliacion.{field}'")
    if reconciliation.get("crs_metrico") != "EPSG:32717":
        error("limits.json: la reconciliación debe declarar EPSG:32717")

    # Advertencias de fidelidad: no son errores topológicos, pero no se ocultan.
    fidelity = reconciliation.get("fidelidad") or {}
    for name, item in fidelity.items():
        rec = item.get("simplificada_a_reconciliada") or {}
        delta = rec.get("delta_area_km2")
        if isinstance(delta, (int, float)) and abs(delta) > TOPOLOGY_TOLERANCES.error_km2:
            aviso(
                f"limits.json: fidelidad {name}: la reconciliación cambia "
                f"{delta:+.4f} km² (> {TOPOLOGY_TOLERANCES.error_km2:.3f} km²)"
            )
        p95 = rec.get("distancia_p95_limite_m")
        if (
            isinstance(p95, (int, float))
            and p95 > TOPOLOGY_TOLERANCES.boundary_warn_m
        ):
            aviso(
                f"limits.json: fidelidad {name}: p95 de límite {p95:.1f} m "
                f"(> {TOPOLOGY_TOLERANCES.boundary_warn_m:.1f} m)"
            )
    reassignment = reconciliation.get("reasignacion") or {}
    proximity = reassignment.get("superficie_asignada_por_proximidad_km2")
    if isinstance(proximity, (int, float)) and proximity > TOPOLOGY_TOLERANCES.error_km2:
        aviso(
            f"limits.json: {proximity:.4f} km² asignados por proximidad, "
            "sin solapamiento con la subcuenca de destino"
        )
    for audit in reconciliation.get("reparaciones") or []:
        aviso(
            f"limits.json: reparación registrada en {audit.get('nombre')}: "
            f"{audit.get('nota') or 'sin detalle'}"
        )

    print(f"  limits: {report.summary()}")
    return data


def check_topology():
    cuenca_data = cargar_json(WEB_DATA / "cuenca.geojson")
    subs_data = cargar_json(WEB_DATA / "subcuencas.geojson")
    if not cuenca_data or not subs_data:
        return
    raw_basin = geom_of(cuenca_data["features"][0])
    basin_audit = inspect_geometry(raw_basin, "cuenca.geojson")
    report_geometry_audit("cuenca.geojson", basin_audit)
    if basin_audit.empty or not basin_audit.valid:
        return
    try:
        basin = as_polygonal(raw_basin)
    except ValueError as exc:
        error(f"cuenca.geojson: {exc}")
        return
    if basin is None:
        error("cuenca.geojson: geometría vacía")
        return
    declared = (cuenca_data["features"][0].get("properties") or {}).get("area_km2")
    measured = geodesic_km2(basin)
    if not isinstance(declared, (int, float)) or measured <= 0 or abs(measured - float(declared)) / measured > BASIN_AREA_TOLERANCE:
        error(f"cuenca.geojson: área declarada {declared} vs medida {measured:.2f} km²")

    named = []
    hole_notes: dict[str, str] = {}
    for feature in subs_data.get("features", []):
        raw_geom = geom_of(feature)
        props = feature.get("properties") or {}
        name = props.get("nombre", "?")
        audit = inspect_geometry(raw_geom, f"subcuencas.geojson: {name}")
        report_geometry_audit("subcuencas.geojson", audit)
        if audit.empty or not audit.valid:
            continue
        try:
            geom = as_polygonal(raw_geom)
        except ValueError as exc:
            error(f"subcuencas.geojson: {name}: {exc}")
            continue
        if geom is None:
            error(f"subcuencas.geojson: {name} está vacía")
            continue
        declared_sub = props.get("area_km2")
        area = geodesic_km2(geom)
        if (
            not isinstance(declared_sub, (int, float))
            or area <= 0
            or abs(area - float(declared_sub)) / area > BASIN_AREA_TOLERANCE
        ):
            error(f"subcuencas.geojson: {name} declara {declared_sub} km²; mide {area:.2f} km²")
        expected = "bajo-piura-derivado" if name == "Bajo Piura" else "ana-subcuencas"
        if props.get("fuente") != expected:
            error(
                f"subcuencas.geojson: {name} usa la fuente '{props.get('fuente')}'; "
                f"se esperaba '{expected}'"
            )
        if props.get("motivo_hueco"):
            hole_notes[name] = str(props["motivo_hueco"])
        named.append((name, geom))

    if not any(name == "Bajo Piura" for name, _ in named):
        error("subcuencas.geojson: falta la subcuenca derivada 'Bajo Piura'")

    report = audit_partition(basin, named, TOPOLOGY_TOLERANCES, hole_notes=hole_notes)
    add_findings(report.findings, "subcuencas.geojson")
    print(f"  topología: {report.summary()}")


def check_rivers():
    cuenca = cargar_json(WEB_DATA / "cuenca.geojson")
    riv = cargar_json(WEB_DATA / "red_hidrica.geojson")
    if not cuenca or not riv:
        return
    basin = load_valid_basin("red_hidrica.geojson")
    if basin is None:
        return
    total = 0.0
    outside = 0.0
    bad = 0
    for feature in riv.get("features", []):
        geom = geom_of(feature)
        if geom.geom_type != "LineString":
            error("red_hidrica.geojson: se esperaban LineString")
            continue
        if not geom.is_valid or not geom.is_simple:
            error("red_hidrica.geojson: línea inválida o autointersectada")
        total += geom.length
        out = geom.difference(basin).length
        outside += out
        if out > RIVER_TOLERANCE_DEG:
            bad += 1
    if bad:
        error(f"red_hidrica.geojson: {bad} líneas fuera de la cuenca")
    share = outside / total if total else 0
    if share > 0.0001:
        error(f"red_hidrica.geojson: {share * 100:.3f} % de la red queda fuera de la cuenca")
    print(f"  red hídrica: {len(riv.get('features', []))} tramos · fuera {outside * 111:.0f} m")


def check_places():
    cuenca = cargar_json(WEB_DATA / "cuenca.geojson")
    lugares = cargar_json(WEB_DATA / "lugares.geojson")
    if not cuenca or not lugares:
        return
    basin = load_valid_basin("lugares.geojson")
    if basin is None:
        return
    osm = cargar_json(ROOT / "data" / "raw" / "lugares_osm.json")
    nodos = (osm or {}).get("lugares", {})
    for feature in lugares.get("features", []):
        props = feature.get("properties") or {}
        point = geom_of(feature)
        if point.geom_type != "Point":
            error("lugares.geojson: se esperaban puntos")
            continue
        nodo = nodos.get(props.get("nombre"))
        if nodo is None:
            error(f"lugares.geojson: {props.get('nombre')} no tiene nodo en lugares_osm.json")
        else:
            desvio = haversine_km((point.y, point.x), (nodo["lat"], nodo["lon"]))
            if desvio > 0.05:
                error(f"lugares.geojson: {props.get('nombre')} está a {desvio:.1f} km de su nodo OSM")
        inside = basin.covers(point)
        if not inside and not props.get("fuera_cuenca"):
            error(f"lugares.geojson: {props.get('nombre')} queda fuera de la cuenca sin marca")
    print(f"  lugares: {len(lugares.get('features', []))} puntos")


def check_flood():
    path = WEB_DATA / "flood_2017.geojson"
    data = cargar_json(path)
    if not data:
        return
    features = data.get("features") or []
    if not features:
        error("flood_2017.geojson: no tiene elementos")
        return
    total = 0.0
    for feature in features:
        props = feature.get("properties") or {}
        for campo in (
            "evento",
            "zona",
            "aoi",
            "fecha",
            "fecha_texto",
            "sensores",
            "observaciones",
            "clase",
            "area_km2",
            "area_original_km2",
            "area_observaciones_sum_km2",
            "solapamiento_observaciones_km2",
            "area_union_original_km2",
            "area_filtrada_km2",
            "area_simplificada_km2",
            "area_publicada_utm_km2",
            "area_publicada_geodesica_km2",
            "auditoria_geometrica",
            "fuente",
            "metodo",
            "cobertura",
            "esquematico",
            "advertencia",
        ):
            if campo not in props:
                error(f"flood_2017.geojson: falta '{campo}' en {props.get('aoi', '?')}")
        if props.get("fuente") != "copernicus-ems-emsr199":
            error(f"flood_2017.geojson: fuente inesperada '{props.get('fuente')}'")
        if props.get("clase") != "Flooded Area":
            error("flood_2017.geojson: la capa publicada debe ser solo 'Flooded Area'")
        if props.get("esquematico") is not False:
            error("flood_2017.geojson: la mancha no debe marcarse como esquemática")
        if "no es una mancha simultánea" not in str(props.get("metodo", "")):
            error("flood_2017.geojson: el método debe declarar que es una unión de fechas")
        if not props.get("advertencia"):
            error("flood_2017.geojson: falta la advertencia de metadatos del producto")

        audit = props.get("auditoria_geometrica")
        if not isinstance(audit, dict):
            error("flood_2017.geojson: 'auditoria_geometrica' debe ser un objeto")
        else:
            if audit.get("crs") != "EPSG:32717":
                error("flood_2017.geojson: la auditoría geométrica debe usar EPSG:32717")
            if audit.get("informe") != "flood_2017_audit.json":
                error("flood_2017.geojson: la auditoría debe apuntar a flood_2017_audit.json")
            for field in (
                "iou_union_filtrada",
                "iou_filtrada_simplificada",
                "iou_simplificada_publicada",
            ):
                value = audit.get(field)
                if not _is_number(value) or not 0.0 <= value <= 1.000001:
                    error(f"flood_2017.geojson: '{field}' fuera de [0, 1]")
            componentes_auditoria = audit.get("componentes")
            if not isinstance(componentes_auditoria, dict):
                error("flood_2017.geojson: 'auditoria_geometrica.componentes' inválido")
            else:
                for name in ("union_original", "filtrada", "simplificada", "publicada"):
                    value = componentes_auditoria.get(name)
                    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                        error(f"flood_2017.geojson: componente '{name}' inválido")
            for field in (
                "superficie_eliminada_filtro_km2",
                "cambio_area_simplificacion_km2",
                "cambio_area_reproyeccion_redondeo_km2",
            ):
                if not _is_number(audit.get(field)):
                    error(f"flood_2017.geojson: '{field}' inválido")

        repairs = props.get("reparaciones") or []
        if not isinstance(repairs, list):
            error("flood_2017.geojson: 'reparaciones' debe ser una lista")
        for repair in repairs:
            if not isinstance(repair, dict):
                error("flood_2017.geojson: reparación con formato inválido")
                continue
            aviso(
                f"flood_2017.geojson: {props.get('aoi')} reparó una geometría "
                f"({repair.get('motivo') or 'sin motivo'})"
            )

        observations = props.get("observaciones")
        if not isinstance(observations, list) or not observations:
            error(f"flood_2017.geojson: {props.get('aoi', '?')} no tiene observaciones por fecha")
            observations = []
        obs_areas = []
        obs_dates = []
        for obs in observations:
            if not isinstance(obs, dict):
                error("flood_2017.geojson: observación con formato inválido")
                continue
            for field in ("fecha", "sensor", "area_original_km2", "partes"):
                if field not in obs:
                    error(f"flood_2017.geojson: observación sin '{field}' en {props.get('aoi', '?')}")
            fecha = obs.get("fecha")
            if isinstance(fecha, str) and FECHA_RE.match(fecha):
                obs_dates.append(fecha)
            elif fecha is None:
                obs_dates.append(None)
            else:
                error(f"flood_2017.geojson: fecha de observación inválida '{fecha}'")
            area_obs = obs.get("area_original_km2")
            if not isinstance(area_obs, (int, float)) or area_obs <= 0:
                error("flood_2017.geojson: área de observación inválida")
            else:
                obs_areas.append(float(area_obs))
            if not isinstance(obs.get("partes"), int) or obs["partes"] <= 0:
                error("flood_2017.geojson: número de partes inválido")

        fechas_declaradas = [fecha for fecha in obs_dates if fecha]
        if any(fecha is None for fecha in obs_dates) or not fechas_declaradas:
            if props.get("fecha") is not None:
                error("flood_2017.geojson: hay fechas ausentes pero 'fecha' no es null")
            if props.get("fecha_texto") != "fecha no declarada":
                error("flood_2017.geojson: las fechas ausentes deben declararse explícitamente")
        else:
            expected = (
                fechas_declaradas[0]
                if len(fechas_declaradas) == 1
                else f"{min(fechas_declaradas)}/{max(fechas_declaradas)}"
            )
            if props.get("fecha") != expected:
                error(
                    f"flood_2017.geojson: fecha '{props.get('fecha')}' no coincide con "
                    f"las observaciones ({expected})"
                )
        obs_sum = sum(obs_areas) if obs_areas else 0.0
        obs_max = max(obs_areas) if obs_areas else 0.0
        declared_sum = props.get("area_observaciones_sum_km2")
        overlap = props.get("solapamiento_observaciones_km2")
        union = props.get("area_union_original_km2")
        filtered = props.get("area_filtrada_km2")
        simplified = props.get("area_simplificada_km2")
        published_utm = props.get("area_publicada_utm_km2")
        published_geo = props.get("area_publicada_geodesica_km2")

        for label, value in (
            ("area_observaciones_sum_km2", declared_sum),
            ("solapamiento_observaciones_km2", overlap),
            ("area_union_original_km2", union),
            ("area_filtrada_km2", filtered),
            ("area_simplificada_km2", simplified),
            ("area_publicada_utm_km2", published_utm),
            ("area_publicada_geodesica_km2", published_geo),
        ):
            if not isinstance(value, (int, float)) or value < 0:
                error(f"flood_2017.geojson: '{label}' inválido en {props.get('aoi', '?')}")

        if obs_areas:
            if not isinstance(declared_sum, (int, float)) or abs(
                float(declared_sum) - obs_sum
            ) > 0.01:
                error(
                    "flood_2017.geojson: la suma de observaciones no coincide con "
                    f"las áreas por fecha ({declared_sum} vs {obs_sum:.3f})"
                )
            if not isinstance(overlap, (int, float)) or overlap < 0:
                error("flood_2017.geojson: solapamiento de observaciones inválido")
            elif not isinstance(union, (int, float)):
                error("flood_2017.geojson: unión original inválida")
            elif abs((obs_sum - float(overlap)) - float(union)) > 0.02:
                error(
                    "flood_2017.geojson: suma de observaciones − solapamiento "
                    f"no coincide con la unión ({obs_sum - float(overlap):.3f} vs {union})"
                )
            if not isinstance(union, (int, float)) or not (
                obs_max - 0.01 <= float(union) <= obs_sum + 0.01
            ):
                error(
                    "flood_2017.geojson: la unión original no está entre la mayor "
                    "observación y la suma de observaciones"
                )
        area_original = props.get("area_original_km2")
        if not isinstance(area_original, (int, float)) or not isinstance(union, (int, float)):
            error("flood_2017.geojson: falta el área original o la unión")
        elif abs(float(area_original) - float(union)) > 0.001:
            error(
                "flood_2017.geojson: area_original_km2 debe ser la unión original "
                f"({area_original} vs {union})"
            )
        if isinstance(filtered, (int, float)) and isinstance(union, (int, float)):
            if filtered > union + 0.01:
                error("flood_2017.geojson: el área filtrada supera la unión original")

        area = props.get("area_km2")
        geom = geom_of(feature)
        if not geom.is_valid:
            error(f"flood_2017.geojson: geometría inválida en {props.get('aoi')}")
        measured = utm_km2(geom)
        measured_geo = geodesic_km2(geom)
        if not isinstance(area, (int, float)) or area <= 0:
            error(f"flood_2017.geojson: área inválida en {props.get('aoi', '?')}")
            continue

        if abs(measured - float(area)) > 0.01:
            error(f"flood_2017.geojson: área declarada {area} vs medida {measured:.3f} km² (UTM)")
        if isinstance(published_utm, (int, float)) and abs(
            measured - float(published_utm)
        ) > 0.01:
            error(
                "flood_2017.geojson: area_publicada_utm_km2 no coincide con la "
                f"geometría publicada ({published_utm} vs {measured:.3f})"
            )
        if isinstance(published_geo, (int, float)) and abs(
            measured_geo - float(published_geo)
        ) > 0.01:
            error(
                "flood_2017.geojson: area_publicada_geodesica_km2 no coincide con "
                f"la geometría publicada ({published_geo} vs {measured_geo:.3f})"
            )
        if isinstance(simplified, (int, float)) and abs(
            float(simplified) - float(area)
        ) > 0.01:
            error(
                "flood_2017.geojson: area_simplificada_km2 no coincide con el "
                f"área publicada ({simplified} vs {area})"
            )
        total += float(area)
    if not 500 <= total <= 600:
        error(f"flood_2017.geojson: área total {total:.3f} km² fuera del rango esperado (500–600)")
    size = path.stat().st_size
    if size > 1_500_000:
        error(f"flood_2017.geojson: {size / 1e6:.2f} MB; conviene simplificar más")
    print(f"  flood_2017: {len(features)} zonas · {total:.3f} km² · {size / 1e3:.0f} kB")


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_flood_audit():
    """Valida el informe de fidelidad geométrica de la mancha de 2017."""
    path = WEB_DATA / "flood_2017_audit.json"
    data = cargar_json(path)
    if not data:
        return
    if data.get("crs_metrico") != "EPSG:32717":
        error("flood_2017_audit.json: el CRS métrico debe ser EPSG:32717")
    if data.get("fuente") != "copernicus-ems-emsr199":
        error("flood_2017_audit.json: fuente inesperada")
    if not data.get("nota"):
        error("flood_2017_audit.json: falta la nota metodológica")

    flood = cargar_json(WEB_DATA / "flood_2017.geojson")
    if not flood:
        return
    features = {
        (feature.get("properties") or {}).get("aoi"): feature
        for feature in flood.get("features", [])
    }
    aois = data.get("aois") or {}
    if set(aois) != set(features):
        error(
            "flood_2017_audit.json: los AOI del informe no coinciden con la capa "
            f"({sorted(aois)} vs {sorted(features)})"
        )

    stage_names = ("union_a_filtrada", "filtrada_a_simplificada", "simplificada_a_publicada")
    fidelity_fields = (
        "area_fuente_km2",
        "area_objetivo_km2",
        "delta_area_km2",
        "delta_area_pct",
        "iou",
        "diferencia_simetrica_km2",
        "hausdorff_m",
        "distancia_media_limite_m",
        "distancia_p95_limite_m",
        "componentes_fuente",
        "componentes_objetivo",
    )
    component_names = ("union_original", "filtrada", "simplificada", "publicada")
    area_names = (
        "union_original",
        "filtrada",
        "simplificada",
        "publicada_utm",
        "publicada_geodesica",
    )

    for aoi, feature in features.items():
        props = feature.get("properties") or {}
        report = aois.get(aoi)
        if not isinstance(report, dict):
            error(f"flood_2017_audit.json: falta el AOI {aoi}")
            continue

        if report.get("observaciones") != props.get("observaciones"):
            error(f"flood_2017_audit.json: {aoi}: observaciones no coinciden con la capa")
        if report.get("reparaciones") != props.get("reparaciones"):
            error(f"flood_2017_audit.json: {aoi}: reparaciones no coinciden con la capa")

        areas = report.get("areas_km2") or {}
        for name in area_names:
            if not _is_number(areas.get(name)) or areas[name] < 0:
                error(f"flood_2017_audit.json: {aoi}: área inválida '{name}'")

        components = report.get("componentes") or {}
        for name in component_names:
            value = components.get(name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                error(f"flood_2017_audit.json: {aoi}: componentes inválidos '{name}'")

        if _is_number(areas.get("union_original")) and _is_number(props.get("area_union_original_km2")):
            if abs(areas["union_original"] - props["area_union_original_km2"]) > 0.01:
                error(f"flood_2017_audit.json: {aoi}: área original no coincide con la capa")
        if _is_number(areas.get("filtrada")) and _is_number(props.get("area_filtrada_km2")):
            if abs(areas["filtrada"] - props["area_filtrada_km2"]) > 0.01:
                error(f"flood_2017_audit.json: {aoi}: área filtrada no coincide con la capa")
        if _is_number(areas.get("simplificada")) and _is_number(props.get("area_simplificada_km2")):
            if abs(areas["simplificada"] - props["area_simplificada_km2"]) > 0.01:
                error(f"flood_2017_audit.json: {aoi}: área simplificada no coincide con la capa")
        if _is_number(areas.get("publicada_utm")) and _is_number(props.get("area_publicada_utm_km2")):
            if abs(areas["publicada_utm"] - props["area_publicada_utm_km2"]) > 0.01:
                error(f"flood_2017_audit.json: {aoi}: área publicada no coincide con la capa")
        if _is_number(areas.get("publicada_geodesica")) and _is_number(props.get("area_publicada_geodesica_km2")):
            if abs(areas["publicada_geodesica"] - props["area_publicada_geodesica_km2"]) > 0.01:
                error(f"flood_2017_audit.json: {aoi}: área geodésica no coincide con la capa")

        if all(_is_number(areas.get(name)) for name in ("union_original", "filtrada", "simplificada", "publicada_utm")):
            filtrada = areas["filtrada"]
            simplificada = areas["simplificada"]
            publicada = areas["publicada_utm"]
            if _is_number(report.get("superficie_eliminada_filtro_km2")):
                if abs((areas["union_original"] - filtrada) - report["superficie_eliminada_filtro_km2"]) > 0.01:
                    error(f"flood_2017_audit.json: {aoi}: cierre del filtro incorrecto")
            if _is_number(report.get("cambio_area_simplificacion_km2")):
                if abs((simplificada - filtrada) - report["cambio_area_simplificacion_km2"]) > 0.01:
                    error(f"flood_2017_audit.json: {aoi}: cierre de simplificación incorrecto")
            if _is_number(report.get("cambio_area_reproyeccion_redondeo_km2")):
                if abs((publicada - simplificada) - report["cambio_area_reproyeccion_redondeo_km2"]) > 0.01:
                    error(f"flood_2017_audit.json: {aoi}: cierre de reproyección incorrecto")

        fidelity = report.get("fidelidad") or {}
        if set(fidelity) != set(stage_names):
            error(f"flood_2017_audit.json: {aoi}: etapas de fidelidad incompletas")
        for stage in stage_names:
            item = fidelity.get(stage)
            if not isinstance(item, dict):
                error(f"flood_2017_audit.json: {aoi}: falta la etapa '{stage}'")
                continue
            for field in fidelity_fields:
                if field not in item:
                    error(f"flood_2017_audit.json: {aoi}/{stage}: falta '{field}'")
            if not _is_number(item.get("iou")) or not 0.0 <= item["iou"] <= 1.000001:
                error(f"flood_2017_audit.json: {aoi}/{stage}: IoU fuera de [0, 1]")
            for field in (
                "diferencia_simetrica_km2",
                "hausdorff_m",
                "distancia_media_limite_m",
                "distancia_p95_limite_m",
            ):
                value = item.get(field)
                if not _is_number(value) or value < 0:
                    error(f"flood_2017_audit.json: {aoi}/{stage}: '{field}' inválido")
            for field in ("componentes_fuente", "componentes_objetivo"):
                value = item.get(field)
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    error(f"flood_2017_audit.json: {aoi}/{stage}: '{field}' inválido")
            if "hausdorff_metodo" in item and not isinstance(item["hausdorff_metodo"], str):
                error(f"flood_2017_audit.json: {aoi}/{stage}: método de Hausdorff inválido")
            if (
                _is_number(item.get("hausdorff_m"))
                and _is_number(item.get("distancia_p95_limite_m"))
                and item["hausdorff_m"] + 0.5 < item["distancia_p95_limite_m"]
            ):
                error(f"flood_2017_audit.json: {aoi}/{stage}: Hausdorff menor que el p95")

        pair_checks = (
            ("union_a_filtrada", "union_original", "filtrada"),
            ("filtrada_a_simplificada", "filtrada", "simplificada"),
            ("simplificada_a_publicada", "simplificada", "publicada"),
        )
        for stage, source_name, target_name in pair_checks:
            item = fidelity.get(stage) or {}
            if isinstance(item, dict):
                if item.get("componentes_fuente") != components.get(source_name):
                    error(f"flood_2017_audit.json: {aoi}/{stage}: componentes de fuente no coinciden")
                if item.get("componentes_objetivo") != components.get(target_name):
                    error(f"flood_2017_audit.json: {aoi}/{stage}: componentes de destino no coinciden")

        geom = geom_of(feature)
        published_parts = 1 if geom.geom_type == "Polygon" else len(geom.geoms)
        if components.get("publicada") != published_parts:
            error(
                f"flood_2017_audit.json: {aoi}: componentes publicados "
                f"({components.get('publicada')}) no coinciden con la geometría ({published_parts})"
            )

    print(f"  flood_audit: {len(features)} AOIs · EPSG:32717")


def check_obras():
    path = WEB_DATA / "obras.geojson"
    data = cargar_json(path)
    if not data:
        return
    features = data.get("features") or []
    if len(features) != 2:
        error(f"obras.geojson: se esperaban 2 elementos; hay {len(features)}")
        return
    tipos = set()
    poechos = None
    canal = None
    for feature in features:
        props = feature.get("properties") or {}
        if props.get("fuente") != "obras-esquematicas":
            error("obras.geojson: fuente inesperada; debe ser 'obras-esquematicas'")
        if props.get("esquematico") is not True:
            error("obras.geojson: falta la marca 'esquematico: true'")
        if not props.get("nota"):
            error("obras.geojson: falta la nota de límite")
        tipos.add(props.get("tipo"))
        geom = geom_of(feature)
        if props.get("tipo") == "represa":
            if geom.geom_type != "Point":
                error("obras.geojson: Poechos debe ser un punto de referencia")
            else:
                poechos = (geom.x, geom.y)
        if props.get("tipo") == "canal":
            if geom.geom_type != "LineString":
                error("obras.geojson: el canal debe ser una línea esquemática")
            else:
                canal = geom
    if tipos != {"represa", "canal"}:
        error(f"obras.geojson: tipos inesperados {sorted(tipos)}")
    if poechos and haversine_km(poechos, POECHOS) > 2:
        error("obras.geojson: Poechos está a más de 2 km del dique documentado")
    if canal:
        ends = [canal.coords[0], canal.coords[-1]]
        if haversine_km(tuple(ends[0]), POECHOS) > 2 or haversine_km(tuple(ends[-1]), CURUMUY) > 3:
            error("obras.geojson: el canal esquemático no empieza en Poechos y termina en Curumuy")
    print(f"  obras: {len(features)} referencias esquemáticas")


def check_cortes():
    cortes = cargar_json(WEB_DATA / "cortes.geojson")
    perfiles = cargar_json(WEB_DATA / "cortes_perfiles.json")
    cuenca = cargar_json(WEB_DATA / "cuenca.geojson")
    network = cargar_json(RAW / "network.json")
    if not cortes or not perfiles:
        return
    basin = load_valid_basin("cortes.geojson") if cuenca else None
    ids = {f.get("properties", {}).get("id") for f in cortes.get("features", [])}
    perfiles_data = perfiles.get("perfiles") or {}
    for campo in ["resolucion_fuente_m", "resolucion_efectiva_m", "resolucion_malla_m"]:
        if not perfiles.get(campo):
            error(f"cortes_perfiles.json: falta '{campo}'")
    faltan = ids - set(perfiles_data)
    sobran = set(perfiles_data) - ids
    if faltan:
        error(f"cortes sin perfil: {sorted(faltan)}")
    if sobran:
        error(f"perfiles sin corte: {sorted(sobran)}")

    rivers = network.get("rivers", []) if network else []
    effective = float(perfiles.get("resolucion_efectiva_m") or 0)
    for feature in cortes.get("features", []):
        props = feature.get("properties") or {}
        geom = geom_of(feature)
        if basin is not None and not basin.covers(geom):
            error(f"corte {props.get('id')}: no está dentro de la cuenca")
        if not any(
            LineString(r["coords"]).intersects(geom)
            for r in rivers
            if r.get("upland", 0) >= 500 and len(r.get("coords", [])) >= 2
        ):
            error(f"corte {props.get('id')}: no cruza la red hídrica")
        coords = list(geom.coords)
        measured = haversine_km(coords[0], coords[-1])
        if abs(float(props.get("longitud_km", 0)) - measured) > 1:
            error(f"corte {props.get('id')}: longitud declarada {props.get('longitud_km')} vs {measured:.1f} km")

    for fid, perfil in perfiles_data.items():
        dist = perfil.get("dist_km") or []
        elev = perfil.get("elev_m") or []
        if len(dist) != len(elev) or len(dist) < 2:
            error(f"perfil {fid}: dist_km y elev_m no coinciden o son muy cortos")
            continue
        if any(b < a for a, b in zip(dist, dist[1:])):
            error(f"perfil {fid}: distancias no monótonas")
        if any(v is None for v in elev):
            aviso(f"perfil {fid}: contiene elevaciones nulas")
        paso = (dist[-1] - dist[0]) * 1000 / (len(dist) - 1)
        declarado = perfil.get("paso_perfil_m")
        if declarado is None:
            error(f"perfil {fid}: falta paso_perfil_m")
        elif abs(paso - float(declarado)) > max(1.0, paso * 0.02):
            error(f"perfil {fid}: paso declarado {declarado} m; real {paso:.1f} m")
        if effective and paso < effective * PROFILE_STEP_TOLERANCE:
            error(f"perfil {fid}: paso {paso:.1f} m < resolución efectiva {effective:.0f} m")
        declared_len = perfil.get("longitud_km")
        if declared_len is not None and abs(float(declared_len) - dist[-1]) > 0.05:
            error(f"perfil {fid}: longitud declarada {declared_len} vs perfil {dist[-1]}")
        if perfil.get("elev_min_m") is None or perfil.get("elev_max_m") is None:
            error(f"perfil {fid}: faltan cotas")
    print(f"  cortes: {len(ids)} · perfiles: {len(perfiles_data)} · resolución efectiva {effective:.0f} m")


def check_grid():
    meta_path = WEB_DATA / "dem_grid.meta.json"
    bin_path = WEB_DATA / "dem_grid.bin"
    meta = cargar_json(meta_path)
    if not meta or not bin_path.exists():
        return
    esperado = meta.get("width", 0) * meta.get("height", 0) * 2
    real = bin_path.stat().st_size
    if esperado != real:
        error(f"dem_grid.bin: {real} bytes; se esperaban {esperado} para {meta.get('width')}×{meta.get('height')} Int16")
    bbox = meta.get("bbox") or []
    if len(bbox) != 4:
        error("dem_grid.meta.json: bbox inválido")
    else:
        west, south, east, north = bbox
        lon_res = 111_320 * abs(east - west) * math.cos(math.radians((south + north) / 2)) / max(meta.get("width", 1), 1)
        lat_res = 110_540 * abs(north - south) / max(meta.get("height", 1), 1)
        declared = meta.get("resolution_m_aprox")
        if not declared or abs(float(declared) - max(lon_res, lat_res)) / max(lon_res, lat_res) > 0.10:
            error(f"dem_grid.meta.json: resolución declarada {declared} vs calculada {max(lon_res, lat_res):.0f} m")
        if meta.get("row_order") != "north-to-south":
            error("dem_grid.meta.json: row_order debe ser north-to-south")
        if meta.get("dtype") != "int16" or meta.get("byte_order") != "little":
            error("dem_grid.meta.json: dtype/byte_order inesperados")
    print(f"  dem_grid: {real / 1e3:.0f} kB · {meta.get('width')}×{meta.get('height')}")


def check_glb(path: Path) -> None:
    """Valida cabecera, chunks, bufferViews, accessors, meshes y extensiones."""
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        error(f"{path.relative_to(ROOT)} no es un GLB válido")
        return
    version = int.from_bytes(data[4:8], "little")
    if version != 2:
        error(f"{path.relative_to(ROOT)}: versión glTF {version}; se esperaba 2")
        return
    total = int.from_bytes(data[8:12], "little")
    if total != len(data):
        error(f"{path.relative_to(ROOT)}: longitud de cabecera {total} != {len(data)}")
    off = 12
    chunks = []
    while off + 8 <= len(data):
        length, kind = struct.unpack_from("<II", data, off)
        off += 8
        if off + length > len(data):
            error(f"{path.relative_to(ROOT)}: chunk fuera de límites")
            return
        chunks.append((kind, data[off:off + length]))
        off += length
    if off != len(data):
        error(f"{path.relative_to(ROOT)}: bytes sobrantes tras los chunks")
    json_chunk = next((c[1] for c in chunks if c[0] == 0x4E4F534A), None)
    bin_chunk = next((c[1] for c in chunks if c[0] == 0x004E4942), None)
    if json_chunk is None:
        error(f"{path.relative_to(ROOT)}: falta el chunk JSON")
        return
    try:
        gltf = json.loads(json_chunk.decode("utf-8").rstrip(" \x00"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        error(f"{path.relative_to(ROOT)}: JSON inválido ({exc})")
        return

    buffers = gltf.get("buffers") or []
    if buffers and bin_chunk is not None and int(buffers[0].get("byteLength", 0)) > len(bin_chunk):
        error(f"{path.name}: buffer mayor que el chunk BIN")
    views = gltf.get("bufferViews") or []
    for i, view in enumerate(views):
        if view.get("buffer", 0) != 0:
            error(f"{path.name}: bufferView {i} apunta a otro buffer")
        if int(view.get("byteOffset", 0)) + int(view.get("byteLength", 0)) > len(bin_chunk or b""):
            error(f"{path.name}: bufferView {i} fuera del BIN")
    components = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
    types = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
    for i, accessor in enumerate(gltf.get("accessors") or []):
        view_index = accessor.get("bufferView")
        if view_index is not None and not 0 <= int(view_index) < len(views):
            error(f"{path.name}: accessor {i} con bufferView inexistente")
            continue
        size = int(accessor.get("count", 0)) * components.get(accessor.get("componentType"), 0) * types.get(accessor.get("type"), 0)
        if view_index is not None and size:
            view = views[int(view_index)]
            if int(accessor.get("byteOffset", 0)) + size > int(view.get("byteLength", 0)):
                error(f"{path.name}: accessor {i} fuera del bufferView")
    for i, mesh in enumerate(gltf.get("meshes") or []):
        for primitive in mesh.get("primitives") or []:
            for accessor in (primitive.get("attributes") or {}).values():
                if not 0 <= int(accessor) < len(gltf.get("accessors") or []):
                    error(f"{path.name}: mesh {i} con accessor inexistente")
            draco = (primitive.get("extensions") or {}).get("KHR_draco_mesh_compression")
            if draco and not 0 <= int(draco.get("bufferView", -1)) < len(views):
                error(f"{path.name}: Draco con bufferView inexistente")
    extensiones = set(gltf.get("extensionsUsed") or []) | set(gltf.get("extensionsRequired") or [])
    if "KHR_draco_mesh_compression" not in extensiones:
        aviso(f"{path.name} no declara compresión Draco; el visor seguirá funcionando")
    names = [str(node.get("name", "")) for node in gltf.get("nodes") or []]
    if any("Naciente" in name for name in names):
        aviso(
            "piura.glb todavía contiene el rótulo «Naciente ~2 700 m»; "
            "el visor lo oculta, pero debe retirarse en la próxima exportación"
        )
    print(f"  GLB: {len(gltf.get('nodes', []))} nodos · {len(views)} bufferViews · {len(gltf.get('meshes', []))} mallas")


def check_model():
    if not MODEL.exists():
        error("falta web/public/models/piura.glb")
        return
    for name in DRACO_FILES:
        if not (DRACO / name).exists():
            error(f"falta web/public/draco/{name}")
    check_glb(MODEL)
    mb = MODEL.stat().st_size / 1e6
    if mb > 4:
        aviso(f"piura.glb pesa {mb:.1f} MB; conviene optimizarlo (Draco o malla más ligera)")
    print(f"  modelo: {mb:.1f} MB")


def check_sync():
    # Estas imágenes se generan solo para la web; relieve_info.json es metadata
    # interna del ETL y no se publica.
    web_only = {
        "flood_2017.jpg",
        "relieve.jpg",
        "relieve_info.json",
        "ciudad-contexto.jpg",
        "ciudad-contexto.json",
        "pluvial-contexto.jpg",
        "pluvial-contexto.json",
    }
    for path in sorted(WEB_DATA.glob("*")):
        if path.name in web_only:
            continue
        twin = PROCESSED / path.name
        if not twin.exists():
            aviso(f"{path.name}: no existe la copia en data/processed")
        elif twin.read_bytes() != path.read_bytes():
            error(f"{path.name}: data/processed y web/public/data difieren")


def check_ciudad():
    """Valida la figura de contexto del módulo ciudad y su contrato mínimo."""
    img = WEB_DATA / "ciudad-contexto.jpg"
    if not img.exists() or img.stat().st_size == 0:
        error("falta web/public/data/ciudad-contexto.jpg o está vacío")
        return
    meta = cargar_json(WEB_DATA / "ciudad-contexto.json")
    if meta is None:
        return
    bbox = meta.get("bbox")
    if not (
        isinstance(bbox, list)
        and len(bbox) == 4
        and all(isinstance(v, (int, float)) for v in bbox)
    ):
        error("ciudad-contexto.json: bbox debe tener cuatro números")
    fuentes = meta.get("fuentes")
    if not isinstance(fuentes, list) or not fuentes:
        error("ciudad-contexto.json: fuentes debe ser una lista no vacía")
    limitaciones = str(meta.get("limitaciones") or "")
    advertencia = str(meta.get("advertencia") or "")
    if "No es un mapa de riesgo" not in limitaciones:
        error("ciudad-contexto.json: falta el límite 'No es un mapa de riesgo'")
    if "No usar para evacuación" not in advertencia:
        error("ciudad-contexto.json: falta la advertencia de no uso para evacuación")
    print(f"  ciudad_contexto: {img.stat().st_size / 1e3:.0f} kB · bbox {bbox}")


def check_pluvial(ids: dict[str, dict]):
    """Valida la lámina de contexto pluvial y su contrato mínimo."""
    img = WEB_DATA / "pluvial-contexto.jpg"
    if not img.exists() or img.stat().st_size == 0:
        error("falta web/public/data/pluvial-contexto.jpg o está vacío")
        return
    meta = cargar_json(WEB_DATA / "pluvial-contexto.json")
    if meta is None:
        return
    bbox = meta.get("bbox")
    if not (
        isinstance(bbox, list)
        and len(bbox) == 4
        and all(isinstance(v, (int, float)) for v in bbox)
    ):
        error("pluvial-contexto.json: bbox debe tener cuatro números")
    fuentes = meta.get("fuentes")
    if not isinstance(fuentes, list) or not fuentes:
        error("pluvial-contexto.json: fuentes debe ser una lista no vacía")
    else:
        for fid in fuentes:
            if fid not in ids:
                error(f"pluvial-contexto.json: fuente desconocida '{fid}'")
            elif ids[fid].get("publicacion") == "bloqueada":
                error(f"pluvial-contexto.json: usa la fuente bloqueada '{fid}'")
    limitaciones = str(meta.get("limitaciones") or "")
    advertencia = str(meta.get("advertencia") or "")
    if "No es un mapa de riesgo" not in limitaciones:
        error("pluvial-contexto.json: falta el límite 'No es un mapa de riesgo'")
    if "No usar para evacuación" not in advertencia:
        error("pluvial-contexto.json: falta la advertencia de no uso para evacuación")
    if "drenaje" not in limitaciones.lower():
        error("pluvial-contexto.json: el límite debe declarar el drenaje incompleto")
    print(
        f"  pluvial_contexto: {img.stat().st_size / 1e3:.0f} kB · "
        f"fuentes {len(fuentes)} · bbox {bbox}"
    )


def check_presupuesto():
    pesos = [p.stat().st_size for p in WEB_DATA.glob("*") if p.name not in {"dem_grid.bin"}]
    total = sum(pesos)
    print(f"  datos publicados: {total / 1e3:.0f} kB")
    if total > 2_000_000:
        aviso(f"los datos publicados superan 2 MB ({total / 1e6:.2f} MB)")


def main() -> int:
    print("validando datos del atlas")
    ids = check_sources()
    check_licencias(ids)
    check_page_sources(ids)
    check_page_areas()
    check_citation()
    check_raw_limits()
    check_layer_fuentes(ids)
    check_topology()
    check_rivers()
    check_places()
    check_flood()
    check_flood_audit()
    check_obras()
    check_cortes()
    check_grid()
    check_model()
    check_ciudad()
    check_pluvial(ids)
    check_sync()
    check_presupuesto()

    if avisos:
        print("\navisos:")
        for msg in avisos:
            print(f"  - {msg}")
    if errores:
        print("\nerrores:")
        for msg in errores:
            print(f"  - {msg}")
        return 1
    if avisos:
        print(f"\nsin errores; {len(avisos)} aviso(s) declarado(s)")
    else:
        print("\ntodo en orden")
    return 0


if __name__ == "__main__":
    sys.exit(main())
