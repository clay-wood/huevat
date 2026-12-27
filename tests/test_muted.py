import importlib.util

import pytest

import huevat as hv
from huevat.categorical import MUTED

HAS_DESIGN = importlib.util.find_spec("colorspacious") is not None and importlib.util.find_spec("scipy") is not None
design = pytest.mark.skipif(not HAS_DESIGN, reason="requires huevat[design]")


@pytest.mark.parametrize("background", ["light", "dark"])
@pytest.mark.parametrize("n", range(2, 13))
def test_default_is_the_start_of_one_list(background, n):
    palette = hv.categorical(n, background=background)
    assert palette.colors == MUTED[background][:n]
    assert palette.colors == hv.categorical(12, background=background).colors[:n]
    assert palette.report.screen_pass and palette.report["style"] == "muted"
    loaded = hv.load(hv.export(palette))
    assert loaded.colors == palette.colors and loaded.report.screen_pass


def test_changed_recipe_is_not_trusted():
    value = hv.categorical(4).to_recipe()
    value["recipe"]["rgb"][0] = value["recipe"]["rgb"][1]
    with pytest.raises(ValueError):
        hv.load(value)


@pytest.mark.parametrize("n", [1, 13, True, 4., "4", None])
def test_other_counts_are_refused(n):
    with pytest.raises(ValueError, match="from 2 to 12"):
        hv.categorical(n)


@pytest.mark.parametrize("background", ["#eeeeee", "#ffffff", (1., 1., 1.), None])
def test_other_backgrounds_are_refused(background):
    with pytest.raises(ValueError, match="light or dark"):
        hv.categorical(3, background=background)


def test_removed_options_are_refused():
    for removed in ({"colors": ["#ff0000", "#0000ff"]}, {"style": "clearer"}, {"seed": 1}, {"max_seconds": 1.}, {"starts": 1}):
        with pytest.raises(TypeError):
            hv.categorical(2, **removed)


@design
@pytest.mark.parametrize("background", ["light", "dark"])
def test_every_count_passes_the_full_checks(background):
    from huevat._screening import validate_categorical
    for n in range(2, 13):
        assert validate_categorical(hv.categorical(n, background=background).to_recipe()["recipe"])["screen_pass"], n


@design
@pytest.mark.parametrize("background", ["light", "dark"])
@pytest.mark.parametrize("n,floor", [(4, 17), (6, 12.5), (8, 10.5), (12, 9)])
def test_separation_under_simulated_color_blindness(background, n, floor):
    import numpy as np
    from huevat import _cam16 as cam
    from huevat.evaluation import condition_colors
    rgb = np.array(hv.categorical(n, background=background).rgb)
    i, j = np.triu_indices(n, 1)
    for condition in ("protan-100", "deutan-100", "tritan-100"):
        ucs = cam.from_srgb(condition_colors(rgb, condition)[0])
        assert np.linalg.norm(ucs[i]-ucs[j], axis=1).min() >= floor, condition
