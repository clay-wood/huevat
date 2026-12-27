"""The smallest change in your data that a colormap can show, in the units of the data.

``from huevat.budget import preview; print(preview(field, "viridis", error=0.1, unit="K"))``

Colors that differ by less than ``threshold`` CAM16-UCS units count as the same.
Dividing that by how fast a map changes color gives the smallest visible change.
Needs ``huevat[design]``. See docs/METHODS_BUDGET.md for the method and its limits.
"""
import math

import numpy as np

from . import _cam16 as cam
from .checker import VISIONS, _guess, _resample, _table
from .evaluation import condition_colors
from .gradients import QualityReport, _finite

__all__ = ["preview", "smallest_change", "Preview"]

THRESHOLD = 1.                  # CAM16-UCS units; an assumption, see docs/METHODS_BUDGET.md
FINE = 1025                     # samples of a map
POINTS = 129                    # values at which the smallest visible change is read
CERTAIN = 2.                    # a difference of this many measurement errors is taken as real
SEEN = VISIONS[:4]
UNEVEN = 1.25                   # worst over typical change; above this the report gives both


def _number(value, name):
    if isinstance(value, np.generic):
        value = value.item()
    return float(_finite(value, name))


class _Scale:
    """Data values to positions in the map and back: straight, or with ``center`` in the middle."""

    def __init__(self, limits, center=None):
        try:
            low, high = limits
        except (TypeError, ValueError):
            raise ValueError("limits must be two numbers, such as (270, 310)") from None
        low, high = _number(low, "limits"), _number(high, "limits")
        if not low < high:
            raise ValueError("limits must run from low to high")
        self.values, self.positions = np.array([low, high]), np.array([0., 1.])
        if center is not None:
            center = _number(center, "center")
            if not low < center < high:
                raise ValueError("center must lie between the limits")
            self.values, self.positions = np.array([low, center, high]), np.array([0., .5, 1.])

    def position(self, value):
        return np.interp(value, self.values, self.positions)

    def value(self, position):
        return np.interp(position, self.positions, self.values)


def _views(rgb):
    """CAM16-UCS colors of a finely sampled map under each kind of vision."""
    fine = _resample(rgb, FINE)
    return {v: cam.from_srgb(condition_colors(fine, "normal" if v == "normal" else v+"-100")[0]) for v in SEEN}


def _reach(ucs, threshold):
    """Positions on either side of each point where the color first differs by the threshold."""
    n = len(ucs)
    points = np.linspace(0, n-1, POINTS).round().astype(int)
    ends = np.full((POINTS, 2), np.nan)
    pending = [(points, np.arange(POINTS), side) for side in (0, 1)]
    width = 128                 # most colors differ within a short stretch, so look there first
    while pending:
        later = []
        for start, rows, side in pending:
            steps = np.arange(width)
            at = start[:, None]+(steps if side else -steps)
            inside = (at >= 0) & (at < n)
            line = np.linalg.norm(ucs[np.clip(at, 0, n-1)]-ucs[start][:, None], axis=2)
            far = (line >= threshold) & inside
            hit = far.any(axis=1)
            k, found = far.argmax(axis=1)[hit], np.flatnonzero(hit)
            before = line[found, k-1]
            ends[rows[hit], side] = (k-1+(threshold-before)/(line[found, k]-before))/(n-1)
            again = ~hit & inside[:, -1]
            if again.any():
                later.append((start[again], rows[again], side))
        pending, width = later, width*4
    return points/(n-1), ends


def _changes(ucs, scale, threshold):
    """Smallest visible change in data units along the map; the larger of up and down."""
    at, ends = _reach(ucs, threshold)
    return _in_data(at, ends, scale)


def _in_data(at, ends, scale):
    here = scale.value(at)
    down = here-scale.value(at-ends[:, 0])
    up = scale.value(at+ends[:, 1])-here
    both = np.stack([down, up])
    known = np.isfinite(both).any(axis=0)
    result = np.full(POINTS, np.inf)
    result[known] = np.nanmax(both[:, known], axis=0)
    # A step up from near the top leaves the map, so only a step down counts there, and the reverse.
    return here, result


def _judge(rgb, scale, threshold):
    curves = {}
    for vision, ucs in _views(rgb).items():
        values, change = _changes(ucs, scale, threshold)
        worst = int(np.argmax(change))
        curves[vision] = {"typical": float(np.median(change)), "worst": float(change[worst]),
                          "worst_at": float(values[worst]), "change": change.tolist()}
    return values, curves


def _threshold(value):
    value = _number(value, "threshold")
    if value <= 0:
        raise ValueError("threshold must be positive")
    return value


def smallest_change(cmap, limits, *, center=None, threshold=THRESHOLD):
    """The smallest change in the data that ``cmap`` can show between ``limits``.

    It is in the units of the data, for normal vision, at a typical value. ``cmap``
    is anything ``huevat.check`` takes. ``center`` places that value on the middle
    color. Read ``preview`` for the worst value and for color blindness.
    """
    _, curves = _judge(_table(cmap)[0], _Scale(limits, center), _threshold(threshold))
    return curves["normal"]["typical"]


def _detail(data, valid, scale, ucs, error, threshold, size):
    """Fine detail that is larger than the error, and the part whose colors are too close."""
    from scipy.ndimage import minimum_filter, uniform_filter
    # Center the values first, so that small detail on a large offset keeps its digits.
    offset = float(data[valid].mean())
    centered = np.where(valid, data-offset, 0.)
    near, mean = uniform_filter(centered, 3), uniform_filter(centered, size)
    # Twice the mean less the mean of means follows slopes and smooth hills exactly, so only fine detail is left.
    far = 2*mean-uniform_filter(mean, size)
    # Leave out the pixels whose surroundings reach past the edge or a gap in the data.
    whole = minimum_filter(valid.astype(np.uint8), 2*size-1, mode="constant", cval=0) > 0
    real = whole & (np.abs(near-far) >= CERTAIN*error)
    near, far = near+offset, far+offset
    at = [np.stack([np.interp(scale.position(v[real]), np.linspace(0, 1, FINE), c) for c in ucs.T], axis=-1) for v in (near, far)]
    hidden = np.zeros(data.shape, bool)
    hidden[real] = np.linalg.norm(at[0]-at[1], axis=-1) < threshold
    return real, hidden


def _finer(kind, scale, threshold, target):
    """The calmest built-in map that shows ``target``, or else the finest one."""
    options = [o for o in stored_options(kind, scale, threshold) if o["color_vision_safe"]]
    enough = [o for o in options if o["typical"] <= target]
    return (enough[-1] if enough else options[0]) if options else None


_LENGTHS = {}                   # what each built-in map can show, per threshold


def stored_options(kind, scale, threshold=THRESHOLD, background="light"):
    """Every built-in map of a kind with its smallest visible change, finest first."""
    from .catalog import gradient, gradient_info, gradient_names
    if kind == "cyclic":
        return []
    result = []
    for name in gradient_names(family=kind):
        key = name+("_d" if background == "dark" and gradient_info(name)["group"] == "everyday" else "")
        if (key, threshold) not in _LENGTHS:
            g = gradient(key)
            ucs = cam.from_srgb(_resample(np.array(g._samples(257)), FINE))
            _LENGTHS[key, threshold] = *_reach(ucs, threshold), bool(g.report.get("color_vision_safe", True))
        *reach, safe = _LENGTHS[key, threshold]
        _, change = _in_data(*reach, scale)
        result.append({"name": key, "typical": float(np.median(change)), "worst": float(change.max()), "color_vision_safe": safe})
    return sorted(result, key=lambda o: o["typical"])


def _digits(value):
    """Two significant digits, without an exponent for everyday sizes."""
    if not math.isfinite(value):
        return "nothing"
    if value == 0:
        return "0"
    places = 1-math.floor(math.log10(abs(value)))
    return f"{value:.1e}" if places > 6 or places < -5 else f"{value:.{max(places, 0)}f}"


def _near(value, size):
    """A data value with enough digits to tell apart steps of ``size``."""
    return f"{value:.{min(max(1-math.floor(math.log10(size)), 0), 8)}f}" if 0 < size < math.inf else f"{value:g}"


class Preview(QualityReport):
    """The result of ``preview``. Print it, read ``.to_dict()``, or call ``.plot()``.

    ``hidden`` marks the pixels whose fine detail is larger than the measurement
    error but smaller than the colors can show. It is None without an error.
    """

    def __init__(self, values, arrays):
        super().__init__(values)
        object.__setattr__(self, "_arrays", arrays)

    @property
    def smallest_change(self):
        """In the units of the data, for normal vision, at a typical value."""
        return self["vision"]["normal"]["typical"]

    @property
    def hidden(self):
        return self._arrays["hidden"]

    def __repr__(self):
        return self.__str__()

    def __str__(self):
        unit = " "+self["unit"] if self["unit"] else ""
        normal, low, high = self["vision"]["normal"], *self["limits"]
        lines = [f"{self['name']} from {_near(low, normal['typical'])} to {_near(high, normal['typical'])}{unit}", self["summary"], ""]
        lines.append(f"Smallest visible change{' ('+self['unit']+')' if unit else '':<12}{'typical':>12}{'worst':>10}")
        for vision, row in self["vision"].items():
            lines.append(f"  {vision:<33}{_digits(row['typical']):>12}{_digits(row['worst']):>10}")
        if self["error"] is not None:
            lines.append(f"  {'your measurement error':<33}{_digits(self['error']):>12}")
        lines += ["", *self["notes"]]
        return "\n".join(lines).rstrip()

    def plot(self):
        """Draw the data, the detail its colors hide, and the smallest visible change; returns a Figure."""
        from ._preview_plot import draw
        return draw(self)

    def _repr_html_(self):
        from html import escape
        return f"<pre>{escape(str(self))}</pre>"


def _field(data):
    values = np.ma.filled(np.ma.asarray(data, dtype=float), np.nan)
    if values.ndim != 2:
        raise ValueError("data must be a two-dimensional array of numbers")
    valid = np.isfinite(values)
    if not valid.any():
        raise ValueError("data has no finite values")
    return values, valid


def _summary(name, normal, error, unit, share, finer):
    typical, unit = normal["typical"], " "+unit if unit else ""
    text = f"{name} can show changes of about {_digits(typical)}{unit}"
    text += "" if normal["worst"] <= UNEVEN*typical else f", but only {_digits(normal['worst'])}{unit} in its worst part"
    if error is None:
        return text+"."
    if typical <= CERTAIN*error:
        return text+(f". That is finer than your error of {_digits(error)}{unit}, so noise may look like detail."
                     if typical < error else ", which matches your measurement error well.")
    text += f", {typical/error:.0f} times your measurement error."
    if share:
        text += f" By this estimate it hides {'under 1' if share < .01 else f'{100*share:.0f}'}% of the fine detail that is clearly real."
    if finer and finer["typical"] < typical:
        text += f" {finer['name']} would show {_digits(finer['typical'])}{unit}."
    return text


def preview(data, cmap="huevat.cobalt", *, limits=None, center=None, error=None, unit="", threshold=THRESHOLD, size=15):
    """See what ``cmap`` shows and hides in your ``data``. Returns a ``Preview``.

    ``data`` is a two-dimensional array. ``limits`` are the values at the two ends
    of the map, by default the range of the data. ``center`` puts one value, such as
    0, on the middle color. ``error`` is the measurement error (one standard
    deviation) in the units of the data; with it, the preview marks fine detail
    that is real but hidden. ``size`` is the width in pixels of the surroundings
    that fine detail is compared with.

    ``threshold`` is the smallest color difference that counts as visible, in
    CAM16-UCS units. It is an assumption: people see repeating patterns below it
    and can miss small, faint features above it.
    """
    values, valid = _field(data)
    if error is not None:
        error = _number(error, "error")
        if error <= 0:
            raise ValueError("error must be positive")
    if not isinstance(unit, str):
        raise ValueError("unit must be text")
    if isinstance(size, bool) or not isinstance(size, int) or size < 5 or size % 2 == 0:
        raise ValueError("size must be an odd number of pixels, 5 or more")
    threshold = _threshold(threshold)
    if limits is None:
        limits = float(values[valid].min()), float(values[valid].max())
        if limits[0] == limits[1]:
            raise ValueError("Every value is the same. Set limits=(low, high)")
        if center is not None:      # both sides must exist
            middle = _number(center, "center")
            reach = max(abs(v-middle) for v in limits)
            limits = middle-reach, middle+reach
    scale = _Scale(limits, center)
    rgb, name, kind = _source(cmap)
    kind = kind or _guess(rgb)
    positions, vision = _judge(rgb, scale, threshold)
    real = hidden = share = finer = None
    notes = []
    if error is not None:
        if min(values.shape) > 3*size:
            real, hidden = _detail(values, valid, scale, _views(rgb)["normal"], error, threshold, size)
            share = float(hidden.sum()/real.sum()) if real.any() else None
            if share is None:
                notes.append("No fine detail in the data is clearly larger than the error.")
        else:
            notes.append(f"The data are too small to look for hidden detail; it needs more than {3*size} pixels each way.")
        if vision["normal"]["typical"] > CERTAIN*error:
            finer = _finer(kind, scale, threshold, CERTAIN*error)
    outside = float(((values < scale.values[0]) | (values > scale.values[-1]))[valid].mean())
    if outside:
        notes.append(f"{'Under 1' if outside < .01 else f'{100*outside:.0f}'}% of the values lie outside the limits and take the end colors.")
    notes.append(f"Assumes that a color difference of {threshold:g} CAM16-UCS unit{'' if threshold == 1 else 's'} is just visible.")
    return Preview({"name": name, "kind": kind, "limits": (float(scale.values[0]), float(scale.values[-1])),
                    "center": None if center is None else float(scale.values[1]), "unit": unit, "error": error,
                    "threshold": threshold, "vision": vision, "values": positions.tolist(), "hidden_share": share,
                    "outside_limits": outside, "finer": finer, "size": size, "notes": notes, "screen_pass": True,
                    "summary": _summary(name, vision["normal"], error, unit, share, finer),
                    "scope": "color-model estimate; not a test with human viewers"},
                   {"data": values, "rgb": rgb, "real": real, "hidden": hidden, "scale": scale})


def _source(cmap):
    """As ``check`` reads a colormap, with ``huevat.`` names known without registering them."""
    if isinstance(cmap, str) and cmap.startswith("huevat."):
        from .catalog import gradient
        rgb, _, kind = _table(gradient(cmap.removeprefix("huevat.")))
        return rgb, cmap.removeprefix("huevat."), kind
    rgb, name, kind = _table(cmap)
    return rgb, {"huevat sequential gradient": "your map", "huevat diverging gradient": "your map",
                 "huevat cyclic gradient": "your map"}.get(name, name), kind
