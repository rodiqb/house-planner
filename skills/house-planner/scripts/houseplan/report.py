"""Comparison report of all variants of a house.

render() returns a page fragment (title, style, content) that works both as a published artifact and,
wrapped by wrap_document(), as a local HTML file next to the SVG drawings.
"""
import html as htmlmod

from . import region
from .checks import coverage_label, ratio_label
from .i18n import money, num, t, tr

TXT = {
    "en": {
        "title": "House variants {h}", "kicker": "Plan variants",
        "intro": "Working sketches for discussion. Not a permit design: the final design is made and signed by a licensed architect.",
        "rules": "Rules used", "street": "street setback {s} m", "provisional": "Provisional until the local authority confirms them",
        "costs_note": "Costs are indicative ({year} unit prices, materials and labour, VAT included). Use them to compare variants, not as a budget.",
        "compare": "Comparison", "variant": "Variant", "levels": "Levels", "persons": "People", "body": "House body",
        "footprint": "Built at ground", "usable": "Usable area", "pot": "Ground coverage", "cut": "Floor area ratio", "fails": "Failed checks",
        "cost": "Turnkey cost (approx.)", "per_m2": "{cur}/m² usable", "weeks": "Build time", "shell": "shell", "grey": "second stage",
        "grey_cost": "Cost to the second stage", "materials": "Materials", "labour": "Labour", "total_col": "Total",
        "stage_sub": "Stage total", "cumulative": "Cumulative — {stage}", "cumulative_short": "Cumulative",
        "stages_title": "Cost by stage: materials and labour", "stage_col": "Stage",
        "not_incl": "Not included: {x}.",
        "labour_note": "The labour share is an assumption (typical for small contractors); own work lowers it.",
        "fits5": "Fits at {s} m?", "yes": "yes", "no": "no",
        "site": "Site", "placement": "Placement on the plot", "checks": "Checks ({ok} of {n} met)", "open": " · {k} not checked: the rule is not known",
        "estimate": "Cost by stage", "item": "Item", "value": "Value", "limit": "Limit", "note": "Note", "amount": "Amount",
        "total": "Total", "nofit": "Does not fit on the plot with the current setbacks.", "weeks_v": "~{w} weeks", "deviz": "Detailed estimate (materials, labour, by stage)", "joinery": "Window and door schedule (codes F, U, UI)",
        "dxf": "DXF for the architect (1 unit = 1 cm), in the plans folder:",
        "unpriced": "No costs: the unit prices of this place are not filled in yet (costs.yaml).",
        "rough_note": "Costs are very rough, from published prices per m².",
        "rough": "Very rough, from published prices per m² (costs.yaml): {a} to {b} turnkey, porch and terrace not included. Not good enough to compare variants.",
        "status": {"ok": "OK", "fail": "NO", "warn": "check", "info": "info"},
        "lv": {"ground": "P", "attic": "M"}, "plot": "Plot", "area": "area",
    },
    "ro": {
        "title": "Variante casă {h}", "kicker": "Variante de plan",
        "intro": "Schițe de lucru, pentru discuție. Nu sunt proiect de autorizare: proiectul final îl face și îl semnează un arhitect autorizat.",
        "rules": "Reguli folosite", "street": "retragere de la stradă {s} m", "provisional": "Provizoriu, până la certificatul de urbanism",
        "costs_note": "Costurile sunt orientative (prețuri unitare {year}, materiale și manoperă, cu TVA). Folosește-le ca să compari variantele, nu ca buget.",
        "compare": "Comparație", "variant": "Varianta", "levels": "Niveluri", "persons": "Persoane", "body": "Corpul casei",
        "footprint": "Construit la sol", "usable": "Suprafață utilă", "pot": "Ocupare la sol", "cut": "Niveluri / teren", "fails": "Verificări picate",
        "cost": "Cost la cheie (aprox.)", "per_m2": "{cur}/m² util", "weeks": "Durată", "shell": "la roșu", "grey": "la gri",
        "grey_cost": "Cost până la gri", "materials": "Materiale", "labour": "Manoperă", "total_col": "Total",
        "stage_sub": "Total etapă", "cumulative": "Cumulat — {stage}", "cumulative_short": "Cumulat până aici",
        "stages_title": "Cost pe etape: materiale și manoperă", "stage_col": "Etapa",
        "not_incl": "Nu sunt incluse: {x}.",
        "labour_note": "Ponderea manoperei e o estimare (tipică pentru echipe mici); munca proprie o reduce.",
        "fits5": "Încape la {s} m?", "yes": "da", "no": "nu",
        "site": "Terenul", "placement": "Amplasarea pe teren", "checks": "Verificări ({ok} din {n} îndeplinite)", "open": " · {k} neverificate: regula nu e cunoscută",
        "estimate": "Cost pe etape", "item": "Ce", "value": "Valoare", "limit": "Limită", "note": "Notă", "amount": "Sumă",
        "total": "Total", "nofit": "Nu încape pe teren cu retragerile actuale.", "weeks_v": "~{w} săpt.", "deviz": "Deviz detaliat (materiale, manoperă, pe etape)", "joinery": "Tabel de tâmplărie (coduri F, U, UI)",
        "dxf": "DXF pentru arhitect (1 unitate = 1 cm), în dosarul planurilor:",
        "unpriced": "Fără costuri: prețurile unitare pentru acest loc nu sunt completate (costs.yaml).",
        "rough_note": "Costurile sunt foarte aproximative, din prețuri publicate pe m².",
        "rough": "Foarte aproximativ, din prețuri publicate pe m² (costs.yaml): {a} – {b} la cheie, fără prispă și terasă. Nu ajunge pentru a compara variante.",
        "status": {"ok": "DA", "fail": "NU", "warn": "atenție", "info": "info"},
        "lv": {"ground": "P", "attic": "M"}, "plot": "Teren", "area": "suprafață",
    },
}

STYLE = """
/* Layout: a sheet set — title block, comparison table, then one sheet per variant (plans side by side). */
:root {
  --paper: #f3f4f1; --sheet: #ffffff; --ink: #1b232e; --muted: #5a6472; --line: #d7dbe0;
  --accent: #2a5b88; --ok: #1f7a3a; --warn: #8f6200; --fail: #b3261e; --drawing: #ffffff; --drawing-ink: #5a6472;
  --display: "Archivo Narrow", "Arial Narrow", "Helvetica Neue", sans-serif;
  --body: "Source Sans 3", "Segoe UI", system-ui, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, "SFMono-Regular", Menlo, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --paper: #121619; --sheet: #1a2026; --ink: #e5e8ec; --muted: #9ba5b1; --line: #2d353e;
  --accent: #82b2de; --ok: #62c27e; --warn: #e2b348; --fail: #ff8077; color-scheme: dark } }
:root[data-theme="dark"] {
  --paper: #121619; --sheet: #1a2026; --ink: #e5e8ec; --muted: #9ba5b1; --line: #2d353e;
  --accent: #82b2de; --ok: #62c27e; --warn: #e2b348; --fail: #ff8077; color-scheme: dark }
body { background: var(--paper); color: var(--ink); font: 16px/1.55 var(--body); }
main { max-width: 1240px; margin: 0 auto; padding-inline: 16px; padding-block: 28px 72px; display: grid; gap: 34px; }
h1, h2, h3 { font-family: var(--display); font-weight: 600; letter-spacing: .01em; text-wrap: balance; margin: 0; }
h1 { font-size: clamp(30px, 5vw, 44px); line-height: 1.05; }
h2 { font-size: 26px; }
p { margin: 0; max-width: 68ch; }
.muted { color: var(--muted); }
.kicker { font: 600 12px/1 var(--mono); text-transform: uppercase; letter-spacing: .12em; color: var(--accent); }
.titleblock { display: grid; gap: 14px; }
.tb-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); margin: 0;
  border: 1px solid var(--line); border-right: 0; border-bottom: 0; background: var(--sheet); }
.tb-grid > div { padding: 10px 14px; border-right: 1px solid var(--line); border-bottom: 1px solid var(--line); min-width: 0; }
.tb-grid dt, .facts dt { font: 600 11px/1.2 var(--mono); text-transform: uppercase; letter-spacing: .08em; color: var(--muted); }
.tb-grid dd { margin: 4px 0 0; }
.note { font-size: 14px; color: var(--muted); }
.wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 14.5px; }
th, td { padding: 8px 10px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
th { font: 600 12px/1.3 var(--mono); text-transform: uppercase; letter-spacing: .06em; color: var(--muted); white-space: nowrap; }
td.n { text-align: right; white-space: nowrap; font: 13.5px/1.5 var(--mono); font-variant-numeric: tabular-nums; }
.vid { font: 600 15px/1.2 var(--mono); color: var(--accent); }
a.vid { text-decoration: none; }
a.vid:hover { text-decoration: underline; }
.pill { display: inline-block; padding: 0 8px; border-radius: 999px; font: 600 12px/1.6 var(--mono); border: 1px solid currentColor; }
.ok { color: var(--ok); } .fail { color: var(--fail); } .warn { color: var(--warn); } .info { color: var(--muted); }
:root { --star: #946200; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --star: #f0c75e } }
:root[data-theme="dark"] { --star: #f0c75e }
.pill.star { color: var(--star); white-space: normal; }
.sheet { background: var(--sheet); border: 1px solid var(--line); padding: 20px; display: grid; gap: 18px; min-width: 0; }
.sheet-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 16px; border-bottom: 2px solid var(--ink); padding-bottom: 10px; }
.figs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 400px), 1fr)); gap: 14px; align-items: start; }
figure { margin: 0; border: 1px solid var(--line); background: var(--drawing); min-width: 0; }
figure img { display: block; width: 100%; height: auto; }
figcaption { font: 600 11px/1.2 var(--mono); text-transform: uppercase; letter-spacing: .08em; color: var(--drawing-ink);
  padding: 8px 10px; border-top: 1px solid var(--line); }
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px 18px; margin: 0; }
.facts dd { margin: 2px 0 0; font: 500 18px/1.3 var(--mono); font-variant-numeric: tabular-nums; }
details { border-top: 1px solid var(--line); padding-top: 10px; }
summary { cursor: pointer; font: 600 17px/1.4 var(--display); }
summary:focus-visible, a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
th.n { text-align: right; }
tr.sub td { font-weight: 600; }
tr.cum td { color: var(--accent); border-bottom: 2px solid var(--line); }
tr.tot td { font-weight: 700; border-top: 2px solid var(--ink); }
td.inc { font-size: 13px; color: var(--muted); padding-top: 0; }
tr.grp td { font: 600 12px/1.3 var(--mono); text-transform: uppercase; letter-spacing: .06em; color: var(--accent); padding-top: 14px; }
"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo+Narrow:wght@500;600&'
         'family=IBM+Plex+Mono:wght@400;500;600&family=Source+Sans+3:wght@400;600&display=swap">')


def frozen_tag(v, lang):
    """Small tag for a variant the owner froze (kept unchanged for comparison)."""
    fr = v.data.get("frozen")
    if not fr:
        return ""
    label = "înghețată" if lang == "ro" else "frozen"
    when = fr.get("date", "") if isinstance(fr, dict) else ""
    return f' <span class="pill">{label}{(" " + htmlmod.escape(when)) if when else ""}</span>'


def shortlist_tag(v, house, lang):
    """Tag for a variant the owner shortlisted (house.yaml `shortlist`) to go through with the builder and the
    architect."""
    note = ((house or {}).get("shortlist") or {}).get(v.id)
    if note is None:
        return ""
    label = "★ de văzut cu constructorul și arhitectul" if lang == "ro" else "★ to go through with the builder and the architect"
    return f' <span class="pill star">{label}</span>'


def render(house_name, house, site, results, lang, street, alts):
    base = TXT.get(lang, TXT["en"])
    T = {k: region.label(f"report.{k}", lang) or x for k, x in base.items()}      # the place's own terms
    cur = region.currency()
    year = (region.load("costs") or {}).get("year", "")
    T.update(per_m2=T["per_m2"].format(cur=cur), costs_note=T["costs_note"].format(year=year) if year and region.load("costs") else
             T["rough_note"] if any(r["fits"] and r["estimate"].get("rough") for r in results) else T["unpriced"])
    amount = lambda x: f"{money(x, lang)} {cur}"
    e = htmlmod.escape
    out = [f"<title>{e(T['title'].format(h=house_name))}</title>", FONTS, f"<style>{STYLE}</style><main>"]

    # title block
    ur = site.rules
    loc = site.data.get("location") or {}
    out.append(f'<header class="titleblock"><div class="kicker">{e(T["kicker"])}</div>'
               f'<h1>{e(house_name)}</h1><p class="muted">{e(T["intro"])}</p><dl class="tb-grid">')
    where = [x for x in (loc.get("village") or loc.get("street"), loc.get("commune") or loc.get("town")) if x]
    plot = f'{", ".join(where)} · {T["area"]} {num(site.data["area_m2"], 0, lang)} m²'
    out.append(f'<div><dt>{e(T["plot"])}</dt><dd>{e(plot)}</dd></div>')
    out.append(f'<div><dt>{e(T["rules"])}</dt><dd>{e(T["street"].format(s=num(street, 1, lang)))}'
               + "".join(f' · {e(T[k])} ≤ {x}' for k, x in (("pot", ur.get("pot_max") and num(ur["pot_max"] * 100, 0, lang) + "%"),
                                                            ("cut", ur.get("cut_max") and num(ur["cut_max"], 2, lang))) if x)
               + "</dd></div>")
    out.append(f'<div><dt>{e(T["provisional"])}</dt><dd class="note">{e(T["costs_note"])}</dd></div></dl></header>')

    # comparison table
    cols = ["variant", "levels", "persons", "body", "footprint", "usable", "pot", "cut", "fails", "cost", "per_m2", "weeks"]
    out.append(f'<section><h2>{e(T["compare"])}</h2><div class="wrap"><table><thead><tr>')
    out += [f"<th>{e(T[k])}</th>" for k in cols]
    out += [f"<th>{e(T['fits5'].format(s=num(s_alt, 0, lang)))}</th>" for s_alt in alts]
    out.append("</tr></thead><tbody>")
    for r in results:
        v = r["variant"]
        if not r["fits"]:
            out.append(f'<tr><td><span class="vid">{e(v.id)}</span><br><span class="muted">{e(v.text("title", lang))}</span></td>'
                       f'<td colspan="{len(cols) - 1 + len(alts)}" class="fail">{e(T["nofit"])}</td></tr>')
            continue
        est, A, q = r["estimate"], r["areas"], r["estimate"]["quantities"]
        pot = next((c.value for c in r["checks"] if c.label == coverage_label()), "").split(" ")[0]
        cut = next((c.value for c in r["checks"] if c.label == ratio_label()), "")
        fails = sum(1 for c in r["checks"] if c.status == "fail")
        lv = "+".join(T["lv"][x] for x in v.levels)
        price = (f'<td class="n">{amount(est["total"])}<br><span class="muted">{e(T["shell"])} {amount(est["shell"])} · '
                 f'{e(T["grey"])} {amount(est["grey"])}</span></td>'
                 f'<td class="n">{money(est["total"] / max(A["total"], 1), lang)}</td>'
                 f'<td class="n">{e(T["weeks_v"].format(w=round(est["days"] / 5)))}</td>' if est["priced"] else
                 f'<td class="n">{amount(est["rough"][0])} – {amount(est["rough"][1])}</td>' + "<td>–</td>" * 2 if est.get("rough") else "<td>–</td>" * 3)
        row = (f'<tr><td><a class="vid" href="#{e(v.id)}">{e(v.id)}</a>{frozen_tag(v, lang)}{shortlist_tag(v, house, lang)}<br><span class="muted">{e(v.text("title", lang))}</span></td>'
               f'<td>{lv}</td><td class="n">{v.data["persons"]}</td>'
               f'<td class="n">{num(v.W, 2, lang)} × {num(v.L, 2, lang)} m</td>'
               f'<td class="n">{num(q["footprint_total"], 0, lang)} m²</td><td class="n">{num(A["total"], 1, lang)} m²</td>'
               f'<td class="n">{e(tr(pot, lang))}</td><td class="n">{e(tr(cut, lang))}</td>'
               f'<td class="n"><span class="pill {"ok" if fails == 0 else "fail"}">{fails}</span></td>' + price)
        for s_alt in alts:
            fits = next((c.value == "yes" for c in r["checks"] if c.label.startswith(f"Still fits with a {s_alt:.0f} m")), False)
            row += f'<td class="{"ok" if fits else "warn"}">{e(T["yes"] if fits else T["no"])}</td>'
        out.append(row + "</tr>")
    out.append("</tbody></table></div></section>")

    # all variants side by side: materials and labour for each stage
    fit = [r for r in results if r["fits"]]
    if fit and fit[0]["estimate"]["priced"]:
        m = amount
        out.append(f'<section><h2>{e(T["stages_title"])}</h2><p class="note">{e(T["labour_note"])}</p>'
                   f'<div class="wrap"><table><thead><tr><th>{e(T["stage_col"])}</th><th></th>')
        out += [f'<th class="n"><a class="vid" href="#{e(r["variant"].id)}">{e(r["variant"].id)}</a></th>' for r in fit]
        out.append("</tr></thead><tbody>")
        rows = [(T["materials"], "materials", ""), (T["labour"], "labour", ""), (T["stage_sub"], "total", "sub"),
                (T["cumulative_short"], "cumulative", "cum")]
        for i, st0 in enumerate(fit[0]["estimate"]["stages"]):
            nm = st0["name"].get(lang, st0["name"]["en"])
            for j, (lab, key, cls) in enumerate(rows):
                head = f'<td rowspan="{len(rows)}"><b>{e(nm)}</b></td>' if j == 0 else ""
                out.append(f'<tr class="{cls}">{head}<td>{e(lab)}</td>'
                           + "".join(f'<td class="n">{m(r["estimate"]["stages"][i][key])}</td>' for r in fit) + "</tr>")
        for j, (lab, key) in enumerate(((T["materials"], "materials"), (T["labour"], "labour"), (T["total"], "total"))):
            head = f'<td rowspan="3"><b>{e(T["total"])}</b></td>' if j == 0 else ""
            out.append(f'<tr class="{"tot" if j == 0 else ("sub" if key == "total" else "")}">{head}<td>{e(lab)}</td>'
                       + "".join(f'<td class="n">{m(r["estimate"][key])}</td>' for r in fit) + "</tr>")
        out.append("</tbody></table></div></section>")

    out.append(f'<section class="sheet"><div class="sheet-head"><h2>{e(T["site"])}</h2></div>'
               f'<div class="figs"><figure><img src="00_site.svg" alt="{e(T["site"])}"></figure></div></section>')

    # one sheet per variant
    for r in results:
        v = r["variant"]
        out.append(f'<section class="sheet" id="{e(v.id)}"><div class="sheet-head"><span class="vid">{e(v.id)}</span>'
                   f'<h2>{e(v.text("title", lang))}</h2>{frozen_tag(v, lang)}{shortlist_tag(v, house, lang)}</div>')
        if v.text("summary", lang):
            out.append(f"<p>{e(v.text('summary', lang))}</p>")
        if not r["fits"]:
            out.append(f'<p class="fail">{e(T["nofit"])}</p></section>')
            continue
        est, A, q = r["estimate"], r["areas"], r["estimate"]["quantities"]
        facts = [(T["body"], f"{num(v.W, 2, lang)} × {num(v.L, 2, lang)} m"),
                 (T["usable"], f"{num(A['total'], 1, lang)} m²"),
                 (T["footprint"], f"{num(q['footprint_total'], 0, lang)} m²")]
        if est["priced"]:
            facts += [(T["grey_cost"], amount(est["grey"])), (T["cost"], amount(est["total"])),
                      (T["weeks"], T["weeks_v"].format(w=round(est["days"] / 5)))]
        out.append('<dl class="facts">' + "".join(f"<div><dt>{e(a)}</dt><dd>{e(b)}</dd></div>" for a, b in facts) + "</dl>")
        if r["files"].get("deviz"):
            out.append(f'<p><a href="{e(r["files"]["deviz"])}">{e(T["deviz"])} →</a></p>')
        if r["files"].get("tamplarie"):          # documentation of the shortlisted variants
            dx = ", ".join(f'<code>plans/{e(r["files"][f"{k}_dxf"])}</code>' for k in v.levels if f"{k}_dxf" in r["files"])
            out.append(f'<p><a href="{e(r["files"]["tamplarie"])}">{e(T["joinery"])} →</a> · '
                       f'{e(T["dxf"])} {dx}</p>')
        figs = [(r["files"][k], t(k, lang)) for k in v.levels]
        figs += [(r["files"][f"{k}_dims"], t(f"fig.{k}_dims", lang)) for k in v.levels if f"{k}_dims" in r["files"]]
        figs += [(r["files"]["placement"], T["placement"])]
        figs += [(r["files"][k], t(f"fig.{k}", lang)) for k in ("roof", "access", "section", "elev_N", "elev_W", "elev_S", "elev_E")
                 if k in r["files"]]
        out.append('<div class="figs">' + "".join(
            f'<figure><img src="{e(src)}" alt="{e(cap)}" loading="lazy"><figcaption>{e(cap)}</figcaption></figure>'
            for src, cap in figs) + "</div>")
        open_ = sum(1 for c in r["checks"] if c.limit == "not checked")
        ok = sum(1 for c in r["checks"] if c.status in ("ok", "info") and c.limit != "not checked")
        out.append(f'<details><summary>{e(T["checks"].format(ok=ok, n=len(r["checks"])))}{e(T["open"].format(k=open_)) if open_ else ""}</summary><div class="wrap"><table>'
                   f'<thead><tr><th></th><th>{e(T["item"])}</th><th>{e(T["value"])}</th><th>{e(T["limit"])}</th>'
                   f'<th>{e(T["note"])}</th></tr></thead><tbody>')
        group = None
        for c in r["checks"]:
            if c.group != group:
                group = c.group
                out.append(f'<tr class="grp"><td colspan="5">{e(t(group, lang))}</td></tr>')
            out.append(f'<tr><td><span class="pill {c.status}">{e(T["status"][c.status])}</span></td><td>{e(tr(c.label, lang))}</td>'
                       f'<td>{e(tr(c.value, lang))}</td><td>{e(tr(c.limit, lang))}</td><td class="muted">{e(tr(c.note, lang))}</td></tr>')
        out.append("</tbody></table></div></details>")
        if not est["priced"]:
            out.append(f'<p class="note">{e(T["rough"].format(a=amount(est["rough"][0]), b=amount(est["rough"][1])) if est.get("rough") else T["unpriced"])}</p></section>')
            continue
        ni = est.get("not_included", {})
        ni = ni.get(lang) or ni.get("en") or []
        out.append(f'<details><summary>{e(T["estimate"])} · {amount(est["total"])}</summary>'
                   f'<p class="note">{e(T["labour_note"])} {e(T["not_incl"].format(x=", ".join(ni)))}</p><div class="wrap"><table>'
                   f'<thead><tr><th>{e(T["item"])}</th><th class="n">{e(T["materials"])}</th><th class="n">{e(T["labour"])}</th>'
                   f'<th class="n">{e(T["total_col"])}</th></tr></thead><tbody>')
        m = amount
        for st in est["stages"]:
            nm = st["name"].get(lang, st["name"]["en"])
            inc = st["includes"].get(lang, st["includes"]["en"])
            wk = T["weeks_v"].format(w=max(1, round(st["days"] / 5)))
            out.append(f'<tr class="grp"><td colspan="4">{e(nm)} · {e(wk)}</td></tr>'
                       f'<tr><td colspan="4" class="inc">{e(inc)}</td></tr>')
            for ln in est["lines"]:
                if ln["stage"] == st["id"]:
                    out.append(f'<tr><td>{e(tr(ln["name"], lang))}</td><td class="n">{m(ln["materials"])}</td>'
                               f'<td class="n">{m(ln["labour"])}</td><td class="n">{m(ln["materials"] + ln["labour"])}</td></tr>')
            out.append(f'<tr class="sub"><td>{e(T["stage_sub"])}</td><td class="n">{m(st["materials"])}</td>'
                       f'<td class="n">{m(st["labour"])}</td><td class="n">{m(st["total"])}</td></tr>'
                       f'<tr class="cum"><td>{e(T["cumulative"].format(stage=nm))}</td><td></td><td></td>'
                       f'<td class="n">{m(st["cumulative"])}</td></tr>')
        out.append(f'<tr class="tot"><td>{e(T["total"])}</td><td class="n">{m(est["materials"])}</td>'
                   f'<td class="n">{m(est["labour"])}</td><td class="n">{m(est["total"])}</td></tr>'
                   "</tbody></table></div></details></section>")
    out.append("</main>")
    return "".join(out)


def wrap_document(fragment, lang, title=None):
    """A standalone HTML document for opening the report locally."""
    head = f"<title>{htmlmod.escape(title)}</title>" if title else ""
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">{head}</head>'
            f"<body>{fragment}</body></html>")
