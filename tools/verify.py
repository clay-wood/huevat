"""Repeat every check on the stored designs (needs huevat[design]).

The package stores only results. This runs the full normal-vision and simulated
color-vision checks again on each gradient, its listed color counts and each palette.
"""
import warnings

import huevat as hv
from huevat._screening import validate_categorical
from huevat.gradients import ColorVisionWarning
from huevat.saving import _known, _ordered_kind, _stored


def main():
    warnings.simplefilter("ignore", ColorVisionWarning)
    gradients = palettes = counts = 0
    for design in _stored():
        recipe = design.to_recipe()["recipe"]
        recipe.pop("reversed", None)
        name = recipe["identifier"]
        assert _known(recipe) is not None and design.report.screen_pass, name
        if isinstance(design, hv.Gradient):
            gradients += 1
            kind, run = _ordered_kind(recipe)
            fresh = kind(recipe, hv.QualityReport({}), {})
            report = run(fresh)
            assert report["screen_pass"], (name, recipe["preferences"])
            for key in ("color_vision_safe", "color_vision_warnings"):
                assert (key in report) == (key in design.report), (name, key)
            if "color_vision_warnings" in report:
                stored = [(w["check"], tuple(w["conditions"])) for w in design.report["color_vision_warnings"]]
                assert stored == [(w["check"], tuple(w["conditions"])) for w in report["color_vision_warnings"]], name
            for key in design._discrete_records:
                context, n = key.split("/")
                fresh.discrete(int(n), context=context)
                counts += 1
        else:
            palettes += 1
            assert validate_categorical(recipe)["screen_pass"], name
    print(f"Checked {gradients} stored gradients, {counts} color counts and {palettes} palettes")


if __name__ == "__main__":
    main()
