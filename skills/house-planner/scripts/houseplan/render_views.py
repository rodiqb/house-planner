"""Elevations (facades) and a cross-section through the house, as simple SVG drawings.

Heights are measured from the finished ground floor (0); the terrain is at -plinth.
House coordinates: x across (0 = west face), y along (0 = north face, the street side).
"""
import math

from shapely.geometry import LineString, Polygon

from .i18n import num, t

S = 55            # px per metre
PAD = 70

WALL = "#f6f4ee"
WALL_LINE = "#8c8c86"
PLINTH = "#b9b6ad"
ROOF = "#4b5056"
ROOF_LINE = "#3a3e43"
FRAME = "#4a3122"            # dark brown PVC (owner's choice: looks more traditional)
GLASS = "#cfe0ea"
FROSTED = "#e6ecef"
TIMBER = "#8a6d45"
TERRAIN = "#9aa58b"


def geometry(v):
    """Main heights of the body and the roof."""
    hd = v.data.get("heights", {})
    r = v.roof()
    p = math.radians(r.get("pitch", 40))
    gc = hd.get("ground_clear", 2.65)
    slab = hd.get("slab", 0.3)
    knee = r.get("knee", 0) or 0
    attic = "attic" in v.levels
    floor2 = gc + slab                                   # attic floor, or top of the ground-floor ceiling
    wall_top = floor2 + knee
    eav = r.get("eaves", 0.8)
    ridge = wall_top + (v.W / 2) * math.tan(p)
    # each side has its own overhang; with one pitch, a shorter overhang ends higher
    e = {s_: v.eaves(s_) for s_ in "WENS"}
    ez = {s_: wall_top - e[s_] * math.tan(p) for s_ in "WE"}
    eave_z = min(ez.values())
    hh, ph = {}, {}
    for end in ("north", "south"):
        kind = r.get(end, "gable")
        if kind == "half_hip":
            hh[end] = floor2 + r.get(f"{end}_wall", 1.5)
        elif kind == "hip":
            hh[end] = wall_top
        elif kind == "porch_hip":     # the roof comes down over the porch: (eave height, eave distance beyond the wall)
            ph[end] = (r[f"{end}_eave_z"], r[f"{end}_eave_out"])
    return dict(p=p, gc=gc, slab=slab, knee=knee, attic=attic, floor2=floor2, wall_top=wall_top, eav=eav,
                ridge=ridge, eave_z=eave_z, e=e, ez=ez, hh=hh, ph=ph, plinth=hd.get("plinth", 0.3), roof_t=0.3)


class Sheet:
    def __init__(self, x0, x1, z0, z1):
        self.x0, self.z1 = x0, z1
        self.w = (x1 - x0) * S + 2 * PAD
        self.h = (z1 - z0) * S + 2 * PAD + 30
        self.out = []

    def X(self, x):
        return PAD + (x - self.x0) * S

    def Z(self, z):
        return PAD + 30 + (self.z1 - z) * S

    def poly(self, pts, fill, stroke="none", sw=1, dash=None, opacity=None):
        d = " ".join(f"{self.X(x):.1f},{self.Z(z):.1f}" for x, z in pts)
        extra = (f' stroke-dasharray="{dash}"' if dash else "") + (f' fill-opacity="{opacity}"' if opacity else "")
        self.out.append(f'<polygon points="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>')

    def rect(self, x0, z0, x1, z1, fill, stroke="none", sw=1, dash=None, opacity=None):
        self.poly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], fill, stroke, sw, dash, opacity)

    def line(self, a, b, stroke="#000", sw=1, dash=None, clip=None):
        d = (f' stroke-dasharray="{dash}"' if dash else "") + (f' clip-path="url(#{clip})"' if clip else "")
        self.out.append(f'<line x1="{self.X(a[0]):.1f}" y1="{self.Z(a[1]):.1f}" x2="{self.X(b[0]):.1f}" '
                        f'y2="{self.Z(b[1]):.1f}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def clip(self, cid, pts):
        d = " ".join(f"{self.X(x):.1f},{self.Z(z):.1f}" for x, z in pts)
        self.out.append(f'<defs><clipPath id="{cid}"><polygon points="{d}"/></clipPath></defs>')

    def text(self, x, z, s, size=11, anchor="middle", fill="#333", weight="normal"):
        self.out.append(f'<text x="{self.X(x):.1f}" y="{self.Z(z):.1f}" font-size="{size}" text-anchor="{anchor}" '
                        f'fill="{fill}" font-weight="{weight}" font-family="Helvetica, Arial, sans-serif">{s}</text>')

    def person(self, x, z, h=1.80, fill="#6f7f8f"):
        """A simple standing figure, feet at (x, z)."""
        k = h / 1.80
        hr = 0.11 * k
        self.out.append(f'<circle cx="{self.X(x):.1f}" cy="{self.Z(z + h - hr):.1f}" r="{hr * S:.1f}" fill="{fill}"/>')
        self.poly([(x - 0.2 * k, z + 1.45 * k), (x + 0.2 * k, z + 1.45 * k), (x + 0.14 * k, z + 0.85 * k),
                   (x - 0.14 * k, z + 0.85 * k)], fill)
        self.poly([(x - 0.14 * k, z + 0.85 * k), (x - 0.02 * k, z + 0.85 * k), (x - 0.06 * k, z), (x - 0.16 * k, z)], fill)
        self.poly([(x + 0.02 * k, z + 0.85 * k), (x + 0.14 * k, z + 0.85 * k), (x + 0.16 * k, z), (x + 0.06 * k, z)], fill)

    def svg(self, title, sub=""):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w:.0f}" height="{self.h:.0f}" '
                f'viewBox="0 0 {self.w:.0f} {self.h:.0f}" font-family="Helvetica, Arial, sans-serif">'
                f'<rect width="100%" height="100%" fill="#ffffff"/>'
                f'<text x="14" y="22" font-size="15" font-weight="bold">{title}</text>'
                f'<text x="14" y="40" font-size="11" fill="#555">{sub}</text>')
        return head + "".join(self.out) + "</svg>"


# --- facades ------------------------------------------------------------------------------------------------------
def _openings_on(v, side, g):
    out = []
    for o in v.openings:
        if o.side != side or o.kind not in ("window", "door", "slide"):
            continue
        base = 0.0 if o.level == "ground" else g["floor2"]
        z0 = base + (0.0 if o.kind in ("door", "slide") else o.sill)
        z1 = base + o.head
        out.append((o, z0, z1))
    return out


def _draw_opening(sh, o, a0, a1, z0, z1):
    sh.rect(a0, z0, a1, z1, FRAME)
    f = 0.06
    glass = FROSTED if o.frosted else GLASS
    if o.kind == "door" and o.glazed:                         # fully glazed door
        sh.rect(a0 + f, z0 + 0.12, a1 - f, z1 - f, glass)
        sh.line((a0 + f, z0 + 1.0), (a1 - f, z0 + 1.0), stroke=FRAME, sw=2)
        return
    if o.kind == "door":
        sh.rect(a0 + f, z0, a1 - f, z1 - f, "#6b5a45")       # timber-look entrance door
        sh.rect(a0 + 0.2, z0 + 1.2, a1 - 0.2, z1 - 0.25, glass)
        return
    sh.rect(a0 + f, z0 + f, a1 - f, z1 - f, glass)
    if not o.fixed and (o.kind == "slide" or (a1 - a0) > 1.3):   # two or more sashes
        n = max(2, round((a1 - a0) / 1.0))
        for i in range(1, n):
            xm = a0 + i * (a1 - a0) / n
            sh.line((xm, z0 + f), (xm, z1 - f), stroke=FRAME, sw=2)


def elevation(v, side, title, lang="en"):
    """Facade seen from outside. side: N (street), S (yard), W, E."""
    if v.has_wings():
        from .render_wings import elevation as wings_elevation
        return wings_elevation(v, side, title, lang)
    g = geometry(v)
    W, L = v.W, v.L
    p, eav, rt = g["p"], g["eav"], g["roof_t"]
    gable_end = side in ("N", "S")
    span = W if gable_end else L
    # horizontal axis a: along the facade as seen from outside (left to right)
    if side == "N":
        to_a = lambda x: W - x          # looking south: east is on the left
    elif side == "S":
        to_a = lambda x: x
    elif side == "W":
        to_a = lambda y: y              # looking east: north on the left
    else:
        to_a = lambda y: L - y
    porch, terrace = v.data.get("porch"), v.data.get("terrace")
    # eaves at the left / right end of an end facade (N: east on the left; S: west on the left), and the eave height
    # of a side facade
    eL, eR = (g["e"]["E"], g["e"]["W"]) if side == "N" else (g["e"]["W"], g["e"]["E"])
    zL, zR = (g["ez"]["E"], g["ez"]["W"]) if side == "N" else (g["ez"]["W"], g["ez"]["E"])
    z_side = g["ez"][side] if side in ("W", "E") else min(zL, zR)
    ext = 3.2 if not gable_end else 0
    sh = Sheet(-1.2 - ext if side in ("W", "E") else -1.2, span + 1.2 + ext + (3.0 if gable_end else 0.8),
               -g["plinth"] - 0.4, g["ridge"] + 1.4)
    zt = -g["plinth"]
    sh.rect(-1.2 - ext - 1, zt - 0.4, span + 2.4 + ext, zt, TERRAIN)

    porch_main = bool(porch) and porch.get("roof") == "main"
    hip_end = {"N": "north", "S": "south"}.get(side) if gable_end else None
    hip_front = hip_end is not None and hip_end in g["ph"]
    terrace_main = bool(terrace) and terrace.get("roof") == "main"
    # walls and roof
    if hip_front:
        ez, eo = g["ph"][hip_end]
        sh.rect(0, zt, W, ez, WALL, WALL_LINE)

        def corner(a_edge, z_s, inward):
            # a side eave lower than the hip's eave shows at the corner; a higher one shows as a short vertical edge
            if ez >= z_s:
                return [(a_edge, z_s), (a_edge + inward * (ez - z_s) / math.tan(p), ez - 0.05)]
            return [(a_edge, z_s), (a_edge, ez - 0.05)]
        roof_pts = corner(-eL, zL, 1) + corner(W + eR, zR, -1)[::-1] + [(W / 2, g["ridge"] + rt)]
        sh.poly(roof_pts, ROOF, ROOF_LINE)
        outline = Polygon(roof_pts).buffer(0)
        k = -eL
        while k < W + eR:           # standing seams run down the hip
            k += 0.5
            seg = LineString([(k, ez), (k, g["ridge"] + rt)]).intersection(outline)
            if not seg.is_empty and seg.geom_type == "LineString":
                (xa, za), (xb, zb) = list(seg.coords)[0], list(seg.coords)[-1]
                sh.line((xa, za), (xb, zb), stroke="#5c6168", sw=0.6)
        rooms = {r_.id: r_ for r_ in v.rooms}
        for rw in v.data.get("roof_windows", []):
            rm = rooms.get(rw.get("room"))
            if rm is None or "north" not in (rw.get("note") or "") or side != "N":
                continue
            xa = to_a(rw.get("x", (rm.rect[0] + rm.rect[2]) / 2))
            zc = ez + (eo + rw.get("y", rm.rect[1] + 0.9)) * math.tan(p)
            sh.rect(xa - 0.39, zc - 0.35, xa + 0.39, zc + 0.35, FRAME)
            sh.rect(xa - 0.33, zc - 0.29, xa + 0.33, zc + 0.29, "#9fb7c6")
    elif gable_end:
        end = "north" if side == "N" else "south"
        hh = g["hh"].get(end)
        top = g["wall_top"]
        under_roof = side == "N" and porch_main     # the gable stands at the porch line, in timber
        gable_fill, gable_line = ("#c9a77c", "#8a6d45") if under_roof else (WALL, WALL_LINE)
        sh.rect(0, zt, W, top, WALL, WALL_LINE)
        if hh is None:          # full gable
            sh.poly([(0, top), (W, top), (W / 2, g["ridge"])], gable_fill, gable_line)
        else:                   # half-hip: gable up to hh, roof triangle above
            xh = (hh - top) / math.tan(p)
            sh.poly([(0, top), (W, top), (W - xh, hh), (xh, hh)], gable_fill, gable_line)
            sh.poly([(xh - 0.25, hh - 0.2), (W - xh + 0.25, hh - 0.2), (W / 2, g["ridge"] + rt)], ROOF, ROOF_LINE)
        if under_roof:          # vertical boards on the timber gable
            k = 0.15
            while k < W:
                zmax = top + min(k, W - k) * math.tan(p)
                if hh is not None:
                    zmax = min(zmax, hh)
                if zmax > top + 0.05:
                    sh.line((k, top), (k, zmax), stroke="#a8875a", sw=0.8)
                k += 0.15
        # roof edges (verge) with the overhang, as a band
        sh.poly([(-eL, zL), (W / 2, g["ridge"]), (W + eR, zR), (W + eR, zR + rt), (W / 2, g["ridge"] + rt),
                 (-eL, zL + rt)], ROOF, ROOF_LINE)
        if hh is not None:
            xh = (hh - top) / math.tan(p)
            sh.poly([(xh - 0.25, hh - 0.2), (W - xh + 0.25, hh - 0.2), (W / 2, g["ridge"] + rt)], ROOF, ROOF_LINE)
            sh.line((xh - 0.25, hh - 0.2), (W - xh + 0.25, hh - 0.2), stroke="#2b2e31", sw=2)
    else:
        top = g["wall_top"]
        sh.rect(0, zt, L, top, WALL, WALL_LINE)
        # roof seen from the side: eave line to ridge, half-hips cut the ends
        r_ = v.roof()
        z_e, z_r = z_side, g["ridge"] + rt
        tp = math.tan(p)

        def limit(y):
            """Highest roof point at position y along the house (ridge, cut by hips at the ends)."""
            z = z_r
            for e_, d_ in (("north", y), ("south", L - y)):
                if e_ in g["ph"]:
                    ez, eo = g["ph"][e_]
                    z = min(z, ez + (d_ + eo) * tp)
                elif e_ in g["hh"]:
                    z = min(z, g["hh"][e_] + max(d_, 0) * tp)
            return z
        y0 = -g["ph"]["north"][1] if "north" in g["ph"] else -(0.3 if "north" in g["hh"] else g["e"]["N"])
        y1 = L + (g["ph"]["south"][1] if "south" in g["ph"] else (0.3 if "south" in g["hh"] else g["e"]["S"]))
        n = 200
        ys = [y0 + (y1 - y0) * i / n for i in range(n + 1)]
        top = [(to_a(y), limit(y)) for y in ys]
        bottom = [(to_a(y), min(limit(y), z_e)) for y in reversed(ys)]
        pts = top + bottom
        a_n, a_s = to_a(0), to_a(L)
        sh.poly(pts, ROOF, ROOF_LINE)
        # standing-seam lines of the click panels, cut to the roof outline
        outline = Polygon(pts).buffer(0)
        lo, hi = sorted((to_a(y0), to_a(y1)))
        k = lo
        while k < hi:
            k += 0.5
            seg = LineString([(k, min(z_e, g["ph"].get("north", (z_e, 0))[0]) + 0.05), (k, z_r - 0.05)]).intersection(outline)
            if not seg.is_empty and seg.geom_type == "LineString":
                (xa, za), (xb, zb) = list(seg.coords)[0], list(seg.coords)[-1]
                sh.line((xa, za), (xb, zb), stroke="#5c6168", sw=0.6)
        # roof windows on this slope
        rooms = {r_.id: r_ for r_ in v.rooms}
        slope = "west" if side == "W" else "east"
        for rw in v.data.get("roof_windows", []):
            rm = rooms.get(rw.get("room"))
            if rm is None or slope not in (rw.get("note") or ""):
                continue
            ya = to_a((rm.rect[1] + rm.rect[3]) / 2)
            zm = g["floor2"] + 1.9
            sh.rect(ya - 0.39, zm - 0.45, ya + 0.39, zm + 0.45, FRAME)
            sh.rect(ya - 0.33, zm - 0.39, ya + 0.33, zm + 0.39, "#9fb7c6")
        sh.poly(pts, "none", ROOF_LINE, 1.2)
    sh.rect(-0.02 if gable_end else 0, zt, span + 0.02, 0.0, PLINTH)
    # porch cut into the body on this side: shaded recess under the floor above, porch floor one step up
    rp = v.data.get("recessed_porch")
    if rp and rp.get("side", "W") == side:
        rx0, ry0, rx1, ry1 = rp["rect"]
        a0, a1 = sorted((to_a(ry0), to_a(ry1))) if side in ("W", "E") else sorted((to_a(rx0), to_a(rx1)))
        fz = rp.get("floor_z", 0.0)
        sh.rect(a0, fz, a1, g["gc"], "#d8d1c3", WALL_LINE)                    # back of the recess, in shadow
        sh.rect(a0, g["gc"] - 0.22, a1, g["gc"], "#7a5c38")                     # timber beam over the opening
        sh.rect(a0, zt, a1, fz, "#b3a68f", WALL_LINE)                           # porch floor (stone / boards)

    # openings
    for o, z0, z1 in _openings_on(v, side, g):
        a = to_a(o.at)
        _draw_opening(sh, o, a - o.width / 2, a + o.width / 2, z0, z1)

    # chimney above the roof
    ch = v.data.get("chimney")
    if ch:
        cx0, cy0, cx1, cy1 = ch["rect"]
        a0, a1 = (sorted((to_a(cx0), to_a(cx1))) if gable_end else sorted((to_a(cy0), to_a(cy1))))
        sh.rect(a0, g["ridge"] - 0.6, a1, g["ridge"] + 0.7, "#7d7a74", "#55524d")

    # porch (street side) and terrace (yard side): lean-to roofs on timber posts
    def lean_to(spec, at_wall_a, depth_dir, z_wall=None):
        if not spec:
            return
        x0, y0, x1, y1 = spec["rect"]
        # porch and terrace both stick out along y (north / south of the body); their roof is fixed to the wall at
        # `roof_z_wall` and falls at `roof_pitch` towards the posts
        terr = spec is terrace
        zw = z_wall if z_wall is not None else spec.get("roof_z_wall", 3.05 if terr else min(2.9, g["gc"] + 0.25))
        depth = y1 - y0
        zp = zw - depth * math.tan(math.radians(spec.get("roof_pitch", 7 if terr else 12)))
        if gable_end:   # seen from the front: band across, posts in front
            a0, a1 = sorted((to_a(x0), to_a(x1)))
            sh.rect(a0 - 0.3, zp - 0.05, a1 + 0.3, zw + 0.2, "#5a5f65", ROOF_LINE)
            for px, py in spec.get("posts", []):
                pa = to_a(px)
                sh.rect(pa - 0.08, zt, pa + 0.08, zp - 0.05, TIMBER)
        else:           # seen from the side: sloping profile
            ys = sorted((to_a(y0), to_a(y1)))
            near_wall = to_a(0) if spec is porch else to_a(L)
            far = ys[0] if abs(ys[1] - near_wall) < abs(ys[0] - near_wall) else ys[1]
            sh.poly([(near_wall, zw + 0.2), (far + (0.3 if far > near_wall else -0.3), zp + 0.15),
                     (far + (0.3 if far > near_wall else -0.3), zp - 0.05), (near_wall, zw)], "#5a5f65", ROOF_LINE)
            for px, py in spec.get("posts", []):
                pa = to_a(py)
                sh.rect(pa - 0.08, zt, pa + 0.08, zp - 0.05, TIMBER)

    def railing(a0, a1, z_floor=0.0, h=0.9):
        sh.rect(a0, z_floor + h - 0.08, a1, z_floor + h, TIMBER)
        sh.rect(a0, z_floor + 0.08, a1, z_floor + 0.14, TIMBER)
        k = a0 + 0.12
        while k < a1 - 0.05:
            sh.rect(k - 0.025, z_floor + 0.14, k + 0.025, z_floor + h - 0.08, "#9b7b52")
            k += 0.14

    # recessed porch: timber railing along its open side (gap for the entrance) and posts
    if rp and rp.get("side", "W") == side:
        rx0, ry0, rx1, ry1 = rp["rect"]
        fz = rp.get("floor_z", 0.0)
        lo, hi = (ry0, ry1) if side in ("W", "E") else (rx0, rx1)
        gap = rp.get("entrance_gap")
        if rp.get("railing"):
            for s0, s1 in ([(lo, gap[0]), (gap[1], hi)] if gap else [(lo, hi)]):
                if s1 - s0 > 0.1:
                    a0, a1 = sorted((to_a(s0), to_a(s1)))
                    railing(a0 + 0.02, a1 - 0.02, z_floor=fz)
        for q in rp.get("posts", []):
            a = to_a(q)
            sh.rect(a - 0.08, fz, a + 0.08, g["gc"] - 0.22, TIMBER)
    # steps in front of doors that open straight onto the ground, seen face-on
    for o, _, n in v.door_steps():
        if o.side == side:
            a = to_a(o.at)
            a0, a1 = a - o.width / 2 - 0.1, a + o.width / 2 + 0.1
            sh.rect(a0, zt, a1, 0.0, "#c9c0b0", WALL_LINE)
            for i in range(1, n):
                sh.line((a0, zt + i * 0.15), (a1, zt + i * 0.15), stroke=WALL_LINE, sw=1)

    def porch_under_main_roof():
        x0, y0, x1, y1 = porch["rect"]
        posts = porch.get("posts", [])
        gap = porch.get("entrance_gap")          # [x0, x1] in house x: no railing in front of the door
        if gable_end:
            beam_z = g["ph"]["north"][0] - 0.05 if "north" in g["ph"] else g["wall_top"]
            sh.rect(-0.05, beam_z - 0.22, W + 0.05, beam_z, "#7a5c38")
            pa = sorted(to_a(px) for px, _ in posts)
            for a in pa:
                sh.rect(a - 0.08, 0.0, a + 0.08, beam_z - 0.22, TIMBER)
            ga = sorted((to_a(gap[0]), to_a(gap[1]))) if gap else None
            for a0, a1 in zip(pa, pa[1:]):
                if ga and a0 < (ga[0] + ga[1]) / 2 < a1:
                    continue
                railing(a0 + 0.08, a1 - 0.08)
            sh.rect(to_a(x0) if to_a(x0) < to_a(x1) else to_a(x1), zt, max(to_a(x0), to_a(x1)), 0.0, "#9c8f7a")
        else:
            y_post = min(py for _, py in posts) if posts else y0
            a_post, a_wall = to_a(y_post), to_a(0)
            top_z = g["ph"]["north"][0] - 0.25 if "north" in g["ph"] else z_side
            sh.rect(a_post - 0.08, 0.0, a_post + 0.08, top_z, TIMBER)
            lo_, hi_ = sorted((a_post + (0.08 if a_wall > a_post else -0.08), a_wall))
            railing(lo_, hi_)
            sh.rect(min(to_a(y0), a_wall), zt, max(to_a(y0), a_wall), 0.0, "#9c8f7a")

    def terrace_under_main_roof():
        x0, y0, x1, y1 = terrace["rect"]
        posts = terrace.get("posts", [])
        ez, eo = g["ph"]["south"]
        tp = math.tan(p)
        y_post = max(py for _, py in posts)
        plate_top = ez + (eo - (y_post - L)) * tp          # where the rafters bear on the plate
        if gable_end:
            sh.rect(-0.05, plate_top - 0.18, W + 0.05, plate_top, "#7a5c38")                 # timber plate 18x18
            k = -eL + 0.1
            while k < W + eR - 0.05:                                                        # rafter ends
                sh.rect(k - 0.04, ez - 0.02, k + 0.04, plate_top - 0.18, "#8a6d45")
                k += 0.6
            for px, _ in posts:
                a = to_a(px)
                sh.rect(a - 0.09, 0.0, a + 0.09, plate_top - 0.18, TIMBER)
                sh.poly([(a + 0.09, plate_top - 0.6), (a + 0.09, plate_top - 0.5), (a + 0.6, plate_top - 0.18),
                         (a + 0.45, plate_top - 0.18)], "#7a5c38")                                # knee brace
            sh.rect(min(to_a(x0), to_a(x1)), zt, max(to_a(x0), to_a(x1)), 0.0, "#9c8f7a")
        else:
            a_post = to_a(y_post)
            sh.rect(a_post - 0.09, 0.0, a_post + 0.09, plate_top - 0.18, TIMBER)
            sh.rect(a_post - 0.09, plate_top - 0.18, a_post + 0.09, plate_top, "#7a5c38")
            sh.rect(min(to_a(y0), to_a(y1)), zt, max(to_a(y0), to_a(y1)), 0.0, "#9c8f7a")

    if side == "N":
        porch_under_main_roof() if porch_main else lean_to(porch, 0, -1)
    elif side == "S":
        terrace_under_main_roof() if terrace_main else lean_to(terrace, 0, 1)
        if terrace and not terrace_main:
            zw_ = terrace.get("roof_z_wall", 3.05)
            zp_ = zw_ - (terrace["rect"][3] - terrace["rect"][1]) * math.tan(math.radians(terrace.get("roof_pitch", 7)))
            xd_ = W + eR + 0.6
            sh.line((xd_ - 0.25, zp_ - 0.17), (xd_ + 0.25, zp_ - 0.17), stroke="#444", sw=1)
            sh.text(xd_ + 0.35, zp_ - 0.22, (f"+{num(zp_ - 0.17, 2, lang)} " + t("terrace_clear", lang)), size=10,
                    anchor="start", fill="#444")
    else:
        porch_under_main_roof() if porch_main else lean_to(porch, 0, -1)
        terrace_under_main_roof() if terrace_main else lean_to(terrace, 0, 1)

    # outdoor furniture on the terrace / porch: table and chairs
    def chair(a, facing_viewer, z0=0.0):
        col = "#6b4f33"
        sh.rect(a - 0.21, z0 + 0.42, a + 0.21, z0 + 0.47, col)                 # seat
        sh.rect(a - 0.2, z0, a - 0.16, z0 + 0.45, col)                          # legs
        sh.rect(a + 0.16, z0, a + 0.2, z0 + 0.45, col)
        if not facing_viewer:                                                  # back towards us
            sh.rect(a - 0.21, z0 + 0.47, a + 0.21, z0 + 0.92, col)
            for k in (-0.1, 0.0, 0.1):
                sh.line((a + k, z0 + 0.5), (a + k, z0 + 0.88), stroke="#8d6c47", sw=1)

    def chair_side(a, back_left, z0=0.0):
        col = "#6b4f33"
        sh.rect(a - 0.22, z0 + 0.42, a + 0.22, z0 + 0.47, col)
        sh.rect(a - 0.2, z0, a - 0.17, z0 + 0.45, col)
        sh.rect(a + 0.17, z0, a + 0.2, z0 + 0.45, col)
        bx = a - 0.22 if back_left else a + 0.18
        sh.rect(bx, z0 + 0.47, bx + 0.04, z0 + 0.92, col)

    for f in v.data.get("furniture", []):
        if f["type"] != "table" or f.get("level", "ground") != "ground":
            continue
        fx0, fy0, fx1, fy1 = f["rect"]
        outside = fy0 >= L - 0.01 or fy1 <= 0.01
        if not outside:
            continue
        if (side == "S" and fy0 < L) or (side == "N" and fy1 > 0):
            continue
        seats = f.get("seats", 0)
        per = seats // 2
        if gable_end:                       # looking at the long side of the table
            a0, a1 = sorted((to_a(fx0), to_a(fx1)))
            for i in range(per):            # far side: chair backs just above the table
                a = a0 + (i + 0.5) * (a1 - a0) / per
                sh.rect(a - 0.21, 0.75, a + 0.21, 0.92, "#5c4330")
            sh.rect(a0, 0.72, a1, 0.77, "#8a6d45")                                   # table top
            sh.rect(a0 + 0.08, 0.0, a0 + 0.14, 0.72, "#7a5c38")
            sh.rect(a1 - 0.14, 0.0, a1 - 0.08, 0.72, "#7a5c38")
            for i in range(per):            # near side: chair backs towards us
                chair(a0 + (i + 0.5) * (a1 - a0) / per, False)
        else:                               # side view: the short side of the table, a chair at each end
            a0, a1 = sorted((to_a(fy0), to_a(fy1)))
            sh.rect(a0, 0.72, a1, 0.77, "#8a6d45")
            sh.rect(a0 + 0.08, 0.0, a0 + 0.14, 0.72, "#7a5c38")
            sh.rect(a1 - 0.14, 0.0, a1 - 0.08, 0.72, "#7a5c38")
            chair_side(a0 - 0.3, True)
            chair_side(a1 + 0.3, False)

    # scale figure and heights
    fig_a = (to_a(2.0) if gable_end else to_a(-0.6 if side == "W" else L + 0.6))
    sh.person(fig_a + (0 if gable_end else 0), zt, 1.75)
    xd = (span + eR + 0.6) if gable_end else (max(to_a(0), to_a(L)) + ext + 0.5)   # past the terrace / porch
    z_mark = zR if gable_end else z_side
    for z, lab in ((g["ridge"], f"+{num(g['ridge'], 2, lang)}"), (z_mark, f"+{num(z_mark, 2, lang)}"),
                   (0.0, "±0,00" if lang == "ro" else "±0.00")):
        sh.line((xd - 0.25, z), (xd + 0.25, z), stroke="#444", sw=1)
        sh.text(xd + 0.35, z - 0.05, lab, size=10, anchor="start", fill="#444")
    if gable_end and abs(zL - zR) > 0.01:      # the other eave sits at another height: mark it on the left
        xl = -eL - 0.6
        sh.line((xl - 0.25, zL), (xl + 0.25, zL), stroke="#444", sw=1)
        sh.text(xl - 0.35, zL - 0.05, f"+{num(zL, 2, lang)}", size=10, anchor="end", fill="#444")
    sub = t(f"elev_{side}", lang)
    return sh.svg(title, sub)


# --- cross-section ---------------------------------------------------------------------------------------------------
def section(v, y_cut, title, lang="en", need_h=2.0):
    """Cross-section across the house at y = y_cut, looking north; persons show the headroom."""
    if v.has_wings():
        from .render_wings import section as wings_section
        return wings_section(v, y_cut, title, lang, need_h)
    g = geometry(v)
    W = v.W
    te = v.t_ext
    p, eav, rt = g["p"], g["eav"], g["roof_t"]
    sh = Sheet(-1.4, W + 1.6, -g["plinth"] - 0.6, g["ridge"] + 0.9)
    zt = -g["plinth"]
    sh.rect(-2.5, zt - 0.6, W + 2.5, zt, TERRAIN)
    sh.rect(0, zt, W, 0, "#d7d3ca", WALL_LINE)                               # plinth / ground slab
    top = g["wall_top"]
    # exterior walls (with knee walls in the attic variants)
    for x0 in (0, W - te):
        sh.rect(x0, 0, x0 + te, top, "#e3ded3", WALL_LINE)
    # floor over the ground floor (attic) or ceiling under the roof (single storey)
    if (v.data.get("floor") or {}).get("type") == "timber_exposed":
        deck = 0.12
        sh.rect(te, g["floor2"] - deck, W - te, g["floor2"], "#c9a77c", "#8a6d45")          # boards, layers
        x = te + 0.3
        while x < W - te - 0.1:                                                             # exposed beams, cut
            sh.rect(x - 0.04, g["gc"], x + 0.04, g["floor2"] - deck, "#a57f50", "#7a5c38")
            x += 0.5
        sh.text(W / 2 - 1.6, g["gc"] - 0.22, t("exposed_beams", lang), size=9, fill="#7a5c38")
    else:
        sh.rect(te, g["gc"], W - te, g["floor2"], "#cfc9bd", WALL_LINE)
    # roof: rafters with insulation, overhangs
    eW, eE, zW, zE = g["e"]["W"], g["e"]["E"], g["ez"]["W"], g["ez"]["E"]
    outer = [(-eW, zW), (W / 2, g["ridge"]), (W + eE, zE)]
    sh.poly(outer + [(W + eE, zE + rt), (W / 2, g["ridge"] + rt), (-eW, zW + rt)], ROOF, ROOF_LINE)
    # usable heights
    if g["attic"]:
        ceil = v.roof().get("ceiling", 2.6)
        fz = g["floor2"]
        # flat attic ceiling between the slopes
        d_c = (ceil - g["knee"]) / math.tan(p)
        xa, xb = te + d_c, W - te - d_c
        sh.rect(xa, fz + ceil, xb, fz + ceil + 0.08, "#cfc9bd")
        # inner face of the insulated slopes
        sh.line((te, fz + g["knee"]), (xa, fz + ceil), stroke="#b08f5a", sw=3)
        sh.line((W - te, fz + g["knee"]), (xb, fz + ceil), stroke="#b08f5a", sw=3)
        # zone at least need_h high (where people walk upright)
        dz = (need_h - g["knee"]) / math.tan(p)
        za, zb = te + dz, W - te - dz
        sh.rect(za, fz, zb, fz + need_h, "#e6f1e1", opacity=0.9)
        sh.line((za, fz + need_h), (zb, fz + need_h), stroke="#3c8a3c", sw=1, dash="5,3")
        sh.text((za + zb) / 2, fz + need_h + 0.12, f"{num(need_h, 2, lang)} m", size=10, fill="#3c8a3c")
        d18 = (1.8 - g["knee"]) / math.tan(p)
        sh.line((te + d18, fz + 1.8), (W - te - d18, fz + 1.8), stroke="#c06", sw=1, dash="3,3")
        sh.text(te + d18 - 0.1, fz + 1.8, "1,80" if lang == "ro" else "1.80", size=9, anchor="end", fill="#c06")
        for x in (za + 0.25, W / 2, zb - 0.25):
            sh.person(x, fz, 1.90)
        pod = v.roof_height_xy(W / 2, y_cut, capped=False) - ceil - 0.25
        sh.text(W / 2, fz + ceil + 0.35, t("roof_space", lang) + f" ~{num(pod, 1, lang)} m",
                size=10, fill="#666")
        sh.text(W / 2, fz - 0.45, t("attic", lang), size=10, fill="#444")
    else:
        fz = g["floor2"]
        # roof space above the ceiling (storage): highlight where it is need_h high
        dz = (need_h + 0.25 - g["knee"]) / math.tan(p)
        za, zb = te + dz, W - te - dz
        if zb > za:
            sh.rect(za, fz, zb, fz + need_h, "#e6f1e1", opacity=0.9)
            sh.person(W / 2, fz, 1.90)
        d1 = (1.0 + 0.25 - g["knee"]) / math.tan(p)
        sh.line((te + d1, fz + 1.0), (W - te - d1, fz + 1.0), stroke="#888", sw=1, dash="3,3")
        sh.text(te + d1 + 0.1, fz + 1.0 + 0.1, t("storage_1m", lang), size=9, anchor="start", fill="#666")
        h = v.data.get("attic_hatch")
        if h:
            hx0, hy0, hx1, hy1 = h["rect"]
            sh.rect(hx0, g["gc"], hx1, fz, "#ffffff", "#555", 1, dash="4,2")
            sh.text((hx0 + hx1) / 2, g["gc"] - 0.25, t("hatch", lang), size=9, fill="#444")
    sh.person(W / 2 + 1.2, 0, 1.90)
    sh.text(W / 2, -0.25 - g["plinth"] - 0.3, t("ground", lang), size=10, fill="#444")
    # heights
    for z, lab in ((g["ridge"], f"+{num(g['ridge'], 2, lang)}"), (g["gc"], f"+{num(g['gc'], 2, lang)}"),
                   (0.0, "±0,00" if lang == "ro" else "±0.00")):
        sh.line((W + eE + 0.2, z), (W + eE + 0.5, z), stroke="#444", sw=1)
        sh.text(W + eE + 0.55, z - 0.05, lab, size=10, anchor="start", fill="#444")
    sub = t("section_sub", lang, y=num(y_cut, 2, lang))
    return sh.svg(title, sub)
