# More Python examples

The [README](../README.md) has the first ones, for Matplotlib. For Julia, see the
[Julia guide](../docs/JULIA.md). Each example here runs on its own.

## Matplotlib: a dark figure

Everyday maps have a `_d` version for dark backgrounds, and palettes take
`background="dark"`.

```python
import numpy as np
import matplotlib.pyplot as plt
import huevat as hv
from huevat.adapters import matplotlib as hmpl

hmpl.register_named()

x, y = np.meshgrid(np.linspace(-3, 3, 300), np.linspace(-2, 2, 200))
speed = np.exp(-x**2 - y**2)
colors = hv.categorical(3, background="dark").colors

with plt.style.context("dark_background"):
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.5), layout="constrained")
    image = left.pcolormesh(x, y, speed, cmap="huevat.teal_d")
    fig.colorbar(image, label="Speed (m/s)")
    for i, color in enumerate(colors):
        right.plot(x[0], np.cos(x[0] + i), color=color, linewidth=2, label=f"Run {i + 1}")
    right.legend()
plt.show()
```

![A teal field and three lines on a dark background](../docs/images/example-dark.png)

## Matplotlib: phase and strength together

`phase_magnitude` fades a phase to gray where a second value from 0 to 1, such as
coherence, is low. It returns an RGB image. This needs `huevat[design]`.

```python
import numpy as np
import matplotlib.pyplot as plt
import huevat as hv

x, y = np.meshgrid(np.linspace(-3, 3, 300), np.linspace(-2, 2, 200))
phase = 6 * np.arctan2(y, x)
coherence = np.exp(-(x**2 + y**2) / 4)

fig, ax = plt.subplots(figsize=(6, 3.5), layout="constrained")
ax.imshow(hv.phase_magnitude(phase, coherence), extent=(-3, 3, -2, 2), origin="lower")
key = ax.inset_axes((1.05, 0.3, 0.3, 0.4))
key.imshow(hv.phase_magnitude_key(), origin="lower")
key.set_axis_off()
key.set_title("angle: phase\nradius: coherence", fontsize=8)
plt.show()
```

![A phase pinwheel that fades to gray, with a disc as its legend](../docs/images/example-coherence.png)

## Plotly

`coloraxis` sets the map and its range, and puts the center on the neutral color.

```python
import numpy as np
import huevat as hv
import plotly.graph_objects as go
from huevat.adapters import plotly as hplotly

x, y = np.linspace(-3, 3, 150), np.linspace(-2, 2, 100)
xx, yy = np.meshgrid(x, y)
anomaly = 8 * np.exp(-(xx - 1)**2 - yy**2) - 3 * np.exp(-(xx + 1.2)**2 - yy**2)

fig = go.Figure(go.Heatmap(x=x, y=y, z=anomaly, coloraxis="coloraxis"))
fig.update_layout(coloraxis=hplotly.coloraxis(hv.gradient("balance_deep"), -3, 8, center=0))
fig.show()
```

To share the interactive figure as a file, use `fig.write_html("figure.html")`.

## UltraPlot

Pass `discrete=False` for a smooth map.

```python
import numpy as np
import ultraplot as uplt
import huevat as hv
from huevat.adapters import ultraplot as huplt

x, y = np.linspace(-3, 3, 300), np.linspace(-2, 2, 200)
xx, yy = np.meshgrid(x, y)
anomaly = 8 * np.exp(-(xx - 1)**2 - yy**2) - 3 * np.exp(-(xx + 1.2)**2 - yy**2)

fig, ax = uplt.subplots(refwidth=4, refaspect=1.6)
image = ax.pcolormesh(x, y, anomaly, cmap=huplt.colormap(hv.gradient("balance_deep")),
                      norm=huplt.normalizer(-3, 8, center=0), discrete=False)
ax.colorbar(image, label="Temperature anomaly (K)")
uplt.show()
```

![The warm and cold patches drawn with UltraPlot](../docs/images/example-ultraplot.png)

For separate colors, use `gradient.discrete(6)` and `huplt.boundary_normalizer(six, edges)`, as in
the README.

## Redraw the pictures

```sh
python examples/gallery.py          # the maps and palettes
python tools/run_examples.py        # every example, with its picture
```

`python examples/quickstart.py --backend matplotlib` (or `plotly`, `ultraplot`) is a small script that
writes a figure and color files to `artifacts/quickstart`.
