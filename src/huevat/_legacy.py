"""Read files saved by huevat 0.1.0 whose designs were removed in 0.2.0.

Multi-hue and Spectral gradients and the Clearer and max-separation palettes can
still be loaded and checked at their original limits. Nothing here builds a design.
Reading needs no optional packages; the ``validate_`` functions need ``huevat[design]``.
"""
from dataclasses import dataclass

from .categorical import check_recipe
from .gradients import Gradient, QualityReport, _finite, _thaw, fingerprint
from .space import distance, from_hex, srgb_to_oklab, to_hex

ORDERED = "h3-families-v1"
CLEARER = "h3-categorical-v2"


def proxy_recipe(recipe):
    """The same path as an ordinary sequential or diverging recipe."""
    result = _thaw(recipe)
    result["algorithm_version"] = "h2-ordered-v1"
    result["family"] = "sequential" if recipe["family"] == "multihue" else "diverging"
    result["preferences"] = result["preferences"][:1 if result["family"] == "sequential" else 2]
    return result


def check_ordered(recipe):
    """Raise ValueError unless this is a well-formed multi-hue or Spectral recipe."""
    from ._certify import check_structure
    if not isinstance(recipe, dict) or recipe.get("algorithm_version") != ORDERED:
        raise ValueError("Unsupported H3 recipe version")
    if recipe.get("family") not in ("multihue", "spectral"):
        raise ValueError("Unsupported H3 family")
    colors = recipe.get("preferences")
    if not isinstance(colors, (tuple, list)) or not 2 <= len(colors) <= 8:
        raise ValueError("colors must contain 2-8 preferred #rrggbb values")
    for color in colors:
        from_hex(color)
    if recipe["family"] == "spectral" and len(colors) % 2:
        raise ValueError("Spectral preferences need equal-length left and right routes")
    check_structure(proxy_recipe(recipe))


@dataclass(frozen=True, repr=False, eq=False)
class HueGradient(Gradient):
    """A multi-hue or Spectral gradient."""
    def reversed(self):
        return HueGradient(self._recipe, self._report, self._discrete_records, not self._reverse)

    @property
    def report(self):
        source = Gradient(proxy_recipe(self._recipe), self._report, {}, self._reverse).report.to_dict()
        source["family"] = self.family
        if self._reverse and self.family == "spectral" and "hue_routes" in source:
            source["hue_routes"].reverse()
            for check in source.get("checks", ()):
                if check["name"].startswith("route_0/"):
                    check["name"] = check["name"].replace("route_0/", "route_1/", 1)
                elif check["name"].startswith("route_1/"):
                    check["name"] = check["name"].replace("route_1/", "route_0/", 1)
        return QualityReport(source)


def validate_ordered(gradient):
    from ._screening import np, validate_gradient
    from .evaluation import _lab
    check_ordered(_thaw(gradient._recipe))
    report = validate_gradient(Gradient(proxy_recipe(gradient._recipe), QualityReport({}), {}))
    source = HueGradient(gradient._recipe, QualityReport({}), {})
    rgb = np.array([source.at(i/256) for i in range(257)])
    lab = _lab(rgb)
    # Hue is only defined away from the neutral. Record route order separately
    # from the frozen H1 lightness and feature-preservation requirements.
    routes = []
    for arm in [lab] if gradient.family == "multihue" else [lab[:129][::-1], lab[128:]]:
        chromatic = arm[np.linalg.norm(arm[:, 1:], axis=1) >= .015]
        if len(chromatic) < 2:
            raise ValueError("Multi-hue arms need chromatic samples away from the neutral")
        hue = np.unwrap(np.arctan2(chromatic[:, 2], chromatic[:, 1]))*180/np.pi
        directed = hue if hue[-1] >= hue[0] else -hue
        routes.append({"hue_span_degrees": float(abs(hue[-1]-hue[0])),
                       "backward_degrees": float(np.max(np.maximum.accumulate(directed)-directed))})
    for i, route in enumerate(routes):
        for name, relation, threshold in (("hue_span_degrees", ">=", 20.), ("backward_degrees", "<=", .1)):
            measured = route[name]
            report["checks"].append({"name": f"route_{i}/{name}", "condition": "normal", "level": "construction",
                                     "measured": measured, "relation": relation, "threshold": threshold,
                                     "passed": measured >= threshold if relation == ">=" else measured <= threshold})
    changes = []
    preferences = gradient._recipe["preferences"]
    for i, color in enumerate(preferences):
        target = srgb_to_oklab(from_hex(color))
        indices = range(257) if gradient.family == "multihue" else range(129) if i < len(preferences)//2 else range(128, 257)
        k = min(indices, key=lambda k: distance(lab[k], target))
        changes.append({"supplied": color, "produced": to_hex(rgb[k]), "parameter": k/256,
                        "oklab_distance": distance(lab[k], target)})
    report.update(algorithm_version=ORDERED, family=gradient.family, hue_routes=routes, preferred_changes=changes,
                  recipe_sha256=fingerprint(_thaw(gradient._recipe)))
    report["screen_pass"] = bool(report["screen_pass"] and all(c["passed"] for c in report["checks"]))
    return report


def _plain_recipe(recipe):
    """The same colors in the format shared by the other categorical palettes."""
    result = {k: v for k, v in recipe.items() if k not in ("style", "targets")}
    result["algorithm_version"] = ORDERED
    return result


def check_clearer(recipe):
    """Raise ValueError unless this is a well-formed Clearer recipe."""
    if not isinstance(recipe, dict) or recipe.get("algorithm_version") != CLEARER or recipe.get("style") != "clearer":
        raise ValueError("Unsupported categorical version/style")
    if recipe.get("family") != "categorical" or set(recipe) != {
        "schema_version", "algorithm_version", "family", "background", "context", "rgb",
        "preferences", "identifier", "style", "targets"
    }:
        raise ValueError("Invalid Clearer recipe fields")
    check_recipe(_plain_recipe(recipe))
    targets = recipe["targets"]
    if not isinstance(targets, (list, tuple)) or len(targets) != len(recipe["rgb"]):
        raise ValueError("Supply one Oklab target per category")
    for row in targets:
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            raise ValueError("Targets must be Oklab triples")
        for value in row:
            if abs(_finite(value, "Target coordinate")) > 2:
                raise ValueError("Target coordinates must be bounded")


def validate_clearer(recipe):
    from ._screening import np, validate_categorical
    from .evaluation import _lab, _linear
    check_clearer(recipe)
    report = validate_categorical(_plain_recipe(recipe))
    lab = _lab(np.array(recipe["rgb"]))
    target = np.array(recipe["targets"])
    movement = np.linalg.norm(lab-target, axis=1)
    chroma = np.linalg.norm(lab[:, 1:], axis=1)
    light = _linear(np.array([recipe["background"]]))[0] @ np.array([.2126, .7152, .0722]) > .2
    low, high = (.43, .72) if light else (.57, .87)
    values = {"lightness_min": float(lab[:, 0].min()), "lightness_max": float(lab[:, 0].max()),
              "chroma_min": float(chroma.min()), "chroma_max": float(chroma.max()),
              "target_movement_max": float(movement.max())}
    for name, threshold, relation in (("lightness_min", low, ">="), ("lightness_max", high, "<="),
                                      ("chroma_min", .04, ">="), ("chroma_max", .18, "<="),
                                      ("target_movement_max", .065, "<=")):
        measured = values[name]
        report["checks"].append({"name": "clearer/"+name, "condition": "normal", "level": "construction",
                                 "measured": measured, "threshold": threshold, "relation": relation,
                                 "passed": bool(measured >= threshold-1e-7 if relation == ">=" else measured <= threshold+1e-7)})
    report.update(algorithm_version=CLEARER, style="clearer", recipe=recipe, recipe_sha256=fingerprint(recipe),
                  aesthetic={"targets": recipe["targets"], "movement_by_color": movement.tolist(),
                             "squared_target_error": float(np.sum((lab-target)**2)), **values})
    report["screen_pass"] = all(c["passed"] for c in report["checks"])
    return report
