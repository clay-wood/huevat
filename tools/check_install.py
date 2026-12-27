"""Check wheel/sdist contents and clean, offline pip and uv base installs.

Run after `uv build`. This script never contacts a package index.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from email.parser import BytesParser

ROOT = Path(__file__).resolve().parents[1]
SMOKE = """
import importlib.metadata as md
import json
import sys
import warnings
import huevat as hv
assert hv.to_hex(hv.from_hex('#0072b2')) == '#0072b2'
assert hv.in_gamut(hv.gamut_map((.65, .4, 30)), tolerance=0)
assert abs(hv.contrast((0, 0, 0), (1, 1, 1)) - 21) < 1e-10
hv.simulate((1, 0, 0), 'protan')
hv.simulate((1, 0, 0), 'deutan', severity=53.1)
assert len(hv.references()) == 13
assert hv.to_hex(hv.reference('okabe-ito').colors(8)[0]) == '#000000'
assert hv.load_profile('filled-fields', 'dark')['background'] == '#121212'
warnings.simplefilter('ignore')
for source in (hv.sequential(), hv.diverging(background='dark'), hv.gradient('aurora')):
    assert source.report.screen_pass
    assert source.reversed().at(.25) == source.at(.75)
    assert hv.load(hv.export(source)).at(.37) == source.at(.37)
    nine = source.discrete()
    assert len(nine) == 9 and nine.colors[4] == hv.to_hex(source.at(.5))
    assert hv.load(hv.export(nine)).colors == nine.colors
for background in ('light', 'dark'):
    palette = hv.categorical(8, background=background)
    assert palette.report.screen_pass and palette.report['style'] == 'muted'
    assert hv.load(hv.export(palette)).colors == palette.colors
assert hv.categorical(8).colors == hv.categorical(12).colors[:8]
assert not hasattr(hv, 'multihue') and not hasattr(hv, 'spectral')
assert len(hv.gradient_names()) == 32
for name in hv.gradient_names():
    for background in ('light', 'dark'):
        gradient = hv.gradient(name, background=background)
        assert hv.load(hv.export(gradient)).at(.3) == gradient.at(.3)
assert hv.gradient('balance_d_r').at(.25) == hv.gradient('balance', background='dark').at(.75)
assert hv.export(hv.categorical(4), 'csv').startswith('index,label,position,hex,r,g,b')
import huevat.adapters.matplotlib
import huevat.adapters.plotly
import huevat.adapters.ultraplot
import huevat.adapters.julia
six = hv.bins(cmap='ember', limits=(0, 60), error=3)
assert len(six.colors) == len(six.edges)-1 == 6 and six.edges[-1] == 60
assert hv.__version__ == md.version('huevat')
try:
    hv.sequential().discrete(10000)
except hv.ConstraintConflictError:
    pass
else:
    raise AssertionError('Expected a dependency-free fixed-path count bound')
for forbidden in ('numpy', 'scipy', 'matplotlib', 'plotly', 'ultraplot', 'PIL', 'playwright', 'sketchplot', 'colorspacious', 'colorcet'):
    assert forbidden not in sys.modules, forbidden
    try:
        md.distribution('pillow' if forbidden == 'PIL' else forbidden)
    except md.PackageNotFoundError:
        pass
    else:
        raise AssertionError('Unexpected installed dependency: ' + forbidden)
assert 'site-packages' in hv.__file__, hv.__file__
print(json.dumps({'version': hv.__version__, 'python': sys.version.split()[0]}))
"""


def run(args, cwd):
    result = subprocess.run([str(arg) for arg in args], cwd=cwd, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(f"Command failed: {args}\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def python_at(env):
    return env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test-sdist', action='store_true', help='Install all extras and run packaged tests outside the checkout')
    args = parser.parse_args()
    wheels = sorted((ROOT / "dist").glob("*.whl"))
    sdists = sorted((ROOT / "dist").glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise SystemExit("Expected exactly one wheel and one sdist in dist/. Run uv build first.")
    wheel, sdist = wheels[0], sdists[0]
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        metadata = BytesParser().parsebytes(archive.read(next(n for n in names if n.endswith('.dist-info/METADATA'))))
        requirements = metadata.get_all("Requires-Dist", [])
        assert all("extra ==" in requirement for requirement in requirements), requirements
        assert set(metadata.get_all("Provides-Extra", [])) == {"design", "research", "matplotlib", "plotly", "ultraplot"}
        for filename in ("__init__.py", "space.py", "vision.py"):
            assert f"huevat/{filename}" in names
        for filename in ("uniform.py", "designer.py", "checker.py", "saving.py", "catalog.py", "binning.py"):
            assert f"huevat/{filename}" in names
        for filename in ("matplotlib.py", "plotly.py", "ultraplot.py", "julia.py"):
            assert f"huevat/adapters/{filename}" in names
        assert not any(n.startswith("huevat/doctor/") for n in names)
        for filename in ("references-v1.json", "profiles-v1.json", "machado-v1.json", "maps.json", "studio.html"):
            assert f"huevat/data/{filename}" in names
        for filename in ("families.py", "design_h3.py", "design_categorical.py", "data/ordered.json", "data/categorical.json"):
            assert f"huevat/{filename}" not in names
        for license_name in ("LICENSE", "sketchplot-MIT.txt", "colorspacious-MIT.txt"):
            assert any(n.endswith('/' + license_name) for n in names), license_name
        assert not any(any(part in n.lower() for part in
                           ('renderer', 'playwright', '.venv', 'sketchplot/')) or n.endswith('.js') for n in names)
    with tarfile.open(sdist) as archive:
        names = archive.getnames()
        allowed_tests={p.name for p in (ROOT/'tests').glob('test_*.py')}
        assert all(Path(n).name in allowed_tests for n in names if '/tests/' in n and n.endswith('.py'))
        assert not any('/research/' in n or '/artifacts/' in n or '/tools/' in n or n.endswith('/uv.lock') for n in names)
        assert not any(n.endswith(('/MIGRATION.md', '/MAINTENANCE.md', '/TECHNICAL_STATUS.md',
                                   '/PROJECT_REVIEW.md', '/NEXT_STEPS.md', '/profile_runtime.py'))
                       for n in names)
        assert not any(n.endswith(('/project_plan.md', '/docs/PACKAGING_AUDIT.md')) for n in names)
        for required in ("pyproject.toml", "docs/extraction.json",
                         "tests/test_space.py", "examples/quickstart.py",
                         "docs/QUICKSTART.md", "examples/README.md", "examples/gallery.py",
                         "docs/images/palettes.png", "docs/images/maps-everyday.png"):
            assert any(n.endswith('/' + required) for n in names), required
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("uv is required to verify both installation workflows")
    records = {}
    with tempfile.TemporaryDirectory(prefix="huevat-install-") as temporary:
        work = Path(temporary)
        pip_env, uv_env = work / "pip-env", work / "uv-env"
        # uv preserves the managed interpreter's library paths on all platforms.
        # Install with development pip into this otherwise empty environment.
        run([uv, "venv", "--offline", "--python", sys.executable, pip_env], work)
        run([sys.executable, "-m", "pip", "--python", python_at(pip_env),
             "install", "--no-index", "--no-deps", wheel], work)
        records["pip"] = json.loads(run([python_at(pip_env), "-I", "-c", SMOKE], work))
        run([uv, "venv", "--offline", "--python", sys.executable, uv_env], work)
        run([uv, "pip", "install", "--offline", "--no-deps", "--python", python_at(uv_env), wheel], work)
        records["uv"] = json.loads(run([python_at(uv_env), "-I", "-c", SMOKE], work))
        if args.test_sdist:
            source = work/'source'
            with tarfile.open(sdist) as archive:
                archive.extractall(source, filter='data')
            project, = source.iterdir()
            test_env = work/'test-env'
            run([uv, 'venv', '--offline', '--python', sys.executable, test_env], work)
            extras = ','.join(metadata.get_all('Provides-Extra', []))
            run([uv, 'pip', 'install', '--python', python_at(test_env), f'{wheel}[{extras}]', 'pytest>=8'], work)
            installed = run([python_at(test_env), '-I', '-c',
                             'import huevat; assert "site-packages" in huevat.__file__; print(huevat.__file__)'], work)
            result = run([python_at(test_env), '-I', '-m', 'pytest', '-q', project/'tests'], project)
            records['packaged_tests'] = {'installed_module': installed, 'result': result}
    record = {
        "wheel": wheel.name, "wheel_sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
        "sdist": sdist.name, "sdist_sha256": hashlib.sha256(sdist.read_bytes()).hexdigest(),
        "base_dependencies": [], "offline_clean_installs": records,
    }
    output = ROOT / "artifacts/install-check.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
