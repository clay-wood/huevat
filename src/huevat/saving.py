"""One way to save and load every design.

``huevat.save(design, "map.json")`` keeps everything needed to rebuild it, and
``huevat.load("map.json")`` reads it back. The same functions write color lists
(.csv, .txt) and CSS, which can't be loaded. Files from huevat 0.1.0 still load.
"""
import csv
import io
import json
from pathlib import Path

from ._legacy import CLEARER, HueGradient, check_clearer, check_ordered, proxy_recipe
from .categorical import MUTED, CategoricalPalette, categorical, check_recipe
from .gradients import (DivergingMap, Gradient, Palette, QualityError, QualityReport, SampledPalette, WarningGradient,
                        _count_fits, _finite, fingerprint)
from .space import from_hex, to_hex

FORMATS = {".json": "json", ".csv": "csv", ".txt": "hex", ".css": "css"}


def export(design, format="json", *, tolerance=.002, max_stops=1025):
    """Return a design as text: "json", "csv", "hex" or "css".

    Only JSON can be loaded again. CSV and hex list the colors of a palette, so
    pick them from a gradient first with ``gradient.discrete(n)``. For a gradient,
    CSS adds color stops until it is within ``tolerance`` (Oklab) of the original.
    """
    if format not in FORMATS.values():
        raise ValueError("Choose json, csv, hex or css")
    if not isinstance(design, (Gradient, Palette)):
        raise ValueError("Expected a Huevat gradient or palette")
    report = design._report if isinstance(design, Gradient) else design.report
    if not report.screen_pass:
        raise QualityError("Only designs that passed their checks can be saved", report.to_dict())
    if format == "json":
        if not hasattr(design, "to_recipe"):
            raise ValueError("This palette has no recipe to save. Use csv or hex")
        from . import __version__
        data = {"huevat": __version__, **design.to_recipe()}
        if isinstance(design, Palette) and design.labels is not None:
            data["labels"] = list(design.labels)
        return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n"
    if isinstance(design, Gradient):
        if format != "css":
            raise ValueError("Pick separate colors first, with gradient.discrete(n)")
        return _css(design, tolerance, max_stops)+"\n"
    if format == "hex":
        return "\n".join(design.colors)+"\n"
    if format == "css":
        n = len(design)
        stops = ", ".join(f"{c} {100*i/n:.15g}% {100*(i+1)/n:.15g}%" for i, c in enumerate(design.colors))
        return f"linear-gradient(90deg in srgb, {stops})\n"
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("index", "label", "position", "hex", "r", "g", "b"))
    labels = design.labels or ("",)*len(design)
    positions = map(repr, design.positions) if isinstance(design, SampledPalette) else ("",)*len(design)
    for i, (color, label, position) in enumerate(zip(design.colors, labels, positions)):
        writer.writerow((i, label, position, color, *(round(v*255) for v in from_hex(color))))
    return out.getvalue()


def save(design, path, *, tolerance=.002, max_stops=1025):
    """Write a design to .json, .csv, .txt (hex colors) or .css; returns the path."""
    path = Path(path)
    if path.suffix.lower() not in FORMATS:
        raise ValueError("The file name must end in .json, .csv, .txt or .css")
    text = export(design, FORMATS[path.suffix.lower()], tolerance=tolerance, max_stops=max_stops)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def load(source, *, validate=True):
    """Read a design from a JSON file, its text, or the parsed text.

    Stored huevat designs are recognized. Any other design is checked again, which
    needs ``huevat[design]``; ``validate=False`` skips that and marks it unchecked.
    """
    if not isinstance(validate, bool):
        raise ValueError("validate must be boolean")
    if isinstance(source, (str, Path)):
        if isinstance(source, Path) or not source.lstrip().startswith("{"):
            path = Path(source)
            if path.suffix.lower() != ".json":
                raise ValueError("Only .json designs can be loaded")
            source = path.read_text(encoding="utf-8")
        try:
            source = json.loads(source)
        except ValueError:
            raise ValueError("Invalid design JSON") from None
    if not isinstance(source, dict):
        raise ValueError("Expected a Huevat design")
    if set(source) == {"payload", "sha256"}:
        return _load_0_1_export(source, validate)
    labels = source.get("labels")
    if set(source)-{"huevat", "labels", "evidence"} != {"recipe", "sha256"}:
        raise ValueError("Expected a Huevat design")
    design = _restore(_unchanged(source["recipe"], source["sha256"]), validate)
    if labels is None:
        return design
    if not isinstance(design, Palette):
        raise ValueError("Only palettes have labels")
    return design.labeled(labels)


def _unchanged(body, sha256):
    try:
        matches = fingerprint(body) == sha256
    except (TypeError, ValueError):
        raise ValueError("A design must contain finite JSON data") from None
    if not matches:
        raise ValueError("The design's hash does not match. The file was changed or damaged")
    if not isinstance(body, dict):
        raise ValueError("Expected a Huevat design")
    return body


def _stored():
    """Every design that ships with the package."""
    from .catalog import gradient, variants
    for name in variants():
        yield gradient(name)
    for background in MUTED:
        for n in range(2, len(MUTED[background])+1):
            yield categorical(n, background=background)


_KNOWN = {}


def _known(body):
    if not _KNOWN:
        for design in _stored():
            recipe = design.to_recipe()["recipe"]
            recipe.pop("reversed", None)
            _KNOWN[fingerprint(recipe)] = design
    return _KNOWN.get(fingerprint(body))


def _restore(recipe, validate):
    version = recipe.get("algorithm_version")
    if version == "h4-sampling-v1":
        return _restore_sampled(recipe, validate)
    reverse = recipe.get("reversed", False)
    if not isinstance(reverse, bool):
        raise ValueError("reversed must be boolean")
    body = {k: v for k, v in recipe.items() if k != "reversed"}
    known = _known(body)
    if known is not None:
        return known.reversed() if isinstance(known, Gradient) and known._reverse != reverse else known
    unchecked = {"screen_pass": False, "outcome": "unvalidated-recipe"}
    if recipe.get("family") == "categorical":
        if version == CLEARER:
            check_clearer(recipe)
        else:
            check_recipe(recipe)
        report = {**unchecked, "recipe": recipe}
        if validate:
            if version == CLEARER:
                from ._legacy import validate_clearer as check
            else:
                from ._screening import validate_categorical as check
            report = _passed(check(recipe))
        return CategoricalPalette(tuple(to_hex(tuple(c)) for c in recipe["rgb"]), QualityReport(report))
    if version == "cyclic-v1":
        from ._paths_design import restore_cyclic
        kind, run = restore_cyclic(body)
    else:
        kind, run = _ordered_kind(body)
    if not validate:
        return kind(body, QualityReport(unchecked), {}, reverse)
    return kind(body, QualityReport(_passed(run(kind(body, QualityReport({}), {})))), {}, reverse)


def _ordered_kind(body):
    """The class of a sequential or diverging recipe, and the function that checks it."""
    from ._certify import certify, check_structure
    if body.get("algorithm_version") == "h3-families-v1":
        check_ordered(body)
        kind, proxy = HueGradient, proxy_recipe(body)
    else:
        check_structure(body)
        kind = {"uniform-diverging-v1": DivergingMap, "route-v1": WarningGradient}.get(body["identifier"], Gradient)
        proxy = body
    if not certify(proxy)["passed"]:
        raise ValueError("The gradient leaves the sRGB gamut or is not smooth")

    def run(path):
        if kind is HueGradient:
            from ._legacy import validate_ordered as validate
        elif kind is DivergingMap:
            from ._paths_design import validate_diverging as validate
        elif kind is WarningGradient:
            from ._route_design import validate_route as validate
        elif body["identifier"] == "uniform-v1":
            from ._uniform_design import validate
        else:
            from ._screening import validate_gradient as validate
        return validate(path)
    return kind, run


def _passed(report):
    if not report["screen_pass"]:
        raise QualityError("The loaded design fails its checks", report)
    return report


def _restore_sampled(recipe, validate):
    if set(recipe) != {"schema_version", "algorithm_version", "family", "source", "positions", "context"} or recipe["schema_version"] != 1 or recipe["family"] != "sampled":
        raise ValueError("Invalid sampled palette")
    source, positions, context = recipe["source"], recipe["positions"], recipe["context"]
    if not isinstance(source, dict) or set(source)-{"evidence"} != {"recipe", "sha256"}:
        raise ValueError("Invalid sampled palette")
    if context not in ("filled-fields", "data-marks") or not isinstance(positions, list) or not 2 <= len(positions) <= 1025:
        raise ValueError("Invalid sampled palette")
    for t in positions:
        _finite(t, "position")
    gradient = _restore(_unchanged(source["recipe"], source["sha256"]), validate)
    if not isinstance(gradient, Gradient):
        raise ValueError("The source of a sampled palette must be a gradient")
    n, cyclic = len(positions), gradient.family == "cyclic"
    even = [(i+.5)/n if cyclic else i/(n-1) for i in range(n)]
    spaced = all(abs(a-b) <= 1e-12 for a, b in zip(positions, even))
    if not spaced:
        if cyclic:
            raise ValueError("Phase bins must be evenly spaced")
        if positions[0] != 0 or positions[-1] != 1:
            raise ValueError("Positions must run from 0 to 1")
        if gradient._arms == "diverging" and (any(abs(a+b-1) > 1e-12 for a, b in zip(positions, positions[::-1]))
                                              or (n % 2 and positions[n//2] != .5)):
            raise ValueError("Diverging positions must be mirrored, with an exact center for odd counts")
    if validate and spaced:
        return gradient.discrete(n, context=context)
    report = {"screen_pass": False, "outcome": "unvalidated-recipe", "context": context, "positions": positions,
              "background": gradient.background}
    if validate:
        from ._sampling_design import screen
        report = _passed(screen(gradient, positions, context))
    return SampledPalette(tuple(to_hex(gradient.at(t)) for t in positions), QualityReport(report), tuple(positions), source)


def _load_0_1_export(value, validate):
    body = _unchanged(value["payload"], value["sha256"])
    if set(body) != {"version", "created_with", "source", "selection", "labels", "hex"} or body["version"] != "huevat-export-v1":
        raise ValueError("Unsupported export version")
    design, selection = load(body["source"], validate=validate), body["selection"]
    if selection is not None:
        n = selection.get("count") if isinstance(selection, dict) else None
        if not isinstance(design, Gradient):
            raise ValueError("Invalid discrete selection")
        _count_fits(design, n, selection.get("context"))
        design = _restore_sampled({"schema_version": 1, "algorithm_version": "h4-sampling-v1", "family": "sampled",
                                   "source": design.to_recipe(), "positions": [i/(n-1) for i in range(n)],
                                   "context": selection["context"]}, validate)
    if body["hex"] is not None and (not isinstance(design, Palette) or body["hex"] != list(design.colors)):
        raise ValueError("The listed colors do not match the design")
    return design if body["labels"] is None else design.labeled(body["labels"])


def _css(gradient, tolerance, max_stops):
    from .adapters._common import audit, interpolate, rgb_string
    if _finite(tolerance, "tolerance") <= 0:
        raise ValueError("tolerance must be positive")
    if isinstance(max_stops, bool) or not isinstance(max_stops, int) or not 3 <= max_stops <= 4097 or max_stops % 2 != 1:
        raise ValueError("max_stops must be an odd integer in [3, 4097]")
    count = min(33, max_stops)
    while True:
        positions = tuple(i/(count-1) for i in range(count))
        strings = tuple(rgb_string(gradient.at(t)) for t in positions)
        # Measure the numbers in the text, including their rounding.
        colors = tuple(tuple(float(v)/255 for v in s[4:-1].split(",")) for s in strings)
        written = tuple(float(f"{100*t:.15g}")/100 for t in positions)
        report = audit(gradient, lambda t: interpolate(written, colors, t), "css-srgb", count, tolerance)
        if report["approximation_pass"]:
            return "linear-gradient(90deg in srgb, "+", ".join(f"{c} {100*t:.15g}%" for t, c in zip(positions, strings))+")"
        if count == max_stops:
            raise QualityError("CSS cannot meet the tolerance within max_stops", report.to_dict())
        count = min(max_stops, 2*count-1)
