# How `check` judges a colormap

`huevat.check` samples the map and asks the same questions of it that
huevat asks of its own gradients. Most limits come from the `h1-screening-v1`
profile, described in [METHODS_H1.md](METHODS_H1.md). They are engineering limits,
not thresholds measured with human viewers, and other colormap projects were
designed to other goals.

## Step variation

This is the standard deviation of the steps along the map over their mean, so
0% is perfectly even. It is reported under CAM16-UCS, CIEDE2000 and CAM16-UCS
lightness alone, because a map can be even under one and uneven under another.
Diverging maps report their less even side. These numbers are evidence and are
not themselves pass limits.

## Checks

| Check | What is measured, and the limit |
| --- | --- |
| Order is clear | Lightness never reverses by more than .002 in Oklab, per side; a diverging center is the lightest or darkest point |
| Steps are even | Oklab step variation at most 35%, largest step at most 4 times the median, and no step above .025 |
| Lightness changes steadily | 95th to 5th percentile lightness steps within a ratio of 4, and no flat run above 3% |
| Lightness range is wide | At least .4 in Oklab lightness, or .3 per diverging side |
| Small features show | A ripple of 2% of the range keeps at least 20% of the average lightness response |
| Center is neutral | Oklab chroma at most .03 |
| Two sides match | Lightness within .04, and distance from the center within 20% |
| Two sides look different | At least .04 in Oklab at 25, 50, 75 and 100% of the way out |
| Ends join (cyclic) | The gap between the ends is at most 4 median steps |
| Distant phases look different (cyclic) | At least 8 CAM16-UCS units between phases 60 degrees or more apart |

Cyclic maps use CAM16-UCS for step variation, with the same 35% limit. They are
not judged in grayscale, since a closed loop must repeat its lightness.

## Verdict

A miss for normal vision is `fails`. A miss only under simulated protan, deutan
or tritan vision, or in grayscale, is `warns`. Protan and deutan are simulated at
50, 80 and 100% severity and tritan at 100%, and the report keeps the worst.

## Differences from the screening of huevat's own gradients

- Maps are read at 65 samples, or 129 for diverging and cyclic maps. With 257
  samples of an 8-bit table, many ratios measure rounding instead of the map.
- The step limit is stated for 257 samples, so steps are scaled to that spacing.
- Lightness order uses the 8-bit tolerance for every input, and is also checked
  in grayscale.
- Colors are not rounded to 8 bits, and between table entries they are
  interpolated in sRGB. Defects narrower than a sample can be missed.

Passing `check` is therefore not the same as passing the stricter screening that
huevat applies when it builds a gradient.
