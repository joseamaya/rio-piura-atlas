import json
import unittest
from pathlib import Path

import yaml
from shapely.geometry import LineString, Point, shape

from etl.check_data import areas_excesivas
from etl.topology import Tolerances, audit_partition

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "web" / "public" / "data"
RAW = ROOT / "data" / "raw"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class TestDatosPublicados(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cuenca_feature = load("cuenca.geojson")["features"][0]
        cls.cuenca = shape(cls.cuenca_feature["geometry"])
        cls.subs_features = load("subcuencas.geojson")["features"]
        cls.subs = [shape(f["geometry"]) for f in cls.subs_features]
        cls.red = [shape(f["geometry"]) for f in load("red_hidrica.geojson")["features"]]
        cls.cortes = load("cortes.geojson")["features"]
        cls.perfiles = load("cortes_perfiles.json")

    def test_ciudad_contexto_es_figura_no_mapa_de_riesgo(self):
        meta = load("ciudad-contexto.json")
        self.assertEqual(len(meta["bbox"]), 4)
        self.assertIn("copernicus-ems-emsr199", meta["fuentes"])
        self.assertIn("No es un mapa de riesgo", meta["limitaciones"])
        self.assertIn("No usar para evacuación", meta["advertencia"])

    def test_lugares_coinciden_con_su_nodo_osm(self):
        nodos = json.loads((RAW / "lugares_osm.json").read_text(encoding="utf-8"))["lugares"]
        lugares = load("lugares.geojson")["features"]
        self.assertEqual({f["properties"]["nombre"] for f in lugares}, set(nodos))
        for f in lugares:
            nodo = nodos[f["properties"]["nombre"]]
            with self.subTest(f["properties"]["nombre"]):
                lon, lat = f["geometry"]["coordinates"]
                self.assertAlmostEqual(lon, nodo["lon"], places=4)
                self.assertAlmostEqual(lat, nodo["lat"], places=4)

    def test_castilla_esta_al_este_de_piura_y_contigua(self):
        punto = {
            f["properties"]["nombre"]: f["geometry"]["coordinates"]
            for f in load("lugares.geojson")["features"]
        }
        delta_lon = punto["Castilla"][0] - punto["Piura"][0]
        self.assertGreater(delta_lon, 0)
        self.assertLess(delta_lon, 0.02)  # ~2 km

    def test_areas_excesivas_detecta_la_coma_como_miles(self):
        self.assertEqual(areas_excesivas("555 477 <small>km²</small>"), ["555 477"])
        self.assertEqual(areas_excesivas("40 + 73 = 153 825 km²"), ["153 825"])
        self.assertEqual(areas_excesivas("56.772 km²"), ["56.772"])
        for bien in ("10 938 km²", "11 022 km²", "56,772 km²", "555,5 km²", "2 326 <small>km²"):
            self.assertEqual(areas_excesivas(bien), [], bien)

    def test_cuenca_y_subcuencas_validas(self):
        self.assertTrue(self.cuenca.is_valid)
        self.assertTrue(all(geom.is_valid for geom in self.subs))

    def test_areas_coherentes(self):
        declared = self.cuenca_feature["properties"]["area_km2"]
        sum_subs = sum(
            f["properties"]["area_km2"] for f in self.subs_features
        )
        self.assertAlmostEqual(sum_subs, declared, delta=declared * 0.005)

    def test_particion_limpia(self):
        named = [
            (f["properties"]["nombre"], shape(f["geometry"]))
            for f in self.subs_features
        ]
        report = audit_partition(self.cuenca, named, Tolerances())
        self.assertEqual(report.errors, [])
        self.assertEqual(report.overlap_pairs, 0)
        self.assertEqual(report.outside_total_km2, 0.0)
        self.assertEqual(report.gap_total_km2, 0.0)

    def test_bajo_piura_es_derivado(self):
        bajo = next(
            f for f in self.subs_features
            if f["properties"]["nombre"] == "Bajo Piura"
        )
        self.assertEqual(bajo["properties"]["fuente"], "bajo-piura-derivado")
        sources = yaml.safe_load(
            (ROOT / "data" / "sources.yml").read_text(encoding="utf-8")
        )["fuentes"]
        source = next(s for s in sources if s["id"] == "bajo-piura-derivado")
        self.assertIn("Río Piura Atlas", source["institucion"])
        self.assertEqual(source["tipo"], "elaboracion_propia")
        self.assertEqual(source["certeza"], "derivado")

    def test_red_dentro_de_cuenca(self):
        for line in self.red:
            # El redondeo a 6 decimales puede dejar milímetros fuera del borde.
            self.assertLess(line.difference(self.cuenca).length, 1e-5)

    def test_cortes_cruzan_rio(self):
        network = json.loads((RAW / "network.json").read_text(encoding="utf-8"))["rivers"]
        lines = [
            LineString(r["coords"])
            for r in network
            if r.get("upland", 0) >= 500 and len(r.get("coords", [])) >= 2
        ]
        for feature in self.cortes:
            corte = shape(feature["geometry"])
            self.assertTrue(
                any(corte.intersects(line) for line in lines),
                feature["properties"]["id"],
            )

    def test_paso_de_perfil_no_inventa_resolucion(self):
        effective = self.perfiles["resolucion_efectiva_m"]
        for fid, perfil in self.perfiles["perfiles"].items():
            dist = perfil["dist_km"]
            paso = (dist[-1] - dist[0]) * 1000 / (len(dist) - 1)
            self.assertGreaterEqual(paso, effective * 0.9, fid)

    def test_poechos_en_el_dique(self):
        obras = load("obras.geojson")["features"]
        poechos = next(f for f in obras if f["properties"]["tipo"] == "represa")
        geom = shape(poechos["geometry"])
        self.assertEqual(geom.geom_type, "Point")
        self.assertLess(geom.distance(Point(-80.5036, -4.6686)), 0.001)

    def test_flood_publica_solo_observado_y_por_fecha(self):
        total = 0.0
        for feature in load("flood_2017.geojson")["features"]:
            props = feature["properties"]
            self.assertEqual(props["clase"], "Flooded Area")
            obs = props["observaciones"]
            self.assertTrue(obs)
            all_dates = [o["fecha"] for o in obs]
            dates = [fecha for fecha in all_dates if fecha]
            expected = (
                None
                if any(fecha is None for fecha in all_dates) or not dates
                else dates[0]
                if len(dates) == 1
                else f"{min(dates)}/{max(dates)}"
            )
            self.assertEqual(props["fecha"], expected)
            observed_max = max(o["area_original_km2"] for o in obs)
            observed_sum = sum(o["area_original_km2"] for o in obs)
            self.assertGreaterEqual(props["area_km2"], observed_max * 0.98)
            self.assertAlmostEqual(
                props["area_observaciones_sum_km2"], observed_sum, delta=0.01
            )
            self.assertAlmostEqual(
                props["area_union_original_km2"],
                observed_sum - props["solapamiento_observaciones_km2"],
                delta=0.02,
            )
            self.assertAlmostEqual(
                props["area_original_km2"], props["area_union_original_km2"], delta=0.001
            )
            self.assertAlmostEqual(
                props["area_publicada_utm_km2"], props["area_km2"], delta=0.001
            )
            self.assertGreater(
                props["area_publicada_geodesica_km2"], props["area_km2"]
            )
            self.assertLessEqual(
                props["area_filtrada_km2"], props["area_union_original_km2"] + 0.01
            )
            self.assertAlmostEqual(
                props["area_simplificada_km2"], props["area_km2"], delta=0.01
            )
            self.assertIn("no es una mancha simultánea", props["metodo"])
            self.assertIsInstance(props["reparaciones"], list)
            total += props["area_km2"]
        self.assertGreaterEqual(total, 500)
        self.assertLessEqual(total, 600)

    def test_flood_audit_report_consistente(self):
        flood = load("flood_2017.geojson")["features"]
        audit = load("flood_2017_audit.json")
        self.assertEqual(audit["crs_metrico"], "EPSG:32717")
        self.assertEqual(audit["fuente"], "copernicus-ems-emsr199")
        self.assertEqual(len(audit["aois"]), 2)

        for feature in flood:
            props = feature["properties"]
            aoi = props["aoi"]
            report = audit["aois"][aoi]
            self.assertEqual(report["observaciones"], props["observaciones"])
            self.assertEqual(report["reparaciones"], props["reparaciones"])
            for name in (
                "union_original",
                "filtrada",
                "simplificada",
                "publicada_utm",
                "publicada_geodesica",
            ):
                self.assertIn(name, report["areas_km2"], aoi)
            self.assertAlmostEqual(
                report["areas_km2"]["union_original"],
                props["area_union_original_km2"],
                delta=0.01,
            )
            self.assertAlmostEqual(
                report["areas_km2"]["filtrada"],
                props["area_filtrada_km2"],
                delta=0.01,
            )
            self.assertAlmostEqual(
                report["areas_km2"]["simplificada"],
                props["area_simplificada_km2"],
                delta=0.01,
            )
            self.assertAlmostEqual(
                report["areas_km2"]["publicada_utm"],
                props["area_publicada_utm_km2"],
                delta=0.01,
            )

            geom = shape(feature["geometry"])
            published_parts = 1 if geom.geom_type == "Polygon" else len(geom.geoms)
            self.assertEqual(report["componentes"]["publicada"], published_parts, aoi)
            for stage in (
                "union_a_filtrada",
                "filtrada_a_simplificada",
                "simplificada_a_publicada",
            ):
                metrics = report["fidelidad"][stage]
                self.assertGreaterEqual(metrics["iou"], 0.0, aoi)
                self.assertLessEqual(metrics["iou"], 1.0, aoi)
                self.assertGreaterEqual(metrics["diferencia_simetrica_km2"], 0.0, aoi)
                self.assertGreaterEqual(metrics["hausdorff_m"], 0.0, aoi)
                self.assertGreaterEqual(metrics["distancia_media_limite_m"], 0.0, aoi)
                self.assertGreaterEqual(metrics["distancia_p95_limite_m"], 0.0, aoi)

            compact = props["auditoria_geometrica"]
            self.assertEqual(compact["crs"], "EPSG:32717")
            self.assertEqual(compact["informe"], "flood_2017_audit.json")
            self.assertAlmostEqual(
                compact["iou_union_filtrada"],
                report["fidelidad"]["union_a_filtrada"]["iou"],
                places=6,
            )
            self.assertAlmostEqual(
                compact["iou_filtrada_simplificada"],
                report["fidelidad"]["filtrada_a_simplificada"]["iou"],
                places=6,
            )
            self.assertAlmostEqual(
                compact["iou_simplificada_publicada"],
                report["fidelidad"]["simplificada_a_publicada"]["iou"],
                places=6,
            )

    def test_fidelidad_declarada_en_limits(self):
        data = json.loads((RAW / "limits.json").read_text(encoding="utf-8"))
        rec = data["reconciliacion"]
        self.assertEqual(rec["crs_metrico"], "EPSG:32717")
        self.assertEqual(len(rec["fidelidad"]), 9)
        self.assertIn("reasignacion", rec)
        self.assertIn("reparaciones", rec)
        for name, item in rec["fidelidad"].items():
            self.assertIn("fuente_a_reconciliada", item, name)
            full = item["fuente_a_reconciliada"]
            self.assertGreater(full["iou"], 0.98, name)
            self.assertGreaterEqual(full["hausdorff_m"], 0.0, name)
            self.assertGreaterEqual(full["distancia_p95_limite_m"], 0.0, name)
        self.assertGreaterEqual(
            rec["reasignacion"]["superficie_asignada_por_proximidad_km2"], 0.0
        )


if __name__ == "__main__":
    unittest.main()
