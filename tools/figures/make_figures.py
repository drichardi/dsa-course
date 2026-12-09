"""Draw the site's diagrams.

    python site/tools/figures/make_figures.py              every figure
    python site/tools/figures/make_figures.py unit2        figures whose path starts unit2
    python site/tools/figures/make_figures.py --check      report figures that are out of date
    python site/tools/figures/make_figures.py --register   also add missing credits entries

Imports every unit script in this folder (unit0.py, unit1.py, ...), each of
which registers its figures with @figure, and writes each figure to
site/assets/figures/<path>.

Every image needs an entry in the credits register, _data/credits.yml. With
--register, a figure that has none gets one, with author "course" and the
figure's title, appended to the end of the register. Without it, the
missing entries are listed, and check_images.py will fail until they exist.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent.parent
FIGURES = SITE / "assets" / "figures"
REGISTER = SITE / "_data" / "credits.yml"

sys.path.insert(0, str(HERE))
import dsa_figures  # noqa: E402


def load_units() -> None:
    for script in sorted(HERE.glob("unit*.py")):
        importlib.import_module(script.stem)


def registered_keys() -> set[str]:
    """Top-level keys of the register, read without a YAML parser."""
    keys = set()
    for line in REGISTER.read_text(encoding="utf-8").splitlines():
        if line and not line[0].isspace() and not line.startswith("#") and line.rstrip().endswith(":"):
            keys.add(line.rstrip()[:-1].strip().strip('"').strip("'"))
    return keys


def add_entries(paths: list[str]) -> None:
    text = REGISTER.read_text(encoding="utf-8").rstrip("\n")
    if text.endswith("{}"):
        text = text[:-2].rstrip("\n")
    for p in paths:
        title = dsa_figures.REGISTRY[p][0].replace('"', "'")
        text += f'\n\n{p}:\n  author: course\n  title: "{title}"'
    REGISTER.write_bytes((text + "\n").encode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("prefixes", nargs="*", help="only figures whose path starts with one of these")
    ap.add_argument("--check", action="store_true", help="write nothing; fail if a file is out of date")
    ap.add_argument("--register", action="store_true", help="add missing entries to the credits register")
    args = ap.parse_args()

    load_units()
    paths = sorted(p for p in dsa_figures.REGISTRY
                   if not args.prefixes or any(p.startswith(x) for x in args.prefixes))
    stale = []
    for p in paths:
        out = FIGURES / p
        svg = dsa_figures.render(p).svg().encode("utf-8")
        if out.exists() and out.read_bytes() == svg:
            continue
        stale.append(p)
        if not args.check:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(svg)

    if args.check:
        for p in stale:
            print(f"out of date: {p}")
        print(f"make_figures: {len(paths)} figures, {len(stale)} out of date")
        return 1 if stale else 0

    missing = [p for p in paths if p not in registered_keys()]
    if missing and args.register:
        add_entries(missing)
        print(f"Added {len(missing)} entries to {REGISTER.name}; check their titles.")
    elif missing:
        for p in missing:
            print(f"no credits entry: {p} (run again with --register to add one)")
    print(f"make_figures: {len(paths)} figures, {len(stale)} written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
