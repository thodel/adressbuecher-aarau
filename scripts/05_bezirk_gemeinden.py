"""05_bezirk_gemeinden.py — Gemeinden des Bezirks 1913 im Schema der Einträge → data/csv/04_gemeinden_1913.csv.

    python scripts/05_bezirk_gemeinden.py

Liest `04_bezirk_1913.csv` (scripts/04_bezirk.py) und schreibt Personen und Firmen in den Spalten, die Vernetzte
Schweiz aus den Adressbüchern liest (wie `04_gemeinden.csv` in adressbuecher-lausanne, Art `gemeinden`):

- `municipality` ist die Gemeinde 1914 im Namen des Gemeindeverzeichnisses («Buchs» → «Buchs (AG)», «Hirschtal» →
  «Hirschthal»); die gedruckte Überschrift steht in `heading`.
- `occupation_raw`: bei Ämtern Amt und, falls gedruckt, Beruf («Gemeinderäte; Schriftsetzer»), beim Gewerbe die Rubrik
  und der Zusatz der Zeile («Handlungen; Spezerei und Mercerie»). Der Zusatz kann auch ein Weiler oder ein Hausname sein
  («Ebne», «zum Bären»); das Buch trennt das nicht.
- Keine Strassen und Hausnummern: das Buch hat keine.
Fliesstext (Einwohnerzahl, Vereine) und Institutionen fallen weg.
"""
from __future__ import annotations

import csv
from pathlib import Path

SRC = Path("data/csv/04_bezirk_1913.csv")
OUT = Path("data/csv/04_gemeinden_1913.csv")
FIELDS = ["entry_id", "volume", "page", "section", "line_from", "line_to", "entry_type", "dash_prefix", "surname",
          "alliance_name", "forename", "title", "civil_status", "occupation_raw", "heading", "register_flag",
          "parse_method", "text", "municipality"]
# gedruckte Überschrift → Gemeinde 1914 (data/ref/municipalities_1914.csv in vernetzte-schweiz)
MUNICIPALITY_1914 = {"Buchs": "Buchs (AG)", "Densbüren-Asp": "Densbüren", "Erlinsbach (Aargau)": "Erlinsbach",
                     "Hirschtal": "Hirschthal", "Rohr": "Rohr (AG)"}


def occupation(r: dict) -> str:
    head = r["role"] if r["kind"] == "amt" else r["rubric"]
    return "; ".join(x for x in (head, r["rest"].strip()) if x)


def convert(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        if r["kind"] == "text" or r["entry_type"] not in ("person", "firma") or not r["surname"]:
            continue
        out.append({
            "entry_id": r["entry_id"], "volume": r["volume"], "page": r["page"], "section": "gemeinden",
            "line_from": r["line"], "line_to": r["line"], "entry_type": r["entry_type"], "dash_prefix": r["dash_prefix"],
            "surname": r["surname"], "alliance_name": r["alliance_name"], "forename": r["forename"], "title": r["title"],
            "civil_status": r["civil_status"], "occupation_raw": occupation(r), "heading": r["municipality"],
            "register_flag": r["register_flag"], "parse_method": "gemini-3.5-flash, 04_bezirk", "text": r["text"],
            "municipality": MUNICIPALITY_1914.get(r["municipality"], r["municipality"]),
        })
    return out


def main() -> None:
    with SRC.open(encoding="utf-8") as fh:
        rows = convert(list(csv.DictReader(fh)))
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print(f"{len(rows)} Einträge → {OUT}: " + ", ".join(f"{k} {v}" for k, v in Counter(r["municipality"] for r in rows).items()))


if __name__ == "__main__":
    main()
