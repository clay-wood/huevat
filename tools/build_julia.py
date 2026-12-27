"""Rebuild the color data and the studio page bundled with the Julia package (needs huevat[design]).

Run after changing a named gradient, the phase maps or the phase + magnitude disc.
With --check, only report whether the committed files are current.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

import numpy as np

import build_studio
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


BINS = (("ember", (0, 60), 2., None, .95, True), ("cobalt", (270, 310), 1.2, None, .95, False),
        ("oil_slick", (0, 1), .01, None, .9, True), ("kiln_r", (.00012, .00093), .00004, None, .99, True),
        ("balance_deep", (-3, 8), .5, 0, .95, True), ("balance", (250, 310), 1.1, 273.15, .95, True),
        ("sunrise", (-1, 2), .3, 0, .95, False), ("phase", None, .2, None, .95, True))


def binned():
    """Python's bins for the same purpose."""
    for name, limits, error, center, confidence, rounded in BINS:
        source = uniform.cyclic() if name == "phase" else "huevat."+name
        b = hv.bins(cmap=source, limits=limits, error=error, center=center, confidence=confidence, round_edges=rounded)
        values = {"map": name, "limits": limits, "error": error, "center": center, "confidence": confidence, "round_edges": rounded,
                  "edges": b.edges, "allowed_by_error": b["allowed_by_error"], "share_right": round(b["share_right"], 12),
                  "colors": b.palette.rgb}
        yield "[[bins]]\n"+"\n".join(f"{k} = {json.dumps(v)}" for k, v in values.items() if v is not None)+"\n"


def reference():
    """Python's phase + magnitude colors, for the Julia tests to compare with."""
    phase, magnitude = np.meshgrid(np.linspace(-np.pi, np.pi, 13), np.linspace(0, 1, 6))
    rows = np.column_stack([phase.ravel(), magnitude.ravel(), uniform.phase_magnitude(phase, magnitude).reshape(-1, 3)])
    lines = ["# phase, magnitude, r, g, b", "rows = [", *("  ["+", ".join(f"{v:.12f}" for v in row)+"]," for row in rows), "]"]
    return "\n".join(lines)+"\n\n"+"\n".join(binned())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    with tempfile.TemporaryDirectory() as folder:
        maps = julia.write(Path(folder)/"maps.toml", bundled()).read_text(encoding="utf-8")
    stale = build_studio.update(check)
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
