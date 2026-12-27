"""The Muted categorical palette, and the recipe format of categorical palettes."""
from dataclasses import dataclass

from ._data import stored_report
from .gradients import Palette, QualityReport, background_rgb, fingerprint
from .space import from_hex

RECIPE_VERSION = "h3-families-v1"
MUTED_VERSION = "muted-v1"
# One ordered list per background: n categories use the first n colors, so a
# series keeps its color when more are added.
MUTED = {
    "light": ("#034f86", "#913420", "#348876", "#b48419", "#846a94", "#199fcc",
              "#884264", "#798751", "#513159", "#466043", "#26413f", "#826703"),
    "dark": ("#4a86c7", "#d56d55", "#61c6ab", "#f5bc45", "#baa2d7", "#9de0ff",
              "#c87ba3", "#b0c581", "#856795", "#819a80", "#327f6f", "#836527"),
}


@dataclass(frozen=True, repr=False, eq=False)
class CategoricalPalette(Palette):
    """Hex colors for one number of categories; the recipe keeps the unrounded design."""
    def to_recipe(self):
        recipe = self.report.to_dict()["recipe"]
        return {"recipe": recipe, "sha256": fingerprint(recipe)}

    def to_json(self):
        from .saving import export
        return export(self)


def muted_recipe(background, n):
    return {"schema_version": 1, "algorithm_version": RECIPE_VERSION, "family": "categorical",
            "background": list(background_rgb(background)), "context": "data-marks",
            "rgb": [list(from_hex(c)) for c in MUTED[background][:n]], "preferences": [],
            "identifier": f"{MUTED_VERSION}-{background}-{n}"}


def check_recipe(recipe):
    """Raise ValueError unless this is a well-formed categorical recipe."""
    if not isinstance(recipe, dict) or recipe.get("algorithm_version") != RECIPE_VERSION:
        raise ValueError("Unsupported categorical recipe version")
    if recipe.get("family") != "categorical":
        raise ValueError("Unsupported recipe family")
    required = {"schema_version", "algorithm_version", "family", "background", "context",
                "rgb", "preferences", "identifier"}
    if set(recipe) != required or recipe["schema_version"] != 1 or recipe["context"] != "data-marks":
        raise ValueError("Invalid categorical recipe fields/version/context")
    if not isinstance(recipe["background"], (list, tuple)) or len(recipe["background"]) != 3:
        raise ValueError("Recipe background must be an RGB triple")
    background_rgb(recipe["background"])
    if not isinstance(recipe["identifier"], str) or len(recipe["identifier"]) > 256:
        raise ValueError("Invalid recipe identifier")
    rgb = recipe["rgb"]
    if not isinstance(rgb, (list, tuple)) or not 2 <= len(rgb) <= 64:
        raise ValueError("Categorical RGB must be an array of 2 to 64 colors")
    for row in rgb:
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            raise ValueError("Expected RGB triples")
        background_rgb(row)
    preferences = recipe["preferences"]
    if not isinstance(preferences, (list, tuple)):
        raise ValueError("Preferences must be an array")
    if preferences and len(preferences) != len(rgb):
        raise ValueError("Supply one preference per category")
    for color in preferences:
        from_hex(color)


def categorical(n, *, background="light"):
    """Distinct colors for 2 to 12 categories: the first n of the Muted list.

    The list is fixed for light and for dark backgrounds, so colors stay the same
    when categories are added.
    """
    if isinstance(n, bool) or not isinstance(n, int) or not 2 <= n <= 12:
        raise ValueError("n must be an integer from 2 to 12")
    if background not in ("light", "dark"):
        raise ValueError("background must be light or dark")
    colors = MUTED[background][:n]
    return CategoricalPalette(colors, QualityReport(stored_report({
        "family": "categorical", "style": "muted", "count": n, "context": "data-marks",
        "background": list(background_rgb(background)), "hex": list(colors), "recipe": muted_recipe(background, n)})))
