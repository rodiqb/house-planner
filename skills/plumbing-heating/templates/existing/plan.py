"""Measured plan, drawn to scale. Starter with an invented flat of two rooms: replace the geometry with the values of measurements.md.

Coordinates in cm: x to the east, y to the south, origin at the inner north-west corner of the first room.
Run: python plan.py  -> plans/plan.html, then python <skill>/scripts/print_pdf.py <that file>
"""
import os
import sys
from pathlib import Path

# the skill's modules: HOUSE_PLANNER names the folder that holds scripts/; without it, house-planner/ next to houses/
ROOTS = [os.environ.get("HOUSE_PLANNER"), *(p / "house-planner" for p in Path(__file__).resolve().parents)]
sys.path.insert(0, next(str(Path(r) / "scripts") for r in ROOTS if r and (Path(r) / "scripts" / "houseplan").exists()))
from houseplan.paper import FS_NOTE, Paper, WALL, page_html  # noqa: E402

HERE = Path(__file__).parent
PAPER = Paper(scale=50, ox=20, oy=60)
X, Y = PAPER.X, PAPER.Y

T_OUT, T_IN = 30, 12           # walls: outside, light partition
A_W, B_W, DEPTH = 320, 360, 400   # rooms A and B, both 400 deep
B_X = A_W + T_IN               # west face of room B
EAST = B_X + B_W


def ground_floor(subtitle="Survey v1 · scale 1:50 on A4 · cm, inside"):
    g = PAPER.drawing()
    g.text(0, 4, "Example flat", size=6, weight="bold", anchor="start", paper=True)
    g.text(0, 10.5, subtitle, size=3, anchor="start", paper=True)
    g.rect(-T_OUT, -T_OUT, EAST + T_OUT, DEPTH + T_OUT, fill=WALL)
    g.rect(0, 0, A_W, DEPTH, fill="white")
    g.rect(B_X, 0, EAST, DEPTH, fill="white")
    g.window(90, -T_OUT, 230, 0, "F1", 160, -T_OUT - 14)
    g.window(B_X + 110, -T_OUT, B_X + 250, 0, "F2", B_X + 180, -T_OUT - 14)
    g.door(A_W, 290, B_X, 370, (B_X, 370), (B_X + 80, 370), "U2", B_X + 40, 345)
    g.door(120, DEPTH, 210, DEPTH + T_OUT, (120, DEPTH), (120, DEPTH - 90), "U1", 165, DEPTH + T_OUT + 12)
    g.chain_h(30, [0, 90, 230, A_W], ["90", "140", "90"])
    g.chain_v(EAST - 25, [0, DEPTH], ["400"])
    g.room(A_W / 2, 190, "A", "Kitchen", "12.8 m²")
    g.room(B_X + B_W / 2, 190, "B", "Bedroom", "14.4 m²")
    g.text(EAST / 2, DEPTH + 80, "↑ north", size=FS_NOTE)
    return g


if __name__ == "__main__":
    out = HERE / "plans" / "plan.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page_html("Example flat", [ground_floor()]), encoding="utf-8")
    print(out)
