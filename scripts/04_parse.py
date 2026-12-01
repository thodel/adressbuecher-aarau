"""04_parse.py — Einträge des Einwohnerverzeichnisses aus Seitentext parsen (Stufe 3+4).

Erster regelbasierter Parser für die Eintragsgrammatik der Bände 1884–1899:

    [*] (Name[-Allianz] | — [-Allianz] | — geb. Name | Name geb. Name), Vorname[n],
        [Status], [Beruf …], [von|v. Heimatort [(Kanton)]], Strasse Nummer[; Rolle Strasse Nummer].

Eingabe ist ein Seitentext im GT-Format (eine gedruckte Zeile je Zeile, Fortsetzungen
mit zwei Leerzeichen eingerückt, `[spalte 2]` zwischen Spalten). Zeilen werden zu
Einträgen zusammengesetzt, der Familienname bei «—» aus dem vorangehenden Eintrag
geerbt, dann die Felder getrennt. Was nicht zuzuordnen ist, landet in `residual`,
und `parse_confidence` sagt, wie sauber die Zeile aufging.

    python scripts/04_parse.py --text data/gt/1884_p022.txt --volume 1884 --page 22
    python scripts/04_parse.py --run aarau-probe-gemini-v1 --reader gemini-3.8-flash --section einwohner

Schreibt data/csv/04_entries.csv (oder --out), eine Zeile je Adresse eines Eintrags.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

CSV_DIR = Path("data/csv")
FIELDS = ["entry_id", "volume", "page", "section", "line_from", "line_to", "entry_type", "citizen_flag",
          "dash_prefix", "surname", "surname_inherited", "alliance_name", "maiden_name",
          "forename", "title", "civil_status", "relation", "occupation_raw", "origin_raw",
          "origin_canton", "address_seq", "address_role", "street_raw", "building_no",
          "phone_flag", "heading", "parse_method", "parse_confidence", "residual", "text"]

STATUS = {"Sohn", "Tochter", "Wittwe", "Witwe", "Wwe.", "Wwe", "Frau", "Fräulein", "Frl.",
          "Part.", "Partik.", "Privatin", "Privatier", "Rentier", "Rentierin", "Rentner"}
RELATION = {"Sohn", "Tochter"}
BUSINESS_HEAD = re.compile(r"(haus|verein|halle|werk|fabrik|anstalt|gesellschaft|loge|bad)$", re.I)
NAME_PARTICLES = {"von", "de", "da", "di", "van", "del", "della", "la", "le"}
TITLES = {"Dr.", "Dr. med.", "Dr. phil.", "Dr. jur.", "Prof.", "Regt.", "Pfr."}
ADDR_RE = re.compile(r"^(?P<street>.+?)(?:\s+|(?<=\.))(?P<no>\d+\s?[a-z]?\.?(?:\s?[a-z]\.?)?)\.?$")
ROLE_RE = re.compile(r"^(Wohnung|Werkstätte|Geschäft|Magazin|Bureau|Laden|Comptoir|Atelier)\b\s*[:,]?\s*", re.I)
# 1888/1892: Heimatort ohne Komma hinter dem Beruf («Taglöhner von Seon»). Gieriges «occ»,
# damit bei «Handlung von Marmorsteinen von Sagliano» das letzte «von» gilt.
OCC_ORIGIN_RE = re.compile(r"^(?P<occ>.+)\s+(?:von|v\.)\s+(?P<place>[A-ZÄÖÜ][^()]*?(?:\s*\([^)]+\))?)\.?$")
# «Fabrikation von Reißzeugen», «Nachfolger von …»: «von» gehört zur Sache, nicht zur Herkunft
OCC_NOT_ORIGIN = re.compile(r"(ation|ung|handel|Nachfolger|Niederlage|Depot|Agentur|Vertretung|Verkauf|Lager|Fabrik|Verlag|Druck|Export|Import|:)$")
ORIGIN_RE = re.compile(r"^(?:von|v\.)\s+(?P<place>.+?)(?:\s*\((?P<canton>[^)]+)\))?$")
RUNNING_HEAD = re.compile(r"^\d+\s*$|^(\d+\s+(—\s+)?)?[A-ZÄÖÜ][\w-]+\.?\s+—\s+[A-ZÄÖÜ][\w-]+\.?(\s+\d+)?$"
                          r"|^(\d+\s+)?(Alphabetisches Verzeichnis|Geschäfts- und Gewerbetreibende|Verzeichnis der Gebäude[^,]*)\.?(\s+\d+)?$|^—\s*\d+\s*—$"
                          r"|^[-–—]{1,2}\s*\d+\s*[-–—]{1,2}$")       # Seitenzahl «- 120 -», «-- 201 --», «– 135 –»
FIRM_RE = re.compile(r"&\s*(Cie|Co|Comp|Sohn|Söhne)\b|\bCie\.|\bGebr(üder|\.)|\bSöhne\b|^\S*fabrik\.|\bAktiengesellschaft\b|\bA\.-G\.", re.I)
# Institutionen und Geschäfte im Namensfeld («Kredit-Anstalt, Aargauische», «Lehrerinnen-Seminar», «Kreiskommando»,
# «Eisen- und Quincailleriehandlung»): ein Wort des Kopfes endet auf eines dieser Wörter. «hof», «heim», «haus» fehlen
# mit Absicht (Imhof, Guggenheim, Korkhaus); steht danach ein bekannter Vorname, bleibt es eine Person.
INST_WORD = re.compile(r"(anstalt|anstalten|seminar|verein|gesellschaft|kasse|bank|schule|amt|kommission|bureau|büreau"
                       r"|direktion|verwaltung|spital|institut|genossenschaft|kanzlei|expedition|station|zentrale|union"
                       r"|klub|club|stelle|kammer|komitee|comité|inspektorat|kommando|zeitung|blatt|asyl|kirche|gemeinde"
                       r"|kollegium|bibliothek|museum|archiv|gericht|polizei|verband|korps|corps|gebäude|kaserne|zeughaus)\.?$", re.I)
BUSINESS_WORD = re.compile(r"(handlung|fabrik|fabrikation|werk|werke|druckerei|lager|depot|agentur|magazin|geschäft"
                           r"|brauerei|halle)\.?$", re.I)


# «— — Fabrikgebäude», «Filiale», «Restaurant zum Bahnhof», «& Cie.», «Schuhmacher»: Beschreibung statt Vorname
DESCRIPTION_RE = re.compile(r"^[&„\"“”]|haus\b|gebäude|fabrik|lokal|stätte|statt\b|magazin|filiale|bureau|druckerei"
                            r"|restaurant|restr\b|halle|gasthof|hotel|chalet|lager|depot", re.I)
OCC_WORD = re.compile(r"(macher|meister|händler|schneider|istin|eur|euse|erin)$", re.I)


def is_description(head: str) -> bool:
    """Steht in einer «— —»-Folgezeile statt eines Vornamens eine Beschreibung?"""
    return bool(DESCRIPTION_RE.search(head) or body_kind(head) or OCC_WORD.search(head.rstrip(". ")))


def body_kind(head: str) -> str:
    """«institution», «firma» oder "" für den Namenskopf eines Eintrags."""
    words = [w for w in re.split(r"[\s-]+", head) if len(w) > 2]
    if re.search(r"&|\bA\.?\s?-?G\b", head) and (any(INST_WORD.search(w) for w in words)
                                                  or any(BUSINESS_WORD.search(w) for w in words)):
        return "firma"                              # «Conradin Zschokke A. G. Technisches Bureau»
    if any(INST_WORD.search(w) for w in words):
        return "institution"
    if any(BUSINESS_WORD.search(w) for w in words):
        return "firma"
    return ""


IDEM_RE = re.compile(r"\b(id\.|idem|dito|do\.)\s*", re.I)


def prenormalise(text: str) -> str:
    """Gemini-Rohtext → GT-Konventionen: ⸗/= → -, Tabs → Leerzeichen, * an den Anfang."""
    t = text.replace("ſ", "s").replace("⸗", "-").replace("­", "")
    # «-- Emma», «–  -Walther», «*- -Rüegg & Cie.»: Gedankenstrich als Doppel- oder Halbgeviertstrich gelesen
    # (nicht «– 135 –», die Seitenzahl)
    t = re.sub(r"^([ \t]*\*?[ \t]*)(?:--|–)(?=[ \t]+[^\d\s])", r"\1—", t, flags=re.M)
    t = re.sub(r"^([ \t]*\*?[ \t]*)-(?=[ \t]+[-=A-ZÄÖÜa-zäöü])", r"\1—", t, flags=re.M)   # «- Wilhelm, …»
    # «*-Säuberli, Emil, …» (1913): Gedankenstrich verloren, «-Name» ist der Allianzname zum Familiennamen darüber
    # (nicht nach einer Zeile, die mit Trennstrich endet: «Lehrerinnen- | -Seminar.»)
    t = re.sub(r"(?<!-\n)^([ \t]*\*?)-(?=[A-ZÄÖÜ])", r"\1— -", t, flags=re.M)
    t = re.sub(r"(?<=[\s—])=(?=\S)", "-", t)
    t = re.sub(r"(?<=[A-Za-zäöüÄÖÜß])=(?=[A-Za-zäöüÄÖÜß])", "-", t)   # Stigeler=Schaub
    t = re.sub(r"(?<=[a-zäöüß]) = (?=[A-ZÄÖÜ])", "-", t)               # «Haberstich = Scheuermann» (1884)
    t = re.sub(r"^(\s*)\*\s*", r"\1*", t, flags=re.M)
    t = re.sub(r"^\*\t", "*", t, flags=re.M)
    t = re.sub(r"\t+", "  ", t)
    t = re.sub(r"—?\s*(->|⇒|☞|☎|→)\s*—?", " [tel] ", t)          # Telefonzeichen als Pfeil/Hand (1896)
    t = re.sub(r"—\[tel\]—", "[tel]", t)
    t = re.sub(r"[ ]{2,}\[tel\]", " [tel]", t)
    return t


ENTRY_START = re.compile(r"^(\*|—|--|-\s|\[handschriftlich)|^\*?\s*[A-ZÄÖÜ][\w'.-]+(\s+(geb\.|von|de|&|u\.|und)\s+[\w'.-]+)?\s*,"
                         r"|^\*?\s*(?:[A-ZÄÖÜ][\w'.]*-)?(?:[Vv]on|[Dd]e|[Dd]a|[Dd]i|[Vv]an|[Dd]el)(?:\s+der)?\s+[A-ZÄÖÜ][\w'.-]+\s*,")
# «Helm-von Arx, …», «Von der Crone, …», «Agnoli-Da Col, …»: Name mit Partikel
# Vorzeile bricht mitten im Satz ab: «Direktor der aarg.», «Weißwaaren- und», «Kaufmann,», «Pfarrer der reformirten»
OPEN_END = re.compile(r"(,|-|\b(und|u\.|der|des|dem|zur|zum|am|für)|\b(der|des|d\.)\s+\S+\.|\b[a-zäöü][\w-]*\.|&\s*Cie\.|[^\s.)\]])\s*$")
# Legende am Anfang der Verzeichnisse: «* = Im Handelsregister eingetragen.», «[tel] = Telephon.» — Kopfnote, kein
# Eintrag, und nichts wird an sie angehängt (sonst fressen sie die Rubriken «Advokaten.», «Ärzte.»)
# Zeile, die ENTRY_START nicht erkennt, aber für sich ein ganzer Eintrag ist: Grossbuchstabe oder Stern am Anfang,
# ein Komma vor jedem Doppelpunkt, Hausnummer am Schluss. «Helm-von Arx, Elise, …», «Von Steiger, William, …»,
# «De Marco-Jörg, …», «Frymann Gottfried, Part., Hammer 188.», «Aargauische Bank, [tel] Bahnhofstraße 511.»
# Nicht: «Präsident: Rud. Hegnauer, Hammer 194.» (gehört zur Körperschaft darüber).
STANDALONE_START = re.compile(r"^\*?[A-ZÄÖÜ][^:,]*,")
LEGEND_RE = re.compile(r"^\*?\s*=\s|^\[tel\]\s*=|\[tel\]\s*=\s*Tele(ph|f)on")
# Funktion einer Person im Berufsregister, auf eigener Zeile unter Name und Adresse (Agenturen 1884: «Dolder,
# Johann, Graben 219. | Hauptagentur der „Helvetia“ … | Gallen.»): weder Eintrag noch Rubrik, sondern Notiz zur
# Person darüber
FUNCTION_RE = re.compile(r"^(Haupt|General|Bezirks|Lokal|Unter)?[Aa]gent(ur|in)?\b|^(Vertreter|Inspecteur|Inspektor)\b")
COMPLETE_END = re.compile(r"\d+\s?[a-z]?\s*\.?\s*(\[tel\])?\s*(\([^)]*\)\.?)?\s*$")


def page_to_entries(text: str, section: str = "einwohner") -> list[tuple[int, int, str, str]]:
    """Zeilen → (line_from, line_to, Text, Art); Art ∈ «entry», «other».

    Der Einzug allein ist kein verlässliches Zeichen für eine Fortsetzung: die
    Seitenleser rücken auch Folgeeinträge («— …») und ganze Blöcke ein. Darum gilt:
    eine Zeile ist Fortsetzung, wenn der vorangehende Eintrag noch keine Adresse hat
    (nicht auf eine Nummer endet) oder wenn sie nicht wie ein Eintragsanfang aussieht
    (Stern, Gedankenstrich oder «Name,»). Zeilen, die weder Eintrag noch Fortsetzung
    sind (Titel, Kopfnoten, Rubriken), kommen als «other» zurück; das Berufsregister
    nimmt sie als Rubrik, das Einwohnerverzeichnis lässt sie weg. Im Berufsregister
    kommen Funktionszeilen unter einem vollständigen Eintrag («Hauptagentur der …»)
    samt ihren eingerückten Folgezeilen als «note» zurück."""
    entries: list[tuple[int, int, str, str]] = []
    for i, raw in enumerate(text.split("\n"), start=1):
        s = raw.strip()
        if not s or s == "[spalte 2]" or RUNNING_HEAD.match(s):
            continue
        if LEGEND_RE.search(s):
            entries.append((i, i, s, "other"))
            continue
        prev_entry = entries[-1] if entries and entries[-1][3] == "entry" else None
        starts = bool(ENTRY_START.match(s))
        complete = bool(prev_entry and COMPLETE_END.search(prev_entry[2]))
        if section == "berufe" and entries and entries[-1][3] == "note" and not starts \
                and (raw[:1] in " \t" or s[:1].islower()):
            lf, lt, t, k = entries[-1]         # Folgezeile einer Funktion: «  Gesellschaft der „Helvetia“ in St. | Gallen.»
            entries[-1] = (lf, i, (t[:-1] + s) if (t.endswith("-") and s[:1].islower()) else (t + " " + s), k)
            continue
        if section == "berufe" and FUNCTION_RE.match(s) and (complete or (entries and entries[-1][3] == "note")):
            entries.append((i, i, s, "note"))
            continue
        first = s.split(",")[0].strip()
        abbrev_start = first in STATUS or first.rstrip(".") + "." in STATUS or (first.endswith(".") and len(first) <= 8) \
            or first in ("Witwe", "Wittwe", "Sohn", "Tochter", "Part", "Wwe")
        if prev_entry and s[:1].islower():
            lf, lt, t, k = prev_entry          # Kleinbuchstabe am Zeilenanfang: immer Fortsetzung
            entries[-1] = (lf, i, (t[:-1] + s) if (t.endswith("-") and not t.endswith(" -")) else (t + " " + s), k)
            continue
        if prev_entry and not complete and (not starts or s.startswith("(") or abbrev_start):
            lf, lt, t, k = prev_entry
            t = (t[:-1] + s) if (t.endswith("-") and s[:1].islower()) else (t + " " + s)
            entries[-1] = (lf, i, t, k)
        elif (prev_entry and not complete and s[:1] not in "*—-[" and body_kind(first)
              and OPEN_END.search(prev_entry[2])):
            lf, lt, t, k = prev_entry          # «Pfau, Joh. Jakob, Direktor der aarg. | Kreditanstalt, Laurentenvorst. 1340.»
            entries[-1] = (lf, i, (t[:-1] + s) if (t.endswith("-") and not t.endswith(" -")) else (t + " " + s), k)
        elif prev_entry and complete and not starts and (raw.startswith("  ") or raw.startswith("\t")) and (s[:1].islower() or s.startswith("(")):
            lf, lt, t, k = prev_entry
            entries[-1] = (lf, i, t + " " + s, k)
        elif starts or (STANDALONE_START.match(s) and COMPLETE_END.search(s)):
            entries.append((i, i, s, "entry"))
        else:
            entries.append((i, i, s, "other"))
    return entries


def split_addresses(tail: str) -> list[tuple[str, str, str]]:
    """'Wohnung, Zollrain 181; Werkstätte Hammer 1295' → [(role, street, no), …]"""
    out = []
    for part in re.split(r";\s*", tail):
        part = part.strip().rstrip(".")
        role = ""
        m = ROLE_RE.match(part)
        if m:
            role = m.group(1).lower()
            part = part[m.end():].strip(" ,")
        m = ADDR_RE.match(part)
        if m:
            out.append((role, m.group("street").strip(" ,"), m.group("no").replace(" ", "").rstrip(".")))
        else:
            out.append((role, part, ""))
    return out


# Ab 1913 steht der Heimatort ohne «von» vor einem Punkt und die Adresse danach:
# «Custer-Roth, Emil, Fabrikant, Rheineck (St. Gallen). Westallee Neugut 1552.»
ORIGIN_DOT_FROM = 1913


_KNOWN_PLACES: set[str] | None = None
# Berufsendungen (ohne Gross-/Kleinschreibung): «Bureau», «Filiale», «Professor», «Kupferschmied»; dazu
# Beschreibungen mit «der/des/zum/zur/und» und solche, die mit «zum/zur/z.» beginnen («zum Schloßgarten»).
OCC_SUFFIX = re.compile(r"(er|erin|in|ist|istin|eur|euse|our|aktur|ant|ent|kt|zt|wart|wirt|te|ling|mann|är|ärin|or|schmied"
                        r"|polier|expedition|artikell?|waren|geschäft|handlung|bureau|filiale)$|\s(der|des|zum|zur|und|u\.)\s|^(zum|zur|z\.)\s",
                        re.I)


NOT_PLACES = {"Agent"}   # Gemeindename in Wikidata (Q70167), im Adressbuch immer der Beruf


def known_places() -> set[str]:
    """Heimatorte der Bände vor 1913 («von Küttigen»: dort sicher als Ort erkannt) und die Namen der heutigen
    und ehemaligen Schweizer Gemeinden (data/ext/ch_gemeinden.csv, scripts/07_gemeinden.py)."""
    global _KNOWN_PLACES
    if _KNOWN_PLACES is None:
        _KNOWN_PLACES = set()
        for name in ("04_entries_fraktur.csv", "04_entries_antiqua.csv", "05_residents_fraktur.csv", "05_residents_antiqua.csv"):
            p = CSV_DIR / name
            if p.exists():
                with p.open(encoding="utf-8") as fh:
                    _KNOWN_PLACES |= {r["origin_raw"] for r in csv.DictReader(fh) if r.get("origin_raw")}
        p = CSV_DIR.parent / "ext" / "ch_gemeinden.csv"
        if p.exists():
            with p.open(encoding="utf-8") as fh:
                _KNOWN_PLACES |= {r["name"] for r in csv.DictReader(fh)} - NOT_PLACES
    return _KNOWN_PLACES


def _is_known_place(name: str) -> bool:
    kp = known_places()
    name = name.strip().rstrip(".")
    return name in kp or name.replace("-", "") in kp or name.replace("-", "").capitalize() in kp


def looks_like_place(pre: str) -> bool:
    """Steht vor dem Punkt ein Heimatort oder ein Beruf? «Küttigen», «Bäriswil (Bern)», «U.-Kulm» gegen «Prokurist».
    Bekannte Orte gehen vor (auch «Estavayer», «Luzern und Schwyz»); sonst entscheidet die Berufsendung."""
    if "(" in pre or pre.endswith("stein") or _is_known_place(pre):
        return True
    parts = re.split(r"\s+(?:und|u\.)\s+", pre)
    if len(parts) > 1 and all(_is_known_place(x) for x in parts):
        return True
    return not (pre in STATUS or pre + "." in STATUS or pre in RELATION or pre.endswith(("Witwe", "Wwe"))
                or OCC_SUFFIX.search(pre))


def dot_parts(pre: str) -> list[str]:
    """«Dintikon. Spezereihandlung zum Kaffeebaum. Salzverkaufstelle» → drei Teile. Getrennt wird an «. » ausserhalb
    von Klammern hinter einem vollen Wort oder einer Klammer; Punkte hinter Kürzeln («St. Gallen», «Hint.») trennen nicht."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(pre):
        depth += ch in "(„«"                              # auch nicht in Anführungszeichen: «„Bayr. Bierhalle“»
        depth -= ch in ")“»"
        if ch == "." and depth == 0 and pre[i + 1:i + 2] == " ":
            head = pre[start:i].strip()
            if head.endswith(")") or len(re.split(r"[\s.]+", head)[-1]) > 4:
                parts.append(head)
                start = i + 1
    parts.append(pre[start:].strip())
    return [p for p in parts if p]


def split_origin_dot(seg: str, last: bool = False, strict: bool = False) -> tuple[str, str]:
    """«U.-Entfelden. Hint. Zelgli 1849» → («U.-Entfelden», «Hint. Zelgli 1849»). Getrennt wird am ersten
    Punkt mit Leerzeichen ausserhalb von Klammern, hinter dem eine Adresse mit Nummer steht; sonst ("", seg).
    `last`: am letzten solchen Punkt (Firmenzeilen ohne Komma: «Custer & Cie. Fabrikation … Champagner. Bahnhofstraße 626»)."""
    depth, hits = 0, []
    for i, ch in enumerate(seg):
        depth += ch == "("
        depth -= ch == ")"
        if ch == "." and depth == 0 and seg[i + 1:i + 2] == " ":
            pre, rest = seg[:i].strip(), seg[i + 1:].strip()
            if len(pre) >= 2 and not re.search(r"\d", pre) and ADDR_RE.match(rest.split(";")[0].strip().rstrip(".")):
                hits.append((pre, rest))
    if not hits:
        return "", seg
    if last:
        return hits[-1]
    # «St. Gallen. Westallee 5», «Ladentochter. Ober-Erlinsbach. Pelzgasse 106»: der letzte Punkt hinter einem
    # vollen Wort; Punkte hinter Kürzeln («St.», «Hint.») trennen nicht. Nur Kürzel: wie bisher der erste.
    full = [h for h in hits if len(re.split(r"[\s.]+", h[0].strip(". "))[-1]) > 4]
    if strict:                                       # nur hinter einem vollen Wort, nie an einem Kürzel; dahinter
        full = [h for h in full                      # beginnt eine Strasse («Bahnhofstr. 1020, …», «Nr. 5» nicht)
                if re.match(r"^\*?\s*[A-Za-zÄÖÜäöü]", h[1]) and not re.match(r"^Nr\b", h[1])]
        return full[-1] if full else ("", seg)
    return full[-1] if full else hits[0]


def parse_entry(text: str, prev_surname: str, prev: dict | None = None,
                forenames: set[str] | None = None, has_address: bool = True, origin_dot: bool = False,
                star_register: bool = False) -> dict:
    """`has_address=False` für Bewohnerzeilen des Gebäudeverzeichnisses: dort ist die
    Adresse das Gebäude, und das letzte Segment ist Beruf oder Heimatort. `origin_dot` für die Bände ab 1913
    (Heimatort vor dem Punkt, Adresse dahinter). `star_register`: «*» heisst «im Handelsregister eingetragen»
    (Legende 1913), nicht Bürger."""
    t = text.strip()
    rec = {k: "" for k in FIELDS}
    rec["text"] = text
    rec["parse_method"] = "rule"
    rec["entry_type"] = "firma" if FIRM_RE.search(t) else "person"
    notes = []
    # 1888: «id.» = wie im vorangehenden Eintrag (Heimatort, Adresse)
    idem_n = len(IDEM_RE.findall(t))
    if idem_n:
        t = IDEM_RE.sub("", t).strip().rstrip(",").strip()
        notes.append(f"id.×{idem_n} aus Vorzeile")
    hs = re.findall(r"\[handschriftlich:[^\]]*\]", t)
    if hs:
        notes.append("handschriftlich:" + "|".join(hs))
        t = re.sub(r"\s*\[handschriftlich:[^\]]*\]\s*", " ", t).strip()
    if "[tel]" in t:
        rec["phone_flag"] = "1"
        t = t.replace("[tel]", "").replace("  ", " ")
        t = re.sub(r"\s+([.,])", r"\1", t)                       # «Murgenthal [tel]. Spitalgäßli» → «Murgenthal.»
    if t.startswith("*"):
        if star_register:
            notes.append("handelsregister")
        else:
            rec["citizen_flag"] = "1"
        t = t[1:].strip()
    if t.startswith("—"):
        rec["dash_prefix"] = "1"
        rec["surname"] = prev_surname
        rec["surname_inherited"] = "1"
        t = t[1:].strip()
        if t.startswith("—"):                       # «— — Fabrikgebäude, Bureau»: weitere Zeile derselben Firma
            t = t[1:].strip()
            part = re.split(r"\.\s", t.split(",")[0].strip())[0]     # «Anna. Mercerie-…» → «Anna»
            if is_description(part):
                if prev and prev.get("entry_type") in ("firma", "institution"):
                    rec["entry_type"] = prev["entry_type"]
                notes.append("folgezeile ohne vorname")  # «Filiale», «Kosthaus», «Restaurant zum Bahnhof»
        if t.startswith("-"):                       # — -Graden, … (Allianzname zum geerbten Namen)
            head, _, t = t[1:].partition(",")
            rec["alliance_name"] = head.strip()
        elif t.startswith("geb."):                  # — geb. Hauenstein, Elisabeth, …
            head, _, t = t[4:].partition(",")
            rec["maiden_name"] = head.strip()
    else:
        if origin_dot and "," not in t:            # «Custer & Cie. Fabrikation … Champagner. Bahnhofstraße 626.»
            pre, addr = split_origin_dot(t, last=True)
            if pre:
                t = pre + ", " + addr
        head, _, t = t.partition(",")
        head = head.strip()
        mv = re.match(r"^(?P<s>[A-ZÄÖÜ][\w'.-]+)\s+(?P<v>[A-ZÄÖÜ][\w]+\.?)$", head)
        if (mv and forenames and mv.group("v").rstrip(".") in forenames and mv.group("s").lower() not in NAME_PARTICLES
                and not body_kind(head) and not BUSINESS_HEAD.search(mv.group("s"))
                and not _is_known_place(mv.group("v").rstrip("."))          # «Konsumverein Aarau», «Lagerhaus Aarau»
                and not (t.split(",")[0].split() or [""])[0].rstrip(".") in forenames):
            head, t = mv.group("s"), mv.group("v") + "," + t      # «Siegrist-Heuberger Jakob, Schriftsetzer»
            notes.append("komma nach familienname ergänzt")
        kind = body_kind(head)
        first = (t.split(",")[0].split() or [""])[0].rstrip(".")
        if kind and forenames and first in forenames:
            kind = ""                               # «Martin-Bank, Emil»: Person
        m = re.match(r"^(?P<s>\S+)\s+geb\.\s+(?P<g>.+)$", head)
        if kind:
            rec["surname"] = head                   # ganzer Name, nicht in Name und Allianzname zerlegt
            if rec["entry_type"] == "person":
                rec["entry_type"] = kind
            notes.append("körperschaft" if kind == "institution" else "geschäft")
        elif m:
            rec["surname"], rec["maiden_name"] = m.group("s"), m.group("g")
        elif "-" in head and not head.startswith("-") and not FIRM_RE.search(head):   # nicht «Frey A.-G.»
            rec["surname"], rec["alliance_name"] = head.split("-", 1)
        else:
            rec["surname"] = head
    segs = [s.strip() for s in re.split(r",\s*", t) if s.strip()]
    if not segs:
        rec["parse_confidence"] = "review"; rec["residual"] = "; ".join(notes + [t])
        rec["_addresses"] = []
        return rec
    addresses: list[tuple[str, str, str]] = []
    if not has_address:
        pass
    elif idem_n and prev and not re.search(r"\d", segs[-1]):
        # keine eigene Adresse: Heimatort/Adresse der Vorzeile übernehmen
        rec["origin_raw"], rec["origin_canton"] = prev.get("origin_raw", ""), prev.get("origin_canton", "")
        addresses = list(prev.get("_addresses") or [])
    else:
        # Adresse: vom Ende her alles, was mit einer Nummer endet (inkl. «; Werkstätte …»)
        addr_tail = segs.pop()
        while segs and not ADDR_RE.match(addr_tail.split(";")[0].strip().rstrip(".")) and re.search(r"\d", addr_tail):
            addr_tail = segs.pop() + ", " + addr_tail
        # Rollenwort «Wohnung» steht als eigenes Segment davor
        if segs and ROLE_RE.match(segs[-1] + " x"):
            addr_tail = segs.pop() + ", " + addr_tail
        if origin_dot:
            pre, addr = split_origin_dot(addr_tail)
            if pre:
                addr_tail = addr
                parts = dot_parts(pre)
                sure = [i for i, x in enumerate(parts) if "(" in x or _is_known_place(x)]
                multi = len(parts) > 1 and bool(sure) and rec["entry_type"] not in ("firma", "institution")
                if multi:
                    # «Dintikon. Spezereihandlung zum Kaffeebaum. Salzverkaufstelle», «Nesso (Italien). Spezereihandlung»:
                    # der sicher erkannte Ort ist der Heimatort, die übrigen Teile sind Geschäft oder Beruf
                    k = sure[0]
                    occ = ", ".join(parts[:k] + parts[k + 1:])
                    segs.extend(parts[:k] + parts[k + 1:])
                    pre = parts[k]
                    notes.append("geschäft neben heimatort")
                else:
                    occ, _, place = pre.rpartition(". ") if "(" not in pre else ("", "", pre)
                if not multi and occ and len(re.split(r"[\s.]+", occ)[-1]) > 4:
                    segs.append(occ)                 # «Ladentochter. Ober-Erlinsbach»
                    pre = place
                m = re.match(r"^(?P<p>[^()]+?)\s*\((?P<c>[^)]+)\)$", pre)
                if rec["entry_type"] in ("firma", "institution"):
                    segs.append(pre)                 # Firmen: vor dem Punkt steht die Sache, kein Heimatort
                elif (pre in STATUS or pre + "." in STATUS or pre.endswith(("Witwe", "Wwe")) or pre in RELATION
                      or (not segs and not occ)            # «— -Herzog, Marie. Zelglistraße»: Vorname
                      or not looks_like_place(pre)):        # «Anna, Witwe, Wäscherin. Halden 12»
                    segs.append(pre)                 # ohne Heimatort: «Albert, Bankbeamter. Bahnhofstraße 590»
                    notes.append("ohne heimatort")
                else:
                    rec["origin_raw"] = (m.group("p") if m else pre).strip()
                    rec["origin_canton"] = (m.group("c") if m else "").strip()
                    notes.append("heimatort vor punkt")
        elif segs or rec["surname"]:
            # Bände vor 1913: «Villiger, Anton, Geschäftsführer d. Aarg. Nachrichten. Bahnhofstraße 658.» — der
            # Text vor dem letzten Punkt hinter einem vollen Wort ist Beruf (oder «von Ort»), nicht Strasse.
            pre, addr = split_origin_dot(addr_tail, strict=True)
            if pre:
                addr_tail = addr
                segs.extend(x.strip() for x in re.split(r",\s*", pre) if x.strip())
                notes.append("beruf vor punkt")
        addresses = split_addresses(addr_tail)
    # Vorname: erstes Segment, sofern es nicht Status/Beruf ist
    if segs and segs[0] not in STATUS and not ORIGIN_RE.match(segs[0]) and not any(n in ("körperschaft", "geschäft", "folgezeile ohne vorname") for n in notes):
        rec["forename"] = segs.pop(0)
    if not rec["origin_raw"] and not any(ORIGIN_RE.match(x) for x in segs):
        for i, x in enumerate(segs):
            m = OCC_ORIGIN_RE.match(x)
            if (m and not OCC_NOT_ORIGIN.search(m.group("occ").split()[-1])
                    and not re.search(r"handlung|Firma|=$", m.group("occ"))           # «… en gros von Stahel, Bräm und Meyer»
                    and not re.match(r"^[A-Z]\.\s", m.group("place"))          # «von J. Zuberbühler» = Person
                    and not re.search(r"\s(in|mit|für)\s", m.group("place"))):   # «von Geflechten in Stroh»
                place = m.group("place").strip()
                tail = 1
                if "(" not in place and i + 1 < len(segs) and re.match(r"^\([^)]+\)\.?$", segs[i + 1]):
                    place += " " + segs[i + 1].rstrip("."); tail = 2      # «Näherin von Mönchaltorf, (Zürich)»
                segs[i:i + tail] = [m.group("occ").strip(), "von " + place]
                notes.append("heimatort aus berufsfeld")
                break
    rest = []
    for s in segs:
        m = ORIGIN_RE.match(s)
        if m and not rec["origin_raw"]:
            rec["origin_raw"] = m.group("place").strip()
            rec["origin_canton"] = (m.group("canton") or "").strip()
        elif s in RELATION:
            rec["relation"] = s
        elif s in STATUS or s.endswith("Wittwe") or s.endswith("Witwe"):
            rec["civil_status"] = (rec["civil_status"] + " " + s).strip()
        elif s in TITLES:
            rec["title"] = s
        else:
            rest.append(s)
    rec["occupation_raw"] = ", ".join(rest)
    # «— geb. Schmid Elisabeth, …»: Komma fehlt, letzter Token ist der Vorname
    if rec["maiden_name"] and not rec["forename"] and len(rec["maiden_name"].split()) >= 2:
        parts = rec["maiden_name"].split()
        rec["maiden_name"], rec["forename"] = " ".join(parts[:-1]), parts[-1]
        notes.append("vorname aus geb.-Name abgetrennt")
    # «— Leutwyler, Samuel, Taglöhner»: Allianzname ohne Bindestrich — der «Vorname» ist
    # ein Nachname. Erkannt über das Vornamenlexikon der nicht-Gedankenstrich-Einträge:
    # ein Vorname, der dort nie vorkommt, gefolgt von einem Segment, das ein Vorname ist.
    first_rest = rest[0] if rest else ""
    if (forenames and rec["dash_prefix"] and not rec["alliance_name"] and rec["forename"]
            and re.fullmatch(r"[A-ZÄÖÜ][\w'-]+", rec["forename"]) and rec["entry_type"] == "person"
            and not body_kind(rec["forename"]) and not is_description(first_rest)
            and rec["forename"] not in ("Geschwister", "Erben", "Gebrüder", "Schwestern", "Familie")
            and not FIRM_RE.search(rec["surname"]) and not body_kind(rec["surname"])
            and rec["forename"].rstrip(".") not in forenames
            and first_rest.rstrip(".") in forenames):
        notes.append(f"allianz/vorname: {rec['forename']} als Allianzname, {first_rest} als Vorname gelesen")
        rec["alliance_name"], rec["forename"] = rec["forename"], first_rest      # «— Leutwyler, Samuel» → Allianz Leutwyler
        rest.pop(0)
        rec["occupation_raw"] = ", ".join(rest)
    bad = [a for a in addresses if not a[2]]
    rec["parse_confidence"] = "high" if not bad and rec["surname"] else ("medium" if rec["surname"] else "review")
    if rec["entry_type"] == "firma" and rec["parse_confidence"] == "high":
        rec["parse_confidence"] = "medium"
    if any(n.startswith(("allianz/vorname", "id.")) for n in notes) and rec["parse_confidence"] == "high":
        rec["parse_confidence"] = "medium"
    if bad:
        notes.append("adresse ohne nummer:" + "|".join(a[1] for a in bad))
    rec["residual"] = "; ".join(notes)
    rec["_addresses"] = addresses
    return rec


def forename_lexicon(texts: list[str]) -> set[str]:
    """Vornamen aus Einträgen ohne Gedankenstrich (dort ist der Vorname-Slot zuverlässig)."""
    lex: dict[str, int] = {}
    for text in texts:
        for _, _, t, kind in page_to_entries(prenormalise(text)):
            if kind != "entry":
                continue
            r = parse_entry(t, "")
            if not r["dash_prefix"] and r["forename"] and r["entry_type"] == "person":
                for tok in r["forename"].split():
                    lex[tok.rstrip(".")] = lex.get(tok.rstrip("."), 0) + 1
    return {k for k, v in lex.items() if v >= 2}


def _ckey(t: str) -> str:
    t = t.lower().replace("ae", "ä").replace("waaren", "waren").replace("th", "t").replace("ß", "ss")
    return re.sub(r"[^a-zäöü]", "", t)


def class_vocab() -> set[str]:
    p = CSV_DIR / "06_occupation_classes.csv"
    if not p.exists():
        return set()
    with p.open(encoding="utf-8") as fh:
        return {_ckey(r["class"]) for r in csv.DictReader(fh)}


CLASS_VOCAB = class_vocab()
NOT_HEADING = re.compile(r"^St\. |^(General|Haupt|Lokal|Bezirks)?[Aa]gent(?!uren\.?$)|^(Präsident|Direktor|Kassier|Verwalter|Aktuar|Inspektor|Aktiengesellschaft|Filiale)\b")


def is_heading(t: str) -> bool:
    """Rubrik im Berufsregister: im Klassenverzeichnis der Inhaltsverzeichnisse, oder kurz
    (≤ 4 Wörter), ohne Komma/Ziffer/Trennstrich am Ende und mit Plural- oder Sammelendung."""
    t = t.strip().rstrip(".:").strip()
    if not t or "," in t or re.search(r"\d", t) or t.endswith("-") or t[:1].islower() or NOT_HEADING.match(t):
        return False
    if _ckey(t) in CLASS_VOCAB:
        return True
    head = re.sub(r"\s*\(.*\)$", "", t)
    words = head.split()
    return 1 <= len(words) <= 4 and re.search(r"(en|er|ern|innen|eien|ungen|ereien|anstalten|geschäfte|waren|artikel|händler|fabrikation)$", words[-1]) is not None


HEADING_RE = re.compile(r"^(?!—)[A-ZÄÖÜ][^\d,;]{2,70}[.:]?$")
CROSSREF_RE = re.compile(r"^\(?\s*(Siehe|siehe|Im weitern siehe|Vergl\.|S\.)\b")


def is_fragment(t: str) -> bool:
    """Wortreste vom Rand der Gegenseite (Scans 1913): «— H», «— Ker Keß Keu», «Kalb, Kalt-L». Kurz, ohne
    Ziffer und ohne Schlusspunkt; echte Einträge ohne Hausnummer enden mit Punkt («Kantonsbibliothek, Großratsgebäude.»)."""
    t = t.replace("[tel]", "").strip()
    return len(t) <= 15 and not re.search(r"[\d\"„”]", t) and not t.endswith(".")


def parse_page(text: str, volume: str, page: int, section: str = "einwohner",
               prev_surname: str = "", forenames: set[str] | None = None,
               heading: str = "") -> list[dict]:
    """Einwohner- und Berufsregister. Im Berufsregister setzt eine Zeile ohne Komma und
    Ziffer (z. B. «Hafnereien.») die Rubrik, die jeder folgende Eintrag in `heading`
    trägt; Querverweise «(Siehe …)» werden als Notiz an die Rubrik gehängt."""
    rows, prev, prev_rec = [], prev_surname, None
    for lf, lt, t, kind in page_to_entries(prenormalise(text), section):
        if kind == "note":
            # Funktion der Person darüber («Hauptagentur der schweiz. Rentenanstalt in Zürich») → zu ihrem Beruf
            last = rows[-1]["entry_id"] if rows else ""
            for row in rows:
                if row["entry_id"] == last:
                    row["occupation_raw"] = "; ".join(x for x in (row["occupation_raw"], t.rstrip(".")) if x)
                    row["line_to"] = lt
            continue
        if section == "berufe":
            if CROSSREF_RE.match(t):
                continue
            if is_heading(t):
                heading = t.rstrip(".:").strip()
                prev = ""
                continue
        elif kind == "other":
            continue                      # Titel, Kopfnoten («Bürger sind Diejenigen …»)
        if section == "berufe" and kind == "other":
            continue                      # Fliesstext von Agenturen, Kopfnoten
        if is_fragment(t):
            continue
        new = int(volume[:4]) >= ORIGIN_DOT_FROM
        rec = parse_entry(t, prev, prev_rec, forenames, origin_dot=new, star_register=new)
        rec["heading"] = heading
        prev = rec["surname"] or prev
        prev_rec = rec
        addrs = rec.get("_addresses") or [("", "", "")]
        rec = {k: v for k, v in rec.items() if k != "_addresses"}
        for seq, (role, street, no) in enumerate(addrs, start=1):
            row = dict(rec)
            row.update({"entry_id": f"{volume}-{section}-{page:03d}-L{lf:03d}", "volume": volume,
                        "page": str(page), "section": section, "line_from": lf, "line_to": lt,
                        "address_seq": seq, "address_role": role, "street_raw": street, "building_no": no})
            rows.append(row)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--text", type=Path, help="eine Seite im GT-Format")
    ap.add_argument("--volume"); ap.add_argument("--page", type=int)
    ap.add_argument("--run"); ap.add_argument("--reader")
    ap.add_argument("--section", default="einwohner")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    rows: list[dict] = []
    if args.text:
        text = args.text.read_text(encoding="utf-8")
        rows = parse_page(text, args.volume, args.page, args.section, forenames=forename_lexicon([text]))
    elif args.run and args.reader:
        meta = {}
        with (CSV_DIR / "01_pages.csv").open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                meta[f"{r['volume']}_p{int(r['page']):03d}"] = r
        pages = []
        for jp in sorted((Path("data/atr") / args.run / args.reader).glob("*.json")):
            m = meta.get(jp.stem)
            if not m or m["section"] != args.section:
                continue
            d = json.loads(jp.read_text(encoding="utf-8"))
            pages.append((m["volume"], int(m["page"]), d.get("text") or ""))
        lex = forename_lexicon([p[2] for p in pages])
        prev_vol, prev_page, prev_surname, heading = None, None, "", ""
        for vol, page, text in pages:
            # Familienname und Rubrik über die Seitengrenze nur bei direkt aufeinanderfolgenden Seiten
            consecutive = (vol == prev_vol and page == prev_page + 1)
            carry = prev_surname if consecutive else ""
            heading = heading if consecutive else ""
            page_rows = parse_page(text, vol, page, args.section, prev_surname=carry, forenames=lex, heading=heading)
            rows.extend(page_rows)
            prev_vol, prev_page = vol, page
            prev_surname = next((r["surname"] for r in reversed(page_rows) if r["surname"]), "")
            heading = next((r["heading"] for r in reversed(page_rows) if r.get("heading")), heading)
    else:
        sys.exit("--text oder --run/--reader angeben")

    out = args.out or (CSV_DIR / "04_entries.csv")
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    conf = {}
    for r in rows:
        conf[r["parse_confidence"]] = conf.get(r["parse_confidence"], 0) + 1
    print(f"{len(rows)} Adresszeilen → {out}; Konfidenz {conf}")


if __name__ == "__main__":
    main()
