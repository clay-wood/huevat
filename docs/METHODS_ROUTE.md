# Maps through several colors

Construction version `route-v1`, December 2026. Requires `huevat[design]`.

```python
import huevat as hv

ramp = hv.sequential(["#1a132c", "#066fa3", "#56e243", "#f5fe98"])
signed = hv.diverging(["#239bc5", "#0703c7"], ["#c6792a", "#770325"])    # low side, high side
for color in ramp.report["colors"]:
    print(color)                    # each color, and how near the map comes to it
```

## Method

Coordinates and viewing conditions are those of [constant-speed gradients](METHODS_UNIFORM.md),
and so is the path: lightness J' is linear, and the point moves at constant speed in
the (a', b') plane. Every such path has even steps, whichever way it turns. Its direction is
therefore free, and is used to reach the colors.

1. Each color is placed at the point of the map that has its lightness. The order of
   your list doesn't matter. The darkest and lightest colors set the two ends.
2. The solver chooses the starting point, the speed, the starting direction and a
   piecewise-linear turning rate: 7 knots for up to 6 colors, 15 for more. It minimizes the
   squared distance to the colors plus a small penalty on turning, with every point inside sRGB.
3. If the result fails a check, it tries again with a penalty 4, 16 and 64 times as large, which
   gives a smoother path that may pass further from the colors.

A diverging map solves its two sides from one neutral gray, J' = 95 (light) or 18 (dark). Both
sides end at the same lightness, the mean of the two outermost colors, and share one
speed, so they match in lightness step by step. They need not match in colorfulness.
At the neutral, the path pauses as described for [diverging maps](METHODS_DIVERGING.md).

The search is local, so it does not prove that no nearer path exists. It is run until the
result settles, and small rounding differences between computers then change a color by much
less than can be noticed. With a few, widely spaced colors that sRGB cannot reach, two quite different
paths can be almost equally near; more colors along the way make the choice clear.

## Checks and warnings

The checks and limits are those of [one-color maps](METHODS_UNIFORM.md) and
[diverging maps](METHODS_DIVERGING.md). A miss for normal vision blocks the map. A miss only
under simulated color blindness gives a `ColorVisionWarning` and is listed in
`report["color_vision_warnings"]`.

## Results

These are the stored maps that were built this way. Distances are in CAM16-UCS units, from the
colors in `gradient_info(name)["colors"]`. Step variation is for the less even side.

| Map | Colors | Mean and largest distance | Step variation, CAM16-UCS | CIEDE2000 |
| --- | --- | --- | --- | --- |
| `aurora` | 6 | 0.4, 0.6 | under 0.1% | 14% |
| `kiln` | 6 | 0.6, 1.2 | under 0.1% | 14% |
| `tidepool` | 6 | 0.3, 0.4 | under 0.1% | 10% |
| `foxglove` | 6 | 0.9, 2.1 | under 0.1% | 15% |
| `firefly` | 5 | 2.0, 3.5 | under 0.1% | 12% |
| `nebula` | 6 | 0.2, 0.3 | under 0.1% | 22% |
| `sunrise` | 8 | 0.2, 0.3 | 0.6% | 12% |
| `hummingbird` | 6 | 1.0, 1.2 | 0.6% | 18% |
| `geode` | 8 | 0.5, 1.2 | 0.6% | 8% |
| `bonfire` | 8 | 0.5, 1.0 | 0.6% | 12% |
| `oil_slick` | 11 | 0.2, 0.5 | under 0.1% | 12% |
| `supernova` | 9 | 0.2, 0.3 | under 0.1% | 15% |
| `jawbreaker` | 11 | 0.2, 0.3 | 0.1% | 17% |
| `mantis_shrimp` | 20 | 0.9, 3.2 | 1.0% | 15% |
| `black_hole` | 24 | 0.2, 0.3 | 0.6% | 17% |
| `balance_deep` | 8 | 2.4, 4.2 | 0.6% | 13% |
| `balance_deep_d` | 6 | 1.4, 2.4 | 0.6% | 14% |

## Limits

- The colors were chosen by eye. Only the evenness is computed.
- How colorful a map can be depends on the hue and the lightness. A display shows teal of middle
  lightness at a CAM16-UCS colorfulness of only about 23, against 38 for blue. A path that crosses
  such a region away from the edge of sRGB looks gray there; put a color on the edge to avoid it.
- CIEDE2000 finds these maps less even than CAM16-UCS does, by the amounts in the table.
- No study with human viewers has been done.

## In the studio

The [studio page](API.md#design-a-map-by-hand) has its own solver, written in JavaScript. It builds
the same kind of path and minimizes the same cost under the same sRGB limits, but as damped
least squares with an augmented Lagrangian instead of SLSQP. It applies the same checks and limits,
and `hv.load` repeats them.

We compared it with the Python solver in December 2026:

- We rebuilt the 16 ready-made maps that come from lists of colors. 14 were within 0.05 CAM16-UCS
  units of the stored map. `mantis_shrimp` and `balance_deep` differed by up to 11 and 12.4.
- For 44 sets of 3 to 8 random colors, its cost was lower than Python's in 16, higher in 6 and
  within 2% in 22. A problem with several good paths can end on a different one.
- All the maps it returned passed `hv.load`, with the same warnings.

So load the file you saved instead of rebuilding the map from its colors. While you drag, the
page searches only near the last map; when you let go, it searches from every start again.
Colors that are almost black or white are moved slightly, because a path can't start on the edge of sRGB.
