"""Immutable cubic Oklab gradients and lightweight, validated sampling."""
from bisect import bisect_left
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
import hashlib
import json
import math
from types import MappingProxyType

from ._color_names import as_hex
from ._display import Plottable
from .space import GAMUT_TOLERANCE, encode, from_hex, in_gamut, srgb_to_oklab, distance, to_hex


def _freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    return value


def _thaw(value):
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    return value


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class QualityError(ValueError):
    """A specific, measured selection failed its stated profile."""
    def __init__(self, message, report):
        super().__init__(message)
        self.report = QualityReport(report)


class ConstraintConflictError(QualityError):
    """A stated constraint conflict has an explicit mathematical bound."""


class SearchExhaustedError(QualityError):
    """No passing result was found within the budget; not infeasibility proof."""


@dataclass(frozen=True)
class QualityReport(Mapping):
    _values: Mapping

    def __post_init__(self):
        object.__setattr__(self, "_values", _freeze(_thaw(self._values)))

    def __getitem__(self, key):
        return self._values[key]

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def to_dict(self):
        return _thaw(self._values)

    def __repr__(self):
        return f"QualityReport(screen_pass={self.screen_pass}, checks={len(self._values.get('checks', ()))})"

    @property
    def screen_pass(self):
        return self._values.get("screen_pass", False)


@dataclass(frozen=True, eq=False)
class Palette(Plottable, Sequence):
    """Immutable exported hex colors, with the count-specific report."""
    colors: tuple
    report: QualityReport
    labels: tuple = field(default=None, kw_only=True)

    def __post_init__(self):
        object.__setattr__(self, "colors", tuple(self.colors))
        if self.labels is not None:
            labels = self.labels
            if not isinstance(labels, (tuple, list)) or len(labels) != len(self.colors) or any(not isinstance(v, str) for v in labels) or len(set(labels)) != len(labels):
                raise ValueError("Supply one unique string label per palette color")
            object.__setattr__(self, "labels", tuple(labels))
        for color in self.colors:
            from_hex(color)
        if not isinstance(self.report, QualityReport):
            object.__setattr__(self, "report", QualityReport(self.report))

    def __len__(self):
        return len(self.colors)

    def __getitem__(self, key):
        return self.colors[key]

    @property
    def rgb(self):
        return tuple(map(from_hex, self.colors))

    def _identity(self):
        return fingerprint(list(self.colors))

    def _table(self):
        return list(self.colors)

    def _columns(self):
        return [color for color in self.rgb for _ in range(48)]

    def labeled(self, labels):
        """Return a copy with one label per color. Labels are kept by ``huevat.save``."""
        return replace(self, labels=labels)

    @property
    def color_map(self):
        """Read-only mapping from label to color."""
        if self.labels is None:
            raise ValueError("Give the palette labels first, with palette.labeled([...])")
        return MappingProxyType(dict(zip(self.labels, self.colors)))

    def __repr__(self):
        return f"Palette({self.colors!r}, screen_pass={self.report.screen_pass})"


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def background_rgb(value):
    if value in ("light", "dark"):
        return from_hex("#ffffff" if value == "light" else "#121212")
    if isinstance(value, str):
        return from_hex(as_hex(value))
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("Background must be light, dark, a color, or an RGB triple")
    result = tuple(_finite(v, "Background channel") for v in value)
    if not in_gamut(result, tolerance=0):
        raise ValueError("Background RGB must be in [0, 1]")
    return result


def _polynomial(coefficients, u):
    return ((coefficients[3]*u + coefficients[2])*u + coefficients[1])*u + coefficients[0]


def _color(knots, segments, t):
    """Encoded sRGB at t in [0, 1]; the arithmetic of ``oklab_to_srgb`` without its input checks."""
    index = min(max(bisect_left(knots, t)-1, 0), len(knots)-2)
    u = (t - knots[index]) / (knots[index+1] - knots[index])
    L, a, b = [_polynomial(c, u) for c in segments[index]]
    l = (L + .3963377774*a + .2158037573*b)**3
    m = (L - .1055613458*a - .0638541728*b)**3
    s = (L - .0894841775*a - 1.291485548*b)**3
    rgb = (encode(4.0767416621*l - 3.3077115913*m + .2309699292*s),
           encode(-1.2684380046*l + 2.6097574011*m - .3413193965*s),
           encode(-.0041960863*l - .7034186147*m + 1.707614701*s))
    if not (min(rgb) >= -GAMUT_TOLERANCE and max(rgb) <= 1+GAMUT_TOLERANCE):
        raise ValueError("Recipe evaluation left sRGB gamut; this path cannot be sampled as approved")
    # Only arithmetic-sized excursions are snapped, after gamut validation.
    return tuple([min(1., max(0., v)) for v in rgb])


def _arc_bound(segments):
    total = 0.
    for segment in segments:
        # Derivative quadratic in Bernstein form; norm is convex.
        derivatives = [(c[1], c[1] + c[2], c[1] + 2*c[2] + 3*c[3]) for c in segment]
        total += max(math.sqrt(sum(channel[index]**2 for channel in derivatives)) for index in range(3))
    return total


@dataclass(frozen=True, eq=False)
class Gradient(Plottable):
    """Piecewise cubic Oklab path; construction is through checked factory calls."""
    _recipe: Mapping
    _report: QualityReport
    _discrete_records: Mapping
    _reverse: bool = False

    def __post_init__(self):
        object.__setattr__(self, "_recipe", _freeze(_thaw(self._recipe)))
        object.__setattr__(self, "_discrete_records", _freeze(_thaw(self._discrete_records)))
        if not isinstance(self._report, QualityReport):
            object.__setattr__(self, "_report", QualityReport(self._report))
        object.__setattr__(self, "_sampled", {})

    @property
    def family(self):
        return self._recipe["family"]

    @property
    def background(self):
        return tuple(self._recipe["background"])

    def __repr__(self):
        return f"Gradient(family={self.family!r}, background={to_hex(self.background)!r}, screen_pass={self.report.screen_pass}, reversed={self._reverse})"

    def _identity(self):
        return self.to_recipe()["sha256"]

    def _table(self):
        return self._samples(1025)

    def _columns(self):
        return self._samples(512)

    def at(self, t):
        """Return floating-point encoded sRGB; no optimization or channel repair."""
        _finite(t, "t")
        if not 0 <= t <= 1:
            raise ValueError("t must be in [0, 1]")
        return _color(self._recipe["knots"], self._recipe["segments"], 1-t if self._reverse else t)

    def _samples(self, n):
        """``at`` for n evenly spaced values of t; remembered, because every check starts from it."""
        if n not in self._sampled:
            knots, segments = self._recipe["knots"], self._recipe["segments"]
            positions = [i/(n-1) for i in range(n)]
            self._sampled[n] = tuple(_color(knots, segments, 1-t if self._reverse else t) for t in positions)
        return list(self._sampled[n])

    def reversed(self):
        return type(self)(self._recipe, self._report, self._discrete_records, not self._reverse)

    @property
    def report(self):
        data = self._report.to_dict()
        data["reversed"] = self._reverse
        data["metric_parameterization"] = "stored source path; metrics are orientation invariant"
        if self._reverse:
            for change in data.get("preferred_changes", []):
                change["parameter"] = 1-change["parameter"]
        if self._reverse and self.family == "diverging":
            for item in data.get("checks", []):
                name = item.get("name", "")
                item["name"] = name.replace("/arm_0/", "/arm_TEMP/").replace("/arm_1/", "/arm_0/").replace("/arm_TEMP/", "/arm_1/")
            for encoding in data.get("measurements", {}).values():
                for condition in encoding.values():
                    condition["oklab_arms"].reverse()
                    condition["cam02_arms"].reverse()
        return QualityReport(data)

    @property
    def _arms(self):
        return "diverging" if self.family in ("diverging", "spectral") else "sequential"

    def _judge(self, report):
        """Decide whether a screened selection of this gradient's colors is accepted."""
        return report

    def discrete(self, n=9, *, context=None, optimize=False, grid=257, max_seconds=10.):
        """Select n separate colors, including both ends, and check them.

        Colors are evenly spaced along the gradient. Nine includes the neutral
        center of a diverging gradient. ``optimize=True`` instead searches ``grid``
        positions for the best separated colors, which needs ``huevat[design]``.
        """
        if not isinstance(optimize, bool):
            raise ValueError("optimize must be boolean")
        context = self._recipe["context"] if context is None else context
        _count_fits(self, n, context)
        if optimize:
            from ._sampling_design import optimize as search
            return search(self, n, context, grid, max_seconds)
        canonical = self.reversed() if self._reverse else self
        rgb = tuple(canonical.at(i/(n-1)) for i in range(n))
        stored = self._discrete_records.get(f"{context}/{n}")
        if stored is not None:          # screened when the gradient was built
            result = dict(_thaw(stored), screen_pass=True, count=n, context=context, background=self.background,
                          hex=list(map(to_hex, rgb)))
        else:
            from ._discrete import screen_discrete
            result = screen_discrete(rgb, canonical.at(.5), self._arms, self.background, context)
        result = self._judge(result)
        if not result["screen_pass"]:
            failures = sorted({item["name"] for item in result["checks"] if not item["passed"]})
            raise QualityError(f"{n} bins fail {context}: {', '.join(failures[:5])}. Reduce n or select another path/context.", result)
        if self._reverse:
            result["hex"] = result["hex"][::-1]
            for measurement in result.get("measurements", {}).values():
                if "closest_pair" in measurement:
                    measurement["closest_pair"] = sorted(n-1-i for i in measurement["closest_pair"])
        result.update(family=self.family, reversed=self._reverse)
        return SampledPalette(result["hex"], QualityReport(result), tuple(i/(n-1) for i in range(n)), self.to_recipe())

    def to_recipe(self):
        recipe = _thaw(self._recipe)
        recipe["reversed"] = self._reverse
        return {"recipe": recipe, "sha256": fingerprint(recipe)}

    def to_json(self):
        """The text that ``huevat.save`` writes and ``huevat.load`` reads."""
        from .saving import export
        return export(self)


def _count_fits(gradient, n, context):
    if isinstance(n, bool) or not isinstance(n, int) or n < 2:
        raise ValueError("n must be an integer of at least two")
    if context not in ("filled-fields", "data-marks"):
        raise ValueError("Context must be filled-fields or data-marks")
    minimum = .04 if context == "filled-fields" else .08
    bound = _arc_bound(gradient._recipe["segments"])
    if (n-1)*minimum > bound + 1e-12:
        report = {"outcome": "constraint-conflict", "screen_pass": False,
                  "scope": "this fixed gradient and floating-point adjacent-bin requirement",
                  "requested_count": n, "required_total_distance": (n-1)*minimum,
                  "path_length_upper_bound": bound, "minimum_adjacent_distance": minimum}
        raise ConstraintConflictError(f"{n} bins require at least {(n-1)*minimum:.3g} Oklab path length; this path's upper bound is {bound:.3g}. Reduce n.", report)


@dataclass(frozen=True, repr=False, eq=False)
class SampledPalette(Palette):
    """Colors picked from a gradient, with their positions and the gradient's recipe."""
    positions: tuple
    source: dict

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "positions", tuple(self.positions))
        object.__setattr__(self, "source", _freeze({k: v for k, v in _thaw(self.source).items() if k != "evidence"}))
        positions = self.positions
        if len(positions) != len(self.colors) or not 2 <= len(positions) <= 1025:
            raise ValueError("Supply between 2 and 1025 sample positions, one per color")
        for t in positions:
            _finite(t, "position")
        if positions[0] < 0 or positions[-1] > 1 or any(a >= b for a, b in zip(positions, positions[1:])):
            raise ValueError("Positions must strictly increase within 0 to 1")

    def to_recipe(self):
        recipe = {"schema_version": 1, "algorithm_version": "h4-sampling-v1", "family": "sampled",
                  "source": _thaw(self.source), "positions": list(self.positions), "context": self.report["context"]}
        return {"recipe": recipe, "sha256": fingerprint(recipe)}

    def to_json(self):
        from .saving import export
        return export(self)

    def reversed(self):
        source = _thaw(self.source)
        source["recipe"]["reversed"] = not source["recipe"].get("reversed", False)
        source["sha256"] = fingerprint(source["recipe"])
        positions = tuple(1-t for t in self.positions[::-1])
        report = self.report.to_dict()
        report.update(hex=list(self.colors[::-1]), positions=list(positions), reversed=not report.get("reversed", False))
        for item in report.get("checks", []):       # arm 0 is the low side
            name = item["name"]
            item["name"] = name.replace("order_arm_0", "order_arm_1") if "order_arm_0" in name else name.replace("order_arm_1", "order_arm_0")
        for measurement in report.get("measurements", {}).values():
            if "closest_pair" in measurement:
                measurement["closest_pair"] = sorted(len(self)-1-i for i in measurement["closest_pair"])
        return SampledPalette(self.colors[::-1], QualityReport(report), positions, source,
                              labels=None if self.labels is None else self.labels[::-1])


class ColorVisionWarning(UserWarning):
    """A map passed for normal vision but missed simulated color-vision checks."""


def split_misses(checks):
    """Failed checks for normal vision, and those only under simulated deficiency."""
    failed = [c for c in checks if not c["passed"]]
    return [c for c in failed if c["condition"] == "normal"], [c for c in failed if c["condition"] != "normal"]


def summarize_misses(missed):
    """One entry per check: the conditions that miss it and the worst reading."""
    groups = {}
    for c in missed:
        groups.setdefault(c["name"].rsplit("/", 1)[-1], []).append(c)
    result = []
    for name, items in groups.items():
        low = items[0]["relation"] == ">="
        readings = [c["measured"] for c in items if c["measured"] is not None]
        result.append({"check": name, "conditions": sorted({c["condition"] for c in items}), "relation": items[0]["relation"],
                       "threshold": items[0]["threshold"], "worst": (min if low else max)(readings) if readings else None})
    return result


@dataclass(frozen=True, repr=False, eq=False)
class WarningGradient(Gradient):
    """A constant-speed gradient whose simulated color-vision misses are warnings, not failures."""

    def _judge(self, report):
        if "checks" not in report:      # stored selections already passed through here
            return report
        blocking, missed = split_misses(report["checks"])
        if missed and not blocking:
            report = dict(report, screen_pass=True, outcome="passed-with-warnings",
                          color_vision_warnings=summarize_misses(missed), color_vision_safe=False)
        return report


@dataclass(frozen=True, repr=False, eq=False)
class DivergingMap(WarningGradient):
    """A constant-speed diverging gradient."""
