"""A short summary of any design's checks."""
from .gradients import Gradient, Palette
from .space import to_hex


def summarize(source):
    """Return a small JSON-ready status view without copying detailed checks."""
    if isinstance(source, Gradient):
        report, family, background, count = source._report, source.family, source.background, None
    elif isinstance(source, Palette):
        report = source.report
        family, background, count = report.get("family", "discrete"), report.get("background"), len(source)
    else:
        raise ValueError("Expected a Huevat gradient or palette")
    return {"family": family, "count": count, "screen_pass": report.screen_pass,
            "context": report.get("context", report.get("profile_context")),
            "background": None if background is None else to_hex(tuple(background)),
            "failed_checks": tuple(sorted({c["name"] for c in report.get("checks", ()) if not c["passed"]}))}
