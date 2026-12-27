"""Choose how many colors a figure needs from the measurement error of its data.

``from huevat.binning import bins; print(bins(cmap="ember", limits=(0, 60), error=2, unit="mm"))``

Bins narrower than the error show noise as if it were structure. Here every bin is wide
enough that two values two or more colors apart are different, at the confidence you ask
for. See docs/METHODS_BINS.md for the method and its limits.
"""
import math
from statistics import NormalDist

from .gradients import Gradient, Palette, QualityError, QualityReport, _finite
from .space import to_hex

__all__ = ["bins", "Bins"]

NICE = (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8)      # leading digits of rounded bin widths
MOST = 65                                   # no map has this many colors that can be told apart
_NORMAL = NormalDist()


def _number(value, name):
    if hasattr(value, "item"):              # a NumPy number
        value = value.item()
    return float(_finite(value, name))


def least_width(confidence):
    """Width in measurement errors at which repeated readings differ by less, this often."""
    return math.sqrt(2)*_NORMAL.inv_cdf((1+confidence)/2)


def shares(width):
    """Shares of readings in the bin of their true value, and at most one bin away.

    ``width`` is in measurement errors. True values are taken as spread evenly over a bin.
    """
    area = lambda x: x*_NORMAL.cdf(x)+_NORMAL.pdf(x)    # the integral of the normal distribution
    return tuple(2*(area((k+1)*width)-area(k*width))/width-1 for k in (0, 1))


def _nice(least):
    """Round widths from ``least`` up, as (leading digits, power of ten)."""
    power = math.floor(math.log10(least))
    while True:
        for lead in NICE:
            if lead*10.**power >= least*(1-1e-9):
                yield lead, power
        power += 1


def _rounded(low, high, center, least, most):
    """Edges at round values, or at round distances from the center, for at most ``most`` bins."""
    for lead, power in _nice(least if center is None else least/2):
        step = lead*10.**power              # the bin width, or half of it around a center
        if center is None:
            first, last = math.floor(low/step+1e-9), math.ceil(high/step-1e-9)
            multiples, offset = range(first, last+1), 0.
        else:
            side = max(1, math.ceil((high-center)/(2*step)-.5-1e-9))
            multiples, offset = range(-2*side-1, 2*side+2, 2), center
        if len(multiples)-1 <= most:
            return tuple(_tidy(offset+round(k*lead, 1)*10.**power, step) for k in multiples)


def _tidy(value, step):
    """Drop the digits that only binary arithmetic adds."""
    return round(value, 9-math.floor(math.log10(step)))+0.


def _even(low, high, n):
    return tuple(low+(high-low)*i/n for i in range(n))+(high,)


def _extent(data):
    try:
        import numpy as np
    except ImportError:
        raise ImportError("Reading the range of your data requires numpy. Set limits=(low, high) instead") from None
    values = np.ma.masked_invalid(np.ma.asarray(data, dtype=float)).compressed()
    if not len(values):
        raise ValueError("data has no finite values")
    return float(values.min()), float(values.max())


def _limits(limits):
    try:
        low, high = limits
    except (TypeError, ValueError):
        raise ValueError("limits must be two numbers, such as (270, 310)") from None
    return _number(low, "limits"), _number(high, "limits")


def _map(cmap):
    """Display name, kind, whether huevat made it, and a function that picks n colors."""
    if isinstance(cmap, str):
        from .catalog import gradient
        name = cmap.removeprefix("huevat.")
        try:
            cmap = gradient(name)
        except ValueError:
            if name != cmap:
                raise
        else:
            return name, cmap.family, True, cmap.discrete
    if isinstance(cmap, Palette):
        raise ValueError("bins() picks colors from a continuous colormap, not from a palette")
    if isinstance(cmap, Gradient):
        return "your map", {"multihue": "sequential", "spectral": "diverging"}.get(cmap.family, cmap.family), True, cmap.discrete
    import numpy as np
    from .checker import _guess, _table
    rgb, name, _ = _table(cmap)

    def pick(n):
        from ._discrete import screen_discrete
        at = np.linspace(0, len(rgb)-1, n)
        colors = [tuple(float(np.interp(t, range(len(rgb)), channel)) for channel in rgb.T) for t in at]
        # Only neighbors are judged here. ``check`` judges the rest of a map.
        report = screen_discrete(colors, colors[n//2], "sequential", (1., 1., 1.), "filled-fields")
        if not report["screen_pass"]:
            raise QualityError(f"{n} colors of {name} can't all be told apart", report)
        return Palette(tuple(map(to_hex, colors)), QualityReport(report))
    return name, _guess(rgb), False, pick


def _pick(pick, wanted, least, step):
    """The largest palette of at most ``wanted`` colors that can be told apart."""
    n = wanted if wanted <= MOST else MOST-(MOST-wanted) % step
    while True:
        try:
            return pick(n)
        except QualityError:
            n -= step
            if n < least:
                raise


def most_bins(gradient):
    """The most colors of a gradient that can be told apart; odd for a diverging one."""
    odd = gradient._arms == "diverging"
    return len(_pick(gradient.discrete, MOST, 3 if odd or gradient.family == "cyclic" else 2, 2 if odd else 1))


def _text(value, width):
    """A data value with the digits that matter for bins of this width."""
    text = f"{value:.{max(2-math.floor(math.log10(width)), 0)}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _about(value):
    """Two significant digits, or all digits before the point."""
    return f"{float(f'{value:.2g}'):.10g}" if value < 100 else f"{value:.0f}"


def _percent(share):
    return "over 99.9%" if share > .999 else f"{100*share:.1f}%" if share > .99 else f"{100*share:.0f}%"


class Bins(QualityReport):
    """The result of ``bins``. Print it, and plot with ``cmap=b.palette, norm=b.norm()``."""

    def __init__(self, values, palette):
        super().__init__(values)
        object.__setattr__(self, "palette", palette)

    @property
    def edges(self):
        """The data values between the bins, and at both ends."""
        return self["edges"]

    @property
    def colors(self):
        return self.palette.colors

    def norm(self):
        """A Matplotlib norm that puts each value into its bin."""
        if self["kind"] == "cyclic":
            from .adapters.matplotlib import phase_normalizer
            low, high = self.edges[0], self.edges[-1]
            return phase_normalizer(center=(low+high)/2, period=high-low)
        from .adapters.matplotlib import boundary_normalizer
        return boundary_normalizer(self.palette, self.edges)

    def __repr__(self):
        return self.__str__()

    def __str__(self):
        unit = " "+self["unit"] if self["unit"] else ""
        lines = [self["summary"], "", f"Bin width{'':<22}{_about(self['width'])}{unit}",
                 f"Your measurement error{'':<9}{_about(self['error'])}{unit}",
                 f"Least width for that error{'':<5}{_about(self['least_width'])}{unit}", "", *self["notes"], "",
                 f"Edges{' ('+self['unit']+')' if unit else ''}: "+", ".join(_text(v, self["width"]) for v in self.edges)]
        return "\n".join(lines)

    def _repr_html_(self):
        from html import escape
        return f"<pre>{escape(str(self))}</pre>"


def bins(data=None, cmap=None, *, error, limits=None, center=None, unit="", confidence=.95, round_edges=True):
    """Split a range into as many colors as your measurement error allows. Returns ``Bins``.

    ``error`` is the measurement error, one standard deviation, in the units of the data.
    ``limits`` are the lowest and highest value to show, by default those of ``data``.
    ``cmap`` is anything ``huevat.check`` takes. Without one, it is "cobalt", or
    "balance_deep" with a ``center``.

    Bins are as narrow as they can be while two values that are two or more colors apart
    differ by more than the error explains, at this ``confidence``. If the map has fewer
    colors that can be told apart, the bins are wider.

    ``center``, such as 0, gets a neutral bin of its own in a diverging map, and both sides
    get the same limits. Edges are moved to round numbers unless ``round_edges=False``.
    A cyclic map covers one period, by default -pi to pi, with no edges moved.
    """
    error = _number(error, "error")
    if error <= 0:
        raise ValueError("error must be positive")
    confidence = _number(confidence, "confidence")
    if not .5 <= confidence < 1:
        raise ValueError("confidence must be at least 0.5 and below 1")
    if not isinstance(unit, str):
        raise ValueError("unit must be text")
    if not isinstance(round_edges, bool):
        raise ValueError("round_edges must be True or False")
    name, kind, ours, pick = _map(cmap if cmap is not None else "cobalt" if center is None else "balance_deep")
    if center is not None:
        center = _number(center, "center")
        if kind != "diverging" and (ours or kind == "cyclic"):
            raise ValueError(f"{name} is a {kind} map, which has no center. Choose a diverging map, such as balance_deep")
        kind = "diverging"
    elif kind == "diverging":
        raise ValueError(f"{name} is a diverging map. Say which value gets its middle color, such as center=0")
    elif kind == "cyclic" and not ours:
        raise ValueError("Only huevat's own cyclic maps can be split into bins. See hv.cyclic()")
    if limits is not None:
        low, high = _limits(limits)
    elif kind == "cyclic":
        low, high = -math.pi, math.pi
    elif data is None:
        raise ValueError("Supply data, or limits=(low, high)")
    else:
        low, high = _extent(data)
        if low == high:
            raise ValueError("Every value is the same. Set limits=(low, high)")
    if not low < high:
        raise ValueError("limits must run from low to high")
    notes, given = [], (low, high)
    if center is not None:
        reach = max(abs(low-center), abs(high-center))
        low, high = center-reach, center+reach
    round_edges = round_edges and kind != "cyclic"
    fewest, step = (3, 2) if kind == "diverging" else (3, 1) if kind == "cyclic" else (2, 1)
    least = least_width(confidence)*error
    allowed = (high-low)/least*(1+1e-9)
    if allowed < fewest:
        raise ValueError(f"The error is too large for this range: {fewest} bins of {_about(least)} need a range of {_about(fewest*least)}, "
                         f"and it is {_about(high-low)}. Widen the limits, average the data, or lower the confidence")
    count = int(min(allowed, 1e9))
    count -= (count-fewest) % step
    if round_edges and count <= 1e6:
        count = len(_rounded(low, high, center, least, math.inf))-1
    palette = _pick(pick, count, fewest, step)
    most = len(palette)
    edges = _even(low, high, most)
    while round_edges:
        edges = _rounded(low, high, center, least, len(palette))
        if len(edges)-1 == len(palette):
            break
        palette = _pick(pick, len(edges)-1, fewest, step)
    n = len(edges)-1
    width = (edges[-1]-edges[0])/n
    ratio, short = width/error, " "+unit if unit else ""
    sure, (right, near) = 2*_NORMAL.cdf(ratio/math.sqrt(2))-1, shares(ratio)
    limited = most < count
    notes.append(f"Two values that are two or more colors apart are different ({_percent(sure)} confidence). Neighboring colors may not be.")
    notes.append(f"{_percent(right).capitalize()} of values get the color of their true value, and {_percent(near)} are at most one color off.")
    if limited:
        notes.append(f"Your error would allow {count:,} bins, but {name} has only {most} colors that can be told apart. "
                     "A smooth map would show more.")
    if kind == "diverging":
        notes.append(f"The middle color holds values within {_about(width/2)}{short} of {_text(center, width)}. "
                     "Both sides have the same bins, so equal distances from it look equally strong.")
    if kind != "cyclic" and data is not None and limits is not None:
        below, above = _extent(data)
        if below < edges[0] or above > edges[-1]:
            notes.append("Some values lie outside the edges and take the end colors.")
    return Bins({"name": name, "kind": kind, "count": n, "edges": edges, "width": width, "error": error, "least_width": least,
                 "confidence": confidence, "confidence_reached": sure, "share_right": right, "share_within_one": near,
                 "limited_by": "colors" if limited else "error", "allowed_by_error": count, "center": center,
                 "limits": given, "unit": unit, "notes": notes, "screen_pass": True,
                 "summary": f"{n} colors of {name} from {_text(edges[0], width)} to {_text(edges[-1], width)}{short}, each {_about(ratio)} times your error wide.",
                 "scope": "assumes independent, normally distributed errors of one size"}, palette)
