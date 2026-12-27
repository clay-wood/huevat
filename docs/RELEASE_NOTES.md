# Huevat 0.2.0

This version is about one thing: design a map to your
requirements, and see the evidence. It breaks code written for 0.1.0.

## New

- `hv.design()` builds a map from a color, a lightness range and a background, or
  says which requirement can't be met.
- `hv.studio()`, and `Huevat.studio()` in Julia, open a page for designing a map by hand.
- `hv.check()` judges any colormap, including Matplotlib's.
- `hv.sequential(color)` and `hv.diverging(low, high)` build maps with equal steps
  in CAM16-UCS. Without colors they return the built-in blue and blue to brick red maps.
- Both also take lists of colors, and build an evenly stepped map that passes near them.
- 32 named gradients in three groups: everyday, creative and wild. Creative and wild ones
  have one version for any background.
- `hv.cyclic()`, `hv.phase_magnitude()` and `hv.phase_magnitude_key()` color
  wrapped phase.
- `hv.preview()` shows the smallest change that a colormap can show in your data, in the
  units of the data, and marks real detail that it hides. `hv.smallest_change()` gives the
  number alone, and `hv.design(..., limits=, show=)` finds a map that shows a given change.
- `hv.bins()`, and `Huevat.bins()` in Julia, pick the number of colors and their edges from your
  measurement error, so that noise doesn't look like structure.
- Gradients and palettes work directly as `cmap=` in Matplotlib, and notebooks show their colors.
- Colors can be CSS names, such as `"firebrick"`.
- Muted is the categorical palette, for 2 to 12 categories.
- Plots.jl and Makie.jl support, in the `julia` folder. `centered` keeps zero on the neutral
  color when the limits are uneven.

## Changed or removed

| 0.1.0 | 0.2.0 |
| --- | --- |
| `sequential(color=...)`, `diverging(colors=(a, b))` | `sequential(color)`, `diverging(a, b)`; the colors they return are different |
| Eighteen named gradients | 32 others, listed by `gradient_names()`; the ones that kept their name (such as `cobalt` and `orchid`) have new colors |
| `optimized_discrete(g, n)` | `g.discrete(n, optimize=True)` |
| `known_counts`, `nearby_counts` | Removed; `g.discrete(n)` raises an error if `n` fails |
| `export(d).write(path)` | `save(d, path)`; `export(d)` now returns text |
| `export(p, labels=labels)` | `p.labeled(labels)`, then `save` |
| `load_export`, `load_recipe` | `load`, which returns the design |
| `design_ids`, `design_info`, `get_design` | Removed; save a design to a file to keep it |
| `categorical(n)` returned Clearer | It returns Muted; the Clearer and max-separation styles are removed |
| `categorical(n, colors, ...)`, other backgrounds, more than 12 categories | Removed |
| `multihue()`, `spectral()` | Removed; `gradient_names()` lists the built-in gradients, and `design()` builds others |
| `huevat.doctor` | Removed |
| `huevat.design` was a module | `hv.design` is a function |

JSON files saved with 0.1.0 still load, with the same colors. That includes files of
designs that were removed. Checking those on loading needs `huevat[design]`; without
it, `load(path, validate=False)` reads them and marks them unchecked.

The package no longer carries its audit reports, so its data shrinks from 14.5 MB
to 0.8 MB. The reports stay in the repository history, under `src/huevat/data` in 0.1.0.

# Huevat 0.1.0

- Clearer categorical palettes for 2–12 categories.
- Sequential, diverging, multi-hue and Spectral gradients, with light and dark
  variants.
- Eighteen supported gradients for general plots, seismic data, terrain,
  depth and atmospheric fields.
- Matplotlib, Plotly and UltraPlot adapters.
- Evenly spaced sampling and optional optimized color selection.
- Nine-bin default sampling, including the neutral of diverging gradients.
- Named `_r` (reverse), `_d` (dark), and combined suffixes.
- Revised Aerosol, Bathymetry and Thermal routes, plus Cobalt, Copper, Dusk,
  Orchid, Tundra and Verdant. Earlier recipes retain their immutable IDs.
- Figure doctor suggestions for colors, markers and dashes, with previews,
  fixed styles, shared labels and undo.
- JSON designs for reuse, CSV and hex color lists, and CSS gradients.

Requires Python 3.10+. Color selection needs no additional packages; plotting
and custom design use optional extras.

See the [palette gallery](../README.md), [quick start](QUICKSTART.md) and
[plotting examples](../examples/README.md).
