"""93_wohnorte_seite.py — Seite «Wohnorte 1884–1899»: wer bleibt im Haus, wer zieht um (Issue #1).

    python scripts/93_wohnorte_seite.py --out _site/wohnorte.html

Liest data/csv/61_wohnorte.csv und 61_wohnorte_stats.csv (scripts/61_wohnorte.py). Die Liste zeigt nur Paare, die
auch ohne Strasse und Nummer verknüpft sind (beleg_unabhaengig), mit Link auf beide Einträge der Kontrollseite.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import site_nav  # noqa: E402

REPO = "https://github.com/thodel/adressbuecher-aarau"
STATUS = {"stabil": "im selben Haus", "umzug_strasse": "Umzug in derselben Strasse", "umzug": "Umzug in eine andere Strasse",
          "adresse_unbekannt": "Adresse fehlt", "nicht_gefunden": "im nächsten Band nicht gefunden"}
COLOR = {"stabil": "var(--accent-2)", "umzug_strasse": "#c9a227", "umzug": "var(--accent)", "adresse_unbekannt": "#999",
         "nicht_gefunden": "var(--line)"}

TEMPLATE = r"""<!doctype html>
<html lang="de">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Aarau: Wohnorte 1884–1899</title>
<link rel="stylesheet" href="fonts/fonts.css">
<style>
:root { --bg: #f6f5f1; --paper: #ffffff; --fg: #1d2129; --muted: #5c6370; --line: #d9d7cf; --accent: #7a2e2e;
  --accent-2: #2f5f8f; --font-body: "Source Sans 3", "Segoe UI", system-ui, sans-serif; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --bg: #15171b; --paper: #1d2026; --fg: #e8e6df;
  --muted: #a39f94; --line: #353942; --accent: #d08a84; --accent-2: #7fb0dc; color-scheme: dark } }
body { background: var(--bg); color: var(--fg); font-family: var(--font-body); font-size: 15px; line-height: 1.45; margin: 0;
  padding: 12px max(16px, env(safe-area-inset-left, 0px)) 40px; }
main { max-width: 1000px; margin: 0 auto; }
h1 { font-size: 1.4rem; margin: 16px 0 6px; } h2 { font-size: 1.1rem; margin: 26px 0 8px; }
p { margin: 6px 0; max-width: 75ch; } .muted { color: var(--muted); font-size: 0.9rem; }
a { color: var(--accent); }
table { border-collapse: collapse; width: 100%; background: var(--paper); border: 1px solid var(--line); font-size: 0.92rem; }
th, td { padding: 5px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
th { font-weight: 600; background: var(--bg); } td.n { text-align: right; font-variant-numeric: tabular-nums; }
.bar { display: flex; height: 14px; min-width: 220px; border-radius: 3px; overflow: hidden; border: 1px solid var(--line); }
.bar span { display: block; height: 100%; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 0.85rem; color: var(--muted); margin: 8px 0; }
.legend i { display: inline-block; width: 11px; height: 11px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
.tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 8px 0; }
input, select { font: inherit; padding: 4px 6px; border: 1px solid var(--line); border-radius: 4px; background: var(--paper); color: var(--fg); }
__NAVCSS__
</style>
__CITYBAR__
__CITYNAV__
<main>
<h1>Wohnorte 1884–1899: wer bleibt im Haus, wer zieht um?</h1>
<p>Für jede Person im Einwohnerverzeichnis wird geprüft, ob sie im nächsten Band unter derselben Gebäudenummer steht.
Bis 1899 läuft die Gebäudenummer durch die ganze Stadt («Gais 1186»); 1900 wurde je Strasse neu nummeriert, darum endet
die Reihe mit 1899. Die Personen verknüpft <code>scripts/81_baende.py</code> (Stufe «sicher» oder «wahrscheinlich»).</p>
<p class="muted">Gleiche Strasse und gleiche Nummer zählen bei der Verknüpfung selbst als Belege; Bleibende werden darum
leichter gefunden. Der Anteil «im selben Haus» rechnet deshalb nur mit Paaren, die auch ohne Strasse und Nummer verknüpft
wären (Vorname und Beruf oder Allianzname). «Nicht gefunden» heisst nicht Wegzug: ebenso möglich sind Tod, Heirat oder
eine verpasste Verknüpfung.</p>

<h2>Je Bandpaar</h2>
<div class="legend">__LEGEND__</div>
<table><thead><tr><th>Bände</th><th>Gruppe</th><th class="n">Personen</th><th class="n">gefunden</th><th>Verteilung</th>
<th class="n">im selben Haus*</th></tr></thead><tbody>__STATS__</tbody></table>
<p class="muted">* Anteil unter den unabhängig verknüpften Paaren. Den Bürger-Stern gibt es nur 1884 verlässlich; in den
späteren Bänden sind fast alle Einträge «Nichtbürger».</p>

<h2>Umzüge</h2>
<p class="muted">Nur unabhängig verknüpfte Paare. Ein Klick auf den Namen öffnet den Eintrag auf der Kontrollseite.</p>
<div class="tools"><input id="q" type="search" placeholder="Name, Beruf, Strasse" aria-label="Suche in den Umzügen">
<select id="v" aria-label="Bandpaar"><option value="">alle Bandpaare</option>__OPTS__</select>
<select id="s" aria-label="Art"><option value="">alle Umzüge</option><option value="umzug_strasse">gleiche Strasse</option>
<option value="umzug">andere Strasse</option></select><span id="n" class="muted"></span></div>
<table><thead><tr><th>Bände</th><th>Name</th><th>Beruf</th><th>vorher</th><th>nachher</th></tr></thead><tbody id="t"></tbody></table>
<p class="muted">Daten: <a href="__REPO__/blob/main/data/csv/61_wohnorte.csv">61_wohnorte.csv</a>,
<a href="__REPO__/blob/main/data/csv/61_wohnorte_stats.csv">61_wohnorte_stats.csv</a>.
Stichprobe am Seitenbild (11.12.2026): vier Umzugspaare auf beiden Seiten richtig, zwei weitere auf der früheren Seite.</p>
</main>
<script>
const M = __MOVES__;
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const link = (id, vol, label) => `<a href="korrektur/?tab=einwohner&vol=${vol}&q=${encodeURIComponent(id)}">${esc(label)}</a>`;
function draw() {
  const q = document.getElementById('q').value.trim().toLowerCase(), v = document.getElementById('v').value,
        s = document.getElementById('s').value;
  const rows = M.filter(m => (!v || m[0] === v) && (!s || m[8] === s) && (!q || m.join(' ').toLowerCase().includes(q)));
  document.getElementById('n').textContent = `${rows.length.toLocaleString('de-CH')} von ${M.length.toLocaleString('de-CH')}`;
  document.getElementById('t').innerHTML = rows.slice(0, 500).map(m =>
    `<tr><td>${m[0]} → ${m[1]}</td><td>${link(m[2], m[0], m[3])}</td><td>${esc(m[4])}</td><td>${esc(m[5])}</td>
     <td>${link(m[6], m[1], m[7])}</td></tr>`).join('') + (rows.length > 500 ? '<tr><td colspan="5" class="muted">… erste 500; Suche eingrenzen</td></tr>' : '');
}
for (const id of ['q', 'v', 's']) document.getElementById(id).addEventListener('input', draw);
draw();
</script>
</html>
"""


def num(v: str) -> str:
    return f"{int(v):,}".replace(",", "\u2009")


def bar(s: dict) -> str:
    n = int(s["personen"]) or 1
    parts = "".join(f'<span style="width:{100 * int(s[k]) / n:.2f}%;background:{COLOR[k]}" title="{STATUS[k]}: {s[k]}"></span>'
                    for k in STATUS)
    return f'<div class="bar" role="img" aria-label="{html.escape(", ".join(f"{STATUS[k]} {s[k]}" for k in STATUS))}">{parts}</div>'


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    with open("data/csv/61_wohnorte_stats.csv", encoding="utf-8") as fh:
        stats = [s for s in csv.DictReader(fh) if s["gruppe"] == "alle" or s["volume_from"] == "1884"]
    with open("data/csv/61_wohnorte.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    trs = "".join(
        f'<tr><td>{s["volume_from"]} → {s["volume_to"]}</td><td>{s["gruppe"]}</td><td class="n">{num(s["personen"])}</td>'
        f'<td class="n">{num(s["gefunden"])}</td><td>{bar(s)}</td>'
        f'<td class="n">{float(s["anteil_stabil"]) * 100:.0f} %</td></tr>'.replace(",", " ") for s in stats)
    legend = "".join(f'<span><i style="background:{COLOR[k]}"></i>{STATUS[k]}</span>' for k in STATUS)
    moves = [[r["volume_from"], r["volume_to"], r["entry_id"], ", ".join(x for x in (r["surname"], r["forename"]) if x),
              r["occupation_raw"], f'{r["street_from"]} {r["no_from"]}'.strip(), r["entry_id_to"],
              f'{r["street_to"]} {r["no_to"]}'.strip(), r["status"]]
             for r in rows if r["status"] in ("umzug", "umzug_strasse") and r["beleg_unabhaengig"] == "ja"]
    opts = "".join(f'<option value="{v}">{v} → {t}</option>'
                   for v, t in sorted({(s["volume_from"], s["volume_to"]) for s in stats}))
    nav = site_nav.city_nav("Aarau 1833–1900", REPO, "wohnorte", "de", map_label="Karte: Einzugsgebiet und Wohnorte",
                            extra=[("wohnorte", "wohnorte.html", "Wohnorte 1884–1899")])
    out = (TEMPLATE.replace("__CITYBAR__", site_nav.city_bar("aarau", "de")).replace("__CITYNAV__", nav)
           .replace("__NAVCSS__", site_nav.CSS).replace("__LEGEND__", legend).replace("__STATS__", trs)
           .replace("__OPTS__", opts).replace("__REPO__", REPO)
           .replace("__MOVES__", json.dumps(moves, ensure_ascii=False, separators=(",", ":"))))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(out, encoding="utf-8")
    print(f"{args.out}: {len(stats)} Zeilen Übersicht, {len(moves)} Umzüge")


if __name__ == "__main__":
    main()
