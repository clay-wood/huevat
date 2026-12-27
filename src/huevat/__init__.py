"""Design a colormap to your requirements, and see the evidence.

``design`` builds a map, or says which requirement can't be met. ``check`` judges
any colormap. Both need ``huevat[design]``. The stored gradients and palettes
need no other packages, and importing huevat never loads any.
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


def design(kind, *colors, lightness=None, background="light", center=None, cycles=1, color_tolerance=2.):
    from .designer import design as run
    return run(kind, *colors, lightness=lightness, background=background, center=center, cycles=cycles,
               color_tolerance=color_tolerance)


def check(cmap, *, kind=None):
    from .checker import check as run
    return run(cmap, kind=kind)


__all__ = [
    "design", "check", "sequential", "diverging", "cyclic", "phase_magnitude", "phase_magnitude_key",
    "categorical", "gradient", "gradient_names", "gradient_info",
    "save", "load", "export", "summarize",
    "Gradient", "Palette", "SampledPalette", "QualityReport", "QualityError", "SearchExhaustedError",
    "ConstraintConflictError", "ColorVisionWarning",
    "contrast", "distance", "encode", "from_hex", "gamut_map", "in_gamut",
    "linearize", "oklab_to_oklch", "oklab_to_srgb", "oklch_to_oklab",
    "srgb_to_oklab", "to_hex", "simulate", "reference", "references", "load_profile",
]
