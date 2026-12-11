"""61_wohnorte.py — Wohnortstabilität 1884 → 1888 → 1892 → 1896 → 1899: wer bleibt im Haus, wer zieht um? (Issue #1)

    python scripts/61_wohnorte.py   # data/csv/61_wohnorte.csv, data/csv/61_wohnorte_stats.csv

Verknüpft nichts neu, sondern nimmt die Treffer von `81_baende.py` (`web/baende.csv`, Einwohner → Einwohner des
nächsten Bands, Stufe «sicher» oder «wahrscheinlich»). Die Gebäudenummer läuft bis 1899 durch die ganze Stadt
(«Gais 1186»); 1900 wurde je Strasse neu nummeriert, darum endet die Reihe mit 1899.

Status je Person des früheren Bands (erste Adresse, `address_seq` 1):
- `stabil`: gleiche Gebäudenummer (Buchstabe am Ende zählt nicht: «1186a» = «1186»).
- `umzug_strasse`: andere Nummer, gleiche Strasse; `umzug`: andere Strasse.
- `adresse_unbekannt`: eine Nummer fehlt.
- `nicht_gefunden`: kein Treffer im nächsten Band (Wegzug, Tod, Heirat, oder die Verknüpfung fand die Person nicht).

**Verzerrung.** Gleiche Strasse (+2) und gleiche Nummer (+1) sind Belege der Verknüpfung; Bleibende werden darum
leichter gefunden. `anteil_stabil` rechnet nur mit Paaren, die auch ohne Strasse und Nummer die Stufe
«wahrscheinlich» (4 Punkte) erreichen, also mit Vorname und Beruf oder Allianzname.

Prüfung der Nummern: Wäre zwischen zwei Bänden umnummeriert worden, läge der Anteil «stabil» nahe null. Er liegt
für jedes Bandpaar über 50 % (Stats), die Nummern sind also stabil.
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

CSV_DIR = Path("data/csv")
VOLUMES = ["1884", "1888", "1892", "1896", "1899"]
FILES = ["04_entries_fraktur.csv", "04_entries_antiqua.csv"]
POINTS = {"vorname+3": 3, "vorname+2": 2, "vorname+1": 1, "allianz": 2, "beruf": 2, "strasse": 2, "nr": 1}


def house(no: str) -> str:
    m = re.match(r"\D*(\d+)", no or "")
    return m.group(1) if m else ""


def skey(street: str) -> str:
    s = (street or "").lower().replace("ß", "ss").replace("strasse", "str").replace("str.", "str")
    return re.sub(r"[^a-zäöü]", "", s)


def independent(evidence: str) -> bool:
    """Reicht der Treffer ohne Strasse und Nummer noch für «wahrscheinlich» (4 Punkte)?"""
    return sum(POINTS.get(e, 0) for e in evidence.split(";") if e not in ("strasse", "nr")) >= 4


def status(a: dict, b: dict) -> str:
    ha, hb = house(a["building_no"]), house(b["building_no"])
    if not ha or not hb:
        return "adresse_unbekannt"
    if ha == hb:
        return "stabil"
    ka, kb = skey(a["street_raw"]), skey(b["street_raw"])
    # «Schuhmacher von Mitlödi (Glarus) Milchgasse»: Parserrest vor der Strasse, darum auch das Wortende vergleichen
    same = bool(ka and kb) and (ka == kb or ka.endswith(kb) or kb.endswith(ka))
    return "umzug_strasse" if same else "umzug"


def classify(entries: dict[str, dict], links: list[dict]) -> list[dict]:
    nxt = {v: VOLUMES[i + 1] for i, v in enumerate(VOLUMES[:-1])}
    best = {}
    for ln in links:
        a = entries.get(ln["entry_id"])
        if not a or a["volume"] not in nxt or ln["other_volume"] != nxt[a["volume"]]:
            continue
        if ln["tier"] not in ("sicher", "wahrscheinlich") or ln["other_id"] not in entries:
            continue
        if ln["entry_id"] not in best or int(ln["score"]) > int(best[ln["entry_id"]]["score"]):
            best[ln["entry_id"]] = ln
    out = []
    for eid, a in entries.items():
        if a["volume"] not in nxt:
            continue
        ln = best.get(eid)
        b = entries[ln["other_id"]] if ln else None
        out.append({"entry_id": eid, "volume_from": a["volume"], "volume_to": nxt[a["volume"]],
                    "entry_id_to": b["entry_id"] if b else "", "status": status(a, b) if b else "nicht_gefunden",
                    "evidence": ln["evidence"] if ln else "", "tier": ln["tier"] if ln else "",
                    "beleg_unabhaengig": ("ja" if independent(ln["evidence"]) else "nein") if ln else "",
                    "citizen": "1" if a.get("citizen_flag") == "1" else "",
                    "surname": a["surname"], "forename": a["forename"], "occupation_raw": a["occupation_raw"],
                    "street_from": a["street_raw"], "no_from": a["building_no"],
                    "street_to": b["street_raw"] if b else "", "no_to": b["building_no"] if b else ""})
    return out


def stats(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for r in rows:
        groups[(r["volume_from"], "alle")].append(r)
        groups[(r["volume_from"], "Bürger" if r["citizen"] else "Nichtbürger")].append(r)
    out = []
    for (vol, grp), rs in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1] != "alle", kv[0][1])):
        c = Counter(r["status"] for r in rs)
        ind = [r for r in rs if r["beleg_unabhaengig"] == "ja" and r["status"] in ("stabil", "umzug_strasse", "umzug")]
        st = sum(r["status"] == "stabil" for r in ind)
        out.append({"volume_from": vol, "volume_to": rs[0]["volume_to"], "gruppe": grp, "personen": len(rs),
                    "gefunden": len(rs) - c["nicht_gefunden"], "nicht_gefunden": c["nicht_gefunden"],
                    "stabil": c["stabil"], "umzug_strasse": c["umzug_strasse"], "umzug": c["umzug"],
                    "adresse_unbekannt": c["adresse_unbekannt"], "unabhaengig_belegt": len(ind),
                    "unabhaengig_stabil": st, "anteil_stabil": f"{st / len(ind):.3f}" if ind else ""})
    return out


def main() -> None:
    entries = {}
    for f in FILES:
        with open(CSV_DIR / f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if (r["volume"] in VOLUMES and r["entry_type"] == "person" and r["section"] == "einwohner"
                        and r.get("address_seq", "1") in ("", "1") and r["surname"]):
                    entries.setdefault(r["entry_id"], r)
    with open("web/baende.csv", encoding="utf-8") as fh:
        links = list(csv.DictReader(fh))
    rows = classify(entries, links)
    st = stats(rows)
    for name, data in (("61_wohnorte.csv", rows), ("61_wohnorte_stats.csv", st)):
        with open(CSV_DIR / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    for s in st:
        if s["gruppe"] == "alle":
            print(f"{s['volume_from']} → {s['volume_to']}: {s['personen']} Personen, {s['gefunden']} gefunden, "
                  f"stabil {s['stabil']}, Umzug {s['umzug_strasse']}+{s['umzug']}; unabhängig {s['unabhaengig_belegt']}, "
                  f"Anteil stabil {s['anteil_stabil']}")


if __name__ == "__main__":
    main()
