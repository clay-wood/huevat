"""Constant-speed gradients: even perceptual steps by construction.

``from huevat import uniform; g = uniform.sequential("#8c2d04")``

The path has linear CAM16-UCS lightness and constant speed in the (a', b')
plane, so every step has the same modeled size. Construction and measurement
need ``huevat[design]``; the returned gradient samples without it.

``diverging`` builds two mirrored arms, ``cyclic`` covers wrapped phase, and
``phase_magnitude`` colors phase and magnitude (such as coherence) together.
"""
from .catalog import gradient
from .gradients import ColorVisionWarning, background_rgb, from_hex
from .space import linearize

__all__ = ["sequential", "diverging", "cyclic", "phase_magnitude", "phase_magnitude_key", "measure"]


def _several(colors, least):
    if not least <= len(colors) <= 16:
        raise ValueError(f"Supply {least} to 16 colors in a list")
    for color in colors:
        from_hex(color)
    return [color.lower() for color in colors]


def sequential(color=None, *, background="light"):
    """Build an evenly stepped sequential gradient through ``color``.

    A list of colors gives a path that passes as near to each as an even, smooth
    curve allows; ``report["colors"]`` lists the distances. Their lightness sets
    their order, and the darkest and lightest are the ends.

    Light backgrounds start at the light end and dark backgrounds at the dark
    end. If no smooth in-gamut path reaches the color, its chroma is reduced;
    ``report["uniformity"]`` records the requested and produced colors. Without a
    color, this is the stored gradient "cobalt", which needs no optional packages.
    """
    if color is None and background in ("light", "dark"):
        return gradient("cobalt", background=background)
    color = "#0072b2" if color is None else color
    background_rgb(background)
    if isinstance(color, (list, tuple)):
        color = _several(color, 2)
        from ._route_design import sequential as run
        return run(color, background)
    from_hex(color)
    from ._uniform_design import generate
    return generate(color.lower(), background)


def diverging(low=None, high=None, *, center=None, background="light"):
    """Build two mirrored, evenly stepped arms from an exact neutral gray.

    ``low`` and ``high`` set the hue of each arm, not its lightness or chroma. Two
    lists of colors give arms that pass as near to each color as an even, smooth
    curve allows; ``report["colors"]`` lists the distances.
    ``center`` is "light" or "dark" and follows the background by default.
    Failed checks for normal vision raise an error. Checks missed only under simulated
    color-vision deficiency give a ``ColorVisionWarning`` and are listed in
    ``report["color_vision_warnings"]``. Without colors, this is the stored
    gradient "balance", which needs no optional packages.
    """
    if low is None and high is None and background in ("light", "dark") and center in (None, background):
        import warnings
        warnings.warn("This map misses some simulated color-vision checks. See report['color_vision_warnings'].",
                      ColorVisionWarning, stacklevel=2)
        return gradient("balance", background=background)
    low, high = "#0072b2" if low is None else low, "#cc4024" if high is None else high
    lists = [isinstance(side, (list, tuple)) for side in (low, high)]
    if any(lists):
        if not all(lists):
            raise ValueError("Supply both sides as lists of colors, or both as one color")
        low, high = _several(low, 1), _several(high, 1)
    else:
        from_hex(low), from_hex(high)
    if center not in (None, "light", "dark"):
        raise ValueError("center must be light or dark")
    background = background_rgb(background)
    if center is None:
        center = "light" if sum(w*linearize(c) for w, c in zip((.2126, .7152, .0722), background)) > .2 else "dark"
    if any(lists):
        from ._route_design import diverging as run
        return run(low, high, center, background)
    from ._paths_design import diverging as run
    return run(low.lower(), high.lower(), center, background)


def cyclic(color=None, *, cycles=1, background="light"):
    """Build an evenly stepped phase map whose two ends share one color.

    ``t`` from 0 to 1 covers -pi to +pi, and phase 0 is a lightest point.
    One light-dark cycle keeps distant phases apart under simulated color-vision
    deficiency. ``cycles=2`` is light at 0 and pi and dark at +-pi/2, and cannot
    do that. ``color`` sets the hue at +pi/2; its lightness and chroma are not matched.
    """
    if color is not None:
        from_hex(color)
    if isinstance(cycles, bool) or cycles not in (1, 2):
        raise ValueError("cycles must be 1 or 2")
    background = background_rgb(background)
    from ._paths_design import cyclic as run
    return run(color and color.lower(), cycles, background)


def phase_magnitude(phase, magnitude, *, bad="#ffffff"):
    """Color phase (radians) and magnitude (0 to 1) together; returns an RGB array.

    Magnitude 0 is gray. The CAM16-UCS difference between two values is
    proportional to the distance between them as complex numbers. Masked and
    non-finite entries take the ``bad`` color.
    """
    bad = from_hex(bad)
    from ._paths_design import phase_magnitude as run
    return run(phase, magnitude, bad)


def phase_magnitude_key(size=256):
    """RGBA disc for a legend: angle is phase, radius is magnitude; use origin="lower"."""
    if isinstance(size, bool) or not isinstance(size, int) or not 16 <= size <= 4096:
        raise ValueError("size must be an integer in [16, 4096]")
    from ._paths_design import phase_magnitude_key as run
    return run(size)


def measure(gradient):
    """Measure step evenness of any huevat gradient, per arm where it diverges.

    CAM16-UCS is the construction metric. CIEDE2000 is a separate formula that
    takes no part in construction, so it is the more independent of the two.
    """
    from ._uniform_design import measure as run
    return run(gradient)
