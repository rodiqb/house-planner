"""Checks for a variant: the place's housing, boundary, stair and daylight rules (region.py), the plot's urban rules, the house's own
requirements. A rule that is not known for the place is listed as "not checked".

Check labels are English; reports translate groups via i18n and keep labels as written.
"""
from dataclasses import dataclass
from pathlib import Path

import math

import yaml
from shapely.geometry import Point, box
from shapely.ops import unary_union

from . import region
from .site import clearances
from .variant import HABITABLE

RULES = region.SHIPPED                  # what does not depend on the place: kitchen, products


@dataclass
class Check:
    group: str     # i18n key: grp.law | grp.urban | grp.place | grp.civil | grp.house | grp.stairs | grp.light
    label: str
    value: str
    limit: str
    status: str    # ok | fail | warn | info
    note: str = ""


def f1(v, nd=1):
    return f"{v:.{nd}f}"


def not_checked(group, label, file, value="—"):
    """The place has no such rule in its files: say so, instead of checking against another country's number."""
    return Check(group, label, value, "not checked", "info", f"no rule found for this place: rules/{region.place()}/{file}.yaml")


def stair_checks(v):
    """Stair checks: step proportions, flight length, width, landings, headroom on the walking line."""
    out = []
    R = region.load("stairs")
    g = "grp.stairs"
    if R is None:
        return [not_checked(g, "Stairs", "stairs")] if v.stairs() else []
    hr, go = R.get("no_lift_riser_max_cm"), R.get("no_lift_going_min_cm")
    need_w, need_h = (R.get("width_min_m") or {}).get("main_max_2_levels"), (R.get("headroom_min_m") or {}).get("main")

    def add(label, value, need, limit, ok, bad="fail", note=""):
        """One value of the stairs file: a place may have no rule for it, or it was not found yet."""
        if need is None:
            out.append(not_checked(g, label, "stairs", value))
        else:
            out.append(Check(g, label, value, limit(), "ok" if ok() else bad, note))
    for st in v.stairs():
        pts, h, ftf, risers = v.stair_walk(st)
        flights = [p for p in st["parts"] if p["kind"] == "flight"]
        goings = []
        for p in flights:
            x0, y0, x1, y1 = p["rect"]
            run = (x1 - x0) if p["dir"] in ("E", "W") else (y1 - y0)
            goings.append(run / p["treads"])
        hc, lc = h * 100, min(goings) * 100
        bl = 2 * hc + lc
        add("Riser height", f"{f1(hc)} cm ({risers} risers, {f1(ftf, 2)} m floor to floor)", hr, lambda: f"≤ {hr} cm (no lift)",
            lambda: hc <= hr + 0.15, "warn", "within 0.15 cm counts as met" if hr and hr < hc <= hr + 0.15 else "")
        add("Tread depth", f"{f1(lc)} cm", go, lambda: f"≥ {go} cm (no lift)", lambda: lc >= go - 0.5, "warn")
        lo, hi = R.get("blondel_cm") or (None, None)
        add("Step proportion 2h + l", f"{f1(bl)} cm", lo, lambda: f"{lo}–{hi} cm", lambda: lo - 0.5 <= bl <= hi + 0.5)
        most = max(p["treads"] + 1 for p in flights)
        steps = R.get("steps_per_flight_max")
        add("Steps per flight", f"max. {most}", steps, lambda: f"≤ {steps}", lambda: most <= steps)
        width = min(min(p["rect"][2] - p["rect"][0], p["rect"][3] - p["rect"][1]) for p in flights)
        add("Stair width", f"{f1(width, 2)} m", need_w, lambda: f"≥ {f1(need_w, 2)} m", lambda: width >= need_w - 1e-3)
        for p in st["parts"]:
            if p["kind"] == "landing":
                x0, y0, x1, y1 = p["rect"]
                ok = min(x1 - x0, y1 - y0) >= width - 1e-3
                out.append(Check(g, "Landing size", f"{f1(x1 - x0, 2)} × {f1(y1 - y0, 2)} m", f"≥ {f1(width, 2)} m",
                                 "ok" if ok else "fail"))
        # headroom along the walking line
        voids = [box(*r) for r in st["void_rects"]]
        under_slab = v.data.get("heights", {}).get("ground_clear", 2.65)

        def top_at(x, y):
            if any(vd.buffer(1e-6).contains(Point(x, y)) for vd in voids):
                return ftf + v.roof_height_xy(x, y)
            return under_slab
        tops = [top_at(x, y) for x, y, _, _ in pts]
        worst = min(t - z for t, (_, _, z, _) in zip(tops, pts))
        add("Headroom above the steps (walking line)", f"min. {f1(worst, 2)} m", need_h, lambda: f"≥ {f1(need_h, 2)} m",
            lambda: worst >= need_h - 1e-3, note="measured vertically on the walking line")
        # going down: the foot is still on the upper step while the head already moves over the next, lower one —
        # where the ceiling drops (edge of the stair opening) the head must clear it from the upper step's height
        down = min((tops[i] - pts[i + 1][2] for i in range(len(pts) - 1)), default=worst)
        add("Headroom when stepping down (head over the next step)", f"min. {f1(down, 2)} m", need_h, lambda: f"≥ {f1(need_h, 2)} m",
            lambda: down >= need_h - 1e-3, note="a 1.90 m person, head one step ahead of the feet")
    return out


def areas(v):
    """Usable areas by room type. In the attic only the part with clear height ≥ 1.80 m counts."""
    by_type, total, ground, attic = {}, 0.0, 0.0, 0.0
    for r in v.rooms:
        a = v.usable_area(r)  # stair flights and voids excluded
        by_type[r.type] = by_type.get(r.type, 0) + a
        total += a
        if r.level == "ground":
            ground += a
        else:
            attic += a
    storage = by_type.get("storage", 0) + sum(r.storage_m2 for r in v.rooms)
    return {"by_type": by_type, "total": total, "ground": ground, "attic": attic, "storage": storage}


def coverage_label():
    return region.text("coverage", "Ground coverage (body + porch + terrace)")


def ratio_label():
    return region.text("floor_ratio", "Floor area ratio (all floors / plot)")


def regime(v):
    return "P" if v.levels == ["ground"] else "P+M"


def attic_counted(v):
    """Attic floor area counted for CUT: area ≥ 1.80 m plus walls, capped at the body area."""
    if regime(v) == "P":
        return 0.0
    return min(v.body().area, sum(v.usable_area(r) for r in v.rooms if r.level != "ground") * 1.15)


def run(v, site, placement, house, need, alt_street=()):
    """alt_street: list of (setback, fits) for alternative street setbacks."""
    out = []
    law = region.load("housing") or {}
    size = law.get("dimensions") or {}
    persons = v.data["persons"]
    mins = (law.get("min_areas_by_persons") or {}).get(persons) or {}
    A = areas(v)
    bt = A["by_type"]

    # --- housing law or standard
    g = "grp.law"

    def need_area(label, val, key, note=""):
        minimum = mins.get(key)
        if minimum is None:
            out.append(not_checked(g, label, "housing", f"{f1(val)} m²"))
            return
        out.append(Check(g, label, f"{f1(val)} m²", f"≥ {f1(minimum)} m²", "ok" if val >= minimum - 1e-6 else "fail", note))

    need_area("Living room", bt.get("living", 0), "living")
    need_area("Bedrooms (total)", bt.get("bedroom", 0), "bedrooms_total")
    need_area("Kitchen", bt.get("kitchen", 0), "kitchen")
    spare = (bt.get("living", 0) - (mins.get("living") or 0)) + (bt.get("kitchen", 0) - (mins.get("kitchen") or 0)) + bt.get("dining", 0)
    need_area("Dining space (in kitchen or living room)", spare, "dining", "from the surplus of kitchen and living room")
    need_area("Sanitary rooms", bt.get("bath", 0) + bt.get("wc", 0) + bt.get("shower", 0), "sanitary")
    need_area("Storage (pantry, cupboards, shelves)", A["storage"], "storage")
    need_area("Total usable area", A["total"], "usable",
              "attic counted only where clear height ≥ 1.80 m (our convention; confirm with the designer)")

    rooms_n = sum(1 for r in v.rooms if r.type in ("living", "bedroom"))
    by_rooms = law.get("sanitary_rooms_by_rooms") or {}
    req = by_rooms.get(min(rooms_n, max(by_rooms, default=0)), {})
    have = {k: sum(1 for r in v.rooms if r.type == k) for k in ("bath", "shower", "wc")}
    ok_bath = have["bath"] >= req.get("bath", 0)
    # an extra bathroom or a shower room can stand in for a WC
    ok_rest = have["wc"] + have["shower"] + max(have["bath"] - req.get("bath", 0), 0) >= req.get("wc", 0) + req.get("shower", 0)
    got = f"{have['bath']} bath, {have['wc']} WC, {have['shower']} shower"
    if not by_rooms:
        out.append(not_checked(g, f"Sanitary rooms for {rooms_n} habitable rooms", "housing", got))
    else:
        out.append(Check(g, f"Sanitary rooms for {rooms_n} habitable rooms", got,
                     f"{req.get('bath', 0)} bath + {req.get('wc', 0)} WC + {req.get('shower', 0)} shower",
                     "ok" if ok_bath and ok_rest else "fail"))

    h = v.data.get("heights", {}).get("ground_clear", 2.65)
    beams = (v.data.get("floor") or {}).get("type") == "timber_exposed"
    h_min = size.get("min_clear_height_m")
    out.append(not_checked(g, "Ground floor clear height", "housing", f"{f1(h, 2)} m") if h_min is None else
               Check(g, "Ground floor clear height", f"{f1(h, 2)} m", f"≥ {f1(h_min, 2)} m", "ok" if h >= h_min else "fail",
                     "under the exposed beams" if beams else ""))

    narrow = [r for r in v.rooms if r.type in ("hall", "corridor")]
    w_min = size.get("min_corridor_width_m")
    narrowest = f"min. {f1(min((min(r.w, r.l) for r in narrow), default=0), 2)} m"
    if narrow and w_min is None:
        out.append(not_checked(g, "Halls and corridors", "housing", narrowest))
    for r in narrow if w_min else ():
        if min(r.w, r.l) < w_min - 1e-6:
            out.append(Check(g, f"Width of {r.name().lower()}", f"{f1(min(r.w, r.l), 2)} m", f"≥ {f1(w_min, 2)} m", "fail"))
    if narrow and w_min and all(min(r.w, r.l) >= w_min - 1e-6 for r in narrow):
        out.append(Check(g, "Halls and corridors", narrowest, f"≥ {f1(w_min, 2)} m", "ok"))

    m3 = size.get("attic_min_volume_m3_per_person")
    for r in v.rooms:
        if m3 and r.level != "ground" and r.type == "bedroom":
            vol = v.volume_attic(r)
            pers = r.persons or (2 if r.area >= 11 else 1)
            out.append(Check(g, f"{r.name()}: attic volume", f"{f1(vol, 0)} m³ ({pers} pers.)", f"≥ {m3 * pers} m³",
                             "ok" if vol >= m3 * pers else "fail"))

    furn = v.data.get("furniture", [])

    def has(room, kind):
        return any(f["type"] == kind and f.get("level", "ground") == room.level
                   and room.poly.buffer(0.01).contains(box(*f["rect"])) for f in furn)

    san = house.get("sanitary") or {}
    baths = [r for r in v.rooms if r.type == "bath"]
    if baths:
        b = baths[0]
        tub, shower = has(b, "tub"), has(b, "shower")
        if tub:
            status, note = "ok", "keep room next to the tub for a wheelchair"
        elif shower and san.get("bathtub") is False and law.get("bathtub_in_main_bathroom"):
            status, note = "ok", "shower instead of a bathtub: owner's choice, checked against the law"
        elif shower and not law.get("bathtub_in_main_bathroom"):
            status, note = "ok", ""
        else:
            status, note = "fail", "the local rule lists a bathtub; set house.yaml › sanitary.bathtub: false if a shower is accepted"
        out.append(Check(g, "Main bathroom: bathtub or shower", "tub" if tub else ("shower" if shower else "none"),
                         "tub (or shower)", status, note))
    where = [r for r in v.rooms if r.type in ("bath", "tech") and has(r, "washer")]
    in_kitchen = [r for r in v.rooms if r.type == "kitchen" and has(r, "washer")]
    if where:
        status, note = "ok", ""
    elif in_kitchen:
        status, note = "warn", "under the kitchen worktop: acceptable compromise (tiled floor), but noisy"
    else:
        status, note = ("fail" if law.get("washing_machine_space") else "info"), ""
    out.append(Check(g, "Washing machine space (bathroom or technical room)",
                     ", ".join(r.name() for r in where + in_kitchen) or "none", "≥ 1", status, note))
    out += washer_checks(v, house)
    if san.get("ground_floor_shower"):
        ok = any(has(r, "shower") for r in v.rooms if r.level == "ground" and r.type in ("bath", "shower", "wc"))
        out.append(Check("grp.house", "Walk-in shower on the ground floor", "yes" if ok else "no", "yes", "ok" if ok else "fail",
                         "level floor, no step, for older people"))
    out += sanitary_house_checks(v, house, mins.get("sanitary"), bt)

    out += stair_checks(v)
    out += passage_checks(v)
    out += wall_checks(v)
    out += daylight_checks(v)
    out += kitchen_checks(v, house)
    out += fireplace_checks(v, house)
    out += attic_checks(v)
    out += hatch_checks(v, house)
    out += structure_checks(v)

    # --- urban rules
    g = "grp.urban"
    ur = site.rules
    lot_area = site.lot.area
    fp_area = v.footprint().area
    pot = fp_area / lot_area
    unknown = "ask the local authority: site.yaml › urban_rules."
    if ur.get("pot_max") is None:
        out.append(Check(g, coverage_label(), f"{f1(pot * 100)}% ({f1(fp_area)} m²)", "not checked", "warn", unknown + "pot_max"))
    else:
        out.append(Check(g, coverage_label(), f"{f1(pot * 100)}% ({f1(fp_area)} m²)",
                     f"≤ {f1(ur['pot_max'] * 100, 0)}%", "ok" if pot <= ur["pot_max"] else "fail",
                     "porch and covered terrace counted (cautious)"))
    cut = (fp_area + attic_counted(v)) / lot_area
    if ur.get("cut_max") is None:
        out.append(Check(g, ratio_label(), f1(cut, 2), "not checked", "warn", unknown + "cut_max"))
    else:
        out.append(Check(g, ratio_label(), f1(cut, 2), f"≤ {f1(ur['cut_max'], 2)}",
                     "ok" if cut <= ur["cut_max"] else "fail",
                     "attic counted as its area ≥ 1.80 m plus walls" if regime(v) != "P" else ""))
    allowed = ur.get("height_regimes_allowed") or []
    out.append(Check(g, "Height regime", regime(v), ", ".join(allowed), "ok" if regime(v) in allowed else "fail") if allowed else
               Check(g, "Height regime", regime(v), "not checked", "warn", unknown + "height_regimes_allowed"))
    hd = v.data.get("heights", {})
    cornice = hd.get("plinth", 0.3) + hd.get("ground_clear", 2.65) + hd.get("slab", 0.3) + v.roof().get("knee", 0)
    if ur.get("cornice_height_max_m"):
        out.append(Check(g, "Cornice height (approx.)", f"{f1(cornice, 2)} m", f"≤ {f1(ur['cornice_height_max_m'])} m",
                         "ok" if cornice <= ur["cornice_height_max_m"] else "fail"))
    if ur.get("attic_max_share_of_built") and regime(v) != "P":
        share = sum(v.usable_area(r) for r in v.rooms if r.level != "ground") / v.body().area
        out.append(Check(g, "Attic area ≥ 1.80 m / built area", f"{f1(share * 100, 0)}%",
                         f"≤ {f1(ur['attic_max_share_of_built'] * 100, 0)}%",
                         "ok" if share <= ur["attic_max_share_of_built"] else "warn",
                         "reference rule from a neighbouring commune; the local value is not known"
                         if ur.get("status") == "provisional" else ""))
    if ur.get("green_min_share"):
        green = 1 - pot - 0.10   # ~10% of the plot for paths and parking
        out.append(Check(g, "Green space (approx.)", f"~{f1(green * 100, 0)}%", f"≥ {f1(ur['green_min_share'] * 100, 0)}%",
                         "ok" if green >= ur["green_min_share"] else "warn", "assuming ~10% of the plot for paths and parking"))

    # --- placement
    g = "grp.place"
    fp_site = placement.poly(list(v.clearance_outline().exterior.coords))
    cl = clearances(site, fp_site)
    strip = " (driveway)" if site.wants_strip(house) else ""
    names = {"street": "From the street", "west": f"From the {site.facing('west')}{strip}", "east": f"From the {site.facing('east')}",
             "rear": "From the rear"}
    for k in ("street", "west", "east", "rear"):
        out.append(Check(g, names[k], f"{f1(cl[k], 2)} m", f"≥ {f1(need[k], 2)} m", "ok" if cl[k] >= need[k] - 1e-3 else "fail"))
    for s_alt, fits in alt_street:
        out.append(Check(g, f"Still fits with a {f1(s_alt, 0)} m street setback?", "yes" if fits else "no", "",
                         "info" if fits else "warn",
                         "" if fits else "if the certificate requires this setback, the variant must be shortened"))
    gutter = site.rules.get("gutter_projection_m", 0.15)
    roof_site = placement.poly(list(v.roof_outline(gutter).exterior.coords))
    inside = site.lot.contains(roof_site)
    out.append(Check(g, "Eaves stay within the plot", "yes" if inside else "no", "", "ok" if inside else "fail",
                     region.text("roof_water", "roof water has to stay on the owner's own land")))
    side_letter = {"west": "W", "east": "E", "street": "N", "rear": "S"}
    for k, d_min in site.eave_need().items():
        d = roof_site.distance(site.side_geom(k))
        out.append(Check(g, f"Roof edge with gutter ↔ {site.facing(k)} boundary", f"{f1(d, 2)} m", f"≥ {f1(d_min, 2)} m",
                         "ok" if d >= d_min - 1e-3 else "fail",
                         f"eave {f1(v.eaves(side_letter[k]), 2)} m + gutter {f1(gutter, 2)} m beyond the wall"))
    limit = site.data.get("land_use", {}).get("built_yard_assumed_until_m")
    if limit:
        far = max(site.along(*xy) for xy in fp_site.exterior.coords)
        status = "ok" if far <= limit + 1e-6 else "warn"
        out.append(Check(g, "On the built-yard part (assumed)", f"up to {f1(far)} m from the street", f"≤ {f1(limit)} m", status,
                         "" if status == "ok" else "part stands on arable land: the land-use category must be changed"))

    # --- windows towards neighbours
    g = "grp.civil"
    side_map = {"W": "west", "E": "east", "N": "street", "S": "rear"}
    view = (region.load("boundaries") or {}).get("window_view_parallel_min_m")
    bad = []
    for o in v.openings if view else ():
        if not o.side or o.kind not in ("window", "door", "slide") or o.frosted:
            continue
        if side_map[o.side] not in ("west", "east"):
            continue
        pt = (o.inset if o.side == "W" else v.W - o.inset, o.at)
        d = Point(placement.to_site(*pt)).distance(site.side_geom(side_map[o.side]))
        if d < view:
            bad.append(f"{o.side} at {f1(d, 2)} m")
    right = site.facing("east")
    blind = (house.get("placement") or {}).get(f"{right}_view_windows") is False
    out.append(not_checked(g, "View windows and the side boundaries", "boundaries") if not view else
               Check(g, f"View windows ≥ {view:g} m from the side boundaries", "all" if not bad else ", ".join(bad), f"≥ {f1(view, 2)} m",
                     "ok" if not bad else "fail", f"{right} side: frosted glass only (light windows)" if blind else ""))
    for r in v.rooms:
        if r.type in ("living", "bedroom") and not room_has_window(v, r):
            out.append(Check(g, f"{r.name()}: view window", "missing", "≥ 1", "fail"))

    # --- house requirements
    head_min = ((house.get("construction") or {}).get("windows") or {}).get("head_min_m")
    if head_min:
        low = [o for o in v.openings if o.kind == "window" and o.level == "ground" and o.head < head_min - 1e-6]
        out.append(Check("grp.house", "Top of windows above floor", "ok" if not low else f"{len(low)} lower",
                         f"≥ {f1(head_min, 2)} m", "ok" if not low else "fail"))
    return out, A


def exterior_openings(v, r):
    """Windows and doors in the exterior walls of a room."""
    te = v.t_ext
    out = []
    for o in v.openings:
        if o.kind not in ("window", "door", "slide") or o.level != r.level or not o.side:
            continue
        f = te + o.inset           # inner face of the wall the opening sits in
        for x0, y0, x1, y1 in r.rects:
            if ((o.side == "W" and abs(x0 - f) < 0.05 and y0 <= o.at <= y1)
                    or (o.side == "E" and abs(x1 - (v.W - f)) < 0.05 and y0 <= o.at <= y1)
                    or (o.side == "N" and abs(y0 - f) < 0.05 and x0 <= o.at <= x1)
                    or (o.side == "S" and abs(y1 - (v.L - f)) < 0.05 and x0 <= o.at <= x1)):
                out.append(o)
                break
    return out


def room_has_window(v, r):
    if any(not o.frosted for o in exterior_openings(v, r)):
        return True
    return any(w.get("room") == r.id for w in v.data.get("roof_windows", []))


def under_roof(v, o):
    """A ground-floor opening covered by the porch or terrace roof (a translucent strip along the wall does not count)."""
    if o.level != "ground" or not o.side:
        return False
    e = 0.05
    f = {"N": o.inset, "S": v.L - o.inset, "W": o.inset, "E": v.W - o.inset}[o.side]      # the wall's outer face
    pt = Point({"N": (o.at, f - e), "S": (o.at, f + e), "W": (f - e, o.at), "E": (f + e, o.at)}[o.side])
    rp = v.recessed_porch()
    if rp is not None and rp.contains(pt):     # at the back of a recessed porch: the house above covers it
        return True
    for key, g in (("porch", v.porch()), ("terrace", v.terrace())):
        strip = v.translucent_strip(key)
        if g is not None and g.contains(pt) and not (strip is not None and strip.contains(pt)):
            return True
    # a roof carried far out (over a porch or terrace) shades the windows under it even where there are no posts
    d = 1.2
    far = Point({"N": (o.at, f - d), "S": (o.at, f + d), "W": (f - d, o.at), "E": (f + d, o.at)}[o.side])
    return v.has_wings() and v.roof_outline(porch_roof=False).contains(far)


def daylight_checks(v):
    """Window area / floor area, with and without windows under a porch or terrace roof."""
    R = region.load("daylight")
    if R is None:
        return [not_checked("grp.light", "Window / floor area", "daylight")]
    ratios = R["window_to_floor"]
    out = []
    for r in v.rooms:
        if r.type in HABITABLE:
            need = ratios["habitable"]
        elif r.type == "kitchen":
            need = ratios[ratios["kitchen"]] if isinstance(ratios["kitchen"], str) else ratios["kitchen"]
        else:
            continue
        floor = v.room_floor(r).area
        ops = [o for o in exterior_openings(v, r) if o.kind in ("window", "slide") or (o.kind == "door" and o.glazed)]
        area = lambda o: o.width * (o.head - o.sill)
        glazed = sum(area(o) for o in ops)
        glazed += sum(w.get("w", 0.78) * w.get("h", 1.40) for w in v.data.get("roof_windows", []) if w.get("room") == r.id)
        covered = sum(area(o) for o in ops if under_roof(v, o))
        ratio, free = glazed / floor, (glazed - covered) / floor
        frac = lambda x: f"1/{f1(1 / x)}" if x > 0 else "0"
        value = f"{frac(ratio)} ({f1(glazed)} m² / {f1(floor)} m²)"
        limit = f"≥ 1/{f1(1 / need['min'], 0)} (good: 1/{f1(1 / need['good'], 0)})"
        if ratio < need["min"] - 1e-9:
            status, note = "fail", ""
        elif covered and free < need["min"] - 1e-9:
            status, note = "warn", (f"only {frac(free)} without the windows under the porch/terrace roof — "
                                    "add or enlarge a window, or a translucent strip in that roof next to the wall")
        else:
            status, note = "ok", ("enough also without the windows under the porch/terrace roof" if covered else "")
        out.append(Check("grp.light", f"{r.name()}: window / floor area", value, limit, status, note))
    return out


CIRCULATION = {"hall", "corridor"}


def passage_width(v, level="ground"):
    """Narrowest clear width on the way from the main entrance to the living room.

    Free space = halls and corridors minus stair parts and furniture. A disc of radius r must be able to roll
    from the entrance door to the opening into the living room; the largest such 2r is the clear width.
    """
    rooms = [r for r in v.rooms if r.level == level]
    circ = unary_union([r.poly for r in rooms if r.type in CIRCULATION])
    living = next((r for r in rooms if r.type == "living"), None)
    door = v.entrance(level)
    if circ.is_empty or living is None or door is None:
        return None
    te = v.t_ext + door.inset
    start = Point({"N": (door.at, te), "S": (door.at, v.L - te), "W": (te, door.at), "E": (v.W - te, door.at)}[door.side])
    if living.poly.buffer(0.05).contains(start):
        return float("inf")             # the entrance opens straight into the living room
    lv = living.poly.buffer(0.2)
    ends = [Point(o.center) for o in v.openings
            if o.center and o.level == level and lv.contains(Point(o.center)) and circ.buffer(0.2).contains(Point(o.center))]
    if not ends:
        return None
    obst = [box(*prt["rect"]) for st in v.stairs() if st["level"] == level for prt in st["parts"]]
    obst += [box(*f["rect"]) for f in v.data.get("furniture", [])
             if f.get("level", "ground") == level and f["type"] != "rug"]
    free = circ.difference(unary_union(obst)) if obst else circ

    def connected(r):
        er = free.buffer(-r)
        parts = getattr(er, "geoms", [er])
        return any(p.distance(start) <= r + 0.08 and any(p.distance(e) <= r + 0.08 for e in ends) for p in parts if not p.is_empty)

    lo, hi = 0.0, 1.0
    if not connected(0.05):
        return 0.0
    for _ in range(14):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if connected(mid) else (lo, mid)
    return 2 * lo


def wall_checks(v):
    """Two different rooms whose outlines touch over more than 5 cm have no wall between them in the drawing (rooms
    are cut out of the solid walls). Only halls and corridors may run into each other like that, as an open way."""
    bad = []
    for lvl in v.levels:
        rs = v.rooms_on(lvl)
        for i, a in enumerate(rs):
            for b in rs[i + 1:]:
                if a.type in CIRCULATION and b.type in CIRCULATION:
                    continue
                touch = a.poly.intersection(b.poly.buffer(1e-4))
                if touch.area < 1e-3 and touch.length / 2 > 0.05:
                    bad.append(f"{a.name()} / {b.name()} ({f1(touch.length / 2, 2)} m)")
    return [Check("grp.house", "Walls between rooms", ("missing: " + "; ".join(bad)) if bad else "all drawn",
                  "a wall between any two rooms; halls and corridors may stay open", "fail" if bad else "ok")]


def fireplace_checks(v, house):
    """Owner's rule (house.yaml `fireplace.clear_m`): no furniture that close to a stove or fireplace with fire in it.
    The furniture is indicative, so this is a warning: it shows whether the room leaves space to sit by the fire."""
    clear = ((house or {}).get("fireplace") or {}).get("clear_m")
    furn = v.data.get("furniture", [])
    fire = [f for f in furn if f["type"] == "fireplace"]
    if not clear or not fire:
        return []
    near = []
    for f in fire:
        fb = box(*f["rect"])
        lvl = f.get("level", "ground")
        room = next((r for r in v.rooms if r.level == lvl and r.poly.buffer(0.05).contains(fb)), None)
        for g in furn:
            if g is f or g["type"] in ("fireplace", "rug") or g.get("level", "ground") != lvl:
                continue
            if room is not None and not room.poly.buffer(0.05).contains(box(*g["rect"]).centroid):
                continue                          # behind a wall, in another room
            d = fb.distance(box(*g["rect"]))
            if d < clear - 1e-6:
                near.append(f"{g['type']} ({f1(d, 2)} m)")
    return [Check("grp.house", "Furniture at least 1 m from the stove" if abs(clear - 1) < 1e-6 else
                  f"Furniture at least {f1(clear, 2)} m from the stove",
                  ("too close: " + ", ".join(near)) if near else "all clear", f"≥ {f1(clear, 2)} m",
                  "warn" if near else "ok", "owner's rule; the furniture drawn is indicative")]


def passage_checks(v):
    w = passage_width(v)
    if w is None:
        return []
    need = 0.90
    if w == float("inf"):
        return [Check("grp.house", "Clear passage from the entrance to the living room", "entrance into the living room",
                      f"≥ {f1(need, 2)} m", "ok")]
    return [Check("grp.house", "Clear passage from the entrance to the living room", f"{f1(w, 2)} m", f"≥ {f1(need, 2)} m",
                  "ok" if w >= need - 1e-3 else "fail", "between walls, stairs and the furniture drawn")]


# --- house requirements: sanitary rooms ------------------------------------------------------------------------
def rect_gap(a, b):
    """Distance between two rectangles and the length of their facing overlap."""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    dx = max(bx0 - ax1, ax0 - bx1, 0)
    dy = max(by0 - ay1, ay0 - by1, 0)
    ox = min(ax1, bx1) - max(ax0, bx0)
    oy = min(ay1, by1) - max(ay0, by0)
    return (dx ** 2 + dy ** 2) ** 0.5, max(ox, oy)


def sanitary_house_checks(v, house, minimum, bt):
    san = house.get("sanitary") or {}
    out = []
    total = bt.get("bath", 0) + bt.get("wc", 0) + bt.get("shower", 0)
    if san.get("area_target") == "law_minimum" and minimum is not None:
        over = total - minimum
        status = "fail" if over < -1e-6 else ("ok" if over <= 1.5 else "warn")
        out.append(Check("grp.house", "Sanitary rooms close to the legal minimum", f"{f1(total)} m²",
                         f"{f1(minimum)}–{f1(minimum + 1.5)} m²", status,
                         "" if status == "ok" else f"{f1(abs(over))} m² {'over' if over > 0 else 'under'} the minimum"))
    if san.get("bath_and_wc_adjacent"):
        wet = [r for r in v.rooms if r.type in ("bath", "wc", "shower")]
        best = None
        for i, a in enumerate(wet):
            for b in wet[i + 1:]:
                gap, overlap = rect_gap(a.rect, b.rect)
                same = a.level == b.level
                ok = (gap <= 0.26 and overlap >= 0.5) if same else gap <= 0.5   # shared wall, or stacked
                if ok:
                    best = (a, b, same)
        strict = san.get("bath_and_wc_adjacent") is True
        out.append(Check("grp.house", "Bathroom and WC next to each other (shared pipes)",
                         (f"{best[0].name()} + {best[1].name()}" + ("" if best[2] else " (stacked)")) if best else "no",
                         "shared wall or stacked", "ok" if best else ("warn" if strict else "info"),
                         "builder's advice: one plumbing wall / stack"))
    return out


def washer_checks(v, house):
    """A washing machine walks when it spins: it needs a niche wider than itself (`sanitary.washer_niche_m`, ~5 cm
    free on each side) and free floor in front of the door to load it (`sanitary.washer_front_m`). Its back is the
    wall it stands closest to."""
    san = house.get("sanitary") or {}
    wn, wf = san.get("washer_niche_m"), san.get("washer_front_m", 0.9)
    if not wn:
        return []
    out = []
    furn = [f for f in v.data.get("furniture", []) if f["type"] != "rug"]
    for f in furn:
        if f["type"] != "washer":
            continue
        lvl = f.get("level", "ground")
        x0, y0, x1, y1 = f["rect"]
        room = next((r for r in v.rooms if r.level == lvl and r.poly.buffer(0.02).contains(box(*f["rect"]))), None)
        if room is None:
            continue
        rx0, ry0, rx1, ry1 = room.rect
        gaps = {"W": x0 - rx0, "E": rx1 - x1, "N": y0 - ry0, "S": ry1 - y1}
        back = min(gaps, key=gaps.get)
        w = (y1 - y0) if back in ("W", "E") else (x1 - x0)
        pad = max((wn - w) / 2, 0.0)
        niche = box(x0, y0 - pad, x1, y1 + pad) if back in ("W", "E") else box(x0 - pad, y0, x1 + pad, y1)
        front = {"W": box(x1, y0, x1 + wf, y1), "E": box(x0 - wf, y0, x0, y1),
                 "N": box(x0, y1, x1, y1 + wf), "S": box(x0, y0 - wf, x1, y0)}[back]
        others = [box(*g["rect"]) for g in furn if g is not f and g.get("level", "ground") == lvl]
        inside = room.poly.buffer(0.01)
        free = lambda z: inside.contains(z) and not any(z.intersection(o).area > 1e-4 for o in others)
        ok_n, ok_f = free(niche), free(front)
        note = "; ".join(m for m, ok in (("niche too narrow (it needs ~5 cm each side)", ok_n),
                                          ("not enough free floor in front", ok_f)) if not ok) or room.name()
        out.append(Check("grp.house", "Washing machine: room to vibrate and to load it", "yes" if ok_n and ok_f else "no",
                         f"niche ≥ {f1(wn, 2)} m wide, {f1(wf, 2)} m free in front", "ok" if ok_n and ok_f else "fail",
                         note))
    return out


# --- kitchen ----------------------------------------------------------------------------------------------------
def kitchen_rules():
    return yaml.safe_load((RULES / "kitchen.yaml").read_text(encoding="utf-8"))


def kitchen_checks(v, house):
    K = kitchen_rules()
    kit = next((r for r in v.rooms if r.type == "kitchen"), None)
    if kit is None:
        return []
    furn = [f for f in v.data.get("furniture", []) if f.get("level", "ground") == kit.level]
    inside = lambda f: kit.poly.buffer(0.02).contains(box(*f["rect"]))
    items = {k: [f for f in furn if f["type"] == spec["type"] and inside(f)] for k, spec in K["fittings"].items()}
    liv = next((r for r in v.rooms if r.type == "living"), None)
    if not items["dining"] and liv is not None:
        items["dining"] = [f for f in furn if f["type"] == "table" and liv.poly.contains(box(*f["rect"]))]
    need = [k for k, spec in K["fittings"].items() if spec["required"]]
    if (house.get("kitchen") or {}).get("dishwasher"):
        need.append("dishwasher")
    missing = [k for k in need if not items[k]]
    out = [Check("grp.kitchen", "Kitchen fittings shown on the plan", "all" if not missing else "missing: " + ", ".join(missing),
                 ", ".join(need), "ok" if not missing else "fail")]
    D = K["distances_m"]
    b = lambda f: box(*f["rect"])
    kx0, ky0, kx1, ky1 = kit.rect
    def wall_of(f):
        x0, y0, x1, y1 = f["rect"]
        for w, d in (("W", x0 - kx0), ("E", kx1 - x1), ("N", y0 - ky0), ("S", ky1 - y1)):
            if d < 0.12:
                return w
        return None
    work = [f for f in furn if f["type"] in ("counter", "hob", "kitchen_sink", "dishwasher") and inside(f)]
    walls = {wall_of(f) for f in work} - {None}
    hob_w = {wall_of(f) for f in items["hob"]}
    sink_w = {wall_of(f) for f in items["sink"]}
    two = len(walls) >= 2 and not (hob_w & sink_w)
    shape = {1: "linear", 2: "L or two walls", 3: "U"}.get(len(walls), "island")
    wants = "worktop" in ((next((s_ for s_ in house.get("required_spaces", []) if s_.get("id") == "kitchen"), {})) or {})
    out.append(Check("grp.kitchen", "Worktop on two walls (two people can cook)", shape + ("; hob and sink apart" if two else ""),
                     "L, U or two walls", "ok" if two else ("warn" if wants else "info"),
                     "one person by the hob, another by the sink and dishwasher"))
    if items["dishwasher"] and items["sink"]:
        d = min(b(a).distance(b(c)) for a in items["dishwasher"] for c in items["sink"])
        out.append(Check("grp.kitchen", "Dishwasher next to the sink", f"{f1(d, 2)} m", f"≤ {f1(D['dishwasher_to_sink_max'], 1)} m",
                         "ok" if d <= D["dishwasher_to_sink_max"] + 1e-6 else "warn"))
    if items["hob"]:
        hob = items["hob"][0]
        tall = [f for f in furn if f["type"] in ("fridge", "tall_unit") and inside(f)]
        d = min((b(hob).distance(b(t)) for t in tall), default=9)
        wins = [o for o in v.openings if o.level == kit.level and o.side and o.kind in ("window", "slide")]
        under = False
        hx0, hy0, hx1, hy1 = hob["rect"]
        te = v.t_ext
        for o in wins:
            lo, hi = o.at - o.width / 2, o.at + o.width / 2
            if o.side in ("W", "E"):
                near = hx0 - te < 0.8 if o.side == "W" else (v.W - te) - hx1 < 0.8
                if near and min(hy1, hi) - max(hy0, lo) > -D["hob_to_window_min"]:
                    under = True
            else:
                near = hy0 - te < 0.8 if o.side == "N" else (v.L - te) - hy1 < 0.8
                if near and min(hx1, hi) - max(hx0, lo) > -D["hob_to_window_min"]:
                    under = True
        ok = d >= D["hob_to_tall_unit_min"] - 1e-6 and not under
        val = (f"{f1(d, 2)} m from the fridge" if d < 9 else "no tall unit near") + (", under a window" if under else "")
        out.append(Check("grp.kitchen", "Hob: away from the fridge and not under a window", val,
                         f"≥ {f1(D['hob_to_tall_unit_min'], 1)} m; no window", "ok" if ok else "warn"))
        hood_ok = any(b(h).intersects(b(hob)) for h in items["hood"])
        out.append(Check("grp.kitchen", "Hood above the hob", "yes" if hood_ok else "no", "yes", "ok" if hood_ok else "warn"))
    if items["sink"] and items["hob"] and items["fridge"]:
        c = lambda f: b(f).centroid
        s_, h_, f_ = c(items["sink"][0]), c(items["hob"][0]), c(items["fridge"][0])
        tri = s_.distance(h_) + h_.distance(f_) + f_.distance(s_)
        lo, hi = K["work_triangle_m"]
        out.append(Check("grp.kitchen", "Work triangle sink – hob – fridge", f"{f1(tri, 1)} m", f"{f1(lo, 1)}–{f1(hi, 1)} m",
                         "ok" if lo - 0.6 <= tri <= hi else "warn", "small kitchens may come in under the range"))
    return out


# --- attic: doors and walking routes under the roof ---------------------------------------------------------------
def attic_checks(v, door_min=2.10, walk_min=2.00, width_min=0.80):
    if "attic" not in v.levels:
        return []
    out = []
    low = []
    for o in v.openings:
        if o.level != "attic" or o.kind != "door" or not o.center or o.low:
            continue
        cx, cy = o.center
        pts = [(cx - o.width / 2, cy), (cx + o.width / 2, cy)] if o.axis == "x" else [(cx, cy - o.width / 2), (cx, cy + o.width / 2)]
        h = min(v.roof_height_xy(x, y) for x, y in pts + [(cx, cy)])
        if h < door_min - 1e-6:
            low.append(f"door at ({f1(cx)}, {f1(cy)}): {f1(h, 2)} m")
    out.append(Check("grp.attic", "Attic doors where the roof is high enough", "all" if not low else "; ".join(low),
                     f"≥ {f1(door_min, 2)} m", "ok" if not low else "fail", "door 2.00 m + frame"))
    # route from the top of the stair to every attic door, inside the zone with ≥ 2.00 m clear height
    st = next((s_ for s_ in v.stairs() if s_.get("void_on") == "attic"), None)
    if st is None:
        return out
    last = [p_ for p_ in st["parts"] if p_["kind"] == "flight"][-1]
    x0, y0, x1, y1 = last["rect"]
    e = 0.3
    start = Point({"E": (x1 + e, (y0 + y1) / 2), "W": (x0 - e, (y0 + y1) / 2),
                   "S": ((x0 + x1) / 2, y1 + e), "N": ((x0 + x1) / 2, y0 - e)}[last["dir"]])
    rooms = [r for r in v.rooms if r.level == "attic"]
    circ = unary_union([box(*r.rect) for r in rooms if r.type in ("landing", "hall", "corridor")])
    sx0, sx1 = v.attic_strip(walk_min)
    zone = circ.intersection(box(sx0, 0, sx1, v.L))
    obst = [box(*r_) for r_ in st["void_rects"]]
    obst += [box(*f["rect"]) for f in v.data.get("furniture", []) if f.get("level") == "attic" and f["type"] != "rug"]
    free = zone.difference(unary_union(obst))
    doors = [o for o in v.openings if o.level == "attic" and o.kind == "door" and o.center and not o.low
             and circ.buffer(0.2).contains(Point(o.center))]
    worst = None
    for o in doors:
        end = Point(o.center)
        lo, hi = 0.0, 1.0
        def ok(r):
            er = free.buffer(-r)
            parts = getattr(er, "geoms", [er])
            return any(p_.distance(start) <= r + 0.35 and p_.distance(end) <= r + 0.12 for p_ in parts if not p_.is_empty)
        if not ok(0.05):
            w = 0.0
        else:
            for _ in range(12):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if ok(mid) else (lo, mid)
            w = 2 * lo
        worst = w if worst is None else min(worst, w)
    if worst is not None:
        out.append(Check("grp.attic", "Walking routes in the attic under ≥ 2.00 m", f"min. width {f1(worst, 2)} m",
                         f"≥ {f1(width_min, 2)} m", "ok" if worst >= width_min - 1e-3 else "fail",
                         "from the top of the stair to every attic door"))
    return out


# --- attic hatch with folding ladder -----------------------------------------------------------------------------
def products():
    return yaml.safe_load((RULES / "products.yaml").read_text(encoding="utf-8"))


def ladder_zone(v, h):
    """Floor area the unfolded ladder needs, from the hinge end of the hatch towards `ladder_dir` (where its foot
    lands): reach + free space in front of the bottom step."""
    P = products()["attic_ladders"][h["product"]]
    x0, y0, x1, y1 = h["rect"]
    L_ = P["ladder_reach_m"] + P["clear_front_m"]
    return {"N": box(x0, y1 - L_, x1, y1), "S": box(x0, y0, x1, y0 + L_),
            "W": box(x1 - L_, y0, x1, y1), "E": box(x0, y0, x0 + L_, y1)}[h["ladder_dir"]], P


def roof_space_height(v, x, y, level):
    """Clear height of the roof space above a ceiling at (x, y): above the ground-floor ceiling (no attic) or above
    the attic's flat ceiling. Rafters and ceiling build-up take ~0.25 m. A knee wall (or a raised wall plate) on a
    single-storey house lifts the whole roof above the ceiling."""
    if level == "attic":
        return v.roof_height_xy(x, y, capped=False) - v.roof().get("ceiling", 2.6) - 0.25
    return v.roof_height_xy(x, y, capped=False) - 0.25


def hatch_checks(v, house):
    want = house.get("attic_hatch")
    if not want or (want.get("only_without_attic") and "attic" in v.levels):
        return []
    need_h = want.get("headroom_m", 1.8)
    need_a = want.get("landing_m2", 1.0)
    h = v.data.get("attic_hatch")
    top = "attic" if "attic" in v.levels else "ground"
    grid = [(v.t_ext + 0.1 * i, v.t_ext + 0.1 * j) for i in range(int((v.W - 2 * v.t_ext) / 0.1) + 1)
            for j in range(int((v.L - 2 * v.t_ext) / 0.1) + 1)]
    if not h:
        best = max(roof_space_height(v, x, y, top) for x, y in grid)
        ok = best >= need_h
        return [Check("grp.house", "Attic hatch with folding ladder", "not drawn", f"roof space ≥ {f1(need_h, 2)} m",
                      "fail" if ok else "info",
                      f"highest point of the roof space ~{f1(best, 2)} m" + ("" if ok else ": too low to stand up there"))]
    zone, P = ladder_zone(v, h)
    level = h.get("level", "ground")
    hx0, hy0, hx1, hy1 = h["rect"]
    ceiling = v.roof().get("ceiling", 2.6) if level == "attic" else v.data.get("heights", {}).get("ground_clear", 2.65)
    # up in the roof space: area within 1 m of the hatch where you can stand without hitting your head
    near = box(hx0 - 1.0, hy0 - 1.0, hx1 + 1.0, hy1 + 1.0)
    cells = [box(x - 0.051, y - 0.051, x + 0.051, y + 0.051) for x, y in grid
             if near.contains(Point(x, y)) and roof_space_height(v, x, y, level) >= need_h]
    stand = unary_union(cells) if cells else None
    area = 0.0
    if stand is not None:
        parts = getattr(stand, "geoms", [stand])
        area = sum(p_.area for p_ in parts if p_.distance(box(hx0, hy0, hx1, hy1)) <= 0.2)
    over = min(roof_space_height(v, x, y, level) for x, y in ((hx0, hy0), (hx1, hy0), (hx0, hy1), (hx1, hy1)))
    room = next((r for r in v.rooms if r.level == level and r.poly.buffer(0.01).contains(box(*h["rect"]))), None)
    blockers = [box(*p_["rect"]) for st in v.stairs() if st["level"] == level for p_ in st["parts"]]
    blockers += [box(*f["rect"]) for f in v.data.get("furniture", []) if f.get("level", "ground") == level and f["type"] != "rug"]
    clear = (room is not None and room.poly.buffer(0.01).contains(zone)
             and not any(zone.intersection(b_).area > 1e-4 for b_ in blockers))
    return [
        Check("grp.house", "Attic hatch: ceiling height for the ladder", f"{f1(ceiling, 2)} m",
              f"≤ {f1(P['room_height_max_m'], 2)} m", "ok" if ceiling <= P["room_height_max_m"] + 1e-6 else "fail", P["name"]),
        Check("grp.house", "Attic hatch: where you land up in the roof space", f"{f1(area, 1)} m² ≥ {f1(need_h, 2)} m high",
              f"≥ {f1(need_a, 1)} m²", "ok" if area >= need_a - 1e-6 else ("warn" if area >= 0.5 * need_a else "fail"),
              f"next to the hatch; above the hatch itself ≥ {f1(over, 2)} m"),
        Check("grp.house", "Attic hatch: free floor for the unfolded ladder", "yes" if clear else "no",
              f"{f1(zone.bounds[2] - zone.bounds[0], 2)} × {f1(zone.bounds[3] - zone.bounds[1], 2)} m", "ok" if clear else "fail",
              "ladder reach and free space in front are assumptions — check the maker's sheet"),
    ]


# --- structure (good practice; the engineer decides) ----------------------------------------------------------------
def structure_checks(v):
    S = (region.load("structure") or {}).get("checks")
    out = []
    te = v.t_ext
    inner_w = v.W - 2 * te
    # walls across the house on the ground floor: gaps between rooms stacked in y, long enough to tie the facades
    ground = [r for r in v.rooms if r.level == "ground"]
    ys = {}
    for ra in (q for rm in ground for q in rm.rects):            # every rectangle of an L-shaped room counts
        for rb in (q for rm in ground for q in rm.rects):
            if 0.05 < rb[1] - ra[3] < 0.3:
                ov = min(ra[2], rb[2]) - max(ra[0], rb[0])
                if ov > 0:
                    key = round((ra[3] + rb[1]) / 2, 2)
                    ys[key] = ys.get(key, 0) + ov
    walls = sorted(y for y, length in ys.items() if length >= 0.6 * inner_w)
    lines = [0.0] + walls + [v.L]
    gap = max(b - a for a, b in zip(lines, lines[1:]))
    if S is None:
        out.append(not_checked("grp.struct", "Walls across the house, largest spacing", "structure", f"{f1(gap, 2)} m"))
    else:
        out.append(Check("grp.struct", "Walls across the house (east–west), largest spacing", f"{f1(gap, 2)} m",
                     f"≤ {f1(S['transverse_wall_spacing_max_m'], 1)} m",
                     "ok" if gap <= S["transverse_wall_spacing_max_m"] + 1e-6 else "warn", "the structural engineer confirms"))
        big = [o for o in v.openings if o.side and o.kind in ("window", "slide", "door") and o.width * (o.head - o.sill) >= S["big_opening_m2"]]
        out.append(Check("grp.struct", "Large openings (tie columns on both sides)", f"{len(big)}", f"≥ {f1(S['big_opening_m2'], 1)} m² each",
                     "info", "concrete tie columns on both sides of each"))
    ch = v.data.get("chimney")
    if ch:
        cx0, cy0, cx1, cy1 = ch["rect"]
        d_ridge = max(0.0, abs((cx0 + cx1) / 2 - v.W / 2) - (cx1 - cx0) / 2)
        if v.has_wings():          # winged body: the nearest ridge of the roof rectangles the chimney stands in
            cx, cy, ds = (cx0 + cx1) / 2, (cy0 + cy1) / 2, []
            for (rx0, ry0, rx1, ry1), _ in v.roof_rects():
                if rx0 <= cx <= rx1 and ry0 <= cy <= ry1:
                    if ry1 - ry0 >= rx1 - rx0:      # ridge along y, in the middle of the width
                        ds.append(abs(cx - (rx0 + rx1) / 2) - (cx1 - cx0) / 2)
                    else:
                        ds.append(abs(cy - (ry0 + ry1) / 2) - (cy1 - cy0) / 2)
            if ds:
                d_ridge = max(0.0, min(ds))
        out.append(Check("grp.struct", "Chimney close to the ridge", f"{f1(d_ridge, 2)} m from the ridge", "≤ 1.0 m",
                         "ok" if d_ridge <= 1.0 else "warn", "good draught, short stack above the roof, simple flashing"))
        fire = [f for f in v.data.get("furniture", []) if f["type"] == "fireplace"]
        liv = next((r for r in v.rooms if r.type == "living"), None)
        near = liv is not None and any(box(*f["rect"]).distance(box(*ch["rect"])) < 0.05 and
                                       liv.poly.buffer(0.05).contains(box(*f["rect"])) for f in fire)
        out.append(Check("grp.struct", "Fireplace or stove in the living room, on the chimney", "yes" if near else "no", "yes",
                         "ok" if near else "warn", "chimney top ≥ 0.5 m above the ridge (drawn on the facades)"))
    else:
        out.append(Check("grp.struct", "Chimney for a fireplace or stove", "missing", "1", "fail"))
    if "attic" in v.levels:
        out.append(Check("grp.struct", "Chimney straight from the ground floor through the roof", "yes" if ch else "no", "yes",
                         "ok" if ch else "warn", "passes through bedroom 2 between the wardrobes" if ch else ""))
        up = [r for r in v.rooms if r.level == "attic" and r.type in ("bath", "shower", "wc")]
        down = [r for r in v.rooms if r.level == "ground" and r.type in ("bath", "shower", "wc", "kitchen")]
        ok = all(any(rect_gap(a.rect, b.rect)[0] <= 0.5 for b in down) for a in up) if up else True
        out.append(Check("grp.struct", "Attic sanitary rooms over or next to the ones below", "yes" if ok else "no",
                         "one drain stack", "ok" if ok else "warn"))
        out.append(Check("grp.struct", "Attic partitions", "light (plasterboard on studs)", "masonry only over a wall below",
                         "info", "exterior and knee walls stand on the ground-floor walls"))
        if (v.data.get("floor") or {}).get("type") == "timber_exposed":
            out.append(Check("grp.struct", "Floor over the ground floor", "timber, exposed beams", "engineer's design",
                             "info", "RC ring beam at floor level, braced deck (diaphragm); waterproofing under the attic shower"))
    return out
