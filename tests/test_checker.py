import importlib.util

import pytest

import huevat as hv

pytestmark = pytest.mark.skipif(importlib.util.find_spec("colorspacious") is None, reason="requires huevat[design]")
np = pytest.importorskip("numpy")
has_mpl = importlib.util.find_spec("matplotlib") is not None
mpl = pytest.mark.skipif(not has_mpl, reason="requires matplotlib")


def check(*args, **kwargs):
    from huevat.checker import check as run
    return run(*args, **kwargs)


@mpl
@pytest.mark.parametrize("name,kind,verdict", [("viridis", "sequential", "passes"), ("cividis", "sequential", "passes"),
                                               ("jet", "sequential", "fails"), ("RdBu", "diverging", "warns"),
                                               ("twilight", "cyclic", "warns"), ("hsv", "cyclic", "fails")])
def test_known_maps(name, kind, verdict):
    report = check(name)
    assert (report["kind"], report["verdict"], report["kind_guessed"]) == (kind, verdict, True)
    assert report.passed == (verdict == "passes")
    assert bool(report["misses"]) == (verdict != "passes")


@mpl
def test_jet_reasons_and_text():
    report = check("jet")
    assert report["results"]["Order is clear"]["normal"] is False
    assert report["results"]["Order is clear"]["grayscale"] is False
    text = str(report)
    assert "FAILS for normal vision" in text and "lightness_order" in text and "guessed" in text


@pytest.mark.parametrize("background", ["light", "dark"])
def test_named_gradients_pass(background):
    for name in hv.gradient_names():
        ordered = hv.gradient_info(name)["family"] == "sequential"
        expected = "passes" if ordered and name not in ("nebula", "jawbreaker") else "warns"
        assert check(hv.gradient(name, background=background))["verdict"] == expected, name


def test_generated_maps():
    from huevat import uniform
    report = check(uniform.sequential("#8c2d04"))
    assert report.passed and report["step_variation"]["CAM16-UCS"]["normal"] < .01 and not report["kind_guessed"]
    assert check(uniform.cyclic()).passed
    two = check(uniform.cyclic(cycles=2))
    assert two["kind"] == "cyclic" and two["verdict"] == "warns"
    assert two["results"]["Distant phases look different"]["grayscale"] is None


def test_input_forms_agree():
    gradient = hv.sequential()
    rgb = [gradient.at(i/256) for i in range(257)]
    direct, array = check(gradient), check(np.array(rgb))
    rgba = check(np.column_stack([rgb, np.ones(257)]))
    assert direct["results"] == array["results"] == rgba["results"]
    assert check([hv.to_hex(c) for c in rgb])["verdict"] == direct["verdict"]


def test_broken_loop_and_wrong_kind():
    ramp = np.repeat(np.linspace(.1, .9, 64)[:, None], 3, axis=1)
    report = check(ramp, kind="cyclic")
    assert report["results"]["Ends join"]["normal"] is False and not report["kind_guessed"]
    assert check(np.full((32, 3), .5))["verdict"] == "fails"


@pytest.mark.parametrize("bad", [[[0, 0, 0]]*4, [[2., 0, 0]]*32, [[float("nan"), 0, 0]]*32, [0.]*32, "no-such-map"])
def test_invalid_inputs(bad):
    if isinstance(bad, str) and not has_mpl:
        pytest.skip("requires matplotlib")
    with pytest.raises(ValueError):
        check(bad)


def test_palettes_and_kinds_are_rejected():
    with pytest.raises(ValueError, match="categorical"):
        check(hv.categorical(6))
    with pytest.raises(ValueError, match="kind"):
        check(hv.sequential(), kind="rainbow")


@mpl
@pytest.mark.parametrize("name", ["viridis", "RdBu", "twilight"])
def test_plot(name, tmp_path):
    path = tmp_path/"check.png"
    check(name).plot().savefig(path)
    assert path.stat().st_size > 10000
