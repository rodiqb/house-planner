"""The rules, names and prices of the place where the house stands. Nothing in the code belongs to one country.

house.yaml › rules names the place: "ro", or "es/andalucia" for a region inside a country. Files are looked up, the most local first, in

    houses/_rules/<place>/         the owner's project: what was found for this place (write new places here)
    <skill>/rules/<place>/         what comes with the skill (Romania, as the worked example)

A rule that is not there is reported as "not checked"; it is never replaced by another country's number. How to add a place:
rules/README.md; the files and their keys: rules/_template/.
"""
import re
from pathlib import Path

import yaml

SHIPPED = Path(__file__).resolve().parents[2] / "rules"
# files that are used whole: with a value missing, their checks (or prices) are left out
WHOLE = ("daylight", "structure", "costs")
SYMBOL = {"EUR": "€", "USD": "$", "GBP": "£", "RON": "lei", "PLN": "zł", "CZK": "Kč", "INR": "₹", "JPY": "¥"}

_state = {"place": None, "folders": [], "labels": {}, "cache": {}}


def use(house_dir, house):
    """Choose the place of this house. Call it before anything is checked, priced or drawn."""
    place = house.get("rules")
    if not place:
        raise SystemExit("house.yaml › rules is empty: name the place (a folder of rules, see rules/README.md), for example `rules: ro`.")
    parts = str(place).strip("/").split("/")
    if not all(re.fullmatch(r"\w[\w-]*", x) for x in parts):
        raise SystemExit(f"house.yaml › rules: {place!r} is not a place; write for example `ro` or `es/andalucia`.")
    chain = ["/".join(parts[:n]) for n in range(len(parts), 0, -1)]
    own = Path(house_dir).resolve().parent / "_rules"
    folders = [f for c in chain for f in (own / c, SHIPPED / c) if f.is_dir()]
    if not folders:
        raise SystemExit(f"No rules for `{place}` yet: neither {own / parts[0]} nor {SHIPPED / parts[0]} exists. "
                         "Look them up or ask the owner, and write them as rules/README.md says.")
    _state.update(place=place, folders=folders, cache={}, labels={})
    for source in ((load("region") or {}).get("labels"), house.get("labels")):       # the house's own words win
        for lang, words in (source or {}).items():
            _state["labels"].setdefault(lang, {}).update(words)


def place():
    return _state["place"]


def path(name):
    """The most local file with this name, or None."""
    return next((f / f"{name}.yaml" for f in _state["folders"] if (f / f"{name}.yaml").exists()), None)


def files():
    """Every rule file of the place, for the caches."""
    return sorted(p for f in _state["folders"] for p in f.glob("*.yaml"))


def load(name):
    """The rules in `name`.yaml, or None when the place has none (or, for the files in WHOLE, when a value is still empty)."""
    if name not in _state["cache"]:
        p = path(name)
        d = yaml.safe_load(p.read_text(encoding="utf-8")) if p else None
        if d is not None and name in WHOLE and holes(name, d):
            d = None
        _state["cache"][name] = d
    return _state["cache"][name]


def holes(name, d=None):
    """Values still to find in a file that is used whole."""
    if d is None:
        p = path(name)
        if not p:
            return [f"{name}.yaml"]
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    want = yaml.safe_load((SHIPPED / "_template" / f"{name}.yaml").read_text(encoding="utf-8"))

    def lacking(t, x, at=""):
        out = []
        for k, v in t.items():
            if k in ("source", "notes", "not_included", "stages", "range_per_m2"):
                continue
            if not isinstance(x, dict) or x.get(k) is None:
                out.append(at + str(k))
            elif isinstance(v, dict) and isinstance(x[k], dict):
                out += lacking(v, x[k], f"{at}{k}.")
        return out
    return lacking(want, d)


def label(key, lang):
    """The place's or the house's own word for a text of the drawings and reports, or None."""
    return _state["labels"].get(lang, {}).get(key)


def text(key, default):
    """An English wording of the place, from region.yaml › texts (names of local terms in the checks)."""
    return ((load("region") or {}).get("texts") or {}).get(key, default)


def currency():
    c = (load("costs") or {}).get("currency") or (load("region") or {}).get("currency") or "EUR"
    return SYMBOL.get(c, c)


def currency_code():
    return (load("costs") or {}).get("currency") or (load("region") or {}).get("currency")
