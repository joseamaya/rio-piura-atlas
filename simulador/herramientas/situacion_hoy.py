#!/usr/bin/env python3
"""Escribe situacion.json: foto fija de lo que advertían SENAMHI y el COER. No calcula ni pronostica.

Los valores se copian A MANO de las fuentes. Para actualizar: releerlas, cambiar CORTE, FIN,
CAUDALES, AVISO y LLUVIA, y volver a ejecutar. Al llegar a FIN el simulador retira lo del río; las cuencas
ciegas y los reportes de agua se quedan, con su fecha.
"""
import json
import re
from datetime import datetime

from preparar_datos import A_UTM, CX, CY, OUT, RAIZ

CORTE = "2027-01-02T13:20:00-05:00"
FIN = "2027-01-02T23:00:00-05:00"      # fin del aviso 56
FIN_TEXTO = "02/01, 11:00 p. m."
AVISO = {"numero": "56", "nivel": "naranja", "estacion": "Puente Eguiguren", "fuente": "senamhi-aviso-56-2027"}
# Lecturas de SENAMHI; la del mediodía, difundida por Piura Virtual («Semáforo», 02/01, 12:46 p. m.).
CAUDALES = [{"lugar": "Puente Eguiguren", "m3s": 1494, "rojo": 1900, "hora": "12:00 m.", "tendencia": "bajando", "fuente": "piuravirtual-semaforo-2027-01-02"},
            {"lugar": "Tambogrande, río arriba", "m3s": 2017, "rojo": 1200, "hora": "12:00 m.", "tendencia": "2 153 a las 9", "fuente": "piuravirtual-semaforo-2027-01-02"}]
# Cuencas ciegas y sectores con agua de LLUVIA. Punto = nombre del sector en OpenStreetMap, no el charco: no hay
# polígono público de las cuencas ciegas. Campos: nombre, lon, lat, ¿cuenca ciega?, fecha del reporte (None = no se
# localizó), fuentes.
MUNI, INFO = "munipiura-cuencas-ciegas-2023", "infobae-cuencas-ciegas-2026-12-02"
EVAC, CORREO, ZONAS = "piuravirtual-evacuados-2026-12-31", "correo-protestas-castilla-2027-01-02", "piuravirtual-zonas-con-agua-2026-12-31"
LLUVIA = [("Ignacio Merino", -80.6412306, -5.1785756, True, "31/12", [INFO, EVAC, ZONAS]),
          ("El Chilcal", -80.6457845, -5.1892827, True, "31/12", [INFO, EVAC, ZONAS]),
          ("4 de Octubre", -80.6506198, -5.1720918, True, "31/12", [MUNI, "eltiempo-4-octubre-2026-12-31"]),
          ("El Golf", -80.6260214, -5.1730719, True, None, [MUNI]),
          ("Los Rosales", -80.628682, -5.1697016, True, None, [MUNI]),
          ("La Rinconada", -80.6779659, -5.1609585, True, None, [MUNI]),
          ("31 de Enero", -80.6479355, -5.2009598, True, None, [MUNI]),
          ("Miraflores", -80.6134584, -5.1652115, False, "02/01", [CORREO]),
          ("Alas Peruanas, Violeta Ruesta\ny San Francisco", -80.5840321, -5.1855593, False, "02/01", [CORREO]),
          ("Los Pinos", -80.6495004, -5.1635561, False, "02/01", [CORREO]),
          ("A. H. 28 de Julio", -80.6263736, -5.2136987, False, "31/12", [ZONAS]),
          ("Santa Margarita y Las Dalias", -80.661834, -5.166671, False, "31/12", [EVAC]),
          ("Parque Centenario", -80.667935, -5.181582, False, "31/12", [EVAC]),
          ("Colegio Santa Mónica", -80.617059, -5.187067, False, "31/12", [EVAC]),
          ("Mocará", -80.7059012, -5.301318, False, "31/12", ["elregional-mocara-2026-12-31"]),
          ("26 de Noviembre, Cura Mori", -80.6675545, -5.325987, False, "31/12", ["elregional-dren-1308-2026-12-31"])]
# Sin un nombre inequívoco en OpenStreetMap: se dicen, no se marcan.
CUENCAS_SIN_UBICAR = ["Tres Culturas", "Asilo de Ancianos"]
AGUA_SIN_UBICAR = ["urb. Santa Rosa", "Villa Chulucanas", "Tallanes y Los Libertadores (Castilla)"]
# nombre del aviso, nombre en OpenStreetMap, tipo de lugar en OSM, ¿nombre inequívoco?
LUGARES = [("Chato Chico", "Chato Chico", "village", True), ("Chato Grande", "Chato Grande", "village", True),
           ("Nuevo San Pedro", "Nuevo San Pedro", "village", True), ("Pozo de los Ramos", "Pozo de los Ramos", "village", True),
           ("Los Mores", "Los Mores", "isolated_dwelling", True), ("Nuevo Pedregal", "Nuevo Pedregal", "village", True),
           ("San Pedro", "San Pedro", "neighbourhood", False), ("Santa Rosa", "Santa Rosa", "village", False),
           ("Algarrobal", "Hacienda Algarrobal", "isolated_dwelling", False), ("Pedregal", "Pedregal Grande", "town", False)]
SIN_UBICAR = ["Nuevo Pozo de los Ramos", "San Antonio"]
CENTRO = (0, 6500)     # x, z locales: entorno de Cura Mori, para elegir entre nombres repetidos


def main():
    osm = json.load(open(RAIZ / "datos_origen/osm/entorno.json"))["elements"]
    nodos = {}
    for e in osm:
        t = e.get("tags", {})
        if e["type"] == "node" and t.get("place") and t.get("name"):
            x, y = A_UTM(e["lon"], e["lat"])
            nodos.setdefault((t["name"], t["place"]), []).append((x - CX, CY - y))
    lugares = []
    for aviso, nombre, tipo, seguro in LUGARES:
        op = nodos[(nombre, tipo)]
        assert len(op) == 1 or not seguro, (nombre, op)
        x, z = min(op, key=lambda p: (p[0] - CENTRO[0]) ** 2 + (p[1] - CENTRO[1]) ** 2)
        lugares.append({"nombre": aviso, "x": round(x), "z": round(z), "seguro": seguro})
        print(aviso, round(x), round(z), "seguro" if seguro else "probable", "de", len(op))
    assert len(lugares) + len(SIN_UBICAR) == 12
    registro = set(re.findall(r"^  - id: (\S+)", (RAIZ.parent / "data/sources.yml").read_text(), re.M))
    meta = json.load(open(OUT / "meta.json"))
    lluvia = []
    for nombre, lon, lat, ciega, fecha, fuentes in LLUVIA:
        assert set(fuentes) <= registro, (nombre, set(fuentes) - registro)
        cerca = [e for e in osm if abs(e.get("lon", 0) - lon) < 2e-6 and abs(e.get("lat", 0) - lat) < 2e-6]
        assert cerca or nombre == "Colegio Santa Mónica", nombre      # el colegio es un polígono: se usa su centro
        x, y = A_UTM(lon, lat)
        x, z = x - CX, CY - y
        assert abs(x) < (meta["x1"] - meta["x0"]) / 2 and abs(z) < (meta["y1"] - meta["y0"]) / 2, (nombre, "fuera del mapa")
        lluvia.append({"nombre": nombre, "x": round(x), "z": round(z), "ciega": ciega, "fecha": fecha, "fuentes": fuentes})
        print("lluvia", nombre, round(x), round(z))
    assert {AVISO["fuente"], *(c["fuente"] for c in CAUDALES)} <= registro
    x, y = A_UTM(-80.625, -5.18792)    # estación, según el mapa de monitoreo de SENAMHI
    def texto(iso, fecha=True):
        d = datetime.fromisoformat(iso)
        h = f"{(d.hour % 12) or 12}:{d.minute:02d} {'a' if d.hour < 12 else 'p'}. m."
        return f"{d:%d/%m/%Y}, {h}" if fecha else h
    datos = {"corte_texto": texto(CORTE), "fecha_texto": texto(CORTE)[:10], "fin_texto": FIN_TEXTO,
             "corte_unix": datetime.fromisoformat(CORTE).timestamp(), "fin_unix": datetime.fromisoformat(FIN).timestamp(),
             "aviso": AVISO, "caudales": CAUDALES, "lugares": lugares, "sin_ubicar": SIN_UBICAR, "lluvia": lluvia,
             "cuencas_sin_ubicar": CUENCAS_SIN_UBICAR, "agua_sin_ubicar": AGUA_SIN_UBICAR, "radar": "29/12, 6:01 a. m.",
             "estacion": {"x": round(x - CX), "z": round(CY - y)}}
    (RAIZ / "situacion.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
