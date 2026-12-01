"""Frühe Bände (Gemini): mehrere Personen in einer Hauszeile (Meldung 01.12.2026, 1877 Bild 28,
«351 Aargauische Kreditanstalt. Hochstraßer, Arnold, Bankdirektor, von Egg.»), scripts/05d_llm_buildings.py.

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
    mod.FORENAMES.update({"Gottl.", "Joh."})
    mod.FORENAME_WORDS.update({"Arnold", "Gottl.", "Joh.", "Emil", "Friedrich"})
    return mod


class PersonenTrennen(unittest.TestCase):
    def setUp(self):
        self.m = _mod()

    def test_bewohner_hinter_koerperschaft(self):
        segs = self.m.split_persons("351 Aargauische Kreditanstalt. Hochstraßer, Arnold, Bankdirektor, von Egg.")
        self.assertEqual(segs, ["351 Aargauische Kreditanstalt.", "Hochstraßer, Arnold, Bankdirektor, von Egg."])
        f = self.m.person_fields(segs[1], {})
        self.assertEqual((f["surname"], f["forename"], f["occupation"], f["origin"]),
                         ("Hochstraßer", "Arnold", "Bankdirektor", "Egg"))

    def test_bewohner_hinter_person_und_kurzer_ort(self):
        self.assertEqual(len(self.m.split_persons(
            "349 Haßler-Wanger, Emil, Regt, Spezereigeschäft. Käppeli, Gottl., Regierungsrath, von Merenschwand.")), 2)
        self.assertEqual(len(self.m.split_persons("Rüetschi, Elise, Näherin, von Suhr. Gysi, Friedrich, Schlosser.")), 2)

    def test_keine_trennung_nach_abkuerzung(self):
        for t in ("Halbmeyer, Gottl. Friedrich, von Stuttgart, Gasthof z. Krone.",
                  "Koch, Lorenz, von Lenzkirch, Großh. Baden, Quinquaillerie-waarenhandlung.",
                  "Fischer, X., kath. Pfarrer, von Triengen.",
                  "Hemmeler, Verena, geb. Leutwyler, Wittwe."):
            self.assertEqual(len(self.m.split_persons(t)), 1, t)

    def test_gebaeude_bleiben_am_eintrag(self):
        for t in ("350 † Derselbe. Holzschopf.",
                  "Tanner & Cie. Gießerei, Scheune, Gartenhaus.",
                  "Hasler, Adolf, Fabrikant. Färberei, Scheune, Tuchwalke."):
            self.assertEqual(len(self.m.split_persons(t)), 1, t)


class Seite1877(unittest.TestCase):
    """Ganzer Lauf: Bild 28 von 1877."""

    @classmethod
    def setUpClass(cls):
        m = _mod()
        pages = m.load("gemini-frueh-v1")
        words = [t for _, _, es in pages for e in es for t in (e.get("forename") or "").replace(",", " ").split()]
        m.FORENAME_WORDS.update(t for t in words if t[:1].isupper())
        m.FORENAMES.update(t for t in m.FORENAME_WORDS if t.endswith("."))
        _, res, *_ = m.buildings([p for p in pages if p[0] == "1877" and p[1] in (28, 29)])
        cls.by_id = {r["entry_id"]: r for r in res}

    def test_kreditanstalt_und_bankdirektor(self):
        self.assertEqual(self.by_id["1877-gebaeude-028-E018"]["surname"], "Aargauische Kreditanstalt")
        r = self.by_id["1877-gebaeude-028-E018b"]
        self.assertEqual((r["surname"], r["forename"], r["occupation_raw"], r["origin_raw"], r["building_no"]),
                         ("Hochstraßer", "Arnold", "Bankdirektor", "Egg", "351"))

    def test_doppellesung_der_naechsten_zeile_faellt_weg(self):
        # «337 … Weber, Jb., Dachdeck, von Menziken.» wiederholt die Zeile 338
        self.assertNotIn("1877-gebaeude-028-E004d", self.by_id)
        self.assertEqual(self.by_id["1877-gebaeude-028-E005"]["building_no"], "338")


if __name__ == "__main__":
    unittest.main()
