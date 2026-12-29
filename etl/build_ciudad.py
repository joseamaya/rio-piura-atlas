#!/usr/bin/env python3
"""Genera la figura de contexto del módulo ciudad (Piura y Castilla).

Entrada:  web/public/data/{flood_2017,red_hidrica,lugares}.geojson
Salida:   web/public/data/ciudad-contexto.jpg y ciudad-contexto.json

La figura no crea geometría nueva: compone capas ya publicadas. La mancha es la
unión de observaciones de Copernicus EMSR199; el río, HydroRIVERS; los puntos,
nodos de localidad de OpenStreetMap. No se dibujan cuencas ciegas, zonas de
evacuación ni un área urbana que no tenga fuente.

Uso:
    python3 etl/build_ciudad.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "public" / "data"
OUT = ROOT / "data" / "processed"

# Ventana urbana: incluye Piura, Castilla, Catacaos y la mancha de 2017 al sur.
# No es un límite administrativo ni un área urbana oficial.
CITY_BBOX = (-80.85, -5.43, -80.52, -5.14)
WIDTH = 1200
FOOTER_H = 142

PAPER = (245, 241, 230)
INK = (22, 32, 30)
MUTED = (85, 96, 91)
LINE = (213, 206, 189)
FLOOD_FILL = (184, 214, 222)
FLOOD_LINE = (31, 93, 112)
RIVER = (29, 106, 134)
CITY = (22, 32, 30)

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

CITY_LABELS = {
    "Piura": {"dx": -16, "dy": -10, "anchor": "rm", "size": 30, "bold": True},
    "Castilla": {"dx": 16, "dy": -10, "anchor": "lm", "size": 28, "bold": True},
    "Catacaos": {"dx": 16, "dy": 8, "anchor": "lm", "size": 23, "bold": False},
}


def load(name: str):
    return json.loads((WEB / name).read_text(encoding="utf-8"))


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
    """Línea discontinua en píxeles; señala una red derivada, no un eje oficial."""
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        if not length:
            continue
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        t = 0.0
        while t < length:
            end = min(t + dash, length)
            draw.line(
                (
                    (x1 + ux * t, y1 + uy * t),
                    (x1 + ux * end, y1 + uy * end),
                ),
                fill=fill,
                width=width,
            )
            t += dash + gap


def draw_legend(draw, box):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=4, fill=PAPER, outline=LINE, width=1)
    x = x0 + 16
    y = y0 + 16

    draw.rectangle((x, y, x + 30, y + 16), fill=FLOOD_FILL, outline=FLOOD_LINE, width=1)
    label(draw, (x + 42, y + 8), "Inundación observada · marzo de 2017", size=16, anchor="lm")
    y += 30

    dashed_line(draw, [(x, y + 8), (x + 30, y + 8)], fill=RIVER, width=3)
    label(draw, (x + 42, y + 8), "Red hídrica derivada ~500 m (HydroRIVERS)", size=15, anchor="lm")
    y += 30

    draw.ellipse((x + 12, y + 2, x + 24, y + 14), fill=CITY, outline=PAPER, width=2)
    label(draw, (x + 42, y + 8), "Ciudad", size=16, anchor="lm")

    label(
        draw,
        (x0 + 16, y1 - 14),
        "Copernicus EMSR199 · AOI10 · 1:76 000–1:80 000",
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
    flood = load("flood_2017.geojson")
    rivers = load("red_hidrica.geojson")
    places = load("lugares.geojson")

    west, south, east, north = CITY_BBOX
    map_h = round(WIDTH * (north - south) / ((east - west) * math.cos(math.radians((south + north) / 2))))
    size = (WIDTH, map_h)

    img = Image.new("RGB", (WIDTH, map_h + FOOTER_H), PAPER)
    map_img = Image.new("RGB", (WIDTH, map_h), PAPER)
    draw = ImageDraw.Draw(map_img)

    # Mancha de 2017. Se dibujan los agujeros con el color del papel para no
    # rellenar cuerpos de agua interiores; el río se traza después.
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
                    draw.polygon(hole_px, fill=PAPER, outline=FLOOD_LINE)

    # Red hídrica derivada (~500 m): discontinua para no sugerir un eje oficial.
    for feat in rivers.get("features", []):
        geom = feat.get("geometry") or {}
        if geom.get("type") != "LineString":
            continue
        points = [px(x, y, CITY_BBOX, size) for x, y in geom.get("coordinates") or []]
        if len(points) < 2:
            continue
        dashed_line(draw, points, fill=RIVER, width=3)

    # Ciudades: solo nodos de localidad ya publicados.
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

    draw_legend(draw, (24, 24, 590, 198))
    draw_scale(draw, CITY_BBOX, size, map_h - 48)
    draw_north(draw, WIDTH - 58, 64)

    # Recorta la red y la mancha al área del mapa antes de añadir el pie.
    img.paste(map_img, (0, 0))
    draw = ImageDraw.Draw(img)

    # Pie de figura dentro de la imagen: se lee incluso fuera del sitio.
    draw.line((0, map_h, WIDTH, map_h), fill=LINE, width=1)
    label(
        draw,
        (28, map_h + 22),
        "Mancha observada en marzo de 2017 (Copernicus EMSR199, AOI10). Es la unión de dos fechas; no es una mancha simultánea.",
        size=16,
        anchor="lm",
        halo=PAPER,
    )
    label(
        draw,
        (28, map_h + 48),
        "La mancha continúa al sur, fuera de esta ventana. En el casco urbano solo aparecen fragmentos.",
        size=16,
        anchor="lm",
        halo=PAPER,
    )
    label(
        draw,
        (28, map_h + 74),
        "No resuelve calles, drenaje ni lluvia local. No es un mapa de riesgo.",
        size=16,
        anchor="lm",
        halo=PAPER,
    )
    label(
        draw,
        (28, map_h + 112),
        "Fuentes: Copernicus EMSR199 · HydroRIVERS (red derivada ~500 m) · OpenStreetMap. Composición: Río Piura Atlas. Sin geometría nueva.",
        size=13,
        fill=MUTED,
        anchor="lm",
        halo=PAPER,
    )

    WEB.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    jpg = WEB / "ciudad-contexto.jpg"
    img.save(jpg, quality=88, optimize=True)
    img.save(OUT / "ciudad-contexto.jpg", quality=88, optimize=True)

    meta = {
        "archivo": "ciudad-contexto.jpg",
        "bbox": list(CITY_BBOX),
        "ancho": WIDTH,
        "alto": map_h + FOOTER_H,
        "crs": "EPSG:4326",
        "escala_aproximada": "no aplica: figura de contexto, no cartografía a escala",
        "fuentes": ["copernicus-ems-emsr199", "hydrorivers", "osm-lugares"],
        "metodo": (
            "composición estática de capas publicadas: mancha EMSR199 (unión de "
            "observaciones), red HydroRIVERS y nodos de localidad OSM; sin "
            "geometría nueva"
        ),
        "limitaciones": (
            "La ventana no es un límite administrativo ni un área urbana oficial. "
            "La mancha es una observación satelital de 1:76 000–1:80 000 y no "
            "resuelve calles, drenaje ni inundación pluvial. No es un mapa de riesgo."
        ),
        "advertencia": (
            "No usar para evacuación ni para decisiones operativas. No se dibujan "
            "cuencas ciegas ni zonas de evacuación porque no hay geometría oficial pública."
        ),
    }
    payload = json.dumps(meta, ensure_ascii=False, indent=2)
    (WEB / "ciudad-contexto.json").write_text(payload + "\n", encoding="utf-8")
    (OUT / "ciudad-contexto.json").write_text(payload + "\n", encoding="utf-8")

    print(f"  ciudad-contexto.jpg      {jpg.stat().st_size / 1e3:7.0f} kB")
    print(f"  ventana {CITY_BBOX} · {WIDTH}×{map_h + FOOTER_H}")


if __name__ == "__main__":
    main()
