"""Phase maps: closure, evenness, distant-phase separation, adapters, complex values."""
import math

import pytest

import huevat as hv
from huevat import uniform

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")


@pytest.mark.parametrize("cycles", [1, 2])
@pytest.mark.parametrize("color", [None, "#0072b2", "#d55e00"])
def test_closed_even_and_lightest_at_zero(color, cycles):
    from huevat import _cam16 as cam
    g = uniform.cyclic(color, cycles=cycles)
    assert g.report.screen_pass and g.family == "cyclic"
    assert g.at(0) == pytest.approx(g.at(1), abs=1e-9)
    # An offset grid that the construction never sampled, crossing the wrap.
    ucs = cam.from_srgb(np.array([g.at((i+.37)/301 % 1) for i in range(302)]))
    steps = np.linalg.norm(np.diff(ucs, axis=0), axis=1)
    assert steps.std()/steps.mean() < .01
    J = [cam.from_srgb(np.array(g.at_phase(p)))[0] for p in (0, math.pi/2, math.pi)]
    assert J[0] > J[1] and (J[1] > J[2] if cycles == 1 else J[2] > J[1])
    if color:
        a, b = cam.from_srgb(np.array([g.at_phase(math.pi/2), hv.from_hex(color)]))[:, 1:]
        assert abs(a[0]*b[1]-a[1]*b[0])/np.hypot(*a)/np.hypot(*b) < .01 and a@b > 0


def test_color_vision_claim_differs_by_cycles():
    assert uniform.cyclic().report["color_vision_safe"]
    assert not uniform.cyclic(cycles=2).report["color_vision_safe"]


def test_failing_hue_is_reported():
    with pytest.raises(hv.SearchExhaustedError, match="tritan") as caught:
        uniform.cyclic("#2ca02c")
    assert not caught.value.report["screen_pass"]
    assert uniform.cyclic("#2ca02c", cycles=2).report.screen_pass


def test_wrapping_reversal_and_bins():
    g = uniform.cyclic()
    assert g.at_phase(.4) == pytest.approx(g.at_phase(.4-6*math.pi), abs=1e-9)
    assert g.reversed().at_phase(.4) == pytest.approx(g.at_phase(-.4), abs=1e-9)
    bins = g.discrete()
    assert len(set(bins)) == 8 and bins[0] == hv.to_hex(g.at(1/16))
    assert g.reversed().discrete(6).colors == g.discrete(6).colors[::-1]
    with pytest.raises(hv.QualityError):
        g.discrete(200)


def test_adapters_keep_the_ends_equal():
    pytest.importorskip("matplotlib")
    from huevat.adapters import matplotlib as hmpl
    cmap = hmpl.colormap(uniform.cyclic())
    assert cmap(0.) == pytest.approx(cmap(1.), abs=1e-9)
    assert len(hmpl.colormap(uniform.cyclic().discrete(6)).colors) == 6


def test_phase_magnitude_is_an_isometry():
    from huevat import _cam16 as cam
    rng = np.random.default_rng(3)
    z = np.sqrt(rng.random(400))*np.exp(2j*np.pi*rng.random(400))
    ucs = cam.from_srgb(uniform.phase_magnitude(np.angle(z), np.abs(z)))
    ratio = np.linalg.norm(ucs[::2]-ucs[1::2], axis=1)/np.abs(z[::2]-z[1::2])
    assert ratio == pytest.approx(np.full(200, ratio[0]), rel=1e-9)
    gray = uniform.phase_magnitude(1., 0.)
    assert np.ptp(gray) < 1e-9


def test_phase_magnitude_missing_values_and_key():
    rgb = uniform.phase_magnitude(np.ma.masked_array([0., 1., np.nan], [True, False, False]), .5, bad="#000000")
    assert rgb.shape == (3, 3) and not rgb[0].any() and rgb[1].any() and not rgb[2].any()
    key = uniform.phase_magnitude_key(65)
    assert key.shape == (65, 65, 4) and key[0, 0, 3] == 0
    assert key[32, 64, :3] == pytest.approx(uniform.phase_magnitude(0., 1.))
    with pytest.raises(ValueError):
        uniform.phase_magnitude(0., 1.2)


@pytest.mark.parametrize("arguments", [{"cycles": 0}, {"cycles": 3}, {"cycles": True}, {"color": "reddish"},
                                       {"color": "#808080"}, {"background": "bluish"}])
def test_invalid_requests(arguments):
    with pytest.raises(ValueError):
        uniform.cyclic(**arguments)


@pytest.mark.parametrize("cycles", [1, 2])
def test_saved_phase_map_loads(cycles):
    pytest.importorskip("colorspacious")
    g = uniform.cyclic(cycles=cycles)
    loaded = hv.load(hv.export(g))
    assert loaded.at_phase(1.) == g.at_phase(1.)
    assert loaded.report["color_vision_safe"] == (cycles == 1)
