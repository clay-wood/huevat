using Huevat, Test, TOML
using ColorSchemes: ColorScheme
using ColorTypes: RGB, RGBA, red, green, blue, alpha

channels(c) = (red(c), green(c), blue(c))
gap(a, b) = maximum(abs.(channels(a) .- channels(b)))

@testset "bundled maps" begin
    @test length(Huevat.available()) == 52
    @test huevat(:ember) isa ColorScheme
    @test huevat(:ember_d).colors != huevat(:ember).colors
    @test huevat("ember_d_r").colors == reverse(huevat(:ember_d).colors)
    @test length(huevat(:categorical)) == 8
    for name in (:phase, :phase2)
        @test gap(huevat(name)[1], huevat(name)[end]) < 1e-4
    end
    @test huevat("black-hole").colors == huevat(:black_hole).colors
    @test_logs min_level=Base.CoreLogging.Warn Huevat.__init__()
    @test_throws ArgumentError huevat(:nope)
end

@testset "exported files" begin
    path = tempname() * ".toml"
    write(path, """
    format = "huevat-julia-v1"
    [maps.mine]
    kind = "diverging"
    color_vision_warnings = ["lightness_difference_max (protan-100)"]
    colors = [[0.0, 0.0, 1.0], [1.0, 1.0, 1.0], [1.0, 0.0, 0.0]]
    """)
    maps = @test_logs (:warn, r"mine misses simulated color-vision checks") Huevat.load(path)
    @test maps[:mine].colors[3] == RGB(1.0, 0.0, 0.0)
    @test huevat(:mine_r).colors[1] == RGB(1.0, 0.0, 0.0)
    write(path, "format = \"other\"")
    @test_throws ArgumentError Huevat.load(path)
end

@testset "wrapphase" begin
    @test wrapphase(3pi / 2) ≈ -pi / 2
    @test wrapphase(-7pi) ≈ -pi
    @test wrapphase([0.5, 0.5 + 4pi]) ≈ [0.5, 0.5]
    @test wrapphase(450; center=180, period=360) ≈ 90
    @test isnan(wrapphase(NaN)) && ismissing(wrapphase(missing))
end

@testset "phase and magnitude" begin
    for (phase, magnitude, r, g, b) in TOML.parsefile(joinpath(@__DIR__, "reference.toml"))["rows"]
        @test gap(phase_magnitude(phase, magnitude), RGB(r, g, b)) < 1e-9
    end
    colors = phase_magnitude([0.0 NaN; 1.0 2.0], [1.0 1.0; 0.0 missing])
    @test size(colors) == (2, 2) && colors[1, 2] == colors[2, 2] == RGB(1.0, 1.0, 1.0)
    @test_throws ArgumentError phase_magnitude(0.0, 1.5)
    key = phase_magnitude_key(65)
    @test alpha(key[1, 1]) == 0 && gap(key[65, 33], phase_magnitude(0.0, 1.0)) < 0.02
end
