# Constant-speed diverging maps

Construction version `uniform-diverging-v1`, December 2026. Requires `huevat[design]`.

```python
from huevat import uniform
g = uniform.diverging("#2166ac", "#b2182b", center="light")
```

## Method

Coordinates and viewing conditions are those of [constant-speed gradients](METHODS_UNIFORM.md).
Each arm is a straight line in CAM16-UCS from an exact gray (a' = b' = 0) to an
end color with the requested CAM16 hue. Both ends share one lightness and one
chroma, so the arms have equal lightness and equal distance from the center at
every step. A straight line at constant speed has even steps by construction.

The center is J' = 95 (light) or 18 (dark). For each candidate end lightness the
largest chroma that both arms can display is found. The longest arms are chosen
among those whose hues stay at least 0.0405 apart in Oklab at a quarter of the
radius and beyond. Only hue is taken from the requested colors, so a vivid
request usually comes back softer: the weaker arm limits both.

The colors turn sharply at the neutral. The recipe format needs a continuous
slope, so the parameter pauses there over 0.05% of an arm. The crease marks zero
clearly but can look like a faint edge. Rounding it over a wider region is not
offered: in trials, rounding over 3% of an arm or more failed the
normal-vision arm-distance check.

## Checks and warnings

Every `h1-screening-v1` check is measured at its original limit.

- A miss for normal vision, or a failed continuity or gamut certificate, raises an error.
- A miss only under simulated color-vision deficiency gives a
  `ColorVisionWarning`. `report["color_vision_warnings"]` lists the check, the
  conditions, the limit and the worst reading. `color_vision_safe` is then false,
  while `screen_pass` is true so that adapters accept the map.
- CAM16-UCS step variation must be at most 1% in each arm.
- Three 8-bit ratios are read at 129 samples instead of 257: speed variation,
  lightness-step ratio and arm-distance mismatch. At 257 samples one step is
  about one 8-bit level, so they measure rounding. The change was made after
  seeing maps fail on them. The original readings are in
  `report["h1_8bit_step_checks"]`.

## Results

All 66 pairs of 12 hues spaced 30 degrees apart, each with a light and a dark center:

| Hue difference | Maps built |
| --- | --- |
| 30 or 60 degrees | 2 of 48 |
| 90 degrees | 8 of 24 |
| 120 degrees or more | 44 of 60 |

All 54 maps had warnings; none passed every simulated color-vision check. Step
variation was at most 0.6%.

## Limits

- No design found so far passes every simulated color-vision check, and neither
  does the default `hv.diverging()`, the stored gradient `balance` (`#0072b2`,
  `#cc4024`). It passes all of them for simulated tritan vision, and misses these:

  | Check | Limit | Missed under | Worst, light | Worst, dark |
  | --- | --- | --- | --- | --- |
  | Lightness difference between arms | at most 0.04 | protan | 0.086 | 0.098 |
  | Distance between opposite arms (Oklab) | at least 0.04 | protan, deutan | 0.029 | 0.030 |
  | Relative difference in distance from the center | at most 0.2 | protan, light only | 0.268 | passes |

  Each miss occurs at all three simulated severities: 50, 80 and 100%.
- Evenness holds in CAM16-UCS. No human viewing study has been done.
- Simulated color vision uses Machado et al. (2009), [10.1109/TVCG.2009.113](https://doi.org/10.1109/TVCG.2009.113).
