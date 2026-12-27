"""Colors chosen from a measurement error: how many, where the edges fall, and what they promise."""
import math

import pytest

import huevat as hv
from huevat.binning import least_width, most_bins, shares

np = pytest.importorskip("numpy")
pytest.importorskip("scipy"), pytest.importorskip("colorspacious")


def test_bins_are_as_narrow_as_the_error_allows():
    b = hv.bins(cmap="cobalt", limits=(270, 310), error=1.2, unit="K", round_edges=False)
    assert least_width(.95) == pytest.approx(2.7718, abs=1e-4)      # the repeatability limit, 1.96 times the root of 2
    assert b["least_width"] == pytest.approx(3.326, abs=1e-3) and b["count"] == 12 == int(40/b["least_width"])
    assert b.edges[0] == 270 and b.edges[-1] == 310 and b["width"] >= b["least_width"]
    assert b["limited_by"] == "error" and b.palette.colors == hv.gradient("cobalt").discrete(12).colors


def test_edges_are_round_and_cover_the_limits():
    b = hv.bins(cmap="cobalt", limits=(270, 310), error=1.2)
    assert b.edges == tuple(range(268, 313, 4)) and b["confidence_reached"] > .98
    assert hv.bins(limits=(.00012, .00093), error=.00004).edges[:4] == (0, .00015, .0003, .00045)
    for low, high, error in ((0, 1, .1), (-3.7, 12.9, .8), (1e6, 1e6+1, .1), (-5e-9, 2e-8, 1e-9), (0, 1e5, 10)):
        b = hv.bins(limits=(low, high), error=error)
        steps = np.diff(b.edges)
        assert steps == pytest.approx([b["width"]]*b["count"], rel=1e-6)
        assert b["least_width"] <= b["width"]*(1+1e-9)
        assert low-b["width"] < b.edges[0] <= low and high <= b.edges[-1] < high+b["width"]


def test_the_center_gets_a_bin_and_sides_match():
    b = hv.bins(limits=(-3, 8), center=0, error=.5)
    assert b["name"] == "balance_deep" and b["count"] % 2 == 1
    assert b.edges == tuple(-e for e in b.edges[::-1]) and b.edges[-1] >= 8
    assert b.palette[b["count"]//2] == hv.to_hex(hv.gradient("balance_deep").at(.5))
    off = hv.bins(cmap="balance", limits=(250, 310), center=273.15, error=2)
    assert (off.edges[0]+off.edges[-1])/2 == pytest.approx(273.15)


def test_a_map_with_too_few_colors_limits_the_bins():
    b = hv.bins(cmap="balance", limits=(-1, 1), center=0, error=.001)
    assert b["limited_by"] == "colors" and b["count"] <= 9 < b["allowed_by_error"]
    assert "smooth map would show more" in str(b)
    assert most_bins(hv.gradient("balance")) == 9 and most_bins(hv.gradient("cobalt")) == 17


@pytest.mark.parametrize("confidence", [.8, .95, .99])
def test_simulated_measurements_keep_the_promises(confidence):
    """Measure the same true values twice, and compare the colors with what the report says."""
    b = hv.bins(cmap="cobalt", limits=(0, 10), error=.5, confidence=confidence, round_edges=False)
    rng = np.random.default_rng(1)
    true = rng.uniform(b.edges[2], b.edges[-3], 400_000)
    first, second = (np.digitize(true+rng.normal(0, .5, true.shape), b.edges) for _ in range(2))
    assert (np.abs(first-second) >= 2).mean() < 1-b["confidence_reached"]
    assert (first == np.digitize(true, b.edges)).mean() == pytest.approx(b["share_right"], abs=.005)
    assert (np.abs(first-np.digitize(true, b.edges)) <= 1).mean() == pytest.approx(b["share_within_one"], abs=.002)
    assert shares(1e3) == pytest.approx((1, 1), abs=1e-3)


def test_phase_bins_cover_one_turn():
    b = hv.bins(cmap=hv.cyclic(), error=.2)
    assert b["count"] == 11 and b.edges[0] == -math.pi and b.edges[-1] == math.pi
    assert b.palette.colors == hv.cyclic().discrete(11).colors
    degrees = hv.bins(cmap=hv.cyclic(), error=12, limits=(0, 360))
    pytest.importorskip("matplotlib")
    assert degrees.norm()(370) == pytest.approx(10/360)


def test_any_colormap_and_the_range_of_the_data():
    pytest.importorskip("matplotlib")
    data = np.ma.masked_greater(np.array([[0., 4, 9], [np.nan, 5, 99]]), 50)
    b = hv.bins(data, "viridis", error=.5)
    assert b["limits"] == (0, 9) and b["name"] == "viridis" and b.colors[0] == "#440154"
    assert hv.bins(data, "RdBu", error=.5, center=4)["count"] % 2 == 1
    assert "outside" in " ".join(hv.bins(data, error=.5, limits=(3, 6))["notes"])
    assert hv.bins(cmap="ember_r", limits=(0, 9), error=np.float32(.5)).colors == hv.bins(cmap="huevat.ember", limits=(0, 9), error=.5).colors[::-1]


def test_it_draws_in_matplotlib_and_plotly():
    mpl = pytest.importorskip("matplotlib")
    from matplotlib.figure import Figure
    b = hv.bins(limits=(0, 10), error=.5, cmap="kiln")
    values = np.array([[.1, 3.3, 5.1, 9.9]])
    image = Figure().subplots().pcolormesh(values, cmap=b.palette, norm=b.norm())
    for value, color in zip(values[0], image.to_rgba(values[0])):
        assert mpl.colors.to_hex(color) == b.colors[np.digitize(value, b.edges)-1]
    pytest.importorskip("plotly")
    from huevat.adapters import plotly as hplotly
    axis = hplotly.discrete_coloraxis(b.palette, b.edges)
    assert axis["cmin"] == b.edges[0] and axis["cmax"] == b.edges[-1]


def test_the_palette_can_be_saved(tmp_path):
    b = hv.bins(cmap="kiln", limits=(0, 60), error=2)
    assert hv.load(hv.save(b.palette, tmp_path/"rain.json")).colors == b.colors


@pytest.mark.parametrize("change, words", [
    (dict(error=0), "error must be positive"), (dict(error=float("nan")), "error must be finite"),
    (dict(error=.6), "too large for this range"), (dict(limits=(1, 0)), "low to high"), (dict(limits=5), "two numbers"),
    (dict(limits=None), "Supply data"), (dict(confidence=1), "confidence"), (dict(unit=3), "unit"),
    (dict(cmap="balance"), "diverging map"), (dict(center=.5, cmap="cobalt"), "no center"), (dict(cmap="huevat.nope"), "nope"),
    (dict(cmap=hv.categorical(5)), "continuous"), (dict(round_edges=1), "round_edges"),
])
def test_unclear_requests_are_refused(change, words):
    with pytest.raises(ValueError, match=words):
        hv.bins(**{"limits": (0, 1), "error": .05, **change})
