"""The color error budget: smallest visible changes, hidden detail, and designs that must show a change."""
import warnings

import pytest

import huevat as hv

np = pytest.importorskip("numpy")
pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
from huevat import _cam16 as cam  # noqa: E402
from huevat.designer import RequirementError  # noqa: E402

LIMITS = (270., 310.)


def field(ripple, noise=.02):
    """A slope with a smooth hill, and ripples in the right half."""
    y, x = np.mgrid[0:120, 0:180]/120
    hill = 3*np.exp(-((x-.4)**2+(y-.5)**2)/.08)
    ripples = ripple*np.sin(60*x+40*y)*(x > .8)
    return 285+4*y+hill+ripples+np.random.default_rng(0).normal(0, noise, x.shape)


def test_an_even_map_has_one_smallest_change_and_it_is_the_length_over_the_range():
    g = hv.gradient("cobalt")
    path = cam.from_srgb(np.array([g.at(i/1024) for i in range(1025)]))
    length = np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
    assert hv.smallest_change(g, LIMITS) == pytest.approx(40/length, rel=.01)
    assert hv.smallest_change(g, LIMITS, threshold=2) == pytest.approx(80/length, rel=.02)
    normal = hv.preview(field(0), g, limits=LIMITS)["vision"]["normal"]
    assert normal["worst"] < 1.02*normal["typical"]
    # Two values that far apart do differ by the threshold.
    t = hv.smallest_change(g, (0, 1))
    assert np.linalg.norm(np.diff(cam.from_srgb(np.array([g.at(.4), g.at(.4+t)])), axis=0)) == pytest.approx(1, abs=.03)


def test_uneven_maps_show_their_worst_part():
    pytest.importorskip("matplotlib")
    report = hv.preview(field(0), "jet", limits=LIMITS)
    assert report["vision"]["normal"]["worst"] > 3*report.smallest_change
    assert "worst part" in str(report)


def test_center_scales_each_side():
    g = hv.gradient("balance_deep")
    report = hv.preview(field(0)-287, g, limits=(-2, 8), center=0)
    values, change = np.array(report["values"]), np.array(report["vision"]["normal"]["change"])
    assert np.median(change[values > 1]) == pytest.approx(4*np.median(change[values < -.25]), rel=.05)
    assert hv.preview(field(0)-287, g, center=0)["limits"] == pytest.approx((-np.abs(field(0)-287).max(), np.abs(field(0)-287).max()))


def test_hidden_detail_is_found_where_it_is():
    faint, strong, none = (hv.preview(field(r), "huevat.cobalt", limits=LIMITS, error=.02) for r in (.15, 2, 0))
    assert faint["hidden_share"] == 1 and faint.hidden[:, 110:].sum() > 500
    assert faint.hidden[:, :85].sum() == 0              # slopes and smooth hills are not fine detail
    assert strong["hidden_share"] < .3
    assert none["hidden_share"] is None and "No fine detail" in str(none)
    assert faint["finer"]["typical"] < faint.smallest_change and faint["finer"]["name"] in str(faint)


def test_noise_warning_missing_values_and_values_outside():
    data = field(0, noise=.5)
    data[10:30, 10:30] = np.nan
    report = hv.preview(data, "huevat.aurora", limits=(286, 289), error=.5, unit="K")
    assert "noise may look like detail" in report["summary"]
    assert .1 < report["outside_limits"] < .9 and "outside the limits" in str(report)
    assert not report.hidden[8:32, 8:32].any()
    masked = hv.preview(np.ma.masked_invalid(data), "huevat.aurora", limits=(286, 289), error=.5, unit="K")
    assert masked.to_dict() == report.to_dict()
    assert hv.preview(data[:20, :20], error=.5).hidden is None


def test_plot_and_notebook_text():
    pytest.importorskip("matplotlib")
    report = hv.preview(field(.15), error=.02, unit="K")
    report.plot().canvas.draw()
    hv.preview(field(.15)-287, "RdBu", center=0).plot().canvas.draw()
    assert "K" in report._repr_html_()


@pytest.mark.parametrize("change", [{"error": 0}, {"error": -1}, {"limits": (1, 1)}, {"limits": 3}, {"limits": (0, float("nan"))},
                                    {"center": 400, "limits": LIMITS}, {"threshold": 0}, {"size": 4}, {"unit": 3}])
def test_invalid_preview(change):
    with pytest.raises(ValueError):
        hv.preview(field(0), **change)
    for bad in (np.zeros(5), np.full((9, 9), np.nan), np.ones((9, 9))):
        with pytest.raises(ValueError):
            hv.preview(bad)


def test_design_picks_the_calmest_map_that_shows_the_change():
    chosen = []
    for show in (.5, .3, .19):
        d = hv.design("sequential", limits=LIMITS, show=show)
        row = next(r for r in d.requirements if r["name"] == "Smallest change")
        assert hv.smallest_change(d.map, LIMITS) <= 1.02*show and float(row["produced"]) <= 1.05*show
        chosen.append(next(r["produced"] for r in d.requirements if r["name"] == "Map"))
    assert hv.gradient_info(chosen[0])["group"] == "everyday" and len(set(chosen)) == 3
    dark = hv.design("sequential", limits=LIMITS, show=.5, background="dark").map
    assert sum(dark.at(0)) < sum(dark.at(1))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", hv.ColorVisionWarning)
        assert hv.design("diverging", limits=(-5, 5), show=.09).map.family == "diverging"


def test_design_says_why_a_change_cannot_be_shown():
    with pytest.raises(RequirementError, match="finest shows") as error:
        hv.design("sequential", limits=LIMITS, show=.01)
    assert error.value.requirement == "show"
    assert hv.design("sequential", limits=LIMITS, **error.value.suggestions[0])
    with pytest.raises(RequirementError, match="leave out the color") as error:
        hv.design("sequential", "teal", limits=LIMITS, show=.3)
    fixed = hv.design("sequential", "teal", limits=LIMITS, **error.value.suggestions[0])
    assert hv.smallest_change(fixed.map, LIMITS) <= error.value.suggestions[0]["show"]*1.02
    assert "Smallest change" in str(hv.design("cyclic", show=.1))


@pytest.mark.parametrize("arguments, message", [
    ({"show": .1}, "limits"), ({"show": 0, "limits": LIMITS}, "positive"), ({"show": True, "limits": LIMITS}, "positive"),
    ({"show": 1, "limits": LIMITS, "lightness": (20, 90)}, "need a color"), ({"limits": LIMITS}, "one color")])
def test_invalid_design(arguments, message):
    with pytest.raises(ValueError, match=message):
        hv.design("sequential", **arguments)
