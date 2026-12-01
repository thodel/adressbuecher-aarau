"""Hausnumerierung 1900 (Meldung 01.12.2026): die Strasse jeder Zeile kommt aus dem Zwischentitel der Lesung,
scripts/05d_llm_buildings.py.

    .venv/bin/python -m unittest discover -s tests -v
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("llm_buildings", ROOT / "scripts" / "05d_llm_buildings.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Hausnumerierung1900(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _ = _mod().hausnumerierung("qwen-1900hn-v1")
        cls.by_no = {r["new_no"]: r for r in rows}
        cls.rows = rows

    def test_jede_zeile_hat_eine_strasse(self):
        self.assertEqual([r["row_id"] for r in self.rows if not r["heading"]], [])

    def test_strasse_wechselt_mitten_auf_der_seite(self):
        # Bild 10: «Laurenzenthorgasse.» ab Nr. 114, «Milchgasse.» ab Nr. 127
        self.assertEqual(self.by_no["113"]["heading"], "Pelzgasse")
        self.assertEqual(self.by_no["114"]["heading"], "Laurenzentorgasse")
        self.assertEqual(self.by_no["127"]["heading"], "Milchgasse")

    def test_strasse_geht_ueber_den_seitenwechsel(self):
        # Bild 10 beginnt ohne Titel mit Nr. 96, die Pelzgasse kommt von Bild 9
        self.assertEqual((self.by_no["96"]["page"], self.by_no["96"]["heading"]), ("10", "Pelzgasse"))


if __name__ == "__main__":
    unittest.main()
