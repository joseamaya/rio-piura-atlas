import json
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "web" / "public" / "data"
SOURCES = ROOT / "data" / "sources.yml"


class TestPluvial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = json.loads((DATA / "pluvial-contexto.json").read_text(encoding="utf-8"))
        fuentes = yaml.safe_load(SOURCES.read_text(encoding="utf-8")) or {}
        cls.fuentes = {f["id"]: f for f in fuentes.get("fuentes") or []}

    def test_figura_existe(self):
        img = DATA / "pluvial-contexto.jpg"
        self.assertTrue(img.exists())
        self.assertGreater(img.stat().st_size, 0)

    def test_bbox_y_tamano(self):
        self.assertEqual(len(self.meta["bbox"]), 4)
        self.assertTrue(all(isinstance(v, (int, float)) for v in self.meta["bbox"]))
        self.assertGreater(self.meta["ancho"], 0)
        self.assertGreater(self.meta["alto"], 0)

    def test_fuentes_existen_y_no_estan_bloqueadas(self):
        self.assertTrue(self.meta["fuentes"])
        for fid in self.meta["fuentes"]:
            self.assertIn(fid, self.fuentes, fid)
            self.assertNotEqual(
                self.fuentes[fid].get("publicacion"),
                "bloqueada",
                f"{fid} no puede sostener una lámina publicada",
            )

    def test_limites_visibles(self):
        self.assertIn("No es un mapa de riesgo", self.meta["limitaciones"])
        self.assertIn("No usar para evacuación", self.meta["advertencia"])
        self.assertIn("drenaje", self.meta["limitaciones"].lower())

    def test_auditoria_drenaje(self):
        audit = self.meta["auditoria_drenaje"]
        self.assertGreater(audit["tramos"], 0)
        self.assertGreater(audit["longitud_km"], 0)
        self.assertLessEqual(audit["tramos_con_nombre"], audit["tramos"])


if __name__ == "__main__":
    unittest.main()
