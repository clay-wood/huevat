# huevat

**Colormaps with even steps, for scientific figures.** Works with Matplotlib, Plotly
and UltraPlot in Python, and with Makie.jl and Plots.jl in Julia.

A colormap turns numbers into colors. In a good one, equal changes in your data look
like equal changes in color. Many popular maps don't do this: they show bands that
aren't in the data and hide details that are.

![The same ripples drawn in jet and in huevat's aurora, above the size of each map's color steps](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/why.png)

Both pictures show the same data: a ramp with ripples that are equally strong from
left to right. The lower curves show how fast the color changes along each map. huevat
builds every map so that this curve is flat.

You can:

- [pick one of 32 ready-made maps](#pick-a-map), or a palette for lines and categories;
- [design a map by hand](#design-a-map-by-hand) in a page that shows every change as you make it;
- [make your own](#make-your-own-map) in code, from one color, several colors, or a list of requirements;
- [see what a map hides](#see-what-a-map-hides) in your own data, in your own units;
- [let your measurement error choose the number of colors](#let-your-measurement-error-choose-the-colors);
- [check any other colormap](#check-any-colormap) and see where it goes wrong.

## Install

**Python** (3.10 or newer):

```sh
python -m pip install "huevat[matplotlib]"
```

Use `huevat[plotly]` or `huevat[ultraplot]` for those libraries. To make, check
or preview maps, add `design`, as in `"huevat[design,matplotlib]"`.

**Julia:**

```julia
using Pkg
Pkg.add(url="https://github.com/clay-wood/huevat", subdir="julia")
```

The Julia package has all the ready-made maps and doesn't need Python.

## Your first plot

**Matplotlib.** Register the maps once, then use them by name like any other colormap:

```python
import numpy as np
import matplotlib.pyplot as plt
from huevat.adapters import matplotlib as hmpl

hmpl.register_named()

x, y = np.meshgrid(np.linspace(-3, 3, 300), np.linspace(-2, 2, 200))
height = np.exp(-x**2 - y**2) + 0.5 * np.exp(-(x - 1.5)**2 - (y - 0.5)**2)

plt.figure(figsize=(6, 3.5), layout="constrained")
plt.pcolormesh(x, y, height, cmap="huevat.aurora")
plt.colorbar(label="Height (m)")
plt.show()
```

![A smooth surface drawn with the aurora map](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-first.png)

**Makie.jl:**

```julia
using CairoMakie, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
height = [exp(-a^2 - b^2) + 0.5exp(-(a - 1.5)^2 - (b - 0.5)^2) for a in x, b in y]

fig, ax, plt = heatmap(x, y, height; colormap=huevat(:aurora))
Colorbar(fig[1, 2], plt; label="Height (m)")
fig
```

**Plots.jl** needs `cgrad` around the map, and takes the array with y first:

```julia
using Plots, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
height = [exp(-a^2 - b^2) + 0.5exp(-(a - 1.5)^2 - (b - 0.5)^2) for b in y, a in x]

heatmap(x, y, height; color=cgrad(huevat(:aurora)), colorbar_title="Height (m)")
```

## Pick a map

Start from what your numbers mean:

| Your data | Kind of map | Examples |
| --- | --- | --- |
| Runs from low to high: height, density, speed | Sequential | `cobalt`, `ember`, `aurora`, `kiln` |
| Lies on both sides of a special value: anomaly, difference, velocity | Diverging | `balance_red`, `balance_deep`, `sunrise` |
| Wraps around: phase, angle, time of day | Cyclic | `hv.cyclic()`, or `:phase` in Julia |
| Is a set of names: groups, instruments, sites | Categorical | `hv.categorical(5)`, or `:categorical` in Julia |

### Everyday maps

These have quiet colors and suit most papers and talks. The first ten are sequential
and the last seven are diverging.

![The seventeen everyday maps, with versions for light and dark backgrounds](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/maps-everyday.png)

### Creative maps

Most of these pass through several colors, so nearby values are easier to tell apart.
`firefly` keeps to one: black through olive to bright yellow.

![The ten creative maps, each beside a sample field](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/maps-creative.png)

### Wild maps

These have as many colors as we could fit while keeping the steps even. They show fine
detail well, but readers will need the colorbar.

![The five wild maps, each beside a sample field](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/maps-wild.png)

### Names

| You want | Python | Julia |
| --- | --- | --- |
| The map | `"huevat.ember"` | `huevat(:ember)` |
| The same map backwards | `"huevat.ember_r"` | `huevat(:ember_r)` |
| The version for dark backgrounds | `"huevat.ember_d"` | `huevat(:ember_d)` |
| All the names | `hv.gradient_names()` | `Huevat.available()` |

Only everyday maps have a `_d` version. On a light background, a sequential everyday map
goes from pale to dark; its `_d` version goes from dark to pale. Creative and wild maps
have one version for any background, and the sequential ones go from dark to pale.

### Color blindness

About 1 in 12 men and 1 in 200 women are color-blind. We simulate three kinds of color
blindness and repeat the checks for each.

- **These pass every check:** all ten everyday sequential maps, `aurora`, `kiln`,
  `tidepool`, `foxglove`, `firefly`, `oil_slick`, `supernova` and `hv.cyclic()`.
- **These are the safest diverging maps.** `regalia` passes for red-green color blindness,
  the common kind, and misses only for the rare blue-yellow kind. `balance_deep`,
  `sunrise`, `hummingbird` and `bonfire` keep two clearly different sides, although one
  side can look darker than the other.
- **Avoid these when color-blind readers matter:** `nebula`, `jawbreaker` and the other
  diverging maps. Some values become hard to tell apart.

`hv.gradient("balance").report["color_vision_warnings"]` lists what a map misses.

## Examples in Python

### Values above and below zero

`normalizer` puts zero on the neutral gray, even if your data reach further on one side.

```python
import numpy as np
import matplotlib.pyplot as plt
from huevat.adapters import matplotlib as hmpl

hmpl.register_named()

x, y = np.meshgrid(np.linspace(-3, 3, 300), np.linspace(-2, 2, 200))
anomaly = 8 * np.exp(-(x - 1)**2 - y**2) - 3 * np.exp(-(x + 1.2)**2 - y**2)

plt.figure(figsize=(6, 3.5), layout="constrained")
plt.pcolormesh(x, y, anomaly, cmap="huevat.balance_deep", norm=hmpl.normalizer(-3, 8, center=0))
plt.colorbar(label="Temperature anomaly (K)")
plt.show()
```

![A field with a warm and a cold patch, with zero in neutral gray](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-signed.png)

### A few separate colors

`discrete(n)` picks `n` colors and checks that neighbors can be told apart. You choose
where the bins begin and end.

```python
import numpy as np
import matplotlib.pyplot as plt
import huevat as hv
from huevat.adapters import matplotlib as hmpl

x, y = np.meshgrid(np.linspace(-3, 3, 300), np.linspace(-2, 2, 200))
rain = 60 * np.exp(-(x - 0.5)**2 / 2 - y**2)

six = hv.gradient("kiln_r").discrete(6)
edges = [0, 2, 5, 10, 20, 40, 60]

plt.figure(figsize=(6, 3.5), layout="constrained")
plt.pcolormesh(x, y, rain, cmap=hmpl.colormap(six), norm=hmpl.boundary_normalizer(six, edges))
plt.colorbar(label="Rain (mm)", ticks=edges)
plt.show()
```

![A rain field in six colors with uneven bins](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-bins.png)

### Lines and categories

```python
import numpy as np
import matplotlib.pyplot as plt
import huevat as hv

sites = ["North", "East", "South", "West"]
colors = hv.categorical(len(sites)).colors

t = np.linspace(0, 10, 200)
plt.figure(figsize=(6, 3.5), layout="constrained")
for i, (site, color) in enumerate(zip(sites, colors)):
    plt.plot(t, np.sin(t - i / 2) + 1.2 * i, color=color, linewidth=2, label=site)
plt.xlabel("Time (s)")
plt.ylim(-1.4, 5.6)
plt.legend(ncols=4)
plt.show()
```

![Four lines in the categorical palette](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-lines.png)

There are up to 12 colors, for light and dark backgrounds. Adding a category never
changes the earlier ones. With more than four, also use markers, dashes or labels.

![Categorical palettes of 4, 8 and 12 colors on light and dark backgrounds](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/palettes.png)

### Phase and other angles

A cyclic map starts and ends on the same color, so there is no false edge where the angle
wraps. This needs `huevat[design]`.

```python
import numpy as np
import matplotlib.pyplot as plt
import huevat as hv
from huevat.adapters import matplotlib as hmpl

x, y = np.meshgrid(np.linspace(-3, 3, 300), np.linspace(-2, 2, 200))
phase = 12 * np.exp(-(x**2 + y**2) / 3)         # radians, more than one turn

plt.figure(figsize=(6, 3.5), layout="constrained")
plt.pcolormesh(x, y, phase, cmap=hmpl.colormap(hv.cyclic()), norm=hmpl.phase_normalizer())
plt.colorbar(label="Phase (rad)")
plt.show()
```

![Rings of wrapped phase without a visible seam](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-phase.png)

See [more Python examples](https://github.com/clay-wood/huevat/blob/main/examples/README.md)
for Plotly, UltraPlot and dark figures.

## Examples in Julia

### Values above and below zero

Give the color limits the same size on both sides, so that zero falls on the neutral gray.

```julia
using CairoMakie, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
anomaly = [8exp(-(a - 1)^2 - b^2) - 3exp(-(a + 1.2)^2 - b^2) for a in x, b in y]

fig, ax, plt = heatmap(x, y, anomaly; colormap=huevat(:balance_deep), colorrange=(-8, 8))
Colorbar(fig[1, 2], plt; label="Temperature anomaly (K)")
fig
```

![The warm and cold patches drawn with Makie](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-makie.png)

```julia
using Plots, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
anomaly = [8exp(-(a - 1)^2 - b^2) - 3exp(-(a + 1.2)^2 - b^2) for b in y, a in x]

heatmap(x, y, anomaly; color=cgrad(huevat(:balance_deep)), clims=(-8, 8),
        colorbar_title="Temperature anomaly (K)", size=(700, 400))
```

![The warm and cold patches drawn with Plots.jl](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-plots.png)

If your limits are not the same size on both sides, `centered` moves the gray to zero:

```julia
limits = (-3, 8)
heatmap(x, y, anomaly; colormap=centered(:balance_deep, limits), colorrange=limits)           # Makie.jl
heatmap(x, y, anomaly; color=cgrad(centered(:balance_deep, limits)), clims=limits)            # Plots.jl
```

The [Julia guide](https://github.com/clay-wood/huevat/blob/main/docs/JULIA.md#values-above-and-below-a-center)
says when to use it.

### Lines and categories

```julia
using CairoMakie, Huevat

t = range(0, 10; length=200)
colors = huevat(:categorical).colors

fig = Figure()
ax = Axis(fig[1, 1]; xlabel="Time (s)")
for (i, site) in enumerate(["North", "East", "South", "West"])
    lines!(ax, t, sin.(t .- i / 2) .+ 1.2i; color=colors[i], label=site)
end
axislegend(ax)
fig
```

```julia
using Plots, Huevat

t = range(0, 10; length=200)
lines = [sin(s - i / 2) + 1.2i for s in t, i in 1:4]
plot(t, lines; palette=huevat(:categorical).colors, label=["North" "East" "South" "West"], xlabel="Time (s)")
```

See the [Julia guide](https://github.com/clay-wood/huevat/blob/main/docs/JULIA.md) for
separate colors, phase, and maps you made yourself in Python.

## Design a map by hand

The studio is a page where you pick colors and watch the map change. Open it from Python:

```python
import huevat as hv

hv.studio()
```

or from Julia:

```julia
using Huevat

Huevat.studio()
```

![The studio: colors on the left, and on the right the map, how color-blind readers see it, and a picture drawn with it](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/studio.png)

- Start from a ready-made map, or type colors such as `navy orange white`.
- Drag the markers under the map to make a color lighter or darker. Click the map to add one.
- Press **Reverse** to swap the two ends of the map.
- The page keeps the steps even and checks the map for color blindness.
- To see it on your own data, use `hv.studio(sea, error=0.02, unit="K")` in Python or
  `Huevat.studio(sea; error=0.02, unit="K")` in Julia, or open a CSV file in the page. It
  also shows the [smallest visible change](#see-what-a-map-hides).
- Save the map, and the page gives you the lines that load it in Python or Julia.

The page is a single HTML file that works offline and sends nothing anywhere. To use it in a
VS Code tab, write it to a file with `hv.studio(path="studio.html")`, right-click the file
and choose **Open in Integrated Browser**.

## Make your own map

This part is in Python and needs `huevat[design]`. A map you make can be used in
[Julia](https://github.com/clay-wood/huevat/blob/main/docs/JULIA.md) too.

**From one color**, for values that run from low to high:

```python
import huevat as hv

rust = hv.sequential("#8c2d04")         # or a color name, such as "firebrick"
```

**From two colors**, one for each side of a neutral gray:

```python
green_purple = hv.diverging("#1b7837", "#762a83")
```

**From a list of colors.** huevat finds an evenly stepped path that passes as close to them
as it can. Include a dark and a light color. This is how the creative and wild maps were made.

```python
reef = hv.sequential(["#2b0a3d", "#1d4e89", "#00b2ca", "#7dcfb6", "#fbf5c9"])
for color in reef.report["colors"]:
    print(color["color"], round(color["distance"], 1))      # 0 is exact; 1 is hard to notice
```

**From requirements.** Say what you need, and huevat builds the map or tells you which
requirement can't be met:

```python
d = hv.design("sequential", "#0072b2", lightness=(20, 90), background="light")
print(d)                 # what you asked for, what you got, and the results of the checks
```

Use the result like any other map. A notebook shows its colors when a cell ends with it:

```python
import matplotlib.pyplot as plt
import huevat as hv

rust = hv.sequential("#8c2d04")
plt.imshow([[1, 2], [3, 4]], cmap=rust)
hv.save(rust, "rust.json")              # hv.load("rust.json") reads it back
backwards = rust.reversed()
```

## See what a map hides

Two values look the same if their colors are too close. `preview` works out the smallest
change that a map can show in your data, in the units of your data. Give it your measurement
error, and it also marks the detail that is real but hidden.

```python
import numpy as np
import huevat as hv

x, y = np.meshgrid(np.linspace(0, 3, 300), np.linspace(0, 2, 200))
sea = 287 + 2.5*y + 3*np.exp(-((x - 0.8)**2 + (y - 0.8)**2) / 0.2)              # made-up temperatures
sea += 0.1*np.sin(45*x + 25*y) * np.exp(-((x - 2)**2 + (y - 0.9)**2) / 0.25)    # faint waves
sea += np.random.default_rng(0).normal(0, 0.02, sea.shape)                      # noise

report = hv.preview(sea, "huevat.cobalt", error=0.02, unit="K")
print(report)
fig = report.plot()
```

![The temperatures in cobalt, the faint waves it hides marked in orange, and the smallest visible change at each value](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-preview.png)

It works the other way round too. Say which change must show, and `design` finds the calmest
ready-made map that shows it, or tells you why none can:

```python
d = hv.design("sequential", limits=(287, 293), show=0.05)
print(d)

print(hv.smallest_change("viridis", limits=(287, 293)))     # one number, for any colormap
```

These numbers are estimates. They assume that a color difference of 1 CAM16-UCS unit is just
visible. People see repeating patterns, like these waves, below that, and can miss small, faint spots above
it. Change the assumption with `threshold=`. See the
[method and its limits](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_BUDGET.md).

## Let your measurement error choose the colors

A figure with separate colors makes a claim: this spot is in a different color, so its value is
different. Whether that is true depends on your measurement error. If the bins are much narrower than
the error, noise alone moves a value from one color to another, and the figure fills with speckle that
looks like detail. If they are much wider, they hide differences that you did measure.

`bins` finds the balance. Give it your error, and it picks the number of colors and the values where
they change:

```python
import numpy as np
import matplotlib.pyplot as plt
import huevat as hv

x, y = np.meshgrid(np.linspace(-3, 3, 150), np.linspace(-2, 2, 100))
rain = 60 * np.exp(-(x - 0.5)**2 / 3 - y**2 / 2)
rain += np.random.default_rng(0).normal(0, 3, rain.shape)          # an error of 3 mm

b = hv.bins(rain, "kiln_r", limits=(0, 60), error=3, unit="mm")
print(b)

fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.4), layout="constrained")
image = left.pcolormesh(x, y, rain, cmap=hv.gradient("kiln_r").discrete(20), vmin=0, vmax=60)
fig.colorbar(image, label="Rain (mm)")
left.set_title("20 colors: noise looks like detail")
image = right.pcolormesh(x, y, rain, cmap=b.palette, norm=b.norm())
fig.colorbar(image, label="Rain (mm)")
right.set_title(f"{len(b.colors)} colors, chosen by the error")
plt.show()
```

![The same noisy rain field in 20 colors, where it is speckled, and in the 6 colors that the error allows](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-error-bins.png)

Both pictures show the same data, with an error of 3 mm. On the left each color covers 3 mm, so noise
often moves a value by a color or more. On the right each color covers 10 mm.

**Why 10 mm?** Measure the same spot twice, and the two values will differ a little. With an error of
3 mm, they differ by less than 8.3 mm in 95 of 100 tries. (That is 2.8 times the error: 1.96 for 95%,
times √2 because both values have an error.) So no color should cover less than 8.3 mm. `bins` rounds
that up to 10 mm, to put the edges at round numbers.

**How to read the figure:**

- **Two or more colors apart:** the values really differ, with at least 95% confidence.
- **Neighboring colors:** they may not differ. 19.9 and 20.1 mm are almost the same, but fall on
  either side of an edge.
- **A single pixel:** here about 76% have the color of their true value, and nearly all the others are
  one color off. `print(b)` gives these numbers for your data.

**What to give it:**

| Setting | Meaning |
| --- | --- |
| `error=3` | Your measurement error: one standard deviation, in the units of your data |
| `limits=(0, 60)` | The range to show; without it, the range of your data. Rounding can move the ends out a little |
| `center=0` | For a diverging map: zero gets a neutral color of its own, and both sides match |
| `confidence=0.99` | Be stricter than 95%, with fewer and wider bins |
| `round_edges=False` | Keep your limits exactly, and split them evenly |

If your error is small, the map can run out of colors that readers can tell apart. The report then
says so, and a smooth map is the better choice. `bins` assumes that the error is the same size
everywhere and independent from pixel to pixel. Some maps and color counts need `huevat[design]`.

In Julia, `Huevat.bins(:kiln_r, (0, 60); error=3)` gives the same bins. The
[Julia guide](https://github.com/clay-wood/huevat/blob/main/docs/JULIA.md#colors-from-your-measurement-error)
shows how to plot them, and the
[methods note](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_BINS.md) has the formulas and limits.

## Check any colormap

```python
import huevat as hv

report = hv.check("jet")
print(report)
fig = report.plot()
```

![The report on jet: uneven steps and lightness that goes up and down](https://raw.githubusercontent.com/clay-wood/huevat/main/docs/images/example-check.png)

`check` takes a Matplotlib colormap or its name, a huevat map, or a list of colors. It tests
normal vision, simulated color blindness and grayscale.

## How it works

1. **Measure color the way eyes do.** huevat uses CAM16-UCS, a color space fitted to
   experiments on how different two colors look. Equal distances in it are meant to look like
   equal differences.
2. **Move through it at constant speed.** Each map is a path in that space. Lightness changes
   at a steady rate and so does everything else, so every step has the same size. The path is
   free to bend, and that is how it reaches different colors.
3. **Stay on the screen.** The path may use only colors that a normal (sRGB) display can show.
4. **Check the result.** The finished map is measured again after rounding to 8-bit colors: even
   steps, clear order, visible small details, a neutral center, and matching sides.
   A map that fails for normal vision is never returned. One that fails only for simulated color
   blindness comes with a warning.

**What this doesn't promise.** "Even" means even in CAM16-UCS, in ordinary viewing conditions.
Other formulas for color difference disagree with it somewhat. No study with human viewers has
been done on these maps, so look at your figure at its final size.

The details, numbers and sources are in the methods notes:
[one color](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_UNIFORM.md) ·
[several colors](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_ROUTE.md) ·
[diverging](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_DIVERGING.md) ·
[phase](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_PHASE.md) ·
[requirements](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_DESIGN.md) ·
[checks](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_CHECK.md) ·
[smallest visible change](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_BUDGET.md) ·
[bins from error](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_BINS.md) ·
[categories](https://github.com/clay-wood/huevat/blob/main/docs/METHODS_MUTED.md)

## Cite huevat

If huevat's colors are in a figure you publish, please cite it, with the version you used
(`huevat.__version__` in Python):

> Wood, C. (2026). *huevat: colormaps with even perceptual steps* [Computer software].
> https://github.com/clay-wood/huevat

```bibtex
@software{huevat,
  author = {Wood, Clay},
  title = {huevat: colormaps with even perceptual steps},
  year = {2026},
  url = {https://github.com/clay-wood/huevat}
}
```

## Credits

huevat builds on the work of others:

- even steps: CAM16-UCS, by [Li et al. (2017)](https://doi.org/10.1002/col.22131);
- color blindness: the simulation by [Machado, Oliveira and Fernandes (2009)](https://doi.org/10.1109/TVCG.2009.113);
- a second color space: [Oklab](https://bottosson.github.io/posts/oklab/), by Björn Ottosson;
- color conversions from [sketchplot](https://github.com/clay-wood/sketchplot), and reference colors from
  [Okabe and Ito](https://jfly.uni-koeln.de/color/), [ColorBrewer](https://colorbrewer2.org),
  [Matplotlib](https://matplotlib.org) and [colorcet](https://colorcet.holoviz.org).

The [sources](https://github.com/clay-wood/huevat/blob/main/docs/SOURCES.md) and
[licenses](https://github.com/clay-wood/huevat/tree/main/licenses) have the details. Much of the
code and documentation was written with the help of an AI tool, Claude. huevat itself is under
the [MIT license](https://github.com/clay-wood/huevat/blob/main/LICENSE).

## More

[Quick start](https://github.com/clay-wood/huevat/blob/main/docs/QUICKSTART.md) ·
[Python examples](https://github.com/clay-wood/huevat/blob/main/examples/README.md) ·
[Julia guide](https://github.com/clay-wood/huevat/blob/main/docs/JULIA.md) ·
[All functions](https://github.com/clay-wood/huevat/blob/main/docs/API.md) ·
[Release notes](https://github.com/clay-wood/huevat/blob/main/docs/RELEASE_NOTES.md)

Version 0.2.0 renames or removes parts of 0.1.0. Read the
[release notes](https://github.com/clay-wood/huevat/blob/main/docs/RELEASE_NOTES.md) before you upgrade.
