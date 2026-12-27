# The Muted categorical palette

Muted is the palette of `categorical()`. It replaces Clearer, the default of 0.1.0,
whose colors share nearly one lightness and so merge under simulated color
blindness and in grayscale. Clearer was removed in 0.2.0.

The table shows the CAM16-UCS distance between the two most similar colors,
taking the worst of simulated protan, deutan and tritan vision at full severity
(Machado et al. 2009), on a light background.

| Colors | Muted | Clearer | Okabe-Ito |
| --- | --- | --- | --- |
| 4 | 17.7 | 6.4 | 10.6 |
| 6 | 12.9 | 6.0 | 10.6 |
| 8 | 10.7 | 5.5 | 10.6 |
| 12 | 9.2 | 5.0 | - |

## Construction

The first eight colors are the smallest change from Clearer's look, measured in
CAM16-UCS, that meets fixed floors on normal and simulated distance, a
2.5 L* gap in grayscale between any two colors, and 3:1 contrast with the
background. Colors 9 to 12 were then added to keep simulated distance as large as
possible at muted chroma. Dark-background colors were found the same way, with
similar hues. The searches are local, so better palettes may exist.

Every count from 2 to 12 passes huevat's `h1-screening-v1` data-mark checks. The
colors are a fixed list: the first n are always the same.

## Limits

- The distances are model results, not tests with viewers.
- Eight colors differ by as little as 2.6 L* in grayscale, and colors 10 to 12 can
  match an earlier one. Add markers, dashes or direct labels.
- The search was run once. The test suite rechecks the fixed colors; it does not
  repeat the search.
