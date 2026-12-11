"""Wohnortstabilität 1884–1899 (scripts/61_wohnorte.py, Issue #1).

    .venv/bin/python -m unittest discover -s tests -v
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("wohnorte", ROOT / "scripts" / "61_wohnorte.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)


def e(eid, vol, street, no):
    return {"entry_id": eid, "volume": vol, "street_raw": street, "building_no": no, "surname": "X", "forename": "Y",
            "occupation_raw": "", "citizen_flag": ""}


class Wohnorte(unittest.TestCase):
    def test_status(self):
        self.assertEqual(w.status(e("a", "1884", "Gais", "1186"), e("b", "1888", "in der Gais", "1186a")), "stabil")
        self.assertEqual(w.status(e("a", "1884", "Milchgasse", "147"),
                                  e("b", "1888", "Schuhmacher von Mitlödi (Glarus) Milchgasse", "151")), "umzug_strasse")
        self.assertEqual(w.status(e("a", "1884", "Halden", "281"), e("b", "1888", "Pelzgasse", "135")), "umzug")

    def test_independent_evidence_excludes_street_and_number(self):
        self.assertTrue(w.independent("vorname+3;beruf"))
        self.assertFalse(w.independent("vorname+3;strasse;nr"))
        self.assertFalse(w.independent("vorname+2;strasse"))

    def test_only_next_volume_and_good_tiers(self):
        ents = {"a": e("a", "1884", "Gais", "1"), "b": e("b", "1888", "Gais", "1"), "c": e("c", "1892", "Gais", "1"),
                "d": e("d", "1884", "Halden", "2")}
        links = [{"entry_id": "a", "other_volume": "1888", "other_id": "b", "tier": "sicher", "score": "6",
                  "evidence": "vorname+3;beruf;strasse"},
                 {"entry_id": "d", "other_volume": "1892", "other_id": "c", "tier": "sicher", "score": "6",
                  "evidence": "vorname+3;beruf"}]
        out = {r["entry_id"]: r for r in w.classify(ents, links)}
        self.assertEqual(out["a"]["status"], "stabil")
        self.assertEqual(out["d"]["status"], "nicht_gefunden")  # 1892 ist nicht der nächste Band


if __name__ == "__main__":
    unittest.main()
