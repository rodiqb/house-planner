"""The dimensioned plan ("plan cotat", a separate drawing — the usual plan stays
uncluttered): three rows of dimensions outside each facade (openings, walls and rooms, overall), chains through the
rooms, every window and door tagged with its code and size, floor levels. Dimensions in centimetres, levels in metres,
as on Romanian architectural plans. Drawn over the plan of render_plan.render_level(mode="dims")."""
from shapely.geometry import box
from shapely.ops import unary_union

from . import plan_model as PM
from .i18n import num

ROW0, ROW_STEP = 0.45, 0.5          # first row this far out from everything drawn, then one row every ROW_STEP
EXT_COL, INT_COL, TAG_COL = "#1f2a33", "#2f5f8a", "#7a2d6b"


def extents(v, level):
    """Bounds of everything drawn around the body on this level: eaves, porch, terrace, steps."""
    parts = [v.roof_outline(), v.body()]
    t_ = v.data.get("terrace")
    if t_ and t_.get("roof") != "main":
        tx0, ty0, tx1, ty1 = t_["rect"]
        parts.append(box(tx0 - 0.3, ty0, tx1 + 0.3, ty1 + 0.3))
    if level == "ground":
        for g in (v.porch(), v.terrace()):
            if g is not None:
                parts.append(g)
        ts = v.terrace_steps()
        if ts:
            parts.append(box(*ts[0]))
        for _, rect, _ in v.door_steps():
            parts.append(box(*rect))
    return unary_union(parts).bounds


def margin():
    """How far the canvas has to reach beyond the extents: three rows and their text."""
    return ROW0 + 2 * ROW_STEP + 0.55


def _cm(m):
    return f"{round(m * 100):d}"


def _chain(c, axis, at, pos, out, col, size, ticks=True, ext_from=None):
    """A dimension chain: along x at y = at (axis "x") or along y at x = at (axis "y"); the figures on the `out`
    side (−1 / +1); ext_from(p) gives the facade point for a thin extension line, if any."""
    if len(pos) < 2:
        return
    sw = 0.8
    if axis == "x":
        c.line((pos[0], at), (pos[-1], at), stroke=col, sw=sw)
    else:
        c.line((at, pos[0]), (at, pos[-1]), stroke=col, sw=sw)
    tk = 0.09
    for p in pos:
        if ext_from is not None:
            f = ext_from(p)
            if f is not None:
                a, b = ((p, f), (p, at)) if axis == "x" else ((f, p), (at, p))
                c.line(a, b, stroke="#cfd4d8", sw=0.4)
        if ticks:
            a, b = ((p - tk, at + tk), (p + tk, at - tk)) if axis == "x" else ((at - tk, p + tk), (at + tk, p - tk))
            c.line(a, b, stroke=col, sw=1.2)
    S = c.X(1) - c.X(0)
    stagger = False
    for p0, p1 in zip(pos, pos[1:]):
        if p1 - p0 < 0.005:
            continue
        s = _cm(p1 - p0)
        room_px = (p1 - p0) * S
        fits = len(s) * size * 0.58 + 4 <= room_px
        off = 0.13 if fits else (0.13 if not stagger else 0.32)
        stagger = (not stagger) if not fits else False
        m = (p0 + p1) / 2
        if axis == "x":
            c.text(m, at + out * off, s, size=size, fill=col)
        else:
            c.text(at + out * off, m, s, size=size, fill=col, rot=-90)


def _face_at(edges, side, p):
    for s, lo, hi, face in edges:
        if s == side and lo - 1e-6 <= p <= hi + 1e-6:
            return face
    return None


def decorate(c, v, level, lang, gs):
    """Chains, opening tags and levels over a plan drawn in "dims" mode."""
    ex0, ey0, ex1, ey1 = extents(v, level)
    edges = PM.facade_edges(v)
    chains = PM.facade_chains(v, level, gs)
    for side, rows in chains.items():
        for k, pos in enumerate(rows):
            d = ROW0 + k * ROW_STEP
            col = EXT_COL
            ext = (lambda p, s=side: _face_at(edges, s, p)) if k == 0 else None
            if side == "N":
                _chain(c, "x", ey0 - d, pos, -1, col, 10, ext_from=ext)
            elif side == "S":
                _chain(c, "x", ey1 + d, pos, -1, col, 10, ext_from=ext)
            elif side == "W":
                _chain(c, "y", ex0 - d, pos, -1, col, 10, ext_from=ext)
            else:
                _chain(c, "y", ex1 + d, pos, -1, col, 10, ext_from=ext)
    for axis, at, pos in PM.interior_chains(v, level):
        _chain(c, "x" if axis == "x" else "y", at, pos, -1, INT_COL, 9)
    for g in gs:
        if g.level == level and g.code:
            tag(c, v, g, lang)
    # the ground outside the entrance
    hd = v.data.get("heights", {})
    door = v.entrance(level) if level == "ground" else None
    if door is not None and hd.get("plinth"):
        g = next((g for g in gs if g.o is door), None)
        if g is not None:
            m = (g.a + g.b) / 2
            outn = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}[g.side]
            x, y = (m - 0.55, g.outer + outn[1] * 1.2) if g.horizontal else (g.outer + outn[0] * 1.2, m - 0.55)
            level_mark(c, x, y, f"CTS −{num(hd['plinth'], 2, lang)}")


def tag(c, v, g, lang):
    """Code and size of an opening: outside the facade for exterior ones, on the side the leaf does not open to
    for interior doors. Width/height in cm; p = sill height (windows)."""
    o = g.o
    m = (g.a + g.b) / 2
    size = f"{_cm(g.width)}/{_cm(g.height)}" + (f" p{_cm(o.sill)}" if g.code.startswith("F") else "")
    if g.exterior:
        n = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}[g.side]
        d = 0.42
        x, y = (m, g.outer + n[1] * d) if g.horizontal else (g.outer + n[0] * d, m)
        if g.horizontal:
            c.text(x, y - 0.09, g.code, size=10, weight="bold", fill=TAG_COL)
            c.text(x, y + 0.11, size, size=8, fill=TAG_COL)
        else:                                       # code next to the wall, size further out, both turned
            c.text(x - n[0] * 0.08, y, g.code, size=10, weight="bold", fill=TAG_COL, rot=-90)
            c.text(x + n[0] * 0.13, y, size, size=8, fill=TAG_COL, rot=-90)
    else:
        mid = (g.lo + g.hi) / 2
        away = {"S": -1, "N": 1, "E": -1, "W": 1}.get(o.swing, 1)        # the side the leaf does not sweep
        if g.horizontal:
            c.text(m, mid + away * 0.27, f"{g.code} {size}", size=8, fill=TAG_COL)
        else:
            c.text(mid + away * 0.27, m, f"{g.code} {size}", size=8, fill=TAG_COL, rot=-90)


def level_mark(c, x, y, text):
    X, Y = c.X(x), c.Y(y)
    c.raw(f'<path d="M {X - 5:.1f} {Y - 8:.1f} L {X + 5:.1f} {Y - 8:.1f} L {X:.1f} {Y:.1f} Z" fill="none" '
          f'stroke="{EXT_COL}" stroke-width="1"/>')
    c.raw(f'<line x1="{X:.1f}" y1="{Y - 8:.1f}" x2="{X + 34:.1f}" y2="{Y - 8:.1f}" stroke="{EXT_COL}" stroke-width="0.8"/>')
    c.raw(f'<text x="{X + 7:.1f}" y="{Y - 11:.1f}" font-size="9" fill="{EXT_COL}">{text}</text>')


def label_obstacles(v, level, gs):
    """For the room labels of the dimensioned plan: the interior chains and the tags of the interior doors."""
    out = []
    for axis, at, _ in PM.interior_chains(v, level):
        out.append((-1e3, at - 0.32, 1e3, at + 0.08) if axis == "x" else (at - 0.32, -1e3, at + 0.08, 1e3))
    for g in gs:
        if g.level == level and not g.exterior and g.code:
            x0, y0, x1, y1 = g.void
            out.append((x0 - 0.45, y0 - 0.45, x1 + 0.45, y1 + 0.45))
    return out
