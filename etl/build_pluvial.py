#!/usr/bin/env python3
"""Genera la lámina de contexto pluvial del módulo ciudad.

Entrada:  web/public/data/{flood_2017,lugares}.geojson
          web/public/img/relieve-propuesta.jpg + web/public/data/relieve_info.json
          data/raw/osm_drenaje/drenaje_osm.geojson
Salida:   web/public/data/pluvial-contexto.jpg y pluvial-contexto.json

La figura no crea geometría nueva: compone el relieve publicado, la mancha
oficial de 2017, el drenaje colaborativo de OpenStreetMap y los nodos de
localidad. El drenaje se dibuja discontinuo y con aviso: es incompleto y no es
la red oficial. No se dibujan cuencas ciegas, depresiones ni rutas de escorrentía.

Uso:
    python3 etl/download_osm_drainage.py
    python3 etl/build_pluvial.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WEB_DATA = ROOT / "web" / "public" / "data"
WEB_IMG = ROOT / "web" / "public" / "img"
RAW = ROOT / "data" / "raw" / "osm_drenaje"
OUT = ROOT / "data" / "processed"

# Misma ventana que ciudad-contexto: Piura, Castilla, Catacaos y la mancha al sur.
CITY_BBOX = (-80.85, -5.43, -80.52, -5.14)
WIDTH = 1200
FOOTER_H = 166

PAPER = (245, 241, 230)
INK = (22, 32, 30)
MUTED = (85, 96, 91)
LINE = (213, 206, 189)
FLOOD_FILL = (184, 214, 222, 150)
FLOOD_LINE = (31, 93, 112, 230)
DRAIN = (162, 78, 46, 170)
CITY = (22, 32, 30)

CITY_LABELS = {
    "Piura": {"dx": 16, "dy": -10, "anchor": "lm", "size": 30, "bold": True},
    "Castilla": {"dx": -16, "dy": -10, "anchor": "rm", "size": 28, "bold": True},
    "Catacaos": {"dx": 16, "dy": 8, "anchor": "lm", "size": 23, "bold": False},
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def polygons(geom: dict):
    if not geom:
        return []
    if geom.get("type") == "Polygon":
        return [geom.get("coordinates") or []]
    if geom.get("type") == "MultiPolygon":
        return geom.get("coordinates") or []
    return []


def font_path(bold: bool) -> str | None:
    names = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    )
    for name in names:
        if Path(name).exists():
            return name
    return None


def font(size: int, *, bold: bool = False):
    path = font_path(bold)
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def px(lon: float, lat: float, bbox, size) -> tuple[float, float]:
    west, south, east, north = bbox
    width, height = size
    return (
        (lon - west) / (east - west) * width,
        (north - lat) / (north - south) * height,
    )


def label(draw, xy, text, *, size=18, bold=False, fill=INK, anchor="lm", halo=PAPER):
    draw.text(
        xy,
        text,
        font=font(size, bold=bold),
        fill=fill,
        anchor=anchor,
        stroke_width=3,
        stroke_fill=halo,
    )


def dashed_line(draw, points, *, fill, width=2, dash=9, gap=7):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        if not length:
            continue
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        t = 0.0
        while t < length:
            end = min(t + dash, length)
            draw.line(
                ((x1 + ux * t, y1 + uy * t), (x1 + ux * end, y1 + uy * end)),
                fill=fill,
                width=width,
            )
            t += dash + gap


def relief_crop(size, map_h):
    info = load(WEB_DATA / "relieve_info.json")
    img = Image.open(WEB_IMG / "relieve-propuesta.jpg").convert("RGB")
    img_w, img_n = info["bbox"][0], info["bbox"][1]
    img_e, img_s = info["bbox"][2], info["bbox"][3]
    west, south, east, north = CITY_BBOX
    x0 = (west - img_w) / (img_e - img_w) * img.width
    x1 = (east - img_w) / (img_e - img_w) * img.width
    y0 = (img_n - north) / (img_n - img_s) * img.height
    y1 = (img_n - south) / (img_n - img_s) * img.height
    return img.crop((x0, y0, x1, y1)).resize(size)


def draw_legend(draw, box, audit):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=4, fill=PAPER, outline=LINE, width=1)
    x = x0 + 16
    y = y0 + 16

    draw.rectangle((x, y, x + 30, y + 16), fill=(184, 214, 222), outline=(31, 93, 112), width=1)
    label(draw, (x + 42, y + 8), "Inundación observada · marzo de 2017", size=16, anchor="lm")
    y += 30

    dashed_line(draw, [(x, y + 8), (x + 30, y + 8)], fill=(162, 78, 46), width=3)
    label(draw, (x + 42, y + 8), "Drenaje OSM · incluye riego; incompleto", size=15, anchor="lm")
    y += 30

    draw.ellipse((x + 12, y + 2, x + 24, y + 14), fill=CITY, outline=PAPER, width=2)
    label(draw, (x + 42, y + 8), "Ciudad", size=16, anchor="lm")

    label(
        draw,
        (x0 + 16, y1 - 14),
        f"{audit['tramos']} tramos · {audit['longitud_km_total']:.0f} km · {audit['tramos_con_nombre']} con nombre",
        size=13,
        fill=MUTED,
        anchor="lm",
        halo=PAPER,
    )


def draw_scale(draw, bbox, size, y):
    west, south, east, north = bbox
    width, _ = size
    lat = (south + north) / 2
    km_per_deg = 111.32 * math.cos(math.radians(lat))
    bar = 5 / (km_per_deg * (east - west)) * width
    x1 = width - 40
    x0 = x1 - bar
    draw.line((x0, y, x1, y), fill=INK, width=3)
    draw.line((x0, y - 6, x0, y + 6), fill=INK, width=2)
    draw.line((x1, y - 6, x1, y + 6), fill=INK, width=2)
    label(draw, ((x0 + x1) / 2, y - 18), "5 km", size=15, anchor="mm")


def draw_north(draw, x, y):
    draw.polygon(
        [(x, y - 26), (x - 10, y + 10), (x, y + 4), (x + 10, y + 10)],
        fill=INK,
        outline=PAPER,
    )
    label(draw, (x, y - 42), "N", size=18, bold=True, anchor="mm")


def main() -> None:
    flood = load(WEB_DATA / "flood_2017.geojson")
    places = load(WEB_DATA / "lugares.geojson")
    drainage_path = RAW / "drenaje_osm.geojson"
    audit_path = RAW / "auditoria.json"
    if not drainage_path.exists() or not audit_path.exists():
        raise SystemExit(
            "falta el drenaje OSM. Ejecuta primero:\n"
            "  python3 etl/download_osm_drainage.py"
        )
    drainage = load(drainage_path)
    audit = load(audit_path)

    west, south, east, north = CITY_BBOX
    map_h = round(
        WIDTH
        * (north - south)
        / ((east - west) * math.cos(math.radians((south + north) / 2)))
    )
    size = (WIDTH, map_h)

    base = relief_crop(size, map_h).convert("RGBA")

    # La mancha de 2017 se dibuja con transparencia para dejar ver el relieve.
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for feat in flood.get("features", []):
        for poly in polygons(feat.get("geometry") or {}):
            if not poly:
                continue
            ring = [px(x, y, CITY_BBOX, size) for x, y in poly[0]]
            if len(ring) >= 3:
                draw.polygon(ring, fill=FLOOD_FILL, outline=FLOOD_LINE)
            for hole in poly[1:]:
                hole_px = [px(x, y, CITY_BBOX, size) for x, y in hole]
                if len(hole_px) >= 3:
                    draw.polygon(hole_px, fill=(0, 0, 0, 0), outline=FLOOD_LINE)

    # Drenaje colaborativo: discontinuo para no sugerir una red oficial.
    for feat in drainage.get("features", []):
        geom = feat.get("geometry") or {}
        if geom.get("type") != "LineString":
            continue
        points = [px(x, y, CITY_BBOX, size) for x, y in geom.get("coordinates") or []]
        if len(points) < 2:
            continue
        dashed_line(draw, points, fill=DRAIN, width=2, dash=6, gap=6)

    img = Image.alpha_composite(base, overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    for feat in places.get("features", []):
        props = feat.get("properties") or {}
        nombre = props.get("nombre")
        if nombre not in CITY_LABELS:
            continue
        lon, lat = (feat.get("geometry") or {}).get("coordinates") or (None, None)
        if lon is None or lat is None:
            continue
        x, y = px(lon, lat, CITY_BBOX, size)
        if not (0 <= x <= WIDTH and 0 <= y <= map_h):
            continue
        draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=CITY, outline=PAPER, width=3)
        cfg = CITY_LABELS[nombre]
        label(
            draw,
            (x + cfg["dx"], y + cfg["dy"]),
            nombre,
            size=cfg["size"],
            bold=cfg["bold"],
            anchor=cfg["anchor"],
        )

    draw_legend(draw, (24, 24, 620, 198), audit)
    draw_scale(draw, CITY_BBOX, size, map_h - 48)
    draw_north(draw, WIDTH - 58, 64)

    canvas = Image.new("RGB", (WIDTH, map_h + FOOTER_H), PAPER)
    canvas.paste(img, (0, 0))
    draw = ImageDraw.Draw(canvas)

    draw.line((0, map_h, WIDTH, map_h), fill=LINE, width=1)
    label(
        draw,
        (28, map_h + 22),
        "Relieve Copernicus DEM (DSM de 30 m). El drenaje es colaborativo e incompleto; incluye canales de riego y no es la red oficial.",
        size=16,
        anchor="lm",
    )
    label(
        draw,
        (28, map_h + 48),
        "La mancha de 2017 es la unión de observaciones de Copernicus EMSR199; no resuelve calles ni lluvia local.",
        size=16,
        anchor="lm",
    )
    label(
        draw,
        (28, map_h + 74),
        "No se dibujan cuencas ciegas, depresiones ni rutas de escorrentía: no hay geometría oficial pública.",
        size=16,
        anchor="lm",
    )
    label(
        draw,
        (28, map_h + 100),
        "No es un mapa de riesgo ni una guía de evacuación. No usar para decisiones operativas.",
        size=16,
        bold=True,
        anchor="lm",
    )
    label(
        draw,
        (28, map_h + 136),
        "Fuentes: Copernicus DEM · Copernicus EMSR199 · OpenStreetMap (ODbL) · composición Río Piura Atlas. Sin geometría nueva.",
        size=13,
        fill=MUTED,
        anchor="lm",
    )

    WEB_DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    jpg = WEB_DATA / "pluvial-contexto.jpg"
    canvas.save(jpg, quality=88, optimize=True)
    canvas.save(OUT / "pluvial-contexto.jpg", quality=88, optimize=True)

    meta = {
        "archivo": "pluvial-contexto.jpg",
        "bbox": list(CITY_BBOX),
        "ancho": WIDTH,
        "alto": map_h + FOOTER_H,
        "crs": "EPSG:4326",
        "escala_aproximada": "no aplica: figura de contexto, no cartografía a escala",
        "fuentes": [
            "copernicus-dem-30",
            "copernicus-ems-emsr199",
            "osm-drenaje",
            "osm-lugares",
        ],
        "metodo": (
            "composición estática: relieve Copernicus DEM (DSM 30 m), mancha "
            "EMSR199 (unión de observaciones), drenaje OSM discontinuo y nodos "
            "de localidad; sin geometría nueva"
        ),
        "limitaciones": (
            "No es un mapa de riesgo. El relieve es un DSM de 30 m que incluye "
            "edificios y vegetación; no sirve para derivar depresiones urbanas. "
            "El drenaje es colaborativo e incompleto: mezcla riego y drenaje "
            "pluvial y no es la red oficial. La mancha de 2017 no resuelve calles "
            "ni lluvia local."
        ),
        "advertencia": (
            "No usar para evacuación ni para decisiones operativas. No se dibujan "
            "cuencas ciegas, depresiones ni rutas de escorrentía porque no hay "
            "geometría oficial pública."
        ),
        "auditoria_drenaje": {
            "tramos": audit["tramos"],
            "longitud_km": audit["longitud_km_total"],
            "tramos_con_nombre": audit["tramos_con_nombre"],
            "timestamp_osm": audit.get("timestamp_osm"),
            "advertencia": audit["advertencia"],
        },
    }
    payload = json.dumps(meta, ensure_ascii=False, indent=2)
    (WEB_DATA / "pluvial-contexto.json").write_text(payload + "\n", encoding="utf-8")
    (OUT / "pluvial-contexto.json").write_text(payload + "\n", encoding="utf-8")

    print(f"  pluvial-contexto.jpg     {jpg.stat().st_size / 1e3:7.0f} kB")
    print(f"  ventana {CITY_BBOX} · {WIDTH}×{map_h + FOOTER_H}")


if __name__ == "__main__":
    main()
