# Constant-speed gradients

Construction version `uniform-v1`, December 2026, for sequential maps.
See also [diverging](METHODS_DIVERGING.md) and [phase](METHODS_PHASE.md) maps.

```python
from huevat import uniform

g = uniform.sequential("#8c2d04", background="light")   # needs huevat[design]
g.report["uniformity"]                                  # evenness, requested and produced color
uniform.measure(any_huevat_gradient)                    # same measurements for existing designs
```

## Method

Coordinates are CAM16-UCS (J', a', b') under D65, Y_b = 20, L_A = 64/(5 pi)
cd/m2 and average surround. Adaptation to the display white is complete (D = 1),
so every gray lies exactly at a' = b' = 0. The existing CAM02-UCS audit uses
partial adaptation and is unchanged.
The path is

    J'(t) = J0 + (J1 - J0) t
    a'(t) = a0 + v int cos(theta),   b'(t) = b0 + v int sin(theta)

so its speed is sqrt((J1 - J0)^2 + v^2) for every heading theta(t). Equal steps
in t are equal CAM16-UCS steps, and lightness is linear, for any solution.

The solver chooses a0, b0, v, J1, theta(0) and a piecewise-linear turning rate
with seven knots. Constraints: the path passes through the requested color at
the t fixed by its lightness, and stays inside sRGB. The cost prefers slow
turning, constant Oklab hue, no more chroma than the requested color, and a
pale light end. It trades appearance only; evenness is not part of the cost.
Both turning directions are tried.

SLSQP does the search, with exact derivatives of the curve, the cost and the sRGB limit.
A search is dropped after 250 evaluations, or after 80 if no curve came within 0.001 of
fitting. In about 3,200 searches that found a curve, none was that far off at 80. The same
computer always returns the same map. The search is local, so for some vivid colors a
rounding difference between computers can lead to a visibly different curve that passes the
same checks. The named gradients are stored, so they never change this way.

Chroma has to rise and fall while speed stays constant, so the curve must turn
in the (a', b') plane. A slight hue shift along the ramp is therefore inherent.
Colors on the sRGB boundary may allow no smooth curve; chroma is then reduced
in fixed steps and the report states the produced color and its distance.

The curve is delivered as 32 cubic Oklab segments in the existing recipe format,
so sampling, export, adapters and reversal need no optional packages.

## Checks: `uniform-screening-v1`

All `h1-screening-v1` checks and thresholds apply, with one change. The 8-bit
speed-variation and lightness-step-ratio checks use 65 samples instead of 257.
With 257 samples a typical ramp moves about one 8-bit level per step, so those
ratios measure rounding. Viridis and cividis fail them too, as do most ramps
built here. This change was made after seeing those failures. The original
readings are kept in `report["h1_8bit_step_checks"]`, and `h1-screening-v1`
itself is unchanged.

Two checks are added on the delivered path: CAM16-UCS step variation at most 1%
and deviation from linear J' at most 0.1.

## Results

A 216-color sRGB grid (six levels per channel) was run once with version `uniform-v1`:

| Measure | Result |
| --- | --- |
| Colors with a passing path | 216 of 216 |
| Requested color reached within 1 CAM16-UCS unit | 190 |
| More than 2 units away | 17, mostly saturated reds (worst 9.2) |
| CAM16-UCS step variation, worst | 0.9% |
| CIEDE2000 step variation, median and worst | 9% and 17% |

For comparison, viridis measures 15% and cividis 14% by CIEDE2000 on the same
65 samples. Saturated reds lose chroma because more vivid versions fail the
simulated color-vision checks. `#ff0000` is the worst case.

## Limits

- CAM16-UCS is fitted to human color-difference judgments. "Even" means even in
  that model. CIEDE2000 disagrees with it by the amounts above.
- One set of viewing conditions is modeled, for both backgrounds.
- No human viewing study has been done.

## Sources

- Li et al. (2017), CAM16 and CAM16-UCS, [10.1002/col.22131](https://doi.org/10.1002/col.22131)
- Sharma, Wu and Dalal (2005), CIEDE2000, [10.1002/col.20070](https://doi.org/10.1002/col.20070)
- Kovesi (2015), [Good Colour Maps](https://arxiv.org/abs/1509.03700)
