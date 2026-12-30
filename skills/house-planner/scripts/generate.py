"""Generate all variants of a house: placement on the plot, plans, checks, cost, comparison report.

Usage:
  python generate.py <house_dir> [--street-setback 3] [--check-street-setbacks 5] [--lang ro] [--only ID]

--street-setback          overrides site.yaml › urban_rules.setback_street_m (minimum distance from the street)
--check-street-setbacks   other street setbacks to test, comma-separated (reported as "still fits?")
--lang                    language of drawings and report (default: house.yaml › language, else en)
"""
import argparse
import hashlib
import json
import pickle
import shutil
import sys
from pathlib import Path

import yaml
from shapely.geometry import LineString
from shapely.ops import nearest_points

sys.path.insert(0, str(Path(__file__).resolve().parent))
from houseplan import checks as CH          # noqa: E402
from houseplan import region                # noqa: E402
from houseplan import cost as CO            # noqa: E402
from houseplan import report as RP          # noqa: E402
from houseplan.i18n import num, t           # noqa: E402
from houseplan.render_plan import render_level  # noqa: E402
from houseplan import deviz as DV  # noqa: E402
from houseplan import dxf as DX  # noqa: E402
from houseplan import joinery as JN  # noqa: E402
from houseplan import render_roof as RR  # noqa: E402
from houseplan import render_views as RV  # noqa: E402
from houseplan import vehicle as VH  # noqa: E402
from houseplan.site import Site, place      # noqa: E402
from houseplan.site_svg import render as render_site  # noqa: E402
from houseplan.variant import Variant       # noqa: E402


def frange(a, b, step):
    out, x = [], a
    while x <= b + 1e-9:
        out.append(round(x, 3))
        x += step
    return out


def need_for(site, house, street):
    """Least distances to the boundaries, by the code's sides (site.facing): the owner's wishes, else the plot's rules, else the place's."""
    pl = house.get("placement") or {}
    side = (site.rules.get("setback_sides_m") or {}).get("with_windows")
    if side is None:
        side = (region.load("boundaries") or {}).get("window_view_parallel_min_m")
    left, right = site.facing("west"), site.facing("east")
    first = lambda *vals: next((x for x in vals if x is not None), None)
    need = {"street": street, "rear": site.rules.get("setback_rear_m", 0) or 0,
            "west": first(pl.get(f"{left}_clear_m"), pl.get(f"{left}_distance_m"), side),
            "east": first(pl.get(f"{right}_distance_m"), pl.get(f"{right}_clear_m"), side)}
    if None in need.values():
        sys.exit("Setbacks not known: ask the local authority and fill in site.yaml › urban_rules (setback_street_m, setback_sides_m). "
                 "Nothing is placed with a guessed setback.")
    return need


def find_placement(site, v, need, east_target):
    spec = v.data.get("placement") or {}
    axis = site.bearing_deg()
    bearings = spec.get("bearings") or frange(axis - 12, axis + 12, 0.5)
    # the roof edge (gutter included) may also have to keep a distance from a boundary
    roof_need = site.eave_need()
    return place(site, v.clearance_outline(), need, spec.get("target_along", 0.0), bearings,
                 east_target=east_target, step=0.25,
                 roof_local=v.roof_outline(site.rules.get("gutter_projection_m", 0.15)), roof_need=roof_need)


def access_checks(ar, v, pl, site, strip_need=2.5, art=None):
    from houseplan.checks import Check
    c = dict(ar["cases"])
    g = "grp.access"
    lane = lambda p: (p[0][0], p[0][1]) if p else None
    def note(p):
        if not p:
            return ""
        side, ln = lane(p)
        return f"coming from the {site.facing(side)}" + ("; the turn starts from the far side of the street" if ln == "wide" else "")
    out = [Check(g, f"Car from the street to the back yard ({site.facing('west')} strip)", "yes" if c.get("back_yard") else "no", "yes",
                 "ok" if c.get("back_yard") else "fail", note(c.get("back_yard"))),
           Check(g, f"Parking in the {site.facing('west')} strip, by the house", "yes" if c.get("park_strip") else "no", "yes",
                 "ok" if c.get("park_strip") else "warn", note(c.get("park_strip"))),
           Check(g, "Parking in the front yard, along the street", "yes" if c.get("park_front") else "no", "yes",
                 "ok" if c.get("park_front") else "warn", note(c.get("park_front")))]
    dirs = ar.get("directions") or {}
    if dirs:
        both = [site.facing(d) for d in ("west", "east") if dirs.get(d)]
        out.append(Check(g, "Entering the gate from both directions of the street", ", ".join(both) or "none",
                         f"{site.facing('west')}, {site.facing('east')}", "ok" if len(both) == 2 else "warn",
                         "" if len(both) == 2 else "from the other direction: turn around or reverse in"))
    steps = [o for o, _, _ in v.door_steps() if o.side == "W"]
    out.append(Check(g, f"Narrowest point of the {site.facing('west')} strip", f"{ar['strip_min']:.2f} m", f"≥ {strip_need:.2f} m",
                     "ok" if ar["strip_min"] >= strip_need - 5e-3 else "fail",
                     "free width next to the house, door steps included" if steps else "free width next to the house"))
    if art is not None:
        ct = dict(art["cases"])
        tb = ct.get("back_yard")
        m = art.get("manoeuvre")
        if tb and m is not None:
            why = ("forward, using the whole street width (no traffic)" if m == 0 else
                   f"with {m} change(s) of direction (backing in), using the whole street width (no traffic)")
        elif tb:
            why = note(tb)
        else:
            why = ("not even backing in, with the street free" if not ct.get("park_strip") else
                   "it gets into the strip but not past the house")
            if art.get("eave_limit") is not None:
                why += (f"; the eave at {art['eave_limit']:.2f} m is lower than the truck ({VH.TRUCK['height']:.2f} m "
                        "+ 0.10 m), so the strip only counts from the gutter edge")
        # the truck may manoeuvre (forward and reverse) on a free street; the street width is an assumption
        out.append(Check(g, "Small truck (firewood, rubble) to the back yard", "yes" if tb else "no", "yes",
                         "ok" if tb else "warn", VH.TRUCK["name"] + "; " + why))
    return out


def access_svg(site, v, pl, ar, title, lang, art=None):
    acc = ar["access"]
    zones = []
    tb = dict(art["cases"]).get("back_yard") if art else None
    if tb:                                    # the truck's swept path, under the car's
        sw = art["access"].swept(tb[2])
        for part in getattr(sw, "geoms", [sw]):
            zones.append((part, "#e6dcf2", "#7d4fb0", t("access.truck", lang)))
            break
    cols = {"back_yard": ("#f6d5d1", "#c0392b"), "park_front": ("#fbe6c8", "#c27c0e")}
    for name in ("back_yard", "park_front"):
        p = dict(ar["cases"]).get(name)
        if p:
            sw = acc.swept(p[2])
            for part in getattr(sw, "geoms", [sw]):
                zones.append((part, cols[name][0], cols[name][1], t(f"access.{name}", lang)))
                break
    overlays = [{"coords": list(acc.house.exterior.coords), "fill": "#ead9bd", "stroke": "#8a6d45", "sw": 1},
                {"coords": list(pl.poly(list(v.body().exterior.coords)).exterior.coords), "fill": "#f2c48d",
                 "stroke": "#8a4b0f", "label": v.id}]
    for name, col in (("park_strip", "#c0392b"), ("park_front", "#c27c0e")):
        p = dict(ar["cases"]).get(name)
        if p:
            overlays.append({"coords": list(VH.car_polygon(*p[2][-1] if name != "park_strip" else p[2][-1]).exterior.coords),
                             "fill": "#ffffff", "stroke": col, "sw": 2, "label": t("access.car", lang)})
    gate = LineString([acc.at(acc.gate[0], 0), acc.at(acc.gate[1], 0)]).buffer(0.18, cap_style=2)
    overlays.append({"coords": list(gate.exterior.coords), "fill": "#2e8b57", "stroke": "#1d5e3a", "sw": 1})
    if acc.meter is not None:
        overlays.append({"coords": list(acc.meter.exterior.coords), "fill": "#e67e22", "stroke": "#a04000", "sw": 1})
    pp = VH.ped_path(site, v, pl, acc)
    if pp:
        walk = LineString(pp).buffer(0.45, cap_style=2, join_style=2)
        for part in getattr(walk, "geoms", [walk]):
            zones.append((part, "#d6e6f5", "#2c6fa8", t("access.walk", lang)))
            break
        pg = LineString([acc.at(acc.ped_gate[0], 0), acc.at(acc.ped_gate[1], 0)]).buffer(0.18, cap_style=2)
        overlays.append({"coords": list(pg.exterior.coords), "fill": "#2c6fa8", "stroke": "#1b4a73", "sw": 1})
    sub = t("access_sub", lang, car=VH.CAR["name"]) + (" · " + t("access.truck_legend", lang) if tb else "")
    return render_site(site, t("access_title", lang, v=title), lang, zones=zones, overlays=overlays, subtitle=sub)


def summarise(results):
    """The short machine-readable summary of each variant (variants.json)."""
    return [{"id": r["variant"].id, "fits": r["fits"],
             "usable_m2": round(r["areas"]["total"], 1) if r["fits"] else None,
             "cost": round(r["estimate"]["total"]) if r["fits"] and r["estimate"]["priced"] else None, "currency": region.currency(),
             "cost_by_stage": {st["id"]: {"materials": round(st["materials"]), "labour": round(st["labour"]),
                                          "cumulative": round(st["cumulative"])} for st in r["estimate"]["stages"]}
             if r["fits"] and r["estimate"]["priced"] else None,
             "failed": [c.label for c in r.get("checks", []) if c.status == "fail"]} for r in results]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("house")
    ap.add_argument("--street-setback", type=float)
    ap.add_argument("--check-street-setbacks", default="")
    ap.add_argument("--lang")
    ap.add_argument("--only")
    ap.add_argument("--no-cache", action="store_true", help="recompute every variant")
    a = ap.parse_args()

    hdir = Path(a.house)
    house = yaml.safe_load((hdir / "house.yaml").read_text(encoding="utf-8"))
    region.use(hdir, house)
    lang = a.lang or house.get("language") or "en"
    overrides = {"setback_street_m": a.street_setback} if a.street_setback is not None else {}
    site = Site.load(hdir, overrides)
    street = site.rules.get("setback_street_m")
    alts = [float(x) for x in a.check_street_setbacks.split(",") if x.strip()]
    out = hdir / "plans"
    out.mkdir(exist_ok=True)

    (out / "00_site.svg").write_text(render_site(site, t("site_title", lang, name=hdir.name), lang), encoding="utf-8")

    def process(v, out, geo=None):
        """Place, check, cost and draw one variant into the folder `out`; returns its result for the report.
        `geo` holds the slow part — the placement on the plot and the car and truck runs — when it can be reused;
        what is computed here is added to it."""
        geo = {} if geo is None else geo
        need = need_for(site, house, street)
        if "found" not in geo:
            found = find_placement(site, v, need, need["east"])
            relaxed = None
            if not found:
                # an older variant that the current rules no longer admit: still draw and cost it, placed with a
                # narrower west strip, and let the checks say what breaks
                for w in (2.5, 2.0):
                    found = find_placement(site, v, dict(need, west=w), need["east"])
                    if found:
                        relaxed = w
                        break
            alt = []
            for s_alt in (alts if found else []):
                n2 = dict(need, street=s_alt)
                alt.append((s_alt, find_placement(site, v, n2, need["east"]) is not None))
            geo.update(found=found, relaxed=relaxed, alt=alt)
        found, relaxed, alt = geo["found"], geo["relaxed"], geo["alt"]
        if not found:
            print(f"{v.id}: does NOT fit on the plot with street setback {street} m")
            return {"variant": v, "fits": False}
        pl, _ = found
        cks, A = CH.run(v, site, pl, house, need, alt)
        if relaxed:
            from houseplan.checks import Check
            cks.insert(0, Check("grp.place", "Fits on the plot with the current rules",
                                f"no — drawn with a {relaxed:.2f} m {site.facing('west')} strip", "yes", "fail"))
        est = CO.estimate(v)
        north = pl.north_in_house()
        title = f"{v.id} — {v.text('title', lang)}"
        files = {}
        for lvl in v.levels:
            f = out / f"{v.id}_{lvl}.svg"
            f.write_text(render_level(v, lvl, north, title, lang), encoding="utf-8")
            files[lvl] = f.name
        if v.id in (house.get("shortlist") or {}):           # for the builder and the architect:
            dims_f, dxf_f = [], []                              # dimensioned plans, DXF, joinery schedule
            for lvl in v.levels:
                f = out / f"{v.id}_{lvl}_cotat.svg"
                f.write_text(render_level(v, lvl, north, f"{v.id} — {t(f'fig.{lvl}_dims', lang)}", lang, mode="dims"),
                             encoding="utf-8")
                files[f"{lvl}_dims"] = f.name
                dims_f.append(f.name)
                f = out / f"{v.id}_{lvl}.dxf"
                with open(f, "w", encoding="cp1250", newline="\r\n") as fh:
                    fh.write(DX.plan_dxf(v, lvl, lang))
                files[f"{lvl}_dxf"] = f.name
                dxf_f.append(f.name)
            f = out / f"{v.id}_tamplarie.csv"
            f.write_text(JN.csv_text(v, lang), encoding="utf-8-sig")
            files["tamplarie_csv"] = f.name
            f = out / f"{v.id}_tamplarie.html"
            f.write_text(RP.wrap_document(JN.page(v, f"{v.id} — {v.text('title', lang)}", lang, dims_f, (),
                                                  files["tamplarie_csv"]), lang, f"{JN.title(lang)} {v.id}"), encoding="utf-8")
            files["tamplarie"] = f.name
        if v.has_wings() and est["priced"] and region.load("materials"):     # a detailed bill, where the place has unit prices
            f = out / f"{v.id}_deviz.html"
            f.write_text(RP.wrap_document(DV.page(v, est, f"{v.id} — {v.text('title', lang)}", lang=lang), lang,
                                          f"Deviz {v.id}"), encoding="utf-8")
            files["deviz"] = f.name
        roof_svg = RR.roof_plan(v, north, title, lang)          # winged bodies only: the roof seen from above
        if roof_svg:
            f = out / f"{v.id}_roof.svg"
            f.write_text(roof_svg, encoding="utf-8")
            files["roof"] = f.name
        zone = site.zone(need)
        fp = pl.poly(list(v.footprint().exterior.coords)) if v.footprint().geom_type == "Polygon" \
            else pl.poly(list(v.clearance_outline().exterior.coords))
        body = pl.poly(list(v.body().exterior.coords))
        zl = t("zone_house", lang, left=t(f"side.{site.facing('west')}", lang), right=t(f"side.{site.facing('east')}", lang), w=need["west"], e=need["east"], s=need["street"], r=need["rear"], a=f"{zone.area:.0f}")
        # roof edge with the gutter (dashed) and its distance to each boundary that has a minimum for it
        roof = pl.poly(list(v.roof_outline(site.rules.get("gutter_projection_m", 0.15)).exterior.coords))
        dims = []
        for k in site.eave_need():
            a_, b_ = nearest_points(roof, site.side_geom(k))
            dims.append({"line": [(a_.x, a_.y), (b_.x, b_.y)], "label": f"{num(a_.distance(b_), 2, lang)} m"})
        svg = render_site(site, t("placement_title", lang, v=title), lang,
                          subtitle=t("site_sub", lang, area=site.data["area_m2"]) + " · " + t("roof_edge_legend", lang),
                          zones=[(zone, "#e3f0d8", "#3a7d2a", zl)],
                          overlays=[{"coords": list(roof.exterior.coords), "fill": "none", "stroke": "#4a6a8a", "sw": 1.2,
                                     "dash": "4,3"},
                                    {"coords": list(fp.exterior.coords), "fill": "#ead9bd", "stroke": "#8a6d45", "sw": 1},
                                    {"coords": list(body.exterior.coords), "fill": "#f2c48d", "stroke": "#8a4b0f",
                                     "label": v.id}] + dims)
        f = out / f"{v.id}_placement.svg"
        f.write_text(svg, encoding="utf-8")
        files["placement"] = f.name
        # car and pedestrian access from the street
        if site.data.get("street_frontage"):
            if "ar" not in geo:
                geo["ar"] = VH.simulate(site, v, pl)
                geo["art"] = VH.simulate(site, v, pl, car=VH.TRUCK, full=False)
            ar, art = geo["ar"], geo["art"]
            ar = dict(ar, strip_min=VH.strip_width(site, v, pl))    # cheap: always measured afresh
            f = out / f"{v.id}_access.svg"
            f.write_text(access_svg(site, v, pl, ar, title, lang, art), encoding="utf-8")
            files["access"] = f.name
            cks += access_checks(ar, v, pl, site, need["west"], art)
        # facades and a cross-section (through the loft hatch, or through the attic landing)
        for side in ("N", "W", "S", "E"):
            f = out / f"{v.id}_elev_{side}.svg"
            f.write_text(RV.elevation(v, side, title, lang), encoding="utf-8")
            files[f"elev_{side}"] = f.name
        h = v.data.get("attic_hatch")
        land = next((r.rect for r in v.rooms if r.type == "landing" and r.label != ""), None)
        y_cut = ((h["rect"][1] + h["rect"][3]) / 2 if h else ((land[1] + land[3]) / 2 if land else v.L / 2))
        f = out / f"{v.id}_section.svg"
        f.write_text(RV.section(v, y_cut, title, lang, need_h=(house.get("attic_hatch") or {}).get("headroom_m", 2.0)),
                     encoding="utf-8")
        files["section"] = f.name
        fails = [c for c in cks if c.status == "fail"]
        open_ = [c for c in cks if c.limit == "not checked"]
        print(f"{v.id}: placed (bearing {pl.bearing:.1f}°), usable {A['total']:.1f} m², "
              + (f"cost ~{est['total']:,.0f} {region.currency()}, " if est["priced"] else
                 f"roughly {est['rough'][0]:,.0f}-{est['rough'][1]:,.0f} {region.currency()}, " if est.get("rough") else "no prices for this place, ")
              + f"{len(fails)} failed checks"
              + (f", {len(open_)} not checked (rules/README.md)" if open_ else ""))
        for c in fails:
            print(f"   FAIL {c.label}: {c.value} (needs {c.limit})")
        return {"variant": v, "fits": True, "placement": pl, "checks": cks, "areas": A, "estimate": est, "files": files}


    # a variant is recomputed only when it, the site, the house, the options or the plugin changed: frozen and
    # untouched variants come from the cache (plans/.cache) together with their drawings
    plugin = Path(__file__).resolve().parent
    stamp = hashlib.sha256()
    for f_ in sorted(list(plugin.glob("*.py")) + list((plugin / "houseplan").glob("*.py")) +
                     list((plugin.parent / "rules").glob("*.yaml")) + region.files() +
                     [hdir / "site.yaml", hdir / "house.yaml"]):
        stamp.update(f_.read_bytes())
    stamp.update(repr((lang, street, alts, a.street_setback)).encode())
    cache_dir = out / ".cache"
    cache_dir.mkdir(exist_ok=True)
    # the slow part (placement, car and truck runs) has its own cache: it depends only on the site, the placement
    # rules, the code that places and drives, and the variant's shape — not on its rooms, furniture or texts, nor on
    # the drawings, checks or costs. Frozen variants always reuse it while their YAML stays the same.
    geo_code = hashlib.sha256()
    for f_ in (plugin / "houseplan" / "site.py", plugin / "houseplan" / "vehicle.py", plugin / "houseplan" / "variant.py",
               hdir / "site.yaml"):
        geo_code.update(f_.read_bytes())
    geo_code.update(repr((house.get("placement"), street, alts, a.street_setback)).encode())
    NOT_SHAPE = ("title", "summary", "furniture", "rooms", "frozen", "attic_hatch", "chimney", "stairs", "roof_windows")

    def shape_hash(v):
        d = {k: val for k, val in v.data.items() if k not in NOT_SHAPE}
        return hashlib.sha256(yaml.safe_dump(d, sort_keys=True).encode()).hexdigest()

    def cached(vp, out_dir):
        v = Variant.load(vp)
        key = hashlib.sha256(stamp.digest() + vp.read_bytes()).hexdigest()
        cf = cache_dir / f"{v.id}.pkl"
        if cf.exists() and not a.no_cache:
            try:
                k, r = pickle.loads(cf.read_bytes())
                if k == key and all((out_dir / f_).exists() for f_ in (r.get("files") or {}).values()):
                    print(f"{v.id}: unchanged (from the cache)")
                    return r
            except Exception:
                pass
        gf = cache_dir / f"{v.id}.geo.pkl"
        code, shape = geo_code.hexdigest(), shape_hash(v)
        geo = {}
        if gf.exists() and not a.no_cache:
            try:
                c_, s_, g_ = pickle.loads(gf.read_bytes())
                if s_ == shape and (c_ == code or v.data.get("frozen")):
                    geo = g_
                    print(f"{v.id}: placement and vehicle runs from the cache")
            except Exception:
                pass
        r = process(v, out_dir, geo)
        gf.write_bytes(pickle.dumps((code, shape, geo)))
        cf.write_bytes(pickle.dumps((key, r)))
        return r

    def page(r, out_dir):
        """A complete page for one variant (with its costs), next to its drawings."""
        frag = RP.render(hdir.name, house, site, [r], lang, street, alts)
        (out_dir / f"{r['variant'].id}.html").write_text(
            RP.wrap_document(frag, lang, f"{r['variant'].id} · {hdir.name}"), encoding="utf-8")

    results = []
    for vp in sorted((hdir / "variants").glob("*.yaml")):
        if a.only and Variant.load(vp).id != a.only:
            continue
        r = cached(vp, out)
        results.append(r)
        page(r, out)
    # archived variants: not in the report, but each keeps its own page (drawings in plans/archive)
    arch_dir = hdir / "variants" / "archive"
    if arch_dir.exists() and not a.only:
        (out / "archive").mkdir(exist_ok=True)
        shutil.copy(out / "00_site.svg", out / "archive" / "00_site.svg")   # the pages there show the site too
        archived = []
        for vp in sorted(arch_dir.glob("*.yaml")):
            r = cached(vp, out / "archive")
            archived.append(r)
            page(r, out / "archive")
        (out / "archive" / "variants.json").write_text(json.dumps(summarise(archived), indent=2, ensure_ascii=False),
                                                       encoding="utf-8")

    fragment = RP.render(hdir.name, house, site, results, lang, street, alts)
    (out / "variants.html").write_text(RP.wrap_document(fragment, lang), encoding="utf-8")
    (out / "variants.page.html").write_text(fragment, encoding="utf-8")   # for publishing as an artifact
    summary = summarise(results)
    (out / "variants.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"report: {out / 'variants.html'}")


if __name__ == "__main__":
    main()
