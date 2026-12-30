"""How much free yard is left behind the back porch or terrace of a model, on its real place on the plot: depth to the back boundary,
width, area, and all the free land.

    python <skill>/scripts/back_yard.py houses/<house> <ID>      # -> plans/<ID>_back_yard.svg and .json
"""
import json
import sys
from pathlib import Path

import yaml
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate as G  # noqa: E402
from houseplan import region  # noqa: E402
from houseplan.i18n import num, pick  # noqa: E402
from houseplan.site import Site  # noqa: E402
from houseplan.site_svg import render as render_site  # noqa: E402
from houseplan.variant import Variant  # noqa: E402

HOUSE, vid = Path(sys.argv[1]), sys.argv[2]
site = Site.load(HOUSE, {})
house = yaml.safe_load((HOUSE / "house.yaml").read_text(encoding="utf-8"))
region.use(HOUSE, house)
LANG = house.get("language") or "en"
L = lambda ro, en: pick(LANG, ro, en)
need = G.need_for(site, house, site.rules.get("setback_street_m"))
v = Variant.load(HOUSE / "variants" / f"{vid}.yaml")
found = G.find_placement(site, v, need, need["east"])
if not found:
    sys.exit(f"{vid} does not fit on the plot with the current rules")
pl, lot = found[0], site.lot
P = lambda pts: pl.poly(pts)                                   # house coordinates → site polygon
t = v.data["terrace"]["rect"]
y_edge = t[3]                                                  # the porch's outer edge
ts = v.terrace_steps()
y_steps = ts[0][3] if ts else y_edge
body = P(list(v.body().exterior.coords))
porch = P([(t[0], t[1]), (t[2], t[1]), (t[2], t[3]), (t[0], t[3])])
steps = P([(ts[0][0], ts[0][1]), (ts[0][2], ts[0][1]), (ts[0][2], ts[0][3]), (ts[0][0], ts[0][3])]) if ts else Polygon()
behind = P([(-200, y_edge), (200, y_edge), (200, y_edge + 400), (-200, y_edge + 400)]).intersection(lot)
yard = behind.difference(steps)
built = unary_union([body, porch, steps])
free_all = lot.difference(built)


def ray(x):
    """Distance from the porch edge line, straight back (along the house axis), to the plot boundary."""
    a = P([(x, y_edge), (x, y_edge + 0.001), (x + 0.001, y_edge)])
    b = P([(x, y_edge + 400), (x, y_edge + 400.001), (x + 0.001, y_edge + 400)])
    pa, pb = Point(a.exterior.coords[0]), Point(b.exterior.coords[0])
    hit = LineString([pa, pb]).intersection(lot.exterior)
    pts = [hit] if hit.geom_type == "Point" else list(getattr(hit, "geoms", []))
    pts = [q for q in pts if q.geom_type == "Point"]
    return (min(pa.distance(q) for q in pts), pa, min(pts, key=pa.distance)) if pts else (None, pa, None)


# where the yard is, across the house's x direction (from the west fence to the east fence at the porch line)
xs = [x / 10 for x in range(-60, 140)]
inside = [x for x in xs if lot.contains(Point(P([(x, y_edge + 0.5), (x, y_edge + 0.501), (x + 0.001, y_edge + 0.5)]).exterior.coords[0]))]
x_w, x_e = min(inside), max(inside)
depths = [(x, ray(x)[0]) for x in [t[0], (t[0] + t[2]) / 2, t[2]]]       # the porch's west edge, middle, east edge


def width_at(dy):
    """Width of the plot across the house axis, dy metres behind the porch edge."""
    row = [x for x in xs if lot.contains(Point(P([(x, y_edge + dy), (x, y_edge + dy + 0.001),
                                                   (x + 0.001, y_edge + dy)]).exterior.coords[0]))]
    return round(max(row) - min(row), 1) if row else 0.0
widths = {dy: width_at(dy) for dy in (1, 5, 10, 15, 20)}
mid_d, mid_a, mid_b = ray((t[0] + t[2]) / 2)
res = {"variant": vid, "lot_m2": round(lot.area, 1), "house_footprint_m2": round(body.area, 1),
       "porch_m2": round(porch.area, 1), "steps_m2": round(steps.area, 1),
       "yard_behind_porch_m2": round(yard.area, 1), "free_land_total_m2": round(free_all.area, 1),
       "yard_width_at_porch_m": round(x_e - x_w, 2),
       "depth_at_porch_west_edge_m": round(depths[0][1], 1), "depth_porch_middle_m": round(depths[1][1], 1),
       "depth_at_porch_east_edge_m": round(depths[2][1], 1), "depth_from_steps_m": round(mid_d - (y_steps - y_edge), 1),
       "width_behind_porch_m": widths}
print(json.dumps(res, indent=1, ensure_ascii=False))
(HOUSE / "plans" / f"{vid}_back_yard.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
# drawing: the plot, the house, the yard behind the porch in green, its depth and width
lines = []
for x, d in depths:
    _, a, b = ray(x)
    lines.append({"line": [(a.x, a.y), (b.x, b.y)], "label": f"{num(d, 1, LANG)} m"})
wa = P([(x_w, y_edge + 1.0), (x_w, y_edge + 1.001), (x_w + 0.001, y_edge + 1.0)]).exterior.coords[0]
wb = P([(x_e, y_edge + 1.0), (x_e, y_edge + 1.001), (x_e + 0.001, y_edge + 1.0)]).exterior.coords[0]
lines.append({"line": [wa, wb], "label": f"{num(x_e - x_w, 1, LANG)} m"})
svg = render_site(site, f"{vid} — " + L("curtea din spatele prispei", "the yard behind the porch"),
                  LANG, subtitle=(f"{L('curtea liberă după prispă', 'free yard behind the porch')}: {num(yard.area, 0, LANG)} m² · "
                                  f"{L('tot terenul liber', 'all the free land')}: {num(free_all.area, 0, LANG)} m² {L('din', 'of')} {num(lot.area, 0, LANG)} m²"),
                  zones=[(yard, "#d9ecc9", "#3a7d2a", f"{L('curtea din spate', 'back yard')} {num(yard.area, 0, LANG)} m²")],
                  overlays=[{"coords": list(porch.exterior.coords), "fill": "#e9dcc4", "stroke": "#8a6a42", "sw": 1,
                             "label": L("prispa", "porch")},
                            {"coords": list(body.exterior.coords), "fill": "#f2c48d", "stroke": "#8a4b0f", "label": vid}]
                  + ([{"coords": list(steps.exterior.coords), "fill": "#e4ded3", "stroke": "#9a9184", "sw": 0.8}] if ts else [])
                  + lines)
(HOUSE / "plans" / f"{vid}_back_yard.svg").write_text(svg, encoding="utf-8")
