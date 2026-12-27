# The smallest visible change

Version of December 2026. Requires `huevat[design]`.

```python
import huevat as hv

print(hv.smallest_change("viridis", limits=(270, 310)))     # in the units of the limits
```

## Method

1. The colormap is sampled at 1025 positions in CAM16-UCS, under the same viewing conditions as
   [constant-speed gradients](METHODS_UNIFORM.md).
2. At 129 values along the map, we look up and down for the nearest value whose color differs
   by `threshold` units. The larger of the two distances, in data units, is the smallest visible
   change at that value. Near an end of the map only one direction exists.
3. The median over the 129 values is the *typical* change and the largest is the *worst*. The
   same is done for simulated protan, deutan and tritan vision at full strength.

In a sequential map with even steps, the change is the same everywhere: the range of the
data times the threshold, divided by the length of the map. That is why one number can
describe such a map. `cobalt` is 87 units long and `oil_slick` 217, so over the same range `oil_slick`
shows changes 2.5 times smaller. An uneven map has no such number, and its worst part can be several times its
typical one. In a diverging map, the change is larger next to the center, where the
colors on the two sides are both close to gray.

With `center`, each side of the map has its own scale, and so its own smallest change.

## Hidden detail

With a measurement `error`, `preview` looks for fine detail that is real but not visible.

- **Detail** is the mean of 3 by 3 pixels, less a smooth version of the data. The smooth version is
  twice the mean over `size` pixels less the mean of that mean, which follows slopes and
  smooth hills.
- It is **real** if it is at least twice the error.
- It is **hidden** if the colors of the two values differ by less than the threshold.

Pixels near an edge or a gap in the data are left out. The share is of the real detail, not of the picture.

If the typical change is more than twice your error, `preview` names a sequential or diverging map
that would show more: the calmest that reaches twice the error, or else the finest. It names
only maps that pass the color-blindness checks. If the change is smaller than your error, noise can look like detail.

## Limits

- **The threshold is an assumption.** The default, 1 CAM16-UCS unit, is a round number for a difference that is just
  visible between large patches side by side. It was not measured for figures.
- What people see depends on size and shape. Repeating patterns can be seen below the threshold, and small,
  isolated features can be missed above it. So the hidden share is a guide for comparing maps,
  not a prediction of what a reader will see. Look at your figure at its final size.
- Matching a color to a colorbar is harder than comparing neighbors, so reading a value from
  the figure is less exact than these numbers.
- Data drawn with fewer pixels than they have lose detail before any color is chosen. `preview`
  doesn't account for that.
- The error is one number for the whole field.
- No study with human viewers has been done.
