#!/usr/bin/env python3
"""Comprueba que lo que se dibuja coincide con los vectores oficiales."""
import json
import zlib
from pathlib import Path
import numpy as np
from PIL import Image

D = Path(__file__).resolve().parents[1] / "datos"
Image.MAX_IMAGE_PIXELS = None
m = json.load(open(D / "meta.json"))
im = np.asarray(Image.open(D / "mascaras.png.bin"))
px = (m["x1"] - m["x0"]) / im.shape[1]
for canal, fecha in ((2, "2017-03-26"), (3, "2017-03-30")):
    dib, ofi = im[..., canal].sum() / 255 * px * px / 1e6, m["mancha_km2"][fecha]
    print(f"{fecha}: dibujado {dib:.3f} km2 · oficial {ofi:.3f} km2 · {100 * (dib / ofi - 1):+.1f} %")
    assert abs(dib / ofi - 1) < 0.05
norte = int((m["aoi_norte_z"] + (m["y1"] - m["y0"]) / 2) / px)
assert im[:norte - 1, :, 2:].max() == 0, "hay mancha fuera del área analizada"
assert sum(t["comprimido"] for t in m["trozos"]) == (D / "edificios.bin").stat().st_size
assert (D / "terreno.bin").stat().st_size == m["filas"] * m["columnas"] * 4
e = m["edificios"]
assert e["osm"] + e["google"] == e["total"] == e["altura_osm"] + e["altura_estimada"] + e["altura_supuesta"]
raw = open(D / "edificios.bin", "rb")
for t in m["trozos"]:
    raw.seek(t["desde"]); n = t["vertices"]
    b = zlib.decompress(raw.read(t["comprimido"]))
    assert len(b) == n * 28 + t["indices"] * 4
    v = np.frombuffer(b[:n * 12], "<f4").reshape(-1, 3)
    i = np.frombuffer(b[n * 28:], "<i4")
    assert i[:t["lejos_i"]].max() < t["lejos_v"] <= n
    assert np.isfinite(v).all() and 0 <= i.min() and i.max() < n
    assert abs(v[:, 0]).max() <= 10000 and abs(v[:, 2]).max() <= 13300 and v[:, 1].max() < 150
pistas = json.load(open(D / "pistas.json"))
assert sum(t["comprimido"] for t in pistas) == (D / "pistas.bin").stat().st_size
with open(D / "pistas.bin", "rb") as fh:
    for t in pistas:
        v = np.frombuffer(zlib.decompress(fh.read(t["comprimido"])), "<f4")
        assert len(v) == t["tramos"] * 28 and np.isfinite(v).all()
t = np.fromfile(D / "tanques.bin", "<f4").reshape(-1, 4)
assert np.isfinite(t).all() and set(np.unique(t[:, 3])) <= {0, 1} and abs(t[:, 0]).max() <= 10000
print(e, "tanques ilustrativos:", len(t))
if (D / "escenarios.png.bin").exists():
    from PIL import Image
    q = np.asarray(Image.open(D / "escenarios.png.bin"))
    assert q.shape[:2] == (6650, 5000) and set(np.unique(q)) <= {0, 60, 120, 180, 240}
    for e in json.load(open(D / "escenarios.json"))["escenarios"]:
        assert max(map(abs, e["desfase_m"])) <= 12, e
    print("escenarios: ubicación comprobada contra el río de OSM")
print("OK")
