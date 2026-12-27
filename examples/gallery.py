"""Draw the pictures of the maps and palettes in the README.

Run ``python examples/gallery.py`` with huevat[design,matplotlib] installed. The
pictures under the code examples come from ``tools/run_examples.py``.
"""
import argparse
import os
from pathlib import Path

import huevat as hv

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT/".cache/matplotlib"))
INK, MUTED = "#26323c", "#5c6973"
LIGHT, DARK = "#ffffff", "#121212"


def table(gradient, n=1025):
    return [gradient.at(i/(n-1)) for i in range(n)]


def surface():
    """A made-up field: one low, one high, and small ripples of equal size everywhere."""
    import numpy as np
    x, y = np.meshgrid(np.linspace(-3, 3, 420), np.linspace(-1.4, 1.4, 200))
    field = np.exp(-((x-1.1)**2+(y+.1)**2)/.5)-np.exp(-((x+1.2)**2+(y-.1)**2)/.45)
    field += .06*np.sin(7*x)*np.sin(7*y)
    return field/np.abs(field).max()


def picture(ax, values, colors):
    import matplotlib as mpl
    ax.imshow(values, cmap=mpl.colors.ListedColormap(colors), aspect="auto", interpolation="nearest", origin="lower")
    ax.set_axis_off()


def everyday(path):
    """Each map as a strip: the light version on white, the dark version on black."""
    import matplotlib.pyplot as plt
    names = hv.gradient_names(group="everyday")
    fig = plt.figure(figsize=(12, .4*len(names)+1), facecolor=LIGHT)
    top, row = 1-.75/fig.get_figheight(), .4/fig.get_figheight()
    fig.add_artist(plt.Rectangle((.575, 0), .425, 1, color=DARK, zorder=-1))
    for x, text, color in ((.15, "For light backgrounds", INK), (.59, "For dark backgrounds: add _d", "#ececec")):
        fig.text(x, 1-.35/fig.get_figheight(), text, color=color, fontsize=12, weight="bold", va="center")
    for i, name in enumerate(names):
        y = top-i*row-(.012 if hv.gradient_info(name)["family"] == "diverging" else 0)
        fig.text(.015, y, name, color=INK, fontsize=11, va="center", family="monospace")
        for x, key in ((.15, name), (.59, name+"_d")):
            picture(fig.add_axes((x, y-.38*row, .395, .76*row)), [range(1025)], table(hv.gradient(key)))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def showcase(names, path):
    """Each map as a strip beside the same made-up field."""
    import matplotlib.pyplot as plt
    rows, field = (len(names)+1)//2, surface()
    height = 1.45*rows+.05
    fig = plt.figure(figsize=(12, height), facecolor=LIGHT)
    for i, name in enumerate(names):
        x, y = .015+.5*(i % 2), 1-(i//2+1)*1.45/height
        colors = table(hv.gradient(name))
        fig.text(x, y+1.29/height, name, color=INK, fontsize=11, va="center", family="monospace")
        picture(fig.add_axes((x, y+.05/height, .29, 1.1/height)), [range(1025)], colors)
        picture(fig.add_axes((x+.3, y+.05/height, .165, 1.1/height)), field, colors)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def palettes(path):
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(12, 1.9), facecolor=LIGHT)
    fig.add_artist(plt.Rectangle((.5, 0), .5, 1, color=DARK, zorder=-1))
    for x, background, ink in ((.015, "light", INK), (.515, "dark", "#ececec")):
        fig.text(x, .86, f'background="{background}"', color=ink, fontsize=11, va="center", family="monospace")
        for row, n in enumerate((4, 8, 12)):
            fig.text(x, .64-.25*row, str(n), color=ink, fontsize=11, va="center")
            ax = fig.add_axes((x+.03, .54-.25*row, .44, .2))
            picture(ax, [range(n)], hv.categorical(n, background=background).colors)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def why(path):
    """The same ripples in jet and aurora, over the size of each map's color steps."""
    import matplotlib as mpl
    import matplotlib.pyplot as plt
    import numpy as np
    from huevat import _cam16 as cam
    x, up = np.meshgrid(np.linspace(0, 1, 1200), np.linspace(0, 1, 160))
    ripples = np.clip(x*.9+.05+.05*up**2*np.sin(2*np.pi*45*x), 0, 1)   # after Kovesi (2015)
    fig, axes = plt.subplots(2, 2, figsize=(12, 3.7), height_ratios=(1, 1), sharex=True, sharey="row", facecolor=LIGHT)
    fig.subplots_adjust(.06, .14, .985, .9, .06, .12)
    for (top, bottom), name in zip(axes.T, ("jet", "aurora")):
        colors = (mpl.colormaps["jet"](np.linspace(0, 1, 1025))[:, :3] if name == "jet" else np.array(table(hv.gradient(name))))
        top.imshow(ripples, cmap=mpl.colors.ListedColormap(colors), extent=(0, 1, 0, 1), aspect="auto", origin="lower", vmin=0, vmax=1)
        top.set_yticks([])
        top.tick_params(length=0)
        top.set_title({"jet": "jet: bands that are not in the data, and lost ripples",
                       "aurora": "huevat aurora: the same ripples show everywhere"}[name], color=INK, fontsize=12, loc="left")
        steps = np.linalg.norm(np.diff(cam.from_srgb(colors[::16]), axis=0), axis=1)
        bottom.fill_between(np.linspace(0, 1, len(steps)), steps/steps.mean(), color="#cfd6dc", lw=0)
        bottom.plot(np.linspace(0, 1, len(steps)), steps/steps.mean(), color=INK, lw=2)
        bottom.set(xlim=(0, 1), ylim=(0, None), xlabel="Data value")
        bottom.tick_params(colors=MUTED, length=0)
        bottom.xaxis.label.set_color(MUTED)
        for spine in (*top.spines.values(), *bottom.spines.values()):
            spine.set_visible(False)
    axes[1, 0].set_ylabel("Color change\n(1 = average)", color=MUTED)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT/"docs/images")
    output = parser.parse_args().output
    import matplotlib
    matplotlib.use("Agg")
    output.mkdir(parents=True, exist_ok=True)
    why(output/"why.png")
    everyday(output/"maps-everyday.png")
    for group in ("creative", "wild"):
        showcase(hv.gradient_names(group=group), output/f"maps-{group}.png")
    palettes(output/"palettes.png")
    print(f"Wrote the pictures to {output}")


if __name__ == "__main__":
    main()
