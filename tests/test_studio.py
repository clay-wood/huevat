import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import warnings

import pytest

import huevat as hv
from huevat import _studio

design = pytest.mark.skipif(importlib.util.find_spec("scipy") is None, reason="requires huevat[design]")
node = pytest.mark.skipif(shutil.which("node") is None, reason="requires Node.js")
SPECS = [
    {"family": "sequential", "background": "dark", "colors": hv.gradient_info("aurora")["colors"][0]},
    {"family": "sequential", "background": "light", "colors": hv.gradient_info("nebula")["colors"][0]},
    {"family": "sequential", "background": "light", "colors": ["#fbfbfb", "#ff0000", "#0c0c0c"]},
    {"family": "diverging", "background": "light", **dict(zip(("low", "high"), hv.gradient_info("sunrise")["colors"]))},
    {"family": "diverging", "background": "dark", **dict(zip(("low", "high"), hv.gradient_info("geode")["colors"]))},
    {"family": "sequential", "background": "light", "colors": ["#777777", "#808080"]},
]
COLORS = [[.2, .5, .9], [0, 0, 0], [1, 1, 1], [1, 0, 0], [.01, .3, .02]]
NUMBERS = [0, 1, .1, 1e-5, -2.5e-7, .0001, 123.456, 1/3, 2e-20]


def given(path):
    return json.loads(re.search(r'<script id="given" type="application/json">(.*?)</script>', path.read_text(encoding="utf-8"), re.S)[1])


def test_opens_the_stored_page(monkeypatch):
    opened = []
    monkeypatch.setattr(_studio.webbrowser, "open", opened.append)
    path = hv.studio()
    assert path == _studio.PAGE and opened == [path.resolve().as_uri()] and given(path) is None


def test_page_is_self_contained_and_lists_every_map():
    text = _studio.PAGE.read_text(encoding="utf-8")
    assert not re.search(r"https?://|<link|<script src|@import", text)
    listed = json.loads(re.search(r'<script id="maps" type="application/json">(.*?)</script>', text, re.S)[1])
    assert tuple(listed) == hv.gradient_names()


def test_written_page_does_not_open(tmp_path, monkeypatch):
    monkeypatch.setattr(_studio.webbrowser, "open", lambda url: pytest.fail("opened"))
    assert hv.studio(path=tmp_path/"studio.html").read_text(encoding="utf-8") == _studio.PAGE.read_text(encoding="utf-8")


@design
def test_data_travel_in_the_page(tmp_path, monkeypatch):
    import numpy as np
    opened = []
    monkeypatch.setattr(_studio.webbrowser, "open", opened.append)
    data = np.array([[1, 2, 3], [4, np.nan, 7.]])
    page = hv.studio(data, limits=(0, 10), error=.5, unit="</script>", name="sea")
    assert opened == [page.resolve().as_uri()]
    sent = given(page)
    assert (sent["width"], sent["height"], sent["limits"], sent["error"]) == (3, 2, [0, 10], .5)
    assert (sent["unit"], sent["name"], sent["skip"]) == ("</script>", "sea", 1)
    steps = np.frombuffer(base64.b64decode(sent["values"]), "<u2")
    assert steps[4] == 65535
    values = sent["low"]+(sent["high"]-sent["low"])*steps/65534
    assert np.delete(values, 4) == pytest.approx([1, 2, 3, 4, 7], abs=1e-4)
    long = given(hv.studio(np.arange(30000.).reshape(3000, 10), path=tmp_path/"long.html"))
    assert (long["width"], long["height"], long["skip"]) == (4, 1000, 3)


@design
@pytest.mark.parametrize("data, options", [
    (None, {"unit": "K"}), ([1, 2], {}), ([[1, 2], [3, 4]], {"limits": (3, 1)}), ([[1, 2], [3, 4]], {"limits": 3}),
    ([[1, 2], [3, 4]], {"error": 0}), ([[float("nan")]*2]*2, {}), (None, {"path": "studio.txt"}),
])
def test_invalid_requests(data, options):
    with pytest.raises(ValueError):
        hv.studio(data, **options)


@pytest.fixture(scope="module")
def page():
    script = Path(__file__).with_name("studio.js")
    run = subprocess.run(["node", str(script), str(_studio.PAGE)], input=json.dumps({"specs": SPECS, "colors": COLORS, "numbers": NUMBERS}),
                         capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


@node
@design
def test_page_uses_the_same_color_model(page):
    import numpy as np
    from huevat import _cam16 as cam
    assert np.array(page["ucs"]) == pytest.approx(cam.from_srgb(np.array(COLORS)), abs=1e-8)
    assert np.array(page["seen"]) == pytest.approx(np.array([hv.simulate(c, "deutan") for c in COLORS]), abs=1e-12)
    assert page["numbers"] == [json.dumps(v) for v in NUMBERS]
    assert page["hash"] == hashlib.sha256(("huevat “studio” "*9).encode()).hexdigest()


@node
@design
@pytest.mark.parametrize("index", range(5))
def test_page_designs_load_and_match_python(page, index):
    """Both solvers minimize the same thing, and the page's checks agree with huevat's."""
    import numpy as np
    from huevat import _cam16 as cam
    spec, made = SPECS[index], page["maps"][index]
    design = hv.load(made["python"])
    missed = [f"{w['check']} ({', '.join(w['conditions'])})" for w in design.report["color_vision_warnings"]]
    assert sorted(missed) == sorted(made["warnings"])
    assert hv.smallest_change(design, limits=(0, 1)) == pytest.approx(made["change"], rel=1e-3)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", hv.ColorVisionWarning)
        same = (hv.sequential(spec["colors"], background=spec["background"]) if spec["family"] == "sequential"
                else hv.diverging(spec["low"], spec["high"], background=spec["background"]))
    ucs = [cam.from_srgb(np.array([g.at(i/64) for i in range(65)])) for g in (design, same, hv.load(made["again"], validate=False))]
    assert np.linalg.norm(ucs[0]-ucs[1], axis=1).max() < .1
    assert np.linalg.norm(ucs[0]-ucs[2], axis=1).max() < .1


@node
def test_page_refuses_what_cannot_work(page):
    assert "differ more in lightness" in page["maps"][5]["refused"]


@node
@design
def test_julia_file(page):
    tomllib = pytest.importorskip("tomllib")
    data, design = tomllib.loads(page["maps"][1]["julia"]), hv.load(page["maps"][1]["python"], validate=False)
    entry = data["maps"]["mine"]
    assert data["format"] == "huevat-julia-v1" and entry["kind"] == "sequential" and entry["color_vision_warnings"]
    for t in (0, 64, 200, 256):
        assert entry["colors"][t] == pytest.approx(design.at(t/256), abs=1e-5)


@node
@design
@pytest.mark.parametrize("index", (0, 1))
def test_reversed_maps(page, index):
    """The Reverse button gives the same map backwards, on light and on dark backgrounds."""
    tomllib = pytest.importorskip("tomllib")
    made = page["maps"][index]
    plain, flipped = hv.load(made["again"], validate=False), hv.load(made["flipped"]["python"])
    colors = tomllib.loads(made["flipped"]["julia"])["maps"]["mine"]["colors"]
    for i in (0, 40, 128, 256):
        assert flipped.at(i/256) == pytest.approx(plain.at(1-i/256), abs=1e-9)
        assert colors[i] == pytest.approx(flipped.at(i/256), abs=1e-5)
