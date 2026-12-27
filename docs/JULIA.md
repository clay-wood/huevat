# Julia guide: Makie.jl and Plots.jl

The `julia` folder holds a small package with all of huevat's ready-made maps, its
categorical palettes and its phase maps. It doesn't need Python.

```julia
using Pkg
Pkg.add(url="https://github.com/clay-wood/huevat", subdir="julia")
```

From a local copy, use `Pkg.develop(path="path/to/huevat/julia")` instead. The package is not
in Julia's General registry.

## Pick a map

`huevat(name)` returns a `ColorScheme`, and `Huevat.available()` lists the names. The
[README](../README.md#pick-a-map) shows them all.

| You want | Write |
| --- | --- |
| A map | `huevat(:ember)` |
| The same map backwards | `huevat(:ember_r)` |
| An everyday map for a dark background | `huevat(:ember_d)` |
| Colors for lines and groups | `huevat(:categorical).colors`, or `:categorical_d` on dark |
| One color, at a position from 0 to 1 | `huevat(:ember)[0.25]` |

Makie takes the map as it is: `colormap=huevat(:ember)`. Plots.jl needs `cgrad` around it:
`color=cgrad(huevat(:ember))`.

Makie arrays have x first and Plots.jl arrays have y first. That is why the examples below
write `for a in x, b in y` for one and `for b in y, a in x` for the other.

## Values above and below a center

A diverging map has its neutral color in the middle. With limits of the same size on both
sides, such as `(-8, 8)`, zero is already there. Then equal steps up and down also look
equally strong, so prefer this when you compare the two sides.

If one side is much smaller, `centered` lets both sides use all of their colors and keeps the
neutral color at zero. Give the plot the same limits:

```julia
using CairoMakie, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
anomaly = [8exp(-(a - 1)^2 - b^2) - 2exp(-(a + 1.2)^2 - b^2) for a in x, b in y]
limits = (-2, 8)

fig, ax, plt = heatmap(x, y, anomaly; colormap=centered(:balance, limits), colorrange=limits)
Colorbar(fig[1, 2], plt; label="Temperature anomaly (K)", ticks=-2:2:8)
fig
```

![A weak cold patch and a strong warm patch, with zero in neutral gray](images/example-centered.png)

```julia
using Plots, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
anomaly = [8exp(-(a - 1)^2 - b^2) - 2exp(-(a + 1.2)^2 - b^2) for b in y, a in x]
limits = (-2, 8)

heatmap(x, y, anomaly; color=cgrad(centered(:balance, limits)), clims=limits,
        colorbar_title="Temperature anomaly (K)")
```

Here 2 K of cooling gets as strong a color as 8 K of warming, so readers need the colorbar.
For a center other than zero, write `centered(:balance, (270, 310); center=273.15)`. It also
takes maps you loaded from Python.

## A few separate colors

With Makie, `contourf` takes the edges of the bins:

```julia
using CairoMakie, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
rain = [60exp(-(a - 0.5)^2 / 2 - b^2) for a in x, b in y]

fig, ax, plt = contourf(x, y, rain; levels=0:10:60, colormap=huevat(:kiln_r))
Colorbar(fig[1, 2], plt; label="Rain (mm)")
fig
```

With Plots.jl, ask `cgrad` for the number of colors:

```julia
using Plots, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
rain = [60exp(-(a - 0.5)^2 / 2 - b^2) for b in y, a in x]

heatmap(x, y, rain; color=cgrad(huevat(:kiln_r), 6; categorical=true), clims=(0, 60),
        colorbar_title="Rain (mm)")
```

## Dark figures

```julia
using CairoMakie, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
speed = [exp(-a^2 - b^2) for a in x, b in y]

with_theme(theme_black()) do
    fig, ax, plt = heatmap(x, y, speed; colormap=huevat(:teal_d))
    Colorbar(fig[1, 2], plt; label="Speed (m/s)")
    fig
end
```

```julia
using Plots, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
speed = [exp(-a^2 - b^2) for b in y, a in x]

heatmap(x, y, speed; color=cgrad(huevat(:teal_d)), background_color=:black, colorbar_title="Speed (m/s)")
```

## Phase and other angles

`:phase` has one light-dark cycle, and `:phase2` has two. `wrapphase` brings any angle onto one
turn. Give the plot the same limits:

```julia
using CairoMakie, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
phase = [12exp(-(a^2 + b^2) / 3) for a in x, b in y]       # radians, more than one turn

fig, ax, plt = heatmap(x, y, wrapphase(phase); colormap=huevat(:phase), colorrange=(-pi, pi))
Colorbar(fig[1, 2], plt; label="Phase (rad)")
fig
```

```julia
using Plots, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
phase = [12exp(-(a^2 + b^2) / 3) for b in y, a in x]

heatmap(x, y, wrapphase(phase); color=cgrad(huevat(:phase)), clims=(-pi, pi), colorbar_title="Phase (rad)")
```

For degrees, use `wrapphase(angle; period=360)` and limits of `(-180, 180)`. Don't smooth
between pixels (`interpolate=true`): averaging angles across the wrap gives false colors.

### Phase and strength together

`phase_magnitude` colors a phase by its hue and lightness, and fades it to gray where a second
value from 0 to 1, such as coherence, is low. It returns an array of colors.

```julia
using CairoMakie, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
phase = [6atan(b, a) for a in x, b in y]
coherence = [exp(-(a^2 + b^2) / 4) for a in x, b in y]

image((-3, 3), (-2, 2), phase_magnitude(phase, coherence); interpolate=false)
```

```julia
using Plots, Huevat

x = range(-3, 3; length=300)
y = range(-2, 2; length=200)
phase = [6atan(b, a) for b in y, a in x]
coherence = [exp(-(a^2 + b^2) / 4) for b in y, a in x]

plot(x, y, phase_magnitude(phase, coherence); yflip=false, aspect_ratio=:auto)
```

`phase_magnitude_key()` returns a disc to use as the legend.

## Use a map you made in Python

Write it to a file in Python:

```python
import huevat as hv
from huevat.adapters import julia

julia.write("maps.toml", {"rust": hv.sequential("#8c2d04"), "anomaly": hv.diverging()})
```

Then read the file in Julia, and use the map by its name:

```julia
Huevat.load("maps.toml")
huevat(:rust)
```

The file stores enough colors to stay within 0.002 of the design in Oklab. Loading a map that
misses simulated color-blindness checks prints a warning.

## Maintain it

`python tools/build_julia.py` rebuilds the bundled colors after a map changes, and
`--check` reports whether they are current. Test with
`julia --project=julia -e "using Pkg; Pkg.test()"`, and run the examples on this page and in the
README with `python tools/run_examples.py --julia "julia --project=path/to/env"`. GitHub runs
both when a push changes the Julia package or the examples (`.github/workflows/julia.yml`).
