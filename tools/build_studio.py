"""Bring the studio page up to date (needs no optional packages).

``src/huevat/data/studio.html`` is written by hand, except for its list of ready-made
maps, which this script fills in from the catalog. The Julia package gets a copy of the
page. Run after changing the page or a named gradient. With --check, only report whether
the committed files are current.
"""
import argparse
import json
from pathlib import Path
import re
import sys
import warnings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))

import huevat as hv
from huevat.catalog import EVERYDAY, settings

PAGE, COPY = ROOT/"src/huevat/data/studio.html", ROOT/"julia/data/studio.html"
BLOCK = re.compile(r'(<script id="maps" type="application/json">).*?(</script>)', re.S)


def colors(name):
    """The colors a map was built from. Everyday maps were built from one, so theirs are picked along the map."""
    family, given, background = settings(name)
    if name not in EVERYDAY:
        return background, [" ".join(side) if isinstance(side, list) else side for side in given]
    picks = ((0, .25, .5, .75, 1),) if family == "sequential" else ((.33, .17, 0), (.67, .83, 1))
    gradient = hv.gradient(name)
    return "light", [" ".join(hv.to_hex(gradient.at(t)) for t in side) for side in picks]


def page():
    entries = []
    for name in hv.gradient_names():
        background, picked = colors(name)
        info = hv.gradient_info(name)
        entry = {"family": info["family"], "background": background, "colors": picked, "route": info["route"]}
        entries.append(f"{json.dumps(name)}: {json.dumps(entry)}")
    text = "{\n"+",\n".join(entries)+"\n}"
    return BLOCK.sub(lambda m: m[1]+text+m[2], PAGE.read_text(encoding="utf-8"), count=1)


def update(check):
    """Write the page and its copy, or return the names of those that are out of date."""
    text, stale = page(), []
    for path in (PAGE, COPY):
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(str(path.relative_to(ROOT)))
        else:
            path.write_text(text, encoding="utf-8", newline="\n")
    return stale


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    stale = update(parser.parse_args().check)
    if stale:
        raise SystemExit("Out of date: "+", ".join(stale)+". Run python tools/build_studio.py")


if __name__ == "__main__":
    warnings.simplefilter("ignore")
    main()
