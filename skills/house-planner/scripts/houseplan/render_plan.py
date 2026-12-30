"""Drawing of one house level as SVG (plan view, house north at the top)."""
from html import escape as htmlesc

from shapely.geometry import Point, box
from shapely.ops import unary_union

from .i18n import STRINGS, num, t, tr
from .variant import HABITABLE

S = 46          # pixels per metre
PAD = 70        # margin for dimensions and title

WALL = "#3c3c3c"
WALL_LOW = "#8a8a8a"   # attic area below 1.80 m
GLASS = "#2f7fbf"
WOOD = "#e9dcc4"
FURN = "#9a9a9a"


class Canvas:
    def __init__(self, x0, y0, x1, y1, title_h=46):
        self.x0, self.y0 = x0, y0
        self.W = (x1 - x0) * S + 2 * PAD
        self.H = (y1 - y0) * S + 2 * PAD + title_h
        self.th = title_h
        self.out = []

    def X(self, x):
        return PAD + (x - self.x0) * S

    def Y(self, y):
        return self.th + PAD + (y - self.y0) * S

    def rect(self, r, fill="none", stroke="none", sw=1, dash=None):
        x0, y0, x1, y1 = r
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.out.append(f'<rect x="{self.X(x0):.1f}" y="{self.Y(y0):.1f}" width="{(x1 - x0) * S:.1f}" '
                        f'height="{(y1 - y0) * S:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def line(self, a, b, stroke="#000", sw=1, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.out.append(f'<line x1="{self.X(a[0]):.1f}" y1="{self.Y(a[1]):.1f}" x2="{self.X(b[0]):.1f}" '
                        f'y2="{self.Y(b[1]):.1f}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def text(self, x, y, s, size=11, anchor="middle", fill="#222", weight="normal", rot=None):
        tr = f' transform="rotate({rot} {self.X(x):.1f} {self.Y(y):.1f})"' if rot is not None else ""
        self.out.append(f'<text x="{self.X(x):.1f}" y="{self.Y(y):.1f}" font-size="{size}" text-anchor="{anchor}" '
                        f'fill="{fill}" font-weight="{weight}" dominant-baseline="middle"{tr}>{s}</text>')

    def raw(self, s):
        self.out.append(s)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W:.0f}" height="{self.H:.0f}" '
                f'viewBox="0 0 {self.W:.0f} {self.H:.0f}" font-family="Helvetica, Arial, sans-serif">'
                f'<rect width="100%" height="100%" fill="white"/>' + "".join(self.out) + "</svg>")


# --- indicative furniture ----------------------------------------------------------------------
def furniture(c, f, lang="en"):
    kind = f["type"]
    x0, y0, x1, y1 = f["rect"]
    w, l = x1 - x0, y1 - y0
    st = dict(fill="none", stroke=FURN, sw=1)
    if kind == "bed":
        c.rect(f["rect"], **st)
        head = f.get("head", "N")
        p = 0.35
        pillow = {"N": (x0, y0, x1, y0 + p), "S": (x0, y1 - p, x1, y1),
                  "W": (x0, y0, x0 + p, y1), "E": (x1 - p, y0, x1, y1)}[head]
        c.rect(pillow, **st)
    elif kind == "tub":
        c.rect(f["rect"], **st)
        c.rect((x0 + 0.08, y0 + 0.08, x1 - 0.08, y1 - 0.08), fill="none", stroke=FURN, sw=0.8)
    elif kind == "shower":
        c.rect(f["rect"], **st)
        c.line((x0, y0), (x1, y1), stroke=FURN, sw=0.6)
        c.line((x0, y1), (x1, y0), stroke=FURN, sw=0.6)
    elif kind in ("wc", "sink"):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        c.raw(f'<ellipse cx="{c.X(cx):.1f}" cy="{c.Y(cy):.1f}" rx="{w * S / 2:.1f}" ry="{l * S / 2:.1f}" '
              f'fill="none" stroke="{FURN}" stroke-width="1"/>')
    elif kind == "table":
        c.rect(f["rect"], **st)
        for fx, fy in f.get("chairs", []):         # chairs placed one by one (e.g. a table by a corner bench)
            c.raw(f'<circle cx="{c.X(fx):.1f}" cy="{c.Y(fy):.1f}" r="{0.18 * S:.1f}" fill="none" stroke="{FURN}"/>')
        n = 0 if "chairs" in f else f.get("seats", 0)
        long_x = w >= l
        per_side = n // 2
        for i in range(per_side):
            if long_x:
                fx = x0 + (i + 0.5) * w / per_side
                for fy in (y0 - 0.25, y1 + 0.25):
                    c.raw(f'<circle cx="{c.X(fx):.1f}" cy="{c.Y(fy):.1f}" r="{0.18 * S:.1f}" fill="none" stroke="{FURN}"/>')
            else:
                fy = y0 + (i + 0.5) * l / per_side
                for fx in (x0 - 0.25, x1 + 0.25):
                    c.raw(f'<circle cx="{c.X(fx):.1f}" cy="{c.Y(fy):.1f}" r="{0.18 * S:.1f}" fill="none" stroke="{FURN}"/>')
    elif kind == "fireplace":
        c.rect(f["rect"], fill="#d9c3a5", stroke="#8a6d45", sw=1)
    elif kind == "hob":
        c.rect(f["rect"], **st)
        for fx in (0.3, 0.7):
            for fy in (0.3, 0.7):
                c.raw(f'<circle cx="{c.X(x0 + fx * w):.1f}" cy="{c.Y(y0 + fy * l):.1f}" r="{0.07 * S:.1f}" '
                      f'fill="none" stroke="{FURN}" stroke-width="0.8"/>')
    elif kind == "kitchen_sink":
        c.rect(f["rect"], **st)
        c.rect((x0 + 0.06, y0 + 0.06, x1 - 0.06, y1 - 0.06), fill="none", stroke=FURN, sw=0.8)
    elif kind in ("armchair", "sofa"):
        c.rect(f["rect"], **st)
        back = f.get("back", "N")
        b_ = 0.18
        br = {"N": (x0, y0, x1, y0 + b_), "S": (x0, y1 - b_, x1, y1), "W": (x0, y0, x0 + b_, y1), "E": (x1 - b_, y0, x1, y1)}[back]
        c.rect(br, fill="#ececec", stroke=FURN, sw=0.8)
    elif kind == "rug":
        c.rect(f["rect"], fill="none", stroke="#cfcfcf", sw=0.8, dash="2,2")
    elif kind == "hood":   # above the hob: drawn dashed, no label
        c.rect(f["rect"], fill="none", stroke=FURN, sw=0.8, dash="3,2")
        return
    elif kind in ("fridge", "oven", "tall_unit"):   # tall units: a diagonal marks full height
        if not f.get("under"):                       # an oven under the hob shows only its letter, between the burners
            c.rect(f["rect"], **st)
            c.line((x0, y1), (x1, y0), stroke="#c8c8c8", sw=0.6)
    else:  # counter, wardrobe, washer, dishwasher, boiler, shelves
        c.rect(f["rect"], **st)
    label = f.get("label") or (t(f"furn.{kind}", lang) if f"furn.{kind}" in STRINGS["en"] else "")
    if label:
        c.text((x0 + x1) / 2, (y0 + y1) / 2, tr(label, lang), size=8, fill="#777")


# --- openings ----------------------------------------------------------------------------------
def wall_span(v, level, x, y, axis):
    """Faces of the wall the opening sits in, along the normal to the wall."""
    lo, hi = None, None
    for x0, y0, x1, y1 in (q for r in v.rooms_on(level) for q in r.rects):
        if axis == "x":   # horizontal wall: look for rooms above and below
            if x0 - 1e-6 <= x <= x1 + 1e-6:
                if y1 <= y + 1e-6 and (lo is None or y1 > lo):
                    lo = y1
                if y0 >= y - 1e-6 and (hi is None or y0 < hi):
                    hi = y0
        else:
            if y0 - 1e-6 <= y <= y1 + 1e-6:
                if x1 <= x + 1e-6 and (lo is None or x1 > lo):
                    lo = x1
                if x0 >= x - 1e-6 and (hi is None or x0 < hi):
                    hi = x0
    return lo, hi


def door_leaf(c, horizontal, a, b, face, direction, hinge):
    """Door leaf and swing arc. The opening spans a..b along the wall, on the wall face `face`;
    the leaf opens towards `direction` (+1 / -1 along the normal)."""
    w = b - a
    h = a if hinge != "hi" else b
    o = b if hinge != "hi" else a
    if horizontal:
        end = (h, face + direction * w)
        c.line((h, face), end, stroke="#555", sw=1.4)
        sweep = 1 if (direction > 0) == (hinge != "hi") else 0
        c.raw(f'<path d="M {c.X(end[0]):.1f} {c.Y(end[1]):.1f} A {w * S:.1f} {w * S:.1f} 0 0 {1 - sweep} '
              f'{c.X(o):.1f} {c.Y(face):.1f}" fill="none" stroke="#999" stroke-width="0.8"/>')
    else:
        end = (face + direction * w, h)
        c.line((face, h), end, stroke="#555", sw=1.4)
        sweep = 1 if (direction > 0) == (hinge != "hi") else 0
        c.raw(f'<path d="M {c.X(end[0]):.1f} {c.Y(end[1]):.1f} A {w * S:.1f} {w * S:.1f} 0 0 {sweep} '
              f'{c.X(face):.1f} {c.Y(o):.1f}" fill="none" stroke="#999" stroke-width="0.8"/>')


def draw_openings(c, v, level):
    te = v.t_ext
    for o in v.openings:
        if o.level != level:
            continue
        a, b = o.at - o.width / 2, o.at + o.width / 2
        if o.side in ("N", "S"):
            y_out = o.inset if o.side == "N" else v.L - o.inset
            y_in = te + o.inset if o.side == "N" else v.L - te - o.inset
            c.rect((a, min(y_out, y_in), b, max(y_out, y_in)), fill="white")
            if o.kind == "window":
                ym = (y_out + y_in) / 2
                dash = "3,2" if o.frosted else None
                for dy in (-0.04, 0.04):
                    c.line((a, ym + dy), (b, ym + dy), stroke=GLASS, sw=1.2, dash=dash)
                c.line((a, y_out), (b, y_out), stroke=WALL, sw=0.8)
                c.line((a, y_in), (b, y_in), stroke=WALL, sw=0.8)
            elif o.kind == "slide":
                ym = (y_out + y_in) / 2
                c.line((a, ym - 0.03), (o.at + 0.05, ym - 0.03), stroke=GLASS, sw=2)
                c.line((o.at - 0.05, ym + 0.03), (b, ym + 0.03), stroke=GLASS, sw=2)
            else:
                if o.swing == "out":           # exterior door opening outwards, onto a porch
                    door_leaf(c, True, a, b, y_out, -1 if o.side == "N" else +1, o.hinge)
                else:
                    door_leaf(c, True, a, b, y_in, +1 if o.side == "N" else -1, o.hinge)
        elif o.side in ("E", "W"):
            x_out = o.inset if o.side == "W" else v.W - o.inset
            x_in = te + o.inset if o.side == "W" else v.W - te - o.inset
            c.rect((min(x_out, x_in), a, max(x_out, x_in), b), fill="white")
            if o.kind == "window":
                xm = (x_out + x_in) / 2
                dash = "3,2" if o.frosted else None
                for dx in (-0.04, 0.04):
                    c.line((xm + dx, a), (xm + dx, b), stroke=GLASS, sw=1.2, dash=dash)
                c.line((x_out, a), (x_out, b), stroke=WALL, sw=0.8)
                c.line((x_in, a), (x_in, b), stroke=WALL, sw=0.8)
            elif o.kind == "slide":
                xm = (x_out + x_in) / 2
                c.line((xm - 0.03, a), (xm - 0.03, o.at + 0.05), stroke=GLASS, sw=2)
                c.line((xm + 0.03, o.at - 0.05), (xm + 0.03, b), stroke=GLASS, sw=2)
            else:
                if o.swing == "out":
                    door_leaf(c, False, a, b, x_out, -1 if o.side == "W" else +1, o.hinge)
                else:
                    door_leaf(c, False, a, b, x_in, +1 if o.side == "W" else -1, o.hinge)
        else:  # interior door
            x, y = o.center
            lo, hi = wall_span(v, level, x, y, o.axis)
            if lo is None or hi is None:
                continue
            if o.axis == "x":
                a, b = x - o.width / 2, x + o.width / 2
                c.rect((a, lo, b, hi), fill="white")
                if o.kind == "opening":
                    pass
                elif o.kind == "slide":
                    ym = (lo + hi) / 2
                    c.line((a, ym - 0.03), (x + 0.05, ym - 0.03), stroke="#555", sw=2)
                    c.line((x - 0.05, ym + 0.03), (b, ym + 0.03), stroke="#555", sw=2)
                else:
                    d = +1 if o.swing == "S" else -1
                    door_leaf(c, True, a, b, hi if d > 0 else lo, d, o.hinge)
            else:
                a, b = y - o.width / 2, y + o.width / 2
                c.rect((lo, a, hi, b), fill="white")
                if o.kind == "opening":
                    pass
                elif o.kind == "slide":
                    xm = (lo + hi) / 2
                    c.line((xm - 0.03, a), (xm - 0.03, y + 0.05), stroke="#555", sw=2)
                    c.line((xm + 0.03, y - 0.05), (xm + 0.03, b), stroke="#555", sw=2)
                else:
                    d = +1 if o.swing == "E" else -1
                    door_leaf(c, False, a, b, hi if d > 0 else lo, d, o.hinge)


# --- room labels ---------------------------------------------------------------------------------
LABEL_MAX_PX = 26        # the room name at most this tall; the area and the dimensions a little smaller
LABEL_MIN_PX = 5
LABEL_K = (1.0, 0.82, 0.68)     # name, area, dimensions: relative sizes
GRID = 0.05                     # metres per cell of the free-floor grid


def _label_obstacles(v, level, furniture=True):
    """Boxes a room label should not cover: furniture, door leaves (the square each leaf sweeps), the attic hatch,
    stair parts."""
    out = []
    for f in v.data.get("furniture", []) if furniture else []:
        if f.get("level", "ground") == level and f["type"] != "rug":
            out.append(tuple(f["rect"]))
            if f["type"] == "table" and f.get("chairs"):          # the chairs or stools drawn around it
                out += [(x - 0.2, y - 0.2, x + 0.2, y + 0.2) for x, y in f["chairs"]]
            elif f["type"] == "table" and f.get("seats"):
                x0_, y0_, x1_, y1_ = f["rect"]
                out.append((x0_ - 0.5, y0_ - 0.5, x1_ + 0.5, y1_ + 0.5))
    te = v.t_ext
    for o in v.openings:
        if o.level != level or o.kind != "door":
            continue
        w = o.width
        if o.center:
            x, y = o.center
            if o.axis == "x":
                out.append((x - w / 2, y, x + w / 2, y + w) if o.swing == "S" else (x - w / 2, y - w, x + w / 2, y))
            else:
                out.append((x, y - w / 2, x + w, y + w / 2) if o.swing == "E" else (x - w, y - w / 2, x, y + w / 2))
        elif o.side and o.swing == "out":       # the leaf sweeps the porch floor outside the wall
            a, b = o.at - w / 2, o.at + w / 2
            if o.side == "N":
                out.append((a, o.inset - w, b, o.inset))
            elif o.side == "S":
                out.append((a, v.L - o.inset, b, v.L - o.inset + w))
            elif o.side == "W":
                out.append((o.inset - w, a, o.inset, b))
            else:
                out.append((v.W - o.inset, a, v.W - o.inset + w, b))
        elif o.side:
            a, b = o.at - w / 2, o.at + w / 2
            if o.side == "N":
                out.append((a, te + o.inset, b, te + o.inset + w))
            elif o.side == "S":
                f_ = v.L - te - o.inset
                out.append((a, f_ - w, b, f_))
            elif o.side == "W":
                out.append((te + o.inset, a, te + o.inset + w, b))
            else:
                f_ = v.W - te - o.inset
                out.append((f_ - w, a, f_, b))
    for key in ("porch", "terrace"):                # posts of the porch and the terrace
        out += [(px - 0.15, py - 0.15, px + 0.15, py + 0.15) for px, py in (v.data.get(key) or {}).get("posts", [])]
    h = v.data.get("attic_hatch")
    if h and h.get("level", "ground") == level:
        out.append(tuple(h["rect"]))
    ch = v.data.get("chimney")
    if ch and level == "ground":
        out.append(tuple(ch["rect"]))
    for st in v.stairs():
        if st["level"] == level:
            out += [tuple(prt["rect"]) for prt in st["parts"]]
    return out


def _best_label_box(r, obstacles, unit_w, unit_h):
    """The free rectangle of the room (metres) where the label gets the largest font, and whether to turn it.
    unit_w / unit_h: the label's width / height in metres for a 1 px name font."""
    import numpy as np
    x0, y0, x1, y1 = r.poly.bounds
    nx, ny = max(1, int((x1 - x0) / GRID)), max(1, int((y1 - y0) / GRID))
    xs = x0 + (np.arange(nx) + 0.5) * GRID
    ys = y0 + (np.arange(ny) + 0.5) * GRID
    free = np.zeros((ny, nx), bool)
    pad = 0.06
    for a0, b0, a1, b1 in r.rects:
        free |= ((xs[None, :] > a0 + pad) & (xs[None, :] < a1 - pad) & (ys[:, None] > b0 + pad) & (ys[:, None] < b1 - pad))
    for a0, b0, a1, b1 in obstacles:
        free &= ~((xs[None, :] > a0 - pad) & (xs[None, :] < a1 + pad) & (ys[:, None] > b0 - pad) & (ys[:, None] < b1 + pad))
    best = (0.0, None, False)
    heights = np.zeros(nx, int)
    for j in range(ny):                       # largest rectangles in a binary grid, row by row (histogram method)
        heights = np.where(free[j], heights + 1, 0)
        stack = []
        for i in range(nx + 1):
            hcur = heights[i] if i < nx else 0
            start = i
            while stack and stack[-1][1] >= hcur:
                si, sh = stack.pop()
                if sh > 0:
                    W, H = (i - si) * GRID, sh * GRID
                    for turned in (False, True):
                        uw, uh = (unit_h, unit_w) if turned else (unit_w, unit_h)
                        px = min(W / uw, H / uh)
                        if turned:
                            px /= 1.25             # turned text only when clearly larger
                        if px > best[0]:
                            best = (px, (x0 + si * GRID, y0 + (j - sh + 1) * GRID, x0 + i * GRID, y0 + (j + 1) * GRID),
                                    turned)
                start = si
            stack.append((start, hcur))
    px, box_, turned = best
    return (px * 1.25 if turned else px), box_, turned


def room_label(c, v, r, level, lang, ground):
    """Name, area and dimensions of a room, centred in its largest free rectangle, with the largest font that fits
    (at most LABEL_MAX_PX); a white halo keeps it readable over lines."""
    area = f"{num(v.room_floor(r).area, 1, lang)} m²"
    if not ground:
        area += f" ({t('h180', lang, a=num(v.usable_area(r), 1, lang))})"
    dims = " + ".join(f"{num(q[2] - q[0], 2, lang)} × {num(q[3] - q[1], 2, lang)}" for q in r.rects)
    fit_label(c, r, [r.name(lang), area, dims], _label_obstacles(v, level),
              fills=("#1f1f1f", "#333", "#666"), weights=("bold" if r.type in HABITABLE else "600", "normal", "normal"),
              fallback=r.label_at)


def outdoor_label(c, v, rect, name, level, lang, furniture=True, max_px=LABEL_MAX_PX):
    """The porch or terrace: name, area and dimensions, in the wood colours, clear of its table, posts and door."""
    from types import SimpleNamespace
    x0, y0, x1, y1 = rect
    zone = SimpleNamespace(rects=[tuple(rect)], poly=box(*rect), rect=tuple(rect))
    fit_label(c, zone, [name, f"{num((x1 - x0) * (y1 - y0), 1, lang)} m²", f"{num(x1 - x0, 2, lang)} × {num(y1 - y0, 2, lang)}"],
              _label_obstacles(v, level, furniture), fills=("#4f3f26", "#6b5a3c", "#7d6c4e"),
              weights=("bold", "normal", "normal"), halo=WOOD, max_px=max_px)


def fit_label(c, zone, lines, obstacles, fills, weights, halo="#ffffff", fallback=None, max_px=LABEL_MAX_PX):
    """Three lines (name, area, dimensions) centred in the zone's largest free rectangle with the largest font that
    fits (at most LABEL_MAX_PX), turned −90° when that is clearly larger; a halo keeps them readable over lines."""
    char = (0.60, 0.56, 0.56)                    # average glyph width per em (bold name a little wider)
    unit_w = max(len(s_) * ch * k for s_, ch, k in zip(lines, char, LABEL_K)) / S
    unit_h = sum(LABEL_K) * 1.2 / S
    px, box_, turned = _best_label_box(zone, obstacles, unit_w, unit_h)
    if box_ is None:
        cx, cy = fallback or ((zone.rect[0] + zone.rect[2]) / 2, (zone.rect[1] + zone.rect[3]) / 2)
        px, turned = LABEL_MIN_PX, False
    else:
        cx, cy = (box_[0] + box_[2]) / 2, (box_[1] + box_[3]) / 2
    px = max(LABEL_MIN_PX, min(max_px, px * 0.94))
    sizes = [px * k for k in LABEL_K]
    total = sum(sz * 1.2 for sz in sizes)
    X, Y = c.X(cx), c.Y(cy)
    off = -total / 2
    for s_, sz, fill, wt in zip(lines, sizes, fills, weights):
        off += sz * 1.2 / 2
        dx, dy = (off, 0) if turned else (0, off)
        tr = f' transform="rotate(-90 {X + dx:.1f} {Y + dy:.1f})"' if turned else ""
        c.raw(f'<text x="{X + dx:.1f}" y="{Y + dy:.1f}" font-size="{sz:.1f}" text-anchor="middle" '
              f'dominant-baseline="middle" fill="{fill}" font-weight="{wt}" stroke="{halo}" '
              f'stroke-width="{max(1.5, sz * 0.14):.1f}" stroke-linejoin="round" paint-order="stroke"{tr}>'
              f'{htmlesc(s_)}</text>')
        off += sz * 1.2 / 2



# --- axes and the entrance dimension --------------------------------------------------------------
def axes(v):
    """Axes at the main corners: the centre lines of the exterior walls, one per distinct face line of the body
    outline. Returns (xs west → east, ys from the street side back)."""
    body = v.body()
    half = v.t_ext / 2
    xs, ys = [], []
    pts = list(body.exterior.coords)
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        if abs(ax - bx) < 1e-6 and abs(ay - by) > 1e-6:          # a face along y: west or east face
            ym = (ay + by) / 2
            xs.append(ax + half if body.contains(Point(ax + 0.05, ym)) else ax - half)
        elif abs(ay - by) < 1e-6 and abs(ax - bx) > 1e-6:        # a face along x: street-side or back face
            xm = (ax + bx) / 2
            ys.append(ay + half if body.contains(Point(xm, ay + 0.05)) else ay - half)

    def merge(vals):
        out = []
        for z in sorted(vals):
            if not out or z - out[-1] > 0.05:
                out.append(z)
        return out
    return merge(xs), merge(ys)


def draw_axes(c, v, x0, y0, x1, y1):
    """Thin dash-dot axis lines with numbered / lettered bubbles on all four sides; drawn before everything else, so
    the house, the porch and the rooms cover them and they show only around the drawing."""
    xs, ys = axes(v)
    r = 10 / S
    top, bot, left, right = y0 - 0.75, y1 + 0.75, x0 - 0.75, x1 + 0.75
    for x in xs:
        c.line((x, top + r), (x, bot - r), stroke="#9aa3ad", sw=0.7, dash="10,3,2,3")
    for y in ys:
        c.line((left + r, y), (right - r, y), stroke="#9aa3ad", sw=0.7, dash="10,3,2,3")
    marks = []
    for i, x in enumerate(xs):
        marks += [(x, top, str(i + 1)), (x, bot, str(i + 1))]
    for i, y in enumerate(ys):
        marks += [(left, y, chr(ord("A") + i)), (right, y, chr(ord("A") + i))]
    return marks                                  # bubbles go on top at the end


def draw_entrance_dim(c, v, level, lang):
    """How far the main entrance is from the street side of the house (y = 0), and where the door sits along its
    wall."""
    door = v.entrance(level)
    if door is None or door.side == "N":
        return
    bx0, _, bx1, _ = v.body().bounds
    a, b = door.at - door.width / 2, door.at + door.width / 2
    if door.side == "S":
        yf, east = v.L - door.inset, False
    else:
        yf, east = a, door.side == "E"
    if yf < 0.5:
        return
    xd = bx1 + 0.45 if east else bx0 - 0.45
    col = "#a3462d"
    c.line((xd, 0), (xd, yf), stroke=col, sw=0.9)
    for yy in (0, yf):
        c.line((xd - 0.1, yy), (xd + 0.1, yy), stroke=col, sw=0.9)
    c.line((xd, 0), (bx1 if east else bx0, 0), stroke=col, sw=0.5, dash="2,2")
    if door.side == "S":
        c.line((xd, yf), (a, yf), stroke=col, sw=0.5, dash="2,2")
        # where the door sits along its wall, from the west face of the house
        yc = yf + 0.35
        c.line((bx0, yc), (b, yc), stroke=col, sw=0.7)
        for xx in (bx0, a, b):
            c.line((xx, yc - 0.08), (xx, yc + 0.08), stroke=col, sw=0.7)
        c.text((bx0 + a) / 2, yc + 0.17, num(a - bx0, 2, lang), size=8, fill=col)
        c.text((a + b) / 2, yc + 0.17, num(b - a, 2, lang), size=8, fill=col)
    else:
        c.line((xd, yf), (bx1 if east else bx0, yf), stroke=col, sw=0.5, dash="2,2")
    c.text(xd + (0.17 if east else -0.17), yf / 2, t("entrance_dim", lang, d=num(yf, 2, lang)), size=9, fill=col,
           rot=-90)


# --- one level ---------------------------------------------------------------------------------
def render_level(v, level, north=None, title="", lang="en", mode="plan"):
    """The plan of a level. mode "dims": the dimensioned plan (render_dims) — no furniture, compact room labels with
    the floor level, three rows of dimensions round the house, chains through the rooms, opening codes."""
    d = v.data
    ground = level == "ground"
    dims = mode == "dims"
    if dims:
        from . import plan_model as PM
        from . import render_dims as RD
        gs = [g for g in PM.gaps(v) if g.level == level]
    # eaves: the main roof (each side with its own overhang) and a lean-to over the terrace (0.3 m overhang)
    outlines = [v.roof_outline()]
    t_ = d.get("terrace")
    if t_ and t_.get("roof") != "main":
        tx0, ty0, tx1, ty1 = t_["rect"]
        outlines.append(box(tx0 - 0.3, ty0, tx1 + 0.3, ty1 + 0.3))
    parts = [g.bounds for g in outlines] + [v.body().bounds]
    if ground:
        for g in (v.porch(), v.terrace()):
            if g is not None:
                parts.append(g.bounds)
    x0 = min(p[0] for p in parts) - 0.6
    y0 = min(p[1] for p in parts) - 0.6
    x1 = max(p[2] for p in parts) + 0.6
    y1 = max(p[3] for p in parts) + 0.6
    if dims:                                     # room for the three rows of dimensions round the house
        ex = RD.extents(v, level)
        mg = RD.margin()
        x0, y0, x1, y1 = ex[0] - mg, ex[1] - mg, ex[2] + mg, ex[3] + mg
    c = Canvas(x0, y0, x1, y1, title_h=80 if dims else 46)
    marks = draw_axes(c, v, x0, y0, x1, y1)

    for rp in outlines:
        pts = " ".join(f"{c.X(x):.1f},{c.Y(y):.1f}" for x, y in rp.exterior.coords)
        c.raw(f'<polygon points="{pts}" fill="none" stroke="#b5b5b5" stroke-width="1" stroke-dasharray="6,4"/>')

    # porch and terrace
    if ground:
        for key in ("porch", "terrace"):
            g = d.get(key)
            if not g:
                continue
            c.rect(g["rect"], fill=WOOD, stroke="#b9a37f", sw=1)
            gx0, gy0, gx1, gy1 = g["rect"]
            strip = v.translucent_strip(key)
            if strip is not None:
                sx0, sy0, sx1, sy1 = strip.bounds
                c.rect((sx0, sy0, sx1, sy1), fill="#f7f1e6", stroke="#b9a37f", sw=0.8, dash="3,3")
                c.text(sx1 - 0.15, (sy0 + sy1) / 2 + 0.08, t("translucent", lang), size=8, fill="#8a7a5c", anchor="end")
            for px, py in g.get("posts", []):
                c.rect((px - 0.1, py - 0.1, px + 0.1, py + 0.1), fill="#7a5a32")

    # body: solid walls, then the rooms cut out of it
    for wr in v.wings():
        c.rect(wr, fill=WALL)
    rooms = v.rooms_on(level)
    if not ground:
        c.rect((v.t_ext, v.t_ext, v.W - v.t_ext, v.L - v.t_ext), fill=WALL_LOW)
    for r in rooms:
        if r.extra:          # an L-shaped room: one outline, so no seam shows where its rectangles meet
            pts = " ".join(f"{c.X(x):.1f},{c.Y(y):.1f}" for x, y in r.poly.exterior.coords)
            c.raw(f'<polygon points="{pts}" fill="white" stroke="white" stroke-width="0.6"/>')
        else:
            c.rect(r.rect, fill="white")
    if not ground:
        sx0, sx1 = v.attic_strip(1.8)
        for r in rooms:
            for a, b in ((r.rect[0], min(sx0, r.rect[2])), (max(sx1, r.rect[0]), r.rect[2])):
                if b > a:
                    c.rect((a, r.rect[1], b, r.rect[3]), fill="#f0f0f0")
        c.line((sx0, v.t_ext), (sx0, v.L - v.t_ext), stroke="#c06", sw=0.8, dash="5,3")
        c.line((sx1, v.t_ext), (sx1, v.L - v.t_ext), stroke="#c06", sw=0.8, dash="5,3")

    # stairs (flights, landings) and stair voids on the level above
    for st in v.stairs():
        if st["level"] == level:
            first = True
            for prt in st["parts"]:
                px0, py0, px1, py1 = prt["rect"]
                above = prt.get("above")   # above the cut plane (~1.2 m): dashed, so what is underneath stays visible
                c.rect(prt["rect"], fill="none" if above else "white", stroke="#555", sw=1, dash="5,3" if above else None)
                if prt["kind"] != "flight":
                    continue
                n = prt["treads"]
                horiz = prt["dir"] in ("E", "W")
                for i in range(1, n):
                    if horiz:
                        xx = px0 + i * (px1 - px0) / n
                        c.line((xx, py0), (xx, py1), stroke="#999", sw=0.7, dash="2,3" if above else None)
                    else:
                        yy = py0 + i * (py1 - py0) / n
                        c.line((px0, yy), (px1, yy), stroke="#999", sw=0.7, dash="2,3" if above else None)
                # walking-line arrow
                cxm, cym = (px0 + px1) / 2, (py0 + py1) / 2
                a, b = {"S": ((cxm, py0 + 0.1), (cxm, py1 - 0.1)), "N": ((cxm, py1 - 0.1), (cxm, py0 + 0.1)),
                        "E": ((px0 + 0.1, cym), (px1 - 0.1, cym)), "W": ((px1 - 0.1, cym), (px0 + 0.1, cym))}[prt["dir"]]
                c.raw('<defs><marker id="sa" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto">'
                      '<path d="M0,0 L7,3.5 L0,7 z" fill="#555"/></marker></defs>')
                c.raw(f'<line x1="{c.X(a[0]):.1f}" y1="{c.Y(a[1]):.1f}" x2="{c.X(b[0]):.1f}" y2="{c.Y(b[1]):.1f}" '
                      f'stroke="#555" stroke-width="1" marker-end="url(#sa)"/>')
                if first:
                    c.raw(f'<circle cx="{c.X(a[0]):.1f}" cy="{c.Y(a[1]):.1f}" r="3" fill="#555"/>')
                    c.text(cxm, cym, t("up", lang), size=9, fill="#555",
                           rot=-90 if prt["dir"] in ("N", "S") else None)
                    first = False
        if st.get("void_on") == level:
            for r_ in st["void_rects"]:
                c.rect(r_, fill="#f4f4f4", stroke="#555", sw=1.6)
                c.line((r_[0], r_[1]), (r_[2], r_[3]), stroke="#ccc", sw=0.6)
            vx = sum((r_[0] + r_[2]) / 2 for r_ in st["void_rects"]) / len(st["void_rects"])
            vy = sum((r_[1] + r_[3]) / 2 for r_ in st["void_rects"]) / len(st["void_rects"])
            c.text(vx, vy, t("stair_void", lang), size=9, fill="#555")

    # timber railings of the porch and of a terrace drawn as a porch, and the terrace steps
    if ground:
        for ln in v.railings():
            if d.get("recessed_porch") and d["recessed_porch"].get("railing") and ln.within(
                    box(*d["recessed_porch"]["rect"]).buffer(0.01)):
                continue                     # the recessed porch draws its own
            pts = " ".join(f"{c.X(x_):.1f},{c.Y(y_):.1f}" for x_, y_ in ln.coords)
            c.raw(f'<polyline points="{pts}" fill="none" stroke="#8a6a42" stroke-width="3"/>')
        ts = v.terrace_steps()
        if ts:
            (sx0, sy0, sx1, sy1), n = ts
            c.rect((sx0, sy0, sx1, sy1), fill="#e4ded3", stroke="#9a9184", sw=0.8)
            for i in range(1, n - 1):
                yy = sy0 + i * 0.30
                c.line((sx0, yy), (sx1, yy), stroke="#9a9184", sw=0.6)

    # steps outside doors that open straight onto the ground
    if ground:
        for o, rect, n in v.door_steps():
            sx0, sy0, sx1, sy1 = rect
            c.rect(rect, fill="#e4ded3", stroke="#9a9184", sw=0.8)
            for i in range(1, n):
                f = i / n
                if o.side in ("W", "E"):
                    xx = sx0 + f * (sx1 - sx0)
                    c.line((xx, sy0), (xx, sy1), stroke="#9a9184", sw=0.6)
                else:
                    yy = sy0 + f * (sy1 - sy0)
                    c.line((sx0, yy), (sx1, yy), stroke="#9a9184", sw=0.6)

    # porch cut into the body (under the house, open on one side): drawn over the walls
    rp = d.get("recessed_porch")
    if rp and ground:
        gx0, gy0, gx1, gy1 = rp["rect"]
        c.rect(rp["rect"], fill=WOOD, stroke="#b9a37f", sw=1)
        side = rp.get("side", "W")
        edge = {"W": gx0, "E": gx1, "N": gy0, "S": gy1}[side]
        lo, hi = (gy0, gy1) if side in ("W", "E") else (gx0, gx1)
        gap = rp.get("entrance_gap")
        if rp.get("railing"):                 # timber railing along the open side, gap for the entrance
            for s0, s1 in ([(lo, gap[0]), (gap[1], hi)] if gap else [(lo, hi)]):
                if s1 - s0 > 0.1:
                    if side in ("W", "E"):
                        c.rect((edge + (0.02 if side == "W" else -0.08), s0, edge + (0.08 if side == "W" else -0.02), s1),
                               fill="#8a6a42")
                    else:
                        c.rect((s0, edge + (0.02 if side == "N" else -0.08), s1, edge + (0.08 if side == "N" else -0.02)),
                               fill="#8a6a42")
        for q in rp.get("posts", []):
            px, py = ((edge + (0.08 if side == "W" else -0.08), q) if side in ("W", "E")
                      else (q, edge + (0.08 if side == "N" else -0.08)))
            c.rect((px - 0.08, py - 0.08, px + 0.08, py + 0.08), fill="#7a5a32")
        fz = rp.get("floor_z", 0.0)
        if fz:
            c.text((gx0 + gx1) / 2, gy1 - 0.12, f"{'+' if fz > 0 else '−'}{num(abs(fz), 2, lang)}", size=9, fill="#6b5a3c")

    for f in d.get("furniture", []):
        if f.get("level", "ground") == level and not dims:
            furniture(c, f, lang)

    h = d.get("attic_hatch")
    if h and h.get("level", "ground") == level:
        from .checks import ladder_zone
        zone, _ = ladder_zone(v, h)
        if not dims:
            c.rect(zone.bounds, fill="none", stroke="#a0a0a0", sw=0.7, dash="1,2")
        hx0, hy0, hx1, hy1 = h["rect"]
        c.rect(h["rect"], fill="none", stroke="#555", sw=1.2, dash="5,3")
        c.line((hx0, hy0), (hx1, hy1), stroke="#555", sw=0.7, dash="5,3")
        c.line((hx0, hy1), (hx1, hy0), stroke="#555", sw=0.7, dash="5,3")
        c.text((hx0 + hx1) / 2, (hy0 + hy1) / 2, t("hatch", lang), size=8, fill="#444",
               rot=-90 if (hy1 - hy0) > (hx1 - hx0) else None)

    ch = d.get("chimney")
    if ch:
        c.rect(ch["rect"], fill="#5a3b2a", stroke="#5a3b2a")
        c.line((ch["rect"][0], ch["rect"][1]), (ch["rect"][2], ch["rect"][3]), stroke="#c9a17a", sw=0.8)

    draw_openings(c, v, level)

    # room labels: name, area and dimensions, as large as the free floor of the room allows
    if dims:
        obst = _label_obstacles(v, level, furniture=False) + RD.label_obstacles(v, level, gs)
        hd = d.get("heights", {})
        z = 0.0 if ground else hd.get("ground_clear", 2.65) + hd.get("slab", 0.3)
        lvl_txt = "±0,00" if abs(z) < 1e-6 else f"+{num(z, 2, lang)}"
    for r in rooms:
        if r.type == "stairs" or (r.label is not None and not r.label.strip()):
            continue
        if dims:            # name, area and the floor level, smaller: the dimensions are on the chains
            fit_label(c, r, [r.name(lang), f"{num(v.room_floor(r).area, 1, lang)} m²", lvl_txt], obst,
                      fills=("#1f1f1f", "#333", "#7a2d6b"), weights=("bold", "normal", "normal"), fallback=r.label_at,
                      max_px=15)
        else:
            room_label(c, v, r, level, lang, ground)
    if ground:            # porch and terrace: name, area and dimensions too
        for key in ("porch", "terrace", "recessed_porch"):
            g = d.get(key)
            if g:
                outdoor_label(c, v, g["rect"], t(g.get("label", "porch" if key == "recessed_porch" else key), lang),
                              level, lang, furniture=not dims, max_px=15 if dims else LABEL_MAX_PX)

    # overall dimensions
    if dims:
        RD.decorate(c, v, level, lang, gs)
    else:
        _overall_dims(c, v, level, lang, x0, y0)
    for x, y, s in marks:                         # axis bubbles, on top of everything
        c.raw(f'<circle cx="{c.X(x):.1f}" cy="{c.Y(y):.1f}" r="10" fill="white" stroke="#4a5560" stroke-width="1"/>')
        c.text(x, y + 0.01, s, size=11, weight="bold", fill="#2b3640")
    _north_and_title(c, north, title, ground, lang, dims)
    return c.svg()


def _overall_dims(c, v, level, lang, x0, y0):
    c.line((0, y0 + 0.35), (v.W, y0 + 0.35), stroke="#333", sw=0.8)
    for xx in (0, v.W):
        c.line((xx, y0 + 0.25), (xx, y0 + 0.45), stroke="#333", sw=0.8)
    c.text(v.W / 2, y0 + 0.15, f"{num(v.W, 2, lang)} m", size=11)
    c.line((x0 + 0.35, 0), (x0 + 0.35, v.L), stroke="#333", sw=0.8)
    for yy in (0, v.L):
        c.line((x0 + 0.25, yy), (x0 + 0.45, yy), stroke="#333", sw=0.8)
    c.text(x0 + 0.15, v.L / 2, f"{num(v.L, 2, lang)} m", size=11, rot=-90)
    draw_entrance_dim(c, v, level, lang)


def _north_and_title(c, north, title, ground, lang, dims):
    # north arrow: a filled triangle pointing to true north
    if north is not None:
        nx, ny = north
        ax, ay = c.W - 42, c.th + 36
        L = 20
        px, py = -ny, nx  # perpendicular
        tip = (ax + nx * L, ay + ny * L)
        b1 = (ax - nx * L * 0.6 + px * 8, ay - ny * L * 0.6 + py * 8)
        b2 = (ax - nx * L * 0.6 - px * 8, ay - ny * L * 0.6 - py * 8)
        c.raw(f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {b1[0]:.1f},{b1[1]:.1f} {ax:.1f},{ay:.1f} {b2[0]:.1f},{b2[1]:.1f}" fill="#222"/>')
        c.raw(f'<text x="{ax + nx * (L + 12):.1f}" y="{ay + ny * (L + 12):.1f}" font-size="12" font-weight="bold" '
              f'text-anchor="middle" dominant-baseline="middle">N</text>')

    c.raw(f'<text x="14" y="22" font-size="15" font-weight="bold">{title}</text>')
    sub = t("ground", lang) if ground else t("attic_legend", lang)
    c.raw(f'<text x="14" y="40" font-size="11" fill="#555">{sub} · {t("eaves_legend", lang)}</text>')
    c.raw(f'<text x="14" y="55" font-size="11" fill="#555">{t("axes_legend", lang)}</text>')
    if dims:
        c.raw(f'<text x="14" y="70" font-size="11" fill="#555">{t("dims_legend", lang)}</text>')
        c.raw(f'<text x="14" y="85" font-size="11" fill="#7a2d6b">{t("dims_legend2", lang)}</text>')
