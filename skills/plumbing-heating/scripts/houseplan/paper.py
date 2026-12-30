"""To-scale A4 drawings of a measured building, in plain SVG: walls, openings, door swings, dimension chains, room labels.

    paper = Paper(scale=50, ox=10, oy=60)      # 1:50; ox, oy = where the building's origin sits on the page (mm)
    g = paper.drawing()
    g.rect(-30, -30, 330, 0)                   # a wall; everything in cm
    Path("plan.html").write_text(page_html("Plan", [g]), encoding="utf-8")   # then scripts/print_pdf.py

The text sizes are the smallest that people read comfortably on an A4 print; 2 mm text was not readable.
"""
import html
import math

FS_DIM = 3.1               # mm: dimensions
FS_OPEN = 3.2              # door and window codes
FS_ROOM = 3.9              # room names
FS_AREA = 3.1              # areas
FS_NOTE = 2.8              # notes
WALL = "#3a3a3a"
LIGHT = "#8a8a8a"          # light partitions and things not measured
DIM = "#1a1a1a"
OPEN = "#4a4a4a"
SOFT = "#9a9a9a"

CSS = """
@page { size: A4 portrait; margin: 0; }
body { margin: 0; }
.page { width: 210mm; height: 297mm; padding: 7mm; box-sizing: border-box; page-break-after: always; }
.page:last-child { page-break-after: auto; }
"""


def page_html(title, drawings, lang="en"):
    """A printable document, one A4 page per drawing."""
    body = "".join(f'<div class="page">{g.render()}</div>' for g in drawings)
    return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<style>{CSS}</style></head><body>{body}</body></html>')


class Paper:
    def __init__(self, scale, ox, oy, page_w=196, page_h=283):
        """page_w × page_h: the drawing area in mm (A4 portrait inside a 7 mm margin)."""
        self.scale, self.S = scale, 10 / scale         # S = mm on paper per cm
        self.ox, self.oy, self.page_w, self.page_h = ox, oy, page_w, page_h
        self.label_off = (0.55 * FS_DIM + 0.5) / self.S   # gap between a dimension line and its text, in cm

    def X(self, x):
        return self.ox + x * self.S

    def Y(self, y):
        return self.oy + y * self.S

    def drawing(self):
        return Drawing(self)


class Drawing:
    """One page. Coordinates are in cm in the building (x east, y south); `paper=True` takes mm on the paper."""

    def __init__(self, paper):
        self.paper, self.parts = paper, []

    def add(self, s):
        self.parts.append(s)

    def rect(self, x1, y1, x2, y2, fill=WALL, stroke="none", sw=0.25, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{self.paper.X(min(x1, x2)):.2f}" y="{self.paper.Y(min(y1, y2)):.2f}" width="{abs(x2 - x1) * self.paper.S:.2f}" '
                 f'height="{abs(y2 - y1) * self.paper.S:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def poly(self, pts, fill=WALL, stroke="none", sw=0.25, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        p = " ".join(f"{self.paper.X(x):.2f},{self.paper.Y(y):.2f}" for x, y in pts)
        self.add(f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def line(self, x1, y1, x2, y2, color=SOFT, sw=0.25, dash=None, marker=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        m = f' marker-end="url(#{marker})"' if marker else ""
        self.add(f'<line x1="{self.paper.X(x1):.2f}" y1="{self.paper.Y(y1):.2f}" x2="{self.paper.X(x2):.2f}" y2="{self.paper.Y(y2):.2f}" stroke="{color}" '
                 f'stroke-width="{sw}"{d}{m}/>')

    def text(self, x, y, s, size=2.2, color=DIM, anchor="middle", weight="normal", rotate=0, paper=False):
        px, py = (x, y) if paper else (self.paper.X(x), self.paper.Y(y))
        r = f' transform="rotate({rotate} {px:.2f} {py:.2f})"' if rotate else ""
        self.add(f'<text x="{px:.2f}" y="{py:.2f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
                 f'font-weight="{weight}" dominant-baseline="middle" stroke="white" stroke-width="0.9" '
                 f'paint-order="stroke"{r}>{html.escape(s)}</text>')

    # --- openings ----------------------------------------------------------------------------------------------
    def window(self, x1, y1, x2, y2, label=None, lx=None, ly=None, dash=None):
        self.rect(x1, y1, x2, y2, fill="white", stroke=OPEN, sw=0.3, dash=dash)
        if abs(x2 - x1) > abs(y2 - y1):
            self.line(x1, (y1 + y2) / 2, x2, (y1 + y2) / 2, color=OPEN, sw=0.3, dash=dash)
        else:
            self.line((x1 + x2) / 2, y1, (x1 + x2) / 2, y2, color=OPEN, sw=0.3, dash=dash)
        if label:
            self.text(lx, ly, label, size=FS_OPEN, color=OPEN, weight="bold")

    def door(self, x1, y1, x2, y2, hinge, swing_to, label=None, lx=None, ly=None):
        """Door gap; the leaf from `hinge` to `swing_to` (open position) and its arc back to the wall line."""
        self.rect(x1, y1, x2, y2, fill="white")
        hx, hy = hinge
        tx, ty = swing_to
        r = math.hypot(tx - hx, ty - hy)
        self.line(hx, hy, tx, ty, color=OPEN, sw=0.35)
        if abs(x2 - x1) > abs(y2 - y1):
            ex, ey = (hx + r if abs(hx - x1) < abs(hx - x2) else hx - r), hy
        else:
            ex, ey = hx, (hy + r if abs(hy - y1) < abs(hy - y2) else hy - r)
        sweep = 1 if ((tx - hx) * (ey - hy) - (ty - hy) * (ex - hx)) > 0 else 0
        self.add(f'<path d="M {self.paper.X(tx):.2f} {self.paper.Y(ty):.2f} A {r * self.paper.S:.2f} {r * self.paper.S:.2f} 0 0 {sweep} {self.paper.X(ex):.2f} '
                 f'{self.paper.Y(ey):.2f}" fill="none" stroke="{OPEN}" stroke-width="0.25" stroke-dasharray="0.8 0.6"/>')
        if label:
            self.text(lx, ly, label, size=FS_OPEN, color=OPEN, weight="bold")

    def opening(self, x1, y1, x2, y2, label=None, lx=None, ly=None):
        """An opening without a door."""
        self.rect(x1, y1, x2, y2, fill="white")
        if abs(x2 - x1) > abs(y2 - y1):
            for y in (y1, y2):
                self.line(x1, y, x2, y, color=OPEN, sw=0.25, dash="0.8 0.6")
        else:
            for x in (x1, x2):
                self.line(x, y1, x, y2, color=OPEN, sw=0.25, dash="0.8 0.6")
        if label:
            self.text(lx, ly, label, size=FS_OPEN, color=OPEN, weight="bold")

    # --- dimensions --------------------------------------------------------------------------------------------
    def chain_h(self, y, xs, labels, above=True):
        """Horizontal dimension chain at height y through the points xs; labels[i] sits between xs[i] and xs[i+1]."""
        self.line(xs[0], y, xs[-1], y, color=DIM, sw=0.2)
        for x in xs:
            self.line(x - 5, y + 5, x + 5, y - 5, color=DIM, sw=0.3)
        off = -self.paper.label_off if above else self.paper.label_off
        for (a, b), lab in zip(zip(xs, xs[1:]), labels):
            if lab:
                self.text((a + b) / 2, y + off, lab, size=FS_DIM)

    def chain_v(self, x, ys, labels, left=True):
        """Vertical dimension chain at x through the points ys; text reads from the bottom up."""
        self.line(x, ys[0], x, ys[-1], color=DIM, sw=0.2)
        for y in ys:
            self.line(x - 5, y + 5, x + 5, y - 5, color=DIM, sw=0.3)
        off = -self.paper.label_off if left else self.paper.label_off
        for (a, b), lab in zip(zip(ys, ys[1:]), labels):
            if lab:
                self.text(x + off, (a + b) / 2, lab, size=FS_DIM, rotate=-90)

    def room(self, x, y, letter, name, area=None):
        self.text(x, y, f"{letter} · {name}", size=FS_ROOM, weight="bold")
        if area:
            self.text(x, y + 1.15 * FS_ROOM / self.paper.S, area, size=FS_AREA, color="#333")

    def render(self):
        defs = (f'<defs><marker id="b" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="4" markerHeight="4" '
                f'orient="auto"><path d="M 0 1 L 9 5 L 0 9 z" fill="{OPEN}"/></marker>'
                f'<pattern id="hatch" width="2" height="2" patternUnits="userSpaceOnUse" '
                f'patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="2" stroke="#b0b0b0" '
                f'stroke-width="0.35"/></pattern></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.paper.page_w}mm" height="{self.paper.page_h}mm" '
                f'viewBox="0 0 {self.paper.page_w} {self.paper.page_h}" font-family="Helvetica, Arial, sans-serif">{defs}'
                f'{"".join(self.parts)}</svg>')
