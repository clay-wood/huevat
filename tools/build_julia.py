"""Rebuild the color data bundled with the Julia package (needs huevat[design]).

Run after changing a named gradient, the phase maps or the phase + magnitude disc.
With --check, only report whether the committed files are current.
"""
import argparse
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

import numpy as np

import huevat as hv
from huevat import uniform
from huevat.adapters import julia
from huevat.catalog import variants


def bundled():
    designs = {name: hv.gradient(name) for name in variants()}
    for suffix, background in (("", "light"), ("_d", "dark")):
        designs["categorical"+suffix] = hv.categorical(8, background=background)
    designs.update(phase=uniform.cyclic(), phase2=uniform.cyclic(cycles=2))
    return designs


def reference():
    """Python's phase + magnitude colors, for the Julia tests to compare with."""
    phase, magnitude = np.meshgrid(np.linspace(-np.pi, np.pi, 13), np.linspace(0, 1, 6))
    rows = np.column_stack([phase.ravel(), magnitude.ravel(), uniform.phase_magnitude(phase, magnitude).reshape(-1, 3)])
    lines = ["# phase, magnitude, r, g, b", "rows = [", *("  ["+", ".join(f"{v:.12f}" for v in row)+"]," for row in rows), "]"]
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    with tempfile.TemporaryDirectory() as folder:
        maps = julia.write(Path(folder)/"maps.toml", bundled()).read_text(encoding="utf-8")
    stale = []
    for path, text in ((ROOT/"julia/data/huevat.toml", maps), (ROOT/"julia/test/reference.toml", reference())):
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    if stale:
        raise SystemExit("Out of date: "+", ".join(stale)+". Run python tools/build_julia.py")


if __name__ == "__main__":
    main()
