# Quick start

Install from PyPI with your plotting library:

```sh
python -m pip install "huevat[matplotlib]"
```

Use `plotly` or `ultraplot` instead of `matplotlib` for those libraries.
Python 3.10+ is required. See the [gallery](../README.md) and
[plotting examples](../examples/README.md) to compare the colors.

## Colors for categories

```python
import numpy as np
import matplotlib.pyplot as plt
import huevat as hv
from huevat.adapters import matplotlib as hmpl

labels = ["Control", "A", "B", "C", "D", "E"]
palette = hv.categorical(len(labels))
colors = hmpl.color_map(palette, labels)

x = np.linspace(0, 10, 100)
series_fig, ax = plt.subplots()
for i, label in enumerate(labels):
    ax.plot(x, np.sin(x / 2 + i / 3), color=colors[label], label=label)
ax.legend()
series_fig.savefig("six-series.png", dpi=180)
```

The palette is called Muted and covers 2–12 categories. Adding a
category keeps the earlier colors, because each palette is the start of the same
list. With more than about four categories, add markers or direct labels too: the
colors are close in grayscale.

## Gradients for fields

```python
fig, axes = plt.subplots(1, 2, figsize=(9, 3))
field = np.linspace(0, 1, 120).reshape(10, 12)

ordered = hv.sequential()
axes[0].imshow(field, cmap=hmpl.colormap(ordered), vmin=0, vmax=1)

signed = hv.diverging()
image = axes[1].imshow(10 * field - 2, cmap=hmpl.colormap(signed),
                       norm=hmpl.normalizer(-2, 8, center=0))
fig.colorbar(image, ax=axes[1], label="Anomaly (K)")
fig.savefig("fields.png", dpi=180)
```

The normalizer places zero at the neutral color, even when the range extends
farther in one direction. Pass `background="dark"` to any palette or gradient
factory when plotting on a dark background.

There are 32 named gradients, shown in the [README](../README.md#pick-a-map):

```python
copper = hv.gradient("ember")
bright = hv.gradient("aurora")
signed_dark_reversed = hv.gradient("balance_d_r")
print(hv.gradient_names())
```

Use `.reversed()` to change direction and `.at(0.5)` to read an individual
RGB color. Positions run from 0 to 1.

## Choose separate colors from a gradient

```python
seven_colors = signed.discrete(7)
nine_colors = signed.discrete()  # neutral is the fifth color
```

`discrete(n=9)` samples evenly and checks the requested count. The odd default
retains the exact neutral midpoint of diverging gradients.
Explicit even counts omit that midpoint. Not every count
passes. With `python -m pip install "huevat[design,matplotlib]"`, you can also use
`signed.discrete(8, optimize=True)` to search for better-spaced colors.
Choose the data-bin boundaries separately from the color sample positions.

## Save and reuse

```python
hv.save(palette.labeled(labels), "palette.json")
restored_palette = hv.load("palette.json")
restored_colors = restored_palette.color_map     # label to color

hv.save(signed, "gradient.json")
hv.save(signed.discrete(7), "seven-colors.csv")
hv.save(palette, "colors.txt")
```

The file ending sets the format. JSON saves the design, its labels and any
selected positions for reuse. CSV and TXT save color lists, and CSS saves a
gradient value.

Palettes are checked with color-vision simulations. Review your figure at its
intended size, especially when using many categories or overlapping marks.
