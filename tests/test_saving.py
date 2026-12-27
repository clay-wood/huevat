"""Saving and loading: one format, stored designs without extras, files from 0.1.0."""
import csv
import importlib.util
import io
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

import huevat as hv
from huevat.gradients import fingerprint

design = pytest.mark.skipif(importlib.util.find_spec("colorspacious") is None or importlib.util.find_spec("scipy") is None,
                            reason="requires huevat[design]")
pytestmark = pytest.mark.filterwarnings("ignore::huevat.ColorVisionWarning")
OLD = Path(__file__).with_name("saved-0.1.0.json")


def same(first, second):
    if isinstance(first, hv.Palette):
        return first.colors == second.colors and first.labels == second.labels
    return type(first) is type(second) and all(first.at(t) == second.at(t) for t in (0, .13, .5, .77, 1))


def from_0_1_0(name):
    return hv.load(json.loads(OLD.read_text(encoding="utf-8"))["files"][name])


def test_stored_designs_save_load_and_sample_without_optional_packages(tmp_path):
    code = '''
import importlib.abc, sys, warnings
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in {"numpy", "scipy", "colorspacious", "matplotlib", "plotly", "ultraplot"}:
            raise AssertionError("optional import " + name)
sys.meta_path.insert(0, Block())
warnings.simplefilter("ignore")
import huevat as hv
from huevat.saving import _stored
designs = [d for d in _stored()]
assert len(designs) == 2*17+14+2*11
for d in designs + [hv.sequential(), hv.diverging(background="dark").reversed()]:
    loaded = hv.load(hv.export(d))
    assert loaded.report.screen_pass and type(loaded) is type(d)
    if isinstance(d, hv.Gradient):
        assert loaded.at(.37) == d.at(.37)
        nine = d.discrete()
        assert len(nine) == 9 and hv.load(nine.to_json()).colors == nine.colors
        assert hv.export(d, "css").startswith("linear-gradient(")
    else:
        assert loaded.colors == d.colors
path = hv.save(hv.categorical(4), sys.argv[1])
assert hv.load(path).colors == hv.categorical(4).colors
'''
    subprocess.run([sys.executable, "-I", "-c", code, str(tmp_path/"p.json")], check=True)


@design
def test_generated_designs_round_trip():
    made = [hv.sequential("#8c2d04"), hv.diverging("#2166ac", "#b2182b", center="dark"), hv.cyclic(), hv.cyclic(cycles=2),
            hv.cyclic("#0072b2").discrete(6), hv.sequential("#8c2d04").discrete(7),
            hv.design("cyclic", "#2ca02c", lightness=(20, 85)).map]
    for one in made:
        for source in (one, one.reversed()):
            loaded = hv.load(hv.export(source))
            assert same(source, loaded) and loaded.report.screen_pass
            assert not hv.load(hv.export(source), validate=False).report.screen_pass or isinstance(one, hv.Palette)


@design
def test_optimized_selection_round_trips():
    for gradient in (hv.gradient("cobalt"), hv.gradient("balance"), from_0_1_0("spectral")):
        picked = gradient.discrete(8, optimize=True, max_seconds=60)
        assert len(picked) == 8 and picked.report.screen_pass and picked.positions[0] == 0
        for source in (picked, picked.reversed()):
            loaded = hv.load(hv.export(source))
            assert same(source, loaded) and loaded.positions == pytest.approx(source.positions, abs=1e-15)


@design
def test_files_from_0_1_0_still_load():
    old = json.loads(OLD.read_text(encoding="utf-8"))
    for name, value in old["files"].items():
        loaded = hv.load(json.dumps(value))
        colors = loaded.colors if isinstance(loaded, hv.Palette) else [hv.to_hex(loaded.at(i/8)) for i in range(9)]
        assert list(colors) == old["colors"][name] and loaded.report.screen_pass, name
    assert hv.load(old["files"]["diverging-7"]).color_map["G"] == old["colors"]["diverging-7"][6]


@design
@pytest.mark.parametrize("name", ["multihue", "spectral", "clearer-5", "max-separation-5"])
def test_removed_designs_are_read_checked_and_saved_again(name):
    from huevat.saving import _known
    value = json.loads(OLD.read_text(encoding="utf-8"))["files"][name]
    loaded = hv.load(value)
    recipe = loaded.to_recipe()["recipe"]
    recipe.pop("reversed", None)
    assert _known(recipe) is None and loaded.report.screen_pass and loaded.report["checks"]
    assert same(loaded, hv.load(hv.export(loaded)))
    assert not hv.load(value, validate=False).report.screen_pass
    if isinstance(loaded, hv.Palette):
        recipe["rgb"][0] = recipe["rgb"][1]
    else:
        assert same(loaded.reversed(), hv.load(hv.export(loaded.reversed())))
        for segment in recipe["segments"]:      # squash lightness: too little range to pass
            segment[0] = [.6+.05*(segment[0][0]-.6), *(.05*c for c in segment[0][1:])]
    with pytest.raises(ValueError):
        hv.load({"recipe": recipe, "sha256": fingerprint(recipe)})


def test_removed_designs_need_design_to_be_checked():
    code = """
import importlib.abc, json, sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in {"numpy", "scipy", "colorspacious"}:
            raise ImportError(name)
sys.meta_path.insert(0, Block())
import huevat as hv
files = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
for name in ("multihue", "spectral", "clearer-5", "max-separation-5"):
    assert not hv.load(files[name], validate=False).report.screen_pass
    try:
        hv.load(files[name])
    except ImportError as error:
        assert "huevat[design]" in str(error), error
    else:
        raise AssertionError(name)
"""
    subprocess.run([sys.executable, "-I", "-c", code, str(OLD)], check=True)


def test_labels_and_color_lists(tmp_path):
    labels = ["Control, first", "Unicode α", "two\nlines", "last"]
    palette = hv.categorical(4).labeled(labels)
    assert dict(palette.color_map) == dict(zip(labels, palette.colors))
    loaded = hv.load(hv.save(palette, tmp_path/"palette.json"))
    assert loaded.labels == tuple(labels) and loaded.colors == palette.colors
    rows = list(csv.DictReader(io.StringIO(hv.export(palette, "csv"))))
    assert [r["label"] for r in rows] == labels and [r["hex"] for r in rows] == list(palette.colors)
    assert hv.save(palette, tmp_path/"p.txt").read_text().splitlines() == list(palette.colors)
    assert "25% 50%" in hv.export(palette, "css")
    rows = list(csv.DictReader(io.StringIO(hv.export(hv.sequential().discrete(7), "csv"))))
    assert [float(r["position"]) for r in rows] == [i/6 for i in range(7)]
    with pytest.raises(ValueError, match="labels"):
        hv.categorical(4).color_map
    for bad in (["a"], ["a"]*4, [1, 2, 3, 4]):
        with pytest.raises(ValueError):
            hv.categorical(4).labeled(bad)


def check_css(gradients):
    from huevat.adapters._common import interpolate
    for gradient in gradients:
        found = re.findall(r"rgb\(([^)]+)\) ([0-9.]+)%", hv.export(gradient, "css"))
        positions = tuple(float(t)/100 for _, t in found)
        colors = tuple(tuple(float(v)/255 for v in rgb.split(",")) for rgb, _ in found)
        assert positions[0] == 0 and positions[-1] == 1 and .5 in positions
        for t in (0, .03, .33, .5, .69, .97, 1):
            assert hv.distance(hv.srgb_to_oklab(gradient.at(t)), hv.srgb_to_oklab(interpolate(positions, colors, t))) <= .002


def test_css_stops_match_the_gradient():
    check_css((hv.sequential(), hv.diverging(), hv.gradient("garnet_d"), hv.gradient("estuary"),
               hv.gradient("oil_slick"), hv.gradient("black_hole")))
    with pytest.raises(hv.QualityError, match="tolerance"):
        hv.export(hv.gradient("estuary"), "css", max_stops=3, tolerance=1e-8)


@design
def test_css_stops_match_gradients_from_0_1_0():
    check_css((from_0_1_0("multihue"), from_0_1_0("spectral")))


def test_changed_or_wrong_files_are_refused(tmp_path):
    data = json.loads(hv.export(hv.categorical(4)))
    data["recipe"]["rgb"][0] = data["recipe"]["rgb"][1]
    with pytest.raises(ValueError, match="hash"):
        hv.load(data)
    data["sha256"] = fingerprint(data["recipe"])
    if importlib.util.find_spec("colorspacious"):
        with pytest.raises(hv.QualityError):
            hv.load(data)
    for bad in ("{not JSON", "[1]", "{}", {"recipe": {}, "sha256": "x"}, 3, tmp_path/"p.csv", "map.txt"):
        with pytest.raises(ValueError):
            hv.load(bad)
    for bad in ({"validate": 1},):
        with pytest.raises(ValueError):
            hv.load(hv.export(hv.sequential()), **bad)
    with pytest.raises(ValueError, match="end in"):
        hv.save(hv.sequential(), tmp_path/"map.png")
    with pytest.raises(ValueError, match="discrete"):
        hv.export(hv.sequential(), "csv")
    with pytest.raises(hv.QualityError):
        hv.export(hv.Palette(("#000000", "#ffffff"), hv.QualityReport({"screen_pass": False})), "csv")
    phase = {"recipe": {"algorithm_version": "cyclic-v1", "family": "cyclic"}}
    phase["sha256"] = fingerprint(phase["recipe"])
    if importlib.util.find_spec("numpy"):
        with pytest.raises(ValueError, match="phase map"):
            hv.load(phase)
