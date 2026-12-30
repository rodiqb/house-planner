"""The plot: outline, sides (street, rear, west, east), clearances and placing a house on it.

Conventions
- Site coordinates are metres: x east, y north (as in site.yaml).
- House coordinates: origin at the north-west corner of the house body (outer face of the walls),
  x towards the house's east side, y towards the back of the house (from the street to the yard).
- A Placement maps a house point onto the site: P = O + x·across + y·along.
"""
import math
from dataclasses import dataclass
from pathlib import Path

import yaml
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union


class Site:
    def __init__(self, data):
        self.data = data
        self.pts = {p["id"]: (p["x"], p["y"]) for p in data["boundary"]}
        self.order = [p["id"] for p in data["boundary"]]
        self.lot = Polygon([self.pts[i] for i in self.order])
        self.rules = data.get("urban_rules") or {}
        n = len(self.order)
        edges = [(self.order[i], self.order[(i + 1) % n]) for i in range(n)]
        street = tuple(self.rules["access_edge"])
        if street not in edges:
            street = (street[1], street[0])
        smid = self.seg(street).centroid
        rear = max((e for e in edges if e != street), key=lambda e: self.seg(e).centroid.distance(smid))
        i_s, i_r = edges.index(street), edges.index(rear)
        chain_a = [edges[(i_s + k) % n] for k in range(1, (i_r - i_s) % n)]
        chain_b = [edges[(i_r + k) % n] for k in range(1, (i_s - i_r) % n)]
        # lot direction: from the middle of the street edge to the middle of the rear edge
        rmid = self.seg(rear).centroid
        dx, dy = rmid.x - smid.x, rmid.y - smid.y
        d = math.hypot(dx, dy)
        self.axis = (dx / d, dy / d)
        self.street_mid = (smid.x, smid.y)
        # In the code "west" is the side at x = 0 of the house and "east" the one at x = W: with the street to the north they are the real
        # ones. facing() gives the real direction, which is what house.yaml, site.yaml and the reports use.
        across = lambda e: self.seg(e).centroid.x * -self.axis[1] + self.seg(e).centroid.y * self.axis[0]
        a_ = sum(map(across, chain_a)) / max(len(chain_a), 1)
        b_ = sum(map(across, chain_b)) / max(len(chain_b), 1)
        self.sides = {"street": [street], "rear": [rear],
                      "west": chain_a if a_ < b_ else chain_b, "east": chain_b if a_ < b_ else chain_a}

    @classmethod
    def load(cls, house_dir, overrides=None):
        data = yaml.safe_load((Path(house_dir) / "site.yaml").read_text(encoding="utf-8"))
        for k, v in (overrides or {}).items():
            data.setdefault("urban_rules", {})[k] = v
        return cls(data)

    def facing(self, side):
        """The real direction (north, east, south, west) that a side of the code looks to; street and rear stay as they are."""
        if side not in ("west", "east"):
            return side
        s = 1 if side == "east" else -1
        x, y = -self.axis[1] * s, self.axis[0] * s
        return ("east" if x > 0 else "west") if abs(x) >= abs(y) else ("north" if y > 0 else "south")

    def eave_need(self):
        """Least distances from the roof edge to the boundaries (urban_rules.eave_to_boundary_min_m), by the code's sides."""
        code = {self.facing(s): s for s in ("west", "east")}
        return {code.get(k, k): d for k, d in (self.rules.get("eave_to_boundary_min_m") or {}).items()}

    def wants_strip(self, house):
        """A strip for the car is asked for at the side x = 0, where the car simulation drives."""
        return f"{self.facing('west')}_clear_m" in (house.get("placement") or {})

    def seg(self, e):
        return LineString([self.pts[e[0]], self.pts[e[1]]])

    def side_geom(self, side):
        cache = self.__dict__.setdefault("_side_geom", {})
        if side not in cache:
            cache[side] = unary_union([self.seg(e) for e in self.sides[side]])
        return cache[side]

    def along(self, x, y):
        """Distance from the street, measured along the lot."""
        return (x - self.street_mid[0]) * self.axis[0] + (y - self.street_mid[1]) * self.axis[1]

    def bearing_deg(self):
        ax, ay = self.axis
        return math.degrees(math.atan2(ax, ay)) % 360

    def zone(self, need):
        """Buildable zone: the lot minus the required distance from each side."""
        z = self.lot
        for side, d in need.items():
            if d > 0:
                z = z.difference(self.side_geom(side).buffer(d))
        polys = [g for g in getattr(z, "geoms", [z]) if g.geom_type == "Polygon"]
        return max(polys, key=lambda g: g.area) if polys else None


@dataclass
class Placement:
    ox: float
    oy: float
    bearing: float  # direction "towards the back of the house", degrees clockwise from north

    @property
    def along(self):
        b = math.radians(self.bearing)
        return (math.sin(b), math.cos(b))

    @property
    def across(self):
        a = self.along
        return (-a[1], a[0])  # rotated 90° counter-clockwise: east when the house faces south

    def to_site(self, x, y):
        a, c = self.along, self.across
        return (self.ox + x * c[0] + y * a[0], self.oy + x * c[1] + y * a[1])

    def poly(self, coords):
        return Polygon([self.to_site(x, y) for x, y in coords])

    def north_in_house(self):
        """Direction of true north in house coordinates (x across, y towards the back)."""
        a, c = self.along, self.across
        return (c[1], a[1])


def clearances(site, footprint):
    """Minimum distance from a footprint (site coordinates) to each side of the lot."""
    return {s: footprint.distance(site.side_geom(s)) for s in site.sides}


def place(site, footprint_local, need, target_along, bearings, east_target=None, step=0.25,
          roof_local=None, roof_need=None):
    """Find where the house goes.

    footprint_local — polygon in house coordinates that must keep the distances: walls, porch and terrace posts
    need            — minimum distances per side, e.g. {"street": 3, "rear": 2, "west": 3, "east": 1}
    target_along    — where the centre of the house should fall along the lot (m from the street)
    east_target     — if given, the house is pushed east to exactly this distance
    roof_local      — roof edge in plan, gutter included (house coordinates), and roof_need its minimum distance per
                      side, e.g. {"east": 0.6}: the house is pushed east only as far as both the walls and the roof allow
    Returns (Placement, clearances) or None if it doesn't fit.
    """
    roof_need = roof_need or {}
    roof_pts = list(roof_local.exterior.coords) if roof_local is not None and roof_need else None
    pts = list(footprint_local.exterior.coords)
    cx = sum(p[0] for p in pts[:-1]) / (len(pts) - 1)
    cy = sum(p[1] for p in pts[:-1]) / (len(pts) - 1)
    best = None
    hi_along = max(site.along(*site.pts[i]) for i in site.order)
    east_geom = site.side_geom("east")
    for bearing in bearings:
        probe = Placement(0, 0, bearing)
        a, c = probe.along, probe.across
        s = 0.0
        while s <= hi_along:
            bx = site.street_mid[0] + site.axis[0] * s
            by = site.street_mid[1] + site.axis[1] * s

            def at(t):
                # move the house so its centre sits at (bx, by) + t·across
                ox = bx + t * c[0] - (cx * c[0] + cy * a[0])
                oy = by + t * c[1] - (cx * c[1] + cy * a[1])
                pl = Placement(ox, oy, bearing)
                return pl, pl.poly(pts)

            def roof_ok(pl, sides, strict=False):
                if roof_pts is None:
                    return True
                rf = pl.poly(roof_pts)
                return all((rf.distance(site.side_geom(k)) > roof_need[k]) if strict
                           else (rf.distance(site.side_geom(k)) >= roof_need[k] - 1e-6) for k in sides if k in roof_need)

            t = 0.0
            if east_target is not None:
                # larger t = further east; binary search for the target distance to the east side
                t_lo, t_hi = -15.0, 15.0
                for _ in range(24):              # 30 m / 2^24: well under a millimetre
                    mid = (t_lo + t_hi) / 2
                    pl_, fp = at(mid)
                    if fp.distance(east_geom) > east_target and roof_ok(pl_, ("east",), strict=True):
                        t_lo = mid
                    else:
                        t_hi = mid
                t = t_lo
            pl, fp = at(t)
            if site.lot.contains(fp):
                cl = clearances(site, fp)
                if all(cl[k] >= v - 1e-6 for k, v in need.items()) and roof_ok(pl, roof_need):
                    score = abs(site.along(*fp.centroid.coords[0]) - target_along)
                    if best is None or score < best[0]:
                        best = (score, pl, cl)
                    if target_along <= 0:
                        break                    # as close to the street as possible: further back only scores worse
            s += step
    return None if best is None else (best[1], best[2])
