"""The figure behind ``Preview.plot``; imports Matplotlib."""
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from ._check_plot import INK, LABELS, MUTED, VISION_COLORS
from .budget import CERTAIN, FINE, _digits, _resample

HIDDEN = "#e8500a"              # hidden detail, on a gray copy of the data


def _bare(axes, title):
    axes.set_title(title, fontsize=10, color=INK, loc="left")
    axes.set(xticks=[], yticks=[])
    axes.spines[:].set_visible(False)


def _hidden(axes, report, position):
    """The data in light gray, with the hidden detail on top."""
    gray = np.repeat((.62+.33*np.nan_to_num(position, nan=1.))[..., None], 3, axis=2)
    gray[~np.isfinite(position)] = 1
    gray[report.hidden] = [int(HIDDEN[i:i+2], 16)/255 for i in (1, 3, 5)]
    axes.imshow(gray, interpolation="nearest")
    share = report["hidden_share"]
    _bare(axes, "No fine detail is clearly real" if share is None else
          f"Orange: real detail that the colors hide ({'under 1' if 0 < share < .01 else f'{100*share:.0f}'}%)")


def draw(report):
    arrays, unit = report._arrays, f" ({report['unit']})" if report["unit"] else ""
    data, scale = arrays["data"], arrays["scale"]
    position = np.where(np.isfinite(data), scale.position(np.nan_to_num(data)), np.nan)
    both = report.hidden is not None
    tall = float(np.clip(data.shape[0]/data.shape[1], .35, 1.4))
    figure = Figure(figsize=(9, 1.1+(4.2 if both else 5)*tall+2.6), facecolor="white", layout="constrained")
    if "agg" not in type(figure.canvas).__name__.lower():
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        FigureCanvasAgg(figure)     # so that notebooks can show the figure
    figure.suptitle(report["summary"], x=.01, ha="left", fontsize=10, color=INK, wrap=True)
    pictures, chart = figure.subfigures(2, 1, height_ratios=((4.2 if both else 5)*tall, 2.6))
    axes = np.atleast_1d(pictures.subplots(1, 2 if both else 1))
    cmap = ListedColormap(np.clip(_resample(arrays["rgb"], FINE), 0, 1)).with_extremes(bad="#808080")
    image = axes[0].imshow(position, cmap=cmap, vmin=0, vmax=1, interpolation="nearest")
    _bare(axes[0], report["name"])
    marks = np.linspace(0, 1, 5)
    bar = pictures.colorbar(image, ax=axes[0], orientation="horizontal", fraction=.06, pad=.03, aspect=30)
    step = (scale.values[-1]-scale.values[0])/4
    places = int(np.clip(1-np.floor(np.log10(step)), 0, 6))
    bar.set_ticks(marks, labels=[f"{v:.{places}f}" for v in scale.value(marks)])
    bar.ax.tick_params(labelsize=8, colors=MUTED, length=0)
    bar.outline.set_visible(False)
    if both:
        _hidden(axes[1], report, position)
    line = chart.subplots()
    normal = report["vision"]["normal"]
    values = np.array(report["values"])
    for vision, color in reversed(VISION_COLORS.items()):
        change = np.array(report["vision"][vision]["change"])
        line.plot(values, np.where(np.isfinite(change), change, np.nan), color=color, lw=3 if vision == "normal" else 1.6)
    handles = [Line2D([], [], color=c, lw=3 if v == "normal" else 1.6, label=LABELS[v]) for v, c in VISION_COLORS.items()]
    top = 3*normal["typical"]
    if report["error"] is not None:
        target = CERTAIN*report["error"]
        if target <= 3*top:         # a much larger error would flatten the curves
            top = max(top, 1.3*target)
            line.axhline(target, color=MUTED, lw=1.2, ls=(0, (4, 3)))
        handles.append(Line2D([], [], color=MUTED, lw=1.2, ls=(0, (4, 3)), label=f"Twice your error: {_digits(target)}"))
    line.set(xlim=(values[0], values[-1]), ylim=(0, top), xlabel="Data value"+unit, ylabel="Smallest visible\nchange"+unit)
    line.set_title("Lower is finer. A flat line treats every value alike", fontsize=10, color=INK, loc="left")
    line.tick_params(labelsize=8, colors=MUTED)
    line.xaxis.label.set(fontsize=8, color=MUTED)
    line.yaxis.label.set(fontsize=8, color=MUTED)
    line.grid(color="#e6e6e6", lw=.7)
    line.set_axisbelow(True)
    line.spines[["top", "right"]].set_visible(False)
    line.spines[["left", "bottom"]].set_color("#cccccc")
    line.legend(handles=handles, frameon=False, fontsize=8, labelcolor=INK, loc="upper left", bbox_to_anchor=(1, 1))
    return figure
