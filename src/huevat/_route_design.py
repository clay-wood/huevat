"""Constant-speed paths that pass near several colors.

The path has linear J' and constant speed in (a', b'), like every huevat map, so
its steps are even whatever its shape. The heading is free, and is solved so that
the path passes as close to the given colors as sRGB and a smooth curve allow.
Each color sets the point at its own lightness. See docs/METHODS_ROUTE.md.
"""
import math
import warnings

try:
    import numpy as np
    from scipy.interpolate import PchipInterpolator
except ImportError:
    raise ImportError("Maps through several colors require huevat[design]") from None

from . import _cam16 as cam
from ._certify import certify
from ._paths_design import CENTER, DIVERGING_VERSION, PAUSE, validate_diverging
from ._uniform_design import (SEGMENTS, _basis, _minimize, _oklab, _path, _path_with_slopes, _room, _room_slopes,
                              validate as validate_uniform)
from .gradients import (ColorVisionWarning, DivergingMap, QualityReport, SearchExhaustedError, WarningGradient,
                        background_rgb, split_misses, summarize_misses)
from .space import from_hex

VERSION = "route-v1"
MARGIN = 1e-3                   # linear-sRGB distance kept from the gamut boundary
STARTS = (.5, .25, .8)          # chroma of the starting curve, relative to the colors
TURNING = (1., 4., 16., 64.)    # stiffer curves are tried until one passes
SMALLEST_SPAN = 30.             # J' covered by a map, or by one side of a diverging map


def _points(colors):
    ucs = cam.from_srgb(np.array([from_hex(c) for c in colors]))
    return ucs[np.argsort(ucs[:, 0], kind="stable")]


class _Curve:
    """Parameters x = (a0, b0, heading, speed, J' at the end, turning rates...)."""

    def __init__(self, points, start, end, stiffness, centered):
        self.start, self.end, self.centered = start, end, centered
        self.at = np.clip((points[:, 0]-start)/(end-start), 0, 1)
        order = np.argsort(self.at)
        self.at, self.targets = self.at[order], points[order, 1:]
        many = len(points) > 6
        self.knots, self.grid = (15, 129) if many else (7, 97)
        self.stiffness = (.0002 if many else .0015)*stiffness

    def evaluate(self, x):
        """Cost and room in sRGB, with a function for their derivatives."""
        turning = _basis(self.knots, self.grid)[1]
        rates = turning@x[5:]
        path, path_slopes = _path_with_slopes(x, self.start, self.grid)
        linear, linear_slopes = cam.to_linear_with_slopes(path)
        where = self.at*(self.grid-1)
        i = np.minimum(where.astype(int), self.grid-2)
        f = (where-i)[:, None]
        missed = path[i, 1:]*(1-f)+path[i+1, 1:]*f-self.targets
        cost = (missed**2).sum()/400+self.stiffness*(rates**2).mean()

        def slopes():
            by_x = path_slopes()
            missed_x = by_x[i, 1:]*(1-f[..., None])+by_x[i+1, 1:]*f[..., None]
            cost_x = missed.ravel()@missed_x.reshape(-1, len(x))/200
            cost_x[5:] += 2*self.stiffness*rates@turning/self.grid
            return cost_x, None, _room_slopes(np.nan_to_num(linear_slopes()@by_x))
        return (cost, (), _room(np.nan_to_num(linear, nan=-1.), MARGIN)), slopes

    def solve(self, speed=None):
        t = np.linspace(0, 1, self.grid)
        at, targets = self.at, self.targets
        if self.centered:
            keep = at > 0
            at, targets = np.r_[0, at[keep]], np.vstack([[0, 0], targets[keep]])
        at, first = np.unique(at, return_index=True)
        targets = targets[first]
        lower = np.r_[-60, -60, -20, speed or 1, self.end, np.full(self.knots, -150)]
        upper = np.r_[60, 60, 20, speed or 400, self.end, np.full(self.knots, 150)]
        if self.centered:
            lower[:2] = upper[:2] = 0
        best = None
        # From a fixed center at a fixed speed, every starting chroma gives the same start.
        for scale in STARTS[:1] if self.centered and speed else STARTS:
            curve = PchipInterpolator(at, targets*scale)(np.clip(t, at[0], at[-1]))
            slope = np.gradient(curve, t, axis=0)
            heading = np.unwrap(np.arctan2(slope[:, 1], slope[:, 0]))
            x = np.r_[curve[0], heading[3], speed or np.hypot(*slope.T).mean(), self.end,
                      np.interp(np.linspace(0, 1, self.knots), t, np.gradient(heading, t))]
            x = _minimize(self.evaluate, np.clip(x, lower, upper), lower, upper, {"maxiter": 1000, "ftol": 1e-10})
            cost, _, room = self.evaluate(x)[0]
            if np.isfinite(room).all() and room.min() > -2e-3 and (best is None or cost < best[0]):
                best = float(cost), x
        return best


def _fine(x, start, n):
    return _path(x, start, n)


def _hermite(nodes, slopes, widths):
    p, q = nodes[:-1], nodes[1:]
    dp, dq = widths*slopes[:-1], widths*slopes[1:]
    return np.stack([p, dp, 3*(q-p)-2*dp-dq, 2*(p-q)+dp+dq], axis=-1).tolist()


def _recipe(family, identifier, knots, segments, colors, background):
    return {"schema_version": 1, "algorithm_version": "h2-ordered-v1", "family": family, "background": list(background),
            "context": "filled-fields", "knots": list(knots), "segments": segments, "preferences": list(colors),
            "identifier": identifier}


def validate_route(path):
    """The checks of a sequential map; misses in simulated color vision only warn."""
    report = validate_uniform(path)
    blocking, missed = split_misses(report["checks"])
    if not report["dense_audit"]["cvd_order_pass"] and not any(c["name"].endswith("lightness_order") for c in blocking+missed):
        missed.append({"name": "dense/lightness_order", "condition": "simulated", "measured": None, "threshold": 1e-7, "relation": "<="})
    report.update(construction_version=VERSION, color_vision_warnings=summarize_misses(missed), color_vision_safe=not missed,
                  screen_pass=bool(report["certificate"]["passed"] and not blocking))
    return report


def _distances(gradient, colors):
    """How close the finished map comes to each color, in CAM16-UCS units."""
    path = cam.from_srgb(np.array(gradient._samples(1025)))
    return [{"color": c, "distance": float(np.linalg.norm(path-cam.from_srgb(np.array(from_hex(c))), axis=1).min())} for c in colors]


def _finish(attempts, describe, colors):
    """Return the first attempt that passes; otherwise report the last failure."""
    failures = [{"name": "no-smooth-path", "passed": False}]
    for kind, recipe, run, reverse in attempts:
        if not certify(recipe)["passed"]:
            continue
        report = run(kind(recipe, QualityReport({}), {}))
        if not report["screen_pass"]:
            failures = split_misses(report["checks"])[0] or failures
            continue
        report["colors"] = _distances(kind(recipe, QualityReport({}), {}), colors)
        if not report["color_vision_safe"]:
            misses = "; ".join(f"{w['check']} ({', '.join(w['conditions'])})" for w in report["color_vision_warnings"])
            warnings.warn(f"This map misses simulated color-vision checks: {misses}. See report['color_vision_warnings'].",
                          ColorVisionWarning, stacklevel=4)
        return kind(recipe, QualityReport(report), {}, reverse)
    names = ", ".join(sorted({c["name"].rsplit("/", 1)[-1] for c in failures}))
    raise SearchExhaustedError(f"No evenly stepped {describe} map near these colors passed: {names}. "
                               "Try fewer colors, or spread them over a wider range of lightness.",
                               {"screen_pass": False, "outcome": "search-exhausted", "infeasibility_proven": False,
                                "algorithm_version": VERSION, "closest_failures": failures})


def _strongest(colors):
    return max(colors, key=lambda c: np.hypot(*cam.from_srgb(np.array(from_hex(c)))[1:]))


def sequential(colors, background):
    """From the lightness of the darkest color to that of the lightest."""
    points = _points(colors)
    dark, light = points[0, 0], points[-1, 0]
    if light-dark < SMALLEST_SPAN:
        raise ValueError("The colors must differ more in lightness. Include a dark one and a light one")
    background = background_rgb(background)

    def attempts():
        for stiffness in TURNING:
            found = _Curve(points, dark, light, stiffness, False).solve()
            if found is None:
                continue
            x = found[1]
            segments = 2*SEGMENTS
            ok = _oklab(cam.to_linear(_fine(x, dark, segments*64+1)))
            slopes = np.gradient(ok, 1/64, axis=0, edge_order=2)[::64]
            recipe = _recipe("sequential", VERSION, [i/segments for i in range(segments+1)], _hermite(ok[::64], slopes, 1.),
                             [_strongest(colors)], background)
            yield WarningGradient, recipe, validate_route, _is_light(background)
    return _finish(attempts(), "sequential", colors)


def _is_light(background):
    return bool(cam.linearize(np.array(background))@np.array([.2126, .7152, .0722]) > .2)


def _arm_nodes(x, center, knots):
    """Path and derivative at arm positions; the slope vanishes at the neutral."""
    root = np.sqrt(knots*knots+PAUSE**2)
    full = math.sqrt(1+PAUSE**2)-PAUSE
    r, rate = np.clip((root-PAUSE)/full, 0, 1), knots/root/full
    n = 8193
    fine = _fine(x, center, n)
    slope = np.gradient(fine, 1/(n-1), axis=0, edge_order=2)
    t = np.linspace(0, 1, n)
    at = lambda values: np.stack([np.interp(r, t, column) for column in values.T], axis=1)
    return at(fine), rate[:, None]*at(slope)


def _diverging_recipe(sides, J0, knots, colors, background):
    widths, eps, pieces = np.diff(knots)[:, None], 1e-5, []
    for x in sides:
        nodes, slopes = _arm_nodes(x, J0, knots)
        tangent = (_oklab(cam.to_linear(nodes+eps*slopes))-_oklab(cam.to_linear(nodes-eps*slopes)))/(2*eps)
        pieces.append((_oklab(cam.to_linear(nodes)), tangent))
    (a, da), (b, db) = pieces
    both = np.r_[-knots[:0:-1], knots]
    return _recipe("diverging", DIVERGING_VERSION, ((both+1)/2).tolist(),
                   _hermite(a[::-1], -da[::-1], widths[::-1])+_hermite(b, db, widths), colors, background)


def diverging(low, high, center, background):
    """Two sides from one neutral gray, each passing near its own colors."""
    sides, J0 = [_points(low), _points(high)], CENTER[center]
    outer = [points[0, 0] if center == "light" else points[-1, 0] for points in sides]
    end = sum(outer)/2
    if abs(end-J0) < SMALLEST_SPAN or (end < J0) != (center == "light"):
        raise ValueError(f"With a {center} center, the outermost colors must be much {'darker' if center == 'light' else 'lighter'}")
    background = background_rgb(background)
    knots = np.r_[0, PAUSE*np.array([.5, 1, 2, 4, 10, 40]), np.linspace(.05, 1, 26)]

    def attempts():
        for stiffness in TURNING:
            curves = [_Curve(points, J0, end, stiffness, True) for points in sides]
            free = [curve.solve() for curve in curves]
            if None in free:
                continue
            # Both sides must step equally. One side bends more, or the other less.
            speeds = sorted(x[3] for _, x in free)
            options = [[curve.solve(v) for curve in curves] for v in (speeds[0], sum(speeds)/2, speeds[1])]
            options = [o for o in options if None not in o]
            for option in sorted(options, key=lambda o: sum(cost for cost, _ in o)):
                yield DivergingMap, _diverging_recipe([x for _, x in option], J0, knots, [_strongest(low), _strongest(high)],
                                                      background), validate_diverging, False
    return _finish(attempts(), "diverging", [*low, *high])
