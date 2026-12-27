"""Constant-speed diverging maps: symmetry, neutral, blocking checks and warnings."""
import warnings

import pytest

import huevat as hv
from huevat import uniform

np = pytest.importorskip("numpy")
pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
from huevat import _cam16 as cam  # noqa: E402
from huevat._paths_design import ColorVisionWarning  # noqa: E402


def build(*colors, **options):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ColorVisionWarning)
        return uniform.diverging(*colors, **options)


@pytest.mark.parametrize("colors", [("#0072b2", "#d55e00"), ("#2166ac", "#b2182b"), ("#762a83", "#1b7837")])
@pytest.mark.parametrize("center", ["light", "dark"])
def test_mirrored_even_arms_with_exact_neutral(colors, center):
    g = build(*colors, center=center)
    assert g.report.screen_pass and np.ptp(g.at(.5)) < 1e-6
    t = np.linspace(0, .5, 90)
    left, right = (cam.from_srgb(np.array([g.at(v) for v in side])) for side in (.5-t, .5+t))
    assert left[:, 0] == pytest.approx(right[:, 0], abs=.05)
    radii = [np.linalg.norm(arm-arm[0], axis=1) for arm in (left, right)]
    assert radii[0] == pytest.approx(radii[1], abs=.05)
    for arm, color in zip((left, right), colors):
        steps = np.linalg.norm(np.diff(arm, axis=0), axis=1)
        assert steps.std()/steps.mean() < .01
        (a, b), (c, d) = arm[-1, 1:], cam.from_srgb(np.array(hv.from_hex(color)))[1:]
        assert abs(np.degrees(np.arctan2(a*d-b*c, a*c+b*d))) < .1


def test_color_vision_misses_warn_and_are_recorded():
    with pytest.warns(ColorVisionWarning, match="protan"):
        g = uniform.diverging("#0072b2", "#d55e00")
    listed = {(w["check"], c) for w in g.report["color_vision_warnings"] for c in w["conditions"]}
    failed = {(c["name"].rsplit("/", 1)[-1], c["condition"]) for c in g.report["checks"] if not c["passed"]}
    assert listed == failed and "normal" not in {c for _, c in listed}
    assert not g.report["color_vision_safe"]


def test_normal_vision_failure_blocks():
    with pytest.raises(hv.SearchExhaustedError, match="normal vision") as caught:
        uniform.diverging("#0072b2", "#009e73")
    assert not caught.value.report.screen_pass


def test_center_follows_background():
    assert sum(build(background="light").at(.5)) > sum(build(background="light").at(0))
    assert sum(build(background="dark").at(.5)) < sum(build(background="dark").at(0))


def test_bins_reversal_adapters_and_saving():
    g = build()
    bins = g.discrete()
    assert len(bins) == 9 and bins[4] == hv.to_hex(g.at(.5)) and not bins.report["color_vision_safe"]
    assert g.reversed().discrete().colors == bins.colors[::-1]
    with pytest.raises(hv.QualityError):
        g.discrete(64)
    pytest.importorskip("matplotlib")
    from huevat.adapters import matplotlib as hmpl
    hmpl.colormap(g), hmpl.colormap(bins)
    restored = hv.load(hv.export(g))
    assert restored.at(.3) == g.at(.3) and restored.discrete().colors == bins.colors


@pytest.mark.parametrize("arguments", [("red", "#d55e00"), ("#808080", "#d55e00")])
def test_invalid_colors(arguments):
    with pytest.raises(ValueError):
        uniform.diverging(*arguments)


def test_invalid_center():
    with pytest.raises(ValueError):
        uniform.diverging(center="gray")
