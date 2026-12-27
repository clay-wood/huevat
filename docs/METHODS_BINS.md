# Colors from measurement error

Version of December 2026. Picking a count that a built-in map has no stored result for, or bins
of a map that isn't huevat's, needs `huevat[design]`.

```python
import huevat as hv

print(hv.bins(cmap="ember", limits=(0, 60), error=2, unit="mm"))
```

Bins much narrower than the error turn noise into speckle that looks like structure. Bins much
wider hide differences that you did measure. `bins` picks the narrowest width that keeps one promise.

## The promise

**Two values that are two or more colors apart are different**, at the confidence you ask for.

1. Take two measurements of the same true value, each with a normally distributed error of standard
   deviation *s*. Their difference has standard deviation √2 *s*.
2. So 95% of such pairs differ by less than 1.96 × √2 *s* = 2.77 *s*. Laboratories call this the
   repeatability limit.
3. Values that are two or more colors apart differ by more than one bin width. If a bin is at least
   2.77 *s* wide, their difference is larger than the error explains.

`confidence` replaces the 95%. The centers of neighboring bins also differ by at least this width,
but two values in neighboring bins can be as close as you like, one on each side of an edge.

## How often the color is right

The report also says how many values get the color of their true value. For bins of *k* errors, and
true values spread evenly over them, that share is 2(*A*(*k*) − *A*(0))/*k* − 1, where
*A*(*x*) = *x*Φ(*x*) + φ(*x*), and Φ and φ are the normal distribution and its density.

| Bin width | Right color | At most one color off |
| --- | --- | --- |
| 1 error | 37% | 85% |
| 2 errors | 61% | 99.2% |
| 2.77 errors (95%) | 71% | 99.94% |
| 4 errors | 80% | over 99.99% |
| 8 errors | 90% | over 99.99% |

No bin width makes every color right, because some true values always lie next to an edge.

## Choosing the edges

- **Round numbers.** The width is rounded up to 1, 1.5, 2, 2.5, 3, 4, 5, 6 or 8 times a power of ten,
  and the edges to multiples of it. So the edges can reach a little past your limits.
  `round_edges=False` keeps the limits exactly and splits them evenly.
- **A center.** In a diverging map the center gets a bin of its own, so noise around zero doesn't
  flip between two colors. Both sides have the same number of bins. Equal distances from the center
  then look equally strong, but if your limits are uneven, some colors on one side go unused.
- **Phase.** A cyclic map covers one period with equal bins that join at the ends.
- **Too few colors.** The count also has to pass the color checks of `gradient.discrete(n)`: neighbors
  must be told apart in normal and simulated color-blind vision. If the map has fewer colors than the
  error allows, the bins are wider and the report says so. Then a smooth map shows more.

## In Julia

`Huevat.bins` follows the same steps and is tested against Python's results. It reads how many colors
each map has from the file it came from. Files saved by the studio don't say, so those maps get at most 9.

## Limits

- The error is one number for the whole range. If your error grows with the value, use the largest, or
  plot the logarithm when the error is a fixed percentage.
- Errors are taken as independent and normally distributed. If neighboring pixels share an error, such
  as a drift, they can be wrong together, and a patch can take the wrong color.
- A value outside the middle color is not yet surely different from the center. With bins of 2.77 errors,
  the middle color ends 1.4 errors from it, which is 83% confidence.
- With thousands of pixels, some pairs of the same true value will be two colors apart by chance.
- Bins throw away detail on purpose. To see faint patterns that extend over many pixels, use a smooth map.
