# Phase and magnitude colors: a flat disc in CAM16-UCS centered on gray.
# This mirrors _disc in src/huevat/_paths_design.py and to_linear in _cam16.py;
# test/reference.toml holds Python's output, and the tests compare against it.

const RGB_TO_XYZ = 100 .* [0.4123907992659595 0.357584339383878 0.1804807884018343
                           0.21263900587151036 0.715168678767756 0.07219231536073371
                           0.01933081871559185 0.11919477979462599 0.9505321522496606]
const CAT16 = [0.401288 0.650173 -0.051461
               -0.250268 1.204414 0.045854
               -0.002079 0.048952 0.953127]
const L_A, Y_B, SURROUND = 64 / 5pi, 20.0, 0.69
const F_L = let k = 1 / (5L_A + 1)
    0.2k^4 * 5L_A + 0.1 * (1 - k^4)^2 * cbrt(5L_A)
end
const WHITE = vec(sum(RGB_TO_XYZ; dims=2))
const N_REL = Y_B / WHITE[2]
const Z_EXP = 1.48 + sqrt(N_REL)
const N_BB = 0.725 * N_REL^-0.2
const ADAPT = WHITE[2] ./ (CAT16 * WHITE)
const A_WHITE = let x = (F_L .* ADAPT .* (CAT16 * WHITE) ./ 100) .^ 0.42
    r = 400 .* x ./ (x .+ 27.13)
    (2r[1] + r[2] + 0.05r[3]) * N_BB
end
const CONE_TO_RGB = inv(RGB_TO_XYZ) * inv(CAT16)
const CHROMA = (1.64 - 0.29^N_REL)^0.73 * F_L^0.25

const DISC = (J=71.0, radius=28.4, tilt=deg2rad(45), hue=deg2rad(150))

encode(v) = v <= 0.0031308 ? 12.92v : 1.055v^(1 / 2.4) - 0.055

function ucs_to_rgb(Jp, ap, bp)
    J = max(Jp / (1.7 - 0.007Jp), 1e-12)
    h = atan(bp, ap)
    M = expm1(0.0228 * hypot(ap, bp)) / 0.0228
    t = (M / (sqrt(J / 100) * CHROMA))^(1 / 0.9)
    p2 = A_WHITE * (J / 100)^(1 / (SURROUND * Z_EXP)) / N_BB
    p1 = 50000 / 13 * N_BB * 0.25 * (cos(h + 2) + 3.8)
    s, c = sincos(h)
    gamma = 23 * (p2 + 0.305) * t / (23p1 + 11t * c + 108t * s)
    a, b = gamma * c, gamma * s
    cone = map((460p2 + 451a + 288b, 460p2 - 891a - 261b, 460p2 - 220a - 6300b), Tuple(ADAPT)) do v, adapt
        r = v / 1403
        x = min(abs(r), 399.9)
        sign(r) * 100 / F_L * (27.13x / (400 - x))^(1 / 0.42) / adapt
    end
    linear(i) = CONE_TO_RGB[i, 1] * cone[1] + CONE_TO_RGB[i, 2] * cone[2] + CONE_TO_RGB[i, 3] * cone[3]
    return RGB{Float64}(clamp(encode(linear(1)), 0, 1), clamp(encode(linear(2)), 0, 1), clamp(encode(linear(3)), 0, 1))
end

function disc(x, y)
    st, ct = sincos(DISC.tilt)
    sh, ch = sincos(DISC.hue)
    return ucs_to_rgb(DISC.J + DISC.radius * x * st,
                      DISC.radius * (x * ct * ch - y * sh),
                      DISC.radius * (x * ct * sh + y * ch))
end

"""
    wrapphase(phase; center=0, period=2pi)

Wrap angles onto one period around `center`, by default [-pi, pi). Works on a
number or an array; NaN and missing pass through. Give the plot the same limits:
`clims=(-pi, pi)` in Plots.jl or `colorrange=(-pi, pi)` in Makie.jl.
"""
wrapphase(phase::Number; center=0, period=2pi) = mod(phase - center + period / 2, period) + center - period / 2
wrapphase(::Missing; kwargs...) = missing
wrapphase(phase::AbstractArray; kwargs...) = map(p -> wrapphase(p; kwargs...), phase)

"""
    phase_magnitude(phase, magnitude; bad=RGB(1, 1, 1))

Color phase (radians) and magnitude (0 to 1) together. Magnitude 0 is gray, so
phase fades out where the signal is weak. Numbers give one color and arrays give
an array of colors. NaN and missing entries take the `bad` color.
"""
function phase_magnitude(phase, magnitude; bad=RGB(1.0, 1.0, 1.0))
    fill = convert(RGB{Float64}, bad)
    return broadcast(phase, magnitude) do p, m
        (ismissing(p) || ismissing(m) || !isfinite(p) || !isfinite(m)) && return fill
        0 <= m <= 1 || throw(ArgumentError("magnitude must be in [0, 1]; scale it first"))
        s, c = sincos(p)
        return disc(m * c, m * s)
    end
end

"""
    phase_magnitude_key(size=256)

A legend for `phase_magnitude`: a disc where angle is phase and radius is
magnitude, transparent outside. The first index is x and the second is y, as Makie's
`image` expects; use `permutedims` for libraries that put y first.
"""
function phase_magnitude_key(size::Integer=256)
    16 <= size <= 4096 || throw(ArgumentError("size must be in 16:4096"))
    axis = range(-1, 1; length=size)
    return [hypot(x, y) <= 1 ? RGBA{Float64}(disc(x, y), 1.0) : RGBA{Float64}(0, 0, 0, 0) for x in axis, y in axis]
end
