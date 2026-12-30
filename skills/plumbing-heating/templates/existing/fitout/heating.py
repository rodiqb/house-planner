"""Heat loss, radiators and the floor loop of the example flat: the smallest use of heatloss.py, loops.py and pipes.py.

Run: python fitout/heating.py  -> prints the results and writes plans/heating.html
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import plan as P  # noqa: E402  (also puts the skill's scripts on the path)
from houseplan import heatloss as Q, loops as L, pipes  # noqa: E402
from houseplan.paper import page_html  # noqa: E402

T_OUT = -15
COLOURS = {"flow": "#c62828", "return": "#1565c0"}


def rooms():
    a = Q.Room("A · Kitchen", 20, 12.8, 12.8 * 2.5, 0.5, T_OUT)
    a.add("north wall", 0.33, 3.2 * 2.5 - 1.4 * 1.2, orientation=1.05)
    a.add("F1", 1.0, 1.4 * 1.2, orientation=1.05)
    a.add("west wall", 0.33, 4.0 * 2.5)
    a.add("floor on the ground", Q.FG1 * 0.35, 12.8, t_other=10)
    b = Q.Room("B · Bedroom", 20, 14.4, 14.4 * 2.5, 0.5, T_OUT)
    b.add("north wall", 0.33, 3.6 * 2.5 - 1.4 * 1.2, orientation=1.05)
    b.add("F2", 1.0, 1.4 * 1.2, orientation=1.05)
    b.add("east wall", 0.33, 4.0 * 2.5)
    b.add("floor on the ground", Q.FG1 * 0.35, 14.4, t_other=10)
    return a, b


def main():
    a, b = rooms()
    for r in (a, b):
        name, watts = Q.panel(r.loss() * 1.1, Q.factor(55, 45, r.t_in))
        print(f"{r.name}: {r.loss():.0f} W; radiator at 55/45: {name} ({watts} W)")
    f = Q.floor_heating(b, "wood", free_m2=0, lead_m=3)
    print(f"B, underfloor instead: up to {f['max']:.0f} W, pipes {f['spacing'] // 10} cm apart, ~{f['pipe']:.0f} m, {f['loops']} loop(s)")
    x1, x2 = P.B_X + 20, P.EAST - 20
    line = L.pipe([(x1, 385), (x1, 25)], L.rows(x1, "l", [(25, x1, x2)] + L.both(range(55, 370, 30), x1 + 30, x2)), 7.5)
    print(f"as drawn: {L.length(line):.0f} m; circuit flow {pipes.heating_flow(b.loss(), 35, 30):.1f} l/min")
    g = P.ground_floor("Underfloor heating of room B · red: flow, first along the window · blue: return")
    half = len(line) // 2
    for key, pts in (("return", line[:half + 1]), ("flow", line[half:])):     # the flow is the pipe next to the window
        g.add(f'<path d="{L.rounded(pts, P.PAPER)}" fill="none" stroke="{COLOURS[key]}" stroke-width="0.5"/>')
    out = HERE.parent / "plans" / "heating.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page_html("Heating", [g]), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
