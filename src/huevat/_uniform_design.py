"""Optional construction of constant-speed CAM16-UCS paths.

Write the path as (J', a', b')(t) with J' linear and
    a'(t) = a0 + v int cos(theta),  b'(t) = b0 + v int sin(theta).
Its speed sqrt((dJ'/dt)^2 + v^2) is constant for every heading theta(t), so
evenness is a property of the parameterization, not an optimization target.
Only the heading, offset and speed are solved for: the smoothest curve that
passes through the requested color, holds its hue and stays inside sRGB.
See docs/METHODS_UNIFORM.md.
"""
import importlib.metadata as md

try:
    import numpy as np
    from scipy.optimize import minimize
except ImportError:
    raise ImportError("Constant-speed construction requires huevat[design]") from None

from . import _cam16 as cam
from ._certify import certify
from ._screening import validate_gradient
from .evaluation import evaluate
from .gradients import Gradient, QualityReport, SearchExhaustedError, background_rgb
from .space import from_hex, to_hex

VERSION = "uniform-v1"
DARK, LIGHT = 12., 97.          # default J' range; stretched for colors outside it
KNOTS = 7                       # piecewise-linear turning rate d(theta)/dt
GRID, FINE_GRID = 129, 513      # collocation samples: search, then repair between samples
SEGMENTS = 32                   # cubic Oklab segments in the delivered recipe
MARGIN = 5e-4                   # linear-sRGB distance kept from the gamut boundary
MOST_EVALUATIONS = 250          # solves that settle need fewer; the rest go round without fitting
RESIDUAL = 2e-4                 # largest accepted constraint violation
WEIGHTS = {"turning": .002, "hue_drift": 3., "excess_chroma": 6., "light_end_chroma": .1, "light_end_drop": .001}
ACCEPTABLE_COST = .35           # above this the path detours; prefer less chroma
STEP_CV_MAX = .01               # delivered cubic path, CAM16-UCS, 257 samples
LIGHTNESS_DEVIATION_MAX = .1    # J' units from a straight line
CHROMA_SCALES = (1., .985, .97, .94, .9, .85, .8, .7, .6, .5)

_LMS = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
                 [.0883024619, .2817188376, .6299787005]])
_LAB = np.array([[.2104542553, .793617785, -.0040720468], [1.9779984951, -2.428592205, .4505937099],
                 [.0259040371, .7827717662, -.808675766]])


def _oklab(linear):
    return np.cbrt(np.maximum(linear, 0)@_LMS.T)@_LAB.T


def _path(x, dark, n):
    """Vectorized over rows of x = (a0, b0, theta0, v, light, turning rates...)."""
    t = np.linspace(0, 1, n)
    knots = x.shape[1]-5
    turning = x[:, 5:]@np.stack([np.interp(t, np.linspace(0, 1, knots), row) for row in np.eye(knots)])

    def integrate(values):
        steps = (values[:, 1:]+values[:, :-1])/(2*(n-1))
        return np.concatenate([np.zeros((len(x), 1)), np.cumsum(steps, axis=1)], axis=1)

    theta = x[:, 2:3]+integrate(turning)
    a = x[:, 0:1]+x[:, 3:4]*integrate(np.cos(theta))
    b = x[:, 1:2]+x[:, 3:4]*integrate(np.sin(theta))
    return np.stack([dark+(x[:, 4:5]-dark)*t, a, b], axis=-1), turning


class _Stalled(Exception):
    """A solve used up its evaluations without settling."""


class _Problem:
    def __init__(self, target, grid=GRID, lightness=None):
        self.target, self.grid, self.lightness = target, grid, lightness
        ok = _oklab(cam.to_linear(target))
        chroma = np.hypot(*ok[1:])
        self.axis = ok[1:]/max(chroma, 1e-9)
        self.chroma = max(chroma, .02)      # grays keep a finite scale
        # Requested ends are exact; otherwise the light end may come down.
        self.dark, self.light = lightness or (min(DARK, target[0]), max(LIGHT, target[0]))
        self.lowest_light = self.light if lightness else min(self.light, max(75., target[0]))
        self.key = None

    def _evaluate(self, x):
        ucs, turning = _path(x, self.dark, self.grid)
        linear = cam.to_linear(ucs)
        ok = _oklab(linear)/self.chroma
        along = ok[..., 1]*self.axis[0]+ok[..., 2]*self.axis[1]
        across = ok[..., 2]*self.axis[0]-ok[..., 1]*self.axis[1]
        chroma = np.hypot(ok[..., 1], ok[..., 2])
        cost = (WEIGHTS["turning"]*(turning**2).mean(1)
                + WEIGHTS["hue_drift"]*(across**2+np.minimum(along, 0)**2).mean(1)
                + WEIGHTS["excess_chroma"]*(np.maximum(chroma-1, 0)**2).mean(1)
                + WEIGHTS["light_end_chroma"]*chroma[:, -1]**2
                + WEIGHTS["light_end_drop"]*(self.light-x[:, 4]))
        # Linear lightness fixes where the target must sit; local quadratic
        # interpolation reads the path there.
        at = np.clip((self.target[0]-self.dark)/(x[:, 4]-self.dark), 0, 1)*(self.grid-1)
        i = np.minimum(at.astype(int), self.grid-2)
        f, rows = (at-i)[:, None], np.arange(len(x))
        p = [ucs[rows, np.clip(i+k, 0, self.grid-1), 1:] for k in (-1, 0, 1, 2)]
        inner = ((i > 0) & (i < self.grid-2))[:, None]
        point = p[1]+f*(p[2]-p[1])-inner*f*(1-f)/4*(p[3]-p[2]-p[1]+p[0])
        gamut = np.concatenate([linear-MARGIN, 1-MARGIN-linear], axis=1).reshape(len(x), -1)
        return cost, (point-self.target[1:])/10, 10*gamut

    def values(self, x):
        """Value and forward-difference gradient of all terms in one batch."""
        if self.key != x.tobytes():
            h = 1e-6
            batch = self._evaluate(np.vstack([x, x+h*np.eye(len(x))]))
            self.key = x.tobytes()
            self.evaluations += 1
            if self.evaluations > MOST_EVALUATIONS:
                raise _Stalled
            self.cached = [(v[0], ((v[1:]-v[0])/h).T) for v in batch]
        return self.cached

    def solve(self, start):
        angle = np.arctan2(self.target[2], self.target[1])
        bounds = [(-60, 60)]*2+[(angle-2*np.pi, angle+2*np.pi), (0, 150), (self.lowest_light, self.light)]+[(-30, 30)]*KNOTS
        start = np.clip(start, *np.array(bounds).T)
        self.key, self.evaluations = None, 0
        try:
            result = self._minimize(start, bounds)
        except _Stalled:
            return None
        cost, point, gamut = self._evaluate(result.x[None])
        residual = float(max(np.abs(point).max(), -gamut.min()))
        return (float(cost[0]), result.x) if np.isfinite(residual) and residual <= RESIDUAL else None

    def _minimize(self, start, bounds):
        return minimize(lambda x: self.values(x)[0][0], start, jac=lambda x: self.values(x)[0][1],
                          method="SLSQP", bounds=bounds, options={"maxiter": 150, "ftol": 1e-7},
                          constraints=[{"type": "eq", "fun": lambda x: self.values(x)[1][0], "jac": lambda x: self.values(x)[1][1]},
                                       {"type": "ineq", "fun": lambda x: self.values(x)[2][0], "jac": lambda x: self.values(x)[2][1]}])

    def starts(self):
        """One clockwise and one counterclockwise loop through the target."""
        a, b = self.target[1:]
        angle, chroma = np.arctan2(b, a), np.hypot(a, b)
        for sign in (1, -1):
            yield np.r_[.3*a, .3*b, angle-.6*sign, chroma, self.light-1, np.full(KNOTS, 2.*sign)]


def _candidates(target, lightness=None, tolerance=np.inf, strongest=1.):
    """Yield (chroma scale, cost, x, problem), most faithful color first.

    Colors on the gamut boundary can leave no room for a smooth curve, so
    chroma steps down until one exists, or until the color has moved by more
    than ``tolerance``. It starts at ``strongest``. Lightness and hue angle are kept.
    """
    for scale in CHROMA_SCALES:
        if scale > strongest:
            continue
        if (1-scale)*np.hypot(*target[1:]) > tolerance:
            return
        problem = _Problem(np.r_[target[0], scale*target[1:]], lightness=lightness)
        linear = cam.to_linear(problem.target)
        if min(linear.min(), 1-linear.max()) < MARGIN/2:
            continue                        # the color itself is on the edge of sRGB
        solved = sorted((s for s in map(problem.solve, problem.starts()) if s), key=lambda s: s[0])
        for cost, x in solved:
            if cost <= ACCEPTABLE_COST:
                yield scale, cost, x, problem


def _recipe(x, dark, color, background):
    """Cubic Oklab Hermite fit in the recipe format every huevat reader knows."""
    per = 64
    ucs = _path(x[None], dark, SEGMENTS*per+1)[0][0]
    ok = _oklab(cam.to_linear(ucs))
    nodes = ok[::per]
    slopes = np.gradient(ok, 1/per, axis=0, edge_order=2)[::per]    # per segment
    p, q, dp, dq = nodes[:-1], nodes[1:], slopes[:-1], slopes[1:]
    coefficients = np.stack([p, dp, 3*(q-p)-2*dp-dq, 2*(p-q)+dp+dq], axis=-1)
    return {"schema_version": 1, "algorithm_version": "h2-ordered-v1", "family": "sequential",
            "background": list(background), "context": "filled-fields",
            "knots": [i/SEGMENTS for i in range(SEGMENTS+1)], "segments": coefficients.tolist(),
            "preferences": [color], "identifier": VERSION}


def _variation(steps):
    mean = float(steps.mean())
    return {"step_cv": float(steps.std())/mean if mean > 0 else None,
            "max_min_ratio": float(steps.max()/steps.min()) if steps.min() > 0 else None}


def measure(gradient):
    if not isinstance(gradient, Gradient):
        raise ValueError("Supply a huevat gradient")
    rgb = np.array([gradient.at(i/256) for i in range(257)])
    whole = gradient.family in ("sequential", "multihue")
    arms = []
    for part in (rgb,) if whole else (rgb[:129], rgb[128:]):
        ucs, lab = cam.from_srgb(part), cam.srgb_to_lab(part[::4])
        line = np.linspace(ucs[0, 0], ucs[-1, 0], len(ucs))
        arms.append({"cam16_ucs": _variation(np.linalg.norm(np.diff(ucs, axis=0), axis=1)),
                     "ciede2000": _variation(cam.ciede2000(lab[1:], lab[:-1])),
                     "lightness_range": [float(ucs[0, 0]), float(ucs[-1, 0])],
                     "lightness_deviation": float(np.abs(ucs[:, 0]-line).max())})
    return QualityReport({"arms": arms, "viewing_conditions": cam.VIEWING,
                          "samples": {"cam16_ucs": 257, "ciede2000": 65 if whole else 33},
                          "scope": "model evenness of the floating path; not a human-discrimination result"})


def validate(path):
    """Screen a constant-speed path under ``uniform-screening-v1``.

    Every h1-screening-v1 check and threshold is kept. Two of them, the 8-bit
    speed variation and lightness-step ratio, are read at 65 samples instead of
    257: with 257 samples over a typical lightness range one step is about one
    8-bit level, so those ratios report rounding (viridis and cividis fail them
    too). The original readings stay in ``h1_8bit_step_checks``. Evenness and
    linear lightness are additional requirements.
    """
    report = validate_gradient(path)
    coarse = evaluate(np.array([path.at(i/64) for i in range(65)]), "sequential", encoding="u8",
                      context="filled-fields", background="light")
    moved = lambda c: c["name"].rsplit("/", 1)[-1] in ("speed_cv", "lightness_step_ratio")
    original = [c for c in report["checks"] if c["name"].startswith("u8/") and moved(c)]
    checks = [c for c in report["checks"] if not (c["name"].startswith("u8/") and moved(c))]
    checks += [dict(c, name="u8-65/"+c["name"]) for c in coarse["criteria"] if moved(c)]
    uniformity = measure(path).to_dict()
    arm = uniformity["arms"][0]
    for name, measured, limit in (("cam16_step_cv", arm["cam16_ucs"]["step_cv"], STEP_CV_MAX),
                                  ("cam16_lightness_deviation", arm["lightness_deviation"], LIGHTNESS_DEVIATION_MAX)):
        checks.append({"name": "uniform/"+name, "condition": "normal", "level": "construction", "measured": measured,
                       "threshold": limit, "relation": "<=", "passed": measured is not None and measured <= limit})
    report.update(profile_version="uniform-screening-v1", construction_version=VERSION, uniformity=uniformity, checks=checks,
                  h1_8bit_step_checks=original,
                  screen_pass=bool(report["certificate"]["passed"] and report["dense_audit"]["cvd_order_pass"]
                                   and all(c["passed"] for c in checks)))
    return report


def generate(color, background, lightness=None, tolerance=np.inf, strongest=1.):
    bg = background_rgb(background)
    requested = cam.from_srgb(np.array(from_hex(color)))
    # Exact black and white have no room for a path on one side.
    target = np.r_[np.clip(requested[0], 5., 99.), requested[1:]]
    failures = []
    for scale, cost, x, problem in _candidates(target, lightness, tolerance, strongest):
        recipe = _recipe(x, problem.dark, color, bg)
        certificate = certify(recipe)
        if not certificate["passed"]:       # the curve left the gamut between solve samples
            repaired = _Problem(problem.target, FINE_GRID, lightness).solve(x)
            if repaired and repaired[0] <= ACCEPTABLE_COST:
                cost, x = repaired
                recipe = _recipe(x, problem.dark, color, bg)
                certificate = certify(recipe)
        if not certificate["passed"]:
            failures = [{"name": "continuous-certificate", "passed": False, "certificate": certificate}]
            continue
        path = Gradient(recipe, QualityReport({}), {})
        report = validate(path)
        if not report["screen_pass"]:
            failures = [c for c in report["checks"] if not c["passed"]] or [{"name": "dense-cvd-order", "passed": False}]
            if lightness and any(c["name"].endswith("lightness_span") for c in failures):
                break                       # less chroma cannot widen a fixed range
            continue
        t = float(np.clip((problem.target[0]-problem.dark)/(x[4]-problem.dark), 0, 1))
        produced = path.at(t)
        report["uniformity"] = dict(report["uniformity"], requested=color, produced=to_hex(produced), parameter=t,
                                    cam16_ucs_distance=float(np.linalg.norm(cam.from_srgb(np.array(produced))-requested)),
                                    chroma_scale=scale)
        report["search"] = {"algorithm_version": VERSION, "cost": cost, "parameters": x.tolist(), "weights": WEIGHTS,
                            "versions": {name: md.version(name) for name in ("numpy", "scipy", "colorspacious")}}
        light = cam.linearize(np.array(bg))@np.array([.2126, .7152, .0722]) > .2
        return Gradient(recipe, QualityReport(report), {}, bool(light))
    raise SearchExhaustedError(f"No constant-speed path near {color} passed the checks. Try a nearby color.",
                               {"screen_pass": False, "outcome": "search-exhausted", "infeasibility_proven": False,
                                "algorithm_version": VERSION, "closest_failures": failures})
