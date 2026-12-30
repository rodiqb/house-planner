"""Quantities, indicative cost and rough duration of a variant."""
import math

import yaml

from . import region
from .checks import areas, regime

TILED_FLOOR = {"bath", "wc", "shower", "kitchen", "hall", "tech"}
WET = {"bath", "wc", "shower"}


def load_costs():
    """The place's unit prices, or None while they are not all known: a partial estimate would mislead."""
    return region.load("costs")


def quantities(v):
    d = v.data
    hd = d.get("heights", {})
    r = v.roof()
    pitch = math.radians(r.get("pitch", 40))
    W, L, te = v.W, v.L, v.t_ext
    is_pm = regime(v) == "P+M"
    A = areas(v)

    body = v.body().area
    perim = v.body().length                  # an L or T has a longer perimeter than its bounding box
    inner_area = v.inner().area
    rp = v.data.get("recessed_porch")
    if rp:                     # the recess adds its two side walls to the exterior walls
        rx0, ry0, rx1, ry1 = rp["rect"]
        perim += 2 * ((rx1 - rx0) if rp.get("side", "W") in ("W", "E") else (ry1 - ry0))
    wall_h = hd.get("ground_clear", 2.65) + hd.get("slab", 0.3)
    ext_gross = perim * wall_h
    knee = r.get("knee", 1.0 if is_pm else 0) or 0      # knee wall, or a raised wall plate on a single storey
    ext_gross += perim * knee
    if is_pm:
        # gable ends above the knee wall: full gable = triangle; half-hip ends keep part of it
        rise = (W / 2) * math.tan(pitch)
        for end in ("north", "south"):
            kind = r.get(end, "gable")
            if kind == "gable":
                ext_gross += 0.5 * W * rise
            elif kind == "half_hip":
                ext_gross += 0.5 * W * rise * 0.5
    win = sum(o.width * (o.head - o.sill) for o in v.openings if o.side and o.kind in ("window", "slide"))
    doors_area = sum(o.width * 2.1 for o in v.openings if o.side and o.kind == "door")
    ext_net = ext_gross - win - doors_area

    # interior walls: half of (sum of room perimeters − inner perimeter), per level
    int_len = 0.0
    for lvl in v.levels:
        rooms = v.rooms_on(lvl)
        p_rooms = sum(rm.poly.length for rm in rooms)     # an L-shaped room: the perimeter of its outline
        p_in = v.inner().length
        int_len += max(p_rooms - p_in, 0) / 2
    int_h = hd.get("ground_clear", 2.65)
    int_area = int_len * int_h * (0.85 if is_pm else 1.0)

    # main roof over the body, the porch (and the terrace when it is under the main roof), each side with its own
    # overhang; otherwise the covered terrace has its own low lean-to roof
    t_ = v.data.get("terrace")
    under_main = bool(t_) and t_.get("roof") == "main"
    main_roof = v.roof_outline(porch_roof=False)
    pr = v.porch_roof()
    if pr is not None:                       # over the porch a gentler roof replaces the main eave
        roof_area = (main_roof.difference(pr).area / math.cos(pitch)
                     + pr.area / math.cos(math.radians(v.data["porch"].get("roof_pitch", 20))))
    else:
        roof_area = main_roof.area / math.cos(pitch)
    terrace_roof = 0.0
    if t_ and not under_main:
        tx0, ty0, tx1, ty1 = t_["rect"]
        ov = 0.3
        terrace_roof = (tx1 - tx0 + 2 * ov) * (ty1 - ty0 + ov) / math.cos(math.radians(t_.get("roof_pitch", 7)))
    porch_terrace = sum(g.area for g in (v.porch(), v.terrace(), v.recessed_porch()) if g is not None)

    # floors: tiles in wet rooms, kitchen, hall and technical room; laminate elsewhere
    tiled_floor = dry_floor = wall_tiles = 0.0
    for rm in v.rooms:
        a = v.room_floor(rm).area
        if rm.type in TILED_FLOOR:
            tiled_floor += a
        elif rm.type not in ("stairs",):
            dry_floor += a
        if rm.type in WET:
            wall_tiles += max(2 * (rm.w + rm.l) * 2.1 - 0.8 * 2.1, 0)
        if rm.type == "kitchen":
            wall_tiles += 1.8   # splashback
    n_ext_doors = sum(1 for o in v.openings if o.side and o.kind == "door")
    n_int_doors = sum(1 for o in v.openings if not o.side and o.kind == "door")
    n_slide = sum(1 for o in v.openings if not o.side and o.kind == "slide")
    n_bath = sum(1 for rm in v.rooms if rm.type == "bath")
    n_wc = sum(1 for rm in v.rooms if rm.type == "wc")
    n_shower = sum(1 for rm in v.rooms if rm.type == "shower")
    return {
        "footprint_body": body, "footprint_total": v.footprint().area, "perimeter": perim,
        "ext_wall_gross": ext_gross, "ext_wall_net": ext_net, "windows_m2": win, "int_wall_m2": int_area,
        "roof_m2": roof_area, "porch_terrace_m2": porch_terrace, "railing_m": sum(l_.length for l_ in v.railings()),
        "usable": A["total"],
        "slab_m2": inner_area if is_pm else 0.0,
        "ceiling_m2": 0.0 if is_pm else inner_area,
        "attic_slope_m2": (inner_area / math.cos(pitch)) if is_pm else 0.0,
        "ext_doors": n_ext_doors, "int_doors": n_int_doors, "sliding_doors": n_slide,
        "stairs": sum(1 + 0.15 * sum(1 for p_ in st["parts"] if p_["kind"] == "landing") for st in v.stairs()), "chimney": 1 if v.data.get("chimney") else 0,
        "levels": len(v.levels), "baths": n_bath, "wcs": n_wc, "showers": n_shower,
        "roof_windows": len(v.data.get("roof_windows", [])),
        "tiles_m2": tiled_floor + wall_tiles, "floors_m2": dry_floor, "terrace_roof_m2": terrace_roof,
    }


def estimate(v):
    """Cost lines (name, stage, materials, labour), totals per stage (also cumulative) and rough duration."""
    c = load_costs()
    if c is None:
        q = quantities(v)
        p = region.path("costs")
        r = ((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("range_per_m2") or {}) if p else {}
        rough = None
        if r.get("low") and r.get("high"):          # published turnkey prices per built m²: a range for the house, not for comparing variants
            rough = (r["low"] * q["footprint_body"], r["high"] * q["footprint_body"])
            if q["slab_m2"]:
                rough = tuple(x * 2 for x in rough)
            digits = 1 - math.floor(math.log10(rough[1]))          # two figures: more would look exact
            rough = tuple(round(x, digits) for x in rough)
        return {"priced": False, "quantities": q, "total": None, "rough": rough}
    rates = c["rates"]
    R = {k: v_["price"] for k, v_ in rates.items()}
    q = quantities(v)
    pm = bool(q["slab_m2"])
    timber = (v.data.get("floor") or {}).get("type") == "timber_exposed"
    items = [   # (name, rate key for stage and labour share, amount)
        ("Foundation and ground slab", "foundation_ground_slab", q["footprint_body"] * R["foundation_ground_slab"]),
        ("Exterior walls", "ext_wall", q["ext_wall_net"] * R["ext_wall"]),
        ("Interior walls", "int_wall", q["int_wall_m2"] * R["int_wall"]),
        (("Timber floor with exposed beams" if timber else "Floor over ground floor"),
         ("timber_floor" if timber else "slab"), q["slab_m2"] * R["timber_floor" if timber else "slab"]),
        ("Roof (structure and metal sheet)", "roof", q["roof_m2"] * R["roof"]),
        ("Chimney", "chimney", q["chimney"] * (R["chimney"] + R["chimney_extra_level"] * (q["levels"] - 1))),
        ("Windows and exterior doors", "windows",
         q["windows_m2"] * R["windows"] + q["roof_windows"] * R["roof_window"] + q["ext_doors"] * R["ext_door"]),
        ("Facade insulation and render", "facade_insulation", q["ext_wall_gross"] * R["facade_insulation"]),
        ("Attic insulation and linings" if pm else "Ceiling insulation and plasterboard",
         "attic_insulation" if pm else "ceiling_cold_roof",
         q["attic_slope_m2"] * R["attic_insulation"] + q["ceiling_m2"] * R["ceiling_cold_roof"]),
        ("Installation pipes and wiring", "installations_rough", q["usable"] * R["installations_rough"]),
        ("Plaster and screeds", "plaster_screed", q["usable"] * R["plaster_screed"]),
        ("Porch and terrace (floor, posts)", "porch_terrace", q["porch_terrace_m2"] * R["porch_terrace"]),
        ("Timber railing of the porch", "porch_railing", q["railing_m"] * R["porch_railing"]),
        ("Terrace roof (lean-to)", "terrace_roof", q["terrace_roof_m2"] * R["terrace_roof"]),
        ("Skim coat and paint", "skim_paint", q["usable"] * R["skim_paint"]),
        ("Floors (laminate)", "floors", q["floors_m2"] * R["floors"]),
        ("Floor and wall tiles", "tiles", q["tiles_m2"] * R["tiles"]),
        ("Interior doors", "int_door", q["int_doors"] * R["int_door"] + q["sliding_doors"] * R["sliding_door"]),
        ("Stairs", "stairs", q["stairs"] * R["stairs"]),
        ("Radiators, sockets, light fittings", "installations_final", q["usable"] * R["installations_final"]),
        ("Boiler", "boiler", R["boiler"]),
        ("Sanitary fixtures", "bathroom_fixtures",
         q["baths"] * R["bathroom_fixtures"] + q["wcs"] * R["wc_fixtures"] + q["showers"] * R["shower_fixtures"]),
    ]
    lines = []
    for name, key, amount in items:
        if amount > 0:
            lab = rates[key]["labour"]
            lines.append({"name": name, "stage": rates[key]["stage"], "materials": amount * (1 - lab), "labour": amount * lab})
    misc = rates["site_and_misc"]
    stage_ids = [st["id"] for st in c["stages"]]
    for sid in stage_ids:   # site setup and small items, spread over the stages
        sub = sum(l_["materials"] + l_["labour"] for l_ in lines if l_["stage"] == sid)
        amount = sub * misc["price"]
        lines.append({"name": "Site setup and misc.", "stage": sid,
                      "materials": amount * (1 - misc["labour"]), "labour": amount * misc["labour"]})
    lines.sort(key=lambda l_: stage_ids.index(l_["stage"]))

    D = c["durations"]
    fin = D["finishes"]["per_m2_usable"] * q["usable"]
    days = {
        "rosu": (D["foundation"]["base"] + D["foundation"]["per_m2_footprint"] * q["footprint_body"]
                 + D["walls"]["per_m2_wall"] * (q["ext_wall_net"] + q["int_wall_m2"])
                 + (D["slab"]["base"] + D["slab"]["wait"] if pm else 0)
                 + D["roof"]["base"] + D["roof"]["per_m2_roof"] * q["roof_m2"]),
        "gri": (D["windows_doors"]["base"]
                + D["installations_rough"]["base"] + D["installations_rough"]["per_m2_usable"] * q["usable"]
                + D["plaster_screed"]["per_m2_usable"] * q["usable"]
                + D["facade"]["per_m2_facade"] * q["ext_wall_gross"]
                + (D["stairs_attic"]["base"] if pm else 0)),
        "alb": 0.3 * fin,
        "cheie": 0.7 * fin,
    }
    stages, cum = [], 0.0
    for st in c["stages"]:
        mat = sum(l_["materials"] for l_ in lines if l_["stage"] == st["id"])
        lab = sum(l_["labour"] for l_ in lines if l_["stage"] == st["id"])
        cum += mat + lab
        stages.append({"id": st["id"], "name": st["name"], "includes": st["includes"], "materials": mat, "labour": lab,
                       "total": mat + lab, "cumulative": cum, "days": days.get(st["id"], 0)})
    total = cum
    by_id = {st["id"]: st for st in stages}
    return {"priced": True, "lines": lines, "stages": stages, "total": total, "shell": by_id["rosu"]["cumulative"],
            "grey": by_id["gri"]["cumulative"], "white": by_id["alb"]["cumulative"],
            "materials": sum(l_["materials"] for l_ in lines), "labour": sum(l_["labour"] for l_ in lines),
            "not_included": c.get("not_included", {}), "quantities": q, "days": sum(days.values())}
