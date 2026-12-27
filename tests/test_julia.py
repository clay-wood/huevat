import importlib.util
try:
    import tomllib
except ImportError:
    tomllib = None

import pytest

import huevat as hv
from huevat.adapters import julia
from huevat.adapters._common import interpolate

pytestmark = pytest.mark.skipif(tomllib is None, reason="tomllib needs Python 3.11")
design = pytest.mark.skipif(importlib.util.find_spec("scipy") is None, reason="requires huevat[design]")


def read(path):
    return tomllib.loads(path.read_text(encoding="utf-8"))["maps"]


def test_written_colors_match_the_designs(tmp_path):
    gradient, palette = hv.diverging(), hv.categorical(5)
    maps = read(julia.write(tmp_path/"maps.toml", {"field": gradient, "groups": palette}))
    colors = maps["field"]["colors"]
    assert maps["field"]["kind"] == "diverging" and len(colors) % 2 == 1
    positions = [i/(len(colors)-1) for i in range(len(colors))]
    for t in (0, .123, .5, .871, 1):
        assert interpolate(positions, colors, t) == pytest.approx(gradient.at(t), abs=.003)
    assert maps["groups"]["kind"] == "categorical"
    assert [hv.to_hex(tuple(c)) for c in maps["groups"]["colors"]] == list(palette.colors)


@design
def test_phase_maps_close_and_warnings_are_carried(tmp_path):
    from huevat import uniform
    with pytest.warns(Warning):
        diverging = uniform.diverging()
    maps = read(julia.write(tmp_path/"maps.toml", {"phase": uniform.cyclic(), "anomaly": diverging}))
    assert maps["phase"]["kind"] == "cyclic" and maps["phase"]["colors"][0] == maps["phase"]["colors"][-1]
    assert maps["phase"]["color_vision_safe"] and "color_vision_warnings" not in maps["phase"]
    assert not maps["anomaly"]["color_vision_safe"] and maps["anomaly"]["color_vision_warnings"]


@pytest.mark.parametrize("name", ["", "2x", "a b", "a.b", "ember_r"])
def test_invalid_names(tmp_path, name):
    with pytest.raises(ValueError):
        julia.write(tmp_path/"maps.toml", {name: hv.sequential()})
