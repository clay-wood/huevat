"""Screening of gradients and categorical palettes against the h1 profile."""
try:
    import numpy as np
except ImportError:
    raise ImportError("Checking a design requires huevat[design]") from None

from ._certify import _CONE, _RGB, certify
from .categorical import RECIPE_VERSION, check_recipe
from .evaluation import evaluate, condition_colors, contrasts, _lab
from .gradients import fingerprint
from .space import GAMUT_TOLERANCE, from_hex, srgb_to_oklab, distance, to_hex

ALGORITHM_VERSION = "h2-ordered-v1"
_CONE_FROM_LAB, _RGB_FROM_CONE = np.array(_CONE), np.array(_RGB)


def _dense(gradient, n):
    """``gradient.at`` for n evenly spaced values of t, as an array."""
    knots, segments = np.array(gradient._recipe["knots"]), np.array(gradient._recipe["segments"])
    t = np.linspace(0, 1, n)
    t = 1-t if gradient._reverse else t
    index = np.clip(np.searchsorted(knots, t)-1, 0, len(knots)-2)
    u = ((t-knots[index])/(knots[index+1]-knots[index]))[:, None]
    c = segments[index]
    lab = ((c[..., 3]*u+c[..., 2])*u+c[..., 1])*u+c[..., 0]
    linear = (lab@_CONE_FROM_LAB.T)**3@_RGB_FROM_CONE.T
    rgb = np.where(linear <= .0031308, 12.92*linear, 1.055*np.maximum(linear, .0031308)**(1/2.4)-.055)
    if not (rgb.min() >= -GAMUT_TOLERANCE and rgb.max() <= 1+GAMUT_TOLERANCE):
        raise ValueError("Recipe evaluation left sRGB gamut; this path cannot be sampled as approved")
    return np.clip(rgb, 0, 1)


def validate_gradient(gradient):
    """Apply unchanged H1 profiles to float/u8 paths, plus continuous checks."""
    certificate = certify(dict(gradient._recipe))
    rgb = np.array(gradient._samples(257))
    # H1 thresholds are background-independent except mark contrast. Preserve
    # the original evaluator and explicitly replace only that measured gate
    # when an arbitrary background is supplied.
    is_light = gradient.background == from_hex("#ffffff")
    is_dark = gradient.background == from_hex("#121212")
    profile_bg = "light" if is_light else "dark" if is_dark else "light"
    checks = []
    summaries = {}
    for encoding in ("float", "u8"):
        result = evaluate(rgb, gradient.family, context=gradient._recipe["context"], background=profile_bg, encoding=encoding)
        values = rgb if encoding == "float" else np.rint(rgb*255)/255
        for criterion in result["criteria"]:
            item = dict(criterion)
            item["name"] = encoding + "/" + item["name"]
            if criterion["name"] == "background_contrast":
                item["measured"] = min(contrasts(values, gradient.background))
                item["passed"] = item["measured"] >= item["threshold"]
            checks.append(item)
        summaries[encoding] = {condition: {
            "clipping": data["clipping"],
            "oklab_arms": [{key:value for key,value in arm.items() if key not in ("lightness","steps")} for arm in data["oklab_path"]["arms"]],
            "cam02_arms": [{key:value for key,value in arm.items() if key not in ("lightness","steps")} for arm in data["cam02_path"]["arms"]],
            "oklab_center": data["oklab_path"]["center"], "cam02_center": data["cam02_path"]["center"],
        } for condition,data in result["conditions"].items()}
    # Denser unquantized audit catches between-grid gamut/order anomalies. The
    # H1 local-step thresholds remain attached to their fixed 257-sample grid.
    dense = _dense(gradient, 4097)
    dense_order = True
    for condition in ("normal", "protan-50", "protan-80", "protan-100", "deutan-50", "deutan-80", "deutan-100", "tritan-100"):
        lab = _lab(condition_colors(dense, condition)[0])
        arms = (lab,) if gradient.family == "sequential" else (lab[:2049],lab[2048:][::-1])
        for arm in arms:
            L = arm[:,0]
            direction = 1 if L[-1] >= L[0] else -1
            values = direction*L
            dense_order &= float(np.max(np.maximum.accumulate(values)-values)) <= 1e-7
    changes = []
    for index, preferred in enumerate(gradient._recipe["preferences"]):
        target = srgb_to_oklab(from_hex(preferred))
        indices = range(len(rgb)) if gradient.family == "sequential" else range(0,129) if index == 0 else range(128,257)
        closest = min(indices, key=lambda i:distance(srgb_to_oklab(rgb[i]),target))
        changes.append({"supplied": preferred, "produced": to_hex(rgb[closest]), "parameter": closest/256,
                        "oklab_distance": distance(srgb_to_oklab(rgb[closest]),target)})
    return {"algorithm_version": ALGORITHM_VERSION, "profile_version": "h1-screening-v1",
            "profile_context": gradient._recipe["context"], "background": gradient.background,
            "background_status": "standard numerical context" if is_light or is_dark else "custom separately evaluated; no visual review",
            "recipe_sha256": fingerprint({key:value for key,value in gradient.to_recipe()["recipe"].items() if key != "reversed"}),
            "checks": checks, "measurements": summaries, "certificate": certificate,
            "dense_audit": {"samples": 4097, "cvd_order_pass": bool(dense_order)},
            "screen_pass": bool(certificate["passed"] and dense_order and all(c["passed"] for c in checks)),
            "preferred_changes": changes, "visual_review": "pending", "approved_default": False,
            "validation_scope": "continuous numerical certificate; finite-grid float/u8 perceptual screens, not a proof of human distinguishability"}


def validate_categorical(recipe):
    """Check exact categorical colors, and their exported form, at the h1 data-mark limits."""
    check_recipe(recipe)
    rgb = np.asarray(recipe["rgb"])
    bg = tuple(recipe["background"])
    reports, checks = {}, []
    for encoding in ("float", "u8"):
        r = evaluate(rgb, "categorical", context="data-marks", background="light", encoding=encoding)
        values = rgb if encoding == "float" else np.rint(rgb*255)/255
        r["background_contrast"] = contrasts(values, bg)
        for c in r["criteria"]:
            if c["name"] == "background_contrast":
                c["measured"] = min(r["background_contrast"])
                c["passed"] = c["measured"] >= c["threshold"]
            checks.append(dict(c, name=encoding+"/"+c["name"]))
        r["screen_pass"] = all(c["passed"] for c in r["criteria"])
        reports[encoding] = r
    lab = _lab(rgb)
    chroma = np.linalg.norm(lab[:,1:],axis=1)
    bounds = {"lightness_min":float(lab[:,0].min()),"lightness_max":float(lab[:,0].max()),
              "chroma_min":float(chroma.min()),"chroma_max":float(chroma.max())}
    for name,threshold,relation in (("lightness_min",.22,">="),("lightness_max",.95,"<="),
                                    ("chroma_min",.02,">="),("chroma_max",.26,"<=")):
        measured = bounds[name]
        checks.append({"name":"construction/"+name,"condition":"normal","level":"construction",
                       "measured":measured,"threshold":threshold,"relation":relation,
                       "passed":measured>=threshold-1e-7 if relation==">=" else measured<=threshold+1e-7})
    produced = np.rint(rgb*255)/255
    return {"algorithm_version": RECIPE_VERSION, "family": "categorical", "count": len(rgb),
            "profile_version": "h1-screening-v1", "profile_context": "data-marks", "background": list(bg),
            "recipe": recipe, "recipe_sha256": fingerprint(recipe), "hex": list(map(to_hex, rgb)),
            "checks": checks, "measurements": reports, "controlled_ranges": bounds,
            "preferred_changes": [{"index": i, "supplied": color, "produced": to_hex(produced[i]),
                                    "oklab_distance": distance(srgb_to_oklab(from_hex(color)), srgb_to_oklab(produced[i]))}
                                   for i,color in enumerate(recipe["preferences"])],
            "screen_pass": all(c["passed"] for c in checks), "visual_review": "pending", "approved_default": False,
            "validation_scope": "This exact floating design and its exported count; model screens do not prove human distinguishability."}
