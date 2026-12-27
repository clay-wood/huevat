"""Judge any continuous colormap: evenness, order, color vision and grayscale.

``from huevat.checker import check; print(check("viridis"))``

Needs ``huevat[design]``. Matplotlib is needed only for its own colormaps and
for ``report.plot()``. The pass limits are huevat's published screening limits,
the same ones its gradients meet; see docs/METHODS_CHECK.md.
"""
from .gradients import Gradient, Palette, QualityReport
from .space import from_hex

try:
    import numpy as np
except ImportError:
    raise ImportError("Checking a colormap requires huevat[design]") from None

from . import _cam16 as cam

__all__ = ["check", "CheckReport"]

KINDS = ("sequential", "diverging", "cyclic")
VISIONS = ("normal", "protan", "deutan", "tritan", "grayscale")
SAMPLES = {"sequential": 65, "diverging": 129, "cyclic": 129}   # 65 per run of colors; see METHODS_CHECK.md
ORDER_TOLERANCE = .002          # Oklab lightness; huevat's limit for 8-bit tables
STEP_CV_MAX = .35               # huevat's limit for step variation, used here for cyclic maps
JOIN_MAX = 4.                   # gap between the two ends of a cyclic map, in median steps
MINIMUM_COLORS = 16
# Screening criteria grouped by the question they answer.
QUESTIONS = {
    "Order is clear": ("lightness_order", "center_is_lightness_extreme"),
    "Steps are even": ("speed_cv", "spike_ratio", "maximum_step"),
    "Lightness changes steadily": ("lightness_step_ratio", "flat_run_fraction"),
    "Lightness range is wide": ("lightness_span",),
    "Small features show": ("feature_gain", "grayscale_feature_gain"),
    "Center is neutral": ("center_chroma",),
    "Two sides match": ("lightness_difference_max", "distance_relative_difference_max"),
    "Two sides look different": ("opposite_arm_separation_min",),
    "Ends join": ("join",),
    "Distant phases look different": ("far_phase_separation",),
}
_QUESTION = {name: question for question, names in QUESTIONS.items() for name in names}


class CheckReport(QualityReport):
    """The result of ``check``. Print it, read ``.to_dict()``, or call ``.plot()``."""

    @property
    def passed(self):
        """True when every check passes for normal vision, simulated color blindness and grayscale."""
        return self["verdict"] == "passes"

    def __repr__(self):
        return self.__str__()

    def __str__(self):
        cell = lambda v: "-" if v is None else f"{100*v:.0f}%"
        lines = [f"{self['name']}: {self['kind']}{' (guessed; set kind= to change)' if self['kind_guessed'] else ''}",
                 self["summary"], "",
                 "Step variation (0% is perfectly even)", " "*32+"".join(f"{v:>10}" for v in VISIONS)]
        for metric, values in self["step_variation"].items():
            lines.append(f"  {metric:<30}"+"".join(f"{cell(values[v]):>10}" for v in VISIONS))
        lines += ["", "Checks"]
        for question, row in self["results"].items():
            lines.append(f"  {question:<30}"+"".join(f"{ {True: 'ok', False: 'MISS', None: '-'}[row[v]]:>10}" for v in VISIONS))
        if self["misses"]:
            lines += ["", "Misses"]
            lines += [f"  {m['vision']}: {m['name']} is {m['measured']:.3g}, limit {m['relation']} {m['threshold']:.3g}"
                      if m["measured"] is not None else f"  {m['vision']}: {m['name']} is undefined" for m in self["misses"]]
        return "\n".join(lines)

    def plot(self):
        """Draw the map under each kind of vision, its lightness and its step sizes; returns a Figure."""
        from ._check_plot import draw
        return draw(self)


def _table(source):
    """Colors, display name and declared kind of the supported inputs."""
    if isinstance(source, Palette):
        raise ValueError("check() judges continuous colormaps, not categorical palettes")
    if isinstance(source, Gradient):
        kind = {"multihue": "sequential", "spectral": "diverging"}.get(source.family, source.family)
        return np.array([source.at(i/256) for i in range(257)]), f"huevat {source.family} gradient", kind
    name = "colormap"
    if isinstance(source, str):
        try:
            import matplotlib as mpl
        except ImportError:
            raise ImportError("Looking up a colormap by name requires matplotlib") from None
        if source not in mpl.colormaps:
            raise ValueError(f"Matplotlib has no colormap named {source!r}")
        source = mpl.colormaps[source]
    if callable(source) and hasattr(source, "N"):
        name = getattr(source, "name", name)
        rgb = np.asarray(source(np.arange(source.N)), dtype=float)[:, :3]
    else:
        colors = list(source)
        if colors and all(isinstance(c, str) for c in colors):
            colors = [from_hex(c) for c in colors]
        rgb = np.asarray(colors, dtype=float)
        if rgb.ndim != 2 or rgb.shape[1] not in (3, 4):
            raise ValueError("Supply a colormap, a Matplotlib name, hex colors, or an N by 3 array")
        rgb = rgb[:, :3]
        if not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max() > 1:
            raise ValueError("RGB values must be finite and in [0, 1]")
    if len(rgb) < MINIMUM_COLORS:
        raise ValueError(f"check() judges continuous colormaps and needs at least {MINIMUM_COLORS} colors")
    return rgb, name, None


def _resample(rgb, n):
    at, positions = np.linspace(0, 1, n), np.linspace(0, 1, len(rgb))
    return np.stack([np.interp(at, positions, channel) for channel in rgb.T], axis=1)


def _guess(rgb):
    ucs = cam.from_srgb(_resample(rgb, 129))
    J = ucs[:, 0]
    if np.linalg.norm(ucs[0]-ucs[-1]) < 5 and np.linalg.norm(ucs-ucs[0], axis=1).max() > 20:
        return "cyclic"
    for lightness in (J, -J):
        peak = int(np.argmax(lightness))
        rises = np.maximum.accumulate(lightness[:peak+1])-lightness[:peak+1]
        falls = np.maximum.accumulate(lightness[peak:][::-1])-lightness[peak:][::-1]
        if 58 <= peak <= 70 and max(rises.max(), falls.max()) < 2 and \
                min(lightness[peak]-lightness[0], lightness[peak]-lightness[-1]) > 10 and np.hypot(*ucs[peak, 1:]) < 20:
            return "diverging"
    return "sequential"


def _runs(values, kind):
    middle = len(values)//2
    return (values[:middle+1], values[middle:]) if kind == "diverging" else (values,)


def _variation(steps):
    mean = float(np.mean(steps))
    return float(np.std(steps)/mean) if mean > 1e-9 else None


def _steps(rgb):
    ucs, lab = cam.from_srgb(rgb), cam.srgb_to_lab(rgb)
    return {"CAM16-UCS": np.linalg.norm(np.diff(ucs, axis=0), axis=1), "CIEDE2000": cam.ciede2000(lab[1:], lab[:-1]),
            "CAM16 lightness only": np.abs(np.diff(ucs[:, 0]))}


def _criteria(rgb, kind):
    """Ordered-map screening results, with two readings adjusted for colormap tables."""
    from .evaluation import evaluate
    result = []
    for item in evaluate(rgb, kind)["criteria"]:
        name, condition = item["name"].rsplit("/", 1)[-1], item["condition"].split("-")[0]
        measured, threshold = item["measured"], item["threshold"]
        if name == "lightness_order":
            threshold = ORDER_TOLERANCE
        elif name == "maximum_step":        # the limit is stated for 257 samples
            measured *= (len(rgb)-1)/256
        passed = measured is not None and bool(measured >= threshold if item["relation"] == ">=" else measured <= threshold)
        result.append({"name": name, "vision": "grayscale" if name.startswith("grayscale") and condition == "normal" else condition,
                       "measured": measured, "relation": item["relation"], "threshold": threshold, "passed": passed})
    return result


def _cyclic_criteria(views):
    from ._paths_design import SEPARATION_MIN, separation
    result = []
    for vision, rgb in views.items():
        if vision == "grayscale":
            continue                # a closed loop must repeat its lightness, so no cyclic map can pass
        steps = np.linalg.norm(np.diff(cam.from_srgb(rgb), axis=0), axis=1)
        ends = cam.from_srgb(rgb[[0, -1]])
        result += [{"name": "speed_cv", "vision": vision, "measured": _variation(steps), "relation": "<=", "threshold": STEP_CV_MAX},
                   {"name": "join", "vision": vision, "measured": float(np.linalg.norm(ends[0]-ends[1])/max(np.median(steps), 1e-9)),
                    "relation": "<=", "threshold": JOIN_MAX}]
    result += [{"name": "far_phase_separation", "vision": vision, "measured": value, "relation": ">=", "threshold": SEPARATION_MIN}
               for vision, value in separation(views["normal"][:-1]).items()]
    for item in result:
        value = item["measured"]
        item["passed"] = value is not None and bool(value >= item["threshold"] if item["relation"] == ">=" else value <= item["threshold"])
    return result


def check(cmap, *, kind=None):
    """Judge a continuous colormap and return a printable report.

    ``cmap`` is a huevat gradient, a Matplotlib colormap or its name, a list of
    hex colors, or an N by 3 array. ``kind`` is ``"sequential"``,
    ``"diverging"`` or ``"cyclic"``; without it, the kind is guessed and the
    report says so. A map is judged for normal vision first. Misses that appear
    only under simulated color blindness or in grayscale are warnings.
    """
    if kind not in (None,)+KINDS:
        raise ValueError("kind must be sequential, diverging or cyclic")
    from .evaluation import condition_colors, gray_rgb
    table, name, declared = _table(cmap)
    guessed = kind is None and declared is None
    kind = kind or declared or _guess(table)
    rgb = _resample(table, SAMPLES[kind])
    views = {"normal": rgb, **{v: condition_colors(rgb, v+"-100")[0] for v in VISIONS[1:4]}, "grayscale": gray_rgb(rgb)}
    # One value per map: the less even side of a diverging map.
    variation = {}
    for vision, view in views.items():
        for part in _runs(view, kind):
            for metric, steps in _steps(part).items():
                row, value = variation.setdefault(metric, dict.fromkeys(VISIONS)), _variation(steps)
                if value is not None:
                    row[vision] = value if row[vision] is None else max(row[vision], value)
    if kind == "cyclic":            # lightness turns around by design
        del variation["CAM16 lightness only"]
        criteria = _cyclic_criteria(views)
    else:
        criteria = _criteria(rgb, kind)
        drop = max(float(np.max(np.maximum.accumulate(v)-v)) for v in _gray_runs(views["grayscale"], kind))
        criteria.append({"name": "lightness_order", "vision": "grayscale", "measured": drop, "relation": "<=",
                         "threshold": ORDER_TOLERANCE, "passed": drop <= ORDER_TOLERANCE})
    results, worst = {}, {}
    for item in criteria:
        question = _QUESTION[item["name"]]
        row = results.setdefault(question, dict.fromkeys(VISIONS))
        row[item["vision"]] = item["passed"] and row[item["vision"]] is not False
        if not item["passed"]:
            # Keep the worst reading of each criterion across severities and sides.
            key, sign = (item["vision"], item["name"]), 1 if item["relation"] == "<=" else -1
            if key not in worst or (item["measured"] or 0)*sign > (worst[key]["measured"] or 0)*sign:
                worst[key] = item
    results = {question: results[question] for question in QUESTIONS if question in results}
    misses = [{k: v for k, v in item.items() if k != "passed"} for item in sorted(worst.values(), key=lambda m: VISIONS.index(m["vision"]))]
    failed = [q for q, row in results.items() if row["normal"] is False]
    warned = [v for v in VISIONS[1:] if any(row[v] is False for row in results.values())]
    if failed:
        verdict, summary = "fails", "FAILS for normal vision. Missed: "+", ".join(q[0].lower()+q[1:] for q in failed)
    elif warned:
        verdict, summary = "warns", "PASSES for normal vision, with warnings for "+", ".join(warned)
    else:
        verdict, summary = "passes", "PASSES every check"
    if kind == "diverging":
        summary += ". In grayscale the two sides look alike"
    elif kind == "cyclic":
        summary += ". In grayscale some different phases look alike, as in every cyclic map"
    return CheckReport({"check_version": "check-v1", "name": name, "kind": kind, "kind_guessed": guessed, "verdict": verdict,
                        "screen_pass": verdict == "passes", "summary": summary+".", "step_variation": variation, "results": results,
                        "misses": misses, "samples": len(rgb), "viewing_conditions": cam.VIEWING, "rgb": rgb.tolist(),
                        "scope": "color-model screening of the sampled colors; not a test with human viewers"})


def _gray_runs(gray, kind):
    from .evaluation import _lab
    for index, part in enumerate(_runs(_lab(gray)[:, 0], kind)):
        yield part if part[-1] >= part[0] else -part
