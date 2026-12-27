"""Run every code example in the README and guides, and redraw their pictures.

    python tools/run_examples.py                 # Python examples
    python tools/run_examples.py --julia julia   # Julia examples, in the current Julia project

A Python block that starts with an import starts afresh; other blocks continue the
one before. A Julia block runs if it loads CairoMakie or Plots. A picture linked
right after a block is drawn by that block and saved in docs/images. Nothing is
left behind elsewhere: examples run in a temporary folder.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import warnings

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT/"docs/images"
PAGES = ("README.md", "examples/README.md", "docs/QUICKSTART.md", "docs/JULIA.md", "docs/METHODS_ROUTE.md", "docs/METHODS_BUDGET.md", "docs/METHODS_BINS.md")
BLOCK = re.compile(r"^```(\w+)\n(.*?)^```\n(?:\s*!\[[^\]]*\]\([^)]*?([\w-]+\.png)\))?", re.S | re.M)


def blocks(language):
    for page in PAGES:
        text = (ROOT/page).read_text(encoding="utf-8")
        for match in BLOCK.finditer(text):
            if match[1] == language:
                yield f"{page}:{text[:match.start()].count(chr(10))+1}", match[2], match[3]


def run_python():
    sys.path.insert(0, str(ROOT/"src"))
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT/".cache/matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import webbrowser
    webbrowser.open = lambda *_, **__: True          # hv.studio() would open a window
    failed, names = [], {}
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as folder, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        os.chdir(folder)
        for where, code, image in blocks("python"):
            if re.match(r"import |from ", code):
                names = {}
                plt.close("all")
            try:
                exec(compile(re.sub(r"\b(plt|uplt|fig)\.show\(\)", "", code), where, "exec"), names)
            except Exception as error:
                failed.append(f"{where}: {type(error).__name__}: {error}")
                continue
            if image:
                figure = names.get("fig") or plt.gcf()
                figure.savefig(IMAGES/image, dpi=130, facecolor=figure.get_facecolor())
            print("ran", where, image or "")
        os.chdir(here)
    return failed


def run_julia(command):
    running = []
    with tempfile.TemporaryDirectory() as folder:
        for library, save in (("CairoMakie", "save(raw\"{}\", current_figure())"), ("Plots", "savefig(raw\"{}\")")):
            script = []
            for i, (where, code, image) in enumerate(blocks("julia")):
                if not re.search(rf"^using .*\b{library}\b", code, re.M):
                    continue
                script += [f"module Example{i}", code, save.format(IMAGES/image if image else Path(folder)/"unused.png"), "end",
                           f'println("ran {where}")']
            path = Path(folder)/f"{library}.jl"
            path.write_text("\n".join(script)+"\n", encoding="utf-8")
            running.append((library, subprocess.Popen([*command.split(), str(path)], cwd=folder)))
        return [f"Julia examples with {library}" for library, process in running if process.wait()]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--julia", metavar="COMMAND", help='for example "julia --project=path/to/env"')
    command = parser.parse_args().julia
    failed = run_julia(command) if command else run_python()
    if failed:
        raise SystemExit("\n".join(["These examples failed:", *failed]))


if __name__ == "__main__":
    main()
