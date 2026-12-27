"""Maps from requirements: delivered ranges, blame, and suggestions that work."""
import json
import warnings

import pytest

import huevat as hv
from huevat import uniform

np = pytest.importorskip("numpy")
pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
from huevat import _cam16 as cam  # noqa: E402
from huevat._paths_design import ColorVisionWarning  # noqa: E402
from huevat.designer import RequirementError, design  # noqa: E402


def build(*arguments, **options):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ColorVisionWarning)
        return design(*arguments, **options)


def lightness(gradient):
    return cam.from_srgb(np.array([gradient.at(i/256) for i in range(257)]))[:, 0]


@pytest.mark.parametrize("kind, colors, span, options", [
    ("sequential", ["#0072b2"], (20, 90), {}), ("sequential", ["#8c2d04"], (30, 85), {"background": "dark"}),
    ("sequential", ["#7f7f7f"], (10, 95), {}), ("diverging", [], (45, 90), {}),
    ("diverging", ["#2166ac", "#b2182b"], (18, 70), {"background": "dark"}),
    ("cyclic", [], (20, 85), {}), ("cyclic", ["#0072b2"], (30, 85), {}), ("cyclic", [], (45, 65), {"cycles": 2})])
def test_range_is_delivered_with_even_steps(kind, colors, span, options):
    d = build(kind, *colors, lightness=span, **options)
    J = lightness(d.map)
    assert (J.min(), J.max()) == pytest.approx(span, abs=.5)
    assert d.map.report.screen_pass and d.evidence["verdict"] != "fails"
    rgb = np.array([d.map.at(i/256) for i in range(257)])
    for part in (rgb[:129], rgb[128:]):
        steps = np.linalg.norm(np.diff(cam.from_srgb(part), axis=0), axis=1)
        assert steps.std()/steps.mean() < .01
    assert f"{span[0]} to {span[1]}" in str(d)


def test_without_a_range_the_map_is_the_uniform_one():
    assert build("sequential", "#8c2d04").map.to_json() == uniform.sequential("#8c2d04").to_json()
    assert build("cyclic").map.at(.3) == uniform.cyclic().at(.3)


def test_background_sets_direction_and_center():
    light, dark = (lightness(build("sequential", "#8c2d04", lightness=(20, 90), background=b).map) for b in ("light", "#101010"))
    assert light[0] > light[-1] and dark[0] < dark[-1]
    assert lightness(build("diverging", lightness=(45, 90)).map)[128] == pytest.approx(90, abs=.1)
    assert lightness(build("diverging", lightness=(18, 70), center="dark").map)[128] == pytest.approx(18, abs=.1)


@pytest.mark.parametrize("arguments, span, reason", [
    (("sequential", "#8c2d04"), (45, 95), "has lightness"), (("sequential", "#8c2d04"), (25, 60), "too narrow"),
    (("sequential", "#e6b800"), (40, 70), "has lightness 79.3"), (("diverging",), (20, 95), "too much alike"), (("cyclic",), (45, 60), "distant phases"),
    (("cyclic",), (0, 100), "fits inside sRGB")])
def test_range_at_fault_comes_with_working_suggestions(arguments, span, reason):
    with pytest.raises(RequirementError, match=reason) as caught:
        design(*arguments, lightness=span)
    error = caught.value
    assert error.requirement == "lightness" and error.suggestions
    assert error.report["unmet_requirement"] == "lightness" and not error.report.screen_pass
    json.dumps(error.report.to_dict())
    for suggestion in error.suggestions:
        assert suggestion["lightness"] != span
        build(*arguments, **suggestion)


def test_color_at_fault():
    with pytest.raises(RequirementError, match="closest color") as caught:
        design("sequential", "#ff0000")
    assert caught.value.requirement == "color"
    build("sequential", "#ff0000", **caught.value.suggestions[0])
    with pytest.raises(RequirementError, match="own lightness range too") as caught:
        design("diverging", "#0072b2", "#009e73", lightness=(40, 95))
    assert caught.value.requirement == "color" and not caught.value.suggestions


@pytest.mark.parametrize("color", ["#2ca02c", "#d6278a", "#009e9e"])
def test_phase_hues_whose_largest_loop_fails(color):
    for span in (None, (30, 90)):
        d = design("cyclic", color, lightness=span)
        assert d.map.report["color_vision_safe"] and d.evidence["verdict"] == "passes"
        (a, b), (c, e) = cam.from_srgb(np.array(d.map.at_phase(np.pi/2)))[1:], cam.from_srgb(np.array(hv.from_hex(color)))[1:]
        assert abs(np.degrees(np.arctan2(a*e-b*c, a*c+b*e))) < 1


def test_color_vision_misses_warn_once():
    with pytest.warns(ColorVisionWarning) as record:
        d = design("diverging", lightness=(45, 90))
    assert len(record) == 1 and d.evidence["verdict"] == "warns"


def test_saving_and_plotting():
    d = build("sequential", "#8c2d04", lightness=(20, 90))
    assert hv.load(d.map.to_json()).at(.3) == d.map.at(.3)
    pytest.importorskip("matplotlib")
    from huevat.adapters import matplotlib as hmpl
    hmpl.colormap(d.map)


@pytest.mark.parametrize("arguments, options", [
    (("rainbow", "#0072b2"), {}), (("sequential",), {}), (("diverging", "#0072b2"), {}),
    (("cyclic", "#0072b2", "#d55e00"), {}), (("sequential", "bluish"), {}),
    (("sequential", "#0072b2"), {"lightness": 50}), (("sequential", "#0072b2"), {"lightness": (90, 20)}),
    (("sequential", "#0072b2"), {"lightness": (-1, 90)}), (("sequential", "#0072b2"), {"lightness": (float("nan"), 90)}),
    (("sequential", "#0072b2"), {"background": "bluish"}), (("sequential", "#0072b2"), {"center": "light"}),
    (("sequential", "#0072b2"), {"cycles": 2}), (("cyclic",), {"cycles": 3}), (("sequential", "#0072b2"), {"color_tolerance": 0})])
def test_invalid_requests(arguments, options):
    with pytest.raises(ValueError) as caught:
        design(*arguments, **options)
    assert not isinstance(caught.value, RequirementError)
