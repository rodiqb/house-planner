"""Facades and cross-section of a body made of wings (an L or a T) under one hipped roof.

The roof is sampled from Variant.hip_depth, so hips, the valley in the inner corner and a roof carried on over a
terrace come out by themselves. A porch roof that breaks to a gentler pitch (`porch.roof: break`) and a terrace
under the main roof (timber plate on posts, exposed rafters) are drawn on top.
"""
import math

from shapely.geometry import box, LineString

from .i18n import num, t
from .render_views import (PLINTH, ROOF, ROOF_LINE, TERRAIN, TIMBER, WALL, WALL_LINE, Sheet, _draw_opening)

WALL_FAR = "#e7e2d8"        # walls further back (seen behind a nearer wing)
ROOF_FAR = "#565b61"
PLATE = "#7a5c38"
FLOOR = "#9c8f7a"


def _geom(v):
    hd = v.data.get("heights", {})
    r = v.roof()
    gc, slab = hd.get("ground_clear", 2.65), hd.get("slab", 0.3)
    return dict(tp=math.tan(math.radians(r.get("pitch", 40))), gc=gc, floor2=gc + slab,
                top=gc + slab + (r.get("knee", 0) or 0), plinth=hd.get("plinth", 0.3), rt=0.3)


def _z(v, g, x, y):
    """Height of the roof's top surface at (x, y), None where there is no roof."""
    d = v.hip_depth(x, y, eaves=True)
    return None if d is None else g["top"] + d * g["tp"]


def _frame(v, side):
    """(a, depth) of a plan point seen from `side`: a runs left to right, depth grows away from the viewer."""
    W, L = v.W, v.L
    return {"N": (lambda x, y: W - x, lambda x, y: y), "S": (lambda x, y: x, lambda x, y: L - y),
            "W": (lambda x, y: y, lambda x, y: x), "E": (lambda x, y: L - y, lambda x, y: W - x)}[side]


def _region(v, wr):
    """Plan rectangle a wing's roof covers: the wing with its overhangs, carried on where `roof.ends` says so."""
    x0, y0, x1, y1 = wr
    e = {s: v.eaves(s) for s in "WENS"}
    face = {"W": 0.0, "N": 0.0, "E": v.W, "S": v.L}
    for side, spec in (v.roof().get("ends") or {}).items():
        if abs({"W": x0, "E": x1, "N": y0, "S": y1}[side] - face[side]) < 1e-6:
            e[side] = spec["eave_out"]
    return (x0 - e["W"], y0 - e["N"], x1 + e["E"], y1 + e["S"])


def _profile(v, g, region, side, step=0.05):
    """Roof seen from `side` over a plan region: [(a, top, bottom)] sampled along the facade."""
    A, _ = _frame(v, side)
    x0, y0, x1, y1 = region
    along = (x0, x1) if side in ("N", "S") else (y0, y1)
    across = (y0, y1) if side in ("N", "S") else (x0, x1)
    out = []
    n = max(2, int((along[1] - along[0]) / step))
    m = max(2, int((across[1] - across[0]) / 0.1))
    for i in range(n + 1):
        u = along[0] + (along[1] - along[0]) * i / n
        zs = []
        for j in range(m + 1):
            w = across[0] + (across[1] - across[0]) * j / m
            x, y = (u, w) if side in ("N", "S") else (w, u)
            z = _z(v, g, x, y)
            if z is not None:
                zs.append(z)
        if zs:
            out.append((A(*((u, 0) if side in ("N", "S") else (0, u))), max(zs), min(zs)))
    return sorted(out)


def _wing_of(v, o, side):
    """The wing whose facade on `side` holds opening `o` (its wall lies `o.inset` in from the bounding box)."""
    W, L = v.W, v.L
    f = {"N": o.inset, "S": L - o.inset, "W": o.inset, "E": W - o.inset}[side]
    for i, (x0, y0, x1, y1) in enumerate(v.wings()):
        face = {"N": y0, "S": y1, "W": x0, "E": x1}[side]
        lo, hi = (x0, x1) if side in ("N", "S") else (y0, y1)
        if abs(face - f) < 0.02 and lo - 1e-6 <= o.at <= hi + 1e-6:
            return i
    return None


def _railing(sh, a0, a1, zf=0.0, h=0.9):
    sh.rect(a0, zf + h - 0.08, a1, zf + h, TIMBER)
    sh.rect(a0, zf + 0.08, a1, zf + 0.14, TIMBER)
    k = a0 + 0.12
    while k < a1 - 0.05:
        sh.rect(k - 0.025, zf + 0.14, k + 0.025, zf + h - 0.08, "#9b7b52")
        k += 0.14


def elevation(v, side, title, lang="en"):
    """Facade of a winged body seen from outside. side: N (street), S (yard), W, E."""
    g = _geom(v)
    A, D = _frame(v, side)
    W, L = v.W, v.L
    zt = -g["plinth"]
    wings = v.wings()
    near = {i: min(D(x, y) for x in (wr[0], wr[2]) for y in (wr[1], wr[3])) for i, wr in enumerate(wings)}
    order = sorted(range(len(wings)), key=lambda i: -near[i])            # far first
    profiles = {i: _profile(v, g, _region(v, wings[i]), side) for i in order}
    ridge = max(p[1] for pr in profiles.values() for p in pr)
    span = W if side in ("N", "S") else L
    porch, terrace = v.data.get("porch"), v.data.get("terrace")
    ext_lo = -2.4 if side in ("W", "E") else -1.4
    sh = Sheet(ext_lo - 0.4, span + 2.4 + (2.6 if side in ("W", "E") else 1.0), zt - 0.4, ridge + 1.3)
    sh.rect(ext_lo - 1.0, zt - 0.4, span + 4.0, zt, TERRAIN)

    def a_of(x, y):
        return A(x, y)

    for k, i in enumerate(order):
        x0, y0, x1, y1 = wings[i]
        a0, a1 = sorted((a_of(x0, y0), a_of(x1, y1)))
        nearest = k == len(order) - 1
        sh.rect(a0, zt, a1, g["top"], WALL if nearest else WALL_FAR, WALL_LINE)
        sh.rect(a0, zt, a1, 0.0, PLINTH)
        for o in v.openings:
            if o.side != side or o.level != "ground" or o.kind not in ("window", "door", "slide"):
                continue
            if _wing_of(v, o, side) != i:
                continue
            a = a_of(o.at, 0) if side in ("N", "S") else a_of(0, o.at)
            _draw_opening(sh, o, a - o.width / 2, a + o.width / 2, 0.0 if o.kind != "window" else o.sill, o.head)
        pr = profiles[i]
        if pr:
            pts = [(a, top + g["rt"]) for a, top, _ in pr] + [(a, bot) for a, _, bot in reversed(pr)]
            sh.poly(pts, ROOF if nearest else ROOF_FAR, ROOF_LINE, 1)
            for a, top, bot in pr[::10]:
                if top - bot > 0.25:
                    sh.line((a, bot + 0.05), (a, top + g["rt"] - 0.05), stroke="#5c6168", sw=0.6)

    # a recess left open under the roof (recessed porch): shaded, with the door at its back, posts at the open corner
    rp = v.data.get("recessed_porch")
    if rp and side in (rp.get("open") or [rp.get("side", "W")]):
        rx0, ry0, rx1, ry1 = rp["rect"]
        fz = rp.get("floor_z", 0.0)
        a0, a1 = sorted((a_of(0, ry0), a_of(0, ry1))) if side in ("W", "E") else sorted((a_of(rx0, 0), a_of(rx1, 0)))
        sh.rect(a0, fz, a1, g["gc"], "#d8d1c3", WALL_LINE)
        sh.rect(a0, g["gc"] - 0.22, a1, g["gc"], PLATE)
        sh.rect(a0, zt, a1, fz, "#b3a68f", WALL_LINE)
        back = {"W": rx1, "E": v.W - rx0, "N": ry1, "S": v.L - ry0}[side]     # inset of the recess's back wall
        for o in v.openings:
            if o.side == side and o.kind in ("door", "window") and abs(o.inset - back) < 0.02:
                a = a_of(o.at, 0) if side in ("N", "S") else a_of(0, o.at)
                if a0 <= a <= a1:
                    _draw_opening(sh, o, a - o.width / 2, a + o.width / 2, 0.0 if o.kind == "door" else o.sill, o.head)
        for q in rp.get("posts", []):
            ap = a_of(0, q) if side in ("W", "E") else a_of(rx0 + 0.1 if rx0 < 0.05 else rx1 - 0.1, 0)
            sh.rect(ap - 0.08, fz, ap + 0.08, g["gc"] - 0.22, TIMBER)

    # steps in front of doors that open straight onto the ground, seen face-on
    for o, _, n in v.door_steps():
        if o.side == side and _wing_of(v, o, side) is not None:
            a = a_of(o.at, 0) if side in ("N", "S") else a_of(0, o.at)
            s0, s1 = a - o.width / 2 - 0.1, a + o.width / 2 + 0.1
            sh.rect(s0, zt, s1, 0.0, "#c9c0b0", WALL_LINE)
            for i in range(1, n):
                sh.line((s0, zt + i * 0.15), (s1, zt + i * 0.15), stroke=WALL_LINE, sw=1)

    # chimney above the roof
    ch = v.data.get("chimney")
    if ch:
        cx0, cy0, cx1, cy1 = ch["rect"]
        zc = _z(v, g, (cx0 + cx1) / 2, (cy0 + cy1) / 2) or g["top"]
        c0, c1 = sorted((a_of(cx0, cy0), a_of(cx1, cy1)))
        sh.rect(c0, zc - 0.2, c1, zc + 0.9, "#7d7a74", "#55524d")

    # porch: under the main roof carried on over it (`roof: main` with `roof.ends.N`), or under a roof breaking to a
    # gentler pitch below the main eave (`roof: break`)
    if porch and porch.get("roof") in ("main", "break"):
        px0, py0, px1, py1 = porch["rect"]
        posts = porch.get("posts", [])
        brk = porch.get("roof") == "break"
        ez = (porch.get("eave_z", 2.4) if brk else
              ((v.roof().get("ends") or {}).get("N") or {}).get("eave_z", g["top"] - v.eaves("N") * g["tp"]))
        prb = v.porch_roof().bounds if brk else None
        if side == "N":
            if brk:
                # seen from the front the porch roof continues the main roof down to its eave; its ends follow the
                # main roof's side slopes (a trapezoid, not a box)
                r0, r1 = sorted((a_of(prb[0], 0), a_of(prb[2], 0)))
                t0, t1 = sorted((a_of(max(prb[0], 0.0), 0), a_of(min(prb[2], v.W), 0)))
                sh.poly([(r0, ez), (r1, ez), (t1, g["top"] + 0.02), (t0, g["top"] + 0.02)], ROOF)
                sh.line((t0, g["top"]), (t1, g["top"]), stroke="#5c6168", sw=0.6)
                sh.line((r0, ez), (r1, ez), stroke="#2b2e31", sw=1.5)
            b0, b1 = sorted((a_of(px0, 0), a_of(px1, 0)))
            sh.rect(b0 - 0.05, ez - 0.27, b1 + 0.05, ez - 0.05, PLATE)            # timber plate under the eave
            pa = sorted(a_of(px, 0) for px, _ in posts)
            for a in pa:
                sh.rect(a - 0.08, 0.0, a + 0.08, ez - 0.27, TIMBER)
            gap = porch.get("entrance_gap")
            ga = sorted((a_of(gap[0], 0), a_of(gap[1], 0))) if gap else None
            for q0, q1 in zip(pa, pa[1:]):
                if ga and q0 < (ga[0] + ga[1]) / 2 < q1:
                    continue
                _railing(sh, q0 + 0.08, q1 - 0.08)
            sh.rect(b0, zt, b1, 0.0, FLOOR)
        elif side in ("W", "E"):
            if brk:
                yw, yo = a_of(0, py1), a_of(0, prb[1])
                sh.poly([(yw, g["top"] + 0.2), (yo, ez + 0.12), (yo, ez), (yw, g["top"])], ROOF, ROOF_LINE, 1)
            yp = min((py for _, py in posts), default=py0)
            ap = a_of(0, yp)
            top_post = (_z(v, g, (px0 + px1) / 2, yp) or ez) - 0.3 if not brk else ez - 0.05
            sh.rect(ap - 0.08, 0.0, ap + 0.08, top_post, TIMBER)
            sh.rect(ap - 0.09, top_post - 0.18, ap + 0.09, top_post, PLATE)
            lo, hi = sorted((ap, a_of(0, py1)))
            _railing(sh, lo + 0.08, hi)
            sh.rect(min(a_of(0, py0), a_of(0, py1)), zt, max(a_of(0, py0), a_of(0, py1)), 0.0, FLOOR)

    # terrace under the main roof: timber plate on posts, exposed rafters, no ceiling
    if terrace and terrace.get("roof") == "main":
        tx0, ty0, tx1, ty1 = terrace["rect"]
        posts = terrace.get("posts", [])
        yp = max((py for _, py in posts), default=ty1)
        plate_top = (_z(v, g, (tx0 + tx1) / 2, yp) or 2.6) - 0.22
        if side == "S":
            q0, q1 = sorted((a_of(tx0, 0), a_of(tx1, 0)))
            sh.rect(q0 - 0.05, plate_top - 0.18, q1 + 0.05, plate_top, PLATE)
            r0, r1 = _region(v, wings[-1])[0], _region(v, wings[-1])[2]
            k = min(a_of(r0, 0), a_of(r1, 0)) + 0.1
            ez = min(p[2] for p in profiles[order[-1]]) if profiles[order[-1]] else plate_top
            while k < max(a_of(r0, 0), a_of(r1, 0)) - 0.05:
                sh.rect(k - 0.04, ez - 0.02, k + 0.04, plate_top - 0.18 if q0 <= k <= q1 else ez + 0.05, TIMBER)
                k += 0.6
            rails = [ln for ln in v.railings() if ln.within(box(tx0 - 0.01, ty0 - 0.01, tx1 + 0.01, ty1 + 0.01))]
            for ln in rails:                     # a terrace drawn as a porch: railing along its far side
                (lx0, ly0), (lx1, ly1) = ln.coords[0], ln.coords[-1]
                if abs(ly1 - ly0) < 1e-6:
                    r0, r1 = sorted((a_of(lx0, 0), a_of(lx1, 0)))
                    _railing(sh, r0, r1)
            for px, _ in posts:
                a = a_of(px, 0)
                sh.rect(a - 0.09, 0.0, a + 0.09, plate_top - 0.18, TIMBER)
                sh.poly([(a + 0.09, plate_top - 0.6), (a + 0.09, plate_top - 0.5), (a + 0.6, plate_top - 0.18),
                         (a + 0.45, plate_top - 0.18)], PLATE)
            sh.rect(q0, zt, q1, 0.0, FLOOR)
            ts = v.terrace_steps()
            if ts:                               # steps down through the gap in the railing, seen face-on
                (sx0, _, sx1, _), n = ts
                s0, s1 = sorted((a_of(sx0, 0), a_of(sx1, 0)))
                sh.rect(s0, zt, s1, zt + (n - 1) * 0.15, "#c9c0b0", WALL_LINE)
                for i in range(1, n - 1):
                    sh.line((s0, zt + i * 0.15), (s1, zt + i * 0.15), stroke=WALL_LINE, sw=1)
        elif side in ("W", "E"):
            ap = a_of(0, yp)
            rails = [ln for ln in v.railings() if ln.within(box(tx0 - 0.01, ty0 - 0.01, tx1 + 0.01, ty1 + 0.01))]
            for ln in rails:
                (lx0, ly0), (lx1, ly1) = ln.coords[0], ln.coords[-1]
                if abs(lx1 - lx0) < 1e-6:
                    r0, r1 = sorted((a_of(0, ly0), a_of(0, ly1)))
                    _railing(sh, r0, r1)
            sh.rect(ap - 0.09, 0.0, ap + 0.09, plate_top - 0.18, TIMBER)
            sh.rect(ap - 0.09, plate_top - 0.18, ap + 0.09, plate_top, PLATE)
            sh.rect(min(a_of(0, ty0), a_of(0, ty1)), zt, max(a_of(0, ty0), a_of(0, ty1)), 0.0, FLOOR)
            ts = v.terrace_steps()
            if ts:                               # the steps in profile, beyond the terrace edge
                (_, sy0, _, sy1), n = ts
                for i in range(n - 1):
                    b0, b1 = sorted((a_of(0, sy0 + i * 0.30), a_of(0, sy1)))
                    sh.rect(b0, zt, b1, zt + (n - 1 - i) * 0.15, "#c9c0b0", WALL_LINE)

    # scale figure and heights
    sh.person(ext_lo + 0.6, zt, 1.75)
    eave = min(p[2] for pr in profiles.values() for p in pr)
    xd = span + (2.6 if side in ("W", "E") else 1.4)
    for z, lab in ((ridge, f"+{num(ridge, 2, lang)}"), (eave, f"+{num(eave, 2, lang)}"),
                   (0.0, "±0,00" if lang == "ro" else "±0.00")):
        sh.line((xd - 0.25, z), (xd + 0.25, z), stroke="#444", sw=1)
        sh.text(xd + 0.35, z - 0.05, lab, size=10, anchor="start", fill="#444")
    return sh.svg(title, t(f"elev_{side}", lang))


def section(v, y_cut, title, lang="en", need_h=2.0):
    """Cross-section of a single-storey winged body at y = y_cut, looking north; the roof space above the ceiling."""
    g = _geom(v)
    te = v.t_ext
    seg = LineString([(-50, y_cut), (50, y_cut)]).intersection(v.body())
    parts = getattr(seg, "geoms", [seg])
    h = v.data.get("attic_hatch")
    hx = (h["rect"][0] + h["rect"][2]) / 2 if h else None
    part = next((p_ for p_ in parts if hx is not None and p_.bounds[0] <= hx <= p_.bounds[2]),
                max(parts, key=lambda p_: p_.length))
    x0, x1 = part.bounds[0], part.bounds[2]
    xs = [x0 - 1.2 + 0.05 * i for i in range(int((x1 - x0 + 2.4) / 0.05) + 1)]
    prof = [(x, _z(v, g, x, y_cut)) for x in xs]
    prof = [(x, z) for x, z in prof if z is not None]
    ridge = max(z for _, z in prof)
    sh = Sheet(x0 - 1.4, x1 + 1.8, -g["plinth"] - 0.6, ridge + 0.9)
    zt = -g["plinth"]
    sh.rect(x0 - 2.5, zt - 0.6, x1 + 2.5, zt, TERRAIN)
    sh.rect(x0, zt, x1, 0, "#d7d3ca", WALL_LINE)
    for a in (x0, x1 - te):
        sh.rect(a, 0, a + te, g["top"], "#e3ded3", WALL_LINE)
    sh.rect(x0 + te, g["gc"], x1 - te, g["floor2"], "#cfc9bd", WALL_LINE)
    sh.poly([(x, z + g["rt"]) for x, z in prof] + [(x, z) for x, z in reversed(prof)], ROOF, ROOF_LINE)
    fz = g["floor2"]
    # roof space above the ceiling: where it is need_h high, and where storage is ≥ 1.00 m
    inside = [x for x in xs if x0 + te <= x <= x1 - te]
    tall = [x for x in inside if v.roof_height_xy(x, y_cut, capped=False) - 0.25 >= need_h]
    if tall:
        sh.rect(min(tall), fz, max(tall), fz + need_h, "#e6f1e1", opacity=0.9)
        sh.person((min(tall) + max(tall)) / 2, fz, 1.90)
    store = [x for x in inside if v.roof_height_xy(x, y_cut, capped=False) - 0.25 >= 1.0]
    if store:
        sh.line((min(store), fz + 1.0), (max(store), fz + 1.0), stroke="#888", sw=1, dash="3,3")
        sh.text(min(store) + 0.1, fz + 1.1, t("storage_1m", lang), size=9, anchor="start", fill="#666")
    if h and h["rect"][1] <= y_cut <= h["rect"][3]:
        hx0, _, hx1, _ = h["rect"]
        sh.rect(hx0, g["gc"], hx1, fz, "#ffffff", "#555", 1, dash="4,2")
        sh.text((hx0 + hx1) / 2, g["gc"] - 0.25, t("hatch", lang), size=9, fill="#444")
    sh.person((x0 + x1) / 2 + 1.2, 0, 1.90)
    sh.text((x0 + x1) / 2, -0.25 - g["plinth"] - 0.3, t("ground", lang), size=10, fill="#444")
    for z, lab in ((ridge, f"+{num(ridge, 2, lang)}"), (g["gc"], f"+{num(g['gc'], 2, lang)}"),
                   (0.0, "±0,00" if lang == "ro" else "±0.00")):
        sh.line((x1 + 1.0, z), (x1 + 1.3, z), stroke="#444", sw=1)
        sh.text(x1 + 1.35, z - 0.05, lab, size=10, anchor="start", fill="#444")
    return sh.svg(title, t("section_sub", lang, y=num(y_cut, 2, lang)))
