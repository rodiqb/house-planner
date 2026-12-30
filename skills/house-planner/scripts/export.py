"""Export one model of a house for the builder and the architect.

    python <skill>/scripts/export.py houses/<house> <ID>

Run generate.py first (the model should be in house.yaml › shortlist, so its dimensioned plan, DXF and joinery
schedule exist).

Writes exports/<ID>_<date>/ — a cover page (index.html) with the key figures, the rooms and links to every document,
the model's full page (checks, costs, all drawings), the dimensioned plan, the detailed estimate, the joinery schedule
(page and CSV), the DXF and a CITESTE.txt on how to open them — and the same folder as a ZIP next to it. It also writes
index.page.html, the cover page as published on claude.ai (the DXF named but not linked: downloads are blocked
there); that file stays out of the ZIP."""
import datetime
import html
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from houseplan import region  # noqa: E402
from houseplan.i18n import num, pick, t  # noqa: E402
from houseplan.variant import Variant, valid_id  # noqa: E402

H = None                                   # the house folder, set in main()
LANG = "en"                                # house.yaml › language, set in main()

e = html.escape


def L(ro, en):
    return pick(LANG, ro, en)


def money(x):
    return f"{x:,.0f}".replace(",", ".") if LANG == "ro" else f"{x:,.0f}"


def collect(vid):
    """The model's page and every file it shows or links, plus its documentation."""
    plans = H / "plans"
    files = {f"{vid}.html"}
    for page in [f"{vid}.html", f"{vid}_deviz.html", f"{vid}_tamplarie.html"]:
        p = plans / page
        if p.exists():
            files.add(page)
            files |= set(re.findall(r'(?:src|href)="([^"#:]+)"', p.read_text(encoding="utf-8")))
    for extra in (f"{vid}_ground.dxf", f"{vid}_attic.dxf", f"{vid}_tamplarie.csv", f"{vid}_ground_cotat.svg",
                  f"{vid}_attic_cotat.svg", "00_site.svg"):
        if (plans / extra).exists():
            files.add(extra)
    return sorted(f for f in files if (plans / f).exists() and (plans / f).resolve().parent == plans.resolve())


def warnings(vid):
    """The model's checks marked "atenție" / "NU" on its page: label — value (limit)."""
    page = (H / "plans" / f"{vid}.html").read_text(encoding="utf-8")
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        cells = [html.unescape(re.sub("<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(cells) >= 4 and cells[0] in ("atenție", "NU", "check", "NO"):
            out.append(f"{cells[1]}: {cells[2]} ({L('recomandat', 'wanted')} {cells[3]})" + (f" — {cells[4]}" if len(cells) > 4 and cells[4] else ""))
    return out


def cover(vid, v, summ, house, date, local=True):
    rooms = [r for r in v.rooms if not (r.label is not None and not r.label.strip())]
    ter = v.data.get("terrace") or v.data.get("porch")
    cost = summ["cost_by_stage"]
    body = v.body()
    site = yaml.safe_load((H / "site.yaml").read_text())
    loc = site.get("location") or {}
    place = ", ".join(x for x in (loc.get("village"), loc.get("commune")) if x) or H.name
    star = vid in (house.get("shortlist") or {})
    notes = (house.get("export_notes") or {})
    extra = notes.get(vid, []) + notes.get("all", [])
    def dims(r):
        return " + ".join(f"{num(q[2] - q[0], 2, LANG)} × {num(q[3] - q[1], 2, LANG)}" for q in r.rects)

    rows = "".join(
        f'<tr><td>{e(r.name(LANG))}</td><td class="n">{num(v.room_floor(r).area, 1, LANG)} m²</td>'
        f'<td class="n">{dims(r)}</td></tr>' for r in rooms)
    if ter:
        x0, y0, x1, y1 = ter["rect"]
        rows += (f'<tr class="out"><td>{e(t(ter.get("label", "porch"), LANG))} ({L("exterior, acoperită", "outside, covered")})</td>'
                 f'<td class="n">{num((x1 - x0) * (y1 - y0), 1, LANG)} m²</td>'
                 f'<td class="n">{num(x1 - x0, 2, LANG)} × {num(y1 - y0, 2, LANG)}</td></tr>')
    names = {"rosu": L("La roșu", None), "gri": L("La gri", None), "cheie": L("La cheie", None)}
    stage = {s["id"]: s["name"] for s in (region.load("costs") or {}).get("stages", [])}
    cur = region.currency()
    prices = "\n  ".join(f"<div><dt>{e(names[k] or stage[k].get(LANG) or stage[k]['en'])}</dt><dd>~{money(cost[k]['cumulative'])} {cur}</dd></div>"
                         for k in names) if cost else ""
    about = L(f"""Costurile sunt estimări cu prețuri din {date[:4]} și finisaje simple; se înlocuiesc cu oferte reale.
      Mobilierul din plan e orientativ. Planurile sunt schițe de lucru: proiectul pentru autorizație îl face și îl
      semnează un arhitect.""",
              f"The costs, where shown, are estimates with prices from {(region.load('costs') or {}).get('year', '')} and simple finishes: replace them "
              "with real offers. The furniture is indicative. These are working sketches: a licensed professional makes and signs the permit design.")
    dxf = f"{vid}_ground.dxf"
    dxf_item = (f'<a href="{dxf}">{dxf}</a>' if local else f'<code>{dxf}</code> ({L("în arhiva ZIP", "in the ZIP")})')
    docs = [
        (f"{vid}.html", L("Pagina completă a modelului", "The model's full page"), L("Toate desenele, verificările (lege, urbanism, acces auto) și costurile pe etape.", "All the drawings, the checks and the costs by stage.")),
        (f"{vid}_ground.svg", L("Plan parter", "Ground floor plan"), L("Cu mobilier orientativ, suprafețele și dimensiunile camerelor.", "With indicative furniture, areas and room sizes.")),
        (f"{vid}_ground_cotat.svg", L("Plan parter cotat", "Dimensioned ground floor plan"), L("Cote în cm pe trei rânduri, lanțuri prin camere, coduri de tâmplărie, niveluri.", "Dimensions in cm, chains through the rooms, window and door codes, levels.")),
        (f"{vid}_elev_N.svg", L("Fațada spre stradă", "Street facade"), ""), (f"{vid}_elev_S.svg", L("Fațada spre curte", "Yard facade"), ""),
        (f"{vid}_elev_W.svg", L("Fațada vest", "Left facade"), ""), (f"{vid}_elev_E.svg", L("Fațada est", "Right facade"), ""),
        (f"{vid}_section.svg", L("Secțiune", "Cross-section"), L("Prin trapa de pod: înălțimi, pod, acoperiș.", "Heights, roof space, roof.")),
        (f"{vid}_roof.svg", L("Acoperișul văzut de sus", "Roof from above"), L("Coame, dolii, streașini.", "Ridges, valleys, eaves.")),
        ("00_site.svg", L("Planul terenului", "The plot"), L("Limitele lotului, vecinii, strada, construcțiile existente.", "Boundaries, neighbours, street, existing buildings.")),
        (f"{vid}_placement.svg", L("Amplasarea pe teren", "Placement on the plot"), L("Distanțe la limite, zona construibilă.", "Distances to the boundaries, buildable zone.")),
        (f"{vid}_access.svg", L("Accesul auto", "Car access"), L("Mașina până în curtea din spate pe culoarul de vest (3 m).", "The car to the parking places and the back yard.")),
        (f"{vid}_deviz.html", L("Deviz detaliat", "Detailed estimate"), L("Materiale și manoperă pe etape (roșu, gri, alb, cheie), în € și lei.", "Materials and labour by stage.")),
        (f"{vid}_tamplarie.html", L("Tabel de tâmplărie", "Window and door schedule"), L("Ferestre și uși cu coduri, dimensiuni, parapet, bucăți.", "Windows and doors with codes, sizes, sills, numbers.")),
        (f"{vid}_tamplarie.csv", L("Tabel de tâmplărie — CSV", "Window and door schedule, CSV"), L("Pentru cereri de ofertă (se deschide în Excel / Numbers).", "For asking offers (opens in a spreadsheet).")),
    ]
    doc_html = "".join(
        f'<li><a href="{e(f)}">{e(name)}</a>{(" — " + e(desc)) if desc else ""}</li>' for f, name, desc in docs
        if (H / "plans" / f).exists())
    doc_html += ('<li><a href="' + L("CITESTE.txt", "README.txt") + '">' + L("CITESTE.txt", "README.txt") + '</a> — ' + L("ce conține arhiva și cum se deschide fiecare fișier.", "what the archive holds and how to open each file.") + "</li>"
                 if local else "")
    doc_html += (f'<li>{dxf_item} — ' + L('<b>DXF pentru arhitect</b>: AutoCAD R12, 1 unitate = 1 cm, straturi PERETI, FERESTRE, '
                                     'USI, COTE, AXE, TAMPLARIE, MOBILIER… (se deschide gratuit cu QCAD sau LibreCAD).',
                                     '<b>DXF for the architect</b>: AutoCAD R12, 1 unit = 1 cm, layers WALLS, WINDOWS, DOORS, DIM, AXES, JOINERY, '
                                     'FURNITURE… (QCAD and LibreCAD open it for free).') + '</li>')
    return f'''<title>{L("Casa", "House")} {e(vid)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@500&display=swap">
<style>
:root {{ --bg:#f6f3ec; --card:#fffdf8; --paper:#ffffff; --fg:#2b2620; --muted:#6f665a; --line:#e2dbcd; --accent:#7a4f2a;
  --star:#8a5b00; --star-bg:#fbefd2; --sans:"IBM Plex Sans", system-ui, sans-serif; --serif:"Fraunces", Georgia, serif;
  --mono:"IBM Plex Mono", ui-monospace, monospace; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg:#1c1a17; --card:#26231f; --paper:#ffffff;
  --fg:#ece6dc; --muted:#a89f92; --line:#3a352e; --accent:#d6a676; --star:#f0c75e; --star-bg:#3a2f15; color-scheme: dark; }} }}
:root[data-theme="dark"] {{ --bg:#1c1a17; --card:#26231f; --paper:#ffffff; --fg:#ece6dc; --muted:#a89f92; --line:#3a352e;
  --accent:#d6a676; --star:#f0c75e; --star-bg:#3a2f15; color-scheme: dark; }}
body {{ background:var(--bg); color:var(--fg); font:15px/1.6 var(--sans); }}
main {{ max-width:1100px; margin:0 auto; padding-inline:16px; padding-block:28px 56px; display:grid; gap:28px; }}
.kicker {{ font:500 12px/1 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--accent); }}
h1 {{ font:500 clamp(30px,5vw,44px)/1.1 var(--serif); margin:10px 0 8px; text-wrap:balance; }}
h2 {{ font:500 22px/1.25 var(--serif); margin:0 0 10px; text-wrap:balance; }}
p {{ margin:0; max-width:70ch; }}
.muted {{ color:var(--muted); }}
.star {{ display:inline-block; font:500 11.5px/1.4 var(--mono); letter-spacing:.05em; text-transform:uppercase; color:var(--star);
  background:var(--star-bg); padding:6px 10px; border-radius:8px; margin-top:10px; }}
.facts {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr)); gap:10px; margin:0; }}
.facts div {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px 14px; min-width:0; }}
.facts dt {{ font:500 11px/1.4 var(--mono); letter-spacing:.06em; text-transform:uppercase; color:var(--muted); }}
.facts dd {{ margin:2px 0 0; font-size:18px; font-weight:600; font-variant-numeric:tabular-nums; white-space:nowrap; }}
.figs {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr)); gap:14px; align-items:start; }}
.hero {{ margin:0 0 14px; }}
.hero img {{ max-height:440px; object-fit:contain; background:var(--paper); }}
.views figure img {{ max-height:300px; object-fit:contain; background:var(--paper); }}
figure {{ margin:0; background:var(--paper); border:1px solid var(--line); border-radius:10px; overflow:hidden; }}
figure img {{ display:block; width:100%; height:auto; }}
figcaption {{ padding:6px 10px; font-size:13px; color:#555; background:#faf8f3; }}
.wrap {{ overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; font-size:14.5px; }}
th, td {{ padding:7px 10px; border-bottom:1px solid var(--line); text-align:left; }}
th {{ font:500 11.5px/1.3 var(--mono); text-transform:uppercase; letter-spacing:.06em; color:var(--muted); }}
td.n, th.n {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
tr.out td {{ color:var(--muted); }}
ul {{ margin:0; padding-left:20px; display:grid; gap:6px; max-width:80ch; }}
a {{ color:var(--accent); }}
code {{ font:13px var(--mono); overflow-wrap:anywhere; }}
section {{ min-width:0; }}
</style>
<main>
<header>
  <div class="kicker">{e(place)} · {L("casă pentru", "house for")} {v.data.get("persons", "")} {L("persoane · export din", "people · exported on")} {date}</div>
  <h1>{L("Casa", "House")} {e(vid)}</h1>
  <p>{e(v.text("summary", LANG))}</p>
  {f'<div class="star">★ {L("Variantă de văzut cu constructorul și arhitectul", "To go through with the builder and the architect")}</div>' if star else ""}
</header>
<dl class="facts">
  <div><dt>{L("Suprafață utilă", "Usable area")}</dt><dd>{num(summ["usable_m2"], 1, LANG)} m²</dd></div>
  <div><dt>{L("Suprafață construită", "Built area")}</dt><dd>{num(body.area, 1, LANG)} m²</dd></div>
  <div><dt>{L("Casa", "House")}</dt><dd>{num(v.W, 2, LANG)} × {num(v.L, 2, LANG)} m</dd></div>
  {prices}
</dl>
<section>
  <h2>{L("Cum arată", "What it looks like")}</h2>
  <figure class="hero"><img src="{vid}_elev_N.svg" alt="{L("Fațada spre stradă", "Street facade")}"><figcaption>{L("Fațada spre stradă", "Street facade")}</figcaption></figure>
  <div class="figs views">
    <figure><img src="{vid}_elev_S.svg" alt="{L("Fațada spre curte", "Yard facade")}"><figcaption>{L("Fațada spre curte, cu prispa", "Yard facade")}</figcaption></figure>
    <figure><img src="{vid}_elev_W.svg" alt="{L("Fațada vest", "Left facade")}"><figcaption>{L("Fațada vest (spre alee)", "Left facade")}</figcaption></figure>
    <figure><img src="{vid}_elev_E.svg" alt="{L("Fațada est", "Right facade")}"><figcaption>{L("Fațada est (spre vecin)", "Right facade")}</figcaption></figure>
    <figure><img src="{vid}_roof.svg" alt="{L("Acoperișul văzut de sus", "Roof from above")}"><figcaption>{L("Acoperișul văzut de sus", "Roof from above")}</figcaption></figure>
    <figure><img src="{vid}_section.svg" alt="{L("Secțiune", "Cross-section")}"><figcaption>{L("Secțiune", "Cross-section")}</figcaption></figure>
    <figure><img src="{vid}_placement.svg" alt="{L("Amplasarea pe teren", "Placement on the plot")}"><figcaption>{L("Amplasarea pe teren", "Placement on the plot")}</figcaption></figure>
  </div>
</section>
<div class="figs">
  <figure><img src="{vid}_ground.svg" alt="{L("Plan parter", "Ground floor plan")}"><figcaption>{L("Plan parter", "Ground floor plan")}</figcaption></figure>
  <figure><img src="{vid}_ground_cotat.svg" alt="{L("Plan parter cotat", "Dimensioned plan")}"><figcaption>{L("Plan parter cotat (cote în cm)", "Dimensioned plan (cm)")}</figcaption></figure>
</div>
<section>
  <h2>{L("Camerele", "Rooms")}</h2>
  <div class="wrap"><table><thead><tr><th>{L("Camera", "Room")}</th><th class="n">{L("Suprafață", "Area")}</th><th class="n">{L("Dimensiuni (m)", "Size (m)")}</th></tr></thead>
  <tbody>{rows}</tbody></table></div>
</section>
<section>
  <h2>{L("Documentele", "Documents")}</h2>
  <ul>{doc_html}</ul>
</section>
<section>
  <h2>{L("De știut înainte de discuție", "To know before the talk")}</h2>
  <ul>
    <li>{about}</li>
    {"".join(f"<li>{e(x)}</li>" for x in extra)}
    {"".join(f"<li>{e(w)}</li>" for w in warnings(vid))}
  </ul>
</section>
</main>'''


def main(house_dir, vid):
    global H, LANG
    H = Path(house_dir).resolve()
    valid_id(vid)
    date = datetime.date.today().isoformat()
    v = Variant.load(H / "variants" / f"{vid}.yaml")
    summ = {r["id"]: r for r in json.loads((H / "plans" / "variants.json").read_text())}[vid]
    house = yaml.safe_load((H / "house.yaml").read_text())
    region.use(H, house)
    LANG = house.get("language") or "en"
    out = H / "exports" / f"{vid}_{date}"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    files = collect(vid)
    for f in files:
        shutil.copy(H / "plans" / f, out / f)
    page = cover(vid, v, summ, house, date, local=True)
    (out / "index.html").write_text('<!doctype html><html lang="' + LANG + '"><head><meta charset="utf-8">'
                                    '<meta name="viewport" content="width=device-width, initial-scale=1"></head><body>'
                                    + page + "</body></html>", encoding="utf-8")
    (out / "index.page.html").write_text(cover(vid, v, summ, house, date, local=False), encoding="utf-8")
    en = f"""House {vid}, exported on {date} ({H.name})

Open index.html in a browser: the cover has the main figures, the rooms and links to every document.

{vid}.html            the model's full page: drawings, checks, costs
{vid}_ground.svg      ground floor plan with indicative furniture
{vid}_ground_cotat.svg  dimensioned plan (cm, codes F windows / U exterior doors / UI interior doors)
{vid}_tamplarie.html  window and door schedule; {vid}_tamplarie.csv for offers (spreadsheet)
{vid}_ground.dxf      the plan for the architect: AutoCAD R12 (AC1009), 1 unit = 1 cm, street at the top. AutoCAD, ArchiCAD, BricsCAD and
                      DraftSight open it, or for free QCAD / LibreCAD / FreeCAD. Dimensions are lines and text.
*.svg                 any browser opens the drawings.

Costs, where shown, are estimates; the furniture is indicative. Structure, installations and energy are confirmed by the designers.
"""
    (out / L("CITESTE.txt", "README.txt")).write_text(L(f"""Casa {vid} — export din {date} ({H.name})

Deschide index.html într-un browser: coperta are cifrele principale, camerele și legături spre toate documentele.

{vid}.html            pagina completă a modelului: desene, verificări, costuri
{vid}_ground.svg      plan parter (cu mobilier orientativ)
{vid}_ground_cotat.svg  plan parter cotat (cote în cm, coduri F/U/UI)
{vid}_deviz.html      deviz detaliat pe etape
{vid}_tamplarie.html  tabel de tâmplărie; {vid}_tamplarie.csv pentru oferte (Excel / Numbers)
{vid}_ground.dxf      planul pentru arhitect: AutoCAD R12 (AC1009), 1 unitate = 1 cm, strada sus;
                      straturi PERETI, FERESTRE, USI, CAMERE, TAMPLARIE, COTE, COTE_INT, AXE, NIVELURI,
                      PRISPA, STREASINA, MOBILIER, TRAPA, COS. Se deschide cu AutoCAD, ArchiCAD, BricsCAD,
                      DraftSight sau gratuit cu QCAD / LibreCAD / FreeCAD. Cotele sunt linii și text.
*.svg                 desenele se deschid în orice browser (și se pot mări fără să se strice).

Costurile sunt estimări (prețuri 2026, curs 5,35 lei/€); mobilierul e orientativ. Structura, instalațiile și
cerințele nZEB se confirmă cu proiectanții.
""", en), encoding="utf-8")
    linked = set(re.findall(r'(?:href|src)="([^"#:]+)"', (out / "index.html").read_text(encoding="utf-8")))
    missing = sorted(f.name for f in out.iterdir() if f.name not in linked | {"index.html", "index.page.html"})
    if missing:
        print("WARNING: in the export but not linked from the cover:", ", ".join(missing))
    zp = H / "exports" / f"{vid}_{date}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.name != "index.page.html":
                z.write(f, f"{vid}_{date}/{f.name}")
    print(out.relative_to(H), len(files) + 2, "files;", zp.relative_to(H), f"{zp.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
