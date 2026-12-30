"""Build the catalog page of all the models of a house (working, frozen, archived), from houses/<house>/catalog.yaml.

    python <skill>/scripts/catalog.py houses/<house>

Run after generate.py. Writes plans/index.html (open it in a browser), plans/catalog.page.html (the fragment to publish) and
plans/catalog_files.json (the files to publish with it, root = plans/): each model's own page and every drawing it shows. The page's fixed
words are in Romanian or English (house.yaml › language); its texts come from catalog.yaml.
"""
import html
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from houseplan import region  # noqa: E402
from houseplan.i18n import money, num, pick  # noqa: E402
from houseplan.variant import valid_id  # noqa: E402

H = Path(sys.argv[1]).resolve()
C = yaml.safe_load((H / "catalog.yaml").read_text(encoding="utf-8"))
house = yaml.safe_load((H / "house.yaml").read_text(encoding="utf-8"))
region.use(H, house)
LANG = house.get("language") or "en"
L = lambda ro, en: pick(LANG, ro, en)
REPORT = C.get("report_url", "variants.html")
summary = {r["id"]: r for f in ("plans/variants.json", "plans/archive/variants.json")
           if (H / f).exists() for r in json.loads((H / f).read_text())}
STATUS = {"working": "lucru", "frozen": "inghetata", "archived": "arhivata"}      # CSS classes
MODELS = [(valid_id(m["id"]), STATUS[m["status"]], m["text"]) for m in C["models"]]
LABEL = {"lucru": L("în lucru", "working"), "inghetata": L("înghețată", "frozen"), "arhivata": L("arhivată", "archived")}
# the variants to go through with the builder and the architect (house.yaml › shortlist)
STAR = set(house.get("shortlist") or {})
files, cards = {}, []
for vid, status, desc in MODELS:
    arch = status == "arhivata"
    y = yaml.safe_load((H / "variants" / ("archive" if arch else "") / f"{vid}.yaml").read_text())
    title = (y["title"].get(LANG) or next(iter(y["title"].values())))
    src = H / "plans" / ("archive" if arch else "") / f"{vid}_elev_N.svg"
    img = str(src.relative_to(H / "plans"))
    pg = ("archive/" if arch else "") + f"{vid}.html"
    files[img] = img
    files[pg] = pg
    # every drawing the model's page shows has to be published next to it
    folder = "archive/" if arch else ""
    for ref in re.findall(r'src="([^"#:]+)"', (H / "plans" / pg).read_text(encoding="utf-8")):
        if "/" not in ref:                      # only files that lie next to the page
            files[folder + ref] = folder + ref
    r = summary.get(vid)
    facts = ""
    if r and r.get("fits"):
        area = num(r["usable_m2"], 1, LANG)
        cost = (f'<div><dt>{L("La cheie", "Turnkey")}</dt><dd>~{money(r["cost"], LANG)} {r["currency"]}</dd></div>' if r.get("cost") else "")
        fails = len(r["failed"])
        facts = (f'<dl class="facts"><div><dt>{L("Utilă", "Usable")}</dt><dd>{area} m²</dd></div>'
                 f'{cost}</dl>'
                 + (f'<p class="checks bad">{fails} {L("verificare picată", "failed check") if fails == 1 else L("verificări picate", "failed checks")}'
                    + (L(" — nu mai încape pe teren cu regulile de acum", " — no longer fits the plot under the current rules") if any(f.startswith("Fits on the plot") for f in r["failed"]) else "")
                    + '</p>' if fails else f'<p class="checks ok">{L("Trece toate verificările", "No failed check")}</p>'))
    link = f'<a class="go" href="{pg}">{L("Pagina modelului: planuri, fațade, costuri", "The model’s page: plans, facades, costs")} →</a>'
    dv = H / "plans" / ("archive" if arch else "") / f"{vid}_deviz.html"
    if dv.exists():                       # the detailed estimate (materials, labour days, prices in € and lei)
        dref = ("archive/" if arch else "") + f"{vid}_deviz.html"
        files[dref] = dref
        link += f'<a class="go dv" href="{dref}">{L("Deviz detaliat: materiale, manoperă, prețuri", "Detailed estimate: materials, labour, prices")} →</a>'
    tp = H / "plans" / ("archive" if arch else "") / f"{vid}_tamplarie.html"
    if tp.exists():                       # the documentation of the shortlisted variants
        folder = "archive/" if arch else ""
        for ref in (f"{vid}_tamplarie.html", f"{vid}_tamplarie.csv", f"{vid}_ground_cotat.svg"):
            if (H / "plans" / (folder + ref)).exists():
                if "/" not in ref:                      # only files that lie next to the page
                    files[folder + ref] = folder + ref
        link += (f'<a class="go dv" href="{folder}{vid}_ground_cotat.svg">{L("Plan cotat (cote în cm, coduri F/U/UI)", "Dimensioned plan (cm, codes F/U/UI)")} →</a>'
                 f'<a class="go dv" href="{folder}{vid}_tamplarie.html">{L("Tabel de tâmplărie", "Window and door schedule")} →</a>'
                 f'<p class="dxf">{L("DXF pentru arhitect:", "DXF for the architect:")} <code>plans/{folder}{vid}_ground.dxf</code></p>')
    star = vid in STAR
    cards.append(f'''<article class="card {status}{" star" if star else ""}">
  <div class="pic"><img src="{img}" alt="{L("Fațada spre stradă a modelului", "Street facade of model")} {vid}" loading="lazy"></div>
  <div class="body">
    <div class="head"><span class="code">{vid}</span><span class="pill {status}">{LABEL[status]}</span></div>
    {f'<p class="starline">★ {L("Variantă bună de văzut cu constructorul și arhitectul", "To go through with the builder and the architect")}</p>' if star else ""}
    <h2>{html.escape(title)}</h2>
    <p>{html.escape(desc)}</p>
    {facts}
    {link}
  </div>
</article>''')
INTRO = C["intro"].strip().replace("\n", "\n  ").replace("{report_url}", REPORT)
page = f'''<title>{C['title']}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500&family=IBM+Plex+Sans:wght@400;500&family=IBM+Plex+Mono:wght@500&display=swap">
<style>
:root {{ --bg:#f6f3ec; --card:#fffdf8; --paper:#ffffff; --bad:#a23b2a; --fg:#2b2620; --muted:#6f665a; --line:#e2dbcd; --accent:#7a4f2a;
  --work:#2f6b4f; --work-bg:#e3f0e8; --frozen:#3f5b7a; --frozen-bg:#e4ebf3; --arch:#7a6f63; --arch-bg:#ece7de;
  --star:#8a5b00; --star-bg:#fbefd2;
  --sans:"IBM Plex Sans", system-ui, sans-serif; --serif:"Fraunces", Georgia, serif; --mono:"IBM Plex Mono", ui-monospace, monospace; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg:#1c1a17; --card:#26231f; --paper:#ffffff; --bad:#ef8f7d; --fg:#ece6dc;
  --muted:#a89f92; --line:#3a352e; --accent:#d6a676; --work:#8fd1ae; --work-bg:#21352b; --frozen:#a9c3e3; --frozen-bg:#243040;
  --arch:#b8ad9f; --arch-bg:#302b25; --star:#f0c75e; --star-bg:#3a2f15; color-scheme: dark; }} }}
:root[data-theme="dark"] {{ --bg:#1c1a17; --card:#26231f; --paper:#ffffff; --bad:#ef8f7d; --fg:#ece6dc; --muted:#a89f92; --line:#3a352e; --accent:#d6a676;
  --work:#8fd1ae; --work-bg:#21352b; --frozen:#a9c3e3; --frozen-bg:#243040; --arch:#b8ad9f; --arch-bg:#302b25;
  --star:#f0c75e; --star-bg:#3a2f15; color-scheme: dark; }}
body {{ background:var(--bg); color:var(--fg); font:15px/1.6 var(--sans); }}
main {{ max-width:1180px; margin:0 auto; padding-inline:16px; padding-block:28px 48px; }}
header {{ max-width:68ch; margin-bottom:24px; }}
.kicker {{ font:500 12px/1 var(--mono); letter-spacing:.08em; text-transform:uppercase; color:var(--accent); }}
h1 {{ font:500 clamp(28px,4vw,40px)/1.15 var(--serif); margin:10px 0 8px; text-wrap:balance; }}
header p {{ color:var(--muted); margin:0; }}
header a {{ color:var(--accent); }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:18px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; overflow:hidden; display:flex; flex-direction:column; min-width:0; }}
.card.lucru {{ border-color:var(--work); box-shadow:0 0 0 1px var(--work) inset; }}
.card.star {{ border-color:var(--star); box-shadow:0 0 0 2px var(--star) inset; }}
.body p.starline {{ font:500 11.5px/1.4 var(--mono); letter-spacing:.05em; text-transform:uppercase; color:var(--star);
  background:var(--star-bg); padding:6px 10px; border-radius:8px; }}
.pic {{ background:var(--paper); border-bottom:1px solid var(--line); aspect-ratio:16/10; display:flex; align-items:center; justify-content:center; }}
.pic {{ overflow:hidden; }}
.pic img {{ width:100%; height:100%; object-fit:cover; object-position:50% 48%; display:block; }}
.body {{ padding:14px 16px 16px; display:flex; flex-direction:column; gap:8px; flex:1; }}
.head {{ display:flex; align-items:center; justify-content:space-between; gap:8px; }}
.code {{ font:500 14px/1 var(--mono); }}
.pill {{ font:500 11px/1 var(--mono); letter-spacing:.06em; text-transform:uppercase; padding:5px 8px; border-radius:999px; }}
.pill.lucru {{ color:var(--work); background:var(--work-bg); }}
.pill.inghetata {{ color:var(--frozen); background:var(--frozen-bg); }}
.pill.arhivata {{ color:var(--arch); background:var(--arch-bg); }}
h2 {{ font:500 18px/1.3 var(--serif); margin:0; text-wrap:balance; }}
.body p {{ margin:0; color:var(--muted); }}
.facts {{ display:flex; flex-wrap:wrap; gap:6px 20px; margin:4px 0 0; font-variant-numeric:tabular-nums; }}
.facts dt {{ font:500 11px/1.4 var(--mono); letter-spacing:.06em; text-transform:uppercase; color:var(--muted); }}
.facts dd {{ margin:0; font-weight:500; }}
.body p.checks {{ font-size:13px; color:var(--work); }}
.body p.checks.bad {{ color:var(--bad); }}
.go {{ margin-top:auto; padding-top:6px; color:var(--accent); font-weight:500; text-decoration:none; }}
.go:hover {{ text-decoration:underline; }}
.go.dv {{ margin-top:0; padding-top:0; }}
.go.muted {{ color:var(--muted); font-weight:400; }}
.body p.dxf {{ font-size:12.5px; }}
.body p.dxf code {{ font:12px var(--mono); overflow-wrap:anywhere; }}
</style>
<main>
<header>
  <div class="kicker">{C['kicker']}</div>
  <h1>{C['heading']}</h1>
  <p>{INTRO}</p>
</header>
<section class="grid">
{chr(10).join(cards)}
</section>
</main>
'''
out = H / "plans" / "catalog.page.html"
out.write_text(page, encoding="utf-8")
# the same catalog as a complete page, to open the plans folder in a browser: plans/index.html
full = ('<!doctype html><html lang="' + LANG + '"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"></head><body>' + page + "</body></html>")
(H / "plans" / "index.html").write_text(full, encoding="utf-8")
(H / "plans" / "catalog_files.json").write_text(json.dumps(files, indent=1))
print(out, len(cards), "cards")
