# Huevat.jl

Colormaps with even perceptual steps for scientific figures, for
[Makie.jl](https://docs.makie.org) and [Plots.jl](https://docs.juliaplots.org). It holds the
ready-made maps, categorical palettes and phase maps of
[huevat](https://github.com/clay-wood/huevat), and doesn't need Python.

```julia
using Pkg
Pkg.add("Huevat")
```

```julia
using CairoMakie, Huevat

heatmap(rand(20, 20); colormap=huevat(:ember))
```

Plots.jl needs `cgrad` around the map: `heatmap(rand(20, 20); color=cgrad(huevat(:ember)))`.

- `Huevat.available()` lists the maps, and the
  [main README](https://github.com/clay-wood/huevat#pick-a-map) shows them.
- `centered` keeps zero on the neutral color when the limits are uneven.
- `wrapphase` and `phase_magnitude` are for angles.
- `Huevat.studio()` opens a page where you design a map, and `Huevat.load` reads it back.

The [Julia guide](https://github.com/clay-wood/huevat/blob/main/docs/JULIA.md) has examples of
each. The maps are built and checked by the Python package; its
[methods notes](https://github.com/clay-wood/huevat#how-it-works) say how, and what the checks don't promise.

## Cite and credits

Please cite huevat if its colors are in a figure you publish: see [CITATION.bib](CITATION.bib).
The [main README](https://github.com/clay-wood/huevat#credits) credits the color science it builds
on. Much of the code and documentation was written with the help of an AI tool, Claude. MIT license.
