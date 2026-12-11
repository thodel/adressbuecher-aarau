"""Gemeinden des Bezirks 1913 (scripts/04_bezirk.py, Issue #8).

    .venv/bin/python -m unittest discover -s tests -v
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bezirk", ROOT / "scripts" / "04_bezirk.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

PAGE = """— 241 —

# Biberstein.
654 Einwohner, Postablage, (Postverbindung zweimal täglich), Pfarrgemeinde Kirchberg.

## Behörden und Beamte.
Gemeindeammann: Schärli, Kaspar.
Gemeinderäte: Siebenmann, Heinr.; Ott, Rudolf u. Häuptli, Rudolf.

## Fischer.
Schärrer, Jakob.
— Johannes, zur Aarfähre.
— -Schild, Witwe, Ebne.
Müller, Samuel.*
Frau Barbara Häuptli.
Suter & Co.*
"""
NEXT = """— 242 —

Kyburz, Herm., Hard.

## Vereine.
Frauenverein, Männerchor.
"""


class Bezirk(unittest.TestCase):
    def setUp(self):
        self.rows = b.parse([(277, PAGE), (278, NEXT)])

    def test_municipality_population_and_offices(self):
        amt = [r for r in self.rows if r["kind"] == "amt"]
        self.assertEqual([(r["role"], r["surname"], r["forename"]) for r in amt],
                         [("Gemeindeammann", "Schärli", "Kaspar"), ("Gemeinderäte", "Siebenmann", "Heinr."),
                          ("Gemeinderäte", "Ott", "Rudolf"), ("Gemeinderäte", "Häuptli", "Rudolf")])
        self.assertTrue(all(r["municipality"] == "Biberstein" and r["population"] == "654" for r in self.rows))

    def test_dash_inherits_surname_and_alliance(self):
        g = {r["text"]: r for r in self.rows if r["kind"] == "gewerbe"}
        self.assertEqual((g["— Johannes, zur Aarfähre."]["surname"], g["— Johannes, zur Aarfähre."]["forename"],
                          g["— Johannes, zur Aarfähre."]["rest"]), ("Schärrer", "Johannes", "zur Aarfähre"))
        r = g["— -Schild, Witwe, Ebne."]
        self.assertEqual((r["surname"], r["alliance_name"], r["civil_status"], r["rest"]), ("Schärrer", "Schild", "Witwe", "Ebne"))

    def test_star_title_firm_and_page_break(self):
        g = {r["text"]: r for r in self.rows if r["kind"] == "gewerbe"}
        self.assertEqual(g["Müller, Samuel.*"]["register_flag"], "1")
        self.assertEqual((g["Frau Barbara Häuptli."]["forename"], g["Frau Barbara Häuptli."]["surname"]), ("Barbara", "Häuptli"))
        self.assertEqual(g["Suter & Co.*"]["entry_type"], "firma")
        self.assertEqual(g["Kyburz, Herm., Hard."]["rubric"], "Fischer")  # Rubrik läuft über den Seitenwechsel
        self.assertEqual([r["kind"] for r in self.rows if r["rubric"] == "Vereine"], ["text"])


if __name__ == "__main__":
    unittest.main()
