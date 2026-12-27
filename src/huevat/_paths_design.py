"""Diverging and closed constant-speed CAM16-UCS paths, and a disc for complex values.

Choose a lightness rate L'(phi) with |L'| <= V and a heading theta(phi). Then
    J' = J0 + int L',   (a', b') = c + int sqrt(V^2 - L'^2) (cos theta, sin theta)
has speed exactly V everywhere. ``uniform.sequential`` is the case of constant L'.

A phase map needs a closed path. With theta advancing one turn per cycle and a
lightness rate whose square repeats every half turn, opposite halves of the
(a', b') integral cancel, so the path closes without solving for closure.
See docs/METHODS_PHASE.md and docs/METHODS_DIVERGING.md.
"""
from dataclasses import dataclass
import math

try:
    import numpy as np
except ImportError:
    raise ImportError("Phase colors require huevat[design]") from None

from . import _cam16 as cam
from .gradients import (ColorVisionWarning, DivergingMap, Gradient, QualityError, QualityReport, SampledPalette,
                        SearchExhaustedError, _finite, background_rgb, split_misses, summarize_misses)
from .space import from_hex, to_hex
from .vision import simulation_matrix

VERSION = "cyclic-v1"
SEGMENTS = 64                   # cubic Oklab segments in the delivered path
MARGIN = 5e-4                   # linear-sRGB distance kept from the gamut boundary
STEP_CV_MAX = .01               # CAM16-UCS, delivered path, 256 steps including the wrap
FAR_PHASE = 60                  # degrees; phases at least this far apart must look different
SEPARATION_MIN = 8.             # smallest CAM16-UCS distance accepted between them
BIN_SEPARATION_MIN = 4.         # smallest CAM16-UCS distance between neighboring bins
ROUNDING = .35                  # softening of the lightness turning points; 0 is a sharp crease
LIGHTNESS_SHARE = {1: .94, 2: .6}   # peak lightness rate over total speed
DEFICIENCIES = ("protan", "deutan", "tritan")
# (J0, V, heading in degrees, center a', center b', turning direction)
DEFAULTS = {1: (52.2, 35.9, 157., 2., 1.5, -1), 2: (55.9, 33.2, 208., 7.9, -5.9, 1)}
# Largest gray-centered disc in sRGB when phase 0 is tilted 45 degrees toward light.
DISC = {"J": 71., "radius": 28.4, "tilt": 45., "hue": 150.}

_LMS = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
                 [.0883024619, .2817188376, .6299787005]])
_LAB = np.array([[.2104542553, .793617785, -.0040720468], [1.9779984951, -2.428592205, .4505937099],
                 [.0259040371, .7827717662, -.808675766]])


def _integral(f, h):
    slope = np.gradient(f, h, axis=0, edge_order=2)
    steps = h*(f[1:]+f[:-1])/2-h*h*(slope[1:]-slope[:-1])/12
    return np.concatenate([np.zeros_like(f[:1]), np.cumsum(steps, axis=0)])


def _loop(x, cycles, turn, n=2049):
    """Path over phi in [-pi, pi]; lightest at phi = 0."""
    J0, V, heading, ca, cb = x
    phi = np.linspace(-np.pi, np.pi, n)
    s = np.sin(cycles*phi)
    s = s/np.sqrt(s*s+ROUNDING**2)*math.sqrt(1+ROUNDING**2)
    rate = -LIGHTNESS_SHARE[cycles]*V*s
    theta = turn*(phi+np.pi/2)+math.radians(heading)
    v = np.sqrt(V*V-rate*rate)
    J = _integral(rate, phi[1]-phi[0])
    ab = _integral(np.stack([v*np.cos(theta), v*np.sin(theta)], -1), phi[1]-phi[0])
    return np.column_stack([J0+J-(J.max()+J.min())/2, ab-ab[:-1].mean(0)+[ca, cb]])


def _room(ucs):
    linear = np.nan_to_num(cam.to_linear(ucs), nan=-1.)
    return np.minimum(linear, 1-linear).min(axis=1)


def _solve(color, cycles):
    """Largest loop whose hue at +pi/2 is the hue of ``color``."""
    from scipy.optimize import minimize
    ucs = cam.from_srgb(np.array(from_hex(color)))
    if np.hypot(*ucs[1:]) < 2:
        raise ValueError("color is too close to gray to set a hue")
    unit = ucs[1:]/np.hypot(*ucs[1:])
    angle, n = math.degrees(math.atan2(unit[1], unit[0])), 129
    at = 3*(n-1)//4             # phi = +pi/2
    best = None
    for turn in (1, -1):
        def aligned(x):
            a, b = _loop(x, cycles, turn, n)[at, 1:]
            return (a*unit[1]-b*unit[0])/10
        # Started where the loop is centered on gray and its hue is already right.
        start = [55., 18., angle, 0., 0.]
        first = _loop(start, cycles, turn, n)[at, 1:]
        start[2] += angle-math.degrees(math.atan2(first[1], first[0]))
        result = minimize(lambda x: -x[1]/10, start, method="SLSQP",
                          bounds=[(25, 85), (5, 60), (start[2]-90, start[2]+90), (-20, 20), (-20, 20)],
                          constraints=[{"type": "eq", "fun": aligned},
                                       {"type": "ineq", "fun": lambda x: 10*(_room(_loop(x, cycles, turn, n))-MARGIN)}],
                          options={"maxiter": 100, "ftol": 1e-6})
        x, side = result.x, _loop(result.x, cycles, turn, n)[at, 1:]@unit
        if abs(aligned(x)) > 1e-3 or side <= 0:
            continue
        for _ in range(40):     # gamut can still be crossed between the solver's samples
            if _room(_loop(x, cycles, turn)).min() >= MARGIN:
                break
            x = np.r_[x[0], x[1]*.995, x[2:]]
        else:
            continue
        if best is None or x[1] > best[0][1]:
            best = x, turn
    if best is None:
        raise SearchExhaustedError(f"No closed path with the hue of {color} was found. Try another color.",
                                   {"screen_pass": False, "outcome": "search-exhausted", "infeasibility_proven": False})
    return best


def _fit(color, cycles, lightness):
    """Loop that spans exactly ``lightness`` and keeps distant phases apart.

    The range fixes the mean lightness and the speed, which leaves the heading and
    the (a', b') center. A color fixes the heading for each center. The rest is
    small enough to search on a grid: of the loops inside sRGB, the one whose
    distant phases differ most, over all kinds of vision, is returned.
    """
    J0 = sum(lightness)/2
    V = (lightness[1]-lightness[0])/np.ptp(_loop((0, 1, 0, 0, 0), cycles, 1)[:, 0])
    step = 2 if color else 4
    axis = np.arange(-24, 25, step)
    centers = np.array([(a, b) for a in axis for b in axis], dtype=float)
    found = []
    for turn in (1, -1):
        base = _loop((J0, V, 0, 0, 0), cycles, turn, 65)
        if color:
            hue, at = _hue(color), base[48, 1:]         # phi = +pi/2
            sine = (centers[:, 0]*math.sin(hue)-centers[:, 1]*math.cos(hue))/np.hypot(*at)
            inside = np.abs(sine) < 1
            headings, middles = hue+np.arcsin(sine[inside])-math.atan2(at[1], at[0]), centers[inside]
            reach = middles@[math.cos(hue), math.sin(hue)]+np.hypot(*at)*np.sqrt(1-sine[inside]**2)
            # The color must be at least as strong as in a gray-centered loop.
            keep = reach >= np.hypot(*at)-1e-9
            headings, middles = headings[keep], middles[keep]
        else:
            headings = np.repeat(np.arange(0, 2*np.pi, np.pi/6), len(centers))
            middles = np.tile(centers, (12, 1))
        cos, sin = np.cos(headings)[:, None], np.sin(headings)[:, None]
        a, b = base[:, 1], base[:, 2]
        loops = np.stack([np.broadcast_to(base[:, 0], (len(headings), 65)), cos*a-sin*b+middles[:, :1],
                          sin*a+cos*b+middles[:, 1:]], axis=-1)
        linear = np.nan_to_num(cam.to_linear(loops.reshape(-1, 3)), nan=-1.).reshape(loops.shape)
        room = np.minimum(linear, 1-linear).min(axis=(1, 2))
        for k in np.flatnonzero(room >= MARGIN):
            apart = min(separation(cam.encode(linear[k, :-1:2])).values())
            found.append((apart, (J0, V, math.degrees(headings[k]), *middles[k]), turn))
    # The gamut can still be crossed between the search samples.
    for _, x, turn in sorted(found, key=lambda f: -f[0]):
        if _room(_loop(x, cycles, turn)).min() >= MARGIN/2:
            return x, turn
    raise SearchExhaustedError("No closed path with this lightness range fits inside sRGB.",
                               {"screen_pass": False, "outcome": "search-exhausted", "infeasibility_proven": False})


def _oklab_segments(ucs):
    per = (len(ucs)-1)//SEGMENTS
    ok = _oklab(ucs)
    ok[-1] = ok[0]              # remove the integration residue so the ends share one color
    wrapped = np.vstack([ok[-2], ok, ok[1]])
    slopes = ((wrapped[2:]-wrapped[:-2])*per/2)[::per]
    p, q, dp, dq = ok[:-1:per], ok[per::per], slopes[:-1], slopes[1:]
    return np.stack([p, dp, 3*(q-p)-2*dp-dq, 2*(p-q)+dp+dq], axis=-1).tolist()


def _seen(rgb, deficiency):
    if deficiency == "normal":
        return cam.from_srgb(rgb)
    matrix = np.array(simulation_matrix(deficiency, 100))
    return cam.from_linear(np.clip(cam.linearize(rgb)@matrix.T, 0, 1))


def separation(rgb):
    """Smallest color distance between phases at least FAR_PHASE apart, per kind of vision."""
    index = np.arange(len(rgb))
    gap = np.abs(index[:, None]-index)
    far = np.minimum(gap, len(rgb)-gap)*360 >= FAR_PHASE*len(rgb)
    result = {}
    for name in ("normal",)+DEFICIENCIES:
        ucs = _seen(rgb, name)
        result[name] = float(np.linalg.norm(ucs[:, None]-ucs, axis=2)[far].min())
    return result


def _screen(path, cycles):
    rgb = np.array(path._samples(257))
    steps = np.linalg.norm(np.diff(cam.from_srgb(rgb), axis=0), axis=1)
    lab = cam.srgb_to_lab(rgb[::4])
    de = cam.ciede2000(lab[1:], lab[:-1])
    far = separation(rgb[:-1:2])
    J = cam.from_srgb(rgb)[:, 0]
    limits = [("cam16_step_cv", "normal", float(steps.std()/steps.mean()), STEP_CV_MAX, "<="),
              ("wrap_gap", "normal", float(np.abs(rgb[0]-rgb[-1]).max()), 1e-6, "<="),
              ("far_phase_separation", "normal", far["normal"], SEPARATION_MIN, ">=")]
    if cycles == 1:             # two cycles cannot meet this; see METHODS_PHASE.md
        limits += [("far_phase_separation", name, far[name], SEPARATION_MIN, ">=") for name in DEFICIENCIES]
    checks = [{"name": name, "condition": condition, "measured": value, "threshold": limit, "relation": relation,
               "passed": bool(value <= limit if relation == "<=" else value >= limit)}
              for name, condition, value, limit, relation in limits]
    return {"construction_version": VERSION, "profile_version": "cyclic-screening-v1", "context": "filled-fields",
            "background": list(path.background), "checks": checks, "screen_pass": all(c["passed"] for c in checks),
            "far_phase_separation": far, "color_vision_safe": min(far.values()) >= SEPARATION_MIN,
            "ciede2000_step_cv": float(de.std()/de.mean()), "lightness_range": [float(J.min()), float(J.max())],
            "viewing_conditions": cam.VIEWING, "approved_default": False,
            "scope": "model evenness and simulated color vision on a finite grid; not a human-discrimination result"}


@dataclass(frozen=True, repr=False, eq=False)
class PhaseMap(Gradient):
    """A gradient whose two ends are one color. ``at(0)`` is -pi and ``at(1)`` is +pi."""

    def at_phase(self, phi):
        """Color of an angle in radians; any real angle is wrapped."""
        return self.at((_finite(phi, "phi")+math.pi)/(2*math.pi) % 1.)

    def reversed(self):
        return PhaseMap(self._recipe, self._report, self._discrete_records, not self._reverse)

    def discrete(self, n=8, *, context=None):
        """Colors at the centers of n equal phase bins covering [-pi, pi]."""
        if isinstance(n, bool) or not isinstance(n, int) or n < 3:
            raise ValueError("n must be an integer of at least three")
        if context not in (None, "filled-fields"):
            raise ValueError("Phase bins support the filled-fields context")
        colors = [to_hex(self.at((i+.5)/n)) for i in range(n)]
        ucs = cam.from_srgb(np.array([from_hex(c) for c in colors]))
        nearest = float(np.linalg.norm(ucs-np.roll(ucs, 1, axis=0), axis=1).min())
        report = {"screen_pass": nearest >= BIN_SEPARATION_MIN, "context": "filled-fields", "background": list(self.background),
                  "checks": [{"name": "neighboring_bins", "condition": "normal", "measured": nearest, "relation": ">=",
                              "threshold": BIN_SEPARATION_MIN, "passed": nearest >= BIN_SEPARATION_MIN}],
                  "source_sha256": self.to_recipe()["sha256"], "hex": colors}
        if not report["screen_pass"]:
            raise QualityError(f"{n} phase bins are too similar. Reduce n.", report)
        return SampledPalette(colors, QualityReport(report), tuple((i+.5)/n for i in range(n)), self.to_recipe())


def cyclic(color, cycles, background, lightness=None):
    if lightness:
        x, turn = _fit(color, cycles, lightness)
    elif color is None:
        *x, turn = DEFAULTS[cycles]
    else:
        x, turn = _solve(color, cycles)
    ucs = _loop(x, cycles, turn)
    recipe = {"schema_version": 1, "algorithm_version": VERSION, "family": "cyclic", "background": list(background),
              "context": "filled-fields", "knots": [i/SEGMENTS for i in range(SEGMENTS+1)],
              "segments": _oklab_segments(ucs), "preferences": [color] if color else [], "identifier": VERSION}
    report = _screen(PhaseMap(recipe, QualityReport({}), {}), cycles)
    report["parameters"] = {"cycles": cycles, "J": float(x[0]), "speed": float(x[1]), "heading": float(x[2]),
                            "center": [float(x[3]), float(x[4])], "turn": turn}
    if not report["screen_pass"]:
        names = sorted({c["condition"] for c in report["checks"] if not c["passed"]})
        hint = f" Distant phases look alike under: {', '.join(names)}. Try another hue, or cycles=2 to skip that check." if cycles == 1 else ""
        raise SearchExhaustedError(f"The phase map for {color} failed its checks.{hint}", report)
    return PhaseMap(recipe, QualityReport(report), {})


def restore_cyclic(recipe):
    """The class of a saved phase map, and the function that checks it."""
    required = {"schema_version", "algorithm_version", "family", "background", "context", "knots", "segments",
                "preferences", "identifier"}
    if set(recipe) != required or recipe["schema_version"] != 1 or recipe["family"] != "cyclic" or recipe["context"] != "filled-fields":
        raise ValueError("Invalid phase map")
    background_rgb(recipe["background"])
    try:
        shape, finite = np.shape(recipe["segments"]), np.isfinite(np.array(recipe["segments"], dtype=float)).all()
    except (TypeError, ValueError):
        shape, finite = (), False
    if shape != (SEGMENTS, 3, 4) or not finite or list(recipe["knots"]) != [i/SEGMENTS for i in range(SEGMENTS+1)]:
        raise ValueError("Invalid phase map path")
    for color in recipe["preferences"]:
        from_hex(color)

    def run(path):
        try:
            report = _screen(path, 1)
            # Two-cycle maps don't have to separate distant phases in simulated vision.
            return report if report["screen_pass"] else _screen(path, 2)
        except ValueError:
            raise ValueError("The phase map leaves the sRGB gamut") from None
    return PhaseMap, run


def _disc(x, y):
    tilt, hue = math.radians(DISC["tilt"]), math.radians(DISC["hue"])
    real = np.array([math.sin(tilt), math.cos(tilt)*math.cos(hue), math.cos(tilt)*math.sin(hue)])
    imaginary = np.array([0, -math.sin(hue), math.cos(hue)])
    ucs = np.array([DISC["J"], 0, 0])+DISC["radius"]*(x[..., None]*real+y[..., None]*imaginary)
    return np.clip(cam.encode(cam.to_linear(ucs)), 0, 1)


def phase_magnitude(phase, magnitude, bad):
    phase, magnitude = (np.ma.filled(np.ma.asarray(v, dtype=float), np.nan) for v in (phase, magnitude))
    phase, magnitude = np.broadcast_arrays(phase, magnitude)
    missing = ~(np.isfinite(phase) & np.isfinite(magnitude))
    if np.any((magnitude < 0) | (magnitude > 1)):
        raise ValueError("magnitude must be in [0, 1]; scale it first")
    phase, magnitude = np.where(missing, 0, phase), np.where(missing, 0, magnitude)
    rgb = _disc(magnitude*np.cos(phase), magnitude*np.sin(phase))
    rgb[missing] = bad
    return rgb


def phase_magnitude_key(size):
    y, x = np.mgrid[-1:1:size*1j, -1:1:size*1j]
    inside = np.hypot(x, y) <= 1
    return np.dstack([_disc(np.where(inside, x, 0), np.where(inside, y, 0)), inside.astype(float)])


# --- Diverging -------------------------------------------------------------

DIVERGING_VERSION = "uniform-diverging-v1"
CENTER = {"light": 95., "dark": 18.}                     # J' of the exact neutral
ENDS = {"light": np.arange(32., 61., 2.), "dark": np.arange(56., 85., 2.)}
# The recipe format needs a continuous slope, so t pauses at the center over this
# fraction of an arm. The colors themselves still turn sharply at the neutral.
PAUSE = 5e-4
_ARM_KNOTS = np.r_[0, PAUSE*np.array([.5, 1, 2, 4, 10, 40]), np.linspace(.08, 1, 10)]
ARM_SEPARATION_MIN = .0405       # Oklab; just above the .04 h1 limit


def _arms(hues, J_center, J_end, chroma, u):
    """Two straight arms from exact gray at u = 0, with the u-derivative.

    Equal chroma and lightness at the ends make the arms mirror images in
    lightness and in distance from the center; straight arms have constant speed.
    """
    root = np.sqrt(u*u+PAUSE**2)
    full = math.sqrt(1+PAUSE**2)-PAUSE
    r, rate = (root-PAUSE)/full, u/root/full
    ends = np.array([[J_end-J_center, chroma*math.cos(h), chroma*math.sin(h)] for h in hues])
    direction = ends[(u > 0).astype(int)]
    return np.array([J_center, 0, 0])+r[:, None]*direction, rate[:, None]*direction


def _strongest(hue, J_center, J_ends):
    """Largest end chroma, for each end lightness, that keeps the straight arm inside sRGB."""
    s, J_ends = np.linspace(0, 1, 65)[:, None], np.asarray(J_ends, dtype=float)
    low, high = np.zeros(len(J_ends)), np.full(len(J_ends), 90.)
    direction = np.array([0, math.cos(hue), math.sin(hue)])
    along = np.array([J_center, 0, 0])+s*((J_ends-J_center)[:, None, None]*np.array([1, 0, 0]))
    for _ in range(24):
        middle = (low+high)/2
        fits = _room((along+s*(middle[:, None, None]*direction)).reshape(-1, 3)).reshape(-1, len(s)).min(axis=1) >= MARGIN
        low, high = np.where(fits, middle, low), np.where(fits, high, middle)
    return low


def _oklab(ucs):
    return np.cbrt(np.maximum(cam.to_linear(ucs), 0)@_LMS.T)@_LAB.T


def _apart(hues, J_center, J_end, chroma):
    """Smallest Oklab distance between the arms at a quarter to full radius."""
    r = np.array([.25, .5, .75, 1])
    first, second = (_oklab(_arms(hues, J_center, J_end, chroma, side*r)[0]) for side in (-1, 1))
    return float(np.linalg.norm(first-second, axis=1).min())


def _diverging_recipe(hues, J_center, J_end, chroma, colors, background):
    knots = np.r_[-_ARM_KNOTS[:0:-1], _ARM_KNOTS]
    nodes, slopes = _arms(hues, J_center, J_end, chroma, knots)
    eps = 1e-5
    ok, tangent = _oklab(nodes), (_oklab(nodes+eps*slopes)-_oklab(nodes-eps*slopes))/(2*eps)
    h = np.diff(knots)[:, None]
    p, q, dp, dq = ok[:-1], ok[1:], h*tangent[:-1], h*tangent[1:]
    segments = np.stack([p, dp, 3*(q-p)-2*dp-dq, 2*(p-q)+dp+dq], axis=-1)
    return {"schema_version": 1, "algorithm_version": "h2-ordered-v1", "family": "diverging", "background": list(background),
            "context": "filled-fields", "knots": ((knots+1)/2).tolist(), "segments": segments.tolist(),
            "preferences": list(colors), "identifier": DIVERGING_VERSION}


def validate_diverging(path):
    """Every h1 check is measured. Normal-vision misses block; the others become warnings."""
    from ._screening import validate_gradient
    from .evaluation import evaluate
    from ._uniform_design import measure
    report = validate_gradient(path)
    # Three 8-bit ratios are read at 129 samples instead of 257. At 257 one step
    # is about one 8-bit level, so they measure rounding, not the design. The
    # original readings stay in ``h1_8bit_step_checks``.
    coarse = evaluate(np.array(path._samples(257)[::2]), "diverging", encoding="u8",
                      context="filled-fields", background="light")
    moved = lambda c: c["name"].rsplit("/", 1)[-1] in ("speed_cv", "lightness_step_ratio", "distance_relative_difference_max")
    u8 = lambda c: c["name"].startswith("u8/") and moved(c)
    original = [c for c in report["checks"] if u8(c)]
    checks = [c for c in report["checks"] if not u8(c)]
    checks += [dict(c, name="u8-129/"+c["name"]) for c in coarse["criteria"] if moved(c)]
    uniformity = measure(path).to_dict()
    for index, arm in enumerate(uniformity["arms"]):
        checks.append({"name": f"uniform/arm_{index}/cam16_step_cv", "condition": "normal", "level": "construction",
                       "measured": arm["cam16_ucs"]["step_cv"], "threshold": STEP_CV_MAX, "relation": "<=",
                       "passed": arm["cam16_ucs"]["step_cv"] <= STEP_CV_MAX})
    blocking, missed = split_misses(checks)
    if not report["dense_audit"]["cvd_order_pass"] and not any(c["name"].endswith("lightness_order") for c in blocking+missed):
        missed.append({"name": "dense/lightness_order", "condition": "simulated", "measured": None, "threshold": 1e-7, "relation": "<="})
    report.update(profile_version=DIVERGING_VERSION, construction_version=DIVERGING_VERSION, uniformity=uniformity,
                  checks=checks, h1_8bit_step_checks=original, color_vision_warnings=summarize_misses(missed),
                  color_vision_safe=not missed, screen_pass=bool(report["certificate"]["passed"] and not blocking))
    return report


def _hue(color):
    ucs = cam.from_srgb(np.array(from_hex(color)))
    if np.hypot(*ucs[1:]) < 2:
        raise ValueError(f"{color} is too close to gray to set a hue")
    return math.atan2(ucs[2], ucs[1])


def diverging(low, high, center, background, lightness=None):
    import warnings
    hues, J0, ends = (_hue(low), _hue(high)), CENTER[center], ENDS[center]
    if lightness:
        J0, ends = (lightness[1], lightness[:1]) if center == "light" else (lightness[0], lightness[1:])
    # The longest arms both hues can display give the most distinct steps. Keep
    # to end lightnesses where the hues are also strong enough to tell apart.
    options = [(.998*float(c), float(J)) for c, J in zip(np.minimum(*(_strongest(h, J0, ends) for h in hues)), ends)]
    distinct = [c for c in options if _apart(hues, J0, c[1], c[0]) >= ARM_SEPARATION_MIN]
    chroma, J1 = max(distinct or options, key=lambda c: math.hypot(c[0], c[1]-J0))
    recipe = _diverging_recipe(hues, J0, J1, chroma, (low, high), background)
    path = DivergingMap(recipe, QualityReport({}), {})
    report = validate_diverging(path)
    report["parameters"] = {"hues": [math.degrees(h) % 360 for h in hues], "J_center": J0, "J_end": J1, "chroma": chroma}
    if not report["screen_pass"]:
        names = sorted({c["name"].rsplit("/", 1)[-1] for c in split_misses(report["checks"])[0]}) or ["continuous-certificate"]
        raise SearchExhaustedError(f"The {low} to {high} map fails for normal vision: {', '.join(names)}. Choose hues that differ more.", report)
    if not report["color_vision_safe"]:
        misses = "; ".join(f"{w['check']} ({', '.join(w['conditions'])})" for w in report["color_vision_warnings"])
        warnings.warn(f"This map misses simulated color-vision checks: {misses}. See report['color_vision_warnings'].",
                      ColorVisionWarning, stacklevel=3)
    return DivergingMap(recipe, QualityReport(report), {})
