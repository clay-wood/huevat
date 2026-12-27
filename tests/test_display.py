"""Designs as ``cmap=``, their pictures in notebooks, and color names."""
import struct
import subprocess
import sys
import zlib

import pytest

import huevat as hv


def test_gradients_and_palettes_work_as_cmap():
    mpl = pytest.importorskip("matplotlib")
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    figure = Figure()
    FigureCanvasAgg(figure)
    axes = figure.subplots()
    data = [[0, 1, 2], [3, 4, float("nan")]]
    ember = hv.gradient("ember")
    for source in (ember, ember.reversed(), hv.gradient("oil_slick"), ember.discrete(5), hv.categorical(4)):
        for image in (axes.imshow(data, cmap=source), axes.pcolormesh(data, cmap=source), axes.scatter([0, 1], [0, 1], c=[0, 1], cmap=source)):
            assert isinstance(image.cmap, mpl.colors.Colormap)
            ends = (source.at(0), source.at(1)) if isinstance(source, hv.Gradient) else (source.rgb[0], source.rgb[-1])
            assert image.cmap(0.)[:3] == pytest.approx(ends[0]) and image.cmap(1.)[:3] == pytest.approx(ends[1])
    axes.contourf([[0, 1], [2, 3]], cmap=ember)
    figure.colorbar(axes.imshow(data, cmap=ember))
    figure.canvas.draw()


def test_a_map_made_before_matplotlib_loads_works_too():
    pytest.importorskip("matplotlib")
    script = """
import huevat as hv
g = hv.gradient("firefly")
hash(g)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
assert plt.imshow([[0, 1]], cmap=g).cmap(1.)[:3] == tuple(g.at(1))
"""
    subprocess.run([sys.executable, "-c", script], check=True)


def test_equality_and_hash():
    a, b = hv.gradient("ember"), hv.load(hv.gradient("ember").to_json())
    assert hash(a) == hash(b) and len({a, a.reversed().reversed()}) == 1
    assert a != a.reversed() and a != hv.gradient("cobalt") and a != "ember" and a != 3
    assert hv.categorical(4) == hv.categorical(4) != hv.categorical(5)
    assert hv.categorical(3) != hv.categorical(3).labeled(["a", "b", "c"])


def test_notebook_pictures_are_png():
    g = hv.gradient("firefly")
    for source, ends in ((g, (g.at(0), g.at(1))), (hv.categorical(3), (hv.categorical(3).rgb[0], hv.categorical(3).rgb[-1]))):
        data = source._repr_png_()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        width, height = struct.unpack(">II", data[16:24])
        start = data.index(b"IDAT")+4
        pixels = zlib.decompress(data[start:data.index(b"IEND")-8])
        assert len(pixels) == height*(1+3*width)
        assert tuple(pixels[1:4]) == tuple(round(255*v) for v in ends[0])
        assert tuple(pixels[-3:]) == tuple(round(255*v) for v in ends[1])


def test_firefly_runs_from_black_to_yellow():
    g = hv.gradient("firefly")
    assert max(g.at(0)) < .06
    red, green, blue = g.at(1)
    assert min(red, green) > .98 and blue < .3
    assert "color_vision_warnings" not in g.report or not g.report["color_vision_warnings"]


def test_color_names():
    from huevat._color_names import NAMES, as_hex
    assert as_hex(" FireBrick ") == "#b22222" and as_hex("#ABC") == "#aabbcc" and as_hex("#0072B2") == "#0072b2"
    assert len(NAMES) == 148
    for bad in ("reddish", "", "#12", None, 3):
        with pytest.raises(ValueError, match="CSS name"):
            as_hex(bad)
    pytest.importorskip("scipy"), pytest.importorskip("colorspacious")
    assert hv.sequential("teal") == hv.sequential("#008080")
    assert hv.design("sequential", "teal").map == hv.sequential("teal")


def test_names_match_matplotlib():
    colors = pytest.importorskip("matplotlib.colors")
    from huevat._color_names import NAMES
    assert {k: "#"+v for k, v in NAMES.items()} == {k: v.lower() for k, v in colors.CSS4_COLORS.items()}
