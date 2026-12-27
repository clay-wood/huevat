import math
import pickle

import pytest

import huevat as hv
from huevat.adapters import matplotlib as hmpl

mpl = pytest.importorskip("matplotlib")
np = pytest.importorskip("numpy")


def test_phase_normalizer_wraps_any_angle():
    norm = hmpl.phase_normalizer()
    assert (norm.vmin, norm.vmax) == (-math.pi, math.pi)
    phase = np.array([-3., -1., 0., 2.])
    assert np.allclose(norm(phase), (phase+math.pi)/(2*math.pi))
    assert np.allclose(norm(phase+6*math.pi), norm(phase))
    assert norm(0.) == pytest.approx(.5)
    degrees = hmpl.phase_normalizer(center=180, period=360)
    assert np.allclose(degrees(np.array([0., 90., 450.])), [0, .25, .25])


def test_phase_normalizer_keeps_missing_values_and_pickles():
    norm = pickle.loads(pickle.dumps(hmpl.phase_normalizer()))
    result = norm(np.ma.array([0., np.nan, 1.], mask=[False, False, True]))
    assert result.mask.tolist() == [False, True, True]
    for bad in ({"period": 0}, {"center": float("nan")}):
        with pytest.raises(ValueError):
            hmpl.phase_normalizer(**bad)


def test_phase_colorbar_shows_the_whole_cycle():
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    figure = Figure()
    FigureCanvasAgg(figure)
    axes = figure.subplots()
    image = axes.imshow(np.linspace(-20, 20, 16).reshape(4, 4), cmap="twilight", norm=hmpl.phase_normalizer())
    bar = figure.colorbar(image)
    figure.canvas.draw()
    assert bar.ax.get_ylim() == pytest.approx((-math.pi, math.pi))
    x0, y0, x1, y1 = bar.ax.get_window_extent().extents
    pixels = np.asarray(figure.canvas.buffer_rgba())[::-1][int(y0)+3:int(y1)-3, int((x0+x1)/2), :3]
    assert len(np.unique(pixels, axis=0)) > 100
    assert bar.ax.get_yscale() == "linear"
    positions = bar.ax.transData.transform([(0, -2), (0, 0), (0, 2)])[:, 1]
    assert np.diff(positions)[0] == pytest.approx(np.diff(positions)[1])


def test_repeated_colormap_is_cached_but_independent():
    gradient = hv.sequential()
    first, second = hmpl.colormap(gradient), hmpl.colormap(gradient, bad="#000000")
    assert first is not second
    assert np.array_equal(first.colors, second.colors)
    first.set_bad("#ff0000")
    assert tuple(second.get_bad()) == (0, 0, 0, 1)
    assert not np.array_equal(hmpl.colormap(gradient.reversed()).colors[0], second.colors[0])


def test_register_named():
    names = hmpl.register_named()
    assert hmpl.register_named() == names and len(names) == 4*17+2*15
    for name in names:
        key = name.removeprefix("huevat.")
        source = hv.gradient(key)
        cmap = mpl.colormaps[name]
        # A table is off by at most one of its steps. UltraPlot's registry keeps only 256 levels.
        limit = np.abs(np.diff(cmap(np.arange(cmap.N))[:, :3], axis=0)).max()
        for t in (0., .13, .5, .77, 1.):
            assert np.abs(np.array(cmap(t)[:3])-source.at(t)).max() < limit
