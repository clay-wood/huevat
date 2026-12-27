"""Maps through several colors: even steps, nearness, warnings, saving and errors."""
import warnings

import pytest

import huevat as hv

np = pytest.importorskip("numpy")
pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
from huevat import _cam16 as cam  # noqa: E402

RAMP = ["#1a132c", "#066fa3", "#56e243", "#f5fe98"]
LOW, HIGH = ["#95c5cb", "#239bc5", "#0365bb", "#0703c7"], ["#d2b784", "#c6792a", "#ac3806", "#770325"]


def path(g, start=0., stop=1., n=257):
    return cam.from_srgb(np.array([g.at(t) for t in np.linspace(start, stop, n)]))


@pytest.fixture(scope="module")
def maps():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", hv.ColorVisionWarning)
        return hv.sequential(RAMP), hv.diverging(LOW, HIGH)


def test_steps_are_even_and_colors_are_near(maps):
    ramp, signed = maps
    for points in (path(ramp), path(signed, .5, 0), path(signed, .5, 1)):
        steps = np.linalg.norm(np.diff(points, axis=0), axis=1)
        assert steps.std()/steps.mean() < .01
        assert np.abs(np.diff(points[:, 0], 2)).max() < .1
    for g, colors in ((ramp, RAMP), (signed, LOW+HIGH)):
        listed = {c["color"]: c["distance"] for c in g.report["colors"]}
        assert set(listed) == set(colors) and max(listed.values()) < 5
        for color, distance in listed.items():
            to = np.linalg.norm(path(g, n=1025)-cam.from_srgb(np.array(hv.from_hex(color))), axis=1).min()
            assert to == pytest.approx(distance, abs=.05)
    assert np.ptp(signed.at(.5)) < 1e-6


def test_background_and_order(maps):
    assert sum(maps[0].at(0)) > sum(maps[0].at(1))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", hv.ColorVisionWarning)
        dark = hv.sequential(RAMP[::-1], background="dark")
    for t in (0, .3, 1):
        assert dark.at(t) == pytest.approx(maps[0].at(1-t), abs=1e-9)


def test_color_vision_misses_warn():
    with pytest.warns(hv.ColorVisionWarning, match="protan"):
        g = hv.sequential("#121728 #172aaa #9003e3 #de59af #fda697 #f9f8c8".split())
    assert g.report.screen_pass and not g.report["color_vision_safe"]
    assert "normal" not in {c for w in g.report["color_vision_warnings"] for c in w["conditions"]}


def test_save_load_check_and_discrete(maps):
    for g in maps:
        back = hv.load(hv.export(g))
        assert type(back) is type(g) and back.at(.3) == g.at(.3)
        assert back.reversed().at(.3) == pytest.approx(g.at(.7), abs=1e-9)
        assert back.discrete().colors == g.discrete().colors
        assert hv.check(g)["step_variation"]["CAM16-UCS"]["normal"] < .01


@pytest.mark.parametrize("call, message", [
    (lambda: hv.sequential(["#0072b2"]), "2 to 16"),
    (lambda: hv.sequential(["#0072b2", "reddish"]), "not a color"),
    (lambda: hv.sequential(["#0072b2", "#0072b3"]), "lightness"),
    (lambda: hv.diverging(["#0072b2"], "#b2182b"), "both"),
    (lambda: hv.diverging([], ["#b2182b"]), "1 to 16"),
    (lambda: hv.diverging(["#58c8ff"], ["#ff9d79"], center="light"), "darker"),
])
def test_invalid_colors(call, message):
    with pytest.raises(ValueError, match=message):
        call()
