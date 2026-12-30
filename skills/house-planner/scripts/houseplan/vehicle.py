"""Car access simulation: can a car get from the street, through the gate, to a parking spot or to the back yard?

The car is a rectangle driven by its rear axle (bicycle model): the rear-axle centre follows a path whose curvature
is at most 1 / R_min. Forward-only paths between two poses are Dubins paths (arcs and straight lines); every pose
along the path is checked against the drivable area: the street band, the gate opening and the plot, minus the
house (body, porch, terrace), the gas meter and a small margin to fences and walls.

Site coordinates: x east, y north (metres), as in site.yaml.
"""
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

CAR = {"length": 4.70, "width": 1.85, "wheelbase": 2.70, "rear_overhang": 0.95,
       "r_min": 4.6,          # rear-axle centre, ≈ 11 m kerb-to-kerb turning circle (VW Golf class)
       "name": "car 4.70 × 1.85 m, 11 m turning circle"}
# ASSUMED: a 3.5 t tipper (firewood, gravel, rubble), e.g. an Iveco Daily / Ford Transit tipper; kerb-to-kerb turning
# circles of 12–14 m depending on the wheelbase — the larger one is used. Bigger lorries unload at the gate.
# No "height": a van with a loaded trailer passes under ordinary 2.4 m eaves, a tall truck may not. Give a vehicle a "height" to treat lower eaves (with the gutter) as obstacles for it.
TRUCK = {"length": 6.50, "width": 2.20, "wheelbase": 3.75, "rear_overhang": 1.40,
         "r_min": 5.8,        # rear-axle centre, ≈ 14 m kerb-to-kerb turning circle
         "name": "small truck 3.5 t, 6.50 × 2.20 m, 14 m turning circle (assumed)"}
MARGIN = 0.25                 # free space kept between the car body and walls, posts, fences


def car_polygons(poses, car=CAR):
    """Outlines of the vehicle at many rear-axle poses at once (a shapely array)."""
    P = np.asarray(poses, dtype=float).reshape(-1, 3)
    c, s = np.cos(P[:, 2])[:, None], np.sin(P[:, 2])[:, None]
    back, front, half = -car["rear_overhang"], car["length"] - car["rear_overhang"], car["width"] / 2
    us = np.array([back, front, front, back])[None, :]
    vs = np.array([-half, -half, half, half])[None, :]
    X = P[:, 0:1] + us * c - vs * s
    Y = P[:, 1:2] + us * s + vs * c
    return shapely.polygons(np.stack([X, Y], axis=-1))


def car_polygon(x, y, th, car=CAR):
    """Car outline for the rear-axle pose (x, y, heading th in radians, 0 = east)."""
    c, s = math.cos(th), math.sin(th)
    back, front, half = -car["rear_overhang"], car["length"] - car["rear_overhang"], car["width"] / 2
    pts = [(back, -half), (front, -half), (front, half), (back, half)]
    return Polygon([(x + u * c - v * s, y + u * s + v * c) for u, v in pts])


# --- Dubins paths (forward only) ------------------------------------------------------------------------------------
def _mod2pi(a):
    return a % (2 * math.pi)


def _words(alpha, beta, d):
    sa, sb, ca, cb = math.sin(alpha), math.sin(beta), math.cos(alpha), math.cos(beta)
    cab = math.cos(alpha - beta)
    out = {}
    p2 = 2 + d * d - 2 * cab + 2 * d * (sa - sb)                        # LSL
    if p2 >= 0:
        tmp = math.atan2(cb - ca, d + sa - sb)
        out["LSL"] = (_mod2pi(-alpha + tmp), math.sqrt(p2), _mod2pi(beta - tmp))
    p2 = 2 + d * d - 2 * cab + 2 * d * (sb - sa)                        # RSR
    if p2 >= 0:
        tmp = math.atan2(ca - cb, d - sa + sb)
        out["RSR"] = (_mod2pi(alpha - tmp), math.sqrt(p2), _mod2pi(-beta + tmp))
    p2 = -2 + d * d + 2 * cab + 2 * d * (sa + sb)                       # LSR
    if p2 >= 0:
        p = math.sqrt(p2)
        tmp = math.atan2(-ca - cb, d + sa + sb) - math.atan2(-2.0, p)
        out["LSR"] = (_mod2pi(-alpha + tmp), p, _mod2pi(-_mod2pi(beta) + tmp))
    p2 = -2 + d * d + 2 * cab - 2 * d * (sa + sb)                       # RSL
    if p2 >= 0:
        p = math.sqrt(p2)
        tmp = math.atan2(ca + cb, d - sa - sb) - math.atan2(2.0, p)
        out["RSL"] = (_mod2pi(alpha - tmp), p, _mod2pi(beta - tmp))
    tmp = (6 - d * d + 2 * cab + 2 * d * (sa - sb)) / 8                 # RLR
    if abs(tmp) <= 1:
        p = _mod2pi(2 * math.pi - math.acos(tmp))
        t = _mod2pi(alpha - math.atan2(ca - cb, d - sa + sb) + p / 2)
        out["RLR"] = (t, p, _mod2pi(alpha - beta - t + p))
    tmp = (6 - d * d + 2 * cab + 2 * d * (-sa + sb)) / 8                # LRL
    if abs(tmp) <= 1:
        p = _mod2pi(2 * math.pi - math.acos(tmp))
        t = _mod2pi(-alpha - math.atan2(ca - cb, d + sa - sb) + p / 2)
        out["LRL"] = (t, p, _mod2pi(_mod2pi(beta) - alpha - t + p))
    return out


def dubins_paths(q0, q1, r):
    """All Dubins paths from pose q0 to q1 as (word, length, poses sampled every ~5 cm), shortest first."""
    dx, dy = q1[0] - q0[0], q1[1] - q0[1]
    d = math.hypot(dx, dy) / r
    th = math.atan2(dy, dx)
    alpha, beta = _mod2pi(q0[2] - th), _mod2pi(q1[2] - th)
    res = []
    for word, segs in _words(alpha, beta, d).items():
        length = sum(segs) * r
        poses, (x, y, h) = [q0], q0
        for kind, s_ in zip(word, segs):
            n = max(1, int(s_ * r / 0.10))
            ds = s_ * r / n
            for _ in range(n):
                k = 1 / r if kind == "L" else (-1 / r if kind == "R" else 0)
                hm = h + k * ds / 2
                x, y, h = x + ds * math.cos(hm), y + ds * math.sin(hm), h + k * ds
                poses.append((x, y, h))
        res.append((word, length, poses))
    return sorted(res, key=lambda t: t[1])


def straight(q0, dist, step=0.1):
    x, y, h = q0
    n = max(1, int(dist / step))
    return [(x + i * step * math.cos(h), y + i * step * math.sin(h), h) for i in range(n + 1)]


def free_path(poses, area, every=2, car=CAR):
    """True if the vehicle fits inside `area` at every sampled pose (all poses tested in one vectorised call;
    prepare `area` with shapely.prepare for speed)."""
    if not area.contains(car_polygon(*poses[-1], car=car)):
        return False
    return bool(shapely.contains(area, car_polygons(poses[::every], car)).all())


# --- the site ---------------------------------------------------------------------------------------------------------
class Access:
    """Drivable area around one house placement."""

    def at(self, s, t=0.0):
        """The point s metres along the street from the end where the meter and the gate are measured from, and t metres into the plot."""
        p1, u, n = self.p1, self.u, self.n
        return (p1[0] + s * u[0] + t * n[0], p1[1] + s * u[1] + t * n[1])

    def __init__(self, site, footprint, car=CAR):
        self.site = site
        self.car = car
        d = site.data
        fr = d.get("street_frontage") or {}
        a, b = site.data["urban_rules"]["access_edge"]
        # from the corner at the house's x = 0 side to the other: from the right-hand end, for someone in the street who looks at the plot
        p1, p2 = site.pts[b], site.pts[a]
        if (p2[0] - p1[0]) * -site.axis[1] + (p2[1] - p1[1]) * site.axis[0] < 0:
            p1, p2 = p2, p1
        L = math.dist(p1, p2)
        self.u = ((p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L)          # along the street
        n = (self.u[1], -self.u[0])                                  # into the plot
        if site.lot.contains(Point(p1[0] + (p2[0] - p1[0]) / 2 + n[0], p1[1] + (p2[1] - p1[1]) / 2 + n[1])) is False:
            n = (-n[0], -n[1])
        self.n, self.p1, self.L = n, p1, L
        at = self.at
        band = fr.get("street_band_m", 7.0)
        self.street = Polygon([at(-20, 0), at(L + 20, 0), at(L + 20, -band), at(-20, -band)])
        g = fr.get("vehicle_gate", {"from_m": 0, "to_m": 4})
        self.gate = (g["from_m"], g["to_m"])
        gate_box = Polygon([at(g["from_m"], -0.3), at(g["to_m"], -0.3), at(g["to_m"], 0.4), at(g["from_m"], 0.4)])
        m = fr.get("gas_meter")
        self.meter = None
        if m:
            self.meter = Polygon([at(m["at_m"] - m["width_m"], 0), at(m["at_m"], 0), at(m["at_m"], m["depth_m"]),
                                  at(m["at_m"] - m["width_m"], m["depth_m"])])
        pg = fr.get("pedestrian_gate")
        self.ped_gate = (pg["from_m"], pg["to_m"]) if pg else None
        self.house = footprint
        obstacles = [footprint.buffer(MARGIN, join_style=2)]
        if self.meter is not None:
            obstacles.append(self.meter.buffer(0.15))
        plot = site.lot.buffer(-0.15, join_style=2)                   # keep off the fences
        self.area = unary_union([plot, self.street, gate_box]).difference(unary_union(obstacles))
        shapely.prepare(self.area)                                    # many containment tests follow
        self.axis_heading = math.atan2(site.axis[1], site.axis[0])    # towards the back of the plot

    def street_starts(self):
        """Car driving along the street, 3.5 m out from the fence, from both directions."""
        out = []
        h_e = math.atan2(self.u[1], self.u[0])
        g0, g1 = self.gate
        for t in (-2.5, -3.5, -4.5, -5.5):                  # own lane, or swinging wide from the far side
            lane = "near" if t > -4 else "wide"
            for s in range(int(g0) - 9, int(g1) + 2):      # still driving along the street when the turn starts
                out.append((("west", lane), (*self.at(s, t), h_e)))
            for s in range(int(g1) + 9, int(g0) - 2, -1):
                out.append((("east", lane), (*self.at(s, t), h_e + math.pi)))
        return out

    def best_path(self, goal, then=0.0, came_from=None, lanes=("near", "wide")):
        """Shortest collision-free forward path from the street to `goal` (+ an optional straight run after it).
        came_from: "west" / "east" to keep only cars coming from that side of the street."""
        best = None
        starts = self.street_starts()
        for lane in lanes:                     # a turn from the own lane is preferred; the wide turn only if needed
            for side, q0 in starts:
                if side[1] != lane or (came_from and side[0] != came_from):
                    continue
                for word, length, poses in dubins_paths(q0, goal, self.car["r_min"]):
                    if best is not None and length >= best[1]:
                        break
                    tail = straight(goal, then)[1:] if then else []
                    if free_path(poses + tail, self.area, car=self.car):
                        best = (side, length, poses + tail, word)
                        break
            if best is not None:
                return best
        return best

    def swept(self, poses, every=3):
        c = self.car
        return unary_union([car_polygon(*poses[i], car=c) for i in range(0, len(poses), every)]
                           + [car_polygon(*poses[-1], car=c)])


def manoeuvre(acc, goals, car=CAR, step=0.5, max_expand=40000):
    """A driver manoeuvring with the street free of traffic: forward and reverse moves at full lock or straight
    (hybrid A*), from the vehicle driving along the street to any of `goals` [(x, y, heading)], reached facing either
    way (driving in or backing in). Returns (poses with direction, number of direction changes) or None."""
    import heapq
    from shapely.prepared import prep
    area = prep(acc.area)
    R = car["r_min"]
    turns = (0.0, 1 / R, -1 / R)
    tau = 2 * math.pi
    bins = 72

    def ok(x, y, h):
        return area.contains(car_polygon(x, y, h, car=car))

    def key(x, y, h, d):
        return (round(x / 0.25), round(y / 0.25), round((h % tau) / (tau / bins)) % bins, d)

    def dist(x, y):
        return min(math.hypot(x - gx, y - gy) for gx, gy, _ in goals)

    def reached(x, y, h):
        for gx, gy, gh in goals:
            if math.hypot(x - gx, y - gy) < 0.25:
                dh = abs((h - gh + math.pi) % tau - math.pi)
                if dh < math.radians(5) or dh > math.pi - math.radians(5):
                    return True
        return False

    heap, g_best, parent = [], {}, {}
    for _, q0 in acc.street_starts():
        if ok(*q0):
            k = key(*q0, 1)
            if k not in g_best:
                g_best[k] = 0.0
                parent[k] = None
                heapq.heappush(heap, (1.5 * dist(q0[0], q0[1]), 0.0, q0, 1, k))
    n = 0
    while heap and n < max_expand:
        f, g, (x, y, h), d, k = heapq.heappop(heap)
        if g > g_best.get(k, float("inf")) + 1e-9:
            continue
        n += 1
        if reached(x, y, h):
            path, flips, kk, q, dd = [], 0, k, (x, y, h), d
            while kk is not None:
                path.append((q, dd))
                prev = parent[kk]
                if prev is None:
                    break
                kk, q, d_prev = prev
                flips += d_prev != dd
                dd = d_prev
            path.reverse()
            return [q for q, _ in path], flips
        children = []
        for dirn in (1, -1):
            for c in turns:
                xs, ys, hs = x, y, h
                ds = dirn * step / 4
                for _ in range(4):
                    hm = hs + c * ds / 2
                    xs, ys, hs = xs + ds * math.cos(hm), ys + ds * math.sin(hm), hs + c * ds
                children.append((dirn, c, xs, ys, hs))
        fits = shapely.contains(acc.area, car_polygons([ch[2:] for ch in children], car))   # all six at once
        for (dirn, c, xs, ys, hs), fit in zip(children, fits):
            if fit:
                g2 = g + step * (1.0 if dirn > 0 else 1.5) + (4.0 if dirn != d else 0.0) + (0.1 if c else 0.0)
                k2 = key(xs, ys, hs, dirn)
                if g2 < g_best.get(k2, float("inf")) - 1e-9:
                    g_best[k2] = g2
                    parent[k2] = (k, (x, y, h), d)
                    heapq.heappush(heap, (g2 + 1.5 * dist(xs, ys), g2, (xs, ys, hs), dirn, k2))
    return None


def strip_goal(site, pl, y_house, side="W", x_from=0.0, from_fence=None):
    """Pose in the strip between the house (its westmost part at this y, x_from) and the west boundary, heading to
    the back: in the middle, or `from_fence` metres in from the boundary. Returns (pose, free width)."""
    x0, y0 = pl.to_site(x_from, y_house)
    c = pl.across
    ray = LineString([(x0, y0), (x0 - 20 * c[0], y0 - 20 * c[1])])
    hit = ray.intersection(site.lot.exterior)
    pts = [hit] if hit.geom_type == "Point" else list(getattr(hit, "geoms", []))
    if not pts:
        return None, 0.0
    q = min(pts, key=lambda p_: p_.distance(Point(x0, y0)))
    width = q.distance(Point(x0, y0))
    if from_fence is None:
        mx, my = (x0 + q.x) / 2, (y0 + q.y) / 2
    else:
        mx, my = q.x + from_fence * c[0], q.y + from_fence * c[1]
    return (mx, my, math.atan2(pl.along[1], pl.along[0])), width


def west_edge(outline, y, default=0.0):
    """Westmost x of the house outline (walls, porch and terrace posts) at house y; `default` where nothing is built."""
    seg = LineString([(-50, y), (50, y)]).intersection(outline)
    return default if seg.is_empty else seg.bounds[0]


def strip_centerline(site, pl, y0, y1, step=0.5, outline=None, smooth=True, fence_offset=None, ahead=None):
    """Points along the west strip, from house y0 to y1, with the local direction and the free width. With the house
    outline (house coordinates) the strip starts at its westmost part at each y (a terrace set in from the wall leaves
    more room); otherwise at the wall line x = 0. The points lie in the middle of the strip, or — with fence_offset —
    at that distance from the west boundary, as a driver keeps along a fence; past the house they turn gently (15°)
    into the yard."""
    ys = []
    y = y0
    while y <= y1 + 1e-9:
        ys.append(y)
        y += step
    xs, x_last = [], 0.0
    y_end = outline.bounds[3] if outline is not None else None
    for y in ys:
        if outline is not None and y > y_end:
            xs.append(x_last + 5.0)          # past the house the yard opens up: the smoothing below turns gently east
            continue
        x_last = west_edge(outline, y, x_last) if outline is not None else 0.0
        xs.append(x_last)
    # a vehicle cannot jump sideways: let the strip's inner edge move at most 0.05 m per 0.5 m (~6°), never further
    # east than the house actually is (a forward and a backward pass of a running minimum)
    slope = 0.05 * step / 0.5
    for i in range(1, len(xs) if smooth else 0):
        xs[i] = min(xs[i], xs[i - 1] + slope)
    for i in range(len(xs) - 2 if smooth else -1, -1, -1):
        xs[i] = min(xs[i], xs[i + 1] + slope)
    ffs = [None] * len(ys)
    if fence_offset is not None:
        # keep to the middle of the strip where it is narrow, at most 1.9 m from the fence where it is wide, never
        # closer than fence_offset; smoothed over ~4 m so the path has no kinks; past the house, turn into the yard
        lo, cap = fence_offset, max(fence_offset, 1.9)
        raw = []
        for y, x_from in zip(ys, xs):
            _, w = strip_goal(site, pl, y, x_from=x_from)
            raw.append(min(max(w / 2, lo), cap))
        k = 4
        sm = [sum(raw[max(0, i - k):i + k + 1]) / len(raw[max(0, i - k):i + k + 1]) for i in range(len(raw))]
        # where the strip is tight, never so far out that the vehicle comes within the margin of the house
        widths = [strip_goal(site, pl, y, x_from=x_from)[1] for y, x_from in zip(ys, xs)]
        sm = [min(d, max(lo, w - fence_offset + 0.13)) for d, w in zip(sm, widths)]
        ffs = [d + max(0.0, y - y_end) * math.tan(math.radians(15)) for d, y in zip(sm, ys)]
    pts = []
    for y, x_from, ff in zip(ys, xs, ffs):
        g, w = strip_goal(site, pl, y, x_from=x_from, from_fence=ff)
        if g:
            pts.append((g[0], g[1], w))
    out = []
    for i, (x, yy, w) in enumerate(pts):
        if ahead:                               # rear axle here, front axle on the path `ahead` metres further on
            j, k = min(i + max(1, round(ahead / step)), len(pts) - 1), i
            if j == k:
                j, k = i, max(i - 1, 0)
        else:
            j, k = min(i + 3, len(pts) - 1), max(i - 3, 0)      # direction over ~3 m
        h = math.atan2(pts[j][1] - pts[k][1], pts[j][0] - pts[k][0])
        out.append((x, yy, h, w))
    return out


def strip_width(site, v, pl):
    """Narrowest free width of the west strip: the shortest distance from what is built (walls, porch and terrace
    posts, door steps) to the west boundary. Measured this way, not along the house's cross direction: where the
    fence is not parallel to the house, a line square to the house crosses the strip on the slant and reads wider."""
    fp = pl.poly(list(v.access_outline().exterior.coords))
    return fp.distance(site.side_geom("west"))


def simulate(site, v, pl, car=CAR, full=True):
    """Run the access cases for a placed variant and a vehicle. Returns a dict for checks and drawing.
    full=False: only into the west strip and on to the back yard (e.g. for a truck)."""
    outline = v.access_outline()
    # a vehicle taller than an eave cannot pass under it: the roof edge (with the gutter) becomes the obstacle
    eave = v.lowest_eave()
    tall = car.get("height") and eave < car["height"] + 0.10
    if tall:
        outline = unary_union([outline, v.roof_outline(site.rules.get("gutter_projection_m", 0.15))])
    fp = pl.poly(list(outline.exterior.coords))
    acc = Access(site, fp, car=car)
    res = {"access": acc, "cases": [], "eave_limit": eave if tall else None}
    t = v.terrace()
    end = t.bounds[3] if t is not None else v.L                    # house y where the house and terrace end
    # the car is in the back yard once its rear bumper is past the terrace (with the margin): beyond that the yard
    # opens up and it can turn, so it no longer has to stay in the strip
    back = end + car["rear_overhang"] + MARGIN
    # along the fence, with room for the vehicle and a margin on the fence side
    line = strip_centerline(site, pl, -1.0, back, outline=outline, fence_offset=car["width"] / 2 + 0.40,
                            ahead=car["wheelbase"])
    res["strip_min"] = strip_width(site, v, pl)
    # 1) parking in the west strip, as close to the front as the turn allows
    park = None
    for lanes in (("near",), ("wide",)):        # anywhere along the strip with a normal turn, before a wide one
        for x, y, h, w in line[: max(1, len(line) // 2)]:
            p = acc.best_path((x, y, h), lanes=lanes)
            if p:
                park = p
                break
        if park:
            break
    res["manoeuvre"] = None
    if park is None and not full:
        # no single forward move: try manoeuvring (forward and reverse, street free of traffic) to the first
        # metres of the strip, facing either way, then straight along the strip
        goals = [(x, y, h) for x, y, h, w in line[2:8]]
        m = manoeuvre(acc, goals, car=car)
        if m:
            poses, flips = m
            res["manoeuvre"] = flips
            park = (("street", "manoeuvre"), 0.0, poses, "manoeuvre")
    res["cases"].append(("park_strip", park))
    res["directions"] = {}
    if park and full:
        x_, y_, h_ = park[2][-1]
        for d_ in ("west", "east"):
            pd = acc.best_path((x_, y_, h_), came_from=d_)
            res["directions"][d_] = pd[0][1] if pd else None
    # 2) on to the back yard: from the parking pose, follow the middle of the strip past the house and the terrace
    if park:
        x0, y0, _ = park[2][-1]
        i0 = min(range(len(line)), key=lambda i: math.hypot(line[i][0] - x0, line[i][1] - y0))
        h_in = park[2][-1][2]
        backed = abs((h_in - line[i0][2] + math.pi) % (2 * math.pi) - math.pi) > math.pi / 2   # facing the street
        follow = [(x, y, h + (math.pi if backed else 0.0)) for x, y, h, _ in line[i0:]]
        blocked = next(((x, y) for x, y, h in follow if not acc.area.contains(car_polygon(x, y, h, car=car))), None)
        res["cases"].append(("back_yard", None if blocked else (park[0], park[1], park[2] + follow, park[3])))
        res["blocked_at"] = blocked
    else:
        res["cases"].append(("back_yard", None))
    if not full:
        if not dict(res["cases"]).get("back_yard"):
            # no luck following the strip: let the driver manoeuvre (forward and reverse, street free of traffic) all
            # the way to the yard behind the house
            h_back = math.atan2(pl.along[1], pl.along[0])
            goals = [(*pl.to_site(f * v.W, end + dy), h_back) for dy in (2.0, 2.5, 3.0) for f in (0.35, 0.5, 0.65)]
            m = manoeuvre(acc, goals, car=car, max_expand=60000)
            if m:
                res["manoeuvre"] = m[1]
                res["cases"] = [(k, (("street", "manoeuvre"), 0.0, m[0], "manoeuvre") if k == "back_yard" else c)
                                for k, c in res["cases"]]
        return res
    # 3) parking in the front yard, parallel to the street, east of the gate
    best3 = None
    for s_ in (acc.gate[1] + 1.5, acc.gate[1] + 2.5, acc.gate[1] + 3.5):
        for t_ in (1.3, 1.5):
            x, y = acc.at(s_, t_)
            p3 = acc.best_path((x, y, math.atan2(acc.u[1], acc.u[0])))
            if p3 and (best3 is None or p3[1] < best3[1]):
                best3 = p3
        if best3:
            break
    res["cases"].append(("park_front", best3))
    return res


def ped_path(site, v, pl, acc):
    """Walking route from the pedestrian gate to the main entrance, as a polyline in site coordinates."""
    if not acc.ped_gate:
        return None
    s0 = (acc.ped_gate[0] + acc.ped_gate[1]) / 2
    pts = [acc.at(s0, -0.3), acc.at(s0, 1.0)]
    door = v.entrance()
    porch = v.porch()
    if door is None:
        return pts
    front = (porch.bounds[1] if porch is not None else 0.0) - 0.6       # walk in front of the porch
    if door.side == "N":
        pts += [pl.to_site(door.at, front), pl.to_site(door.at, 0.0)]
    elif door.side == "W":
        pts += [pl.to_site(-1.3, front), pl.to_site(-1.3, door.at), pl.to_site(door.inset, door.at)]
    return pts
