"""05d_llm_buildings.py — frühe Bände (1833–1881, Hausnumerierung 1900) aus den LLM-Lesungen in CSV.

    python scripts/05d_llm_buildings.py --run gemini-frueh-v1 --run-1900 qwen-1900hn-v1

Liest data/atr/<run>/<band>_p<nnn>.jsonl (scripts/02d_llm_pages.py: ein JSON-Objekt je Druckzeile mit
house_no, marker, surname, forename, occupation, origin, heading, text) und schreibt:

- data/csv/05_buildings_frueh.csv  ein Gebäude je Zeile (Spalten wie 05_buildings_*.csv)
- data/csv/05_residents_frueh.csv  eine Person/Gebäudezeile je Zeile (Spalten wie 05_residents_*.csv)
- data/csv/05_register_frueh.csv   alphabetische Namensregister am Bandende (Name, Beruf, Hausnummer)
- data/csv/05_nachtraege_frueh.csv Veränderungen, Nachträge und Berichtigungen (Umzüge, neue Bewohner)
- data/csv/05_hausnumerierung_1900.csv  neue Nummer, Eigentümer, Gebäude, alte Nummer
- Abschnitt je Seite in data/csv/01_pages.csv (nur leere Felder werden gefüllt; Handangaben bleiben)

Regeln:
- Abschnitt einer Seite: «gebaeude», wenn mindestens die Hälfte der Einträge eine Hausnummer hat und der
  Text nicht mit der Nummer endet; «register», wenn die meisten Texte auf eine Nummer enden («Gehret,
  Forstinspektor 405.»); «inserate» bei langen Texten (Schnitt über 250 Zeichen); «nachtrag», wenn der
  Median der Hausnummern einer Gebäudeseite weit unter der bisher höchsten liegt (Veränderungen am Bandende); einzelne
  Einträge unter «Berichtigungen/Aenderungen/Veränderungen» gehen ebenfalls in die Nachträge; «leer» ohne
  Einträge; sonst «sonst» (Behörden, Vorspann, Tarife).
- Ein Gebäude beginnt, wo sich die Hausnummer ändert; der erste Eintrag ist der Eigentümer bzw. die erste
  Partei, die folgenden sind Bewohner. Zeilen ohne Nummer oben auf einer Seite gehören zum letzten Gebäude
  der Vorseite (Fortsetzung).
- Eine Klammer über mehrere Nummern hat das Modell teils je Nummer ausgeschrieben: aufeinanderfolgende
  Gebäude mit gleichem Text (ohne Nummer) und fortlaufenden Nummern werden zu einem Gebäude zusammengezogen
  (building_nos = alle Nummern, note = «Klammer zusammengeführt»).
- Randstreifen der Nachbarseite, die das Modell trotz Anweisung mitliest («1 C»), fallen weg; das lange s (ſ),
  das Gemini in einigen Seiten als Zeichen ausgibt, wird zu s.
- «Derselbe/Dieselbe/Dieselben/dto.» als Eigentümer → owner_same_as_prev = 1; die Gebäudeart steht dann in
  building_type des Gebäudes; die Zeile ist keine weitere Person und fehlt in 05_residents_frueh.csv.
- Bezug «Vater/Sohn/Tochter/jgr./ält.» aus dem Text in relation; Einrichtungen ohne Familiennamen («Die Stadt
  Aarau») erhalten den Namen aus dem Text und entry_type «firma».
- Strasse: die zuletzt gesehene Überschrift gilt über Seitengrenzen weiter; eine Ortsangabe in Klammern am
  Zeilenende («(Igelweid)», «(dto.)») geht für diese Zeile vor.
- Hausnummer: nennt der Text eine einzelne Nummer innerhalb einer zu weiten Klammer («103.» bei house_no
  «100–104»), gilt die Nummer aus dem Text.
- «in Küttigen» ohne «von» ist der Wohnort: residual «wohnt in …», kein Heimatort.
- 1900: Strassenverzeichnis und Verlagsanzeige am Ende sowie Spaltenköpfe fallen weg.
"""
from __future__ import annotations

import argparse
import importlib
import sys
import csv
import json
import re
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
CSV_DIR = Path("data/csv")
ATR = Path("data/atr")
B_FIELDS = ["building_id", "volume", "page", "line", "building_no", "building_nos", "marker",
            "street_raw", "owner_text", "owner_same_as_prev", "owner_surname", "owner_entry",
            "building_type", "phone_flag", "parse_confidence", "note"]
R_FIELDS = ["building_id", "building_no", "entry_id", "volume", "page", "section", "line_from", "line_to",
            "entry_type", "citizen_flag", "dash_prefix", "surname", "surname_inherited", "alliance_name",
            "maiden_name", "forename", "title", "civil_status", "relation", "occupation_raw", "origin_raw",
            "origin_canton", "address_seq", "address_role", "street_raw", "building_no", "phone_flag", "heading",
            "parse_method", "parse_confidence", "residual", "text"]
REG_FIELDS = ["entry_id", "volume", "page", "line", "surname", "forename", "civil_status", "occupation_raw",
              "building_no", "text"]
HN_FIELDS = ["row_id", "volume", "page", "line", "new_no", "surname", "alliance_name", "forename", "civil_status",
             "occupation_raw", "building_type", "old_no", "heading", "parse_confidence", "text"]
DITTO = re.compile(r"^(derselbe|dieselbe|dieselben|dasselbe|gleicher|dto\.?|„|\")$", re.I)
LEAD_NO = re.compile(r"^\s*(?:[*†]?\s*\d+[a-z]?\s*[.,]?\s*(?:[*†]\s*)?(?:(?:u\.|und|&|—|-)\s*)?)+")
TRAIL_NO = re.compile(r"\d+[a-z]?\.?\s*$")
# Körperschaften wie in 04_parse.py (body_kind, Issue #11); «Gemeinde», «Stadt Aarau», «Staat» als Eigentümer
# sind Institutionen, keine Firmen. FIRM bleibt der Rückfall für Firmen, die body_kind nicht kennt («Gebr.», «& Co»).
_parse = importlib.import_module("04_parse")
OWNER_INST = re.compile(r"\b(Gemeinde|Stadt Aarau|Staat|Einwohnergemeinde|Ortsbürgergemeinde)\b")
FIRM = re.compile(r"\b(Gebr\.|Gebrüder|Comp\.|Cie\.|& Co|Gesellschaft|Fabrik|Bank|Gemeinde|Stadt Aarau|Staat|Centralbahn|Verein)(?!\w)")  # nicht \b: «Gebr. »
NUM = re.compile(r"\d+")


HEADERS: dict[tuple[str, int], str] = {}
MED: dict[tuple[str, int], int | None] = {}  # (Band, Seite) → Median der Hausnummern  # (Band, Seite) → Kopfzeilen und Zwischentitel der Seite


def load(run: str) -> list[tuple[str, int, list[dict]]]:
    """Seiten eines Laufs; jede Zeile trägt in `_title` den zuletzt gelesenen Zwischentitel (Strasse), auch über den
    Seitenwechsel hinweg. Die Hausnumerierung 1900 liefert die Strassen nur als eigene «heading»-Zeilen."""
    pages, title, title_vol = [], "", ""
    for f in sorted((ATR / run).glob("*.jsonl")):
        vol, p = f.stem.split("_p")
        rows = [json.loads(ln) for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]
        HEADERS[(vol, int(p))] = " / ".join(r.get("text", "") for r in rows if r.get("type") in ("pageheader", "heading"))
        if vol != title_vol:
            title, title_vol = "", vol
        for r in rows:
            if r.get("type") == "heading":
                title = (r.get("text") or "").replace("ſ", "s").strip().rstrip(".:").strip()
            r["_title"] = title
        rows = [{k: (v.replace("ſ", "s").strip() if isinstance(v, str) else v) for k, v in r.items()} for r in rows
                if r.get("type") in ("entry", "row")]
        pages.append((vol, int(p), [r for r in rows if not fragment(r)]))
    return pages


def fragment(r: dict) -> bool:
    """Randstreifen der Nachbarseite («1 C», «2 s»): keine Namensfelder, Resttext höchstens 3 Zeichen."""
    if any(r.get(k) for k in ("surname", "forename", "occupation", "origin", "new_no", "old_no", "building")):
        return False
    return len(body(r).strip("*† .")) <= 3


def body(r: dict) -> str:
    """Eintragstext ohne vorangestellte Hausnummer(n) und Marken."""
    t = (r.get("text") or "").strip()
    return LEAD_NO.sub("", t).strip() or t


CHANGES = re.compile(r"Veränder|Berichtig|Aenderung|Änderung", re.I)


def section_of(entries: list[dict]) -> str:
    if not entries:
        return "leer"
    texts = [(r.get("text") or "").strip() for r in entries]
    if sum(len(t) for t in texts) / len(texts) > 250:
        return "inserate"
    trail = sum(1 for t in texts if TRAIL_NO.search(t) and not re.match(r"^[*†]?\s*\d", t))
    if trail >= 0.6 * len(entries):
        return "register"
    with_no = sum(1 for r in entries if NUM.search(str(r.get("house_no") or "")))
    return "gebaeude" if with_no >= 0.5 * len(entries) else "sonst"


def text_of(r: dict) -> str:
    if r.get("text"):
        return r["text"].strip()
    parts = [r.get("surname", ""), r.get("forename", ""), r.get("civil_status", ""), r.get("occupation", "")]
    t = ", ".join(p for p in parts if p)
    if r.get("origin"):
        t += f", von {r['origin']}"
    return t + "."


def numbers(h: str) -> list[int]:
    ns = [int(x) for x in NUM.findall(h or "")]
    if len(ns) == 2 and re.search(r"[–-]", h or "") and 0 < ns[1] - ns[0] < 30:
        return list(range(ns[0], ns[1] + 1))
    return ns


RELATION = re.compile(r"\b(Vater|Sohn|Söhne|Tochter|Töchter|jgr\.|jünger|ält\.|älter)\b")
BRACKET_LOC = re.compile(r"\(([^()]{2,40}?)\.?\)\.?\s*$")
TEXT_NO = re.compile(r"^\s*[*†]?\s*(\d+\s?[a-z]?)\s*[.,]")


# Gemini zieht manchmal die eingerückten Bewohnerzeilen in die Zeile des Eigentümers («351 Aargauische Kreditanstalt.
# Hochstraßer, Arnold, Bankdirektor, von Egg.») und füllt die Felder nur für den ersten. Getrennt wird bei «. » vor
# «Name, …» (auch «Name geb. Name, …»), wenn das Wort davor mindestens 4 Buchstaben hat («von Suhr. Gysi, …») und
# weder ein abgekürzter Vorname («Gottl. Friedrich, …») noch eine andere Abkürzung («Großh. Baden, …») ist;
# «Derselbe. Scheune.» und Gebäudearten bleiben am Eintrag.
PERSON_SPLIT = re.compile(r"(?:(?<=[A-Za-zäöüßÄÖÜ]{4})|(?<=\)))\.\s+"
                          r"(?=[A-ZÄÖÜ][\wäöüßÄÖÜ'=-]*(?:\s+geb\.\s+[\wäöüßÄÖÜ'=-]+)?,\s)")
NOT_PERSON = re.compile(r"^(Derselbe|Dieselbe|Dieselben|Desselben|Derselben|Dasselbe|Gleicher|Holz\w*|Scheune|Wasch\w*"
                        r"|Remise|Schopf|Wohn\w*|Stall|Werk\w*|Sommer\w*|Garten\w*|Reb\w*|Magazin\w*)\b"
                        r"|^(Wittwe|Wwe\.?),"                      # «… Wittwe, Tuchhandlung.»
                        # Gebäude und Betriebe statt Personen: «Gießerei, Scheune, Gartenhaus», «Stallung, Reitbahn»
                        r"|^[\wäöüßÄÖÜ-]*(gebäude|haus|hütte|stall|stallung|scheune|schopf|werk|werkstätte|fabrik"
                        r"|gießerei|giesserei|mühle|säge|bureau|büreau|kessel|halle|schmiede|remise|magazin|häuschen"
                        r"|reibe)[,.\s]",
                        re.I)
FORENAMES: set[str] = set()   # aus den Vornamen-Feldern der Lesung, mit Punkt («Gottl.», «Friedr.»)
FORENAME_WORDS: set[str] = set()   # alle Vornamen-Wörter der Lesung («Arnold», «Gottl.»)
CIVIL = re.compile(r"Wittwe|Wwe\.?|Ehefrau|ledig|Jgfr\.?|Jungfer", re.I)
INITIALS = re.compile(r"^(?:[A-ZÄÖÜ]\.\s*)+$")
# Gebäudeart als zweites Glied: «Färberei, Scheune, …», «Kegelbahn, Brauereigebäude», «Laboratorium, dto., …»
BUILDING_PART = re.compile(r"^(dto\.?|do\.|[\wäöüßÄÖÜ-]*(gebäude|haus|hütte|stall|stallung|stallungen|scheune|schopf|werk"
                           r"|werkstätte|fabrik|mühle|remise|magazin|häuschen|keller|walke|bahn))\b", re.I)
ABBREV = {"Großh.", "Grßh.", "Grh.", "Gr.", "Kant.", "Kt.", "Regt.", "Negt.", "Kaufm.", "Frl.", "Wwe.", "sel.", "geb.",
          "Med.", "Dr.", "Prof.", "jgr.", "ält.", "St.", "Bez.", "Amtsbez."}


def split_persons(text: str) -> list[str]:
    """Eintragstext → [Text der ersten Person (mit Nummer), weitere Personen …]."""
    out = []
    pos = 0
    for m in PERSON_SPLIT.finditer(text):
        before = text[pos:m.start()].split()
        rest = text[m.end():]
        word = before[-1].strip("(") + "." if before else ""
        second = rest.split(",")[1].strip() if rest.count(",") >= 1 else ""
        short_lower = word[:1].islower() and len(word) <= 6   # «chem. Produkte», «kath. Pfarrer»: Abkürzung
        if word in FORENAMES or word in ABBREV or short_lower or NOT_PERSON.match(rest) or BUILDING_PART.match(second):
            continue
        out.append(text[pos:m.start()] + ".")
        pos = m.end()
    out.append(text[pos:])
    return [t.strip() for t in out if t.strip()]


def person_fields(seg: str, r: dict) -> dict:
    """«Hochstraßer, Arnold, Bankdirektor, von Egg.» → Felder wie die der Lesung."""
    parts = [p.strip() for p in seg.rstrip(". ").split(",") if p.strip()]
    head = parts.pop(0) if parts else ""
    maiden = ""
    m = re.match(r"^(.*?)\s+geb\.\s+(.+)$", head)
    if m:
        head, maiden = m.group(1).strip(), m.group(2).strip()
    sur, _, alliance = re.split(r"[-=]", head, maxsplit=1)[0], None, ""
    if re.search(r"[-=]", head):
        alliance = re.split(r"[-=]", head, maxsplit=1)[1].strip()
    forename = civil = origin = ""
    occ = []
    for i, p in enumerate(parts):
        first = p.split()[0] if p.split() else ""
        if re.match(r"^(von|v\.)\s*", p) and not origin:
            origin = re.sub(r"^(von|v\.)\s*", "", p).strip()
        elif RELATION.fullmatch(p):
            continue   # «Sohn»: setzt resident() als relation
        elif CIVIL.search(p) and not civil:
            civil = p
        elif i == 0 and (first in FORENAME_WORDS or INITIALS.match(p)):
            forename = p
        else:
            occ.append(p)
    return {"type": "entry", "text": seg, "house_no": "", "marker": "", "surname": sur.strip(),
            "alliance_name": alliance, "forename": forename, "title": "",
            "civil_status": civil,   # «geb. …» liest resident() aus dem Text
            "occupation": ", ".join(occ), "origin": origin, "heading": r.get("heading", "")}


def entry_kind(r: dict) -> str:
    """«institution», «firma» oder «person» für eine Bewohnerzeile der frühen Bände."""
    t = text_of(r)
    head = (r.get("surname") or "").strip() or re.split(r"[.,]", t)[0].strip()
    kind = _parse.body_kind(head)
    if kind == "institution" and re.match(r"B[üu]reaux? von ", t):
        return "firma"  # «Büreau von Largin, Fröhlich u. Schmuziger.»: Geschäft von Personen
    if kind:
        return kind
    if OWNER_INST.search(t) and not (r.get("forename") or "").strip():
        return "institution"
    fore = (r.get("forename") or "").strip()
    if fore and not fore.startswith("Gebr"):
        return "person"  # «Hemmeler-Hasler, Aug., Firma Hemmeler u. Cie., …»: Person mit ihrer Firma
    return "firma" if FIRM.search(t) else "person"


def resident(r: dict, vol: str, page: int, idx: int, b: dict, section: str, street: str = "", sub: str = "") -> dict:
    rec = {k: "" for k in R_FIELDS}
    occ = (r.get("occupation") or "").strip()
    sur = (r.get("surname") or "").strip()
    origin = (r.get("origin") or "").strip()
    residual = []
    if DITTO.match(sur) and occ:  # «Derselbe. Scheune.»: Gebäudeart, kein Beruf
        residual.append(f"Gebäude: {occ}")
        occ = ""
    t = text_of(r)
    if origin and re.search(r"\bin\s+" + re.escape(origin), t) and not re.search(
            r"\b(von|v\.|aus)\s*" + re.escape(origin), t):
        residual.append(f"wohnt in {origin}")  # «in Küttigen» ist der Wohnort, kein Heimatort
        origin = ""
    rec.update({
        "building_id": b["building_id"], "building_no": b["building_no"],
        "entry_id": f"{vol}-{section}-{page:03d}-E{idx:03d}{sub}", "volume": vol, "page": str(page), "section": section,
        "line_from": str(idx), "line_to": str(idx),
        "entry_type": entry_kind(r),
        "surname": (r.get("surname") or "").strip(), "alliance_name": (r.get("alliance_name") or "").strip(),
        "forename": (r.get("forename") or "").strip(), "title": (r.get("title") or "").strip(),
        "civil_status": (r.get("civil_status") or "").strip(), "occupation_raw": occ,
        "origin_raw": origin, "street_raw": street or b["street_raw"], "residual": "; ".join(residual),
        "heading": (r.get("heading") or "").strip(), "parse_method": "llm", "parse_confidence": "medium",
        "text": text_of(r)})
    rel = RELATION.search(t)
    if rel:  # «Vater», «Sohn», «jgr.»: Gemini lässt das in den Feldern weg, ohne wären Vater und Sohn gleich
        rec["relation"] = rel.group(1)
    if not rec["surname"]:  # Einrichtung als Eigentümer: «Die Stadt Aarau. Pfarrhaus.»
        rec["surname"] = re.split(r"[.,]", body({"text": t}))[0].strip()
        rec["entry_type"] = entry_kind({"surname": rec["surname"], "text": t}) if rec["entry_type"] == "person" else rec["entry_type"]
        if rec["entry_type"] == "person":
            rec["entry_type"] = "firma"
    m = re.search(r"geb\.\s*([^,]+)", rec["civil_status"] + ", " + rec["text"])
    if m:
        rec["maiden_name"] = m.group(1).strip(" .")
    return rec


def buildings(pages, vol_filter=None):
    bld, res, reg, sections, nach = [], [], [], {}, []
    last = {}  # Band → letztes Gebäude (für Fortsetzungszeilen)
    street_of = {}  # Band → zuletzt gesehene Strassenüberschrift (gilt über Seitengrenzen weiter)
    loc_of = {}     # Band → letzte Ortsangabe in Klammern (für «(dto.)»)
    top = {}   # Band → höchste Hausnummer des Hauptverzeichnisses
    for vol, page, entries in pages:
        sec = section_of(entries)
        if sec == "gebaeude":
            ns = sorted(n for r in entries for n in numbers(str(r.get("house_no") or ""))[:1])
            first = ns[len(ns) // 2] if ns else None  # Median: eine verlesene erste Nummer («73» statt 273) kippt nichts
            MED[(vol, page)] = first
            if CHANGES.search(HEADERS.get((vol, page), "")) and not any(
                    r.get("heading") and not CHANGES.search(r["heading"]) for r in entries):
                sec = "nachtrag"  # ganze Seite unter «Nachtrag & Berichtigungen»
            elif first is not None and first < top.get(vol, 0) - 50:
                sec = "nachtrag"  # Neubeginn der Nummern: Veränderungen/Nachträge am Bandende
        sections[(vol, page)] = sec
        if sec == "nachtrag" or sec == "gebaeude":
            keep = []
            for i, r in enumerate(entries, 1):
                if sec == "nachtrag" or CHANGES.search(r.get("heading") or ""):
                    nach.append({"entry_id": f"{vol}-nachtrag-{page:03d}-E{i:03d}", "volume": vol, "page": str(page),
                                 "line": str(i), "surname": r.get("surname", ""), "forename": r.get("forename", ""),
                                 "civil_status": r.get("civil_status", ""), "occupation_raw": r.get("occupation", ""),
                                 "building_no": str(r.get("house_no") or ""), "text": text_of(r)})
                else:
                    keep.append(r)
            if sec == "nachtrag":
                continue
            entries = keep
            if first is not None:  # laufender Stand = Median der Seiten (Ausreisser wie 1118 mitten in 1881 zählen nicht)
                top[vol] = max(top.get(vol, 0), first)
        if sec == "register":
            for i, r in enumerate(entries, 1):
                t = text_of(r)
                no = (r.get("house_no") or "") or (TRAIL_NO.search(t).group(0).strip(" .") if TRAIL_NO.search(t) else "")
                reg.append({"entry_id": f"{vol}-register-{page:03d}-E{i:03d}", "volume": vol, "page": str(page),
                            "line": str(i), "surname": r.get("surname", ""), "forename": r.get("forename", ""),
                            "civil_status": r.get("civil_status", ""), "occupation_raw": r.get("occupation", ""),
                            "building_no": no, "text": t})
            continue
        if sec != "gebaeude":
            continue
        cur = None
        # Gemini hat die Personen schon auf eigene Zeilen verteilt, aber jeder den ganzen Text gegeben (1867 Nr. 450):
        # solche Texte nicht noch einmal teilen
        repeated = {t for t, n in Counter((e.get("text") or "") for e in entries).items() if n > 1}
        for i, r in enumerate(entries, 1):
            full_text = r.get("text") or ""
            segs = split_persons(full_text) if full_text not in repeated else [full_text]
            extra = []
            if len(segs) > 1:
                # Doppellesung: die letzte abgetrennte Person ist die nächste nummerierte Zeile («337 … Weber, Jb.,
                # Dachdeck, von Menziken.» und «338 Weber, Jb., Dachdeck, von Menziken.», 1877 Bild 28)
                nxt = body(entries[i]) if i < len(entries) and entries[i].get("house_no") else ""
                if nxt and segs[-1].rstrip(". ") == nxt.rstrip(". "):
                    segs = segs[:-1]
                extra = [person_fields(sg, r) for sg in segs[1:]]
                r = dict(r, text=segs[0])
            h = str(r.get("house_no") or "").strip()
            mt = TEXT_NO.match(r.get("text") or "")
            if mt and len(numbers(h)) > 1 and numbers(mt.group(1))[0] in numbers(h):
                h = mt.group(1).replace(" ", "")  # Text nennt die einzelne Nummer, house_no eine zu weite Klammer
            head = (r.get("heading") or "").strip().rstrip(".:")
            if head and not CHANGES.search(head):
                street_of[vol] = head
            street = street_of.get(vol, "")
            mb = BRACKET_LOC.search(full_text)   # Ortsangabe am Zeilenende gilt für das ganze Haus
            if mb and not re.match(r"^\d", mb.group(1)):  # Ort in Klammern: «(Igelweid)», «(dto.)»
                loc = mb.group(1).strip()
                loc = loc_of.get(vol, "") if loc.lower().startswith(("dto", "do.", "detto")) else loc
                loc_of[vol] = loc or loc_of.get(vol, "")
                street = loc or street
            if not h:
                cur = cur or last.get(vol)
                if cur is None:
                    continue
            elif cur is None or h != cur["building_no"] or cur["volume"] != vol:
                owner = text_of(r)
                sur = (r.get("surname") or "").strip()
                cur = {k: "" for k in B_FIELDS}
                cur.update({"building_id": f"{vol}-B-{len([b for b in bld if b['volume'] == vol]) + 1}",
                            "volume": vol, "page": str(page), "line": str(i), "building_no": h,
                            "building_nos": ",".join(map(str, numbers(h))) or h,
                            "marker": (r.get("marker") or "").strip(), "street_raw": street,
                            "owner_text": body({"text": owner}), "owner_surname": sur,
                            "owner_same_as_prev": "1" if DITTO.match(sur) else "",
                            "owner_entry": json.dumps({k: r.get(k) for k in ("surname", "alliance_name", "forename",
                                                                            "civil_status", "occupation", "origin")
                                                       if r.get(k)}, ensure_ascii=False),
                            "parse_confidence": "medium"})
                med, ns = MED.get((vol, page)), numbers(h)
                if med and ns and ns[0] < med - 100:
                    cur["note"] = f"Nummer unplausibel (Seitenmedian {med})"
                if DITTO.match(sur):
                    cur["building_type"] = (r.get("occupation") or r.get("forename") or "").strip()
                bld.append(cur)
                last[vol] = cur
            if not DITTO.match((r.get("surname") or "").strip()):  # «Derselbe. Scheune.»: nur Gebäude, keine Person
                res.append(resident(r, vol, page, i, cur, "gebaeude", street))
            for k, x in enumerate(extra):
                res.append(resident(x, vol, page, i, cur, "gebaeude", street, sub="bcdefghijklmnopqrstuvwxyz"[k]))
    return bld, res, reg, sections, nach


def merge_brackets(bld: list[dict], res: list[dict]) -> int:
    """Je Nummer ausgeschriebene Klammer-Einträge zu einem Gebäude zusammenziehen."""
    by_id = {}
    for r in res:
        by_id.setdefault(r["building_id"], []).append(r)
    keep, merged = [], 0
    for b in bld:
        p = keep[-1] if keep else None
        same = (p and p["volume"] == b["volume"] and p["owner_text"] == b["owner_text"]
                and not DITTO.match(b["owner_text"].strip("*† .").lower())   # «Dieselbe.» allein: kein gleicher Eigentümer
                and len(by_id.get(b["building_id"], [])) == 1 and len(by_id.get(p["building_id"], [])) == 1)
        if same:
            pn, bn = numbers(p["building_nos"]), numbers(b["building_nos"])
            same = bool(pn and bn and bn[0] == pn[-1] + 1)
        if same:
            p["building_nos"] = ",".join(map(str, numbers(p["building_nos"]) + numbers(b["building_nos"])))
            p["building_no"] = f"{numbers(p['building_nos'])[0]}–{numbers(p['building_nos'])[-1]}"
            p["note"] = "Klammer zusammengeführt"
            for r in by_id.get(b["building_id"], []):
                r["_drop"] = True
            for r in by_id.get(p["building_id"], []):
                r["building_no"] = p["building_no"]
            merged += 1
            continue
        keep.append(b)
    bld[:] = keep
    res[:] = [r for r in res if not r.get("_drop")]
    return merged


NOT_TABLE = re.compile(r"Verzeichnis der Strassen|Verlag|zu beziehen", re.I)


def hausnumerierung(run: str) -> tuple[list[dict], dict]:
    rows, sections = [], {}
    prev = {}
    for vol, page, entries in load(run):
        if NOT_TABLE.search(HEADERS.get((vol, page), "")):
            sections[(vol, page)] = "sonst"  # Strassenverzeichnis, Verlagsanzeige
            continue
        sections[(vol, page)] = "gebaeude" if entries else "leer"
        for i, r in enumerate(entries, 1):
            if re.search(r"Haus-?Nr|Alte Nr", r.get("text") or "") and not r.get("surname"):
                continue  # Spaltenkopf
            sur = (r.get("surname") or "").strip()
            rec = {"row_id": f"{vol}-hn-{page:03d}-E{i:03d}", "volume": vol, "page": str(page), "line": str(i),
                   "new_no": str(r.get("new_no") or "").strip(), "surname": sur,
                   "alliance_name": (r.get("alliance_name") or "").strip(),
                   "forename": (r.get("forename") or "").strip(), "civil_status": (r.get("civil_status") or "").strip(),
                   "occupation_raw": (r.get("occupation") or "").strip(),
                   "building_type": (r.get("building") or "").strip(), "old_no": str(r.get("old_no") or "").strip(),
                   "heading": (r.get("heading") or r.get("_title") or "").strip(), "parse_confidence": "medium",
                   "text": (r.get("text") or "").strip()}
            rows.append(rec)
            prev = rec
    return rows, sections


def write(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"{path}: {len(rows)} Zeilen")


def update_pages(sections: dict) -> None:
    p = CSV_DIR / "01_pages.csv"
    with p.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        fields, rows = rd.fieldnames, list(rd)
    n = 0
    for r in rows:
        s = sections.get((r["volume"], int(r["page"])))
        if s and not r["section"]:
            r["section"] = s
            r["typeface"] = r["typeface"] or ("antiqua" if r["volume"] == "1900" else "fraktur")
            n += 1
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{p}: {n} Abschnitte ergänzt")


DASELBST = re.compile(r"^(daselbst|das\.?|dto\.?|dito)$", re.I)


def resolve_daselbst(res: list[dict]) -> int:
    """«Faller, Eustachius, von daselbst»: Heimatort wie in der Zeile davor (Issue #7). Die Vorzeile nennt fast
    immer dieselbe Familie («Faller … von Reitenbuch»); am 11.12.2026 an Ryniker/Habsburg, Welti/Zurzach,
    Gantner/Grabs geprüft. Ketten («daselbst» nach «daselbst») folgen der letzten echten Angabe."""
    n, last, last_vol = 0, "", ""
    for r in res:
        if r["volume"] != last_vol:
            last, last_vol = "", r["volume"]
        o = r["origin_raw"].strip()
        if o and DASELBST.match(o):
            if last:
                r["origin_raw"] = last
                r["residual"] = "; ".join(x for x in (r["residual"], f"Heimatort «{o}» aus der Vorzeile") if x)
                n += 1
            continue
        if o:
            last = o
    return n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", default="gemini-frueh-v1")
    ap.add_argument("--run-1900", default="qwen-1900hn-v1")
    a = ap.parse_args()
    pages = load(a.run)
    words = [t for _, _, es in pages for e in es for t in (e.get("forename") or "").replace(",", " ").split()]
    FORENAME_WORDS.update(t for t in words if t[:1].isupper())
    FORENAMES.update(t for t in FORENAME_WORDS if t.endswith("."))
    bld, res, reg, sections, nach = buildings(pages)
    merged = merge_brackets(bld, res)
    print(f"Klammern zusammengeführt: {merged}")
    print(f"«daselbst» aus der Vorzeile: {resolve_daselbst(res)}")
    write(CSV_DIR / "05_buildings_frueh.csv", B_FIELDS, bld)
    write(CSV_DIR / "05_residents_frueh.csv", R_FIELDS, res)
    write(CSV_DIR / "05_register_frueh.csv", REG_FIELDS, reg)
    write(CSV_DIR / "05_nachtraege_frueh.csv", REG_FIELDS, nach)
    hn, sec_hn = hausnumerierung(a.run_1900)
    write(CSV_DIR / "05_hausnumerierung_1900.csv", HN_FIELDS, hn)
    update_pages({**sections, **sec_hn})


if __name__ == "__main__":
    main()
