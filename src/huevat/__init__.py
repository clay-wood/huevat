"""Design a colormap to your requirements, and see the evidence.

``design`` builds a map, or says which requirement can't be met. ``check`` judges
any colormap. ``preview`` shows what a colormap can and can't show in your data. All
three need ``huevat[design]``. ``bins`` picks the number of colors that your measurement
error allows. The stored gradients and palettes need no other packages, and importing
huevat never loads any.
"""

from .space import (
    contrast,
    distance,
    encode,
    from_hex,
    gamut_map,
    in_gamut,
    linearize,
    oklab_to_oklch,
    oklab_to_srgb,
    oklch_to_oklab,
    srgb_to_oklab,
    to_hex,
)
from .vision import simulate
from .references import reference, references, load_profile
from .gradients import (Gradient, Palette, SampledPalette, QualityReport, QualityError,
                        SearchExhaustedError, ConstraintConflictError, ColorVisionWarning)
from .uniform import sequential, diverging, cyclic, phase_magnitude, phase_magnitude_key
from .categorical import categorical
from .sampling import summarize
from .catalog import gradient, gradient_names, gradient_info
from .saving import export, save, load
from ._version import __version__


def design(kind, *colors, lightness=None, background="light", center=None, cycles=1, color_tolerance=2.,
           limits=None, show=None, threshold=1.):
    from .designer import design as run
    return run(kind, *colors, lightness=lightness, background=background, center=center, cycles=cycles,
               color_tolerance=color_tolerance, limits=limits, show=show, threshold=threshold)


def check(cmap, *, kind=None):
    from .checker import check as run
    return run(cmap, kind=kind)


def preview(data, cmap="huevat.cobalt", *, limits=None, center=None, error=None, unit="", threshold=1., size=15):
    from .budget import preview as run
    return run(data, cmap, limits=limits, center=center, error=error, unit=unit, threshold=threshold, size=size)


def smallest_change(cmap, limits, *, center=None, threshold=1.):
    from .budget import smallest_change as run
    return run(cmap, limits, center=center, threshold=threshold)


def bins(data=None, cmap=None, *, error, limits=None, center=None, unit="", confidence=.95, round_edges=True):
    from .binning import bins as run
    return run(data, cmap, error=error, limits=limits, center=center, unit=unit, confidence=confidence, round_edges=round_edges)


def studio(data=None, *, limits=None, error=None, unit="", name="Your data", path=None):
    """Open a page where you design a map by hand and see it change; returns the page's path.

    ``data``, a two-dimensional array, becomes the picture in its preview, drawn with the
    first row at the top. ``limits`` are the values at the ends of the map, and ``error`` is
    one standard deviation of your measurement error. With ``path="studio.html"`` the page
    is written there instead of opened. The page works offline, and your data stay in it.
    """
    from ._studio import studio as run
    return run(data, limits=limits, error=error, unit=unit, name=name, path=path)


__all__ = [
    "studio", "design", "check", "preview", "smallest_change", "bins", "sequential", "diverging", "cyclic", "phase_magnitude", "phase_magnitude_key",
    "categorical", "gradient", "gradient_names", "gradient_info",
    "save", "load", "export", "summarize",
    "Gradient", "Palette", "SampledPalette", "QualityReport", "QualityError", "SearchExhaustedError",
    "ConstraintConflictError", "ColorVisionWarning",
    "contrast", "distance", "encode", "from_hex", "gamut_map", "in_gamut",
    "linearize", "oklab_to_oklch", "oklab_to_srgb", "oklch_to_oklab",
    "srgb_to_oklab", "to_hex", "simulate", "reference", "references", "load_profile",
]
