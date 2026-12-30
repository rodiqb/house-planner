"""Which variants are frozen: a variant is frozen when its YAML carries a top-level `frozen:` key (owner,
2026-10-16). The generators do not rewrite a frozen variant; `freeze.py` adds or removes the key."""
from pathlib import Path

import yaml


def is_frozen(here, vid):
    for p in (Path(here) / f"{vid}.yaml", Path(here) / "archive" / f"{vid}.yaml"):
        if p.exists() and "frozen" in (yaml.safe_load(p.read_text(encoding="utf-8")) or {}):
            return True
    return False
