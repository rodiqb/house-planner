"""Roof plan (seen from above) of a winged body: the faces of the hipped roof, its ridges, hips and valleys, the
eaves, and — dotted underneath — the walls, the porch or terrace floor and its posts.

The roof is the one the elevations draw (Variant.roof_rects): each rectangle carries a hipped roof, height growing
with the distance to its nearest face; where rectangles overlap the highest wins. A roof face is therefore one
(rectangle, face) pair where that face is the nearest one of its rectangle and that rectangle is the highest; faces
in the same plane (same side, same face line) are merged. Edges between two faces are classified by where the water
runs: into the edge on both sides → valley; away on both sides → ridge (if the faces slope opposite ways) or hip."""
import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import linemerge, unary_union

from .i18n import num, t
from .render_plan import Canvas

SIDES = "WENS"
DOWN = {"W": (-1.0, 0.0), "E": (1.0, 0.0), "N": (0.0, -1.0), "S": (0.0, 1.0)}   # downhill, house coordinates
BIG = 1e3


def _dist(rect, side):
    """The distance to a face of a rectangle as an affine function a·x + b·y + c."""
    x0, y0, x1, y1 = rect
    return {"W": (1.0, 0.0, -x0), "E": (-1.0, 0.0, x1), "N": (0.0, 1.0, -y0), "S": (0.0, -1.0, y1)}[side]


def _half(a, b, c):
    """The half-plane a·x + b·y + c ≥ 0 as a (very large) polygon."""
    n = math.hypot(a, b)
    if n < 1e-12:
        return box(-BIG, -BIG, BIG, BIG) if c >= 0 else Polygon()
    a, b, c = a / n, b / n, c / n
    px, py = -a * c, -b * c                      # the point of the line closest to the origin
    dx, dy = -b, a
    return Polygon([(px - BIG * dx, py - BIG * dy), (px + BIG * dx, py + BIG * dy),
                    (px + BIG * dx + BIG * a, py + BIG * dy + BIG * b), (px - BIG * dx + BIG * a, py - BIG * dy + BIG * b)])


def _diff(f, g):
    return (f[0] - g[0], f[1] - g[1], f[2] - g[2])


def faces(v):
    """[(side, face line, polygon)] — the roof faces in plan, house coordinates."""
    rr = v.roof_rects()
    doms = [box(x0 - ov["W"], y0 - ov["N"], x1 + ov["E"], y1 + ov["S"]) for (x0, y0, x1, y1), ov in rr]
    big = box(-BIG, -BIG, BIG, BIG)
    found = {}
    for i, (rect, _) in enumerate(rr):
        for k in SIDES:
            fk = _dist(rect, k)
            cell = doms[i]
            for l in SIDES:                        # k is this rectangle's nearest face here
                if l != k:
                    cell = cell.intersection(_half(*_diff(_dist(rect, l), fk)))
            for j, (rj, _) in enumerate(rr):       # and this rectangle is the highest here
                if j == i or cell.is_empty:
                    continue
                higher = unary_union([_half(*_diff(fk, _dist(rj, l))) for l in SIDES])
                cell = cell.intersection(unary_union([big.difference(doms[j]), higher]))
            if cell.is_empty or cell.area < 1e-4:
                continue
            line = {"W": rect[0], "E": rect[2], "N": rect[1], "S": rect[3]}[k]
            key = (k, round(line, 4))
            found[key] = found[key].union(cell) if key in found else cell
    out = []
    for (k, line), g in found.items():
        g = g.buffer(0)
        for p in getattr(g, "geoms", [g]):
            if p.area > 1e-3:
                out.append((k, line, p))
    return out


def edges(fs):
    """[(kind, LineString)] between roof faces: valley, ridge or hip."""
    out = []
    for i, (ka, _, a) in enumerate(fs):
        for kb, _, b in fs[i + 1:]:
            shared = a.boundary.intersection(b.buffer(1e-5))     # tolerant: the two faces meet up to rounding
            parts = [g for g in getattr(shared, "geoms", [shared]) if g.geom_type in ("LineString", "MultiLineString")]
            if not parts:
                continue
            u = unary_union(parts)
            if u.is_empty:
                continue
            merged = linemerge(u) if u.geom_type == "MultiLineString" else u
            for ln in getattr(merged, "geoms", [merged]):
                if ln.length < 0.05:
                    continue
                (x0, y0), (x1, y1) = ln.coords[0], ln.coords[-1]
                m = ln.interpolate(0.5, normalized=True)
                ex, ey = (x1 - x0) / ln.length, (y1 - y0) / ln.length
                nx, ny = -ey, ex
                if a.distance(Point(m.x + 0.03 * nx, m.y + 0.03 * ny)) > a.distance(Point(m.x - 0.03 * nx, m.y - 0.03 * ny)):
                    nx, ny = -nx, -ny               # (nx, ny) now points into face a
                da, db = DOWN[ka], DOWN[kb]
                into_a = da[0] * nx + da[1] * ny < -1e-6
                into_b = -(db[0] * nx + db[1] * ny) < -1e-6
                if into_a and into_b:
                    kind = "valley"
                elif da[0] * db[0] + da[1] * db[1] < -0.99:
                    kind = "ridge"
                else:
                    kind = "hip"
                out.append((kind, ln))
    return out


def _shade(side, north):
    """Grey of a roof face: lighter the more it faces the sun (south-west, in the real orientation)."""
    dx, dy = DOWN[side]
    nx, ny = north if north is not None else (0.0, -1.0)
    ex, ey = -ny, nx                            # house-coordinates direction of true east
    sun = (-(0.45 * ex) - 0.9 * nx, -(0.45 * ey) - 0.9 * ny)   # towards the south-west
    s = (dx * sun[0] + dy * sun[1]) / math.hypot(*sun)
    lo, hi = (0x3b, 0x40, 0x46), (0x7a, 0x81, 0x89)
    f = 0.5 + 0.5 * s
    return "#" + "".join(f"{round(p + (q - p) * f):02x}" for p, q in zip(lo, hi))


def roof_plan(v, north=None, title="", lang="en"):
    """SVG of the roof seen from above; None for a body without wings (its roof is drawn in the elevations)."""
    if not v.has_wings():
        return None
    fs = faces(v)
    roof = unary_union([p for *_, p in fs])
    ground = [g for g in (v.terrace(), v.porch()) if g is not None]
    x0, y0, x1, y1 = unary_union([roof] + ground).bounds
    c = Canvas(x0 - 0.6, y0 - 0.6, x1 + 0.6, y1 + 0.6, title_h=62)
    pts = lambda g: " ".join(f"{c.X(x):.1f},{c.Y(y):.1f}" for x, y in g.exterior.coords)
    for k, _, p in fs:
        c.raw(f'<polygon points="{pts(p)}" fill="{_shade(k, north)}" stroke="#2b2e31" stroke-width="0.6"/>')
    # under the roof, dotted: the walls, the porch / terrace floor and its posts
    for g in [v.body()] + ground:
        c.raw(f'<polygon points="{pts(g)}" fill="none" stroke="#e8e2d6" stroke-width="1.2" stroke-dasharray="2,3"/>')
    for key in ("terrace", "porch"):
        for px, py in (v.data.get(key) or {}).get("posts", []):
            c.rect((px - 0.09, py - 0.09, px + 0.09, py + 0.09), fill="#8a6a42", stroke="#e8e2d6", sw=1)
    ch = v.data.get("chimney")
    if ch:
        c.rect(ch["rect"], fill="#7d7a74", stroke="#3a3835", sw=1)
    style = {"ridge": ("#141618", 3.0, None), "hip": ("#1d1f22", 1.4, None), "valley": ("#4fa3e0", 2.6, "7,4")}
    es = edges(fs)
    for kind, ln in es:
        col, sw, dash = style[kind]
        d = f' stroke-dasharray="{dash}"' if dash else ""
        p = " ".join(f"{c.X(x):.1f},{c.Y(y):.1f}" for x, y in ln.coords)
        c.raw(f'<polyline points="{p}" fill="none" stroke="{col}" stroke-width="{sw}"{d} stroke-linecap="round"/>')
    for kind in ("valley", "ridge"):            # name the valleys and the longest ridge on the drawing
        lines = [ln for k_, ln in es if k_ == kind]
        for ln in (lines if kind == "valley" else sorted(lines, key=lambda g: -g.length)[:1]):
            m = ln.interpolate(0.5, normalized=True)
            c.text(m.x + 0.35, m.y - 0.25, t(f"roof_{kind}", lang), size=11, anchor="start", fill="#ffffff",
                   weight="bold")
    c.raw(f'<polygon points="{pts(roof)}" fill="none" stroke="#141618" stroke-width="1.6"/>')
    # overall size of the roof
    bx0, by0, bx1, by1 = roof.bounds
    c.line((bx0, by0 - 0.35), (bx1, by0 - 0.35), stroke="#333", sw=0.8)
    c.text((bx0 + bx1) / 2, by0 - 0.5, f"{num(bx1 - bx0, 2, lang)} m", size=11)
    c.line((bx0 - 0.35, by0), (bx0 - 0.35, by1), stroke="#333", sw=0.8)
    c.text(bx0 - 0.5, (by0 + by1) / 2, f"{num(by1 - by0, 2, lang)} m", size=11, rot=-90)
    if north is not None:
        nx, ny = north
        ax, ay = c.W - 42, c.th + 36
        L = 20
        px, py = -ny, nx
        tip = (ax + nx * L, ay + ny * L)
        b1 = (ax - nx * L * 0.6 + px * 8, ay - ny * L * 0.6 + py * 8)
        b2 = (ax - nx * L * 0.6 - px * 8, ay - ny * L * 0.6 - py * 8)
        c.raw(f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {b1[0]:.1f},{b1[1]:.1f} {ax:.1f},{ay:.1f} '
              f'{b2[0]:.1f},{b2[1]:.1f}" fill="#222"/>')
        c.raw(f'<text x="{ax + nx * (L + 12):.1f}" y="{ay + ny * (L + 12):.1f}" font-size="12" font-weight="bold" '
              f'text-anchor="middle" dominant-baseline="middle">N</text>')
    c.raw(f'<text x="14" y="22" font-size="15" font-weight="bold">{title}</text>')
    c.raw(f'<text x="14" y="40" font-size="11" fill="#555">{t("roof_sub", lang)}</text>')
    c.raw(f'<text x="14" y="55" font-size="11" fill="#555">{t("roof_sub2", lang)}</text>')
    return c.svg()
