"""Timber-frame version of a model's detailed estimate, next to the masonry one ("cât ar costa
din lemn cu rigips"; local team on site, rendered facade, nZEB, foundation on pads).

    python <skill>/scripts/deviz_lemn.py houses/<house> <ID>

Writes plans/<ID>_deviz_lemn_cuzineti.html (timber frame, pads and a timber ground floor),
plans/<ID>_deviz_lemn_placa.html (timber frame on the masonry model's strip footings and ground slab) and
plans/<ID>_lemn_vs_caramida.html (the three side by side, per stage). Same plan, roof, windows, installations and
finishes as the masonry model; prices and norms in rules/ro/materials.yaml (timber items marked with their sources)."""
import html
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from houseplan import cost as CO  # noqa: E402
from houseplan import region  # noqa: E402
from houseplan import deviz as DV  # noqa: E402
from houseplan import report as RP  # noqa: E402
from houseplan.variant import Variant  # noqa: E402

STAGES = (("rosu", "La roșu"), ("gri", "La gri"), ("alb", "La alb"), ("cheie", "La cheie"))
INTRO = {
    "pads": "Varianta din lemn pe cuzineți: structură de lemn C24 făcută pe șantier de o echipă locală (montanți 5×15 la "
            "62,5 cm, OSB 12 mm, vată 15 cm, polistiren 10 cm și tencuială la exterior — aceeași fațadă), gips-carton la "
            "interior, compartimentări 5×10 cu vată și gips-carton pe ambele fețe; izolare nZEB. Fundație pe cuzineți de "
            "beton sub adâncimea de îngheț, pardoseală de lemn izolată cu 20 cm de vată, spațiu ventilat dedesubt, prispa "
            "din scânduri de terasă. Acoperișul, ferestrele, instalațiile și finisajele sunt ca la varianta din cărămidă.",
    "strip": "Varianta din lemn pe placă: aceeași structură de lemn și gips-carton ca varianta pe cuzineți, așezată pe "
             "fundația continuă și placa pe sol ale variantei din cărămidă (fără tencuieli interioare; șapă peste placă).",
}


def totals(B):
    out = {}
    for ln in B.lines:
        m, lab, t = DV._value(ln, B.fx)
        d = out.setdefault(ln["stage"], [0.0, 0.0, 0.0])
        d[0] += m
        d[1] += lab
        d[2] += t
    return out, sum(ln["days"] for ln in B.lines)


def money(x):
    return f"{x:,.0f}".replace(",", ".")


def main(house, vid):
    H = Path(house).resolve()
    region.use(H, yaml.safe_load((H / "house.yaml").read_text(encoding="utf-8")))
    if not (region.load("materials") and region.load("costs")):
        sys.exit("This comparison needs the place's materials.yaml and costs.yaml, in the Romanian format (rules/ro/).")
    v = Variant.load(H / "variants" / f"{vid}.yaml")
    est = CO.estimate(v)
    title = f"{vid} — {v.text('title', 'ro')}"
    bills = {"caramida": DV.bill(v), "cuzineti": DV.bill(v, "timber", "pads"), "placa": DV.bill(v, "timber", "strip")}
    files = {"caramida": f"{vid}_deviz.html", "cuzineti": f"{vid}_deviz_lemn_cuzineti.html",
             "placa": f"{vid}_deviz_lemn_placa.html"}
    for key, fnd in (("cuzineti", "pads"), ("placa", "strip")):
        (H / "plans" / files[key]).write_text(RP.wrap_document(
            DV.page(v, est, title + (" — din lemn, pe cuzineți" if fnd == "pads" else " — din lemn, pe placă"),
                    B=bills[key], intro=INTRO[fnd]), "ro", f"Deviz lemn {vid}"), encoding="utf-8")
    names = {"caramida": "Cărămidă (ca acum)", "cuzineti": "Lemn, pe cuzineți", "placa": "Lemn, pe placă"}
    tot = {k: totals(B) for k, B in bills.items()}
    e = html.escape
    rows = []
    for sid, sname in STAGES:
        cells = []
        for k in bills:
            cum = sum(tot[k][0][s][2] for s, _ in STAGES[:[x for x, _ in STAGES].index(sid) + 1])
            cells.append(f"<td class=n>{money(tot[k][0][sid][2])} €</td><td class=n><b>{money(cum)} €</b></td>")
        rows.append(f"<tr><td>{sname}</td>{''.join(cells)}</tr>")
    base = sum(tot["caramida"][0][s][2] for s, _ in STAGES)
    diff = "".join(
        f"<li><b>{e(names[k])}</b>: {money(sum(tot[k][0][s][2] for s, _ in STAGES))} € la cheie "
        f"({'−' if sum(tot[k][0][s][2] for s, _ in STAGES) < base else '+'}"
        f"{money(abs(sum(tot[k][0][s][2] for s, _ in STAGES) - base))} € față de cărămidă), "
        f"~{money(tot[k][1])} zile-om de manoperă — <a href=\"{files[k]}\">deviz detaliat →</a></li>"
        for k in bills)
    head = "".join(f"<th class=n>{e(names[k])}<br>etapa</th><th class=n>cumulat</th>" for k in bills)
    frag = f"""<header class="titleblock"><div class="kicker">Comparație sistem constructiv</div>
<h1>{e(vid)}: din lemn cu gips-carton sau din cărămidă</h1>
<p class="muted">Același plan, același acoperiș, aceleași ferestre, instalații și finisaje simple; se schimbă doar pereții
și fundația. Toate trei sunt calculate la fel (deviz pe materiale și zile de manoperă, prețuri 2026, curs 5,35 lei/€),
deci se pot compara între ele. Pe pagina modelului costul apare calculat altfel (prețuri medii pe m²).</p></header>
<ul>{diff}</ul>
<div class="wrap"><table><thead><tr><th>Etapa</th>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<h2>Ce se schimbă la casa din lemn</h2><ul>
<li>Pereții se ridică mult mai repede (o echipă de 3 face structura și OSB-ul în 1–2 săptămâni), fără timp de uscare
pentru tencuieli; casa e mai ușoară, ceea ce ajută la cutremur, dar ancorarea de fundație o calculează inginerul.</li>
<li>Pe cuzineți: pardoseala e cu ~0,25 m mai sus (o treaptă în plus la intrare și la prispă), spațiul de dedesubt se
aerisește și se protejează contra rozătoarelor; sub gresie (băi, WC, bucătărie, camera tehnică) vin plăci de ciment.</li>
<li>Gips-cartonul nu ține mobilier greu oriunde: dulapurile de bucătărie și obiectele suspendate se prind în montanți
sau pe plăci OSB puse dedesubt (de prevăzut din proiect).</li>
<li>Prețurile la lemn (C24 uscat), OSB, vată și gips-carton sunt de la Lemn Depo, Hornbach și Dedeman (2026); restul
sunt estimări marcate în deviz. Manopera e la 450 / 280 lei pe zi (meseriaș / ajutor), ca la cărămidă.</li>
<li>De confirmat cu inginerul: dimensiunile montanților și ale grinzilor, numărul și mărimea cuzineților (aici 0,6 × 0,6 m,
la 2 m pe linii la 3 m), contravântuirea pereților și ancorele.</li></ul>"""
    (H / "plans" / f"{vid}_lemn_vs_caramida.html").write_text(RP.wrap_document(frag, "ro", f"Lemn vs cărămidă {vid}"),
                                                              encoding="utf-8")
    for k in bills:
        print(f"{names[k]:20} " + "  ".join(f"{s} {money(tot[k][0][s][2])}" for s, _ in STAGES)
              + f"  total {money(sum(tot[k][0][s][2] for s, _ in STAGES))} €  days {tot[k][1]:.0f}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
