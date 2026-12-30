"""The largest body that fits a plot, before drawing rooms: for each house length, the widest rectangle and the widest L (one step,
the back wing flush with one side) that keep the distances of site.yaml and house.yaml, with usable area and cost.

    python <skill>/scripts/envelope.py houses/<house> <BASE-ID> --lengths 13:16:0.5 [--front-depths 6.5,7,7.5] [--car]

BASE-ID is a drawn variant: its back porch, roof, share of usable area and interior are taken for the estimate, so the numbers compare
shapes, they are not a plan. --car also asks that a car reaches the back yard (slower, and stricter than the width of the free strip: a
strip that is exactly wide enough on paper may still be too tight to turn into). Prints a table and writes plans/envelope.json.
"""
import argparse
import copy
import json
import math
import os
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate as G  # noqa: E402
from houseplan import cost as CO, region, vehicle as VH  # noqa: E402
from houseplan.site import Site  # noqa: E402
from houseplan.variant import Variant  # noqa: E402

MIN_W, MAX_W = 5.0, 10.0           # m, widths tried
MIN_BACK = 4.5                     # narrowest back wing tried
S = {}                             # per process: site, need, base variant


def init(hdir, base, car):
    hdir = Path(hdir)
    house = yaml.safe_load((hdir / "house.yaml").read_text(encoding="utf-8"))
    region.use(hdir, house)
    site = Site.load(hdir, {})
    v = Variant.load(hdir / "variants" / f"{base}.yaml")
    usable = CO.quantities(v)["usable"]
    S.update(hdir=hdir, site=site, need=G.need_for(site, house, site.rules.get("setback_street_m")), base=v, car=car,
             ratio=usable / v.inner().area)


def variant(fw, fd, bx, length):
    """The base variant with another body: front wing fw × fd, back wing from bx to fw, `length` in all."""
    d = copy.deepcopy(S["base"].data)
    is_l = fd < length - 1e-6
    d["body"] = {"w": fw, "l": length, "wings": [[0.0, 0.0, fw, fd], [bx, fd, fw, length]] if is_l else [[0.0, 0.0, fw, length]]}
    t = d.get("terrace")
    if t:                                                     # the back porch keeps its depth and its set-in
        x1, y1, x2, y2 = t["rect"]
        old = S["base"].wings()[-1]
        n1, n2 = (bx if is_l else 0.0) + x1 - old[0], fw - (old[2] - x2)
        X = lambda x: round(n1 + (x - x1) * (n2 - n1) / (x2 - x1), 2)
        Y = lambda y: round(y - y1 + length, 2)
        t["rect"] = [X(x1), Y(y1), X(x2), Y(y2)]
        if t.get("posts"):
            t["posts"] = [[X(x), Y(y)] for x, y in t["posts"]]
        if t.get("entrance_gap"):
            t["entrance_gap"] = [X(x) for x in t["entrance_gap"]]
    d["openings"] = [o for o in d["openings"] if not (o.get("kind") == "door" and o.get("side") and o.get("entrance"))]
    return Variant(d, S["hdir"] / "variants" / "_envelope.yaml")


def fits(fw, fd, bx, length):
    v = variant(fw, fd, bx, length)
    found = G.find_placement(S["site"], v, S["need"], S["need"]["east"])
    if not found or not S["car"]:
        return found is not None
    return bool(dict(VH.simulate(S["site"], v, found[0])["cases"]).get("back_yard"))


def cm(x):
    """Down to a whole centimetre: rounding up would no longer fit."""
    return math.floor(x * 100 + 1e-6) / 100


def widest(ok, lo, hi, tol=0.01):
    """Largest x in [lo, hi] with ok(x), in whole cm; ok is true up to some x. None if not even lo."""
    if not ok(lo):
        return None
    if ok(hi):
        return cm(hi)
    while hi - lo > tol:
        m = (lo + hi) / 2
        lo, hi = (m, hi) if ok(m) else (lo, m)
    x = cm(lo)
    while not ok(x):               # the placement search moves in steps, so a few mm can go either way
        x = round(x - 0.01, 2)
    return x


def costed(fw, fd, bx, length):
    with tempfile.TemporaryDirectory() as tmp:                # loaded from a file, or rooms and openings are missing from the cost
        f = Path(tmp) / f"envelope_{os.getpid()}.yaml"
        f.write_text(yaml.safe_dump(variant(fw, fd, bx, length).data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        v = Variant.load(f)
    usable = v.inner().area * S["ratio"]
    orig = CO.quantities

    def scaled(x):
        q = orig(x)
        q["floors_m2"] += usable - q["usable"]
        q["usable"] = usable
        return q
    CO.quantities = scaled
    try:
        return usable, CO.estimate(v)["total"]
    finally:
        CO.quantities = orig


def job(args):
    length, fd = args
    out = {"length": length, "front_depth": fd, "fits": False}
    if fd is None:
        fw = widest(lambda w: fits(w, length, 0.0, length), MIN_W, MAX_W)
        bw, depth = fw, length
    else:
        fw, depth = widest(lambda w: fits(w, fd, w - MIN_BACK, length), MIN_W, MAX_W), fd
        bw = fw and widest(lambda b: fits(fw, fd, fw - b, length), MIN_BACK, fw)
    if fw is None or bw is None:
        return out
    usable, cost = costed(fw, depth, 0.0 if fd is None else round(fw - bw, 2), length)
    return dict(out, fits=True, front_width=fw, back_width=bw, usable_m2=round(usable, 1),
                cost=cost and round(cost), per_m2=cost and round(cost / usable))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("house")
    ap.add_argument("base")
    ap.add_argument("--lengths", default="12:16:1", help="from:to:step, in metres")
    ap.add_argument("--front-depths", default="", help="depths of the front wing of an L, comma separated; without them only rectangles")
    ap.add_argument("--car", action="store_true")
    a = ap.parse_args()
    lo, hi, step = map(float, a.lengths.split(":"))
    lengths = [round(lo + i * step, 2) for i in range(int(round((hi - lo) / step)) + 1)]
    depths = [float(x) for x in a.front_depths.split(",") if x]
    jobs = [(n, None) for n in lengths] + [(n, fd) for n in lengths for fd in depths if fd < n - 3]
    init(a.house, a.base, False)               # also stops here, with one message, if something is missing
    cur = region.currency()
    with Pool(initializer=init, initargs=(a.house, a.base, a.car)) as p:
        res = p.map(job, jobs, chunksize=1)
    print(f"length  shape      front w  back w  usable  cost {cur}   {cur}/m²")
    for r in res:
        shape = "rectangle" if r["front_depth"] is None else f"L, {r['front_depth']:.1f} m"
        print(f"{r['length']:5.2f}   {shape:10}" + (f" {r['front_width']:6.2f}  {r['back_width']:6.2f}  {r['usable_m2']:6.1f}  {r['cost'] or '-':>6}  {r['per_m2'] or '-':>5}"
                                                  if r["fits"] else " does not fit"))
    out = Path(a.house) / "plans" / "envelope.json"
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
