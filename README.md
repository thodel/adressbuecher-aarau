# adressbuecher-aarau

Auswertung der Adressbücher der Stadt Aarau 1884, 1888, 1892, 1896, 1899, 1901 und 1913
(Separat-Auszüge aus dem Handels- und Gewerbe-Adressbuch für den Kanton Aargau).

Dazu die früheren, nach Häusern geordneten Verzeichnisse 1833 (Häuserbesitzer), 1859, 1867, 1877, 1879, 1881
(«Verzeichniss sämmtlicher Einwohner, Wohn- und Oekonomie-Gebäude»), der Adress-Kalender 1869 (alle Fraktur,
gelesen mit gemini-3.5-flash) und das Verzeichnis der neuen Hausnumerierung 1900 (Antiqua, gelesen mit qwen3.8).
Stichprobe vor dem Lauf (16 Seiten, blind am Seitenbild): Fraktur Gemini 95 %, qwen3.8 61 % voll korrekte
Einträge; 1900 beide 97 %. `make frueh-read frueh-parse` → `data/csv/05_buildings_frueh.csv`,
`05_residents_frueh.csv`, `05_register_frueh.csv` (Namensregister), `05_nachtraege_frueh.csv`,
`05_hausnumerierung_1900.csv`; ohne Nachkorrektur.
Mehrere Personen in einer Hauszeile (Meldung 01.12.2026, 1877 Bild 28): Gemini zieht die eingerückten
Bewohnerzeilen manchmal in die Zeile des Eigentümers («351 Aargauische Kreditanstalt. Hochstraßer, Arnold,
Bankdirektor, von Egg.») und füllt die Felder nur für den ersten. `05d_llm_buildings.py` trennt jetzt bei «. » vor
«Name, …» (nicht nach abgekürzten Vornamen oder Abkürzungen wie «Großh.», «kath.», nicht vor «Derselbe» und
Gebäudearten) und zerlegt die weiteren Personen selbst; ihre IDs tragen einen Buchstaben («…-E018b»), die bisherigen
IDs bleiben. 236 Personen dazu (1859–1881), Doppellesungen der nächsten Zeile entfallen (41), Mädchennamen sind nicht
mehr mit dem Rest der Zeile verklebt (475 Zeilen). Test `tests/test_frueh_personen_trennen.py`.

1900: Die Strasse jeder Zeile (`heading`) kommt aus dem Zwischentitel der Lesung und gilt über den Seitenwechsel
hinweg (vor dem 01.12.2026 leer, weil qwen die Titel als eigene Zeilen liefert; Test
`tests/test_hausnumerierung_1900.py`). Die Titel sind qwen-Lesung: einzelne Abweichungen vom Druck («Flössestrasse»
neben «Flösserstrasse», «Laurenzentorgasse» statt «Laurenzenthorgasse»).

Dazu 1901 (Jg. 10) und 1913 aus der Deutschen Nationalbibliothek (TIFF, kein PDF; Seitenbilder nicht im Repo),
gelesen mit qwen3.8-27b (Lauf `aarau-antiqua-qwen38-1901-1913`, 438 Seiten, keine Ausfälle) →
`04_entries_dnb.csv`, `04_berufe_dnb.csv`, `05_buildings_dnb.csv`, `05_residents_dnb.csv`. Seite = Bildnummer der
DNB-Datei. Ab 1913 steht der Heimatort ohne «von» vor einem Punkt («…, Bottenwil. Asylstraße 1147.»), und «*» heisst
«im Handelsregister eingetragen» (Hinweis `handelsregister`, kein Bürger-Stern). Die Gemeinden des Bezirks im Band 1913
(Bild 277–295; 296/297 leere «Notizen») sind seit 11.12.2026 mit Gemini gelesen (Lauf `aarau-bezirk-gemini-1913`, 0,15 $)
und in `04_bezirk_1913.csv` zerlegt (`scripts/04_bezirk.py`, Reiter «Bezirk 1913» der Kontrollseite): elf Gemeinden mit
Einwohnerzahl, 192 Ämter, 699 Gewerbe-Einträge; Seiten 280 und 291 am Bild Zeile für Zeile richtig. Es ist kein
Einwohnerverzeichnis, darum nicht in Suche und Karte. Für Vernetzte Schweiz schreibt `scripts/05_bezirk_gemeinden.py` die 884 Personen und Firmen in
`04_gemeinden_1913.csv` (Schema der Einträge, Abschnitt `gemeinden` wie in Lausanne; Gemeinde 1914, z. B. «Buchs (AG)», Amt oder Rubrik
als Beruf). Mehrere Namen einer Amtszeile tragen seit 18.12.2026 eigene Kennungen («…-L011-2»). Unterentfelden fehlt, und Suhr bricht bei
«Wagner» ab (ohne Wirtschaften): das Inhaltsverzeichnis nennt Unterentfelden ab S. 260, im DNB-Exemplar folgt auf
S. 259 (Bild 295) direkt «Notizen» (Bild 296). Es fehlt also mindestens ein Blatt im Exemplar selbst, nicht im Scan
(303 Bilder mit Umschlag); nachholen geht nur mit einem anderen Exemplar (Issue #8). Stichprobe 20 Einwohner-Einträge am Seitenbild
(`data/review/stichprobe_dnb_1901_1913.csv`): 13 von 19 voll korrekt, ein Randfragment der Gegenseite (inzwischen
verworfen); Fehler: 4 Parser (Institutionen mit Bindestrich wie in allen Bänden, Firmen-Folgezeile, Berufswort als
Heimatort), 2 Lesung («Wehrlí», «Überlingen» statt «Ueberlingen»). Die Institutionen sind seither in allen Bänden
behoben: Körperschaften (Ämter, Anstalten, Kassen, Vereine …) haben `entry_type` «institution», Geschäftsnamen
(«…handlung», «…fabrik») «firma», beide mit ganzem Namen statt Name und Allianzname; umbrochene Zeilen wie
«Direktor der aarg. | Kreditanstalt, …» gehören zum vorigen Eintrag, und «Bureau», «Laden», «Magazin» gelten als
Adressrolle nur als ganzes Wort (nicht in «Bureauangestellte», «Ladentochter», «Magaziner»).
1913 steht vor dem Punkt nicht immer ein Heimatort: Stand und Beruf («Privatin.», «Bankbeamter.») und der Vorname
bei Einträgen ohne Beruf («Wehrli-Säuberli, Emil [tel]. Rathausgasse 30.») bleiben in ihren Feldern; als Ort gilt,
was in Klammern steht, als Heimatort der älteren Bände vorkommt oder keine Berufsendung hat (`looks_like_place`).
Bekannte Lücke: einzelne Orte auf -er/-in (Estavayer, Savognin) fallen in den Beruf.

Zweite Stichprobe 27.11.2026 (#9): 60 weitere Einwohner-Einträge, je Band 30 (Seed Band × 100 + 9, ohne die ersten 20),
am Seitenbild geprüft (`data/review/stichprobe_dnb_1901_1913_60.csv`). **1901: 27 von 30** (2 Lesung: «Schuhmather»,
«Gipsmeister» statt «Gipsermeister»; 1 Parser: Bureau-Adresse mit der Wohnadresse vermischt). **1913: 23 von 30**
(6 Lesung, meist Orts- und Allianznamen: «Eggwil», «Häggligen», «Ziegelpain», «-Hilfinger» statt «-Hilfiker»,
«Spitalgässlì», «Wartaу» mit kyrillischem у; 1 Lesung und Parser). Mit der ersten Stichprobe: 1901 34 von 40 (85 %),
1913 29 von 39 (74 %). 1913 liegt damit unter der Schwelle von 80 %, die für die Übernahme in Vernetzte Schweiz gilt.

**1913 Einwohner mit Gemini neu gelesen** (27.11.2026, #9): 94 Seiten mit gemini-3.5-flash (antwortet als 3.6-flash),
`scripts/02e_gemini_text.py`, Lauf `aarau-dnb-gemini-1913`, 1,02 $ (0,011 $ je Seite). `02c_compose_run.py --prefer`
setzt diese Seiten vor die qwen-Lesung (`aarau-dnb-final`); 1901 und die übrigen Teile 1913 bleiben qwen. Die sieben
Fehler der Stichproben sind richtig gelesen (Eggiwil, Hägglingen, Ziegelrain, Hilfiker, Schait, Spitalgäßli, Wartau),
keine kyrillischen Zeichen mehr, Zeilen ohne den Gedankenstrich vor einem Vornamen 19 → 1. Neue Stichprobe 30
Einträge (Seed 191313, `data/review/stichprobe_dnb_1913_gemini.csv`): **26 von 30** (2 Lesung: «Bureauist» statt
«Bureaulist», fehlender Gedankenstrich vor «Martha»; 2 Parser: «Schwarz & Cie.» als geerbter Familienname, «Bureau»
ohne Feld). **Geschäft hinter dem Heimatort** (01.12.2026): «Meyer-Schait, Jakob, Dintikon [tel]. Spezereihandlung
zum Kaffeebaum. Salzverkaufstelle. Laurenzenvorstadt 1665.» – stehen vor der Adresse mehrere Teile mit Punkt, galt der
letzte als Heimatort («Salzverkaufstelle») und der Rest als Beruf; mit Kanton in Klammern («Nesso (Italien).
Spezereihandlung») landete alles im Heimatort. Jetzt ist der Heimatort der Teil, der sicher ein Ort ist (bekannter
Ort oder Kanton in Klammern), die übrigen Teile gehen zum Beruf; Punkte in Anführungszeichen («„Bayr. Bierhalle“»)
trennen nicht. 1913: 56 Einwohner-Zeilen und 1 Zeile im Berufsregister korrigiert (54 Heimatorte), Test
`tests/test_parse_dnb_faelle.py` (`test_geschaeft_hinter_dem_heimatort`).

**Berufsregister, Rubrik «Agenturen»** (Meldung 01.12.2026, 1884 Bild 75f.): Unter Name und Adresse eines Agenten
stehen seine Funktionen auf eigenen Zeilen («Hauptagentur der „Helvetia“ … in St. | Gallen.»). Der Parser nahm die
eingerückte Folgezeile «Gallen.» als Rubrik (alle folgenden Agenten standen unter «Gallen») und «Generalagent, der …»
als Eintrag mit dem Familiennamen «Generalagent». Jetzt gehören Funktionszeilen (Haupt-/General-/Agent, Agentur,
Vertreter, Inspektor) samt Folgezeilen zum Beruf der Person darüber, nur im Berufsregister. Dazu wird « = » zwischen
zwei Namen zum Bindestrich: «Haberstich = Scheuermann» fiel vorher ganz weg. Wirkung: 18 Einträge zurück (1884–1892,
u. a. Haberstich-Scheuermann, Fehlmann-Blattner, Wiederkehr-Oeschger), 1 falscher weg, 16 Rubriken berichtigt,
Funktionen bei 1884, 1896, 1899 und 1901 am Agenten statt verworfen, Einwohner 1884 S. 23 «Fahrländer = Hunziker»
samt drei Folgezeilen (vorher «Etter» geerbt). Test `tests/test_parse_agenturen_1884.py`.

**Flags vom 06.11.2026 nachgeprüft** (27.11.2026): Die 48 Flags 1884 («Eintrag falsch getrennt», Kopfzeilen als
Einträge) sind seit dem Parser-Fix vom 06.11. behoben. Beim Nachprüfen fanden sich verwandte Muster in allen Bänden,
jetzt in `scripts/04_parse.py` behoben (Tests: `tests/test_parse_flags_1884.py`):

- **Gedankenstrich falsch gelesen**: «--», «–», «- » oder ein verlorener Strich («*-Säuberli» statt «*— -Säuberli»,
  1913) am Zeilenanfang; der Rest landete im Familiennamen und wurde an alle Folgeeinträge vererbt. Seitenzahlen
  «- 120 -» galten als Einträge. Familiennamen, die mit einem Strich beginnen: vorher 83 Adresszeilen, jetzt 0.
- **Ganze Einträge verworfen**, weil der Parser den Anfang nicht erkannte: Namen mit Partikel («Helm-von Arx»,
  «Von Steiger», «Da Col»), mehrwortige Körperschaften («Aargauische Bank»), fehlendes Komma nach dem Familiennamen
  («Frymann Gottfried»). Im Einwohnerverzeichnis 76 von 86 Zeilen mit Adresse zurückgeholt, im Berufsregister rund
  150; die Folgeeinträge erbten vorher den falschen Familiennamen («Heller» statt «Helm»). Weiter verworfen bleiben
  Wortreste vom Umbruch, Unterzeilen einer Körperschaft («Präsident: …») und «+Jäggi» (Stern als «+» gelesen).
- **Allianzname ohne «=»** («— Leutwyler, Samuel», Lesefehler) wird jetzt aufgelöst statt nur vermerkt: Allianzname
  Leutwyler, Vorname Samuel, Konfidenz «medium» (33 Einträge).

Ziel ist ein Informationssystem über Personen, Haushalte, Gebäude, Berufe und
Institutionen Aaraus im späten 19. Jahrhundert, modelliert in CIDOC-CRM 7.1.3 + SDHSS.
Zwischenresultate sind CSV. Das Tooling (ATR, Vokabular-Register, Graph-Bauer, Prüfung,
QLever, MCP) kommt aus [agentic_historian](https://github.com/thodel/agentic_historian).

Der Plan mit Befund, Pipeline, CSV-Schema, Mapping und Abnahmekriterien steht in
[PLAN.md](PLAN.md).

Visualisierungen:

- Suche über alle Bände (Liste, Karte, Facetten, Zeitstrahl) mit Seite je Eintrag: https://thodel.github.io/adressbuecher-aarau/
  (`scripts/89_suche.py` mit dem gemeinsamen `scripts/site_search.py`; `make suche` baut alles nach `_site/`)
- Korrekturmodus (Kontrollseite der Datensätze mit Flagging und Telefonbuch-Abgleich): https://thodel.github.io/adressbuecher-aarau/korrektur/
- Karte Einzugsgebiet und Wohnorte: https://thodel.github.io/adressbuecher-aarau/karte.html
- Schwesterprojekt Basel 1841/1850/1862: https://thodel.github.io/adressbuecher-basel/ ([Repo](https://github.com/thodel/adressbuecher-basel))

## Betrieb

- ATR läuft über den Server `tei` (SSH-Alias in `~/.ssh/config`, oder `TEI_SSH=user@host`); die
  Läufe werden über den MCP-ATR-Server von agentic_historian gestartet (siehe PLAN.md, Welle 1).
- `make fullrun-fetch fullrun-parse erstblick` holt fertige Läufe, parst alle Abschnitte und baut
  die Kontrollseite `web/index.html`; GitHub Pages baut sie bei jedem Push unter `korrektur/`, die Startseite ist die Suche.
- Flags von der Kontrollseite: CSV exportieren, `make flags-merge FILE=…`, committen.
- Verknüpfungen in `web/`, mit den Skripten erzeugt und eingecheckt (der Pages-Bau braucht kein Netz):
  - `telefon.csv` (`scripts/80_telefon.py --vs ~/Repos/vernetzte-schweiz`): Einträge mit ☏ → PTT-Telefonbuch
    (Verknüpfung von Vernetzte Schweiz, sonst einzige Person mit Name und Vorname), mit Link auf die Person und das
    Seitenbild; Commit in `telefon_source.txt`. Spalte «Telefonbuch» im Reiter Einwohner.
  - `baende.csv` (`scripts/81_baende.py`): dieselbe Person in den anderen Bänden (Spalte «Andere Bände»). Seit 18.12.2026 prüft
    `scripts/baende_netz.py` jeden Verweis (wie in Zürich, braucht numpy): 48 117 → 44 586 Verweise; widersprechende Allianznamen
    6,2 % → 3,9 %, 98,6 % der richtigen bleiben (`81_baende.py --blind`). Der Bezirk 1913 ist nicht verknüpft.
- Wohnortstabilität 1884–1899 (`scripts/61_wohnorte.py`, Issue #1): je Einwohner, ob er im nächsten Band im selben
  Haus steht, umgezogen ist oder fehlt → `data/csv/61_wohnorte.csv`, `61_wohnorte_stats.csv`. Im selben Haus (nur Paare,
  die auch ohne Strasse und Nummer «wahrscheinlich» verknüpft sind): 1884 → 1888 64 %, 1888 → 1892 66 %,
  1892 → 1896 69 %, 1896 → 1899 73 %. Gefunden wird im nächsten Band nur gut die Hälfte; «nicht gefunden» ist kein
  Wegzug. Den Bürger-Stern gibt es nur 1884 verlässlich (Bürger 74 %, Nichtbürger 59 %). Ab 1900 neue Hausnummern.
  Seite `wohnorte.html` (`scripts/93_wohnorte_seite.py`): Übersicht und Liste der 1 262 Umzüge mit Links auf die
  Kontrollseite. Stichprobe am Seitenbild: vier Umzugspaare auf beiden Seiten richtig, zwei weitere auf der früheren.
- Spalte «Karte damals»: historische Karte des Jahres bei swisstopo (Zeitreise) an der Strasse (data/geo/streets.geojson).
