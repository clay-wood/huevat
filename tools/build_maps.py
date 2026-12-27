"""Rebuild the stored gradients from their settings (needs huevat[design]).

Run after changing the settings in src/huevat/catalog.py or a generator. It also
lists which color counts pass for every stored gradient, so that ``discrete``
works without optional packages. ``tools/verify.py`` checks the result.
"""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
import warnings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

from huevat import uniform
from huevat.catalog import _selection, settings, variants
from huevat.gradients import ColorVisionWarning, ConstraintConflictError, QualityError, _thaw

DATA = ROOT/"src/huevat/data"
KEEP = ("construction_version", "profile_version", "uniformity", "colors", "color_vision_safe", "color_vision_warnings")


def counts(gradient):
    """Every passing number of colors, with any color-vision misses."""
    source = gradient.reversed() if gradient._reverse else gradient
    passing = {}
    for context in ("filled-fields", "data-marks"):
        for n in range(2, 1000):
            try:
                report = source.discrete(n, context=context).report.to_dict()
            except ConstraintConflictError:
                break
            except QualityError:
                continue
            passing[f"{context}/{n}"] = {k: report[k] for k in ("color_vision_safe", "color_vision_warnings") if k in report}
    return passing


def entry(gradient):
    report = gradient._report.to_dict()
    return {"recipe": _thaw(gradient._recipe), "reversed": gradient._reverse,
            "report": {k: report[k] for k in KEEP if k in report}, "discrete": counts(gradient)}


def write(name, value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n"
    (DATA/name).write_text(text, encoding="utf-8", newline="\n")


def build(variant):
    name, background, _ = _selection(variant)
    kind, colors, background = settings(name, background)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ColorVisionWarning)
        return f"{name}/{background}", entry(getattr(uniform, kind)(*colors, background=background))


def main():
    with ProcessPoolExecutor() as pool:
        maps = dict(pool.map(build, variants()))
    write("maps.json", maps)


if __name__ == "__main__":
    main()
