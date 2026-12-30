"""Loops of underfloor heating on a plan: the line of the pipe, to draw it and to measure it. Coordinates in cm.

A loop is a pair of pipes, flow and return side by side, laid in a double meander, so that warm and cool pipes alternate and the floor is
evenly warm. It is described by the middle line of the pair: the feed from the manifold, then the rows in the room.

    feed = [(20, 0), (20, 60)]                                      # from the manifold into the room
    room = rows(20, "l", both(range(75, 400, 30), 20, 300))         # rows 30 apart = pipes 15 apart
    line = pipe(feed, room, half=7.5)                               # one pipe: out as flow, back as return
    length(line)                                                    # m; keep each loop under heatloss.LOOP_MAX
"""
import math

FEED = 2.5                 # half the distance between the two pipes on the way to the room


def rows(start, side, lines):
    """Meander from x `start` (None: begin at the first line): `lines` = (y, left, right), covered alternately; `side` = the end, "l" or
    "r", where the first one starts."""
    pts = []
    for y, x1, x2 in lines:
        a, b = (x1, x2) if side == "l" else (x2, x1)
        if not pts and start is None:
            pts.append((b, y))
        elif not pts:
            pts += [(start, y), (b, y)]
        else:
            x = pts[-1][0]
            pts += [(x, y), (b, y)]
        side = "r" if side == "l" else "l"
    return pts


def both(y_list, x1, x2):
    return [(y, x1, x2) for y in y_list]


def clean(pts):
    """Drop repeated points and points in the middle of a straight run."""
    out = []
    for p in pts:
        if out and p == out[-1]:
            continue
        if len(out) > 1 and (out[-2][0] == out[-1][0] == p[0] or out[-2][1] == out[-1][1] == p[1]):
            out[-1] = p
        else:
            out.append(p)
    return out


def pipe(feed, room, half, flow=1):
    """The whole loop as one line: out (flow) on one side of the middle line, back (return) on the other."""
    pts = clean(feed + room)
    n_feed = len(feed)
    segs = []
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        length = math.dist(a, b)
        assert a[0] == b[0] or a[1] == b[1], (a, b)
        segs.append((a, b, (-(b[1] - a[1]) / length, (b[0] - a[0]) / length), FEED if i < n_feed else half))

    def side(sign):
        line = []
        for i in range(len(segs) + 1):
            s, t = segs[max(i - 1, 0)], segs[min(i, len(segs) - 1)]
            p = pts[i]
            x, y = p
            for q in {id(s): s, id(t): t}.values():
                x += sign * q[2][0] * q[3]
                y += sign * q[2][1] * q[3]
            line.append((x, y))
        return line
    return side(flow) + side(-flow)[::-1]


def rounded(pts, paper, r=5):
    """SVG path with rounded corners, on a paper.Paper."""
    f = lambda p: f"{paper.X(p[0]):.2f} {paper.Y(p[1]):.2f}"
    d = "M" + f(pts[0])
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        la, lc = math.dist(a, b), math.dist(b, c)
        k = min(r, la / 2, lc / 2)
        p = tuple(b[i] + (a[i] - b[i]) * k / la for i in (0, 1))
        q = tuple(b[i] + (c[i] - b[i]) * k / lc for i in (0, 1))
        d += f" L{f(p)} Q{f(b)} {f(q)}"
    return d + " L" + f(pts[-1])


def length(pts):
    """Metres of pipe along a line in cm."""
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) / 100
