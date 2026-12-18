"""04_bezirk.py — Gemeinden des Bezirks Aarau im Band 1913 (S. 277–297) → data/csv/04_bezirk_1913.csv (Issue #8).

    python scripts/04_bezirk.py [--run aarau-bezirk-gemini-1913 --reader gemini-3.5-flash]

Der Teil ist kein Einwohnerverzeichnis, sondern je Gemeinde: Einwohnerzahl und Post, «Behörden und Beamte»
(«Gemeindeammann: Schärli, Kaspar.»), danach Gewerbe nach Rubriken («Bäcker.», «Landwirte.», «Wirtschaften.»)
und Vereine. Gelesen mit Gemini (`02e_gemini_text.py --prompt bezirk`), das die Gliederung mit «# Gemeinde» und
«## Rubrik» markiert. Gemeinde und Rubrik laufen über den Seitenwechsel weiter. Der Stern heisst hier «im
Handelsregister eingetragen» (Legende S. 277), nicht Bürger.

Eine Zeile je Person, Firma oder Amt (`kind`):
- `amt`: eine Person in einem Amt (`role`); mehrere Namen eines Amts sind durch «;» getrennt, der zweite und
  jeder weitere bekommt an die Kennung «-2», «-3» … angehängt.
- `gewerbe`: ein Eintrag unter einer Gewerbe-Rubrik; «—» wiederholt den Familiennamen der Zeile darüber,
  «— -Roth» bzw. «-Roth» setzt dazu den Allianznamen.
- `text`: Fliesstext (Einwohnerzahl und Post der Gemeinde, Vereine, Genossenschaften, Bibliotheken), unzerlegt.
`entry_type` ist person, firma oder institution (wie 04_parse.body_kind).
"""
from __future__ import annotations

import argparse
import csv
import importlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
body_kind = importlib.import_module("04_parse").body_kind

OUT = Path("data/csv/04_bezirk_1913.csv")
FIELDS = ["entry_id", "volume", "page", "line", "municipality", "population", "rubric", "kind", "role", "entry_type",
          "surname", "alliance_name", "forename", "title", "civil_status", "rest", "register_flag", "dash_prefix",
          "text"]
TEXT_RUBRIC = re.compile(r"Verein|Genossenschaft|Bibliothek|Telegraph|Sprechstation|Kasse|Post\b|Kirche", re.I)
PAGE_NO = re.compile(r"^[\W_]*\d{3}[\W_]*$")
DASH = re.compile(r"^(?:—|–|--|-(?=\s))\s*")
CIVIL = re.compile(r"^(Witwe|Wwe\.?|Wb\.?|Erben|Söhne|Gebrüder|Gebr\.|Frau|Frl\.|sel\.)$")
TITLE = re.compile(r"^(Frau|Frl\.|Fräulein|Herr|Dr\.)\s+")
FIRM = re.compile(r"&|\bCo\.|\bCie\.|\bSöhne\b|\bAG\b|A\.-G\.|\bGebr\.")


ABBR: set[str] = set()  # Wörter, die mitten in einer Zeile mit Punkt stehen («Heinr.,»): Abkürzungen


def learn_abbreviations(texts: list[str]) -> None:
    """Am Zeilenende fallen Abkürzungs- und Schlusspunkt zusammen («Siebenmann, Heinr.»). Was mitten in einer Zeile
    mit Punkt vor einem Komma oder Strichpunkt steht, ist eine Abkürzung und behält den Punkt auch am Ende."""
    for t in texts:
        ABBR.update(re.findall(r"\b([A-ZÄÖÜ][a-zäöüß]{0,6})\.\s*[,;]", t))


def end_stop(s: str) -> str:
    """Schlusspunkt entfernen, ausser er gehört zu einer Abkürzung («Heinr.», «Jak.»)."""
    s = s.strip()
    m = re.search(r"\b([A-ZÄÖÜa-zäöüß]+)\.$", s)
    if m and (m.group(1) in ABBR or len(m.group(1)) <= 2):
        return s
    return s.rstrip(".").strip()


def split_names(names: str) -> list[str]:
    """«Siebenmann, Heinr.; Ott, Rudolf u. Häuptli, Rudolf» → drei Namen."""
    out = []
    for part in names.split(";"):
        out += [p for p in re.split(r"\s+u\.\s+(?=[A-ZÄÖÜ][\w-]+,)", part) if p.strip()]
    return [end_stop(p.strip(" ")) for p in out]


def parse_name(s: str, prev_surname: str) -> dict:
    """«Siegrist, Arnold, Gasthof z. Bären.» → Felder; «— -Roth, Jak.» erbt den Familiennamen."""
    rec = {"surname": "", "alliance_name": "", "forename": "", "title": "", "civil_status": "", "rest": "",
           "register_flag": "1" if "*" in s else "", "dash_prefix": ""}
    s = end_stop(s.replace("*", ""))
    m = DASH.match(s)
    inherited = False
    if m or re.match(r"^-[A-ZÄÖÜ]", s):
        inherited = True
        rec["dash_prefix"] = "1"
        s = s[m.end():] if m else s
    t = TITLE.match(s)
    if t:
        rec["title"] = t.group(1)
        s = s[t.end():]
    parts = [p.strip() for p in s.split(",")]
    head = parts.pop(0) if parts else ""
    if inherited:
        if head.startswith("-"):
            rec["surname"], rec["alliance_name"] = prev_surname, head.lstrip("- ").strip()
        else:
            rec["surname"] = prev_surname
            parts.insert(0, head)  # «— Johannes, Fuhrmann»: der Kopf ist der Vorname
    elif rec["title"] and len(head.split()) == 2 and not parts:
        rec["forename"], rec["surname"] = head.split()  # «Frau Barbara Häuptli»
    elif rec["title"] and len(head.split()) == 2:
        rec["forename"], rec["surname"] = head.split()
    elif FIRM.search(head) or body_kind(head) or " " in head:
        rec["surname"] = head  # «Ausrüstanstalt Aarau A.-G. in Buchs», «Frey, Rüegg & Cie.»: nicht am «-» trennen
    else:
        sur, _, alli = head.partition("-")
        rec["surname"], rec["alliance_name"] = sur.strip(), alli.strip()
    if parts and CIVIL.match(parts[0]):
        rec["civil_status"] = parts.pop(0)
    elif parts and not rec["forename"] and re.match(r"^[A-ZÄÖÜ][\w.]*(\s+[A-ZÄÖÜ][\w.]*)*$", parts[0]) \
            and not FIRM.search(head):
        rec["forename"] = parts.pop(0)
    rec["rest"] = ", ".join(parts)
    return rec


def entry_type(head: str, rec: dict) -> str:
    if FIRM.search(head) or rec["civil_status"] in ("Gebrüder", "Gebr.", "Söhne"):
        return "firma"
    kind = body_kind(head)
    if kind:
        return kind
    if not rec["forename"] and not rec["civil_status"] and not rec["dash_prefix"] and " " in rec["surname"]:
        return "institution" if re.search(r"Verein|Konsum|Gesellschaft|Genossenschaft|Sanatorium|Anstalt", head) \
            else "firma"
    return "person"


def parse(pages: list[tuple[int, str]]) -> list[dict]:
    learn_abbreviations([t for _, t in pages])
    rows, muni, pop, rubric, prev_surname, after_head = [], "", "", "", "", False
    for page, text in pages:
        for i, ln in enumerate(text.splitlines(), 1):
            s = ln.strip()
            if not s or PAGE_NO.match(s) or s in ("Notizen.", "Notizen"):
                continue
            base = {"entry_id": f"1913-bezirk-{page:03d}-L{i:03d}", "volume": "1913", "page": str(page), "line": str(i),
                    "text": s}
            if s.startswith("# "):
                muni, rubric, prev_surname, after_head, pop = s[2:].strip().rstrip("."), "", "", True, ""
                continue
            if s.startswith("## "):
                rubric, prev_surname, after_head = s[3:].strip().rstrip("."), "", False
                continue
            if not muni:
                continue  # Titel und Legende vor der ersten Gemeinde
            if after_head:  # «654 Einwohner, Postablage, …»
                m = re.match(r"(\d[\d' ]*)\s+Einwohner", s)
                pop = m.group(1).replace("'", "").replace(" ", "") if m else ""
                rows.append({**base, "municipality": muni, "population": pop, "rubric": "", "kind": "text"})
                after_head = False
                continue
            common = {**base, "municipality": muni, "population": pop, "rubric": rubric}
            if TEXT_RUBRIC.search(rubric):
                rows.append({**common, "kind": "text"})
                continue
            m = re.match(r"^([A-ZÄÖÜ][\w .\-/]*?):\s*(.+)$", s)
            if m and (rubric.startswith("Behörden") or not rubric):
                role, names = m.group(1).strip(), m.group(2)
                for k, n in enumerate(split_names(names), 1):
                    rec = parse_name(n, "")
                    # mehrere Namen einer Zeile: der erste behält die Zeilenkennung, die weiteren -2, -3 …
                    eid = base["entry_id"] + (f"-{k}" if k > 1 else "")
                    rows.append({**common, **rec, "entry_id": eid, "kind": "amt", "role": role, "entry_type": "person"})
                continue
            rec = parse_name(s, prev_surname)
            head = re.split(r",", s.lstrip("—–- "), maxsplit=1)[0]
            rows.append({**common, **rec, "kind": "gewerbe", "entry_type": entry_type(head, rec)})
            if rec["surname"] and not rec["dash_prefix"]:
                prev_surname = rec["surname"]
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", default="aarau-bezirk-gemini-1913")
    ap.add_argument("--reader", default="gemini-3.5-flash")
    a = ap.parse_args()
    files = sorted((Path("data/atr") / a.run / a.reader).glob("1913_p*.json"))
    pages = [(int(f.stem.split("_p")[1]), json.loads(f.read_text(encoding="utf-8"))["text"]) for f in files]
    rows = parse(pages)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, restval="")
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print(f"{len(pages)} Seiten → {len(rows)} Zeilen → {OUT}: " + ", ".join(f"{k} {v}" for k, v in Counter(r["kind"] for r in rows).items()))
    print("Gemeinden:", ", ".join(dict.fromkeys(r["municipality"] for r in rows)))


if __name__ == "__main__":
    main()
