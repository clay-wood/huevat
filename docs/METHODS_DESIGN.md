# How `design` meets requirements

`huevat.design` uses the constant-speed generators described in
[METHODS_UNIFORM.md](METHODS_UNIFORM.md), [METHODS_DIVERGING.md](METHODS_DIVERGING.md)
and [METHODS_PHASE.md](METHODS_PHASE.md), and the same pass limits. Without a
lightness range it returns the same maps as `huevat.uniform`, with one exception.
When the one-cycle phase map for a hue fails there, `design` builds it with
lightness 20 to 85 instead.

## What each requirement means

| Requirement | Sequential | Diverging | Cyclic |
| --- | --- | --- | --- |
| Color | The map passes within `color_tolerance` CAM16-UCS units of it (default 2) | Sets the hue of each side | Sets the hue at +pi/2 |
| Lightness | The two ends | The center and both ends | The darkest and lightest phase |
| Smallest change | The worst value shows `show` between `limits` | The typical value does; near the center two sides meet | The worst value does |
| Background | Low values sit at the end nearer to it | The center sits at the end nearer to it | No effect |

Lightness is CAM16-UCS J', from 0 for black to 100 for white. It is not CIELAB
L*. The delivered range must be within .5 of the requested one.

## How a lightness range changes the search

- **Sequential:** both ends are fixed. The heading, offset and speed of the path
  are solved as before.
- **Diverging:** the center and ends are fixed, so only the chroma is chosen. It
  is the largest that both hues can display.
- **Cyclic:** the range fixes the mean lightness and the speed. The heading and
  center are searched on a grid. Your hue must be at least as strong as in a loop
  centered on gray. Of the loops that also stay inside sRGB, the one whose
  distant phases differ most over all kinds of vision is kept.

## A change that must be visible

`show` is tested as in [METHODS_BUDGET.md](METHODS_BUDGET.md), with 1% of tolerance. Without
colors, `design` tests every named map of the kind. Of those that show the change, it returns
the one with the slowest color change, because a map that shows more than you need also makes
noise look like detail. Maps that pass the color-blindness checks come first. With colors, the map is built
as usual and then tested. It isn't bent to make it longer: in trials this led one-color
maps through gray or into other hues.

## When a requirement can't be met

`design` first tries the full request. If that fails, it drops the lightness
range and tries again. If the map then works, the range is at fault. If it still
fails, the color is.

For a range at fault, it moves one end at a time toward the range that worked,
then both ends if neither is enough, and bisects back to the closest whole
numbers. Every suggested range was built and passed. Suggestions are close to the
request but are not proven to be the closest.

## Limits

- A failure means the search found nothing. It does not prove that no such map
  exists.
- Diverging maps use straight sides with one hue each. A map with bent sides
  could cover ranges that these can't.
- A diverging map that misses only simulated color-blindness checks is returned
  with a `ColorVisionWarning`, as in `huevat.uniform`. So is a two-cycle map,
  without the warning; read `evidence` for both.
- The background sets the direction only. Contrast between the map and the
  background is not a requirement.
