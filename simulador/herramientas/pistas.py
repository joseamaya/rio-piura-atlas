#!/usr/bin/env python3
"""Pistas de OpenStreetMap como cintas nítidas para verlas de cerca (datos/pistas.bin y pistas.json).

El trazo y el tipo de superficie son de OSM; el ancho según la categoría de la vía, las veredas y las
líneas pintadas son ilustrativos. Se puede ejecutar solo, después de preparar_datos.py.
"""
import json
import zlib
from pathlib import Path

import numpy as np
import shapely

D = Path(__file__).resolve().parents[1] / "datos"
TROZO, PASO_MAX = 500, 26.0
SIN_ASFALTO = {"unpaved", "dirt", "earth", "ground", "sand", "gravel", "fine_gravel", "compacted", "pebblestone", "mud"}
CON_LINEA = {"motorway", "trunk", "primary", "secondary", "tertiary"}


def altura(Z, paso, x, y):
    """Cota exacta sobre los triángulos de la malla que dibuja Godot (x, y en metros desde la esquina noroeste)."""
    c = np.clip(x / paso, 0, Z.shape[1] - 1.001); f = np.clip(y / paso, 0, Z.shape[0] - 1.001)
    i, j = f.astype(int), c.astype(int); u, v = c - j, f - i
    a, b, q, d = Z[i, j], Z[i, j + 1], Z[i + 1, j], Z[i + 1, j + 1]
    return np.where(u + v <= 1, a + (b - a) * u + (q - a) * v, d + (q - d) * (1 - u) + (b - d) * (1 - v))


def construir(vias, Z, m, salida=D):
    """vias: lista de (coordenadas UTM, etiquetas, ancho en m)."""
    P, UV, X2 = [], [], []
    for xy, t, ancho in vias:
        xy = shapely.get_coordinates(shapely.simplify(shapely.linestrings(np.asarray(xy, float)), 0.2))
        xy = xy[np.r_[True, np.hypot(*np.diff(xy, axis=0).T) > 0.05]]
        if len(xy) < 2:
            continue
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
        s = np.unique(np.r_[L, np.linspace(0, L[-1], int(L[-1] // PASO_MAX) + 2)])
        s = s[np.r_[True, np.diff(s) > 0.05]]
        p = np.column_stack([np.interp(s, L, xy[:, 0]), np.interp(s, L, xy[:, 1])])
        d = np.diff(p, axis=0); d /= np.hypot(*d.T)[:, None]
        n = np.column_stack([-d[:, 1], d[:, 0]])
        k = np.vstack([n[:1], n[:-1] + n[1:], n[-1:]])
        k /= np.maximum(np.hypot(*k.T), 1e-6)[:, None]
        k[1:-1] /= np.maximum((k[1:-1] * n[1:]).sum(1), 0.6)[:, None]       # inglete en las curvas
        marca = 2 * (t.get("surface") in SIN_ASFALTO) + (t.get("highway") in CON_LINEA)
        medio = ancho / 2 + 1.7                                              # 1,7 m de vereda por lado
        for a, b in zip(range(len(p) - 1), range(1, len(p))):
            P.append([p[a] - k[a] * medio, p[a] + k[a] * medio, p[b] + k[b] * medio, p[b] - k[b] * medio])
            UV.append([(-medio, s[a]), (medio, s[a]), (medio, s[b]), (-medio, s[b])])
            X2.append([(ancho / 2 + 100 * marca, L[-1])] * 4)
    P, UV, X2 = np.array(P), np.array(UV, "<f4"), np.array(X2, "<f4")
    dentro = ((P[..., 0] > m["x0"]) & (P[..., 0] < m["x1"]) & (P[..., 1] > m["y0"]) & (P[..., 1] < m["y1"])).all(1)
    P, UV, X2 = P[dentro], UV[dentro], X2[dentro]
    x, y = P[..., 0] - m["x0"], m["y1"] - P[..., 1]
    ancho, alto = m["x1"] - m["x0"], m["y1"] - m["y0"]
    V = np.stack([x - ancho / 2, altura(Z, m["paso"], x, y), y - alto / 2], -1).astype("<f4")
    clave = (y.mean(1) // TROZO).astype(int) * 1000 + (x.mean(1) // TROZO).astype(int)
    indice = []
    with open(salida / "pistas.bin", "wb") as fh:
        for q in np.unique(clave):
            s = clave == q
            z = zlib.compress(b"".join(np.round(a[s], 2).astype("<f4").tobytes() for a in (V, UV, X2)), 9)
            indice.append({"desde": fh.tell(), "comprimido": len(z), "tramos": int(s.sum()),
                           "x": float((q % 1000 + .5) * TROZO - ancho / 2), "z": float((q // 1000 + .5) * TROZO - alto / 2)})
            fh.write(z)
    json.dump(indice, open(salida / "pistas.json", "w"))
    return len(V)


if __name__ == "__main__":
    from preparar_datos import ANCHO, linea
    m = json.load(open(D / "meta.json"))
    Z = np.fromfile(D / "terreno.bin", "<f4").reshape(m["filas"], m["columnas"])
    e = json.load(open(D.parent / "datos_origen/osm/entorno.json"))["elements"]
    v = [(linea(w["geometry"]), w["tags"], ANCHO[w["tags"]["highway"]]) for w in e if w["type"] == "way"
         and w.get("tags", {}).get("highway") in ANCHO and w["tags"].get("bridge") != "yes" and len(w.get("geometry", [])) > 1]
    print("vías", len(v), "de tierra", sum(t.get("surface") in SIN_ASFALTO for _, t, _ in v), "tramos", construir(v, Z, m))
