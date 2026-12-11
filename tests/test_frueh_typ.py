"""Frühe Bände: Typ «institution» wie in 04_parse.body_kind (Issue #11), scripts/05d_llm_buildings.py.

    .venv/bin/python -m unittest discover -s tests -v
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("llm_buildings", ROOT / "scripts" / "05d_llm_buildings.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def kind(text, surname="", forename=""):
    return m.entry_kind({"text": text, "surname": surname, "forename": forename})


class FruehTyp(unittest.TestCase):
    def test_owners_and_bodies_are_institutions(self):
        self.assertEqual(kind("Gemeinde Aarau.", "Gemeinde Aarau"), "institution")
        self.assertEqual(kind("Die Stadt Aarau. Pfarrhaus.", "Die Stadt Aarau"), "institution")
        self.assertEqual(kind("159 Mädchenschule.", "Mädchenschule"), "institution")
        self.assertEqual(kind("Aargauische Ersparnißkasse.", "Aargauische Ersparnißkasse"), "institution")
        self.assertEqual(kind("Kreispostamt Aarau.", "Kreispostamt Aarau"), "institution")

    def test_firms(self):
        self.assertEqual(kind("Maschinenfabrik Aarau.", "Maschinenfabrik Aarau"), "firma")
        self.assertEqual(kind("Büreau von Largin, Fröhlich u. Schmuziger.", "Büreau von Largin"), "firma")
        self.assertEqual(kind("Gebr. Frey, Gerber.", "Frey"), "firma")

    def test_persons_stay_persons(self):
        self.assertEqual(kind("Hochstraßer, Arnold, Bankdirektor, von Egg.", "Hochstraßer", "Arnold"), "person")
        self.assertEqual(kind("Gemeindeschreiber Frey, Joh.", "Frey", "Joh."), "person")
        self.assertEqual(kind("Hemmeler-Hasler, Aug., Firma Hemmeler u. Cie., Quinquaillerie.", "Hemmeler", "Aug."),
                         "person")
        self.assertEqual(kind("Dürr, Gebr., Schreiner.", "Dürr", "Gebr."), "firma")


if __name__ == "__main__":
    unittest.main()
