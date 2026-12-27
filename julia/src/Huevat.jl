"""
Huevat colormaps for Plots.jl and Makie.jl.

    huevat(:ember)                 # a ColorScheme; both libraries accept it
    Huevat.load("maps.toml")       # maps designed in Python and exported
    centered(:balance, (-2, 8))    # zero on the middle color, for uneven limits
    Huevat.bins(:ember, (0, 60); error=2)    # as many colors as a measurement error allows
    wrapphase(phase)               # angles onto [-pi, pi) for a cyclic map
    phase_magnitude(phase, coh)    # RGB for phase and magnitude together
    Huevat.studio()                # a page for designing your own map
"""
module Huevat

using ColorSchemes: ColorScheme
using ColorTypes: RGB, RGBA
using Base64: base64encode
import TOML

export huevat, centered, wrapphase, phase_magnitude, phase_magnitude_key

const FORMAT = "huevat-julia-v1"
const BUNDLED = joinpath(@__DIR__, "..", "data", "huevat.toml")
const MAPS = Dict{Symbol,ColorScheme}()
const MOST_BINS = Dict{Symbol,Int}()     # how many colors of a map can be told apart

include("phase.jl")

function read_maps(path; warn=true)
    data = TOML.parsefile(path)
    get(data, "format", nothing) == FORMAT || throw(ArgumentError("$path is not a $FORMAT file"))
    maps = Dict{Symbol,ColorScheme}()
    for (name, entry) in data["maps"]
        colors = [RGB{Float64}(c...) for c in entry["colors"]]
        maps[Symbol(name)] = ColorScheme(colors, "huevat $(entry["kind"])", name)
        haskey(entry, "most_bins") ? (MOST_BINS[Symbol(name)] = entry["most_bins"]) : delete!(MOST_BINS, Symbol(name))
        missed = get(entry, "color_vision_warnings", String[])
        warn && !isempty(missed) && @warn "$name misses simulated color-vision checks: $(join(missed, "; "))"
    end
    return maps
end

"""
    Huevat.load(path) -> Dict{Symbol,ColorScheme}

Read maps saved in the studio, or written by `huevat.adapters.julia.write` in Python, and make them
available through `huevat(name)`. A map that missed simulated color-vision
checks gives a warning.
"""
function load(path)
    maps = read_maps(path)
    merge!(MAPS, maps)
    return maps
end

"""
    huevat(name) -> ColorScheme

A bundled or loaded map. Add `_d` for the dark-background version of an everyday
map and `_r` to reverse any map, as in `huevat(:ember_d_r)`.
"""
function huevat(name)
    key = replace(String(name), "-" => "_")
    reversed = endswith(key, "_r")
    base = Symbol(reversed ? chop(key; tail=2) : key)
    haskey(MAPS, base) || throw(ArgumentError("No Huevat map named $base. Huevat.available() lists them."))
    return reversed ? reverse(MAPS[base]) : MAPS[base]
end

include("centered.jl")
include("bins.jl")
include("studio.jl")

"Names that `huevat` accepts, without the `_r` variants."
available() = sort!(collect(keys(MAPS)))

# The README lists the checks that bundled maps miss.
__init__() = merge!(MAPS, read_maps(BUNDLED; warn=false))

end
