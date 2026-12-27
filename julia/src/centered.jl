# Diverging maps for color limits that are not the same size on both sides.

"""
    centered(map, limits; center=0) -> ColorScheme

A diverging map whose middle color falls on `center` when the plot uses `limits`.
`map` is a name, as in `huevat(name)`, or a `ColorScheme`. Give the plot the same limits:

    heatmap(x, y, z; colormap=centered(:balance, (-2, 8)), colorrange=(-2, 8))       # Makie.jl
    heatmap(x, y, z; color=cgrad(centered(:balance, (-2, 8))), clims=(-2, 8))        # Plots.jl

Each side runs through all of its colors, so the shorter side changes color faster.
"""
function centered(map::ColorScheme, limits; center=0)
    lo, hi = limits
    all(isfinite, (lo, hi, center)) && lo < center < hi ||
        throw(ArgumentError("The center ($center) must be between finite limits ($lo, $hi)"))
    startswith(map.category, "huevat ") && map.category != "huevat diverging" &&
        throw(ArgumentError("This is a $(chopprefix(map.category, "huevat ")) map; only diverging maps have a center"))
    middle = (center - lo) / (hi - lo)
    short = min(middle, 1 - middle)
    short >= 0.001 || throw(ArgumentError("The center must be at least 0.1% of the range away from both limits"))
    # Enough steps for 64 on the shorter side, with the center on a sample or very near one.
    fewest = clamp(ceil(Int, 64 / short), 1024, 8192)
    steps = argmin(n -> abs(n * middle - round(n * middle)), fewest:fewest+1024)
    # Moving the center onto its sample keeps the middle color in the map exactly.
    middle = round(steps * middle) / steps
    position(t) = t <= middle ? t / 2middle : 0.5 + (t - middle) / 2(1 - middle)
    colors = [map[position(i / steps)] for i in 0:steps]
    return ColorScheme(colors, map.category, map.notes)
end
centered(name::Union{Symbol,AbstractString}, limits; center=0) = centered(huevat(name), limits; center)
