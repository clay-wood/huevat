# The studio page. Python's copy is src/huevat/data/studio.html; tools/build_studio.py keeps
# them the same. The page needs neither a server nor the internet.

const PAGE = joinpath(@__DIR__, "..", "data", "studio.html")
const PLACE = "<script id=\"given\" type=\"application/json\">null</script>"

"""
    Huevat.studio([data]; limits=nothing, error=nothing, unit="", name="Your data", path=nothing)

Open a page where you design a map by hand and see it change. Returns the page's path.

`data`, a matrix, becomes the picture in its preview, drawn with the first row at the top.
`limits` are the values at the ends of the map, and `error` is one standard deviation of
your measurement error. With `path="studio.html"` the page is written there instead of
opened. Save the map in the page, then read it with `Huevat.load("my_map.toml")`.
"""
function studio(data=nothing; limits=nothing, error=nothing, unit="", name="Your data", path=nothing)
    path === nothing || endswith(lowercase(path), r"\.html?") || throw(ArgumentError("path must end in .html"))
    data === nothing && (limits !== nothing || error !== nothing || !isempty(unit)) &&
        throw(ArgumentError("limits, error and unit describe your data. Supply data too"))
    given = data === nothing ? "{\"language\": \"julia\"}" : packed(data, limits, error, unit, name)
    page = path === nothing ? joinpath(mktempdir(; cleanup=false), "studio.html") : String(path)
    write(page, replace(read(PAGE, String), PLACE => replace(PLACE, "null" => given); count=1))
    path === nothing && !openpage(page) && @info "Open this page in a browser" page
    return page
end

function packed(data, limits, error, unit, name)
    data isa AbstractMatrix && minimum(size(data)) >= 2 || throw(ArgumentError("data must be a matrix of numbers"))
    if limits !== nothing
        length(limits) == 2 && all(isfinite, limits) && first(limits) < last(limits) ||
            throw(ArgumentError("limits must be two numbers, from low to high"))
    end
    error === nothing || isfinite(error) && error > 0 || throw(ArgumentError("error must be positive"))
    skip = cld(maximum(size(data)), 1200)
    values = [ismissing(v) ? NaN : Float64(v) for v in data[begin:skip:end, begin:skip:end]]
    any(isfinite, values) || throw(ArgumentError("data has no finite values"))
    low, high = extrema(filter(isfinite, values))
    low == high && ((low, high) = (low - 1, high + 1))
    # 16-bit steps between the lowest and highest value, row by row; 65535 stands for a missing one.
    steps = [isfinite(v) ? round(UInt16, 65534 * (v - low) / (high - low)) : 0xffff for v in permutedims(values)]
    number(v) = v === nothing ? "null" : string(Float64(v))
    ends = limits === nothing ? "null" : "[$(number(first(limits))), $(number(last(limits)))]"
    return string("{\"language\": \"julia\", \"width\": ", size(values, 2), ", \"height\": ", size(values, 1),
                  ", \"low\": ", low, ", \"high\": ", high, ", \"skip\": ", skip, ", \"values\": \"",
                  base64encode(reinterpret(UInt8, htol.(vec(steps)))), "\", \"limits\": ", ends, ", \"error\": ", number(error),
                  ", \"unit\": ", quoted(unit), ", \"name\": ", quoted(name), "}")
end

"A JSON string that is also safe inside a web page."
quoted(text) = string('"', join(c in ('"', '\\', '<') || iscntrl(c) ? "\\u" * string(UInt16(c); base=16, pad=4) : c for c in string(text)), '"')

function openpage(page)
    command = Sys.isapple() ? `open $page` : Sys.iswindows() ? `cmd /c start "" $page` : `xdg-open $page`
    try
        run(pipeline(command; stdout=devnull, stderr=devnull); wait=false)
        return true
    catch
        return false
    end
end
