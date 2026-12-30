"""Site drawing as SVG: boundary, edge lengths, existing buildings, buildable zones, proposed house."""
import math

from . import region
from .i18n import num, t

PX_PER_M = 14
MARGIN_M = 6


def default_zones(site, lang):
    """The two standard zones: no windows towards neighbours / windows towards both neighbours."""
    ur = site.rules
    sides = {k: d for k, d in (ur.get("setback_sides_m") or {}).items() if d is not None}
    if "with_windows" not in sides:                         # the plot's papers say nothing: the place's general distance
        d = (region.load("boundaries") or {}).get("window_view_parallel_min_m")
        if d is not None:
            sides["with_windows"] = d
    base = {"street": ur.get("setback_street_m", 0) or 0, "rear": ur.get("setback_rear_m", 0) or 0}
    zones = []
    if "without_windows" in sides:
        d = sides["without_windows"]
        z = site.zone({**base, "west": d, "east": d})
        if z is not None:
            zones.append((z, "#d8ecc8", "none", t("zone_no_windows", lang, d=num(d, 1, lang), a=f"{z.area:.0f}")))
    if "with_windows" in sides:
        d = sides["with_windows"]
        z = site.zone({**base, "west": d, "east": d})
        if z is not None:
            zones.append((z, "none", "#3a7d2a", t("zone_windows", lang, d=num(d, 1, lang), a=f"{z.area:.0f}")))
    return zones


def render(site, title, lang="en", zones=None, overlays=(), subtitle=None):
    """zones: list of (polygon, fill, stroke, label); defaults to the two standard zones.
    overlays: list of dict {coords, fill, stroke, label, dash} drawn over the site (e.g. the proposed house), or
    {line: [(x, y), (x, y)], label} for a short dimension line (e.g. roof edge to a boundary)."""
    data = site.data
    pts = site.pts
    order = site.order
    xs = [x for x, _ in pts.values()]
    ys = [y for _, y in pts.values()]
    w_m = max(xs) - min(xs) + 2 * MARGIN_M
    h_m = max(ys) - min(ys) + 2 * MARGIN_M
    x0, ytop = min(xs) - MARGIN_M, max(ys) + MARGIN_M

    def sx(x):
        return (x - x0) * PX_PER_M

    def sy(y):
        return (ytop - y) * PX_PER_M

    def poly(coords):
        return " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in coords)

    W, H = w_m * PX_PER_M, h_m * PX_PER_M + 40
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}" '
        'font-family="Helvetica, Arial, sans-serif">',
        f'<rect width="{W:.0f}" height="{H:.0f}" fill="white"/>',
        f'<text x="10" y="20" font-size="14" font-weight="bold">{title}</text>',
        f'<text x="10" y="37" font-size="11" fill="#555">{subtitle or t("site_sub", lang, area=data["area_m2"])}</text>',
        '<g transform="translate(0,40)">',
        f'<polygon points="{poly(pts[i] for i in order)}" fill="#f3f7ee" stroke="#222" stroke-width="2"/>',
    ]

    legend = []
    if zones is None:
        zones = default_zones(site, lang)
    for z, fill, stroke, label in zones:
        dash = ' stroke-dasharray="6,3"' if stroke != "none" else ""
        out.append(f'<polygon points="{poly(z.exterior.coords)}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{dash}/>')
        legend.append((fill, stroke, label))

    for b in data.get("existing_buildings", []):
        cx = sum(x for x, _ in b["polygon"]) / len(b["polygon"])
        cy = sum(y for _, y in b["polygon"]) / len(b["polygon"])
        status = b.get("status", "existing")
        gone = status in ("demolished", "to demolish")
        out.append(f'<polygon points="{poly(b["polygon"])}" fill="{"none" if gone else "#e6e6e6"}" stroke="#999" '
                   f'stroke-width="1" stroke-dasharray="5,3"/>')
        out.append(f'<text x="{sx(cx):.1f}" y="{sy(cy):.1f}" font-size="10" text-anchor="middle" fill="#888">'
                   f'{b["id"]} {t("status." + status, lang)}</text>')

    for o in overlays:
        if o.get("line"):
            (ax_, ay_), (bx_, by_) = o["line"]
            out.append(f'<line x1="{sx(ax_):.1f}" y1="{sy(ay_):.1f}" x2="{sx(bx_):.1f}" y2="{sy(by_):.1f}" '
                       f'stroke="#b0302a" stroke-width="1.5"/>')
            out.append(f'<text x="{sx(bx_) + 4:.1f}" y="{sy(by_) + 4:.1f}" font-size="10" fill="#b0302a">{o["label"]}</text>')
            continue
        dash = f' stroke-dasharray="{o["dash"]}"' if o.get("dash") else ""
        out.append(f'<polygon points="{poly(o["coords"])}" fill="{o.get("fill", "#f2c48d")}" '
                   f'stroke="{o.get("stroke", "#8a4b0f")}" stroke-width="{o.get("sw", 1.5)}"{dash}/>')
        if o.get("label"):
            ox = sum(x for x, _ in o["coords"]) / len(o["coords"])
            oy = sum(y for _, y in o["coords"]) / len(o["coords"])
            out.append(f'<text x="{sx(ox):.1f}" y="{sy(oy):.1f}" font-size="11" font-weight="bold" text-anchor="middle" '
                       f'dominant-baseline="middle">{o["label"]}</text>')

    # edge lengths, written outside the lot
    cxl, cyl = sum(xs) / len(xs), sum(ys) / len(ys)
    for i, a in enumerate(order):
        b = order[(i + 1) % len(order)]
        (ax, ay), (bx, by) = pts[a], pts[b]
        length = math.dist(pts[a], pts[b])
        mx, my = (ax + bx) / 2, (ay + by) / 2
        nx, ny = -(by - ay) / length, (bx - ax) / length
        if (mx - cxl) * nx + (my - cyl) * ny < 0:
            nx, ny = -nx, -ny
        ang = math.degrees(math.atan2(-(by - ay), bx - ax))
        if ang > 90:
            ang -= 180
        if ang < -90:
            ang += 180
        tx, ty = sx(mx + nx * 0.9), sy(my + ny * 0.9)
        out.append(f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="10" fill="#b03030" text-anchor="middle" '
                   f'dominant-baseline="middle" transform="rotate({ang:.1f} {tx:.1f} {ty:.1f})">{num(length, 2, lang)}</text>')

    for i in order:
        x, y = pts[i]
        out.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="3" fill="#222"/>')
        out.append(f'<text x="{sx(x) + 5:.1f}" y="{sy(y) - 5:.1f}" font-size="10" font-weight="bold">{i}</text>')

    for n in data.get("neighbors", []):
        e = n["edge"]
        mx = sum(pts[k][0] for k in e) / len(e)
        my = sum(pts[k][1] for k in e) / len(e)
        dx, dy = mx - cxl, my - cyl
        d = math.hypot(dx, dy) or 1
        tx, ty = sx(mx + dx / d * 3.5), sy(my + dy / d * 3.5)
        out.append(f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="10" fill="#777" text-anchor="middle">{t("neighbour", lang, p=n["parcel"])}</text>')

    # north arrow and scale bar
    nx0, ny0 = W - 40, 30
    out.append(f'<polygon points="{nx0},{ny0 - 18} {nx0 - 8},{ny0 + 8} {nx0},{ny0 + 2} {nx0 + 8},{ny0 + 8}" fill="#222"/>')
    out.append(f'<text x="{nx0}" y="{ny0 + 22}" font-size="12" text-anchor="middle" font-weight="bold">N</text>')
    bx0, by0 = 15, h_m * PX_PER_M - 15
    out.append(f'<line x1="{bx0}" y1="{by0}" x2="{bx0 + 10 * PX_PER_M}" y2="{by0}" stroke="#222" stroke-width="3"/>')
    out.append(f'<text x="{bx0}" y="{by0 - 6}" font-size="10">0</text>')
    out.append(f'<text x="{bx0 + 10 * PX_PER_M}" y="{by0 - 6}" font-size="10" text-anchor="end">10 m</text>')

    for k, (fill, stroke, label) in enumerate(legend):
        ly = by0 - 40 - 18 * k
        dash = ' stroke-dasharray="6,3"' if stroke != "none" else ""
        out.append(f'<rect x="{bx0}" y="{ly - 9}" width="18" height="11" fill="{fill}" stroke="{stroke}"{dash}/>')
        out.append(f'<text x="{bx0 + 24}" y="{ly}" font-size="10">{label}</text>')
    if legend:
        s = site.rules.get("setback_street_m")
        out.append(f'<text x="{bx0}" y="{by0 - 40 - 18 * len(legend)}" font-size="10" fill="#777">'
                   f'{t("setbacks_note", lang, s=num(s, 1, lang))}</text>')

    out.append("</g></svg>")
    return "\n".join(out)
