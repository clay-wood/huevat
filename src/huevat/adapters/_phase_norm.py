"""Module-level so figures that use it can be pickled; imports Matplotlib."""
from matplotlib.colors import Normalize,make_norm_from_scale
from matplotlib.scale import LinearScale
import numpy as np


@make_norm_from_scale(LinearScale)
class _LinearNorm(Normalize):
    """Declares a linear scale; otherwise colorbars would draw ticks through the wrap."""


class PhaseNorm(_LinearNorm):
    """Map any angle to its position within one period starting at vmin."""

    def __call__(self,value,clip=None):
        result,scalar=self.process_value(value)
        position=np.ma.masked_invalid((np.ma.asarray(result,dtype=float)-self.vmin)/(self.vmax-self.vmin))
        # Both ends are one color. Keep vmax at 1 so that positions increase across the range.
        wrapped=np.ma.where((position>=0)&(position<=1),position,position%1.)
        return wrapped[0] if scalar else wrapped
