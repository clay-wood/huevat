"""Constant-speed gradients: model references, construction guarantees, reuse."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

import huevat as hv
from huevat import uniform


def test_import_needs_no_optional_packages():
    code = "import sys; from huevat import uniform; assert not {'numpy', 'scipy', 'colorspacious'} & set(sys.modules)"
    subprocess.run([sys.executable, "-c", code], check=True)


def test_ciede2000_published_pairs():
    np = pytest.importorskip("numpy")
    from huevat._cam16 import ciede2000
    # Sharma, Wu and Dalal (2005), table 1, pairs 1, 7, 9, 14, 17, 25 and 34.
    first = [[50, 2.6772, -79.7751], [50, 0, 0], [50, 2.49, -.001], [50, -.001, 2.49], [50, 2.5, 0],
             [60.2574, -34.0099, 36.2677], [2.0776, .0795, -1.135]]
    second = [[50, 0, -82.7485], [50, -1, 2], [50, -2.49, .0009], [50, .0009, -2.49], [73, 25, -18],
              [60.4626, -34.1751, 39.4387], [.9033, -.0636, -.5514]]
    expected = [2.0425, 2.3669, 7.1792, 4.8045, 27.1492, 1.2644, .9082]
    assert ciede2000(np.array(first), np.array(second)) == pytest.approx(expected, abs=1e-4)


def test_cam16_reference_and_inverse():
    np = pytest.importorskip("numpy")
    from huevat import _cam16 as cam
    # Computed with colour-science 0.4.7 under the same viewing conditions (discount_illuminant=True).
    assert cam.from_srgb(np.array(hv.from_hex("#0072b2"))) == pytest.approx([47.81357548, -9.06062756, -23.77988047], abs=1e-6)
    assert cam.from_srgb(np.array([1., 0, 0])) == pytest.approx([59.19259562, 41.12585868, 21.18119186], abs=1e-6)
    assert np.abs(cam.from_srgb(np.full((1, 3), .5))[0, 1:]).max() < 1e-9
    rgb = np.random.default_rng(1).random((500, 3))
    assert np.abs(cam.to_linear(cam.from_srgb(rgb))-cam.linearize(rgb)).max() < 1e-10


@pytest.mark.parametrize("color", ["#8c2d04", "#2ca02c", "#e6b800", "#0072b2", "#762a83", "#7f7f7f"])
def test_even_steps_through_the_requested_color(color):
    pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
    g = uniform.sequential(color)
    result = g.report["uniformity"]
    assert g.report.screen_pass
    assert result["cam16_ucs_distance"] < 1
    assert hv.to_hex(g.reversed().at(result["parameter"])) == result["produced"]
    arm = uniform.measure(g)["arms"][0]
    assert arm["cam16_ucs"]["step_cv"] < .01 and arm["lightness_deviation"] < .1
    assert arm["ciede2000"]["step_cv"] < .25


def test_background_sets_direction_and_design_survives_saving():
    pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
    light, dark = uniform.sequential("#1f77b4"), uniform.sequential("#1F77B4", background="dark")
    assert sum(light.at(0)) > sum(light.at(1)) and light.at(0) == dark.at(1)
    restored = hv.load(hv.export(light))
    assert restored.report.screen_pass and restored.at(.3) == light.at(.3)
    assert len(light.discrete()) == 9


def test_saved_design_with_uneven_steps_is_rejected():
    pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
    from huevat.gradients import fingerprint
    # A 0.1.0 gradient relabeled as constant-speed must fail the evenness check.
    old = json.loads(Path(__file__).with_name("saved-0.1.0.json").read_text(encoding="utf-8"))
    envelope = old["files"]["recipe"]
    envelope["recipe"]["identifier"] = "uniform-v1"
    envelope["sha256"] = fingerprint(envelope["recipe"])
    with pytest.raises(hv.QualityError) as caught:
        hv.load(envelope)
    assert "uniform/cam16_step_cv" in {c["name"] for c in caught.value.report["checks"] if not c["passed"]}


def test_measure_reports_each_diverging_arm():
    pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
    assert len(uniform.measure(hv.diverging())["arms"]) == 2
    old = json.loads(Path(__file__).with_name("saved-0.1.0.json").read_text(encoding="utf-8"))["files"]
    assert len(uniform.measure(hv.load(old["multihue"]))["arms"]) == 1
    assert len(uniform.measure(hv.load(old["spectral"]))["arms"]) == 2


@pytest.mark.parametrize("color, background", [("reddish", "light"), ("#12345", "light"), ("#123456", "bluish")])
def test_invalid_requests(color, background):
    with pytest.raises(ValueError):
        uniform.sequential(color, background=background)
