# API guide

```python
import huevat as hv
```

Start with the [quick start](QUICKSTART.md) or the [palette gallery](../README.md).

## Choose colors

| Function | Use |
| --- | --- |
| `categorical(n, background="light")` | 2 to 12 distinct categories, for a light or dark background |
| `sequential(color=None, background="light")` | Ordered values from low to high; one color or a list, which need `design` |
| `diverging(low=None, high=None, center=None, background="light")` | Values on either side of a center; one color or a list for each side, which need `design` |
| `cyclic(color=None, cycles=1, background="light")` | Wrapped phase; needs `design` |
| `gradient(name, background=None)` | One of 32 named gradients; everyday ones default to light, `_d` selects dark, `_r` reverses |
| `gradient_names(family=None, group=None)` | List them, optionally by `"sequential"` or `"diverging"`, and by `"everyday"`, `"creative"` or `"wild"` |
| `gradient_info(name)` | Read the colors a named gradient was built from |

Colors are hex strings such as `"#0072b2"` or CSS names such as `"firebrick"`.
In Matplotlib, a gradient or palette works directly as `cmap=`. Notebooks show its colors.

The categorical colors are one fixed list, called Muted: `categorical(5)` is the
first five colors of `categorical(12)`. See the [method and its limits](METHODS_MUTED.md).

Use `background="dark"` for dark figures. A categorical palette provides hex
strings in `.colors`. A gradient provides RGB tuples through `.at(t)`.

## Build an evenly stepped gradient

```python
from huevat import uniform
g = hv.sequential("#8c2d04", background="light")
```

`sequential(color, background="light")` builds a sequential gradient
through your color with equal steps in CAM16-UCS and linear lightness. Vivid
colors may be softened; `g.report["uniformity"]` shows the requested and
produced colors. `uniform.measure(g)` measures the evenness of any gradient.
Both require `design`. See the [method and its limits](METHODS_UNIFORM.md).

## Build a diverging map from two hues

```python
g = hv.diverging("#2166ac", "#b2182b")   # hue of the low and high arm
g.report["color_vision_warnings"]             # checks missed, with conditions
```

`diverging(low, high, center=None, background="light")` builds two
mirrored arms with equal steps from an exact gray. `center` is `"light"` or
`"dark"`. Only the hues of your colors are used. A map that fails for normal
vision raises an error. One that misses only simulated color-vision checks
gives a `ColorVisionWarning`. Requires `design`. See the
[method and its limits](METHODS_DIVERGING.md).

## Build a map through several colors

```python
g = hv.sequential(["#1a132c", "#066fa3", "#56e243", "#f5fe98"])
g = hv.diverging(["#239bc5", "#0703c7"], ["#c6792a", "#770325"])   # low side, high side
g.report["colors"]                                                  # distance to each color
```

Pass 2 to 16 colors for a sequential map, or 1 to 16 for each side of a diverging map. The
map passes as near to them as an evenly stepped, smooth path can. Their lightness sets their
order, so include a dark and a light one. Requires `design`. See the
[method and its limits](METHODS_ROUTE.md).

## Design a map from requirements

```python
d = hv.design("sequential", "#0072b2", lightness=(20, 90), background="light")
print(d)                       # each request beside the result, then the evidence
d.map                          # the gradient, for any adapter
d.evidence.plot()              # needs matplotlib
```

`design(kind, *colors, lightness=None, background="light")` builds a
`"sequential"`, `"diverging"` or `"cyclic"` map. A sequential map passes through
its one color, a diverging map takes the hues of two, and a cyclic map takes the
hue of one or none. `lightness` is the darkest and lightest value in the map, from
0 (black) to 100 (white). If a requirement can't be met, `RequirementError` names
it and, where it finds one, suggests a nearby lightness range that works.
`error.suggestions` holds the changed arguments. `color_tolerance` sets how far a
sequential map may miss your color, `center` places the center of a diverging
map, and `cycles` applies to cyclic maps. Requires `design`. See the
[method and its limits](METHODS_DESIGN.md).

`limits=(low, high)` and `show=0.1` ask for a map in which a change of 0.1 in your
data is visible, when its ends stand for `low` and `high`. Without colors, `design` picks the
calmest named map that shows it. With colors, it builds the map and raises
`RequirementError` if the map can't show it. See [Preview your data](#preview-your-data)
for `threshold`.

## Preview your data

```python
report = hv.preview(data, "viridis", error=0.1, unit="K")    # needs design
print(report)
report.smallest_change     # one number, in the units of the data
report.hidden              # marks real detail that the colors hide
report.plot()              # needs matplotlib
hv.smallest_change("viridis", limits=(270, 310))
```

`preview(data, cmap="huevat.cobalt", limits=None, center=None, error=None, unit="", threshold=1.0, size=15)`
takes a two-dimensional array and anything `check` accepts. `limits` are the values at the
ends of the map, by default the range of the data. `center` puts a value on the middle color.
`error` is one standard deviation of your measurement error. `threshold` is the color
difference that counts as visible, in CAM16-UCS units. `size` is the width in pixels of the
surroundings that fine detail is compared with. See the
[method and its limits](METHODS_BUDGET.md).

## Choose colors from the measurement error

```python
b = hv.bins(data, "ember", error=2, unit="mm")
print(b)
plt.pcolormesh(data, cmap=b.palette, norm=b.norm())        # needs matplotlib
b.edges                    # n + 1 data values for n colors
hv.bins(cmap="balance_deep", limits=(-3, 8), center=0, error=0.5)
```

`bins(data=None, cmap=None, error=..., limits=None, center=None, unit="", confidence=0.95, round_edges=True)`
splits a range into as many colors as the measurement `error`, one standard deviation, allows.
`limits` default to the range of the data. `cmap` is a gradient, its name, or any colormap that `check`
accepts; without one it is `cobalt`, or `balance_deep` with a `center`. Two values that are two or
more colors apart differ by more than the error explains, at this `confidence`. A diverging map needs a
`center`, which gets a bin of its own. Edges are round numbers unless `round_edges=False`. A cyclic map
covers one period, by default -pi to pi. In Plotly, use `discrete_coloraxis(b.palette, b.edges)`.
See the [method and its limits](METHODS_BINS.md).

## Design a map by hand

```python
hv.studio()                                              # opens a page in your browser
hv.studio(data, limits=(270, 310), error=0.1, unit="K")  # needs design
hv.studio(path="studio.html")                            # writes the page and doesn't open it
```

`studio(data=None, limits=None, error=None, unit="", name="Your data", path=None)` returns the
path of the page. `data` is a two-dimensional array, shown with its first row at the top. Its values
are stored in the page, so don't share a page made from private data. Arrays longer than 1200 are thinned out. In
Julia, `Huevat.studio` takes the same arguments.

Maps saved for Python are ordinary huevat designs. `hv.load` checks them again, which needs `design`.
Maps saved for Julia are read by `Huevat.load`. See the [method](METHODS_ROUTE.md#in-the-studio).

## Check any colormap

```python
report = hv.check("viridis")    # needs design; names need matplotlib
print(report)
report.plot().savefig("viridis.png")
```

`check(cmap, kind=None)` takes a huevat gradient, a Matplotlib colormap or its
name, a list of hex colors, or an N by 3 array. It reports step variation under
three measures, and checks order, evenness, lightness range and small features
for normal vision, simulated color blindness and grayscale. Set `kind` to
`"sequential"`, `"diverging"` or `"cyclic"` if the guess is wrong. `report.passed`
is true when nothing is missed, and `report["verdict"]` is `passes`, `warns`
or `fails`. See the [checks and their limits](METHODS_CHECK.md).

## Color wrapped phase

```python
import numpy as np
import matplotlib.pyplot as plt
import huevat as hv
from huevat.adapters import matplotlib as hmpl

g = hv.cyclic()                 # one light-dark cycle
plt.imshow(phase, cmap=hmpl.colormap(g), norm=hmpl.phase_normalizer(),
           interpolation="nearest")
plt.imshow(hv.phase_magnitude(phase, coherence))
```

| Function | Use |
| --- | --- |
| `cyclic(color=None, cycles=1, background="light")` | Phase from -pi to pi, both ends one color; `color` sets the hue at +pi/2 |
| `cyclic(cycles=2)` | Light at 0 and pi, dark at +-pi/2; not safe for color-vision deficiency |
| `phase_magnitude(phase, magnitude, bad="#ffffff")` | RGB array for phase with a 0 to 1 magnitude, such as coherence |
| `phase_magnitude_key(size=256)` | RGBA disc to use as its legend |

A phase map also has `.at_phase(radians)`, and `.discrete(n=8)` returns the
centers of `n` equal phase bins. Phase maps work with the plotting adapters.
These functions require `design`. See the [method and its limits](METHODS_PHASE.md).

## Sample and inspect

| Operation | Use |
| --- | --- |
| `g.at(t)` | Read a color at a position from 0 to 1 |
| `g.reversed()` | Reverse a gradient |
| `g.discrete(n=9, context=None)` | Select evenly spaced colors; nine bins include a diverging neutral |
| `g.discrete(n, optimize=True, grid=257, max_seconds=10)` | Search for better-spaced positions; requires `design` |
| `summarize(source)` | Read a short summary of the color checks |
| `source.report` | Read the full numerical results |

Some counts fail the color checks and raise an error. Any count with no stored
result is checked when you ask for it, which can need `design`.
Sample positions do not set physical data-bin boundaries.
Explicit even counts retain their requested size and omit the neutral midpoint.
Named suffixes compose in either order: `gradient("balance_d_r")` equals
`gradient("balance", background="dark").reversed()`. `_d` conflicts with an
explicit `background="light"`; repeated suffixes are invalid. Creative and wild
gradients have one version: `_d` raises an error and `background` changes nothing.
`gradient_info` accepts suffixes; `gradient_names` lists base names. Hyphens work
too, as in `gradient("black-hole")`.

## Save and load

```python
hv.save(palette.labeled(labels), "palette.json")
palette = hv.load("palette.json")
colors_by_label = palette.color_map

hv.save(gradient.discrete(7), "colors.csv")
```

| Function | Use |
| --- | --- |
| `save(design, path)` | Write a file; `.json`, `.csv`, `.txt` or `.css` sets the format |
| `load(source, validate=True)` | Read a design from a JSON file, its text or a dictionary |
| `export(design, format="json")` | Return the text instead: `json`, `csv`, `hex` or `css` |
| `palette.labeled(labels)` | Attach unique labels, which are saved too; read them in `.color_map` |

Only JSON can be loaded again. CSV and hex need separate colors, so call
`.discrete(n)` on a gradient first. CSS approximates a gradient with color stops;
`tolerance=.002` and `max_stops=1025` control how closely.

`load` refuses a file whose contents were changed. It repeats the color checks for
designs that are not built in, which requires `design`. `validate=False` skips
those checks and marks the result as unchecked. Files saved by 0.1.0 load as well,
including designs that were removed since.

## Plotting

Adapters live in `huevat.adapters.matplotlib`, `.plotly` and `.ultraplot`.
In Matplotlib, `register_named()` makes the named gradients available as
`cmap="huevat.ember"`, with the same suffixes. For phase,
`phase_normalizer(center=0, period=2*pi)` wraps any angle onto one period.
For Plots.jl and Makie.jl, see the [Julia guide](JULIA.md).
See the [complete plotting examples](../examples/README.md).

## Errors

`ValueError` indicates an invalid argument. `QualityError` means a color check
failed. `ConstraintConflictError` means the fixed gradient cannot meet the
requested count under the selected rules. `SearchExhaustedError` means the
search ended without finding a passing result. Color-check errors include
their numerical report.

The [methods notes](METHODS_H1.md) describe the checks and their limits.
