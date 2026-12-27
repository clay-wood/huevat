# Phase colors

Construction version `cyclic-v1`, December 2026. Requires `huevat[design]`.

```python
from huevat import uniform

g = uniform.cyclic()                              # one light-dark cycle
g = uniform.cyclic("#0072b2", cycles=1)           # blue hue at +pi/2
g = uniform.cyclic(cycles=2)                      # light at 0 and pi, dark at +-pi/2
rgb = uniform.phase_magnitude(phase, coherence)   # RGB array for imshow
```

## Closed paths

Coordinates and viewing conditions are those of [constant-speed gradients](METHODS_UNIFORM.md).
For phase phi, choose a lightness rate L'(phi) and a heading theta(phi), then integrate

    J' = J0 + int L',   (a', b') = c + int sqrt(V^2 - L'^2) (cos theta, sin theta)

The speed is V for any choice with |L'| <= V. The heading makes one full turn
at a constant rate. L' is a rounded wave with one or two cycles, so L'^2
repeats every half turn while the heading reverses. The two halves of the
(a', b') integral cancel and the path closes.

`cycles=1` puts 94% of the peak speed into lightness, and `cycles=2` puts 60%.
Given a color, the solver finds the fastest (largest) loop inside sRGB whose
hue at +pi/2 is the color's CAM16 hue. Lightness and chroma are not matched.
The defaults are fixed parameter sets found by a search that maximized the
smallest difference between distant phases.

## Checks: `cyclic-screening-v1`

| Check | Limit |
| --- | --- |
| CAM16-UCS step variation, including the wrap | at most 1% |
| Difference between the two ends | at most 1e-6 per channel |
| Smallest CAM16-UCS distance between phases 60 degrees or more apart | at least 8 |
| The same under simulated protan, deutan and tritan deficiency, `cycles=1` only | at least 8 |

The limits of 60 degrees and 8 units are engineering choices, not measured
thresholds. `report["color_vision_safe"]` states the last result for both kinds.

## Results

| Map | Normal | Protan | Deutan | Tritan | CIEDE2000 step variation |
| --- | --- | --- | --- | --- | --- |
| `cyclic()` | 29.7 | 27.3 | 28.8 | 27.9 | 10% |
| `cyclic(cycles=2)` | 29.9 | 0.3 | 0.7 | 6.3 | 16% |
| `phase_magnitude`, magnitude 1 | 28.4 | 17.6 | 15.8 | 12.8 | not measured |

Values are the smallest distance between phases at least 60 degrees apart.
Of 24 hues spaced 15 degrees apart, 17 give a passing one-cycle map. The
others are mostly greens and magenta-reds and raise `SearchExhaustedError`.
All 24 pass with two cycles.

## Phase with magnitude

Complex values z with |z| <= 1 are placed on a flat disc in CAM16-UCS centered
on gray. A flat disc preserves distance, so the difference between two values is
28.4 |z1 - z2|, and phase and magnitude are even together. The disc is tilted
45 degrees so that phase 0 is light and pi is dark. This also means lightness
changes with both phase and magnitude, so always show the disc key.

## Limits

- Any phase map repeats its lightness values, because a closed loop must return
  to where it started. In grayscale, no phase map is unambiguous.
- Two cycles cannot be made safe this way: lightness then no longer separates
  phases that a color-vision deficiency confuses.
- Fine detail is seen mostly through lightness, and lightness is momentarily
  flat at its turning points (phase 0 and pi, plus +-pi/2 with two cycles).
- Evenness holds in CAM16-UCS. No human viewing study has been done.

## Sources

- Li et al. (2017), CAM16 and CAM16-UCS, [10.1002/col.22131](https://doi.org/10.1002/col.22131)
- Machado et al. (2009), color-vision simulation, [10.1109/TVCG.2009.113](https://doi.org/10.1109/TVCG.2009.113)
- Kovesi (2015), [Good Colour Maps](https://arxiv.org/abs/1509.03700)
