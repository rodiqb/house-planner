"""Documentation geometry of a variant (the dimensioned plan, the DXF export and the joinery
schedule, for the variants to go through with the builder and the architect).

Metres, house coordinates (x towards the east side, y towards the back). Everything here is derived from the variant:
the walls with the openings cut out, every window and door with its code (F windows, U exterior doors, UI interior
doors; identical ones share a code), and the dimension chains — three rows outside each facade (openings, walls and
rooms, overall) and chains through the rooms."""
from dataclasses import dataclass, field

from shapely.geometry import Point, box
from shapely.ops import unary_union

INTERIOR_DOOR_HEAD = 2.10          # interior doors: frame opening height when the variant does not give one


@dataclass
class Gap:
    """One opening on the plan."""
    o: object                      # the variant's Opening
    level: str
    exterior: bool
    horizontal: bool               # the wall runs along x
    a: float                       # extent along the wall
    b: float
    lo: float                      # the wall's two faces across it (y for a horizontal wall, x for a vertical one)
    hi: float
    outer: float = None            # exterior opening: the outer face (one of lo / hi)
    side: str = ""                 # exterior opening: N S E W
    code: str = ""
    rooms: list = field(default_factory=list)

    @property
    def void(self):
        return (self.a, self.lo, self.b, self.hi) if self.horizontal else (self.lo, self.a, self.hi, self.b)

    @property
    def width(self):
        return self.o.width

    @property
    def height(self):
        if self.o.kind == "door" and not self.exterior:
            return INTERIOR_DOOR_HEAD if abs(self.o.head - 2.4) < 1e-6 else self.o.head
        return self.o.head - (self.o.sill if self.o.kind in ("window", "slide") else 0.0)


def gaps(v, level=None):
    """Every window, door and doorless opening of the variant (or of one level), with its wall faces."""
    from .render_plan import wall_span
    te = v.t_ext
    out = []
    for o in v.openings:
        if level is not None and o.level != level:
            continue
        w = o.width
        if o.side:
            a, b = o.at - w / 2, o.at + w / 2
            if o.side in ("N", "S"):
                y_out = o.inset if o.side == "N" else v.L - o.inset
                y_in = te + o.inset if o.side == "N" else v.L - te - o.inset
                out.append(Gap(o, o.level, True, True, a, b, min(y_out, y_in), max(y_out, y_in), y_out, o.side))
            else:
                x_out = o.inset if o.side == "W" else v.W - o.inset
                x_in = te + o.inset if o.side == "W" else v.W - te - o.inset
                out.append(Gap(o, o.level, True, False, a, b, min(x_out, x_in), max(x_out, x_in), x_out, o.side))
        elif o.center:
            x, y = o.center
            lo, hi = wall_span(v, o.level, x, y, o.axis)
            if lo is None or hi is None:
                continue
            if o.axis == "x":
                out.append(Gap(o, o.level, False, True, x - w / 2, x + w / 2, lo, hi))
            else:
                out.append(Gap(o, o.level, False, False, y - w / 2, y + w / 2, lo, hi))
    for g in out:
        g.rooms = rooms_at(v, g)
    assign_codes(out)
    return out


def rooms_at(v, g):
    """Names of the rooms (and the porch or terrace) the opening serves."""
    names = []
    probe = box(*g.void).buffer(0.08)
    for r in v.rooms:
        if r.level == g.level and r.poly.intersects(probe):
            names.append(r)
    if g.exterior and g.level == "ground":
        for key in ("porch", "terrace", "recessed_porch"):
            t_ = v.data.get(key)
            if t_ and box(*t_["rect"]).intersects(probe):
                names.append(key)
    return names


def _kind(g):
    o = g.o
    if o.kind == "opening":
        return None                                  # a doorless opening: no joinery
    if g.exterior:
        return "F" if o.kind in ("window", "slide") else "U"
    return "UI"


def assign_codes(gs):
    """Codes F1.., U1.., UI1..: identical openings share a code; the larger first, the entrance door is U1."""
    groups = {}
    for g in gs:
        k = _kind(g)
        if k is None:
            continue
        o = g.o
        key = (k, round(g.width, 2), round(g.height, 2), round(o.sill, 2) if k == "F" else 0, o.kind, bool(o.fixed),
               bool(o.frosted), bool(o.glazed), bool(o.entrance), bool(o.low))
        groups.setdefault(key, []).append(g)
    for k in ("F", "U", "UI"):
        keys = [key for key in groups if key[0] == k]
        keys.sort(key=lambda key: (not key[8], -key[1] * key[2], -key[1], key[3]))
        for i, key in enumerate(keys):
            for g in groups[key]:
                g.code = f"{k}{i + 1}"


def walls(v, level, gs):
    """The walls of a level as a (multi)polygon: the body minus the rooms minus the openings."""
    rooms = unary_union([r.poly for r in v.rooms_on(level)])
    voids = unary_union([box(*g.void) for g in gs if g.level == level])
    return v.body().difference(rooms).difference(voids)


def facade_edges(v):
    """[(side, along_from, along_to, face)] — the straight pieces of the body outline and the side they face."""
    body = v.body().simplify(0.001)            # no vertex where two wings meet on a straight face
    pts = list(body.exterior.coords)
    out = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        if abs(ax - bx) < 1e-6 and abs(ay - by) > 1e-6:
            ym = (ay + by) / 2
            side = "W" if body.contains(Point(ax + 0.05, ym)) else "E"
            out.append((side, min(ay, by), max(ay, by), ax))
        elif abs(ay - by) < 1e-6 and abs(ax - bx) > 1e-6:
            xm = (ax + bx) / 2
            side = "N" if body.contains(Point(xm, ay + 0.05)) else "S"
            out.append((side, min(ax, bx), max(ax, bx), ay))
    return out


def _uniq(vals, tol=0.005):
    out = []
    for z in sorted(vals):
        if not out or z - out[-1] > tol:
            out.append(z)
    return out


def facade_chains(v, level, gs):
    """{side: [row_openings, row_walls, row_total]} — each row a sorted list of positions along the facade."""
    te = v.t_ext
    rooms = v.rooms_on(level)
    out = {}
    for side in "NESW":
        edges = [e for e in facade_edges(v) if e[0] == side]
        if not edges:
            continue
        ends = [z for e in edges for z in (e[1], e[2])]
        row1 = list(ends)
        for g in gs:
            if g.exterior and g.side == side and g.level == level and any(
                    abs(g.outer - e[3]) < 0.02 and e[1] - 1e-6 <= g.a and g.b <= e[2] + 1e-6 for e in edges):
                row1 += [g.a, g.b]
        row2 = list(ends)
        for _, lo, hi, face in edges:
            inner = face + (te + 0.25 if side in ("N", "W") else -(te + 0.25))
            for r in rooms:
                for x0, y0, x1, y1 in r.rects:
                    if side in ("N", "S") and y0 - 1e-6 <= inner <= y1 + 1e-6:
                        row2 += [z for z in (x0, x1) if lo - 1e-6 <= z <= hi + 1e-6]
                    if side in ("E", "W") and x0 - 1e-6 <= inner <= x1 + 1e-6:
                        row2 += [z for z in (y0, y1) if lo - 1e-6 <= z <= hi + 1e-6]
        out[side] = [_uniq(row1), _uniq(row2), [min(ends), max(ends)]]
    return out


def _clusters(vals, tol):
    groups = []
    for z in sorted(vals):
        if groups and z - groups[-1][-1] <= tol:
            groups[-1].append(z)
        else:
            groups.append([z])
    return [sum(gr) / len(gr) for gr in groups]


def interior_chains(v, level, max_vertical=2):
    """[(axis, at, positions)] — chains through the rooms: horizontal ones (axis "x") at the middle of each row of
    rooms, a few vertical ones (axis "y") through the middle of the widest columns. Positions are the wall faces the
    line crosses, from one outer face to the other."""
    body = v.body()
    rooms = v.rooms_on(level)
    rects = [q for r in rooms if r.type != "stairs" for q in r.rects]
    out = []
    ys = _clusters([(q[1] + q[3]) / 2 for q in rects], 0.5)
    for y in ys:
        line = body.intersection(box(-1e3, y - 1e-4, 1e3, y + 1e-4))
        if line.is_empty:
            continue
        bx0, _, bx1, _ = line.bounds
        pos = [bx0, bx1] + [z for q in rects if q[1] - 1e-6 <= y <= q[3] + 1e-6 for z in (q[0], q[2])]
        out.append(("x", y, _uniq(pos)))
    xs = _clusters([(q[0] + q[2]) / 2 for q in rects], 0.8)
    # the columns that cross the most rooms first
    scored = []
    for x in xs:
        line = body.intersection(box(x - 1e-4, -1e3, x + 1e-4, 1e3))
        if line.is_empty:
            continue
        _, by0, _, by1 = line.bounds
        pos = [by0, by1] + [z for q in rects if q[0] - 1e-6 <= x <= q[2] + 1e-6 for z in (q[1], q[3])]
        scored.append((len(pos), ("y", x, _uniq(pos))))
    scored.sort(key=lambda s: -s[0])
    chosen = []
    for _, ch in scored:
        if all(abs(ch[1] - c_[1]) > 1.5 for c_ in chosen):
            chosen.append(ch)
        if len(chosen) >= max_vertical:
            break
    return out + sorted(chosen, key=lambda c_: c_[1])


def schedule(v, gs, lang="ro"):
    """Joinery schedule rows, one per code: what it is, its size, how many, where."""
    from .i18n import pick, t
    L = lambda ro, en: pick(lang, ro, en)
    rows = {}
    for g in gs:
        if not g.code:
            continue
        row = rows.setdefault(g.code, {"code": g.code, "gaps": []})
        row["gaps"].append(g)
    out = []
    for code, row in sorted(rows.items(), key=lambda kv: ({"F": 0, "U": 1, "UI": 2}[kv[0].rstrip("0123456789")],
                                                          int(kv[0].lstrip("FUI")))):
        g = row["gaps"][0]
        o = g.o
        if code.startswith("F"):
            what = (L("Fereastră fixă", "Fixed window") if o.fixed else L("Fereastră", "Window")) + (L(", geam mat", ", frosted") if o.frosted else "")
            opening = L("fixă", "fixed") if o.fixed else L("oscilobatantă", "tilt and turn")
            if o.kind == "slide":
                what, opening = L("Ușă-fereastră glisantă", "Sliding glazed door"), L("glisantă", "sliding")
        elif code.startswith("UI"):
            what = (L("Ușă interioară", "Interior door") + (L(" glisantă", ", sliding") if o.kind == "slide" else "")
                    + (L(" (dulap)", " (cupboard)") if o.low else ""))
            opening = L("glisantă", "sliding") if o.kind == "slide" else L("batantă", "hinged")
        else:
            what = (L("Ușă de intrare", "Entrance door") if o.entrance else L("Ușă exterioară", "Exterior door")) + (L(", vitrată", ", glazed") if o.glazed else "")
            opening = L("spre exterior", "outwards") if o.swing == "out" else L("spre interior", "inwards")
        where = []
        for gg in row["gaps"]:
            names = []
            for r in gg.rooms:
                if isinstance(r, str):
                    names.append(t((v.data.get(r) or {}).get("label", "porch" if r == "recessed_porch" else r), lang))
                else:
                    names.append(r.name(lang))
            label = " → ".join(names) if not gg.exterior or len(names) > 1 else (names[0] if names else "")
            if gg.exterior and gg.side:
                label += f" ({t(f'schedule.{gg.side}', lang)})"
            where.append(label)
        out.append({"code": code, "what": what, "w": g.width, "h": g.height,
                    "sill": o.sill if code.startswith("F") else None, "opening": opening, "count": len(row["gaps"]),
                    "glazed": bool(o.glazed),
                    "where": where, "level": sorted({gg.level for gg in row["gaps"]})})
    return out
