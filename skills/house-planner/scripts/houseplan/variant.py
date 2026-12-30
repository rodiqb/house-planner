"""A house variant: body, rooms per level, openings, porch, terrace, stairs, chimney, roof.

House coordinates (metres): origin at the north-west corner of the body (outer face of the walls),
x towards the house's east side, y towards the back of the house. Rooms are interior rectangles
[x0, y0, x1, y1]; walls are the gaps between rooms plus the outer band of thickness walls.ext.
The format is documented in docs/variant_format.md.
"""
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

from .i18n import t, tr

HABITABLE = {"living", "bedroom"}


def valid_id(vid):
    """A variant's ID becomes part of file names, so only plain ones are accepted. Returns it, or stops with a message."""
    if not isinstance(vid, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", vid):
        raise SystemExit(f"Variant ID not accepted: {vid!r}. Use letters without accents, digits, - and _.")
    return vid


@dataclass
class Room:
    id: str
    type: str
    rect: tuple
    level: str
    n: int = None              # number shown after the name, e.g. Bedroom 2
    label: str = None          # free label overriding the type name
    storage_m2: float = 0.0    # part of the room used as storage (cupboards, shelves)
    persons: int = None        # bedrooms: how many people sleep here
    label_at: tuple = None     # where to put the label, if not at the centre
    label_small: bool = False  # name and area only, small (a room full of fittings, e.g. a small bathroom)
    extra: tuple = ()          # more rectangles of the same room (an L-shaped room), touching `rect`; no wall between

    def name(self, lang="en"):
        base = tr(self.label, lang) if self.label else t(f"room.{self.type}", lang)
        return f"{base} {self.n}" if self.n else base

    @property
    def w(self):
        return self.rect[2] - self.rect[0]

    @property
    def l(self):
        return self.rect[3] - self.rect[1]

    @property
    def rects(self):
        return [self.rect, *self.extra]

    @property
    def area(self):
        return self.poly.area

    @property
    def poly(self):
        if not self.extra:
            return box(*self.rect)
        return unary_union([box(*r) for r in self.rects]).buffer(1e-6, join_style=2).buffer(-1e-6, join_style=2)


@dataclass
class Opening:
    kind: str                  # window | door | slide
    level: str
    side: str = ""             # N S E W for openings in exterior walls
    at: float = 0.0            # centre along the side (x for N/S, y for E/W)
    center: tuple = None       # interior doors: centre point of the opening
    axis: str = ""             # interior doors: "x" if the wall runs along x
    width: float = 0.9
    sill: float = 0.0
    head: float = 2.4
    frosted: bool = False
    swing: str = ""            # doors: side the leaf opens towards (N S E W; "out" for an exterior door opening
                               # outwards, default inwards) — drawing only
    hinge: str = ""            # doors: hinge end ("lo" = smaller coordinate, "hi")
    note: str = ""
    low: bool = False          # low cupboard door (under a stair or a slope): not a walking route
    glazed: bool = False       # exterior door that is fully glazed
    fixed: bool = False        # fixed glazing (does not open)
    inset: float = 0.0         # set back from the body's outer face (e.g. a door at the back of a recessed porch)
    entrance: bool = False     # the main entrance (otherwise the first exterior door on the ground floor)


@dataclass
class Variant:
    data: dict
    path: Path = None
    rooms: list = field(default_factory=list)
    openings: list = field(default_factory=list)

    @classmethod
    def load(cls, path):
        path = Path(path)
        d = yaml.safe_load(path.read_text(encoding="utf-8"))
        valid_id(d.get("id"))
        if not set(d.get("levels") or ()) <= {"ground", "attic"}:
            raise SystemExit(f"{path.name}: levels can be ground and attic")
        v = cls(d, path)
        for level, items in (d.get("rooms") or {}).items():
            for r in items:
                v.rooms.append(Room(r["id"], r["type"], tuple(r["rect"]), level, r.get("n"), r.get("label"),
                                    r.get("storage_m2", 0.0), r.get("persons"),
                                    tuple(r["label_at"]) if r.get("label_at") else None, r.get("label_small", False),
                                    tuple(tuple(e) for e in r.get("extra") or ())))
        for o in d.get("openings") or []:
            v.openings.append(Opening(**{k: (tuple(val) if k == "center" else val) for k, val in o.items()}))
        return v

    # --- basic geometry
    @property
    def id(self):
        return self.data["id"]

    def text(self, key, lang="en"):
        """A text field that may be a plain string or a {lang: text} map."""
        val = self.data.get(key, "")
        if isinstance(val, dict):
            return val.get(lang) or val.get("en") or next(iter(val.values()), "")
        return val or ""

    @property
    def W(self):
        return self.data["body"]["w"]

    @property
    def L(self):
        return self.data["body"]["l"]

    @property
    def t_ext(self):
        return self.data["walls"]["ext"]

    @property
    def levels(self):
        return self.data["levels"]

    # --- body: one rectangle (w × l) or several wings (an L or a T) whose bounding box is w × l
    def has_wings(self):
        return bool(self.data["body"].get("wings"))

    def wings(self):
        """Rectangles [x0, y0, x1, y1] making up the body: `body.wings`, else the single w × l rectangle."""
        w = self.data["body"].get("wings")
        return [tuple(r) for r in w] if w else [(0.0, 0.0, self.W, self.L)]

    def body(self):
        if self.has_wings():
            return unary_union([box(*r) for r in self.wings()])
        return box(0, 0, self.W, self.L)

    def inner(self):
        t_ = self.t_ext
        if self.has_wings():
            return self.body().buffer(-t_, join_style=2)
        return box(t_, t_, self.W - t_, self.L - t_)

    def roof_rects(self):
        """Winged body: rectangles whose hipped roofs, taken together (the highest wins), give the roof: each wing, and
        for two touching wings the rectangle spanning their common width over both (so the ridge runs on and the
        inner corner gets a valley). `roof.ends: {S: {eave_z, eave_out}}` carries a rectangle ending at that face of
        the body further out, so the roof comes down over a terrace to an eave `eave_z` high, `eave_out` beyond the
        wall. Returns [(rect, overhang per side W/E/N/S)]."""
        ws = self.wings()
        rects = list(ws)
        for i, a in enumerate(ws):
            for b in ws[i + 1:]:
                for p_, q in ((a, b), (b, a)):
                    if abs(p_[3] - q[1]) < 1e-6 and min(p_[2], q[2]) - max(p_[0], q[0]) > 0.5:
                        rects.append((max(p_[0], q[0]), min(p_[1], q[1]), min(p_[2], q[2]), max(p_[3], q[3])))
                    if abs(p_[2] - q[0]) < 1e-6 and min(p_[3], q[3]) - max(p_[1], q[1]) > 0.5:
                        rects.append((min(p_[0], q[0]), max(p_[1], q[1]), max(p_[2], q[2]), min(p_[3], q[3])))
        r = self.roof()
        hd = self.data.get("heights", {})
        wall_top = hd.get("ground_clear", 2.65) + hd.get("slab", 0.3) + (r.get("knee", 0) or 0)
        tp = math.tan(math.radians(r.get("pitch", 40)))
        face = {"W": 0.0, "N": 0.0, "E": self.W, "S": self.L}
        out = []
        for x0, y0, x1, y1 in rects:
            ov = {s_: self.eaves(s_) for s_ in "WENS"}
            for side, spec in (r.get("ends") or {}).items():
                edge = {"W": x0, "E": x1, "N": y0, "S": y1}[side]
                if abs(edge - face[side]) > 1e-6:
                    continue
                ov[side] = (wall_top - spec["eave_z"]) / tp          # overhang that brings the eave down to eave_z
                ext = spec["eave_out"] - ov[side]                       # the rest: the rectangle itself goes further
                x0, y0, x1, y1 = (x0 - ext if side == "W" else x0, y0 - ext if side == "N" else y0,
                                  x1 + ext if side == "E" else x1, y1 + ext if side == "S" else y1)
            out.append(((x0, y0, x1, y1), ov))
        return out

    def hip_depth(self, x, y, eaves=False):
        """Winged body: how far (x, y) lies inside the hipped roof, measured to the nearest wall face (negative under
        the eaves, with eaves=True): the roof's height above the wall plate is this × tan(pitch). None outside."""
        best = None
        for (x0, y0, x1, y1), ov in self.roof_rects():
            g = ov if eaves else {s_: 0.0 for s_ in "WENS"}
            if x0 - g["W"] - 1e-9 <= x <= x1 + g["E"] + 1e-9 and y0 - g["N"] - 1e-9 <= y <= y1 + g["S"] + 1e-9:
                d = min(x - x0, x1 - x, y - y0, y1 - y)
                best = d if best is None else max(best, d)
        return best

    def rooms_on(self, level):
        return [r for r in self.rooms if r.level == level]

    def porch(self):
        p = self.data.get("porch")
        return box(*p["rect"]) if p else None

    def entrance(self, level="ground"):
        """The main entrance door: the one marked `entrance: true`, else the first exterior door on the level."""
        doors = [o for o in self.openings if o.kind == "door" and o.side and o.level == level]
        return next((o for o in doors if o.entrance), doors[0] if doors else None)

    def door_steps(self):
        """Steps outside exterior ground-floor doors that open straight onto the ground (no porch, terrace or recessed
        porch in front): one 0.15 m riser per 0.15 m of plinth, 0.30 m treads, 0.10 m wider than the door each side.
        Returns [(opening, rect in house coordinates, risers)]. Porch and terrace steps are not modelled."""
        n = round(self.data.get("heights", {}).get("plinth", 0.3) / 0.15)
        if n <= 0:
            return []
        dep, e = n * 0.30, 0.05
        cover = [g for g in (self.porch(), self.terrace(), self.recessed_porch()) if g is not None]
        out = []
        for o in self.openings:
            if o.kind != "door" or not o.side or o.level != "ground":
                continue
            f = {"N": o.inset, "S": self.L - o.inset, "W": o.inset, "E": self.W - o.inset}[o.side]   # wall face
            pt = Point({"N": (o.at, f - e), "S": (o.at, f + e), "W": (f - e, o.at), "E": (f + e, o.at)}[o.side])
            if any(g.contains(pt) for g in cover):
                continue
            a, b = o.at - o.width / 2 - 0.1, o.at + o.width / 2 + 0.1
            rect = {"N": (a, f - dep, b, f), "S": (a, f, b, f + dep), "W": (f - dep, a, f, b),
                    "E": (f, a, f + dep, b)}[o.side]
            out.append((o, rect, n))
        return out

    def access_outline(self):
        """What a vehicle must keep clear of: walls, porch and terrace posts, and the door steps."""
        ts = self.terrace_steps()
        parts = ([self.clearance_outline()] + [box(*r_) for _, r_, _ in self.door_steps()]
                 + ([box(*ts[0])] if ts else []))
        u = unary_union(parts)
        return u if u.geom_type == "Polygon" else u.convex_hull

    def recessed_porch(self):
        """A porch cut into the body (under the house, open on one side): `recessed_porch: {rect, side, floor_z}`.
        It lies inside the body box, so it changes neither the footprint nor the roof."""
        p = self.data.get("recessed_porch")
        return box(*p["rect"]) if p else None

    def terrace_steps(self):
        """Steps down from a raised terrace through its `entrance_gap: [x0, x1]` on the side away from the house:
        one 0.15 m riser per 0.15 m of plinth, 0.30 m treads (the terrace edge is the top one). Returns (rect, risers)
        or None."""
        tr_ = self.data.get("terrace") or {}
        gap = tr_.get("entrance_gap")
        n = round(self.data.get("heights", {}).get("plinth", 0.3) / 0.15)
        if not gap or n <= 0:
            return None
        y1 = tr_["rect"][3]
        return ((gap[0], y1, gap[1], y1 + (n - 1) * 0.30), n) if n > 1 else None

    def railings(self):
        """Timber railings ("gărduleț") as lines in house coordinates: along the open sides of the porch and of a
        terrace with `railing: true` (not along the house, not across their `entrance_gap: [x0, x1]`), and along the
        open side of a recessed porch with `railing: true` (its gap runs along that side)."""
        out = []
        body = self.body().buffer(0.05)
        for key, g in (("porch", self.porch()), ("terrace", self.terrace())):
            d = self.data.get(key) or {}
            if g is None or (key == "terrace" and not d.get("railing")):
                continue
            line = g.boundary.difference(body)
            gap = d.get("entrance_gap")
            if gap:
                line = line.difference(box(gap[0], -1e3, gap[1], 1e3))
            for l_ in getattr(line, "geoms", [line]):          # one straight piece per side
                cs = list(l_.coords)
                out += [LineString([a, b]) for a, b in zip(cs, cs[1:]) if Point(a).distance(Point(b)) > 0.05]
        rp = self.data.get("recessed_porch")
        if rp and rp.get("railing"):
            gx0, gy0, gx1, gy1 = rp["rect"]
            side = rp.get("side", "W")
            lo, hi = (gy0, gy1) if side in ("W", "E") else (gx0, gx1)
            e = {"W": gx0, "E": gx1, "N": gy0, "S": gy1}[side]
            gap = rp.get("entrance_gap")
            for s0, s1 in ([(lo, gap[0]), (gap[1], hi)] if gap else [(lo, hi)]):
                if s1 - s0 > 0.05:
                    out.append(LineString([(e, s0), (e, s1)] if side in ("W", "E") else [(s0, e), (s1, e)]))
        return out

    def terrace(self):
        """Terrace floor; `cut_corner: {corner: SW|SE|NW|NE, dx, dy}` leaves a corner out (e.g. to keep a driveway)."""
        tr = self.data.get("terrace")
        if not tr:
            return None
        g = box(*tr["rect"])
        cut = tr.get("cut_corner")
        if cut:
            x0, y0, x1, y1 = tr["rect"]
            dx, dy = cut["dx"], cut["dy"]
            cx0, cx1 = (x0, x0 + dx) if "W" in cut["corner"] else (x1 - dx, x1)
            cy0, cy1 = (y1 - dy, y1) if "S" in cut["corner"] else (y0, y0 + dy)
            g = g.difference(box(cx0, cy0, cx1, cy1))
        return g

    def translucent_strip(self, key):
        """Translucent part of a porch/terrace roof, along the house wall (`translucent_strip_m`), or None."""
        g = self.data.get(key) or {}
        s_ = g.get("translucent_strip_m")
        if not s_:
            return None
        x0, y0, x1, y1 = g["rect"]
        e = 1e-6
        if abs(y0 - self.L) < e:
            return box(x0, y0, x1, y0 + s_)
        if abs(y1) < e:
            return box(x0, y1 - s_, x1, y1)
        if abs(x1) < e:
            return box(x1 - s_, y0, x1, y1)
        return box(x0, y0, x0 + s_, y1)

    def footprint(self):
        """Everything built at ground level: body + porch + covered terrace (counts towards POT)."""
        parts = [self.body()] + [g for g in (self.porch(), self.terrace()) if g is not None]
        return unary_union(parts)

    def clearance_outline(self):
        """What must keep the distances to the boundaries: walls and porch/terrace posts."""
        fp = self.footprint()
        return fp if fp.geom_type == "Polygon" else fp.convex_hull

    # --- attic
    def roof(self):
        return self.data.get("roof") or {}

    def eaves(self, side):
        """Eave overhang beyond the wall's outer face on side W, E, N or S (horizontal, gutter not included).
        `roof.eaves` is the default; `roof.eaves_by_side: {E: 0.5}` overrides single sides (e.g. near a boundary).
        With the same pitch everywhere, a shorter overhang ends higher: the eave height differs per side."""
        r = self.roof()
        return (r.get("eaves_by_side") or {}).get(side, r.get("eaves", 0.8))

    def lowest_eave(self):
        """Height of the lowest eave of the main roof above the ground floor (side eaves and porch-hip ends)."""
        r = self.roof()
        hd = self.data.get("heights", {})
        wall_top = hd.get("ground_clear", 2.65) + hd.get("slab", 0.3) + (r.get("knee", 0) or 0)
        tp = math.tan(math.radians(r.get("pitch", 40)))
        zs = [wall_top - self.eaves(s_) * tp for s_ in "WE"]
        zs += [r[f"{e}_eave_z"] for e in ("north", "south") if r.get(e) == "porch_hip"]
        return min(zs)

    def roof_reach(self, side):
        """How far the main roof's edge lies beyond the body's outer face on a side (a porch_hip end reaches
        `<end>_eave_out`)."""
        r = self.roof()
        end = {"N": "north", "S": "south"}.get(side)
        if end and r.get(end) == "porch_hip":
            return r[f"{end}_eave_out"]
        return self.eaves(side)

    def porch_roof(self):
        """A porch roof that breaks to a gentler pitch below the main eave (`porch.roof: break`), 0.3 m beyond the
        porch on its open sides; None otherwise."""
        p = self.data.get("porch")
        if not p or p.get("roof") != "break":
            return None
        x0, y0, x1, y1 = p["rect"]
        o = p.get("roof_overhang", 0.3)
        if p.get("roof_full_width"):         # the break runs along the whole facade, between the side eaves
            x0, x1 = -self.eaves("W") + o, self.W + self.eaves("E") - o
        return box(x0 - o, y0 - o, x1 + o, y1)

    def roof_outline(self, gutter=0.0, porch_roof=True):
        """Edge of the main roof in plan (a rectangle around the body and the porch / terrace under the main roof),
        each side with its own overhang; `gutter` adds the gutter's projection beyond the eaves. A winged body gives
        the union of its roof rectangles with their overhangs (plus a porch roof that breaks to a gentler pitch)."""
        if self.has_wings():
            parts = [box(x0 - ov["W"] - gutter, y0 - ov["N"] - gutter, x1 + ov["E"] + gutter, y1 + ov["S"] + gutter)
                     for (x0, y0, x1, y1), ov in self.roof_rects()]
            pr = self.porch_roof() if porch_roof else None
            if pr is not None:
                parts.append(pr.buffer(gutter, join_style=2))
            u = unary_union(parts)
            return u if u.geom_type == "Polygon" else u.convex_hull
        parts = [self.body()] + [box(*self.data[k]["rect"]) for k in ("porch", "terrace")
                                 if self.data.get(k) and self.data[k].get("roof") == "main"]
        x0, y0, x1, y1 = unary_union(parts).bounds
        e = {s: self.roof_reach(s) + gutter for s in "WENS"}
        # a porch_hip reach counts from the body's wall; the other sides from the outermost part
        n = -e["N"] if self.roof().get("north") == "porch_hip" else y0 - e["N"]
        s = self.L + e["S"] if self.roof().get("south") == "porch_hip" else y1 + e["S"]
        return box(x0 - e["W"], min(n, y0), x1 + e["E"], max(s, y1))

    def attic_height_at(self, x):
        """Clear attic height at position x across the width, ridge running along the length."""
        r = self.roof()
        knee = r.get("knee", 1.0)
        pitch = math.radians(r.get("pitch", 40))
        d = min(x - self.t_ext, self.W - self.t_ext - x)  # distance from the inner face of a side wall
        h = knee + max(d, 0) * math.tan(pitch)
        return min(h, r.get("ceiling", 2.6))

    def end_height(self, end, dy):
        """Height above the attic floor at distance dy from the inner face of the north / south end wall.
        gable: unlimited; half_hip: from `<end>_wall`; hip: from the knee wall; porch_hip: the hip comes down over a
        porch to an eave `<end>_eave_z` (above the ground floor) that lies `<end>_eave_out` beyond the wall's outer face."""
        r = self.roof()
        tp = math.tan(math.radians(r.get("pitch", 40)))
        knee = r.get("knee", 1.0)
        kind = r.get(end, "gable")
        if kind == "half_hip":
            return r.get(f"{end}_wall", knee) + dy * tp
        if kind == "hip":
            return knee + dy * tp
        if kind == "porch_hip":
            hd = self.data.get("heights", {})
            floor2 = hd.get("ground_clear", 2.65) + hd.get("slab", 0.3)
            return r[f"{end}_eave_z"] + (r[f"{end}_eave_out"] + self.t_ext + dy) * tp - floor2
        return float("inf")

    def roof_height_xy(self, x, y, capped=True):
        """Height of the roof underside above the attic floor at (x, y), including hipped / half-hipped ends.
        capped=False ignores the flat attic ceiling (gives the roof space above it)."""
        r = self.roof()
        knee = r.get("knee", 1.0)
        pitch = math.radians(r.get("pitch", 40))
        te = self.t_ext
        if self.has_wings():
            d = self.hip_depth(x, y)
            h = knee + max((d if d is not None else 0.0) - te, 0) * math.tan(pitch)
            return min(h, r.get("ceiling", 2.6)) if capped else h
        d = min(x - te, self.W - te - x)
        h = knee + max(d, 0) * math.tan(pitch)
        for end, dy in (("north", y - te), ("south", self.L - te - y)):
            h = min(h, self.end_height(end, max(dy, 0)))
        return min(h, r.get("ceiling", 2.6)) if capped else h

    def attic_strip(self, min_h):
        """Strip across the width where the attic is at least min_h high: (x0, x1)."""
        r = self.roof()
        knee = r.get("knee", 1.0)
        pitch = math.radians(r.get("pitch", 40))
        if knee >= min_h:
            return (self.t_ext, self.W - self.t_ext)
        d = (min_h - knee) / math.tan(pitch)
        return (self.t_ext + d, self.W - self.t_ext - d)

    # --- stairs: each stair has parts (flights and landings) on its level and void rects on the level above
    def stairs(self):
        out = []
        for st in self.data.get("stairs", []):
            s = dict(st)
            if "parts" not in s:  # older single-flight format
                s["parts"] = [{"kind": "flight", "rect": st["rect"], "dir": st["dir"], "treads": st.get("treads", 15)}]
                s["void_rects"] = [st.get("void_rect", st["rect"])]
            s.setdefault("void_rects", [p["rect"] for p in s["parts"]])
            out.append(s)
        return out

    def stair_cutouts(self, level):
        """Stair flights/landings (on their level) and stair voids (on the level above): not usable floor.
        Parts marked `above` (high enough to use the floor underneath, e.g. a bathroom) are not cut out."""
        polys = []
        for st in self.stairs():
            if st["level"] == level:
                polys += [box(*p["rect"]) for p in st["parts"] if not p.get("above")]
            if st.get("void_on") == level:
                polys += [box(*r) for r in st["void_rects"]]
        return unary_union(polys) if polys else None

    def stair_walk(self, st):
        """Points along the walking line: (x, y, height above the lower floor, part index).
        A flight of n treads has n+1 risers; total risers = sum over flights."""
        flights = [p for p in st["parts"] if p["kind"] == "flight"]
        risers = sum(p["treads"] + 1 for p in flights)
        ftf = st.get("floor_to_floor", self.data.get("heights", {}).get("ground_clear", 2.65) + self.data.get("heights", {}).get("slab", 0.3))
        h = ftf / risers
        pts, z = [], 0.0
        for i, p in enumerate(st["parts"]):
            x0, y0, x1, y1 = p["rect"]
            if p["kind"] == "landing":
                z += 0  # the step up onto the landing was counted with the previous flight
                pts.append(((x0 + x1) / 2, (y0 + y1) / 2, z, i))
                continue
            n = p["treads"]
            for k in range(n):
                f = (k + 0.5) / n
                if p["dir"] == "S":
                    x, y = (x0 + x1) / 2, y0 + f * (y1 - y0)
                elif p["dir"] == "N":
                    x, y = (x0 + x1) / 2, y1 - f * (y1 - y0)
                elif p["dir"] == "E":
                    x, y = x0 + f * (x1 - x0), (y0 + y1) / 2
                else:
                    x, y = x1 - f * (x1 - x0), (y0 + y1) / 2
                pts.append((x, y, z + (k + 1) * h, i))
            z += (n + 1) * h
        return pts, h, ftf, risers

    def room_floor(self, room):
        """Room polygon minus stair flights / voids."""
        cut = self.stair_cutouts(room.level)
        return room.poly.difference(cut) if cut is not None else room.poly

    def usable_area(self, room, min_h=1.8):
        """Usable area of a room: on the ground floor its floor area, in the attic the part ≥ min_h high."""
        floor = self.room_floor(room)
        return floor.area if room.level == "ground" else self.attic_area(floor, min_h)

    def attic_area(self, room_or_poly, min_h=1.8):
        """Area of an attic room (or polygon) where the height is at least min_h; accounts for hipped ends."""
        poly = room_or_poly.poly if isinstance(room_or_poly, Room) else room_or_poly
        x0, x1 = self.attic_strip(min_h)
        poly = poly.intersection(box(x0, -1, x1, self.L + 1))
        return poly.area - self._hip_loss(poly, min_h)

    def _hip_loss(self, poly, min_h):
        """At a clipped (half-hip) end the height also drops towards the end wall. Approximate the lost area."""
        r = self.roof()
        loss = 0.0
        pitch = math.radians(r.get("pitch", 40))
        knee = r.get("knee", 1.0)
        t_ = self.t_ext
        for end in ("north", "south"):
            h0 = self.end_height(end, 0.0)
            if h0 >= min_h:
                continue
            d = (min_h - h0) / math.tan(pitch)
            band = box(-1, t_, self.W + 1, t_ + d) if end == "north" else box(-1, self.L - t_ - d, self.W + 1, self.L - t_)
            loss += poly.intersection(band).area
        return loss

    def volume_attic(self, room):
        """Approximate volume of an attic room (m³), integrating the height across the width."""
        n = 40
        x0, x1 = room.rect[0], room.rect[2]
        dx = (x1 - x0) / n
        s = sum(self.attic_height_at(x0 + (i + 0.5) * dx) for i in range(n)) * dx
        return s * room.l
