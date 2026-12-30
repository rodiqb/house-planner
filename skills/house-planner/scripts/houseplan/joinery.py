"""Joinery schedule ("tabel de tâmplărie"): one line per opening code (F windows, U exterior
doors, UI interior doors), with the opening size, sill, how it opens, how many and where — the codes are those of the
dimensioned plan and of the DXF. A page for people and a CSV for offers."""
import csv
import html
import io

from . import plan_model as PM
from .i18n import num, pick


def title(lang):
    return pick(lang, "Tâmplărie", "Joinery")


def rows(v, lang="ro"):
    return PM.schedule(v, PM.gaps(v), lang)


def csv_text(v, lang="ro"):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(pick(lang, ["cod", "tip", "latime_cm", "inaltime_cm", "parapet_cm", "deschidere", "bucati", "unde"],
                    ["code", "type", "width_cm", "height_cm", "sill_cm", "opening", "count", "where"]))
    for r in rows(v, lang):
        w.writerow([r["code"], r["what"], round(r["w"] * 100), round(r["h"] * 100),
                    "" if r["sill"] is None else round(r["sill"] * 100), r["opening"], r["count"], "; ".join(r["where"])])
    return buf.getvalue()


def page(v, title, lang="ro", dims_files=(), dxf_files=(), csv_file=None):
    """HTML fragment (wrapped by report.wrap_document): the schedule, totals, links to the drawings that carry the
    codes, and the notes a builder needs before ordering."""
    e = html.escape
    L = lambda ro, en: pick(lang, ro, en)
    rs = rows(v, lang)
    win = [r for r in rs if r["code"].startswith("F")]
    ext = [r for r in rs if r["code"].startswith("U") and not r["code"].startswith("UI")]
    inn = [r for r in rs if r["code"].startswith("UI")]
    glass = sum(r["w"] * r["h"] * r["count"] for r in win) + sum(r["w"] * r["h"] * r["count"] for r in ext
                                                                    if r["glazed"])
    out = [f'<header class="titleblock"><div class="kicker">{L("Tabel de tâmplărie", "Window and door schedule")}</div><h1>{e(title)}</h1>'
           '<p class="muted">' + L('Codurile sunt cele de pe planul cotat și din DXF. Dimensiunile sunt ale golului din zidărie '
                                   '(lățime × înălțime, în cm); parapetul este înălțimea de la pardoseala finită până la golul ferestrei.',
                                   'The codes are those of the dimensioned plan and of the DXF: F windows, U exterior doors, UI interior doors. '
                                   'Sizes are those of the opening in the wall (width × height, in cm); the sill is measured from the finished floor.')
           + '</p>']
    links = [f'<a href="{e(f)}">{L("plan cotat", "dimensioned plan")} →</a>' for f in dims_files]
    links += [f'<a href="{e(f)}">DXF ({e(f.rsplit("_", 1)[-1].split(".")[0])}) →</a>' for f in dxf_files]
    if csv_file:
        links.append(f'<a href="{e(csv_file)}">{L("tabel CSV (pentru oferte)", "CSV table (for offers)")} →</a>')
    if links:
        out.append('<p>' + " · ".join(links) + "</p>")
    out.append("</header>")
    out.append('<dl class="facts">'
               f'<div><dt>{L("Ferestre", "Windows")}</dt><dd>{sum(r["count"] for r in win)} {L("buc.", "pcs")}</dd></div>'
               f'<div><dt>{L("Uși exterioare", "Exterior doors")}</dt><dd>{sum(r["count"] for r in ext)} {L("buc.", "pcs")}</dd></div>'
               f'<div><dt>{L("Uși interioare", "Interior doors")}</dt><dd>{sum(r["count"] for r in inn)} {L("buc.", "pcs")}</dd></div>'
               f'<div><dt>{L("Suprafață vitrată", "Glazed area")}</dt><dd>{num(glass, 1, lang)} m²</dd></div></dl>')
    head = L("<tr><th>Cod</th><th>Tip</th><th class=n>Lățime</th><th class=n>Înălțime</th><th class=n>Parapet</th>"
             "<th>Deschidere</th><th class=n>Buc.</th><th>Unde</th></tr>",
             "<tr><th>Code</th><th>Type</th><th class=n>Width</th><th class=n>Height</th><th class=n>Sill</th>"
             "<th>Opening</th><th class=n>Pcs</th><th>Where</th></tr>")
    out.append(f'<div class="wrap"><table><thead>{head}</thead><tbody>')
    for group, label in ((win, L("Ferestre", "Windows")), (ext, L("Uși exterioare", "Exterior doors")),
                         (inn, L("Uși interioare", "Interior doors"))):
        if not group:
            continue
        out.append(f'<tr class="grp"><td colspan="8">{label}</td></tr>')
        for r in group:
            out.append(f'<tr><td><b>{e(r["code"])}</b></td><td>{e(r["what"])}</td>'
                       f'<td class=n>{round(r["w"] * 100)}</td><td class=n>{round(r["h"] * 100)}</td>'
                       f'<td class=n>{"" if r["sill"] is None else round(r["sill"] * 100)}</td>'
                       f'<td>{e(r["opening"])}</td><td class=n>{r["count"]}</td>'
                       f'<td>{"<br>".join(e(w) for w in r["where"])}</td></tr>')
    out.append("</tbody></table></div>")
    out.append(L('<h2>Înainte de comandă</h2><ul>'
               '<li>Tâmplăria se comandă după măsurătoarea golurilor pe șantier, nu după plan: golul real diferă de '
               'cel desenat cu câțiva centimetri.</li>'
               '<li>Ferestrele exterioare: profil PVC sau lemn stratificat, geam termoizolant triplu (casele noi trebuie '
               'să fie nZEB); la băi și WC fără fereastră, ventilație mecanică.</li>'
               '<li>„Oscilobatantă” = se deschide și se rabatează; ferestrele fixe nu se deschid (se curăță din afară sau '
               'de pe prispă).</li>'
               '<li>Ușile interioare: înălțimea standard a golului 210 cm (foaie 203 cm, toc reglabil după grosimea '
               'peretelui: 12 cm compartimentări, 25 cm pereți de rezistență).</li></ul>',
               '<h2>Before ordering</h2><ul>'
               '<li>Windows and doors are ordered after measuring the openings on site, not from the plan: the real opening differs from the '
               'drawn one by a few centimetres.</li>'
               '<li>Glazing, thermal and safety requirements are those of the place: ask the supplier and the designer. Bathrooms and WCs without '
               'a window need mechanical ventilation.</li>'
               '<li>Fixed windows do not open: they are cleaned from outside or from the porch.</li>'
               '<li>Interior doors: check the usual opening height and frame sizes of the local makers for each wall thickness.</li></ul>'))
    return "".join(out)
