# As many separate colors as a measurement error allows. This mirrors src/huevat/binning.py;
# test/reference.toml holds Python's output, and the tests compare against it.

const NICE = (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8)    # leading digits of rounded bin widths
const USUAL_BINS = 9                            # for maps whose file doesn't say how many colors can be told apart

"The result of `Huevat.bins`: `colors`, the `edges` between them, and the `limits` to give the plot."
struct Bins
    colors::Vector{RGB{Float64}}
    edges::Vector{Float64}
    limits::Tuple{Float64,Float64}
    error::Float64
    allowed_by_error::Int
    limited_by_colors::Bool
    share_right::Float64
    confidence::Float64
    name::String
end

# The normal distribution: a series whose terms are all positive, so no digits cancel.
function normal_cdf(x)
    x < 0 && return 1 - normal_cdf(-x)
    x > 8 && return 1.0
    term = total = x
    n = 1
    while term > 1e-17 * total
        n += 2
        term *= x^2 / n
        total += term
    end
    return 0.5 + total * normal_pdf(x)
end
normal_pdf(x) = exp(-x^2 / 2) / sqrt(2pi)

"The `z` with a share `confidence` of the normal distribution between `-z` and `z`."
function normal_range(confidence)
    low, high = 0.0, 8.0
    for _ in 1:60
        middle = (low + high) / 2
        2normal_cdf(middle) - 1 < confidence ? (low = middle) : (high = middle)
    end
    return high
end

"Shares of values in the bin of their true value, and at most one bin away; `width` is in errors."
function shares(width)
    area(x) = x * normal_cdf(x) + normal_pdf(x)
    return Tuple(2 * (area((k + 1) * width) - area(k * width)) / width - 1 for k in (0, 1))
end

function rounded_edges(low, high, center, least, most)
    base = center === nothing ? least : least / 2
    power = floor(Int, log10(base))
    while true
        for lead in NICE
            step = lead * 10.0^power            # the bin width, or half of it around a center
            step >= base * (1 - 1e-9) || continue
            if center === nothing
                multiples = floor(Int, low / step + 1e-9):ceil(Int, high / step - 1e-9)
            else
                side = max(1, ceil(Int, (high - center) / 2step - 0.5 - 1e-9))
                multiples = -2side-1:2:2side+1
            end
            offset = center === nothing ? 0.0 : center
            length(multiples) - 1 <= most &&
                return [round(offset + k * lead * 10.0^power; digits=9 - floor(Int, log10(step))) for k in multiples]
        end
        power += 1
    end
end

"""
    Huevat.bins(map, limits; error, center=nothing, confidence=0.95, round_edges=true) -> Bins

Split `limits` into as many colors as your measurement error allows. `error` is one standard
deviation, in the units of the data. Give the plot the colors, and the limits it returns:

    b = Huevat.bins(:ember, (0, 60); error=2)
    heatmap(x, y, z; colormap=cgrad(b.colors; categorical=true), colorrange=b.limits)    # Makie.jl
    heatmap(x, y, z; color=cgrad(b.colors; categorical=true), clims=b.limits)            # Plots.jl

Bins are as narrow as they can be while two values that are two or more colors apart differ by
more than the error explains, at this `confidence`. If the map has fewer colors that can be
told apart, the bins are wider.

A diverging map needs a `center`, such as 0. It gets a neutral bin of its own, and both sides get
the same limits. Edges are moved to round numbers unless `round_edges=false`. For a cyclic map,
`limits` are one period, such as `(-pi, pi)`, and no edges are moved.
"""
function bins(map::ColorScheme, limits; error, center=nothing, confidence=0.95, round_edges=true)
    startswith(map.category, "huevat ") || throw(ArgumentError("bins needs a Huevat map, as in Huevat.bins(:ember, limits; error)"))
    kind = chopprefix(map.category, "huevat ")
    kind == "categorical" && throw(ArgumentError("bins needs a continuous map, not a categorical palette"))
    lo, hi = limits
    all(isfinite, (lo, hi)) && lo < hi || throw(ArgumentError("limits must be two numbers, from low to high"))
    isfinite(error) && error > 0 || throw(ArgumentError("error must be positive"))
    0.5 <= confidence < 1 || throw(ArgumentError("confidence must be at least 0.5 and below 1"))
    if kind == "diverging"
        center === nothing && throw(ArgumentError("This is a diverging map. Say which value gets its middle color, such as center=0"))
        isfinite(center) || throw(ArgumentError("center must be finite"))
        reach = max(abs(lo - center), abs(hi - center))
        lo, hi = center - reach, center + reach
    elseif center !== nothing
        throw(ArgumentError("This is a $kind map, which has no center. Choose a diverging map, such as :balance_deep"))
    end
    round_edges &= kind != "cyclic"
    fewest, step = kind == "diverging" ? (3, 2) : kind == "cyclic" ? (3, 1) : (2, 1)
    least = sqrt(2) * normal_range(confidence) * error
    allowed = (hi - lo) / least * (1 + 1e-9)
    allowed >= fewest || throw(ArgumentError("The error is too large for this range: $fewest bins of $(round(least; sigdigits=2)) don't " *
                                             "fit in $(round(hi - lo; sigdigits=2)). Widen the limits, average the data, or lower the confidence"))
    count = floor(Int, min(allowed, 1e9))
    count -= mod(count - fewest, step)
    round_edges && count <= 1e6 && (count = length(rounded_edges(lo, hi, center, least, Inf)) - 1)
    most = min(count, get(MOST_BINS, Symbol(map.notes), USUAL_BINS))
    edges = round_edges ? rounded_edges(lo, hi, center, least, most) : collect(range(Float64(lo), Float64(hi); length=most + 1))
    n = length(edges) - 1
    colors = [RGB{Float64}(map[kind == "cyclic" ? (i - 0.5) / n : (i - 1) / (n - 1)]) for i in 1:n]
    width = (edges[end] - edges[1]) / n / error
    return Bins(colors, edges, (edges[1], edges[end]), error, count, most < count, shares(width)[1], 2normal_cdf(width / sqrt(2)) - 1, map.notes)
end
bins(name::Union{Symbol,AbstractString}, limits; kwargs...) = bins(huevat(name), limits; kwargs...)

function Base.show(io::IO, ::MIME"text/plain", b::Bins)
    n = length(b.colors)
    short(v) = round(v; sigdigits=6)
    share(v) = v > 0.999 ? "Over 99.9%" : v > 0.99 ? "$(round(100v; digits=1))%" : "$(round(Int, 100v))%"
    ratio = (b.edges[end] - b.edges[1]) / n / b.error
    println(io, "$n colors of $(b.name) from $(short(b.edges[1])) to $(short(b.edges[end])), each $(round(ratio; sigdigits=2)) times your error wide.")
    println(io, "Two values that are two or more colors apart are different ($(lowercase(share(b.confidence))) confidence). Neighboring colors may not be.")
    print(io, "$(share(b.share_right)) of values get the color of their true value, and $(lowercase(share(shares(ratio)[2]))) are at most one color off.")
    b.limited_by_colors &&
        print(io, "\nYour error would allow $(b.allowed_by_error) bins, but only so many colors of this map can be told apart. A smooth map would show more.")
end
Base.show(io::IO, b::Bins) = print(io, "Huevat.Bins($(length(b.colors)) colors of $(b.name), limits=$(b.limits))")
