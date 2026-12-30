"""Keep computed results in plans/.cache as JSON: plain data, so a cache file that came with someone else's project cannot run anything.

JSON has no tuples or objects; those that the results hold are written as {"~": kind, "v": values}.
"""
import json
from dataclasses import astuple

from shapely.geometry import Polygon

from . import vehicle
from .checks import Check
from .site import Placement

VEHICLES = {"car": vehicle.CAR, "truck": vehicle.TRUCK}


def _pack(x):
    if isinstance(x, dict):
        return {k: _pack(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_pack(v) for v in x]
    if isinstance(x, tuple):
        return {"~": "tuple", "v": [_pack(v) for v in x]}
    if isinstance(x, (Check, Placement)):
        return {"~": type(x).__name__, "v": list(astuple(x))}
    if isinstance(x, vehicle.Access):            # rebuilt from the site when it is read
        return {"~": "Access", "v": [next(k for k, c in VEHICLES.items() if c == x.car), [list(p) for p in x.house.exterior.coords]]}
    if x is None or isinstance(x, (str, int, float, bool)):
        return x
    raise TypeError(f"not kept in the cache: {type(x).__name__}")


def _unpack(x, site):
    if isinstance(x, list):
        return [_unpack(v, site) for v in x]
    if not isinstance(x, dict):
        return x
    if "~" not in x:
        return {k: _unpack(v, site) for k, v in x.items()}
    kind, v = x["~"], x["v"]
    if kind == "tuple":
        return tuple(_unpack(i, site) for i in v)
    if kind == "Check":
        return Check(*v)
    if kind == "Placement":
        return Placement(*v)
    if kind == "Access":
        return vehicle.Access(site, Polygon(v[1]), car=VEHICLES[v[0]])
    raise ValueError(f"unknown kind in the cache: {kind}")


def write(path, data):
    path.write_text(json.dumps(_pack(data), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def read(path, site):
    """The data, or None when there is no such file or it cannot be read: it is then computed again."""
    try:
        return _unpack(json.loads(path.read_text(encoding="utf-8")), site)
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        return None
