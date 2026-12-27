"""Named gradients: saved settings of the constant-speed generators.

``EVERYDAY`` maps have a light and a dark version. ``CREATIVE`` and ``WILD`` maps
have one version each, for any background. Several colors for one map, or for one
side of a diverging map, are written as one string of hex colors. The results are
stored, so reading them needs no optional packages. Rebuild and check them with
``tools/build_maps.py`` and ``tools/verify.py``.
"""
from functools import lru_cache

from ._data import load_data, stored_report
from .gradients import DivergingMap, Gradient, QualityReport, WarningGradient

# name: (family, colors, route). A dict of colors has different ones for light and dark.
EVERYDAY = {
    "cobalt": ("sequential", ("#0072b2",), "pale blue - blue - near black"),
    "indigo": ("sequential", ("#4b4fa8",), "pale lavender - indigo - near black"),
    "orchid": ("sequential", ("#8862a4",), "pale violet - purple - near black"),
    "rose": ("sequential", ("#c2477f",), "pale pink - rose - near black"),
    "garnet": ("sequential", ("#b2182b",), "pale pink - red - near black"),
    "ember": ("sequential", ("#ae6437",), "pale orange - copper - near black"),
    "gold": ("sequential", ("#b8860b",), "pale yellow - gold - near black"),
    "verdant": ("sequential", ("#408551",), "pale green - green - near black"),
    "teal": ("sequential", ("#1b8a8f",), "pale aqua - teal - near black"),
    "slate": ("sequential", ("#5f7385",), "pale gray - blue gray - near black"),
    "balance": ("diverging", ("#0072b2", "#cc4024"), "blue - gray - brick red"),
    "balance_red": ("diverging", ("#0072b2", "#b2182b"), "blue - gray - red"),
    "balance_deep": ("diverging", {
        "light": ("#98c5df #0a9fdb #0871b2 #07468c", "#ebad94 #e26a41 #c81907 #88071a"),
        "dark": ("#33507c #3d80ee #4cc0ff", "#74383c #c8434a #ff8c70")},
        "navy - blue - gray - red - dark red"),
    "estuary": ("diverging", ("#1b7837", "#762a83"), "green - gray - purple"),
    "regalia": ("diverging", ("#5e3c99", "#b8860b"), "purple - gray - gold"),
    "meadow": ("diverging", ("#4d9221", "#c51b7d"), "green - gray - magenta"),
    "harvest": ("diverging", ("#3f4aa8", "#d9730d"), "indigo - gray - orange"),
}
# name: (family, background it is built for, colors, route)
CREATIVE = {
    "aurora": ("sequential", "dark", (
        "#1a132c #3213b6 #066fa3 #15a893 #56e243 #f5fe98",),
        "near black - blue - teal - green - pale yellow"),
    "kiln": ("sequential", "dark", (
        "#221319 #6e2225 #c2062b #e8650a #fbb017 #fff8ba",),
        "near black - red - orange - cream"),
    "tidepool": ("sequential", "dark", (
        "#250a2e #450daa #0362d2 #08a1ca #75d4c4 #f2f9df",),
        "dark plum - blue - cyan - pale green"),
    "foxglove": ("sequential", "dark", (
        "#0b1c18 #164b2f #3b6d8d #987bf1 #fb9be0 #fff2ed",),
        "near black - deep green - slate blue - violet - pale pink"),
    "firefly": ("sequential", "dark", (
        "#0b0c01 #454510 #7d7d25 #b8b83b #fdfd54",),
        "black - olive - bright yellow"),
    "nebula": ("sequential", "dark", (
        "#121728 #172aaa #9003e3 #de59af #fda697 #f9f8c8",),
        "navy - violet - magenta - peach - cream"),
    "sunrise": ("diverging", "light", (
        "#95c5cb #239bc5 #0365bb #0703c7",
        "#d2b784 #c6792a #ac3806 #770325"),
        "blue - gray - orange - dark red"),
    "hummingbird": ("diverging", "light", (
        "#98b559 #08805a #08464e",
        "#e18ba0 #b60da3 #4d089b"),
        "deep teal - green - gray - pink - violet"),
    "geode": ("diverging", "dark", (
        "#394968 #157aa9 #03b0bb #02ecc1",
        "#583f5d #a34e89 #e37486 #ffb99b"),
        "aqua - blue - charcoal - plum - peach"),
    "bonfire": ("diverging", "dark", (
        "#4b426e #4b61e7 #05a4ff #44e2ff",
        "#6c373e #c13c35 #eb7805 #ffc104"),
        "sky blue - violet blue - charcoal - red - amber"),
}
WILD = {
    "oil_slick": ("sequential", "dark", (
        "#1f131f #0b2e50 #044a44 #435e1a #865f1b #a9666a #a084ba #80abe0 #74d1d7 #bce7b5 #fff3e1",),
        "near black - teal - olive - rose - sky blue - cream"),
    "supernova": ("sequential", "dark", (
        "#031b26 #401f5c #80213b #8e5206 #6f8725 #1aae93 #56c1f4 #d7cafe #fdf2ef",),
        "navy - plum - olive - green - cyan - pale pink"),
    "jawbreaker": ("sequential", "dark", (
        "#0a1a27 #2d2454 #1715c2 #722d9b #a63676 #c1583e #c38310 #a9b11a #82d698 #99e9eb #f4f4ff",),
        "navy - purple - red - ochre - mint - pale blue"),
    "mantis_shrimp": ("diverging", "light", (
        "#e1d9b1 #abcfa0 #69c5a2 #03b3b1 #2699b8 #0481c6 #3462cb #4939d8 #5d239c #5f0368",
        "#e3d1e2 #eeaebf #d69eac #d58289 #bc756b #aa6729 #93591a #7a5004 #4f4b16 #343f03"),
        "purple - blue - teal - gray - pink - brown - dark olive"),
    "black_hole": ("diverging", "dark", (
        "#3e2f3d #403e60 #454693 #344dd2 #066ccd #0784be #0599b6 #14aeac #2ec39d #56d782 #8ee759 #d2ef3d",
        "#323246 #4c3766 #6f3184 #981b93 #be0485 #df0469 #fa2345 #ff5a3b #f98450 #f8a453 #ffc037 #f2e06e"),
        "lime - teal - blue - charcoal - magenta - orange - yellow"),
}
GROUPS = {"everyday": EVERYDAY, "creative": CREATIVE, "wild": WILD}
FAMILIES = {name: entry[0] for group in GROUPS.values() for name, entry in group.items()}
REMOVED = ("aerosol", "bathymetry", "copper", "dusk", "highland", "ink", "lagoon", "mineral",
           "rosewood", "strata", "thermal", "tundra")


def settings(name, background="light"):
    """The family, colors and background that a stored gradient was built from."""
    if name in EVERYDAY:
        family, colors, _ = EVERYDAY[name]
        colors = colors[background] if isinstance(colors, dict) else colors
    else:
        family, background, colors, _ = {**CREATIVE, **WILD}[name]
    # Several colors in one string become a list, which asks for a path near all of them.
    return family, [c.split() if " " in c else c for c in colors], background


def _selection(name, background=None):
    if not isinstance(name, str) or not name:
        raise ValueError("Supply a gradient name")
    name, suffixes = name.replace("-", "_"), set()
    while name.endswith(("_r", "_d")):
        if name[-1] in suffixes:
            raise ValueError("Gradient suffixes may occur only once")
        suffixes.add(name[-1])
        name = name[:-2]
    if background not in (None, "light", "dark"):
        raise ValueError("Named gradients support light or dark")
    if "d" in suffixes and background == "light":
        raise ValueError('_d conflicts with background="light"')
    if name in REMOVED:
        raise ValueError(f"{name!r} was removed in huevat 0.2.0. Use gradient_names(), or build one with huevat.design")
    if name not in FAMILIES:
        raise ValueError(f"Unknown gradient {name!r}; use gradient_names()")
    if name not in EVERYDAY:
        if "d" in suffixes:
            raise ValueError(f"{name!r} has one version, for light and dark backgrounds. Leave out _d")
        background = settings(name)[2]
    return name, "dark" if "d" in suffixes else background or "light", "r" in suffixes


def gradient_names(*, family=None, group=None):
    """Names of the stored gradients.

    ``family`` is "sequential" or "diverging". ``group`` is "everyday", "creative" or "wild".
    """
    if family not in (None, "sequential", "diverging"):
        raise ValueError("Unknown family")
    if group not in (None, *GROUPS):
        raise ValueError("Unknown group; use everyday, creative or wild")
    return tuple(name for name in (FAMILIES if group is None else GROUPS[group]) if family in (None, FAMILIES[name]))


def gradient_info(name):
    """What a name stands for: its kind, group, route, and the colors it was built from."""
    name, background, _ = _selection(name)
    family, colors, _ = settings(name, background)
    group = next(key for key, names in GROUPS.items() if name in names)
    return QualityReport({"name": name, "family": family, "group": group, "colors": colors, "route": GROUPS[group][name][-1],
                          "versions": ("light", "dark") if group == "everyday" else ("any",), "context": "filled-fields"})


def variants():
    """Every stored gradient once, under its shortest name: ``ember``, ``ember_d``, ``aurora``..."""
    return tuple(name+suffix for name in FAMILIES for suffix in (("", "_d") if name in EVERYDAY else ("",)))


@lru_cache(maxsize=None)
def stored_gradient(key):
    entry = load_data("maps.json")[key]
    recipe = entry["recipe"]
    report = stored_report({"family": recipe["family"], "context": recipe["context"],
                            "background": recipe["background"], **entry["report"]})
    kind = DivergingMap if recipe["family"] == "diverging" else WarningGradient if recipe["identifier"] == "route-v1" else Gradient
    return kind(recipe, QualityReport(report), entry["discrete"], entry["reversed"])


def gradient(name, *, background=None):
    """Load a stored gradient; ``_d`` selects dark and ``_r`` reverses, in either order.

    Creative and wild maps have one version, which ``background`` does not change.
    """
    name, background, reverse = _selection(name, background)
    result = stored_gradient(f"{name}/{background}")
    return result.reversed() if reverse else result
