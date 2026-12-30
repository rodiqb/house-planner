"""DXF export of a level's plan (for the architect, so nothing has to be redrawn).

AutoCAD R12 (AC1009), ASCII: AutoCAD, ArchiCAD, BricsCAD, DraftSight, LibreCAD, QCAD and FreeCAD all read it. One
drawing unit = 1 cm; x to the east side, y up = towards the street (the plan is drawn as on paper, street at the top).
Layers (these names in Romanian, EN below in any other language): PERETI walls with the openings cut out, FERESTRE windows,
USI doors (leaf and swing), CAMERE room names and areas, TAMPLARIE opening codes, COTE / COTE_INT dimension chains
(lines and figures, not associative dimensions), AXE axes, NIVELURI levels, PRISPA porch, posts, railings and steps,
STREASINA edge of the eaves, MOBILIER indicative furniture, TRAPA loft hatch, COS chimney. Text is written in the
Central European code page (ANSI_1250)."""
import math
import re

from shapely.geometry import box

from . import plan_model as PM
from . import render_dims as RD
from .i18n import num, t

U = 100.0                                            # metres → drawing units (cm)
LAYERS = [("PERETI", 7, "CONTINUOUS"), ("FERESTRE", 5, "CONTINUOUS"), ("USI", 3, "CONTINUOUS"),
          ("CAMERE", 7, "CONTINUOUS"), ("TAMPLARIE", 6, "CONTINUOUS"), ("COTE", 1, "CONTINUOUS"),
          ("COTE_INT", 4, "CONTINUOUS"), ("AXE", 1, "CENTER"), ("NIVELURI", 1, "CONTINUOUS"),
          ("PRISPA", 30, "CONTINUOUS"), ("STREASINA", 8, "DASHED"), ("MOBILIER", 9, "CONTINUOUS"),
          ("TRAPA", 8, "DASHED"), ("COS", 7, "CONTINUOUS")]
SUBST = {"ș": "ş", "ț": "ţ", "Ș": "Ş", "Ț": "Ţ", "²": "2", "→": "->", "−": "-", "–": "-", "—": "-", "≥": ">="}


class Writer:
    def __init__(self):
        self.ents = []
        self.ext = [math.inf, math.inf, -math.inf, -math.inf]

    def _p(self, x, y):
        X, Y = x * U, -y * U
        self.ext = [min(self.ext[0], X), min(self.ext[1], Y), max(self.ext[2], X), max(self.ext[3], Y)]
        return X, Y

    def _e(self, *pairs):
        self.ents.append(pairs)

    def line(self, layer, a, b):
        (x1, y1), (x2, y2) = self._p(*a), self._p(*b)
        self._e((0, "LINE"), (8, layer), (10, x1), (20, y1), (30, 0.0), (11, x2), (21, y2), (31, 0.0))

    def poly(self, layer, pts, closed=False):
        pts = [self._p(*p) for p in pts]
        if closed and len(pts) > 1 and pts[0] == pts[-1]:
            pts = pts[:-1]
        e = [(0, "POLYLINE"), (8, layer), (66, 1), (10, 0.0), (20, 0.0), (30, 0.0), (70, 1 if closed else 0)]
        for x, y in pts:
            e += [(0, "VERTEX"), (8, layer), (10, x), (20, y), (30, 0.0)]
        e += [(0, "SEQEND"), (8, layer)]
        self._e(*e)

    def rect(self, layer, r):
        x0, y0, x1, y1 = r
        self.poly(layer, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True)

    def circle(self, layer, c, r):
        x, y = self._p(*c)
        self._e((0, "CIRCLE"), (8, layer), (10, x), (20, y), (30, 0.0), (40, r * U))

    def arc_quarter(self, layer, centre, p1, p2):
        """The arc from p1 to p2 round `centre` (house coordinates), the short way."""
        cx, cy = self._p(*centre)
        a1 = math.degrees(math.atan2(-p1[1] * U - cy, p1[0] * U - cx)) % 360
        a2 = math.degrees(math.atan2(-p2[1] * U - cy, p2[0] * U - cx)) % 360
        if (a2 - a1) % 360 > 180:
            a1, a2 = a2, a1
        r = math.hypot(p1[0] - centre[0], p1[1] - centre[1]) * U
        self._e((0, "ARC"), (8, layer), (10, cx), (20, cy), (30, 0.0), (40, r), (50, a1), (51, a2))

    def text(self, layer, p, h, s, rot=0.0):
        """Text centred (both ways) on p; h in metres; rot in degrees, counter-clockwise on the drawing."""
        x, y = self._p(*p)
        s = "".join(SUBST.get(ch, ch) for ch in str(s))
        self._e((0, "TEXT"), (8, layer), (10, x), (20, y), (30, 0.0), (40, h * U), (1, s), (50, rot), (72, 1),
                (11, x), (21, y), (31, 0.0), (73, 2))

    def dumps(self):
        out = []

        def w(code, val):
            if isinstance(val, float):
                val = f"{val:.4f}".rstrip("0").rstrip(".") if abs(val) < 1e9 else str(val)
            out.append(f"{code:>3}\n{val}\n")

        x0, y0, x1, y1 = self.ext if self.ext[0] < math.inf else (0, 0, 1, 1)
        for c, v in ((0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1009"), (9, "$DWGCODEPAGE"), (3, "ANSI_1250"),
                     (9, "$INSBASE"), (10, 0.0), (20, 0.0), (30, 0.0), (9, "$EXTMIN"), (10, x0), (20, y0), (30, 0.0),
                     (9, "$EXTMAX"), (10, x1), (20, y1), (30, 0.0), (9, "$LTSCALE"), (40, 1.0), (0, "ENDSEC")):
            w(c, v)
        w(0, "SECTION"), w(2, "TABLES")
        ltypes = [("CONTINUOUS", "Solid line", []), ("DASHED", "__ __ __", [20.0, -10.0]),
                  ("CENTER", "____ _ ____", [45.0, -10.0, 5.0, -10.0])]
        w(0, "TABLE"), w(2, "LTYPE"), w(70, len(ltypes))
        for name, desc, pat in ltypes:
            for c, v in ((0, "LTYPE"), (2, name), (70, 0), (3, desc), (72, 65), (73, len(pat)),
                         (40, float(sum(abs(x) for x in pat)))):
                w(c, v)
            for x in pat:
                w(49, float(x))
        w(0, "ENDTAB")
        w(0, "TABLE"), w(2, "LAYER"), w(70, len(LAYERS))
        for name, col, lt in LAYERS:
            for c, v in ((0, "LAYER"), (2, name), (70, 0), (62, col), (6, lt)):
                w(c, v)
        w(0, "ENDTAB")
        w(0, "TABLE"), w(2, "STYLE"), w(70, 1)
        for c, v in ((0, "STYLE"), (2, "STANDARD"), (70, 0), (40, 0.0), (41, 1.0), (50, 0.0), (71, 0), (42, 2.5),
                     (3, "txt"), (4, "")):
            w(c, v)
        w(0, "ENDTAB"), w(0, "ENDSEC")
        w(0, "SECTION"), w(2, "ENTITIES")
        for e in self.ents:
            for c, v in e:
                w(c, v)
        w(0, "ENDSEC"), w(0, "EOF")
        return "".join(out)


def door_leaf(v, g):
    """(hinge, leaf end, other jamb) of a door, house coordinates — as render_plan draws it."""
    o, w = g.o, g.o.width
    if g.exterior:
        out_dir = {"N": -1, "S": 1, "W": -1, "E": 1}[g.side]
        inner = g.hi if g.outer == g.lo else g.lo
        face, d = (g.outer, out_dir) if o.swing == "out" else (inner, -out_dir)
    elif g.horizontal:
        d = 1 if o.swing == "S" else -1
        face = g.hi if d > 0 else g.lo
    else:
        d = 1 if o.swing == "E" else -1
        face = g.hi if d > 0 else g.lo
    h, other = (g.a, g.b) if o.hinge != "hi" else (g.b, g.a)
    if g.horizontal:
        return (h, face), (h, face + d * w), (other, face)
    return (face, h), (face + d * w, h), (face, other)


# layer names for any language but Romanian
EN = {"PERETI": "WALLS", "FERESTRE": "WINDOWS", "USI": "DOORS", "CAMERE": "ROOMS", "TAMPLARIE": "JOINERY", "COTE_INT": "DIM_INT", "COTE": "DIM", "AXE": "AXES", "NIVELURI": "LEVELS", "PRISPA": "PORCH", "STREASINA": "EAVES", "MOBILIER": "FURNITURE", "TRAPA": "HATCH", "COS": "CHIMNEY"}


def plan_dxf(v, level, lang="ro"):
    """The whole plan of one level as a DXF text, with the layers named in Romanian or in English."""
    s = _plan_dxf(v, level, lang)
    return s if lang == "ro" else re.sub(r"(?m)^(%s)$" % "|".join(EN), lambda m: EN[m.group(1)], s)


def _plan_dxf(v, level, lang="ro"):
    """The whole plan of one level as a DXF text."""
    W = Writer()
    d = v.data
    gs = [g for g in PM.gaps(v) if g.level == level]
    ground = level == "ground"
    # walls with the openings cut out
    wl = PM.walls(v, level, gs)
    for poly in getattr(wl, "geoms", [wl]):
        if poly.is_empty:
            continue
        W.poly("PERETI", list(poly.exterior.coords), closed=True)
        for ring in poly.interiors:
            W.poly("PERETI", list(ring.coords), closed=True)
    # windows and doors
    for g in gs:
        o = g.o
        if o.kind in ("window", "slide"):
            for f in (g.lo, g.hi):                       # the wall faces across the opening
                W.line("FERESTRE", (g.a, f) if g.horizontal else (f, g.a), (g.b, f) if g.horizontal else (f, g.b))
            m = (g.lo + g.hi) / 2
            for dm in (-0.04, 0.04):
                W.line("FERESTRE", (g.a, m + dm) if g.horizontal else (m + dm, g.a),
                       (g.b, m + dm) if g.horizontal else (m + dm, g.b))
        elif o.kind == "door":
            hinge, end, other = door_leaf(v, g)
            W.line("USI", hinge, end)
            W.arc_quarter("USI", hinge, end, other)
        if g.code:
            m = (g.a + g.b) / 2
            if g.exterior:
                n = {"N": -1, "S": 1, "W": -1, "E": 1}[g.side]
                p = (m, g.outer + n * 0.42) if g.horizontal else (g.outer + n * 0.42, m)
                rot = 0.0 if g.horizontal else 90.0
            else:
                away = {"S": -1, "N": 1, "E": -1, "W": 1}.get(o.swing, 1)
                mid = (g.lo + g.hi) / 2
                p = (m, mid + away * 0.27) if g.horizontal else (mid + away * 0.27, m)
                rot = 0.0 if g.horizontal else 90.0
            size = f"{round(g.width * 100)}/{round(g.height * 100)}" + (f" p{round(o.sill * 100)}" if g.code.startswith("F") else "")
            W.text("TAMPLARIE", p, 0.14, f"{g.code} {size}", rot)
    # rooms: name, area, floor level
    hd = d.get("heights", {})
    z = 0.0 if ground else hd.get("ground_clear", 2.65) + hd.get("slab", 0.3)
    lvl = "±0,00" if abs(z) < 1e-6 else f"+{num(z, 2, lang)}"
    for r in v.rooms_on(level):
        if r.type == "stairs" or (r.label is not None and not r.label.strip()):
            continue
        q = max(r.rects, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
        cx, cy = ((q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
        W.text("CAMERE", (cx, cy - 0.22), 0.22, r.name(lang))
        W.text("CAMERE", (cx, cy + 0.08), 0.16, f"{num(v.room_floor(r).area, 1, lang)} m2")
        W.text("NIVELURI", (cx, cy + 0.32), 0.13, lvl)
    # porch, terrace, steps, railings
    if ground:
        for key in ("porch", "terrace", "recessed_porch"):
            g_ = d.get(key)
            if not g_:
                continue
            W.rect("PRISPA", g_["rect"])
            x0, y0, x1, y1 = g_["rect"]
            W.text("PRISPA", ((x0 + x1) / 2, (y0 + y1) / 2), 0.2,
                   f"{t(g_.get('label', 'porch' if key == 'recessed_porch' else key), lang)} "
                   f"{num((x1 - x0) * (y1 - y0), 1, lang)} m2")
            for px, py in g_.get("posts", []):
                W.rect("PRISPA", (px - 0.09, py - 0.09, px + 0.09, py + 0.09))
        for ln in v.railings():
            W.poly("PRISPA", list(ln.coords))
        ts = v.terrace_steps()
        if ts:
            (sx0, sy0, sx1, sy1), n = ts
            W.rect("PRISPA", (sx0, sy0, sx1, sy1))
            for i in range(1, n - 1):
                W.line("PRISPA", (sx0, sy0 + i * 0.30), (sx1, sy0 + i * 0.30))
        for o, rect, n in v.door_steps():
            W.rect("PRISPA", rect)
    # eaves, hatch, chimney, furniture
    W.poly("STREASINA", list(v.roof_outline().exterior.coords), closed=True)
    h = d.get("attic_hatch")
    if h and h.get("level", "ground") == level:
        W.rect("TRAPA", h["rect"])
        x0, y0, x1, y1 = h["rect"]
        W.line("TRAPA", (x0, y0), (x1, y1))
        W.line("TRAPA", (x0, y1), (x1, y0))
    ch = d.get("chimney")
    if ch and ground:
        W.rect("COS", ch["rect"])
    for f in d.get("furniture", []):
        if f.get("level", "ground") == level and f["type"] != "rug":
            W.rect("MOBILIER", f["rect"])
    # dimension chains, as on the dimensioned plan
    ex0, ey0, ex1, ey1 = RD.extents(v, level)
    for side, rows in PM.facade_chains(v, level, gs).items():
        for k, pos in enumerate(rows):
            dd = RD.ROW0 + k * RD.ROW_STEP
            at = {"N": ey0 - dd, "S": ey1 + dd, "W": ex0 - dd, "E": ex1 + dd}[side]
            _chain(W, "COTE", "x" if side in ("N", "S") else "y", at, pos)
    for axis, at, pos in PM.interior_chains(v, level):
        _chain(W, "COTE_INT", axis, at, pos)
    # axes: lines through the drawing, a circle and its name at both ends
    from .render_plan import axes
    xs, ys = axes(v)
    mg = RD.margin()
    top, bot, left, right = ey0 - mg - 0.4, ey1 + mg + 0.4, ex0 - mg - 0.4, ex1 + mg + 0.4
    for i, x in enumerate(xs):
        W.line("AXE", (x, top + 0.25), (x, bot - 0.25))
        for yy in (top, bot):
            W.circle("AXE", (x, yy), 0.25)
            W.text("AXE", (x, yy), 0.22, str(i + 1))
    for i, y in enumerate(ys):
        W.line("AXE", (left + 0.25, y), (right - 0.25, y))
        for xx in (left, right):
            W.circle("AXE", (xx, y), 0.25)
            W.text("AXE", (xx, y), 0.22, chr(ord("A") + i))
    # the ground outside the entrance
    door = v.entrance(level) if ground else None
    if door is not None and hd.get("plinth"):
        g = next((g for g in gs if g.o is door), None)
        if g is not None:
            m = (g.a + g.b) / 2
            n = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}[g.side]
            x, y = (m - 0.55, g.outer + n[1] * 1.2) if g.horizontal else (g.outer + n[0] * 1.2, m - 0.55)
            W.text("NIVELURI", (x, y), 0.14, f"CTS -{num(hd['plinth'], 2, lang)}")
    return W.dumps()


def _chain(W, layer, axis, at, pos):
    if len(pos) < 2:
        return
    if axis == "x":
        W.line(layer, (pos[0], at), (pos[-1], at))
    else:
        W.line(layer, (at, pos[0]), (at, pos[-1]))
    tk = 0.09
    for p in pos:
        if axis == "x":
            W.line(layer, (p - tk, at + tk), (p + tk, at - tk))
        else:
            W.line(layer, (at - tk, p + tk), (at + tk, p - tk))
    for p0, p1 in zip(pos, pos[1:]):
        if p1 - p0 < 0.005:
            continue
        m = (p0 + p1) / 2
        s = str(round((p1 - p0) * 100))
        if axis == "x":
            W.text(layer, (m, at - 0.12), 0.12, s)
        else:
            W.text(layer, (at - 0.12, m), 0.12, s, 90.0)
