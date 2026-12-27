"""The figure behind ``CheckReport.plot``; imports Matplotlib."""
import numpy as np
from matplotlib.figure import Figure

from . import _cam16 as cam
from .checker import VISIONS, _resample, _runs, _steps
from .evaluation import condition_colors, gray_rgb

INK, MUTED = "#191919", "#666666"
VISION_COLORS = {"normal": INK, "protan": "#257de0", "deutan": "#f47230", "tritan": "#00b894"}
STEP_COLORS = {"CAM16-UCS": "#6a4ce2", "CIEDE2000": "#008a17"}
LABELS = {"normal": "Normal vision", "protan": "Protan (red-blind)", "deutan": "Deutan (green-blind)",
          "tritan": "Tritan (blue-blind)", "grayscale": "Grayscale"}


def draw(report):
    rgb, kind = np.array(report["rgb"]), report["kind"]
    views = {v: condition_colors(rgb, "normal" if v == "normal" else v+"-100")[0] for v in VISIONS[:4]}
    fine = _resample(rgb, 513)      # smooth strips; the charts keep the checked samples
    strip = {v: gray_rgb(fine) if v == "grayscale" else condition_colors(fine, "normal" if v == "normal" else v+"-100")[0] for v in VISIONS}
    figure = Figure(figsize=(9, 5.6), facecolor="white", layout="constrained")
    if "agg" not in type(figure.canvas).__name__.lower():
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        FigureCanvasAgg(figure)     # so that notebooks can show the figure
    figure.suptitle(f"{report['name']} ({kind})\n{report['summary']}", x=.01, ha="left", fontsize=10, color=INK, wrap=True)
    strips, charts = figure.subfigures(2, 1, height_ratios=(1, 1.7))
    for axes, vision in zip(strips.subplots(5, 1), VISIONS):
        axes.imshow(strip[vision][None], aspect="auto", interpolation="nearest")
        axes.set_yticks([0], [LABELS[vision]], fontsize=8, color=INK)
        axes.tick_params(length=0)
        axes.set_xticks([])
        axes.spines[:].set_visible(False)
    left, right = charts.subplots(1, 2)
    position = np.linspace(0, 1, len(rgb))
    for vision, color in VISION_COLORS.items():
        left.plot(position, cam.from_srgb(views[vision])[:, 0], color=color, lw=3 if vision == "normal" else 1.8,
                  label=LABELS[vision], zorder=2 if vision == "normal" else 3)
    left.set(title="Lightness", ylabel="CAM16-UCS lightness J'", ylim=(0, 102))
    middle = (position[1:]+position[:-1])/2
    for metric, color in STEP_COLORS.items():
        parts = [_steps(part)[metric] for part in _runs(rgb, kind)]
        steps = np.concatenate([part/max(part.mean(), 1e-9) for part in parts])
        right.plot(middle, steps, color=color, lw=2, label=metric)
    right.axhline(1, color=MUTED, lw=1, ls=(0, (4, 3)), label="Perfectly even")
    right.set(title="Step size along the map", ylabel="Step / average step"+(" on its side" if kind == "diverging" else ""))
    right.set_ylim(0, max(2, right.get_ylim()[1]))
    for axes in (left, right):
        axes.set(xlabel="Position in the map", xlim=(0, 1))
        axes.title.set(fontsize=10, color=INK)
        axes.tick_params(labelsize=8, colors=MUTED)
        axes.xaxis.label.set(fontsize=8, color=MUTED)
        axes.yaxis.label.set(fontsize=8, color=MUTED)
        axes.grid(color="#e6e6e6", lw=.7)
        axes.set_axisbelow(True)
        axes.spines[["top", "right"]].set_visible(False)
        axes.spines[["left", "bottom"]].set_color("#cccccc")
        axes.legend(frameon=False, fontsize=8, labelcolor=INK, ncols=2, loc="upper center", bbox_to_anchor=(.5, -.2))
    return figure
