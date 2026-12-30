#!/usr/bin/env python3
"""Pasa a la cuadrícula del simulador dos mapas del estudio INDECI/CONIDA 2022.

Fuente: «Elementos expuestos y peligro por inundación fluvial en el tramo del río Piura
puente Avelino Cáceres hasta el puente Grau» (SIGRID, documento 18988). Los mapas son
imágenes dentro del PDF: se ubican con las marcas de coordenadas del marco y se
clasifican por color. Es una digitalización propia, no una capa oficial.

Salida: datos/escenarios.png.bin (R = 50 años, G = 100 años; clase x 60) y escenarios.json.
"""
import json, subprocess, tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, center_of_mass, label, map_coordinates, maximum_filter, uniform_filter
from shapely import contains_xy
from shapely.ops import unary_union

from preparar_datos import A_GEO, OUT, PIX, RAIZ, X0, X1, Y0, Y1, poligono_osm

PDF = RAIZ / "datos_origen/indeci_2022/estudio.pdf"
ESCENARIOS = [   # página del PDF, caudal máximo en Sánchez Cerro (tabla 18 del estudio)
    {"anios": 50, "pagina": 102, "caudal": 2925.2}, {"anios": 100, "pagina": 84, "caudal": 4452.5}]
LON = [-(80 + m / 60) for m in (40.5, 39, 37.5, 36)]
LAT = [-(5 + m / 60) for m in (12, 13.5, 15)]
COLORES = np.array([[56, 168, 0], [255, 255, 0], [255, 170, 0], [255, 0, 0]])   # bajo, medio, alto, muy alto


def marcas(linea):
    """Centro de cada tramo oscuro en la franja donde sobresalen las marcas."""
    n, k = label(linea)
    return [float(c[0]) for c in center_of_mass(linea, n, range(1, k + 1))]


def ubicar(a):
    """Ajuste lineal columna->longitud y fila->latitud."""
    osc = a.sum(2) < 250
    med = a.sum(2)
    H, W = osc.shape
    filas = [i for i in range(H // 4) if osc[i, 40:int(W * .7)].mean() > .55]
    cols = [j for j in range(W // 4) if osc[30:H - 40, j].mean() > .55]
    f, c = filas[0], cols[0]
    mx = [m for m in marcas(med[f - 4:f - 1, :int(W * .74)].mean(0) < 330) if m > c + 5]
    my = [m for m in marcas(med[f:H - 35, c - 4:c - 1].mean(1) < 330)]
    my = [m + f for m in my if m > 5]
    assert len(mx) == 4 and len(my) == 3, (mx, my)
    px, py = np.polyfit(LON, mx, 1), np.polyfit(LAT, my, 1)
    res = max(np.abs(np.polyval(px, LON) - mx).max(), np.abs(np.polyval(py, LAT) - my).max())
    return px, py, res, f, c


def clasificar(a):
    """Clase 0–4 por color. Tapa los huecos finos que dejan líneas y rótulos impresos."""
    d = ((a[..., None, :] - COLORES) ** 2).sum(-1)
    k = d.argmin(-1) + 1
    k[d.min(-1) > 80 ** 2] = 0
    k[:, int(a.shape[1] * .555):] = np.where(np.arange(a.shape[0])[:, None] > a.shape[0] * .58, 0, k[:, int(a.shape[1] * .555):])
    votos = np.stack([uniform_filter((k == q).astype(float), 5) for q in range(5)])
    hueco = (k == 0) & (votos[1:].sum(0) > .6)
    k[hueco] = votos[1:].argmax(0)[hueco] + 1
    n, _ = label(k > 0)                      # quita motas sueltas de la foto de fondo
    t = np.bincount(n.ravel()); t[0] = 0
    k[t[n] < 60] = 0
    return k


def main():
    xs = np.arange(X0 + PIX / 2, X1, PIX); ys = np.arange(Y1 - PIX / 2, Y0, -PIX)
    gx, gy = np.meshgrid(xs, ys); lon, lat = A_GEO(gx, gy)
    osm = json.load(open(RAIZ / "datos_origen/osm/entorno.json"))["elements"]
    agua = unary_union([g for e in osm if e.get("tags", {}).get("natural") == "water"
                        and (g := poligono_osm(e)) is not None])
    capas, info = [], []
    for e in ESCENARIOS:
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["pdfimages", "-f", str(e["pagina"]), "-l", str(e["pagina"]), "-all", PDF, f"{t}/m"], check=True)
            mapa = max(Path(t).glob("m*.jpg"), key=lambda p: p.stat().st_size)
            a = np.asarray(Image.open(mapa).convert("RGB")).astype(int)
        px, py, res, _, _ = ubicar(a)
        k = clasificar(a)
        c, f = np.polyval(px, lon), np.polyval(py, lat)
        dentro = (c > 0) & (c < a.shape[1] - 1) & (f > 0) & (f < a.shape[0] - 1)
        q = np.where(dentro, map_coordinates(k, [f, c], order=0, mode="constant"), 0).astype(np.uint8)
        capas.append(q)
        # Control independiente: cauce «muy alto» frente al agua del río en OpenStreetMap.
        rojo = q == 4
        fi, co = np.where(rojo); v = slice(fi.min(), fi.max()), slice(co.min() - 40, co.max() + 40)
        rio = contains_xy(agua, gx[v], gy[v]); r = rojo[v]
        mejor = max(((np.roll(np.roll(r, i, 0), j, 1) & rio).sum() / (np.roll(np.roll(r, i, 0), j, 1) | rio).sum(), i, j)
                    for i in range(-15, 16, 1) for j in range(-15, 16, 1))
        info.append({"anios": e["anios"], "caudal_m3s": e["caudal"], "m_por_pixel": round(1.5 / 60 * 110600 / abs(px[0] * 1.5 / 60), 1),
                     "residuo_marcas_px": round(float(res), 2), "iou_rio": round(float((r & rio).sum() / (r | rio).sum()), 3),
                     "mejor_iou": round(float(mejor[0]), 3), "desfase_m": [int(mejor[2] * PIX), int(-mejor[1] * PIX)],
                     "km2_por_clase": [round(float((q == n).sum()) * PIX ** 2 / 1e6, 2) for n in range(1, 5)]})
        print(info[-1])
    im = np.dstack([capas[0] * 60, capas[1] * 60, np.zeros_like(capas[0])]).astype(np.uint8)
    Image.fromarray(im).save(OUT / "escenarios.png.bin", format="PNG")
    json.dump({"escenarios": info}, open(OUT / "escenarios.json", "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
