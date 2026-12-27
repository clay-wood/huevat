"""Build a colormap from requirements, or say which one can't be met.

``from huevat.designer import design``
``print(design("sequential", "#0072b2", lightness=(20, 90)))``

The maps come from the same constant-speed generators as ``huevat.uniform``.
Needs ``huevat[design]``. See docs/METHODS_DESIGN.md.
"""
import math
import warnings
from dataclasses import dataclass

from ._color_names import as_hex
from .budget import THRESHOLD, _digits, _judge, _Scale, _threshold, stored_options
from .checker import KINDS, CheckReport, check
from .gradients import Gradient, QualityError, SearchExhaustedError, background_rgb
from .space import from_hex, linearize

import numpy as np

from . import _cam16 as cam
from ._paths_design import DEFAULTS, ColorVisionWarning
from ._paths_design import cyclic as _cyclic
from ._paths_design import diverging as _diverging
from ._uniform_design import generate as _sequential

__all__ = ["design", "Design", "RequirementError"]

COLOR_TOLERANCE = 2.            # CAM16-UCS distance from the requested color
END_TOLERANCE = .5              # J' units; how closely a requested range must be delivered
DIVERGING_COLORS = ("#0072b2", "#cc4024")
PHASE_FALLBACK = (20., 85.)     # lightness of a phase map whose largest loop fails
BISECTIONS = 5
SHOW_TOLERANCE = .01            # how closely a requested smallest change must be met
# What a failed check means for the person who set the requirements.
REASONS = (("lightness_span", "the lightness range is too narrow"),
           ("opposite_arm_separation_min", "the two sides look too much alike"),
           ("far_phase_separation", "distant phases look too much alike"),
           ("feature_gain", "small features would be hard to see"),
           ("speed_cv", "the steps are uneven once rounded to 8-bit colors"),
           ("lightness_step_ratio", "the steps are uneven once rounded to 8-bit colors"),
           ("distance_relative_difference_max", "the two sides don't match once rounded to 8-bit colors"))


class RequirementError(SearchExhaustedError):
    """A requirement could not be met. ``requirement`` names it.

    ``suggestions`` holds changed arguments for ``design``. Each one was built
    and met every requirement before it was suggested.
    """

    def __init__(self, message, requirement, suggestions, report=None):
        super().__init__(message, dict(report or {}, screen_pass=False, unmet_requirement=requirement,
                                       suggestions=suggestions))
        self.requirement, self.suggestions = requirement, suggestions


@dataclass(frozen=True)
class Design:
    """A map that met every requirement.

    ``map`` is the gradient, ``requirements`` compares each request with the
    result, and ``evidence`` is the ``huevat.checker`` report. Print it to read both.
    """
    map: Gradient
    requirements: tuple
    evidence: CheckReport

    def __str__(self):
        rows = [("", "Asked for", "Got")]+[(r["name"], r["requested"], r["produced"]) for r in self.requirements]
        widths = [max(len(row[i]) for row in rows) for i in range(2)]
        return "\n".join(["Every requirement is met."]
                         + [f"  {name:<{widths[0]}}  {asked:<{widths[1]}}  {got}".rstrip() for name, asked, got in rows]
                         + ["", str(self.evidence)])

    __repr__ = __str__

    def _repr_html_(self):
        from base64 import b64encode
        from html import escape
        picture = b64encode(self.map._repr_png_()).decode()
        return f'<img alt="The colors of the map" src="data:image/png;base64,{picture}"><pre>{escape(str(self))}</pre>'


class _Unmet(Exception):
    def __init__(self, requirement, reason, report=None, found=None):
        self.requirement, self.reason, self.report, self.found = requirement, reason, report, found


def _reason(report):
    checks = report.get("closest_failures") or report.get("checks") or ()
    failed = {c["name"].rsplit("/", 1)[-1] for c in checks if not c["passed"]
              # A diverging map may miss color-vision checks; those did not stop it.
              and not (report.get("construction_version") == "uniform-diverging-v1" and c["condition"] != "normal")}
    simulated = " in simulated color blindness" if checks and all(c["passed"] or c["condition"] != "normal" for c in checks) else ""
    for name, reason in REASONS:
        if name in failed:
            return reason+simulated
    return "huevat found no evenly stepped path that fits inside sRGB"


def _span(lightness):
    return f"{lightness[0]:g} to {lightness[1]:g}"


def _color_lightness(color):
    return float(cam.from_srgb(np.array(from_hex(color)))[0])


def _range(gradient):
    J = cam.from_srgb(np.array([gradient.at(i/256) for i in range(257)]))[:, 0]
    return float(J.min()), float(J.max())


def _phase(color, cycles, background, lightness):
    try:
        return _cyclic(color, cycles, background, lightness)
    except QualityError:
        # Without a range the generator returns the largest loop for the hue, which can
        # fail the color-vision checks. Loops of a fixed range are chosen to pass them.
        if lightness or cycles != 1:
            raise
        return _cyclic(color, cycles, background, PHASE_FALLBACK)


def _build(kind, colors, lightness, background, center, cycles, tolerance, strongest):
    """The map and its list of requirements, or ``_Unmet`` naming the one that failed."""
    if kind == "sequential" and lightness:
        J = _color_lightness(colors[0])
        if not lightness[0] <= J <= lightness[1]:
            raise _Unmet("lightness", f"{colors[0]} has lightness {J:.1f}, which is outside the range")
    try:
        if kind == "sequential":
            # With a range, stop at the tolerance. Without one, find the closest color there is.
            result = _sequential(colors[0], background, lightness, tolerance if lightness else math.inf, strongest)
        elif kind == "diverging":
            result = _diverging(*colors, center, background, lightness)
        else:
            result = _phase(colors[0] if colors else None, cycles, background, lightness)
    except QualityError as error:
        raise _Unmet("lightness" if lightness else "color", _reason(error.report), error.report.to_dict()) from None
    got = _range(result)
    if lightness and max(abs(g-w) for g, w in zip(got, lightness)) > END_TOLERANCE:
        raise _Unmet("lightness", f"the closest map covers {got[0]:.1f} to {got[1]:.1f}", result.report.to_dict())
    rows = []
    if kind == "sequential":
        fit = result.report["uniformity"]
        distance = fit["cam16_ucs_distance"]
        if distance > tolerance:
            raise _Unmet("color", f"the closest color a map can include is {fit['produced']}, {distance:.1f} units away",
                         result.report.to_dict(), distance)
        rows.append({"name": "Color", "requested": colors[0], "produced": f"{fit['produced']}, {distance:.1f} units away"})
    elif colors:
        rows.append({"name": "Hues" if len(colors) > 1 else "Hue", "requested": " and ".join(colors),
                     "produced": "same hue" if len(colors) == 1 else "same hues"})
    rows.append({"name": "Lightness", "requested": _span(lightness) if lightness else "any",
                 "produced": f"{got[0]:.1f} to {got[1]:.1f}"})
    shown = background if isinstance(background, str) else "#%02x%02x%02x" % tuple(round(255*c) for c in background)
    start = cam.from_srgb(np.array([result.at(0), result.at(1)]))[:, 0]
    rows.append({"name": "Background", "requested": shown, "produced": {
        "sequential": f"low values at the {'light' if start[0] > start[1] else 'dark'} end",
        "diverging": f"{center} center", "cyclic": "no effect on a phase map"}[kind]})
    return result, rows


def _suggest(attempt, lightness, free):
    """Ranges close to the request that were built and met every requirement.

    ``free`` is a range known to work. Each end is moved toward it alone, then
    both together, and bisected back toward the request in whole J' units.
    """
    def works(candidate):
        try:
            attempt(candidate)
            return True
        except _Unmet:
            return False
    # Whole units, rounded toward the inside of the range that works.
    goal = (min(math.ceil(free[0]), 100), max(math.floor(free[1]), 0))
    moves = [m for m in ((goal[0], lightness[1]), (lightness[0], goal[1])) if m != tuple(lightness) and m[0] < m[1]]
    found = []
    # The working range itself can sit on the edge of what fits, so ranges just inside it come next.
    for end in moves+[(goal[0]+inset, goal[1]-inset) for inset in (0, 3, 6)]:
        if found and end not in moves:
            break               # moving one end, or a wider range, was enough
        if end[0] >= end[1]:
            continue
        if not works(end):
            continue
        best, near, far = end, 0., 1.
        for _ in range(BISECTIONS):
            middle = (near+far)/2
            candidate = tuple(w if w == e else (math.floor if e < w else math.ceil)(w+middle*(e-w))
                              for w, e in zip(lightness, end))
            if candidate == best:
                break
            if works(candidate):
                best, far = candidate, middle
            else:
                near = middle
        found.append(best)
    return sorted(set(found), key=lambda c: abs(c[0]-lightness[0])+abs(c[1]-lightness[1]))


def _lightness(value):
    try:
        low, high = (float(v) for v in value)
    except (TypeError, ValueError):
        raise ValueError("lightness must be two numbers, such as (20, 90)") from None
    if not 0 <= low < high <= 100:
        raise ValueError("lightness must run from low to high within 0 to 100")
    return low, high


class _Budget:
    """The smallest visible change that was asked for, and what a map delivers."""

    def __init__(self, kind, limits, show, threshold):
        if limits is None and kind == "cyclic":
            limits = -math.pi, math.pi
        if limits is None:
            raise ValueError("show needs limits=(low, high), the data values at the two ends of the map")
        self.kind, self.scale, self.threshold = kind, _Scale(limits), _threshold(threshold)
        if show is not None:
            if isinstance(show, bool) or not isinstance(show, (int, float)) or not 0 < show < math.inf:
                raise ValueError("show must be a positive number, in the units of the data")
        self.show = show
        self.span = float(self.scale.values[-1]-self.scale.values[0])

    def reading(self, row):
        """The worst value, except that a diverging map is read away from its center, where two sides meet."""
        return row["typical" if self.kind == "diverging" else "worst"]

    def measure(self, gradient):
        table = np.array([gradient.at(i/1024) for i in range(1025)])
        return self.reading(_judge(table, self.scale, self.threshold)[1]["normal"])

    def met(self, value):
        return self.show is None or value <= self.show*(1+SHOW_TOLERANCE)

    def stored(self, background):
        """Built-in maps that show enough, calmest first. Those safe for color blindness lead."""
        options = stored_options(self.kind, self.scale, self.threshold, background)
        good = [o for o in options if self.met(self.reading(o))]
        return sorted(good, key=lambda o: (not o["color_vision_safe"], -o["typical"])), options

    def row(self, value):
        return {"name": "Smallest change", "requested": "any" if self.show is None else f"{self.show:g}", "produced": _digits(value)}

    def advice(self, value):
        return f"Limits {_digits(self.span*self.show/value)} apart instead of {self.span:g} would also do it."


def _pick(budget, background, shown):
    """Without a color, the calmest built-in map that shows the requested change."""
    from .catalog import gradient, gradient_info
    good, options = budget.stored(background)
    if not good:
        best = min(budget.reading(o) for o in options)
        reachable = _round_up(best)
        raise RequirementError(f"No built-in {budget.kind} map can show a change of {budget.show:g} here. The finest shows "
                               f"{_digits(best)}. {budget.advice(best)}", "show", [{"show": reachable}])
    name = good[0]["name"]
    result = gradient(name)
    got = _range(result)
    return result, [{"name": "Map", "requested": "any", "produced": name}, budget.row(budget.reading(good[0])),
                    {"name": "Lightness", "requested": "any", "produced": f"{got[0]:.1f} to {got[1]:.1f}"},
                    {"name": "Background", "requested": shown, "produced": "one version for any background"
                     if gradient_info(name)["group"] != "everyday" else "a version made for it"}]


def _round_up(value):
    """Two significant digits, rounded up so that the result is met."""
    step = 10.**(math.floor(math.log10(value))-1)
    return float(f"{math.ceil(value/step-1e-9)*step:.3g}")


def _too_coarse(budget, value, colors, lightness, attempt, background):
    """The map was built, but its colors change too slowly for the requested detail."""
    suggestions, hints = [{"show": _round_up(value)}], []
    if lightness:
        try:
            if budget.met(budget.measure(attempt(None)[0])):
                suggestions.insert(0, {"lightness": None})
                hints.append("It works without the lightness range.")
        except _Unmet:
            pass
    good, _ = budget.stored(background)
    if good:
        hints.append(f"The built-in map {good[0]['name']} shows it; leave out the color{'s' if len(colors) > 1 else ''} to get it.")
    hints.append(budget.advice(value))
    made = f"A map from {' and '.join(colors)}" if colors else "This map"
    return RequirementError(f"{made} can show changes of {_digits(value)} here, not {budget.show:g}. {' '.join(hints)}", "show", suggestions)


def design(kind, *colors, lightness=None, background="light", center=None, cycles=1, color_tolerance=COLOR_TOLERANCE,
           limits=None, show=None, threshold=THRESHOLD):
    """Build a map from requirements. Returns a ``Design``.

    ``kind`` is "sequential", "diverging" or "cyclic". A sequential map takes one
    color and passes through it. A diverging map takes two, which set the hue of
    each side. A cyclic map takes one or none, which sets the hue at +pi/2.

    ``lightness=(low, high)`` are the darkest and lightest J' in the map, from 0
    (black) to 100 (white). ``background`` is "light", "dark" or a hex color. Low
    values of a sequential map, and the center of a diverging one, sit at the end
    of the range that is nearer to it; ``center`` overrides that for diverging maps.

    ``show`` is the smallest change in your data that must be visible, and ``limits``
    are the data values at the two ends of the map. Without colors, this picks the
    calmest built-in map that shows it. ``threshold`` is the color difference that
    counts as visible, in CAM16-UCS units; see ``huevat.preview``.

    Raises ``RequirementError`` when a requirement can't be met. The error names it
    and, where a nearby lightness range works, suggests that range.
    """
    if kind not in KINDS:
        raise ValueError("kind must be sequential, diverging or cyclic")
    budget = None if limits is None and show is None else _Budget(kind, limits, show, threshold)
    pick = show is not None and not colors and kind != "cyclic"
    if pick and (lightness is not None or center is not None):
        raise ValueError("lightness and center need a color. Without one, design picks a built-in map")
    if kind == "diverging" and not colors:
        colors = DIVERGING_COLORS
    counts = {"sequential": (1,), "diverging": (2,), "cyclic": (0, 1)}[kind]
    if len(colors) not in counts and not pick:
        raise ValueError({"sequential": "A sequential map needs one color", "diverging": "A diverging map needs two colors",
                          "cyclic": "A cyclic map takes at most one color"}[kind])
    colors = tuple(map(as_hex, colors))
    if center is not None and (kind != "diverging" or center not in ("light", "dark")):
        raise ValueError("center must be light or dark, and applies to diverging maps only")
    if isinstance(cycles, bool) or cycles not in DEFAULTS or (cycles != 1 and kind != "cyclic"):
        raise ValueError("cycles must be 1 or 2, and applies to cyclic maps only")
    if isinstance(color_tolerance, bool) or not isinstance(color_tolerance, (int, float)) or not 0 < color_tolerance < math.inf:
        raise ValueError("color_tolerance must be a positive number")
    lightness = None if lightness is None else _lightness(lightness)
    rgb = background_rgb(background)

    side = "light" if sum(w*linearize(c) for w, c in zip((.2126, .7152, .0722), rgb)) > .2 else "dark"
    center = center or side

    def attempt(lightness, strongest=1.):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ColorVisionWarning)
            return _build(kind, colors, lightness, rgb, center, cycles, color_tolerance, strongest)

    if pick:
        shown = background if isinstance(background, str) else "#%02x%02x%02x" % tuple(round(255*c) for c in rgb)
        result, rows = _pick(budget, side, shown)
    else:
        try:
            result, rows = attempt(lightness)
        except _Unmet as error:
            raise _explain(error, attempt, kind, colors, lightness) from None
        if budget:
            value = budget.measure(result)
            if not budget.met(value):
                raise _too_coarse(budget, value, colors, lightness, attempt, side)
            rows.insert(-1, budget.row(value))
    if isinstance(background, str):
        rows[-1]["requested"] = background
    evidence = check(result, kind=kind)
    missed = result.report.get("color_vision_warnings")
    if missed:
        warnings.warn("This map meets the requirements but misses some simulated color-blindness checks. "
                      "Print the result to see them.", ColorVisionWarning, stacklevel=2)
    return Design(result, tuple(rows), evidence)


def _explain(error, attempt, kind, colors, lightness):
    """Find which requirement is at fault by dropping the lightness range."""
    named = " and ".join(colors)
    if lightness:
        try:
            free, _ = attempt(None)
        except _Unmet as unbounded:
            error, extra = unbounded, " This holds for huevat's own lightness range too."
        else:
            # A chroma that no range allowed is not tried again for every range.
            strongest, works = 1., _range(free)
            if kind == "sequential":
                strongest, J = free.report["uniformity"]["chroma_scale"], _color_lightness(colors[0])
                works = min(works[0], math.floor(J)), max(works[1], math.ceil(J))
            ranges = _suggest(lambda r: attempt(r, strongest), lightness, works)
            hint = f" These ranges work: {', or '.join(map(_span, ranges))}." if len(ranges) > 1 else \
                f" This range works: {_span(ranges[0])}." if ranges else \
                f" No range close to it worked. Without a range, the map covers {'{:.0f} to {:.0f}'.format(*_range(free))}."
            return RequirementError(f"Lightness {_span(lightness)} can't be met{f' with {named}' if named else ''}: {error.reason}.{hint}",
                                    "lightness", [{"lightness": r} for r in ranges], error.report)
    else:
        extra = ""
    if error.found:             # a map exists, but not close enough to the color
        tolerance = math.ceil(error.found*10+1e-9)/10
        return RequirementError(f"Color {named} can't be met: {error.reason}.{extra} To accept it, set color_tolerance={tolerance:g}.",
                                "color", [] if extra else [{"color_tolerance": tolerance}], error.report)
    advice = {"sequential": "Try a nearby color.", "diverging": "Choose hues that differ more.", "cyclic": "Try another hue."}[kind]
    return RequirementError(f"{'Colors' if len(colors) > 1 else 'Color'} {named} can't be met: {error.reason}.{extra} {advice}",
                            "color", [], error.report)
