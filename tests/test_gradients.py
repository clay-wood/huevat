"""Stored gradients: names, neutral centers, sampling, immutability, and what was removed."""
from dataclasses import FrozenInstanceError
import importlib.util

import pytest

import huevat as hv

design = pytest.mark.skipif(importlib.util.find_spec("colorspacious") is None or importlib.util.find_spec("scipy") is None,
                            reason="requires huevat[design]")
pytestmark = pytest.mark.filterwarnings("ignore::huevat.ColorVisionWarning")


def test_names_suffixes_and_settings():
    assert len(hv.gradient_names()) == 32
    assert hv.gradient_names(family="diverging", group="wild") == ("mantis_shrimp", "black_hole")
    assert [len(hv.gradient_names(group=g)) for g in ("everyday", "creative", "wild")] == [17, 10, 5]
    for name in hv.gradient_names(group="everyday"):
        light, dark = hv.gradient(name), hv.gradient(name, background="dark")
        for key, source in ((name+"_r", light.reversed()), (name+"_d", dark), (name+"_d_r", dark.reversed()),
                            (name+"_r_d", dark.reversed())):
            assert [hv.gradient(key).at(t) for t in (0, .1, .5, 1)] == [source.at(t) for t in (0, .1, .5, 1)]
            assert hv.gradient_info(key)["route"] == hv.gradient_info(name)["route"]
        for bad in (name+"_r_r", name+"_d_d", name+"_x"):
            with pytest.raises(ValueError):
                hv.gradient(bad)
    with pytest.raises(ValueError, match="conflicts"):
        hv.gradient("ember_d", background="light")


@pytest.mark.parametrize("name", hv.gradient_names(group="creative")+hv.gradient_names(group="wild"))
def test_one_version_maps(name):
    g = hv.gradient(name)
    assert g is hv.gradient(name, background="light") is hv.gradient(name, background="dark")
    assert hv.gradient(name.replace("_", "-")+"_r").at(.2) == g.at(.8)
    if g.family == "sequential":
        assert sum(g.at(0)) < sum(g.at(1))
    with pytest.raises(ValueError, match="one version"):
        hv.gradient(name+"_d")
    assert hv.gradient_info(name)["versions"] == ("any",)


@design
def test_black_hole_has_no_gray_patch():
    import numpy as np
    from huevat import _cam16 as cam
    g = hv.gradient("black_hole")
    side = cam.from_srgb(np.array([g.at(.5-.5*t) for t in np.linspace(.4, 1, 60)]))
    # Teal can reach a colorfulness of only about 23 on a screen; the first draft fell to 16.
    assert np.hypot(side[:, 1], side[:, 2]).min() > 22


def test_removed_features_say_so_or_are_gone():
    with pytest.raises(ValueError, match="removed in huevat 0.2.0"):
        hv.gradient("thermal_r")
    for name in ("known_counts", "nearby_counts", "optimized_discrete", "load_recipe", "load_export", "design_ids", "get_design",
                 "multihue", "spectral"):
        assert not hasattr(hv, name)
    for name in ("doctor", "families", "design_h3", "design_categorical"):
        assert importlib.util.find_spec("huevat."+name) is None


def test_defaults_are_the_stored_gradients():
    assert hv.sequential() is hv.gradient("cobalt")
    assert hv.sequential(background="dark") is hv.gradient("cobalt_d")
    with pytest.warns(hv.ColorVisionWarning):
        assert hv.diverging() is hv.gradient("balance")


@design
@pytest.mark.parametrize("name", ["cobalt", "garnet_d", "ember_d", "balance", "estuary_d", "slate", "balance_deep_d",
                                  "oil_slick", "nebula", "supernova", "mantis_shrimp", "black_hole", "sunrise"])
def test_stored_gradients_match_their_settings(name):
    info, stored = hv.gradient_info(name), hv.gradient(name)
    colors = [list(c) if isinstance(c, tuple) else c for c in info["colors"]]
    built = getattr(hv, info["family"])(*colors, background="light" if sum(stored.background) > 1.5 else "dark")
    assert built.report.screen_pass and type(built) is type(stored)
    import numpy as np
    from huevat import _cam16 as cam
    both = [cam.from_srgb(np.array([g.at(i/64) for i in range(65)])) for g in (stored, built)]
    # Solvers round differently on other computers. A difference of 1 is hard to notice.
    assert np.linalg.norm(both[0]-both[1], axis=1).max() < .2


@pytest.mark.parametrize("name", ["balance", "estuary", "balance_d", "estuary_d", "balance_deep", "geode"])
def test_nine_bins_include_the_exact_neutral(name):
    for source in (hv.gradient(name), hv.gradient(name).reversed()):
        bins = source.discrete()
        assert len(bins) == 9 and bins[4] == hv.to_hex(source.at(.5))
        assert source.reversed().discrete().colors == bins.colors[::-1]
        assert bins.positions == tuple(i/8 for i in range(9))


@design
def test_stored_counts_agree_with_a_fresh_check():
    from huevat.gradients import Gradient
    for source in (hv.gradient("ember"), hv.gradient("balance_d"), hv.gradient("aurora"), hv.gradient("jawbreaker"), hv.gradient("estuary")):
        fresh = type(source)(source._recipe, source._report, {}, source._reverse)
        for n in range(2, 13):
            try:
                expected = fresh.discrete(n).colors
            except hv.QualityError:
                with pytest.raises(hv.QualityError):
                    source.discrete(n)
            else:
                assert source.discrete(n).colors == expected


def test_too_many_bins_and_invalid_requests():
    gradient = hv.sequential()
    with pytest.raises(hv.ConstraintConflictError):
        gradient.discrete(10000)
    with pytest.raises(hv.ConstraintConflictError):
        gradient.discrete(10000, optimize=True)
    for kwargs in ({"n": 1}, {"n": True}, {"n": 5., }, {"context": "other"}, {"optimize": 1}):
        with pytest.raises(ValueError):
            gradient.discrete(**kwargs)


def test_designs_are_immutable():
    gradient = hv.gradient("balance")
    with pytest.raises(FrozenInstanceError):
        gradient.extra = True
    with pytest.raises(TypeError):
        gradient._recipe["knots"][0] = .1
    copy = gradient.report.to_dict()
    copy["screen_pass"] = False
    assert gradient.report.screen_pass
    recipe = gradient.to_recipe()["recipe"]
    recipe.pop("reversed")
    direct = hv.Gradient(recipe, gradient._report, {})
    before = direct.at(.1)
    recipe["segments"][0][0][0] = 99
    assert direct.at(.1) == before


@design
@pytest.mark.parametrize("backend", ["matplotlib", "ultraplot", "plotly"])
def test_loaded_designs_reach_every_backend(backend):
    pytest.importorskip(backend)
    adapter = importlib.import_module("huevat.adapters."+backend)
    gradient = hv.load(hv.export(hv.diverging(background="dark").reversed()))
    palette = hv.load(hv.export(hv.categorical(4, background="dark").labeled(list("ABCD"))))
    assert adapter.color_map(palette, list("ABCD")) == dict(palette.color_map)
    if backend == "plotly":
        import plotly.graph_objects as go
        figure = go.Figure(go.Heatmap(z=[[-2, None, 0], [1, 4, 8]], coloraxis="coloraxis"))
        figure.update_layout(coloraxis=adapter.coloraxis(gradient, -2, 8, center=0))
        assert figure.layout.coloraxis.cmin == -2 and figure.to_json()
    else:
        cmap, norm = adapter.colormap(gradient), adapter.normalizer(-2, 8, center=0)
        assert hv.distance(hv.srgb_to_oklab(cmap(norm(0))[:3]), hv.srgb_to_oklab(gradient.at(.5))) <= .002
        assert len(list(adapter.cycle(palette))) == 4
