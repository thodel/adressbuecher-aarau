"""Berufsregister 1884, Rubrik «Agenturen» (Bild 75, Meldung 01.12.2026): Funktionen der Agenten stehen auf eigenen
Zeilen unter Name und Adresse, scripts/04_parse.py.

    .venv/bin/python -m unittest discover -s tests -v
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _parse():
    spec = importlib.util.spec_from_file_location("parse", ROOT / "scripts" / "04_parse.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Bild 75 der Gemini-Lesung, gekürzt
AGENTUREN = """Agenturen.
Dolder, Johann, Graben 219.
Hauptagentur der allgem. Versicherungs=
  Gesellschaft der „Helvetia“ in St.
  Gallen.
[spalte 2]
Hauptagentur der London „Union“,
  Lebensversicherungs-Gesellschaft.
Haberstich = Scheuermann, Sl., obere
  Vorstadt 938.
Hauptagentur der schweiz. Rentenanstalt
  in Zürich.
Martin, Rudolf, Halden 267.
Generalagent, der Lebensversicherungs=
  Gesellschaft La Fonciere in Paris.
Vertreter der Reichs-Versicherungsbank
  in Bremen.
Mathys, R., z. Krone, Kronengasse 39."""


class Agenturen1884(unittest.TestCase):
    def setUp(self):
        self.p = _parse()
        self.rows = self.p.parse_page(AGENTUREN, "1884", 75, section="berufe", forenames={"Johann", "Rudolf"})

    def test_rubrik_bleibt_agenturen(self):
        # «  Gallen.» ist die Folgezeile von «… in St.», keine Rubrik
        self.assertEqual({r["heading"] for r in self.rows}, {"Agenturen"})

    def test_jede_person_ein_eintrag(self):
        self.assertEqual([(r["surname"], r["alliance_name"]) for r in self.rows],
                         [("Dolder", ""), ("Haberstich", "Scheuermann"), ("Martin", ""), ("Mathys", "")])

    def test_funktion_gehoert_zur_person_darueber(self):
        martin = next(r for r in self.rows if r["surname"] == "Martin")
        self.assertIn("Generalagent", martin["occupation_raw"])
        self.assertIn("Reichs-Versicherungsbank in Bremen", martin["occupation_raw"])
        self.assertEqual((martin["street_raw"], martin["building_no"]), ("Halden", "267"))

    def test_funktionszeile_im_einwohnerverzeichnis_unveraendert(self):
        # nur das Berufsregister kennt Funktionszeilen
        kinds = [k for *_, k in self.p.page_to_entries(self.p.prenormalise(AGENTUREN))]
        self.assertNotIn("note", kinds)


if __name__ == "__main__":
    unittest.main()
