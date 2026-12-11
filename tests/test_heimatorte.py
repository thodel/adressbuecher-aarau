"""Heimatorte: «daselbst» aus der Vorzeile, «St. Gallen», alte Schreibungen (Issue #7).

    .venv/bin/python -m unittest discover -s tests -v
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


llm = _load("llm_buildings", "05d_llm_buildings.py")
norm = _load("normalise", "06_normalise.py")


class Heimatorte(unittest.TestCase):
    def test_daselbst_takes_the_line_before(self):
        res = [{"volume": "1859", "origin_raw": "Reitenbuch", "residual": ""},
               {"volume": "1859", "origin_raw": "daselbst", "residual": ""},
               {"volume": "1859", "origin_raw": "das.", "residual": ""},
               {"volume": "1867", "origin_raw": "daselbst", "residual": ""}]
        self.assertEqual(llm.resolve_daselbst(res), 2)
        self.assertEqual([r["origin_raw"] for r in res], ["Reitenbuch", "Reitenbuch", "Reitenbuch", "daselbst"])
        self.assertIn("aus der Vorzeile", res[1]["residual"])

    def test_st_gallen_is_not_cut_after_st(self):
        self.assertEqual(norm.norm_origin("St. Gallen.", "")[0], "St. Gallen")
        self.assertEqual(norm.norm_origin("Densbüren. Generalagentur", "")[0], "Densbüren")

    def test_old_spellings(self):
        self.assertEqual(norm.norm_origin("Leibstatt.", "")[0], "Leibstadt")
        self.assertEqual(norm.norm_origin("Birrenlauf", "")[0], "Schinznach-Bad")


if __name__ == "__main__":
    unittest.main()
