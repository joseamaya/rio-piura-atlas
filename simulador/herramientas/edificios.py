"""Une los edificios de OpenStreetMap con las huellas de Google y los extruye.

Reglas (elección propia, declarada en el README):
- OpenStreetMap manda: una huella de Google que lo pisa se descarta.
- De Google se acepta confianza >= 0,75, o menor si la capa de 2017 ve edificio (>= 0,5).
- «Detectado en 2017» = presencia media >= 0,3 en Google 2.5D Temporal (30/06/2017).
- Altura: OSM > estimación de Google 2017 > supuesta.
"""
import zlib

import mapbox_earcut as earcut
import numpy as np
import shapely
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage as nd

CONF, CONF_MIN_2017, DETECTADO, AREA_MIN = 0.75, 0.5, 0.3, 12
ALTURA_MIN, ALTURA_MAX = 2.4, 30.0
TROZO = 1000
MURO_LEJANO = 7.0    # m: de lejos, solo los edificios más altos conservan muros
PALETA = np.array([(214, 200, 176), (198, 178, 150), (226, 218, 204), (188, 150, 120), (205, 188, 140),
                   (176, 168, 158), (212, 172, 140), (196, 204, 196)])


def unir(osm, alturas_osm, ruta, x0, y1):
    """Devuelve geometrías y, por edificio: origen, altura, tipo de altura y detección en 2017."""
    z = np.load(ruta / "google_huellas.npz", allow_pickle=True)     # generado por extraer_google.py
    g, c = shapely.from_wkb(z["wkb"]), z["confianza"]
    t = np.load(ruta / "google_2017.npz")
    P, H = t["presencia"].astype("f4"), t["altura"].astype("f4")
    marco = shapely.box(x0, y1 - P.shape[0] * 2, x0 + P.shape[1] * 2, y1)
    ok = (shapely.area(g) >= AREA_MIN) & shapely.within(g, marco) & shapely.is_valid(g)
    g, c = g[ok], c[ok]
    pg, _ = medir(g, P, H, x0, y1)
    ok = (c >= CONF) | (pg >= CONF_MIN_2017)
    g = g[ok]
    i, j = shapely.STRtree(osm).query(g, predicate="intersects")
    inter = shapely.area(shapely.intersection(g[i], osm[j]))
    pisa = inter > 0.1 * np.minimum(shapely.area(g[i]), shapely.area(osm[j]))
    libre = np.ones(len(g), bool); libre[i[pisa]] = False
    g = g[libre]
    geo = np.concatenate([osm, g])
    es_google = np.r_[np.zeros(len(osm), bool), np.ones(len(g), bool)]
    pres, est = medir(geo, P, H, x0, y1)
    det = pres >= DETECTADO
    h_osm = np.r_[alturas_osm, np.zeros(len(g))]
    tipo = np.where(h_osm > 0, 0, np.where(det & (est > 0), 1, 2))     # 0 OSM, 1 estimada, 2 supuesta
    alto = np.where(tipo == 0, h_osm, np.where(tipo == 1, np.clip(est, ALTURA_MIN, ALTURA_MAX), 3.2))
    return geo, es_google, alto, tipo, det


def medir(geo, P, H, x0, y1):
    """Presencia media y mediana de altura dentro de cada huella (píxeles de 2 m)."""
    n = len(geo)
    ids = rasterize(zip(geo, range(1, n + 1)), P.shape, transform=from_origin(x0, y1, 2, 2), dtype="int32")
    pres = np.full(n, np.nan); alt = np.full(n, np.nan)
    k = np.arange(1, n + 1)
    hay = np.bincount(ids.ravel(), minlength=n + 1)[1:] > 0
    pres[hay] = nd.mean(P, ids, k[hay])
    v = ids * (P >= DETECTADO)
    hv = np.bincount(v.ravel(), minlength=n + 1)[1:] > 0
    alt[hv] = nd.median(H, v, k[hv])
    p = shapely.get_coordinates(shapely.point_on_surface(geo))        # huellas menores que un píxel
    q = [(y1 - p[:, 1]) / 2 - .5, (p[:, 0] - x0) / 2 - .5]
    pres = np.where(hay, pres, nd.map_coordinates(P, q, order=1, mode="nearest"))
    alt = np.where(hv, alt, nd.map_coordinates(H, q, order=1, mode="nearest"))
    return pres, alt


def extruir(geo, es_google, alto, tipo, det, cota, x0, y1, cx, cy, salida, rng):
    """Escribe edificios.bin: por trozo, posición f32x3, uv f32x2, datos f32x2, índices i32; cada trozo va comprimido con zlib.

    datos.x = r·65536 + g·256 + b; datos.y = ángulo del muro (0-255) + 256·tipo de altura (0-2)
    + 1024·contorno de Google + 2048·detectado en 2017 + 4096·techo. Caben exactos en un f32.
    En los techos el ángulo es el del lado más largo, y uv lleva un número al azar y la raíz del área.
    Cada trozo se parte en detectados y no detectados en 2017. Orden interno: muros altos, techos,
    muros bajos; los primeros `lejos_v` vértices y `lejos_i` índices forman la versión lejana.
    """
    col = np.clip(PALETA[rng.integers(len(PALETA), size=len(geo))] * rng.uniform(.88, 1.06, (len(geo), 1)), 0, 255).astype("u1")
    ce = shapely.get_coordinates(shapely.centroid(geo))
    clave = ((y1 - ce[:, 1]) // TROZO).astype(int) * 1000 + ((ce[:, 0] - x0) // TROZO).astype(int)
    rgb = col.astype(int) @ [65536, 256, 1]
    marcas = 256 * tipo + 1024 * es_google + 2048 * det
    lado, area, suerte = lado_mayor(geo), shapely.area(geo), np.random.default_rng(7).random(len(geo))
    con_tanque = (area > 55) & (area < 500) & (suerte < 0.22)          # ilustrativo, no es un dato
    trozos, tanques = [], []
    with open(salida, "wb") as fh:
        for k, d17 in ((k, d) for k in np.unique(clave) for d in (True, False)):
            quien = np.flatnonzero((clave == k) & (det == d17))
            if not len(quien):
                continue
            aro, dueno_aro = shapely.get_rings(geo[quien], return_index=True)
            xy, ia = shapely.get_coordinates(aro, return_index=True)
            de = quien[dueno_aro[ia]]                                 # edificio de cada vértice
            z = cota(xy[:, 0], xy[:, 1])
            zmin = np.full(len(geo), np.inf); np.minimum.at(zmin, de, z)
            zmax = np.full(len(geo), -np.inf); np.maximum.at(zmax, de, z)
            bajo, techo = zmin - 0.6, zmax + alto
            # muros
            m = np.flatnonzero(ia[:-1] == ia[1:])
            a, b, e = xy[m], xy[m + 1], de[m]
            ext = np.r_[True, dueno_aro[1:] != dueno_aro[:-1]][ia[m]]
            giro = np.bincount(ia[m], a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1], len(aro))[ia[m]] > 0
            inv = giro != ext
            a, b = np.where(inv[:, None], b, a), np.where(inv[:, None], a, b)
            d = b - a; L = np.hypot(*d.T); s = L > .05
            a, b, d, L, e = a[s], b[s], d[s], L[s], e[s]
            ang = (np.round(np.arctan2(d[:, 0], d[:, 1]) / (2 * np.pi) * 255) % 255).astype("u1")
            o = np.argsort(alto[e] < MURO_LEJANO, kind="stable")          # altos primero
            a, b, L, e, ang = a[o], b[o], L[o], e[o], ang[o]
            n = len(a); na = int((alto[e] >= MURO_LEJANO).sum())
            V = np.empty((n, 4, 3), "<f4"); U = np.empty((n, 4, 2), "<f4")
            for q, (p, yy, u) in enumerate(((a, bajo, 0 * L), (b, bajo, L), (b, techo, L), (a, techo, 0 * L))):
                V[:, q] = np.column_stack([p[:, 0] - cx, yy[e], cy - p[:, 1]])
                U[:, q] = np.column_stack([u, yy[e] - bajo[e] - .6])
            C = np.repeat(np.column_stack([rgb[e], marcas[e] + ang.astype(int)]), 4, 0)
            I = (np.arange(n)[:, None] * 4 + np.array([0, 2, 1, 0, 3, 2])).ravel()
            # techos
            Vt, It, Et, base = [], [], [], 4 * na
            for f in quien:
                r = [shapely.get_coordinates(q)[:-1] for q in shapely.get_rings(geo[f])]
                v = np.vstack(r)
                t = earcut.triangulate_float64(v, np.cumsum([len(q) for q in r]).astype("u4")).reshape(-1, 3).astype(int)
                if len(t):
                    A, B, D = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
                    al = (B[:, 0] - A[:, 0]) * (D[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (D[:, 0] - A[:, 0]) > 0
                    t[al] = t[al][:, [0, 2, 1]]                         # Godot: frente en sentido horario
                Vt.append(np.column_stack([v[:, 0] - cx, np.full(len(v), techo[f]), cy - v[:, 1]]))
                It.append(t.ravel() + base); base += len(v); Et.append(np.full(len(v), f))
            Vt, Et = np.vstack(Vt), np.concatenate(Et)
            Ut = np.column_stack([suerte[Et], np.sqrt(area[Et])])
            Ct = np.column_stack([rgb[Et], marcas[Et] + 4096 + lado[Et]])
            f = quien[con_tanque[quien]]
            p = shapely.get_coordinates(shapely.point_on_surface(geo[f]))
            tanques.append(np.column_stack([p[:, 0] - cx, techo[f], cy - p[:, 1], np.full(len(f), float(d17))]))
            V, U = V.reshape(-1, 3), U.reshape(-1, 2)
            V, U, C = (np.vstack([m[:4 * na], t, m[4 * na:]]).astype("<f4") for m, t in ((V, Vt), (U, Ut), (C, Ct)))
            It = np.concatenate(It)
            I = np.concatenate([I[:6 * na], It, I[6 * na:] + len(Vt)]).astype("<i4")
            trozos.append({"desde": fh.tell(), "vertices": len(V), "indices": len(I), "en_2017": bool(d17),
                           "lejos_v": 4 * na + len(Vt), "lejos_i": 6 * na + len(It),
                           "x": float(x0 + (k % 1000 + .5) * TROZO - cx), "z": float(cy - y1 + (k // 1000 + .5) * TROZO)})
            z = zlib.compress(b"".join(x.tobytes() for x in (V, U, C, I)), 9)
            trozos[-1]["comprimido"] = len(z)
            fh.write(z)
    np.concatenate(tanques).astype("<f4").tofile(salida.with_name("tanques.bin"))
    return trozos


def lado_mayor(geo):
    """Rumbo del lado más largo de cada huella, 0-255 = vuelta completa. Orienta las calaminas."""
    xy, de = shapely.get_coordinates(shapely.get_exterior_ring(geo), return_index=True)
    d = np.diff(xy, axis=0); L = np.hypot(*d.T); L[de[:-1] != de[1:]] = -1
    o = np.lexsort((L, de[:-1])); ult = o[np.r_[np.diff(de[:-1][o]) > 0, True]]
    r = np.zeros(len(geo), int)
    r[de[:-1][ult]] = np.round(np.arctan2(d[ult, 0], d[ult, 1]) / (2 * np.pi) * 255) % 255
    return r
