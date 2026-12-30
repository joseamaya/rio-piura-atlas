#!/usr/bin/env python3
"""Recorta los datos de Google Open Buildings al área del prototipo.

- huellas v3 (905_buildings.csv.gz)            -> google_huellas.npz (UTM 17S)
- 2.5D Temporal, 30/06/2017 (temporal_2017/)   -> google_2017.npz (presencia y altura, 2 m)
"""
import csv, glob, gzip, sys
from pathlib import Path

import numpy as np
import rasterio
import shapely
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

D = Path(__file__).resolve().parents[1] / "datos_origen/google"
X0, X1, Y0, Y1 = 527000, 547000, 9403000, 9429600
PIX = 2
T = Transformer.from_crs(4326, 32717, always_xy=True)
csv.field_size_limit(10**9)


def huellas():
    lo0, la0 = T.transform(X0, Y0, direction="INVERSE"); lo1, la1 = T.transform(X1, Y1, direction="INVERSE")
    wkt, conf = [], []
    with gzip.open(D / "905_buildings.csv.gz", "rt") as fh:
        for r in csv.DictReader(fh):
            if la0 - .001 < float(r["latitude"]) < la1 + .001 and lo0 - .001 < float(r["longitude"]) < lo1 + .001:
                wkt.append(r["geometry"]); conf.append(float(r["confidence"]))
    g = shapely.from_wkt(wkt)
    g = shapely.transform(g, lambda c: np.column_stack(T.transform(c[:, 0], c[:, 1])))
    np.savez_compressed(D / "google_huellas.npz", wkb=np.array(shapely.to_wkb(g), dtype=object), confianza=np.array(conf, "f4"))
    print("huellas en el recorte", len(g))


def temporal():
    W, H = (X1 - X0) // PIX, (Y1 - Y0) // PIX
    pres = np.full((H, W), np.nan, "f4"); alt = pres.copy()
    for f in sorted(glob.glob(str(D / "temporal_2017/*.tif"))):
        with rasterio.open(f) as r:
            assert r.crs.to_epsg() == 32717, r.crs
            b = r.bounds
            x0, x1 = max(b.left, X0), min(b.right, X1); y0, y1 = max(b.bottom, Y0), min(b.top, Y1)
            w, h = round((x1 - x0) / PIX), round((y1 - y0) / PIX)
            a = r.read(out_shape=(r.count, h, w), window=from_bounds(x0, y0, x1, y1, r.transform),
                       resampling=Resampling.average, masked=True).filled(np.nan)
            orden = {(d or "").lower(): i for i, d in enumerate(r.descriptions)}
            ia, ip = orden.get("building_height", 1), orden.get("building_presence", 2)
            c, q = round((x0 - X0) / PIX), round((Y1 - y1) / PIX)
            pres[q:q + h, c:c + w] = a[ip]; alt[q:q + h, c:c + w] = a[ia]
            print(Path(f).name, r.descriptions, np.nanmax(a, axis=(1, 2)).round(2), flush=True)
    print("sin dato %", 100 * np.isnan(pres).mean())
    np.savez_compressed(D / "google_2017.npz", presencia=pres.astype("f2"), altura=alt.astype("f2"))


{"huellas": huellas, "temporal": temporal}[sys.argv[1]]()
