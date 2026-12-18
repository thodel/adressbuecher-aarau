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


    def test_names_of_one_office_line_get_own_ids(self):
        ids = [r["entry_id"] for r in self.rows if r.get("role") == "Gemeinderäte"]
        self.assertEqual(ids, [ids[0], ids[0] + "-2", ids[0] + "-3"])
        self.assertEqual(len({r["entry_id"] for r in self.rows}), len(self.rows))

    def test_schema_for_vernetzte_schweiz(self):
        spec = importlib.util.spec_from_file_location("gem", ROOT / "scripts" / "05_bezirk_gemeinden.py")
        g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(g)
        out = g.convert([{**r, **{k: r.get(k, "") for k in b.FIELDS}} for r in self.rows])
        self.assertNotIn("text", {r["section"] for r in out})
        rat = next(r for r in out if r["surname"] == "Ott" and r["forename"] == "Rudolf")
        self.assertEqual((rat["occupation_raw"], rat["municipality"], rat["section"]), ("Gemeinderäte", "Biberstein", "gemeinden"))
        self.assertEqual(g.MUNICIPALITY_1914["Buchs"], "Buchs (AG)")
        # Ort vor dem Namen: aus dem Text neu gelesen, zwei Posthalter in einer Zeile
        row = {**{k: "" for k in b.FIELDS}, "entry_id": "x", "kind": "amt", "role": "Posthalter", "entry_type": "person",
               "surname": "Rombach: Häuselmann", "text": "Posthalter: Rombach: Häuselmann, Jakob. Küttigen: Bircher, Hans."}
        two = g.convert([row])
        self.assertEqual([(r["entry_id"], r["surname"], r["forename"]) for r in two],
                         [("x", "Häuselmann", "Jakob"), ("x-2", "Bircher", "Hans")])

if __name__ == "__main__":
    unittest.main()
