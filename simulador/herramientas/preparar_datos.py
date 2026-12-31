#!/usr/bin/env python3
"""Convierte los datos abiertos a los archivos que lee Godot (carpeta datos/).

Entradas:
- vectores oficiales Copernicus EMSR199 AOI10 (atlas: data/raw/emsr199/aoi10_piura)
- relieve Copernicus DEM remuestreado a ~143 m (dem.npz del laboratorio)
- edificios, calles, agua y usos de suelo de OpenStreetMap (datos_origen/osm)
- huellas y capa de 2017 de Google Open Buildings (extraer_google.py)

No calcula inundación: solo dibuja los polígonos observados por satélite.
Ejes de Godot: X = este - CX, Z = -(norte - CY), Y = cota en metros (escala 1:1).
"""
import argparse, glob, json, math
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapefile
import shapely
from PIL import Image, ImageDraw, ImageFilter
from pyproj import Transformer
from scipy.ndimage import gaussian_filter, map_coordinates
from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import linemerge, polygonize, unary_union
from shapely.validation import make_valid

from edificios import extruir, unir
from pistas import construir

RAIZ = Path(__file__).resolve().parents[1]
OUT = RAIZ / "datos"
X0, X1, Y0, Y1 = 527000, 547000, 9403000, 9429600      # UTM 17S (EPSG:32717)
CX, CY = (X0 + X1) / 2, (Y0 + Y1) / 2
PASO = 50           # m, malla del terreno
PIX = 4             # m, máscaras
METROS_POR_PISO = 3.0
RECORTE = box(X0, Y0, X1, Y1)
RNG = np.random.default_rng(2017)
A_UTM = Transformer.from_crs(4326, 32717, always_xy=True).transform
A_GEO = Transformer.from_crs(32717, 4326, always_xy=True).transform

ANCHO = {"motorway": 11, "trunk": 11, "primary": 10, "secondary": 9, "tertiary": 8,
         "unclassified": 6, "residential": 6, "living_street": 5, "service": 4,
         "motorway_link": 7, "trunk_link": 7, "primary_link": 7, "secondary_link": 6, "tertiary_link": 6}


def poligonos(g):
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    return [q for p in getattr(g, "geoms", []) for q in poligonos(p)]


def linea(geom):
    x, y = A_UTM([p["lon"] for p in geom], [p["lat"] for p in geom])
    return list(zip(x, y))


def poligono_osm(e):
    """Polígono de una vía cerrada o de una relación multipolígono."""
    if e["type"] == "way":
        g = e.get("geometry") or []
        if len(g) < 4 or g[0] != g[-1]:
            return None
        return make_valid(Polygon(linea(g)))
    roles = defaultdict(list)
    for m in e.get("members", []):
        if m["type"] == "way" and m.get("geometry") and len(m["geometry"]) > 1:
            roles["inner" if m.get("role") == "inner" else "outer"].append(LineString(linea(m["geometry"])))
    if not roles["outer"]:
        return None
    fuera = unary_union(list(polygonize(unary_union(roles["outer"]))))
    if roles["inner"]:
        fuera = fuera.difference(unary_union(list(polygonize(unary_union(roles["inner"])))))
    return fuera


# --- relieve ---------------------------------------------------------------
def terreno(ruta):
    d = np.load(ruta)
    z = d["elev"].astype(np.float64)
    lon0, lon1 = d["lon"]; lat0, lat1 = d["lat"]
    z = gaussian_filter(z, 2.0)     # atenúa ruido de techos y árboles (DSM); solo visual
    xs = np.arange(X0, X1 + 1, PASO); ys = np.arange(Y1, Y0 - 1, -PASO)
    gx, gy = np.meshgrid(xs, ys)
    lon, lat = A_GEO(gx, gy)
    filas = (lat0 - lat) / (lat0 - lat1) * z.shape[0] - 0.5
    cols = (lon - lon0) / (lon1 - lon0) * z.shape[1] - 0.5
    return map_coordinates(z, [filas, cols], order=3, mode="nearest").astype(np.float32)


def cota(Z, x, y):
    f = np.clip((Y1 - np.asarray(y, float)) / PASO, 0, Z.shape[0] - 1.001)
    c = np.clip((np.asarray(x, float) - X0) / PASO, 0, Z.shape[1] - 1.001)
    return map_coordinates(Z, [f, c], order=1)


# --- máscaras --------------------------------------------------------------
class Lienzo:
    def __init__(self, metros, modo="L", fondo=0):
        self.m = metros
        self.im = Image.new(modo, ((X1 - X0) // metros, (Y1 - Y0) // metros), fondo)
        self.d = ImageDraw.Draw(self.im)

    def px(self, cs):
        return [((c[0] - X0) / self.m, (Y1 - c[1]) / self.m) for c in cs]

    def poli(self, g, valor):
        """Rellena sin tapar lo ya dibujado dentro de los agujeros."""
        for p in poligonos(g.intersection(RECORTE)):
            if not p.interiors:
                self.d.polygon(self.px(p.exterior.coords), fill=valor)
                continue
            q = self.px(p.exterior.coords)
            ax, ay = int(min(c[0] for c in q)), int(min(c[1] for c in q))
            w = int(max(c[0] for c in q)) - ax + 2; h = int(max(c[1] for c in q)) - ay + 2
            m = Image.new("L", (w, h)); md = ImageDraw.Draw(m)
            md.polygon([(a - ax, b - ay) for a, b in q], fill=255)
            for i in p.interiors:
                md.polygon([(a - ax, b - ay) for a, b in self.px(i.coords)], fill=0)
            self.im.paste(valor, (ax, ay, ax + w, ay + h), m)

    def trazo(self, cs, ancho, valor):
        q = self.px(cs); r = ancho / self.m / 2
        self.d.line(q, fill=valor, width=max(1, round(2 * r)), joint="curve")
        if r >= 1:
            for a, b in (q[0], q[-1]):
                self.d.ellipse((a - r, b - r, a + r, b + r), fill=valor)


def leer_osm(elementos):
    geo, alt = [], []
    for e in elementos:
        g = poligono_osm(e)
        if g is None:
            continue
        t = e["tags"]; alto = 0.0
        try:
            if "height" in t: alto = float(t["height"].replace("m", "").strip())
            elif "building:levels" in t: alto = float(t["building:levels"]) * METROS_POR_PISO
        except ValueError:
            pass
        for p in poligonos(g):
            if p.area >= 6 and RECORTE.contains(p):
                geo.append(p.simplify(0.15)); alt.append(alto)
    return np.array(geo, dtype=object), np.array(alt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--atlas", default=str(RAIZ.parent))
    ap.add_argument("--dem", default=str(RAIZ.parents[1] / "blender/projects/piura/data/dem.npz"))
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    meta = {"crs": "EPSG:32717", "x0": X0, "x1": X1, "y0": Y0, "y1": Y1, "paso": PASO}

    Z = terreno(a.dem)
    Z.astype("<f4").tofile(OUT / "terreno.bin")
    meta["filas"], meta["columnas"] = Z.shape
    meta["cota_min"], meta["cota_max"] = float(Z.min()), float(Z.max())

    # Mancha oficial: geometría original, sin simplificar.
    shp = Path(a.atlas) / "data/raw/emsr199/aoi10_piura"
    porfecha = defaultdict(list)
    for s in shapefile.Reader(glob.glob(str(shp / "*crisis_information_poly.shp"))[0], encoding="latin1").iterShapeRecords():
        assert s.record["interpret"] == "Flooded Area"
        porfecha[str(s.record["src_date"])].append(make_valid(shape(s.shape.__geo_interface__)))
    aoi = make_valid(shape(shapefile.Reader(glob.glob(str(shp / "*area_of_interest.shp"))[0], encoding="latin1").shape(0).__geo_interface__))
    mancha = {f: unary_union(v).intersection(RECORTE) for f, v in porfecha.items()}
    f26, f30 = mancha["2017-03-26"], mancha["2017-03-30"]
    meta["mancha_km2"] = {"2017-03-26": f26.area / 1e6, "2017-03-30": f30.area / 1e6,
                          "union": f26.union(f30).area / 1e6}
    meta["aoi_norte_z"] = CY - aoi.bounds[3]
    corredor = box(X0, 9416000, X1, Y1)
    meta["mancha_km2"]["union_piura_catacaos"] = f26.union(f30).intersection(corredor).area / 1e6

    osm_e = json.load(open(RAIZ / "datos_origen/osm/edificios.json"))
    osm_r = json.load(open(RAIZ / "datos_origen/osm/entorno.json"))
    meta["osm_fecha"] = osm_r["osm3s"]["timestamp_osm_base"]
    entorno = osm_r["elements"]

    # Color del suelo (8 m) y máscaras (2 m -> 4 m).
    suelo = Lienzo(8, "RGB", (176, 156, 122))
    suelo2 = Lienzo(2)
    capas = [Lienzo(2) for _ in range(4)]          # calles, agua, 26/03, 30/03
    orden = {"residential": 0, "industrial": 0, "commercial": 0, "farmland": 1, "sand": 1, "heath": 1,
             "scrub": 2, "grass": 2, "orchard": 3, "wood": 3, "park": 4, "pitch": 5}
    base = {"residential": (170, 154, 130), "industrial": (160, 150, 136), "commercial": (165, 152, 134),
            "farmland": (112, 124, 66), "sand": (202, 182, 142), "heath": (158, 146, 104), "scrub": (128, 128, 84),
            "grass": (118, 138, 76), "orchard": (84, 108, 56), "wood": (78, 98, 56), "park": (104, 130, 68),
            "pitch": (122, 146, 84)}
    areas, agua, arbolado, puentes = [], [], [], []
    for e in entorno:
        t = e.get("tags", {})
        if e["type"] == "node":
            continue
        clase = next((t[k] for k in ("leisure", "natural", "landuse") if t.get(k) in orden), None)
        if t.get("natural") == "water" or clase:
            g = poligono_osm(e)
            if g is None or not g.intersects(RECORTE):
                continue
            if t.get("natural") == "water":
                if t.get("intermittent") != "yes":
                    agua.append(g)
            else:
                areas.append((orden[clase], -g.area, clase, g))
                if clase in ("wood", "orchard", "scrub"):
                    arbolado.append((clase, g))
    for _, _, clase, g in sorted(areas, key=lambda r: r[:2]):
        k = RNG.normal(0, 9 if clase == "farmland" else 4)
        suelo.poli(g, tuple(int(np.clip(c + k * m, 0, 255)) for c, m in zip(base[clase], (1.3, .9, .7))))

    n_calles, vias = 0, []
    for e in entorno:
        t = e.get("tags", {})
        if e["type"] != "way" or len(e.get("geometry", [])) < 2:
            continue
        L = linea(e["geometry"]); h = t.get("highway")
        if h in ANCHO:
            if t.get("bridge") == "yes":
                puentes.append((LineString(L), ANCHO[h], t.get("name", "")))
            else:
                capas[0].trazo(L, ANCHO[h], 255); n_calles += 1; vias.append((L, t, ANCHO[h]))
        elif h == "track":
            suelo.trazo(L, 8, (188, 168, 132))
        elif t.get("waterway") in ("river", "canal", "drain", "ditch", "stream"):   # anchos ilustrativos
            capas[1].trazo(L, {"river": 20, "canal": 8, "drain": 5}.get(t["waterway"], 3), 255)
    agua = unary_union(agua)
    capas[1].poli(agua, 255); capas[2].poli(f26, 255); capas[3].poli(f30, 255)
    # A lo lejos los edificios no se dibujan en 3D: su planta (2017) queda pintada en el suelo.
    edificios = unir(*leer_osm(osm_e["elements"]), RAIZ / "datos_origen/google", X0, Y1)
    for g, d in zip(edificios[0], edificios[4]):
        if d: suelo2.d.polygon(suelo2.px(shapely.get_coordinates(shapely.get_exterior_ring(g))), fill=255)
    cubierta = suelo2.im.resize(suelo.im.size, Image.BOX)
    suelo.im = suelo.im.filter(ImageFilter.GaussianBlur(1))
    suelo.im.paste((186, 172, 154), mask=cubierta)
    tam = ((X1 - X0) // PIX, (Y1 - Y0) // PIX)
    canales = [c.im.resize(tam, Image.BOX) for c in capas]
    Image.merge("RGBA", canales).save(OUT / "mascaras.png.bin", format="PNG", compress_level=4)
    # Alfa: cuánto edificio hay alrededor. Oscurece patios y pasajes (sombra ambiental ilustrativa).
    suelo.im.putalpha(cubierta.filter(ImageFilter.GaussianBlur(1.2)))
    suelo.im.save(OUT / "suelo.png.bin", format="PNG")

    # Edificios: OSM + huellas de Google (ver edificios.py).
    geo, es_google, alto, tipo, det = edificios
    meta["trozos"] = extruir(geo, es_google, alto, tipo, det, lambda x, y: cota(Z, x, y), X0, Y1, CX, CY,
                             OUT / "edificios.bin", RNG)
    meta["edificios"] = {"total": len(geo), "osm": int((~es_google).sum()), "google": int(es_google.sum()),
                         "detectados_2017": int(det.sum()), "altura_osm": int((tipo == 0).sum()),
                         "altura_estimada": int((tipo == 1).sum()), "altura_supuesta": int((tipo == 2).sum())}
    meta["calles"] = n_calles
    construir(vias, Z, meta, OUT)

    # Puentes: planta de OSM; la curva del tablero es ilustrativa.
    rio = agua.buffer(8); meta["puentes"] = []
    for ancho in sorted({w for _, w, _ in puentes}):
        ls = [l for l, w, _ in puentes if w == ancho]
        m = linemerge(ls) if len(ls) > 1 else ls[0]
        for l in getattr(m, "geoms", [m]):
            if l.length < 40 or not l.intersects(rio) or not RECORTE.contains(l): continue
            k = max(2, int(l.length // 8)); pts = [l.interpolate(q / k, normalized=True) for q in range(k + 1)]
            z0, z1 = (float(cota(Z, [p.x], [p.y])[0]) for p in (pts[0], pts[-1]))
            meta["puentes"].append({"ancho": ancho, "puntos": [
                [p.x - CX, max(z0 + (z1 - z0) * q / k + .25 + 4.5 * math.sin(math.pi * q / k) ** .6,
                               float(cota(Z, [p.x], [p.y])[0]) + .3), CY - p.y] for q, p in enumerate(pts)]})

    # Árboles: nodos de OSM + relleno ilustrativo dentro de zonas arboladas de OSM.
    arb = []
    for e in entorno:
        t = e.get("tags", {})
        if t.get("natural") == "tree": arb.append(A_UTM(e["lon"], e["lat"]))
        elif t.get("natural") == "tree_row":
            l = LineString(linea(e["geometry"]))
            arb += [(q.x, q.y) for q in (l.interpolate(d) for d in np.arange(0, l.length, 9))]
    meta["arboles_osm"] = len(arb)
    prohibido = agua
    for clase, g in arbolado:
        g = g.intersection(RECORTE).difference(prohibido)
        if g.is_empty: continue
        x0, y0, x1, y1 = g.bounds
        k = int((x1 - x0) * (y1 - y0) / {"wood": 350, "orchard": 500, "scrub": 1600}[clase])
        from shapely import contains_xy
        xs, ys = RNG.uniform(x0, x1, k), RNG.uniform(y0, y1, k); ok = contains_xy(g, xs, ys)
        arb += list(zip(xs[ok], ys[ok]))
    arb = np.array([p for p in arb if X0 < p[0] < X1 and Y0 < p[1] < Y1])
    total = len(arb)
    if total > 40000: arb = arb[np.sort(RNG.choice(total, 40000, replace=False))]
    zz = cota(Z, arb[:, 0], arb[:, 1])
    np.column_stack([arb[:, 0] - CX, zz, CY - arb[:, 1], RNG.uniform(3, 6.5, len(arb))]).astype("<f4").tofile(OUT / "arboles.bin")
    meta["arboles"] = len(arb)

    # Rótulos.
    meta["lugares"] = []
    for e in entorno:
        t = e.get("tags", {})
        if e["type"] == "node" and t.get("place") in ("city", "town", "suburb", "village") and t.get("name"):
            x, y = A_UTM(e["lon"], e["lat"])
            if RECORTE.contains(Point(x, y)):
                meta["lugares"].append({"nombre": t["name"], "tipo": t["place"], "x": x - CX, "z": CY - y,
                                        "y": float(cota(Z, [x], [y])[0])})
    json.dump(meta, open(OUT / "meta.json", "w"), ensure_ascii=False, indent=1)
    print({k: v for k, v in meta.items() if k not in ("trozos", "puentes")}, "puentes", len(meta["puentes"]))


if __name__ == "__main__":
    main()
